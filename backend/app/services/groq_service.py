"""
Groq LLM service (Module 11 hardened)
======================================
Same public API as before (`clean_for_speech`, `call_groq_salesman`,
`call_groq_salesman_with_tools`) but every provider HTTP call now runs
through the centralised resilience layer:

  - shared-deadline retries with jittered backoff,
  - Retry-After awareness for 429 responses,
  - circuit breakers so provider outages fail fast instead of piling up,
  - model fallback retained (primary -> secondary),
  - per-tenant token usage recorded for cost monitoring,
  - typed ProviderUnavailable failures that callers convert to the
    text/manual fallback experience — the storefront never depends on
    the LLM being reachable.
"""

import json
import asyncio
import logging
import httpx
from typing import Any, Dict, List, Optional, Tuple

from app.config import settings
from app.services import provider_resilience
from app.services.usage_monitor import usage_monitor, PLATFORM_TENANT
from app.services.urdu_script_service import parse_display_and_tts

logger = logging.getLogger("groq_service")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "qwen/qwen3.8-27b"
FALLBACK_MODEL = "openai/gpt-oss-20b"


def get_model_pair() -> Tuple[str, ...]:
    primary = (getattr(settings, "GROQ_PRIMARY_MODEL", "") or DEFAULT_MODEL).strip()
    fallback = (getattr(settings, "GROQ_FALLBACK_MODEL", "") or FALLBACK_MODEL).strip()
    return (primary,) if fallback == primary else (primary, fallback)

_PROVIDER = "groq_llm"
_USAGE_FALLBACK_REPLY = (
    "Assalam-o-Alaikum! Welcome to our store. I am your AI sales assistant. "
    "Please explore our products, and I am here to help answer your questions!"
)


def clean_for_speech(text: str) -> str:
    """Strip markdown symbols, bold stars, hashes, and raw bullets for natural speech."""
    import re
    cleaned = re.sub(r"[*_#`~>\[\]]", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _budgets() -> Dict[str, Any]:
    timeout_s = float(getattr(settings, "PROVIDER_TIMEOUT_SECONDS", 6.0) or 6.0)
    return {
        "timeout": min(timeout_s, 6.0),
        "retries": 0,
    }


def _record_usage(context: Optional[Dict[str, Any]], data: Dict[str, Any]) -> None:
    """Records per-tenant token usage exposed by the provider, when present."""
    tenant = (context or {}).get("tenant_label") or PLATFORM_TENANT
    usage = (data or {}).get("usage") or {}
    usage_monitor.record_llm(
        tenant,
        input_tokens=int(usage.get("prompt_tokens") or 0),
        output_tokens=int(usage.get("completion_tokens") or 0),
    )


async def _post_chat(
    payload: Dict[str, Any], api_key: str
) -> Optional[httpx.Response]:
    """Single resilient provider call; returns the response or None on outage."""
    bud = _budgets()
    async with httpx.AsyncClient(timeout=bud["timeout"]) as client:
        return await provider_resilience.execute(
            _PROVIDER,
            lambda: client.post(GROQ_API_URL, json=payload, headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }),
            retries=bud["retries"],
            deadline_seconds=bud["timeout"],
        )


async def call_groq_salesman(
    system_prompt: str,
    user_message: str,
    history: Optional[List[Dict[str, str]]] = None,
) -> str:
    """Latency-budgeted spoken reply without tool calling."""
    api_key = (settings.GROQ_API_KEY or "").strip()
    if not api_key:
        return _USAGE_FALLBACK_REPLY

    truncated_history = (history or [])[-4:]
    messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    for msg in truncated_history:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_message})

    for model_name in get_model_pair():
        payload = {
            "model": model_name,
            "messages": messages,
            "max_tokens": 120,
            "temperature": 0.6,
        }
        try:
            response = await _post_chat(payload, api_key)
        except provider_resilience.ProviderUnavailable as exc:
            logger.warning(f"[Groq Outage] model={model_name} category={exc.category}")
            continue
        if response is None:
            continue
        if response.status_code == 200:
            data = response.json()
            usage_monitor.record_llm(PLATFORM_TENANT, 0, 0)
            _record_usage({"tenant_label": PLATFORM_TENANT}, data)
            content = data["choices"][0]["message"]["content"].strip()
            display_text, _ = parse_display_and_tts(content, language="ur-PK")
            return clean_for_speech(display_text)
        logger.warning(f"[Groq Error] model={model_name} status={response.status_code}")

    return "Welcome to our store! Feel free to ask about any product or policy."


