"""
Module 9 Order Assistance Test Suite — 15 Tests
==================================================
End-to-end (offline) validation of the AI Voice Salesman order assistance
pipeline described in moudule9.md:

  - Frontend cart snapshot ingestion ("CART:" history bridge)
  - Tool whitelist & tenant-argument stripping (security)
  - Order status tool: required inputs, safe failure, payload mapping
  - Voice order flow: cart-backed summary totals, masked + raw phone,
    ambiguous rejection, version-bound approval invalidation, approval
    expiry, session cleanup on disconnect

Runs fully in-process: no network, no database connection is opened.

Usage:
    cd backend
    python test_module9_order_assistance_suite.py
"""

import sys
import os
import uuid

sys.path.insert(0, ".")
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

PASS, FAIL = "PASS", "FAIL"
results = []


def chk(n, name, passed, detail=""):
    s = PASS if passed else FAIL
    results.append((n, s, name))
    print(f"[{s}] {n:02d}. {name}" + (f" | {detail}" if detail else ""))


# ── Imports (after sys.path setup) ────────────────────────────────────────────
from app.services.voice_order_service import VoiceOrderService, OrderCollectionState
from app.services.assistant_tools import TOOL_SCHEMAS, execute_tool, build_tool_call_payload

STORE_SLUG = "module9-store"
STORE_ID = uuid.uuid4()


def full_cart():
    """Cart snapshot in the exact shape the frontend CART: bridge sends."""
    return [
        {
            "product_id": str(uuid.uuid4()),
            "variant_id": str(uuid.uuid4()),
            "quantity": 2,
            "product_name": "Black Cotton Shirt",
            "price": 1500.0,
            "variant_info": "size: M",
        },
        {
            "product_id": str(uuid.uuid4()),
            "variant_id": None,
            "quantity": 1,
            "product_name": "Denim Jacket",
            "price": 3200.0,
            "variant_info": None,
        },
    ]


def run_collection(svc, sid):
    """Drives a session through name → email → phone → address."""
    svc.start_collection(sid, STORE_ID, STORE_SLUG, full_cart())
    svc.record_field(sid, "Ahmed Khan")
    svc.record_field(sid, "ahmed@example.com")
    svc.record_field(sid, "03001234567")
    return svc.record_field(sid, "House 25, Street 4, Faisalabad")


def tool_context(session_id=""):
    return {
        "store_id": STORE_ID,
        "db": None,  # offline run: DB-touching tools must fail safely
        "store_slug": STORE_SLUG,
        "session_id": session_id,
        "language": "ur-PK",
        "cart_items": [],
    }


# ── Section 1: Tool contracts & security ─────────────────────────────────────

tool_names = {t["function"]["name"] for t in TOOL_SCHEMAS}
chk(1, "Tool schemas include the full order-assistance contract set",
    {"search_products", "get_product", "get_product_variants", "check_stock",
     "add_to_cart_validate", "begin_order_collection", "collect_order_field",
     "correct_order_field", "confirm_order", "check_order_status"} <= tool_names,
    f"count={len(tool_names)}")

unknown = execute_tool("delete_order", {}, tool_context())
chk(2, "Unknown/non-allowlisted tool is rejected",
    isinstance(unknown, dict) and "error" in unknown, str(unknown.get("error"))[:60])

forged = {"store_id": "00000000-0000-0000-0000-000000000000",
          "tenant_id": "evil", "role": "admin",
          "product_id": "not-a-uuid", "quantity": 1}
res_forged = execute_tool("add_to_cart_validate", dict(forged), tool_context())
chk(3, "Tenant/role args from LLM are stripped; invalid UUID fails closed",
    res_forged.get("success") is False and res_forged.get("cart_item") is None,
    str(res_forged.get("tool")))

# Order status tool — input contracts
res_missing = execute_tool("check_order_status", {}, tool_context())
chk(4, "Order status lookup without reference+contact is refused",
    res_missing.get("found") is False and "required" in res_missing.get("detail", ""))

res_bad = execute_tool(
    "check_order_status",
    {"order_reference": "not-a-uuid", "contact": "ahmed@example.com"},
    tool_context(),
)
chk(5, "Order status lookup with invalid reference fails safely (no crash, found=False)",
    res_bad.get("found") is False and isinstance(res_bad.get("detail"), str))

res_ok = execute_tool(
    "check_order_status",
    {"order_reference": str(uuid.uuid4()), "contact": "ahmed@example.com"},
    tool_context(),
)
chk(6, "Order status lookup without a live DB returns unavailable, never fake success",
    res_ok.get("found") is False and "detail" in res_ok)

