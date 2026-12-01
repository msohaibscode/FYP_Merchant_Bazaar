import re
import asyncio
import httpx
from typing import List, Dict, Any, Optional
from app.config import settings

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "qwen/qwen3.8-27b"
FALLBACK_MODEL = "openai/gpt-oss-20b"


def clean_for_speech(text: str) -> str:
    """Strip markdown symbols, bold stars, hashes, and raw bullets for natural speech."""
    cleaned = re.sub(r"[*_#`~>\[\]]", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


async def call_groq_salesman(
    system_prompt: str,
    user_message: str,
    history: Optional[List[Dict[str, str]]] = None,
) -> str:
    """
    Calls Groq (Qwen 3.8 27B / GPT-OSS 20B) with token budgeting (max 55 tokens)
    and sliding window history (max 4 turns) to preserve rate limits and achieve < 1.5s latency.
    """
    api_key = (settings.GROQ_API_KEY or "").strip()
    if not api_key:
        return (
            "Assalam-o-Alaikum! Welcome to our store. I am your AI sales assistant. "
            "Please explore our products, and I am here to help answer any questions!"
        )

    # Token control: Keep only the last 4 messages from history
    truncated_history = (history or [])[-4:]

    messages = [{"role": "system", "content": system_prompt}]
    for msg in truncated_history:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ["user", "assistant"] and content:
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": user_message})

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    # Attempt with primary model, then fallback with retry on 429 rate limit
    for model_name in [DEFAULT_MODEL, FALLBACK_MODEL]:
        payload = {
            "model": model_name,
            "messages": messages,
            "max_tokens": 80,
            "temperature": 0.5,
        }
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(GROQ_API_URL, json=payload, headers=headers)
                    if response.status_code == 200:
                        data = response.json()
                        content = data["choices"][0]["message"]["content"].strip()
                        return clean_for_speech(content)
                    elif response.status_code == 429:
                        print(f"[Groq RateLimit] Model {model_name} 429, waiting 1s (attempt {attempt+1}/2)...")
                        await asyncio.sleep(1.2)
                        continue
                    else:
                        print(f"[Groq Error] Model {model_name} returned {response.status_code}: {response.text[:200]}")
                        break
            except Exception as e:
                print(f"[Groq Exception] Error calling {model_name}: {e}")
                break

    return "Welcome to our store! Feel free to ask about any product or policy."

