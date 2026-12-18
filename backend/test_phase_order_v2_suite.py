"""
Voice Order Service v2 Test Suite
====================================
Tests the enhanced state machine including:
  - ORDER_REVIEW_READY state
  - AWAITING_EXPLICIT_APPROVAL gate
  - Explicit approval requirement
  - Ambiguous approval rejection
  - correct_field() invalidates approval
  - confirm_and_submit() rejects non-approved states

Usage: cd backend && python test_phase_order_v2_suite.py
"""

import sys, os, uuid
os.environ["DISABLE_SQLALCHEMY_CEXT"] = "1"
sys.path.insert(0, ".")

from app.services.voice_order_service import (
    VoiceOrderService, OrderCollectionState, _is_explicit_approval
)

PASS, FAIL = "PASS", "FAIL"
results = []


def chk(n, name, passed, detail=""):
    s = PASS if passed else FAIL
    results.append((n, s, name))
    print(f"[{s}] {n:02d}. {name}" + (f" | {detail}" if detail else ""))


def make_svc():
    return VoiceOrderService()


def sample_cart():
    return [{
        "product_id": str(uuid.uuid4()),
        "variant_id": None,
        "quantity": 2,
        "product_name": "Cotton Shirt",
        "price": 1500.0,
        "variant_info": "Size: M",
    }]


store_id = uuid.uuid4()
store_slug = "test-store"

# ── Explicit Approval Detection ──────────────────────────────────────────────
chk(1, "_is_explicit_approval: 'confirm order' returns True",
    _is_explicit_approval("confirm order"))

chk(2, "_is_explicit_approval: 'haan confirm karo' returns True",
    _is_explicit_approval("haan confirm karo"))

chk(3, "_is_explicit_approval: 'place my order' returns True",
    _is_explicit_approval("place my order"))

chk(4, "_is_explicit_approval: 'okay' returns False (ambiguous)",
    not _is_explicit_approval("okay"))

chk(5, "_is_explicit_approval: 'theek hai' returns False",
    not _is_explicit_approval("theek hai"))

chk(6, "_is_explicit_approval: 'looks good' returns False",
    not _is_explicit_approval("looks good"))

chk(7, "_is_explicit_approval: 'continue' returns False",
    not _is_explicit_approval("continue"))

chk(8, "_is_explicit_approval: 'accha' returns False",
    not _is_explicit_approval("accha"))

# ── State Machine Transitions ─────────────────────────────────────────────────
svc = make_svc()
sid = "sess-sm-01"
svc.start_collection(sid, store_id, store_slug, sample_cart())

svc.record_field(sid, "Ahmed Khan")
svc.record_field(sid, "ahmed@email.com")
svc.record_field(sid, "03001234567")
res = svc.record_field(sid, "House 25 Street 4 Faisalabad")

chk(9, "After address: state is ORDER_REVIEW_READY",
    svc.get_state(sid) == "ORDER_REVIEW_READY", f"state={svc.get_state(sid)}")

chk(10, "After address: order_summary present with totals",
    res.get("order_summary") is not None and res["order_summary"].get("total_amount") is not None,
    f"total={res.get('order_summary', {}).get('total_amount')}")

chk(11, "After address: product_subtotal = 2 * 1500 = 3000",
    res.get("order_summary", {}).get("product_subtotal") == 3000.0,
    f"subtotal={res.get('order_summary', {}).get('product_subtotal')}")

chk(12, "After address: delivery_charge = 0 (COD free)",
    res.get("order_summary", {}).get("delivery_charge") == 0.0)

chk(13, "After address: total_amount = 3000",
    res.get("order_summary", {}).get("total_amount") == 3000.0)

# ── Ambiguous response in ORDER_REVIEW_READY ──────────────────────────────────
svc2 = make_svc()
sid2 = "sess-sm-02"
svc2.start_collection(sid2, store_id, store_slug, sample_cart())
svc2.record_field(sid2, "Ali")
svc2.record_field(sid2, "ali@test.com")
svc2.record_field(sid2, "03211234567")
svc2.record_field(sid2, "Flat 5 DHA Karachi")

res_ambiguous = svc2.record_field(sid2, "okay")
chk(14, "Ambiguous 'okay' in ORDER_REVIEW_READY: ready_to_submit=False",
    res_ambiguous.get("ready_to_submit") is False, str(res_ambiguous.get("state")))
chk(15, "Ambiguous 'okay': state remains ORDER_REVIEW_READY",
    svc2.get_state(sid2) == "ORDER_REVIEW_READY")

# ── Explicit approval advances to AWAITING_EXPLICIT_APPROVAL ─────────────────
res_explicit = svc2.record_field(sid2, "confirm order")
chk(16, "Explicit 'confirm order': ready_to_submit=True",
    res_explicit.get("ready_to_submit") is True, str(res_explicit.get("state")))