payload_status = build_tool_call_payload("check_order_status", res_ok, STORE_SLUG)
chk(7, "check_order_status maps to order_status ToolCallPayload with safe detail",
    payload_status is not None
    and payload_status.action == "order_status"
    and payload_status.order_status.get("found") is False)

res_confirm = execute_tool("confirm_order", {}, tool_context("no-such-session"))
chk(8, "confirm_order without an approved session fails closed (no order created)",
    res_confirm.get("success") is False)

# ── Section 2: Cart-backed order summary ─────────────────────────────────────

svc = VoiceOrderService()
sid = "mod9-summary"
res_addr = run_collection(svc, sid)
summary = res_addr.get("order_summary") or {}

chk(9, "Cart-backed summary computes verified totals (2×1500 + 1×3200 = 6200)",
    summary.get("product_subtotal") == 6200.0 and summary.get("total_amount") == 6200.0,
    f"subtotal={summary.get('product_subtotal')}")

chk(10, "Summary line items carry product, variant, quantity and line totals",
    len(summary.get("line_items", [])) == 2
    and summary["line_items"][0]["line_total"] == 3000.0
    and summary["line_items"][1]["product_name"] == "Denim Jacket")

chk(11, "Summary exposes masked phone for display AND raw phone for checkout pre-fill",
    summary.get("customer_phone_masked", "").endswith("4567")
    and "*" in summary.get("customer_phone_masked", "")
    and summary.get("customer_phone_raw") == "03001234567")

# ── Section 3: Approval binding & invalidation ────────────────────────────────

svc2 = VoiceOrderService()
sid2 = "mod9-approval"
run_collection(svc2, sid2)

res_amb = svc2.record_field(sid2, "looks good")
chk(12, "Ambiguous approval ('looks good') never authorizes submission",
    res_amb.get("ready_to_submit") is False
    and svc2.get_state(sid2) == "ORDER_REVIEW_READY")

# Module 8: once review summary + "Sir, order confirm kar doon?" is shown,
# natural customer confirms ("haan", "ok", "confirm", "theek hai", "kar do") succeed
for nat_phrase in ("haan", "ok", "confirm", "theek hai", "kar do"):
    svc_nat = VoiceOrderService()
    sid_nat = f"mod9-nat-{nat_phrase.replace(' ', '_')}"
    run_collection(svc_nat, sid_nat)
    # Mid-form check: before review question asked, "ok" stays rejected; after asking, accepted
    svc_nat.mark_review_question_asked(sid_nat)
    r_nat = svc_nat.record_field(sid_nat, nat_phrase)
    chk(12, f"Natural post-review confirmation '{nat_phrase}' authorizes approval",
        r_nat.get("ready_to_submit") is True
        and svc_nat.get_state(sid_nat) == "AWAITING_EXPLICIT_APPROVAL")

svc2.record_field(sid2, "confirm order")
pre_version = svc2.get_session(sid2).order_review_version
svc2.correct_field(sid2, "phone", "03211234567")
post_session = svc2.get_session(sid2)
chk(13, "Material correction after approval invalidates approval & bumps review version",
    post_session.order_review_version > pre_version
    and post_session.approval_version is None
    and svc2.get_state(sid2) == "ORDER_REVIEW_READY")

# Re-approve, then age the approval past the 5-minute window
svc2.record_field(sid2, "place my order")
aged = svc2.get_session(sid2)
aged.approval_timestamp = aged.approval_timestamp - 3600
try:
    svc2.confirm_and_submit(sid2, None, STORE_SLUG)
    chk(14, "Expired approval is rejected at the submission boundary", False,
        "confirm_and_submit should have raised")
except ValueError as exc:
    chk(14, "Expired approval is rejected at the submission boundary",
        "expired" in str(exc).lower(), str(exc)[:60])

# ── Section 4: Session lifecycle ──────────────────────────────────────────────

svc3 = VoiceOrderService()
sid3 = "mod9-lifecycle"
run_collection(svc3, sid3)
svc3.cleanup_session(sid3)
chk(15, "WebSocket disconnect cleanup removes order preparation state",
    svc3.get_session(sid3) is None and svc3.get_state(sid3) is None)

# ── Summary ───────────────────────────────────────────────────────────────────
total = len(results)
passed = sum(1 for _, s, _ in results if s == PASS)
failed = [(n, name) for n, s, name in results if s == FAIL]
print(f"\nRESULTS: {passed}/{total} PASSED")
if failed:
    print("FAILED:")
    for n, name in failed:
        print(f"  [{n:02d}] {name}")
sys.exit(0 if passed == total else 1)
