"""
Per-Tenant AI Usage & Cost Monitor (Module 11)
==============================================
Tracks AI consumption attributable to each store and enforces configurable
budgets with a safe degradation ladder:

  FULL       - voice + spoken replies operate normally.
  TEXT_ONLY  - LLM replies continue, TTS generation is skipped (cost saver).
  CAPPED     - expensive AI calls stop; customers get a polite text notice
               while the storefront keeps working normally.

Counters are day-bucketed and per tenant (store slug), so one store can
never exhaust the shared budget of another. Approximate cost estimation
uses simple per-unit reference prices that the platform can retune.
"""

import time
import threading
from typing import Any, Dict

# Configurable reference prices (USD) — coarse, retunable estimates.
COST_PER_1K_LLM_TOKENS = 0.0006
COST_PER_1K_TTS_CHARS = 0.015
COST_PER_STT_MB = 0.004

# Default daily budgets (overridable per deployment through settings).
DEFAULT_DAILY_LLM_CALLS = 2000
DEFAULT_DAILY_LLM_TOKENS = 2_000_000
DEFAULT_DAILY_TTS_CHARS = 200_000
SOFT_LIMIT_RATIO = 0.8

PLATFORM_TENANT = "platform"


class UsageMonitor:
    """Thread-safe, in-memory, per-tenant usage accounting."""

    def __init__(self, clock: Any = time.time):
        self._clock = clock
        self._lock = threading.Lock()
        self._tenants: Dict[str, Dict[str, Any]] = {}

    # ── Internal ───────────────────────────────────────────────────────────
    def _bucket(self, tenant: str) -> Dict[str, Any]:
        day = time.strftime("%Y-%m-%d", time.localtime(self._clock()))
        key = tenant or PLATFORM_TENANT
        with self._lock:
            tenant_state = self._tenants.setdefault(
                key,
                {
                    "llm_calls": 0,
                    "llm_input_tokens": 0,
                    "llm_output_tokens": 0,
                    "tts_chars": 0,
                    "tts_calls": 0,
                    "stt_bytes": 0,
                    "tool_calls": 0,
                    "blocked_requests": 0,
                    "day": day,
                },
            )
            if tenant_state["day"] != day:
                # Day rollover: reset counters, keep tenant entry.
                fresh = self._tenants[key].__class__()
                fresh.update({
                    "llm_calls": 0, "llm_input_tokens": 0, "llm_output_tokens": 0,
                    "tts_chars": 0, "tts_calls": 0, "stt_bytes": 0,
                    "tool_calls": 0, "blocked_requests": 0, "day": day,
                })
                self._tenants[key] = fresh
                tenant_state = fresh
            return tenant_state

    # ── Recording API ──────────────────────────────────────────────────────
    def record_llm(self, tenant: str, input_tokens: int = 0, output_tokens: int = 0) -> None:
        bucket = self._bucket(tenant)
        with self._lock:
            bucket["llm_calls"] += 1
            bucket["llm_input_tokens"] += max(0, int(input_tokens or 0))
            bucket["llm_output_tokens"] += max(0, int(output_tokens or 0))

    def record_tts(self, tenant: str, chars: int) -> None:
        bucket = self._bucket(tenant)
        with self._lock:
            bucket["tts_calls"] += 1
            bucket["tts_chars"] += max(0, int(chars or 0))

    def record_stt(self, tenant: str, audio_bytes: int) -> None:
        bucket = self._bucket(tenant)
        with self._lock:
            bucket["stt_bytes"] += max(0, int(audio_bytes or 0))

    def record_tool(self, tenant: str) -> None:
        bucket = self._bucket(tenant)
        with self._lock:
            bucket["tool_calls"] += 1

    def record_blocked(self, tenant: str) -> None:
        bucket = self._bucket(tenant)
        with self._lock:
            bucket["blocked_requests"] += 1

    # ── Budgeting ───────────────────────────────────────────────────────────
    def limits(self, tenant: str) -> Dict[str, int]:
        try:  # Optional deployment overrides.
            from app.config import settings as app_settings
            llm_calls = getattr(app_settings, "TENANT_DAILY_LLM_CALL_LIMIT", DEFAULT_DAILY_LLM_CALLS)
            llm_tokens = getattr(app_settings, "TENANT_DAILY_LLM_TOKEN_LIMIT", DEFAULT_DAILY_LLM_TOKENS)
            tts_chars = getattr(app_settings, "TENANT_DAILY_TTS_CHAR_LIMIT", DEFAULT_DAILY_TTS_CHARS)
        except Exception:
            llm_calls, llm_tokens, tts_chars = (
                DEFAULT_DAILY_LLM_CALLS, DEFAULT_DAILY_LLM_TOKENS, DEFAULT_DAILY_TTS_CHARS,
            )
        return {
            "llm_calls": int(llm_calls),
            "llm_tokens": int(llm_tokens),
            "tts_chars": int(tts_chars),
        }

    def snapshot(self, tenant: str) -> Dict[str, Any]:
        bucket = self._bucket(tenant)
        with self._lock:
            raw = dict(bucket)
        lim = self.limits(tenant)
        total_tokens = raw["llm_input_tokens"] + raw["llm_output_tokens"]
        est_cost_usd = round(
            (total_tokens / 1000.0) * COST_PER_1K_LLM_TOKENS
            + (raw["tts_chars"] / 1000.0) * COST_PER_1K_TTS_CHARS
            + (raw["stt_bytes"] / (1024.0 * 1024.0)) * COST_PER_STT_MB,
            6,
        )
        return {**raw, "limits": lim, "estimated_cost_usd": est_cost_usd}

    def decision(self, tenant: str) -> str:
        snap = self.snapshot(tenant)
        lim = snap["limits"]
        tokens = snap["llm_input_tokens"] + snap["llm_output_tokens"]
        soft = {
            "llm_calls": lim["llm_calls"] * SOFT_LIMIT_RATIO,
            "llm_tokens": lim["llm_tokens"] * SOFT_LIMIT_RATIO,
            "tts_chars": lim["tts_chars"] * SOFT_LIMIT_RATIO,
        }
        hard = {
            "llm_calls": lim["llm_calls"],
            "llm_tokens": lim["llm_tokens"],
            "tts_chars": lim["tts_chars"],
        }
        if (
            snap["llm_calls"] >= hard["llm_calls"]
            or tokens >= hard["llm_tokens"]
            or snap["tts_chars"] >= hard["tts_chars"]
        ):
            return "CAPPED"
        if (
            snap["llm_calls"] >= soft["llm_calls"]
            or tokens >= soft["llm_tokens"]
            or snap["tts_chars"] >= soft["tts_chars"]
        ):
            return "TEXT_ONLY"
        return "FULL"


usage_monitor = UsageMonitor()