chk(17, "Explicit approval: state = AWAITING_EXPLICIT_APPROVAL",
    svc2.get_state(sid2) == "AWAITING_EXPLICIT_APPROVAL")

# ── confirm_and_submit rejects wrong state ────────────────────────────────────
svc3 = make_svc()
sid3 = "sess-sm-03"
svc3.start_collection(sid3, store_id, store_slug, sample_cart())
svc3.record_field(sid3, "Zara")
svc3.record_field(sid3, "z@g.com")
svc3.record_field(sid3, "03331234567")
svc3.record_field(sid3, "Block B Gulshan")
# State is ORDER_REVIEW_READY — submit should FAIL

try:
    svc3.confirm_and_submit(sid3, None, "test-store")
    chk(18, "confirm_and_submit from ORDER_REVIEW_READY raises ValueError", False,
        "Should have raised ValueError")
except ValueError as e:
    chk(18, "confirm_and_submit from ORDER_REVIEW_READY raises ValueError",
        "explicit" in str(e).lower() or "approval" in str(e).lower(), str(e)[:80])

# ── correct_field invalidates approval ───────────────────────────────────────
svc4 = make_svc()
sid4 = "sess-sm-04"
svc4.start_collection(sid4, store_id, store_slug, sample_cart())
svc4.record_field(sid4, "Hamza")
svc4.record_field(sid4, "h@g.com")
svc4.record_field(sid4, "03451234567")
svc4.record_field(sid4, "Street 10 Lahore")
svc4.record_field(sid4, "confirm order")  # Approve
old_version = svc4.get_session(sid4).order_review_version
chk(19, "Before correction: state is AWAITING_EXPLICIT_APPROVAL",
    svc4.get_state(sid4) == "AWAITING_EXPLICIT_APPROVAL")

res_corr = svc4.correct_field(sid4, "address", "Street 20 Lahore")
chk(20, "After correct_field: approval invalidated (review_version incremented)",
    svc4.get_session(sid4).order_review_version > old_version,
    f"version {old_version} -> {svc4.get_session(sid4).order_review_version}")
chk(21, "After correct_field: state reset to ORDER_REVIEW_READY",
    svc4.get_state(sid4) == "ORDER_REVIEW_READY", f"state={svc4.get_state(sid4)}")
chk(22, "After correct_field: order_summary returned with fresh version",
    res_corr.get("order_summary") is not None and res_corr.get("field_corrected") == "address")

# ── Idempotency: SUBMITTED returns existing order_id ─────────────────────────
svc5 = make_svc()
sid5 = "sess-sm-05"
svc5.start_collection(sid5, store_id, store_slug, sample_cart())
session5 = svc5.get_session(sid5)
# Manually set to SUBMITTED state with fake order_id
session5.state = OrderCollectionState.SUBMITTED
session5.order_id = "fake-order-123"

res_idem = svc5.start_collection(sid5, store_id, store_slug, sample_cart())
chk(23, "SUBMITTED session: start_collection returns already_placed=True",
    res_idem.get("already_placed") is True and res_idem.get("order_id") == "fake-order-123")

# ── Invalid phone validation ──────────────────────────────────────────────────
svc6 = make_svc()
sid6 = "sess-sm-06"
svc6.start_collection(sid6, store_id, store_slug, sample_cart())
svc6.record_field(sid6, "Nadia")
svc6.record_field(sid6, "n@test.com")
res_bad_phone = svc6.record_field(sid6, "123")
res_good_phone = svc6.record_field(sid6, "03001234567")
chk(24, "Short phone rejected, valid phone accepted",
    res_bad_phone.get("valid") is False and res_good_phone.get("valid") is True)

# ── Phone masking in summary ──────────────────────────────────────────────────
svc7 = make_svc()
sid7 = "sess-sm-07"
svc7.start_collection(sid7, store_id, store_slug, sample_cart())
svc7.record_field(sid7, "Test User")
svc7.record_field(sid7, "t@t.com")
svc7.record_field(sid7, "03009876543")
svc7.record_field(sid7, "House 1 Islamabad")
summary = svc7.get_full_summary(sid7)
masked = summary.get("customer_phone_masked", "")
chk(25, "Phone masked in summary (last 4 digits visible, rest asterisked)",
    masked.endswith("6543") and "*" in masked, f"masked='{masked}'")

# ── Summary ───────────────────────────────────────────────────────────────────
total = len(results)
passed = sum(1 for _, s, _ in results if s == PASS)
failed = [(n, name) for n, s, name in results if s == FAIL]
print(f"\nRESULTS: {passed}/{total} PASSED")
if failed:
    print("FAILED:")
    for n, name in failed:
        print(f"  [{n:02d}] {name}")
