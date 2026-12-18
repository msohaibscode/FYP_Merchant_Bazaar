import re
import json
import asyncio
import httpx
from typing import List, Dict, Any, Optional, Tuple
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


async def call_groq_salesman_with_tools(
    system_prompt: str,
    user_message: str,
    history: Optional[List[Dict[str, str]]] = None,
    tool_executor_context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, Any]:
    """
    Extended Groq caller that supports function/tool calling.

    Flow:
      1. First call with TOOL_SCHEMAS and tool_choice="auto".
         max_tokens=150 to accommodate JSON tool arguments.
      2. If Groq returns tool_calls:
           a. Execute the tool via assistant_tools.execute_tool().
           b. Append tool result to messages.
           c. Second call without tools, max_tokens=80 for spoken reply.
           d. Return (spoken_reply, ToolCallPayload).
      3. If Groq returns plain text (no tool_calls):
           Return (plain_text_reply, None).
      4. On any exception: fall back to call_groq_salesman() and return (reply, None).

    SECURITY: tool_executor_context must contain server-side validated store_id and db.
    store_id is NEVER read from Groq's returned tool arguments.
    """
    # Lazy import to avoid circular imports at module load time
    from app.services.assistant_tools import TOOL_SCHEMAS, execute_tool, build_tool_call_payload

    api_key = (settings.GROQ_API_KEY or "").strip()
    if not api_key:
        fallback = await call_groq_salesman(system_prompt, user_message, history)
        return fallback, None

    truncated_history = (history or [])[-4:]
    messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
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

    # ── First Call: Tool Decision ──────────────────────────────────────────
    for model_name in [DEFAULT_MODEL, FALLBACK_MODEL]:
        payload = {
            "model": model_name,
            "messages": messages,
            "tools": TOOL_SCHEMAS,
            "tool_choice": "auto",
            "max_tokens": 150,
            "temperature": 0.3,
        }
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=12.0) as client:
                    response = await client.post(GROQ_API_URL, json=payload, headers=headers)
                    if response.status_code == 200:
                        data = response.json()
                        choice = data["choices"][0]
                        finish_reason = choice.get("finish_reason", "")
                        message_obj = choice.get("message", {})
                        tool_calls = message_obj.get("tool_calls")

                        # ── Path A: Groq chose a tool ──────────────────────
                        if finish_reason == "tool_calls" and tool_calls:
                            first_call = tool_calls[0]
                            tool_name = first_call.get("function", {}).get("name", "")
                            raw_args = first_call.get("function", {}).get("arguments", "{}")
                            tool_id = first_call.get("id", "call_0")

                            try:
                                tool_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                            except json.JSONDecodeError:
                                tool_args = {}

                            # Execute tool with server-side context (never Groq-supplied store_id)
                            tool_result = {}
                            if tool_executor_context:
                                tool_result = execute_tool(tool_name, tool_args, tool_executor_context)

                            # Build ToolCallPayload
                            store_slug = (tool_executor_context or {}).get("store_slug", "")
                            tool_payload = build_tool_call_payload(tool_name, tool_result, store_slug)

                            # ── Second Call: Spoken Response ───────────────
                            tool_result_summary = json.dumps(tool_result, default=str)[:800]
                            messages_with_result = messages + [
                                {
                                    "role": "assistant",
                                    "content": None,
                                    "tool_calls": [
                                        {
                                            "id": tool_id,
                                            "type": "function",
                                            "function": {
                                                "name": tool_name,
                                                "arguments": raw_args,
                                            },
                                        }
                                    ],
                                },
                                {
                                    "role": "tool",
                                    "tool_call_id": tool_id,
                                    "content": tool_result_summary,
                                },
                            ]

                            spoken_reply = await _groq_spoken_response(
                                messages_with_result, headers, model_name
                            )
                            return spoken_reply, tool_payload

                        # ── Path B: Plain text response (no tool call) ─────
                        content_text = message_obj.get("content", "").strip()
                        if content_text:
                            return clean_for_speech(content_text), None

                    elif response.status_code == 429:
                        print(f"[Groq Tools RateLimit] Model {model_name} 429 (attempt {attempt+1}/2)")
                        await asyncio.sleep(1.2)
                        continue
                    else:
                        print(f"[Groq Tools Error] {model_name} → {response.status_code}: {response.text[:200]}")
                        break
            except Exception as e:
                print(f"[Groq Tools Exception] {model_name}: {e}")
                break

    # ── Full Fallback ──────────────────────────────────────────────────────
    fallback_reply = await call_groq_salesman(system_prompt, user_message, history)
    return fallback_reply, None


async def _groq_spoken_response(
    messages: List[Dict[str, Any]],
    headers: Dict[str, str],
    preferred_model: str,
) -> str:
    """
    Second Groq call: generates the spoken reply after tool result is known.
    No tools parameter — pure text generation, max 80 tokens.
    """
    for model_name in [preferred_model, FALLBACK_MODEL]:
        payload = {
            "model": model_name,
            "messages": messages,
            "max_tokens": 80,
            "temperature": 0.5,
        }
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        GROQ_API_URL, json=payload, headers=headers
                    )
                    if response.status_code == 200:
                        content = response.json()["choices"][0]["message"]["content"].strip()
                        return clean_for_speech(content)
                    elif response.status_code == 429:
                        await asyncio.sleep(1.2)
                        continue
                    else:
                        break
            except Exception:
                break

    return "Main aap ki request process kar raha hoon. Koi aur sawaal ho to zaroor poochein."