async def generate_natural_wording(
    system_prompt: str,
    user_message: str,
    directive: str,
    fallback_reply: str,
    history: Optional[List[Dict[str, str]]] = None,
    language: str = "ur-PK",
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str, bool]:
    """
    Deterministic code intent + Groq LLM natural wording wrapper.
    Code decides exact action/DB payload; Groq generates crisp 1-2 sentence Roman Urdu
    or English salesman phrasing obeying `directive`. Degrades cleanly to `fallback_reply`
    only if Groq API key is unset or provider is unavailable.
    """
    from app.services.urdu_script_service import roman_urdu_to_urdu_script

    is_english = bool(language and "en" in language.lower())
    api_key = (settings.GROQ_API_KEY or "").strip()
    if not api_key:
        fb_tts = fallback_reply if is_english else roman_urdu_to_urdu_script(fallback_reply)
        return fallback_reply, fb_tts, False

    truncated_history = (history or [])[-4:]
    wording_system = (
        f"{system_prompt}\n\n"
        f"[MANDATORY RESPONSE INSTRUCTION — FOLLOW STRICTLY]\n"
        f"{directive}\n"
        f"Reply in 1 to 2 short, warm, natural {'English' if is_english else 'Roman Urdu'} sentences. "
        f"Ask ONLY ONE question. Never invent prices/discounts/policies and never repeat Assalam-o-Alaikum."
    )
    messages: List[Dict[str, Any]] = [{"role": "system", "content": wording_system}]
    for msg in truncated_history:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_message})

    for model_name in get_model_pair():
        payload = {
            "model": model_name,
            "messages": messages,
            "max_tokens": 420,
            "temperature": 0.45,
        }
        try:
            response = await _post_chat(payload, api_key)
        except provider_resilience.ProviderUnavailable as exc:
            logger.warning(f"[GroqWording] outage model={model_name} category={exc.category}")
            continue
        if response is None:
            continue
        if response.status_code != 200:
            logger.warning(f"[GroqWording] model={model_name} status={response.status_code}")
            continue
        data = response.json()
        _record_usage(context or {}, data)
        raw_content = ((data["choices"][0]["message"].get("content")) or "").strip()
        if not raw_content:
            continue
        disp, tts_t = parse_display_and_tts(raw_content, language=language or "ur-PK")
        clean_disp = clean_for_speech(disp)
        if clean_disp:
            logger.info("[GroqWording] model=%s used_llm=True reply=%s", model_name, clean_disp[:120])
            clean_tts = clean_for_speech(tts_t) or (clean_disp if is_english else roman_urdu_to_urdu_script(clean_disp))
            return clean_disp, clean_tts, True

    fb_tts = fallback_reply if is_english else roman_urdu_to_urdu_script(fallback_reply)
    return fallback_reply, fb_tts, False


async def call_groq_salesman_with_tools(
    system_prompt: str,
    user_message: str,
    history: Optional[List[Dict[str, str]]] = None,
    tool_executor_context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, Any]:
    """Backward-compatible wrapper returning (display_reply, tool_payload)."""
    display_reply, _, tool_payload = await call_groq_salesman_with_tools_bilingual(
        system_prompt=system_prompt,
        user_message=user_message,
        history=history,
        tool_executor_context=tool_executor_context,
    )
    return display_reply, tool_payload


