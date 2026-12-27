"""
Telemetry & Privacy-Aware Observability (Module 11)
===================================================
Correlation identifiers, stage-latency recording with p50/p95/p99,
structured redacted logging, safe session-id validation, and the
customer-facing error-category mapping required by the reliability spec.

Privacy rules implemented here:
  - No raw audio, tokens, or unmasked PII ever enter logs.
  - Emails, phone-like digit runs, bearer tokens and long hex secrets are
    masked by `redact()` before any structured event is emitted.
  - Customer-facing messages are separate from internal diagnostic codes.
"""

import json
import re
import time
import uuid
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger("telemetry")

# ── Error categories (structured, machine-readable) ──────────────────────────
ERROR_CATEGORIES = {
    "VOICE_INPUT_ERROR": "Voice input could not be processed.",
    "SPEECH_RECOGNITION_TIMEOUT": "Speech recognition timed out.",
    "LOW_TRANSCRIPTION_CONFIDENCE": "The spoken request was unclear.",
    "LLM_PROVIDER_UNAVAILABLE": "The assistant service is temporarily unavailable.",
    "LLM_RATE_LIMITED": "The assistant is receiving too many requests right now.",
    "TTS_GENERATION_FAILED": "Spoken replies are temporarily unavailable.",
    "AUDIO_PLAYBACK_FAILED": "Audio playback failed; showing the text reply instead.",
    "MCP_CONNECTION_FAILED": "A shopping service is temporarily unavailable.",
    "MCP_TOOL_TIMEOUT": "A shopping service took too long to respond.",
    "DATABASE_TIMEOUT": "Store data is taking longer than expected.",
    "DATABASE_CONNECTION_FAILED": "Store data is temporarily unavailable.",
    "TENANT_AUTHORIZATION_FAILED": "This request is not permitted for this store.",
    "SESSION_EXPIRED": "Your session has expired; please start again.",
    "FRONTEND_ACTION_FAILED": "The requested screen action could not complete.",
    "CART_SYNC_FAILED": "Your cart update could not be confirmed.",
    "ORDER_SUBMISSION_UNCERTAIN": "Order submission status is uncertain; verifying.",
    "RATE_LIMIT_EXCEEDED": "Too many requests. Please slow down a little.",
    "PROMPT_INJECTION_BLOCKED": "This request cannot be processed.",
    "AI_BUDGET_EXCEEDED": "AI assistance is paused for this store right now.",
}

# Session identifiers must stay opaque, bounded, and filesystem/DB-safe keys.
_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{6,}\d)")
_BEARER_RE = re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]+")
_HEX_SECRET_RE = re.compile(r"\b[a-fA-F0-9]{24,}\b")


def new_correlation_id() -> str:
    return uuid.uuid4().hex[:16]


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def validate_session_id(session_id: Optional[str]) -> bool:
    """Accepts only bounded, charset-safe ids (blocks path/injection-style keys)."""
    if not session_id or not isinstance(session_id, str):
        return False
    return bool(_SESSION_ID_RE.match(session_id))


def sanitize_session_id(session_id: Optional[str]) -> Optional[str]:
    """Returns the id when valid, else None (anonymous fallback)."""
    return session_id if validate_session_id(session_id) else None


def redact(text: Any) -> str:
    """Masks emails, phone-like numbers, bearer tokens and hex secrets."""
    value = str(text)
    value = _BEARER_RE.sub("Bearer ***", value)
    value = _EMAIL_RE.sub("***@***", value)
    value = _PHONE_RE.sub("***-***-****", value)
    value = _HEX_SECRET_RE.sub("***", value)
    return value


def customer_message(category: str) -> str:
    return ERROR_CATEGORIES.get(category, "Something went wrong. Please try again shortly.")


class LatencyRecorder:
    """Records per-stage durations for one customer request."""

    def __init__(self, clock: Optional[Any] = None):
        self._clock = clock or time.time
        self._start = self._clock()
        self._last = self._start
        self.stages: Dict[str, float] = {}

    def mark(self, stage: str) -> float:
        now = self._clock()
        duration_ms = max(0.0, (now - self._last) * 1000.0)
        self.stages[stage] = round(duration_ms, 2)
        self._last = now
        return duration_ms

    def total_ms(self) -> float:
        return round((self._clock() - self._start) * 1000.0, 2)

    def to_dict(self) -> Dict[str, Any]:
        out = dict(self.stages)
        out["total_ms"] = self.total_ms()
        return out


def percentile(samples: List[float], pct: float) -> float:
    """Nearest-rank percentile; returns 0.0 for empty input."""
    if not samples:
        return 0.0
    ordered = sorted(samples)
    rank = max(1, min(len(ordered), int(round((pct / 100.0) * len(ordered)))))
    return float(ordered[rank - 1])


def summarize_latencies(samples: List[float]) -> Dict[str, float]:
    return {
        "count": float(len(samples)),
        "p50_ms": percentile(samples, 50),
        "p95_ms": percentile(samples, 95),
        "p99_ms": percentile(samples, 99),
        "max_ms": float(max(samples)) if samples else 0.0,
    }


def log_event(category: str, **fields: Any) -> None:
    """Emits one structured, redacted JSON event line (never raw PII/audio)."""
    safe = {key: redact(value) for key, value in fields.items()}
    safe["category"] = category
    safe["ts"] = round(time.time(), 3)
    try:
        logger.info(json.dumps(safe, default=str, ensure_ascii=True))
    except Exception:
        pass
