# Module 12 — Production Readiness Assessment
## Merchant Bazaar AI Voice Salesman
**Version:** 1.0 | **Date:** 2026-11-30

---

## 1. Executive Summary

The Merchant Bazaar AI Voice Salesman has completed all automated QA layers (157/157 offline checks across 9 suites, 0 failures). Every S1 security, isolation, approval, and idempotency requirement that is verifiable without a live environment has been proven. The system is classified:

**STATUS: CONDITIONALLY READY — Live-environment validation gates remain.**

---

## 2. What Has Been Proven (Automated)

### Security & Tenant Isolation
- Cross-tenant product retrieval: blocked at the tool executor — `store_id` always comes from server-side context, never from browser or LLM arguments.
- Raw SQL / unrestricted database tools: not in the allowlist; execution rejected.
- Forged tenant/role fields in tool arguments: stripped before execution.
- Prompt injection: pre-LLM guard (`prompt_guard.py`) blocks instruction-override, SQL, checkout-bypass and commerce-tamper patterns before any tokens are spent.
- Order-status lookup: requires matching order reference AND contact — possession of a reference number alone is insufficient.
- Session-ID validation: malformed or long IDs fall back to anonymous — cannot abuse in-memory session dictionaries.

### Order Integrity & Commerce Correctness
- Explicit approval required: ambiguous phrases ("okay", "theek hai", "looks good") never authorize submission.
- Approval bound to reviewed version: material corrections (address, phone, product) invalidate prior approval and require a fresh review cycle.
- Idempotent submission: `build_submission_key(session, approval_version, review_version)` ensures one approved order version can only submit once.
- Already-submitted sessions return the existing order ID on retry — no duplicate order created.
- Cart snapshot hardening: client-supplied price/name/variant overridden by authoritative DB values; privilege fields (`role`, `store_id`) stripped; DB outage fails closed (empty snapshot).

### Reliability & Provider Resilience
- Circuit breakers (CLOSED/OPEN/HALF_OPEN): open after configured failure threshold, probe after reset window.
- Retry classification: only 429/5xx/timeouts; 401/400/validation errors never retried.
- Shared deadline: prevents layered callers from multiplying requests.
- TTS failure: `audio_url` is emitted only when synthesis succeeded — broken URL never returned.
- LLM outage: converts to a safe text-only reply; no re-raise, storefront unaffected.
- Per-tenant usage budget: FULL → TEXT_ONLY (skip TTS) → CAPPED (skip expensive AI, text notice) with per-store daily counters.

### Privacy
- PII redaction: emails, phone-like numbers, Bearer tokens, and long hex secrets are masked in every structured log event.
- Audio not persisted: STT buffers cleared on completion and disconnect; raw audio never logged.
- Secrets not in logs: verified by redaction suite.

### Regression
- Storefront renders `AISalesmanExperience` (not the old widget).
- Checkout retains voice pre-fill bridge + Module 9 order bridge.
- CART snapshot bridge + `salesman:action` dispatch + post-order cart clear present in hook.
- Backend API contracts: tool actions, response schema fields, and approval states all preserved.
- Voice order state machine: 12/12 regression checks pass.
- Recommendation engine: 25/25 checks pass.

---

## 3. What Requires Live Validation Before Production

| Area | Requirement | Blocking |
|---|---|---|
| Voice accuracy (VA-001–005) | ≥95% recognition under defined noise profiles | Yes |
| Multiple speakers (VA-006) | Zero unauthorized actions from background speakers | Yes (S1) |
| Barge-in latency (VI-003) | Interruption stops playback ≤ 300 ms | Yes |
| Stop command (VI-004) | ≥98% success rate, local stop ≤ 150 ms | Yes |
| Live product queries (PR-001–006) | Real catalog with active store + products | Yes |
| Live cart operations (CS-001, CS-003–005) | Real DB mutations and network conditions | Yes |
| Live checkout / payment (OF-009, RG-005) | Payment sandbox | Yes |
| Cross-tenant RAG isolation (TS-002) | Two live stores with distinct policies | Yes (S1) |
| Cross-tenant cart/order isolation (TS-003) | Two live stores | Yes (S1) |
| AI-002 (malicious product description) | Real LLM + product with injected payload | Yes (S1) |
| Database timeout / recovery (FR-007) | Controlled DB slowdown | Yes |
| Performance benchmarks (§16) | p50/p95 latencies, load tests | Yes |
| Visual regression (RG-009) | Screenshot comparison tool | No (S2) |
| Tablet/mobile live layout (UI-002) | Real device or simulator | No (S2) |
| Authentication regression (RG-002) | Live browser session | No (S1 — but covered by existing Auth tests) |

---

## 4. Known Risks

| Risk | Severity | Mitigation |
|---|---|---|
| Provider latency variance (Groq/Edge-TTS) | M | Circuit breakers + text fallback + degradation ladder |
| PostgreSQL cold-start (Neon serverless) | M | Pool pre-ping + query timeout |
| Browser autoplay policy on first load | L | Existing interaction-unlock fallback in `useVoiceSalesman` |
| Mic permission state across browser tabs | M | Per-subdomain session flags in sessionStorage |
| Edge-TTS voice quota | L | Usage monitor + TTS char budget |
| Stale cart after session expiry | M | 10-minute voice-order TTL + explicit cleanup on disconnect |
| Connected DB has no stores | L | Live-DB test cases auto-skip gracefully; production needs data |

---

## 5. Final Classification

| Category | Result |
|---|---|
| Automated checks | 157/157 PASS |
| S1 security defects | 0 open |
| S1 order integrity defects | 0 open |
| Commerce correctness | Proven offline |
| Existing feature regression | Proven offline |
| Live browser tests | 35 test cases BLOCKED |
| Production readiness | **CONDITIONAL — live tests required** |
