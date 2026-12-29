"""
Phase Voice Order Test Suite — 12 Tests
=========================================
Tests for voice_order_service.py state machine.
Runs in-process, no network required.

Usage:
    cd backend
    python test_phase_voice_order_suite.py
"""

import sys
import uuid
sys.path.insert(0, ".")
import os
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

from app.services.voice_order_service import VoiceOrderService, OrderCollectionState

PASS = "PASS"
FAIL = "FAIL"
results = []


def report(test_num: int, name: str, passed: bool, detail: str = ""):
    status = PASS if passed else FAIL
    results.append((test_num, name, status))
    marker = "OK" if passed else "X"
    print(f"  [{marker} {status}] {test_num:02d}. {name}")
    if detail:
        print(f"           -> {detail}")


def make_service() -> VoiceOrderService:
    """Fresh service instance per test to avoid state bleed."""
    return VoiceOrderService()


def sample_cart():
    return [
        {"product_id": str(uuid.uuid4()), "variant_id": None, "quantity": 2}
    ]


def run_all_tests():
    print("\n" + "=" * 60)
    print("  PHASE VOICE ORDER TEST SUITE — voice_order_service.py")
    print("=" * 60 + "\n")

    store_id = uuid.uuid4()
    store_slug = "test-store"

    # ── Test 1: start_collection creates session in COLLECTING_NAME ───────
    svc = make_service()
    sid = "sess-01"
    result = svc.start_collection(sid, store_id, store_slug, sample_cart(), "ur-PK")
    session = svc.get_session(sid)
    passed = (
        result.get("started") is True
        and result.get("next_field") == "name"
        and session is not None
        and session.state == OrderCollectionState.COLLECTING_NAME
    )
    report(1, "start_collection creates COLLECTING_NAME session", passed, str(result))

    # ── Test 2: collect name field transitions to COLLECTING_EMAIL ────────
    svc = make_service()
    sid = "sess-02"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    res = svc.record_field(sid, "Ali Ahmed")
    session = svc.get_session(sid)
    passed = (
        res.get("valid") is True
        and res.get("field_stored") == "name"
        and session.state == OrderCollectionState.COLLECTING_EMAIL
        and session.customer_name == "Ali Ahmed"
    )
    report(2, "record_field name -> transitions to COLLECTING_EMAIL", passed, str(res))

    # ── Test 3: collect email field transitions to COLLECTING_PHONE ───────
    svc = make_service()
    sid = "sess-03"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    svc.record_field(sid, "Ali Ahmed")
    res = svc.record_field(sid, "ali@example.com")
    session = svc.get_session(sid)
    passed = (
        res.get("valid") is True
        and session.state == OrderCollectionState.COLLECTING_PHONE
        and session.customer_email == "ali@example.com"
    )
    report(3, "record_field email -> transitions to COLLECTING_PHONE", passed)

    # ── Test 4: collect phone field transitions to COLLECTING_ADDRESS ─────
    svc = make_service()
    sid = "sess-04"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    svc.record_field(sid, "Ali Ahmed")
    svc.record_field(sid, "ali@example.com")
    res = svc.record_field(sid, "+92 300 1234567")
    session = svc.get_session(sid)
    passed = (
        res.get("valid") is True
        and session.state == OrderCollectionState.COLLECTING_ADDRESS
    )
    report(4, "record_field phone -> transitions to COLLECTING_ADDRESS", passed,
           f"stored_phone={session.customer_phone}")

    # ── Test 5: collect address transitions to ORDER_REVIEW_READY ────────
    svc = make_service()
    sid = "sess-05"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    svc.record_field(sid, "Ali Ahmed")
    svc.record_field(sid, "ali@example.com")
    svc.record_field(sid, "03001234567")
    res = svc.record_field(sid, "House 5, DHA Phase 2, Lahore")
    session = svc.get_session(sid)
    passed = (
        res.get("valid") is True
        and session.state == OrderCollectionState.ORDER_REVIEW_READY
        and "order_summary" in res
    )
    report(5, "record_field address -> transitions to ORDER_REVIEW_READY with summary", passed)

    # ── Test 6: ORDER_REVIEW_READY: ambiguous reply blocked, explicit ok ──
    svc = make_service()
    sid = "sess-06"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    svc.record_field(sid, "Ali Ahmed")
    svc.record_field(sid, "ali@example.com")
    svc.record_field(sid, "03001234567")
    svc.record_field(sid, "House 5 DHA Lahore")
    res_ambiguous = svc.record_field(sid, "okay")
    res = svc.record_field(sid, "haan confirm karo")
    session = svc.get_session(sid)
    passed = (
        res_ambiguous.get("ready_to_submit") is False
        and res.get("ready_to_submit") is True
        and session.state == OrderCollectionState.AWAITING_EXPLICIT_APPROVAL
    )
    report(6, "ORDER_REVIEW_READY: ambiguous blocked; explicit approval advances gate", passed, str(res))

    # ── Test 7: get_summary returns all 4 fields ──────────────────────────
    svc = make_service()
    sid = "sess-07"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    svc.record_field(sid, "Zara Malik")
    svc.record_field(sid, "zara@gmail.com")
    svc.record_field(sid, "03211234567")
    svc.record_field(sid, "Flat 12 Gulshan Karachi")
    summary = svc.get_summary(sid)
    passed = (
        summary is not None
        and summary["customer_name"] == "Zara Malik"
        and summary["customer_email"] == "zara@gmail.com"
        and summary["delivery_address"] == "Flat 12 Gulshan Karachi"
    )
    report(7, "get_summary returns all 4 collected fields", passed)

    # ── Test 8: cancel_collection sets state to CANCELLED ─────────────────
    svc = make_service()
    sid = "sess-08"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    svc.cancel_collection(sid)
    session = svc.get_session(sid)
    res = svc.record_field(sid, "Ali")
    passed = (
        session.state == OrderCollectionState.CANCELLED
        and res.get("valid") is False
    )
    report(8, "cancel_collection sets CANCELLED; subsequent record_field fails", passed)

    # ── Test 9: invalid email validation ──────────────────────────────────
    svc = make_service()
    sid = "sess-09"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    svc.record_field(sid, "Test User")
    res_bad = svc.record_field(sid, "not_an_email")
    res_good = svc.record_field(sid, "valid@email.com")
    passed = (
        res_bad.get("valid") is False
        and "retry_prompt" in res_bad
        and res_good.get("valid") is True
    )
    report(9, "invalid email fails, valid email succeeds", passed,
           f"bad={res_bad.get('error')}")

    # ── Test 10: invalid phone validation ─────────────────────────────────
    svc = make_service()
    sid = "sess-10"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    svc.record_field(sid, "Test User")
    svc.record_field(sid, "user@test.com")
    res_bad = svc.record_field(sid, "123")  # too short
    res_good = svc.record_field(sid, "03001234567")
    passed = (
        res_bad.get("valid") is False
        and "retry_prompt" in res_bad
        and res_good.get("valid") is True
    )
    report(10, "invalid phone fails, valid phone succeeds", passed,
           f"bad={res_bad.get('error')}")

    # ── Test 11: idempotency — SUBMITTED session returns existing order_id ─
    svc = make_service()
    sid = "sess-11"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    # Manually set state to SUBMITTED with a fake order_id
    session = svc.get_session(sid)
    session.state = OrderCollectionState.SUBMITTED
    session.order_id = "fake-order-uuid-11"
    # Calling start_collection again should return already_placed=True
    res = svc.start_collection(sid, store_id, store_slug, sample_cart())
    passed = (
        res.get("started") is False
        and res.get("already_placed") is True
        and res.get("order_id") == "fake-order-uuid-11"
    )
    report(11, "SUBMITTED session: start_collection returns already_placed=True", passed,
           str(res))

    # ── Test 12: cleanup_session removes session ───────────────────────────
    svc = make_service()
    sid = "sess-12"
    svc.start_collection(sid, store_id, store_slug, sample_cart())
    assert svc.get_session(sid) is not None, "Session should exist"
    svc.cleanup_session(sid)
    passed = svc.get_session(sid) is None
    report(12, "cleanup_session removes session from memory", passed)

    # ── Summary ───────────────────────────────────────────────────────────
    total = len(results)
    passed_count = sum(1 for _, _, s in results if s == PASS)
    failed = [(n, name) for n, name, s in results if s == FAIL]

    print("\n" + "-" * 60)
    print(f"  RESULTS: {passed_count} PASSED / {total - passed_count} FAILED (Total {total})")
    if failed:
        print("\n  FAILED TESTS:")
        for n, name in failed:
            print(f"    [{n:02d}] {name}")
    print("-" * 60 + "\n")

    return passed_count == total


if __name__ == "__main__":
    all_passed = run_all_tests()
    sys.exit(0 if all_passed else 1)