async def call_groq_salesman_with_tools_bilingual(
    system_prompt: str,
    user_message: str,
    history: Optional[List[Dict[str, str]]] = None,
    tool_executor_context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str, Any]:
    """
    Tool-calling flow returning `(display_reply, tts_text, tool_payload)`.
    `display_reply` stays Roman Urdu (or English), while `tts_text` is Urdu script
    for `ur-PK` so Edge-TTS pronounces replies naturally.
    """
    from app.services.assistant_tools import TOOL_SCHEMAS, execute_tool, build_tool_call_payload

    language = str((tool_executor_context or {}).get("language") or "ur-PK")
    api_key = (settings.GROQ_API_KEY or "").strip()
    if not api_key:
        fallback = await call_groq_salesman(system_prompt, user_message, history)
        _, fallback_tts = parse_display_and_tts(fallback, language=language)
        return fallback, clean_for_speech(fallback_tts), None

    truncated_history = (history or [])[-4:]
    messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    for msg in truncated_history:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_message})

    bud = _budgets()

    for model_name in get_model_pair():
        payload = {
            "model": model_name,
            "messages": messages,
            "tools": TOOL_SCHEMAS,
            "tool_choice": "auto",
            "max_tokens": 450,
            "temperature": 0.3,
        }
        try:
            response = await _post_chat(payload, api_key)
        except provider_resilience.ProviderUnavailable as exc:
            logger.warning(f"[Groq Tools Outage] model={model_name} category={exc.category}")
            continue
        if response is None:
            continue
        if response.status_code != 200:
            logger.warning(f"[Groq Tools Error] model={model_name} status={response.status_code}")
            continue

        data = response.json()
        _record_usage(tool_executor_context or {}, data)
        choice = data["choices"][0]
        message_obj = choice.get("message", {})
        tool_calls = message_obj.get("tool_calls")

        if choice.get("finish_reason") == "tool_calls" and tool_calls:
            first_call = tool_calls[0]
            tool_name = first_call.get("function", {}).get("name", "")
            raw_args = first_call.get("function", {}).get("arguments", "{}")
            tool_id = first_call.get("id", "call_0")
            try:
                tool_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except json.JSONDecodeError:
                tool_args = {}

            tool_result: Dict[str, Any] = {}
            if tool_executor_context:
                tool_result = execute_tool(tool_name, tool_args, tool_executor_context)
                usage_monitor.record_tool(
                    (tool_executor_context.get("tenant_label") or PLATFORM_TENANT)
                )

            tool_payload = build_tool_call_payload(
                tool_name, tool_result, (tool_executor_context or {}).get("store_slug", "")
            )

            tool_result_summary = json.dumps(tool_result, default=str)[:800]
            messages_with_result = messages + [
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": tool_id,
                        "type": "function",
                        "function": {"name": tool_name, "arguments": raw_args},
                    }],
                },
                {"role": "tool", "tool_call_id": tool_id, "content": tool_result_summary},
            ]
            raw_spoken = await _spoken_response(messages_with_result, api_key, model_name, bud)
            display_reply, tts_text = parse_display_and_tts(raw_spoken, language=language)
            clean_disp = clean_for_speech(display_reply)
            if not clean_disp and tool_payload is not None:
                if getattr(tool_payload, "product", None):
                    p = tool_payload.product
                    pname = p.get("name", "yeh item")
                    pprice = p.get("price")
                    clean_disp = (
                        f"Sir yeh check karein, {pname} bohot pyaari choice hai, price bhi munasib hai sirf Rs {int(round(float(pprice)))}. Kaisi lagi aap ko?"
                        if pprice is not None
                        else f"Sir yeh check karein, {pname} bohot pyaari choice hai. Kya aap ko yeh style pasand aaya?"
                    )
                elif tool_payload.action == "show_all_products":
                    clean_disp = "Ji bilkul sir, hamari poori collection aap ke saamne hazir hai. Batayein kaun si cheez dekhna pasand karein ge?"
                else:
                    clean_disp = "Ji bilkul sir, yeh check karein aur batayein kaisa laga?"
                _, tts_text = parse_display_and_tts(clean_disp, language=language)
            return clean_disp, clean_for_speech(tts_text), tool_payload

        content_text = (message_obj.get("content") or "").strip()
        if content_text:
            display_reply, tts_text = parse_display_and_tts(content_text, language=language)
            return clean_for_speech(display_reply), clean_for_speech(tts_text), None

    raise provider_resilience.ProviderUnavailable(
        "All Groq models unavailable or rate-limited for salesman turn.",
        category="LLM_PROVIDER_UNAVAILABLE",
    )


async def _spoken_response(
    messages: List[Dict[str, Any]],
    api_key: str,
    preferred_model: str,
    budgets: Dict[str, Any],
) -> str:
    """Resilient second-pass reply generation (text only)."""
    fallback_m = get_model_pair()[-1]
    candidates = (preferred_model,) if fallback_m == preferred_model else (preferred_model, fallback_m)
    for model_name in candidates:
        payload = {
            "model": model_name,
            "messages": messages,
            "max_tokens": 420,
            "temperature": 0.6,
        }
        try:
            response = await _post_chat(payload, api_key)
        except provider_resilience.ProviderUnavailable as exc:
            logger.warning(f"[Groq Spoken Outage] category={exc.category}")
            continue
        if response is None:
            continue
        if response.status_code == 200:
            data = response.json()
            _record_usage({"tenant_label": PLATFORM_TENANT}, data)
            txt = (data["choices"][0]["message"].get("content") or "").strip()
            if txt:
                return txt
            logger.warning(f"[Groq Spoken Empty] model={model_name} returned empty content; trying fallback.")

    return ""
