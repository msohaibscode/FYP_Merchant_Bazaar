"""
Provider Resilience Layer (Module 11)
=====================================
Centralised failure handling for every external dependency of the AI
Salesman (LLM, STT, TTS, future MCP):

  - Shared-deadline retries with exponential backoff + jitter.
  - Retry classification: only transient failures are retried
    (429 / 5xx / network / timeout). Auth, validation and other 4xx
    failures are NEVER retried, and consequential writes stay outside
    this layer's responsibility.
  - Retry-After is honoured when the provider supplies it.
  - Circuit breakers (CLOSED -> OPEN -> HALF_OPEN) stop request storms
    against a failing provider and allow controlled recovery probes.
  - A breaker trip never crashes the storefront: callers receive a typed
    ProviderUnavailable exception and serve their text/manual fallback.

Pure-python + injectable clock/sleep so the offline Module 11 suite can
verify every transition deterministically.
"""

import asyncio
import random
import time
import logging
from typing import Any, Awaitable, Callable, Dict, Optional

logger = logging.getLogger("provider_resilience")


class ProviderUnavailable(Exception):
    """Typed failure for any external provider dependency."""

    category = "PROVIDER_UNAVAILABLE"

    def __init__(self, message: str, category: Optional[str] = None):
        super().__init__(message)
        if category:
            self.category = category


class ProviderCircuitOpen(ProviderUnavailable):
    category = "PROVIDER_CIRCUIT_OPEN"


class ProviderDeadlineExceeded(ProviderUnavailable):
    category = "PROVIDER_DEADLINE_EXCEEDED"


class CircuitBreaker:
    """Three-state breaker with injectable clock for deterministic tests."""

    def __init__(
        self,
        name: str,
        failure_threshold: int = 4,
        reset_seconds: float = 30.0,
        clock: Callable[[], float] = time.time,
    ):
        self.name = name
        self.failure_threshold = max(1, int(failure_threshold))
        self.reset_seconds = float(reset_seconds)
        self.clock = clock
        self.state = "CLOSED"
        self.failures = 0
        self.opened_at: Optional[float] = None

    def _now(self) -> float:
        try:
            return float(self.clock())
        except Exception:
            return time.time()

    def allow_request(self) -> bool:
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN":
            if self.opened_at is not None and self._now() - self.opened_at >= self.reset_seconds:
                self.state = "HALF_OPEN"
                return True
            return False
        return True  # HALF_OPEN: exactly one probe is allowed

    def record_success(self) -> None:
        self.failures = 0
        self.state = "CLOSED"
        self.opened_at = None

    def record_failure(self) -> None:
        self.failures += 1
        if self.state == "HALF_OPEN" or self.failures >= self.failure_threshold:
            self.state = "OPEN"
            self.opened_at = self._now()
            logger.warning(
                f"[Breaker:{self.name}] OPEN after {self.failures} failure(s)"
            )

    def snapshot(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "state": self.state,
            "failures": self.failures,
            "reset_seconds": self.reset_seconds,
        }


class ResilienceRegistry:
    def __init__(self):
        self._breakers: Dict[str, CircuitBreaker] = {}

    def breaker(self, name: str, **kwargs) -> CircuitBreaker:
        if name not in self._breakers:
            self._breakers[name] = CircuitBreaker(name, **kwargs)
        return self._breakers[name]

    def snapshot(self) -> Dict[str, Dict[str, Any]]:
        return {name: b.snapshot() for name, b in self._breakers.items()}


registry = ResilienceRegistry()


def classify_failure(
    status_code: Optional[int] = None,
    exc: Optional[BaseException] = None,
) -> bool:
    """True only for transient, retry-safe failures."""
    if status_code is not None:
        if status_code == 429 or status_code == 408:
            return True
        if 500 <= status_code <= 599:
            return True
        return False
    if exc is not None:
        return isinstance(exc, (asyncio.TimeoutError, TimeoutError, ConnectionError, OSError))
    return False


def _jittered_backoff(base: float, attempt: int, retry_after: Optional[float]) -> float:
    if retry_after and retry_after > 0:
        return float(retry_after) + random.uniform(0, 0.25)
    delay = min(base * (2 ** attempt), 4.0)
    return delay + random.uniform(0, 0.25)


async def execute(
    name: str,
    fn: Callable[[], Awaitable[Any]],
    *,
    retries: int = 2,
    base_delay: float = 0.25,
    deadline_seconds: Optional[float] = None,
    breaker: Optional[CircuitBreaker] = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    clock: Callable[[], float] = time.time,
) -> Any:
    """
    Runs `fn` under the shared retry/breaker/deadline policy.

    - Retries at most `retries` times, only for transient failures.
    - A single deadline is shared across every attempt of THIS operation so
      layered callers cannot multiply requests indefinitely.
    - Returns the provider response object as-is (callers interpret status).
    - Raises ProviderCircuitOpen / ProviderDeadlineExceeded / ProviderUnavailable.
    """
    br = breaker or registry.breaker(name)
    if not br.allow_request():
        raise ProviderCircuitOpen(f"Circuit open for provider '{name}'.")

    started = clock()
    attempts_allowed = retries + 1
    last_exc: Optional[BaseException] = None

    for attempt in range(attempts_allowed):
        if deadline_seconds is not None and (clock() - started) >= deadline_seconds:
            raise ProviderDeadlineExceeded(
                f"Shared deadline of {deadline_seconds}s exhausted for '{name}'."
            )
        try:
            response = await fn()
            status = getattr(response, "status_code", None)
            if status is None or status < 400:
                br.record_success()
                return response
            retryable = classify_failure(status_code=status)
            if not retryable or attempt == attempts_allowed - 1:
                return response  # Caller handles permanent/provider errors.
            retry_after = _retry_after_from(response)
            delay = _jittered_backoff(base_delay, attempt, retry_after)
            if deadline_seconds is not None:
                remaining = deadline_seconds - (clock() - started)
                if remaining <= 0 or delay > remaining:
                    raise ProviderDeadlineExceeded(
                        f"Shared deadline of {deadline_seconds}s insufficient for backoff ({delay:.2f}s) on '{name}'."
                    )
            await sleep(delay)
        except ProviderUnavailable:
            raise
        except BaseException as exc:  # noqa: BLE001 - translated below
            last_exc = exc
            if not classify_failure(exc=exc) or attempt == attempts_allowed - 1:
                br.record_failure()
                raise ProviderUnavailable(
                    f"Provider '{name}' call failed: {exc}",
                    category="PROVIDER_REQUEST_FAILED",
                ) from exc
            delay = _jittered_backoff(base_delay, attempt, None)
            if deadline_seconds is not None:
                remaining = deadline_seconds - (clock() - started)
                if remaining <= 0 or delay > remaining:
                    raise ProviderDeadlineExceeded(
                        f"Shared deadline of {deadline_seconds}s insufficient for retry ({delay:.2f}s) on '{name}'."
                    ) from exc
            await sleep(delay)

    br.record_failure()
    raise ProviderUnavailable(
        f"Provider '{name}' exhausted retries" + (f": {last_exc}" if last_exc else "")
    )


def _retry_after_from(response: Any) -> Optional[float]:
    headers = getattr(response, "headers", None) or {}
    try:
        raw = headers.get("Retry-After") if hasattr(headers, "get") else None
        if raw:
            return float(raw)
    except Exception:
        pass
    return None
