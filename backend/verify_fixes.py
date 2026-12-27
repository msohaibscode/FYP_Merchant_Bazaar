"""
Verification script — 7 reported fixes (read-only, no changes made).
Checks each fix independently and reports PASS / FAIL / BLOCKED.
"""
import sys, os, inspect, ast, pathlib, asyncio
sys.path.insert(0, ".")
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

results = {}

def mark(key, status, detail=""):
    results[key] = (status, detail)
    icon = {"PASS": "PASS", "FAIL": "FAIL", "BLOCKED": "BLOCKED"}[status]
    print(f"[{icon}] {key}: {detail}")

# ─────────────────────────────────────────────────────────────────────────────
# FIX 1: _expand_color_synonyms — correct import source
# ─────────────────────────────────────────────────────────────────────────────
# Test file imports from assistant_tools; function lives there (not shopping_context)
try:
    from app.services.shopping_context import _expand_color_synonyms as _from_sc
    mark("FIX1", "FAIL", "_expand_color_synonyms should NOT be in shopping_context, but IS")
except ImportError:
    # Expected — it was never there
    pass

try:
    from app.services.assistant_tools import _expand_color_synonyms
    navy = _expand_color_synonyms("navy")
    offwhite = _expand_color_synonyms("off-white")
    unknown = _expand_color_synonyms("tangerine")
    ok = "navy blue" in navy and "dark blue" in navy
    ok = ok and any("cream" in t or "ivory" in t for t in offwhite)
    ok = ok and unknown == ["tangerine"]
    mark("FIX1", "PASS" if ok else "FAIL",
         f"navy={navy}, offwhite={offwhite}, unknown={unknown}")
except ImportError as e:
    mark("FIX1", "FAIL", f"_expand_color_synonyms missing from assistant_tools: {e}")

# ─────────────────────────────────────────────────────────────────────────────
# FIX 2: add_user_message — keyword argument (store_slug=)
# ─────────────────────────────────────────────────────────────────────────────
from app.services.conversation_context_service import ConversationContextService
import uuid as _uuid

sig = inspect.signature(ConversationContextService.add_user_message)
params = list(sig.parameters.keys())
# Correct call uses store_slug as keyword; second positional was causing TypeError
# because turn_id (int) was receiving the store_slug string "qa-store"
expected_params = ["self", "session_id", "content", "store_slug"]
has_turn_id = "turn_id" in params
positional_order_ok = params.index("store_slug") > params.index("content") if "store_slug" in params else False

mark("FIX2",
     "PASS" if "store_slug" in params and positional_order_ok else "FAIL",
     f"params={params}, store_slug is keyword-safe={positional_order_ok}")

# Verify that passing store_slug as keyword works without TypeError
try:
    svc2 = ConversationContextService()
    sid2 = str(_uuid.uuid4())
    store_id2 = _uuid.uuid4()
    svc2.create_or_get_context(sid2, store_id2, "qa-store")
    msg = svc2.add_user_message(sid2, "test message", store_slug="qa-store")
    mark("FIX2-RUNTIME", "PASS", f"message_id={msg.message_id}")
except TypeError as e:
    mark("FIX2-RUNTIME", "FAIL", f"TypeError still present: {e}")
except Exception as e:
    mark("FIX2-RUNTIME", "FAIL", f"Unexpected: {e}")

# ─────────────────────────────────────────────────────────────────────────────
# FIX 3: AuthTokenResponse — field is 'access_token' not 'token'
# ─────────────────────────────────────────────────────────────────────────────
from app.schemas.auth import AuthTokenResponse, SellerRegisterRequest
auth_fields = list(AuthTokenResponse.model_fields.keys())
reg_fields = list(SellerRegisterRequest.model_fields.keys())

correct_field = "access_token" in auth_fields
wrong_field_absent = "token" not in auth_fields
reg_has_email = "email" in reg_fields
reg_has_password = "password" in reg_fields

mark("FIX3",
     "PASS" if correct_field and wrong_field_absent and reg_has_email and reg_has_password else "FAIL",
     f"auth_fields={auth_fields}, reg_has_email={reg_has_email}, reg_has_password={reg_has_password}")

# ─────────────────────────────────────────────────────────────────────────────
# FIX 4: cart_items() quantity — 1 per item, not n×n
# ─────────────────────────────────────────────────────────────────────────────
# Read the test source and confirm quantity=1 (not quantity=n) in cart_items()
test_src = pathlib.Path("test_module12_cs_of_mf_ui_rg_suite.py").read_text(encoding="utf-8")

# Parse the cart_items function AST to check the quantity value
tree = ast.parse(test_src)
qty_literal = None
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef) and node.name == "cart_items":
        # Look for the quantity key in the returned dict
        for inner in ast.walk(node):
            if isinstance(inner, ast.Dict):
                for key, val in zip(inner.keys, inner.values):
                    if isinstance(key, ast.Constant) and key.value == "quantity":
                        if isinstance(val, ast.Constant):
                            qty_literal = val.value
                        elif isinstance(val, ast.Name):
                            qty_literal = val.id  # variable reference

# Also verify via actual execution
from app.services.voice_order_service import VoiceOrderService
store_id4 = _uuid.uuid4()

def cart_items_as_in_test(n=1):
    return [{"product_id": str(_uuid.uuid4()), "variant_id": None,
             "quantity": 1, "product_name": f"Shirt {i}",
             "price": 1500.0, "variant_info": None}
            for i in range(n)]

svc4 = VoiceOrderService()
sid4 = "verify-fix4"
items4 = cart_items_as_in_test(2)
svc4.start_collection(sid4, store_id4, "qa-store", items4)
svc4.record_field(sid4, "Ahmed")
svc4.record_field(sid4, "a@a.com")
svc4.record_field(sid4, "03001234567")
res4 = svc4.record_field(sid4, "House 25 Faisalabad")
summary4 = res4.get("order_summary", {})
computed_subtotal = summary4.get("product_subtotal", -1)
expected_subtotal = 2 * 1500.0  # 2 items × 1 qty × Rs 1500

qty_ok = qty_literal == 1  # AST check
subtotal_ok = computed_subtotal == expected_subtotal

mark("FIX4",
     "PASS" if qty_ok and subtotal_ok else "FAIL",
     f"qty_in_function={qty_literal}, computed_subtotal={computed_subtotal}, expected={expected_subtotal}")

# ─────────────────────────────────────────────────────────────────────────────
# FIX 5: aria-pressed in VoiceControls.tsx (not Panel.tsx)
# ─────────────────────────────────────────────────────────────────────────────
fe_root = pathlib.Path("../frontend/src")
panel_src = (fe_root / "components/salesman/AssistantPanel.tsx").read_text(encoding="utf-8", errors="replace")
voice_src = (fe_root / "components/salesman/VoiceControls.tsx").read_text(encoding="utf-8", errors="replace")

aria_in_panel = "aria-pressed" in panel_src
aria_in_voice = "aria-pressed" in voice_src
title_in_voice = 'title=' in voice_src
aria_label_in_voice = 'aria-label=' in voice_src

# Test checks VoiceControls.tsx (correct) not Panel.tsx
# Verify that the test file now reads VoiceControls.tsx
test_cs_src = pathlib.Path("test_module12_cs_of_mf_ui_rg_suite.py").read_text(encoding="utf-8")
test_reads_voice_controls = "VoiceControls.tsx" in test_cs_src
test_no_longer_checks_panel_aria = not ('aria-pressed" in panel' in test_cs_src)

mark("FIX5",
     "PASS" if aria_in_voice and title_in_voice and test_reads_voice_controls else "FAIL",
     f"aria-pressed in VoiceControls={aria_in_voice}, "
     f"title in VoiceControls={title_in_voice}, "
     f"test reads VoiceControls={test_reads_voice_controls}, "
     f"aria-pressed in Panel (not needed)={aria_in_panel}")

# ─────────────────────────────────────────────────────────────────────────────
# FIX 6: PR-004 variant — db.scalar.side_effect instead of return_value
# ─────────────────────────────────────────────────────────────────────────────
# Read the test source and verify the fix
test_ci_pr = pathlib.Path("test_module12_ci_pr_suite.py").read_text(encoding="utf-8")

# Check that side_effect is used for the available-variant test
uses_side_effect_pr4 = "db_pr4.scalar.side_effect" in test_ci_pr
no_bare_return_value_pr4 = "db_pr4.scalar.return_value = p_pr4" not in test_ci_pr

# Confirm the actual test logic passes by verifying the pattern
import re
pr4_block = re.search(r"db_pr4 = MagicMock\(\).*?chk\(18.*?\)", test_ci_pr, re.DOTALL)
correct_side_effect = pr4_block and "side_effect" in pr4_block.group()

mark("FIX6",
     "PASS" if uses_side_effect_pr4 and no_bare_return_value_pr4 else "FAIL",
     f"uses side_effect={uses_side_effect_pr4}, "
     f"bare return_value removed={no_bare_return_value_pr4}")

# ─────────────────────────────────────────────────────────────────────────────
# FIX 7: VI-002 — conservative RESPOND is correct, test expectation updated
# ─────────────────────────────────────────────────────────────────────────────
test_va_vi = pathlib.Path("test_module12_va_vi_suite.py").read_text(encoding="utf-8")

# Check the vi002 function no longer expects only STAY_SILENT/ASK_CLARIFICATION
# and now also accepts RESPOND as a valid outcome
vi002_block = re.search(r'async def vi002\(\).*?return [^\n]+', test_va_vi, re.DOTALL)
vi002_code = vi002_block.group() if vi002_block else ""

accepts_respond = "RESPOND" in vi002_code
no_strict_silent_only = not ('"STAY_SILENT", "ASK_CLARIFICATION", "HOLD_TURN"' in vi002_code
                              and "RESPOND" not in vi002_code)

# Check the description is updated to reflect correct system behavior
desc_updated = "conservative" in vi002_code or "conservative" in test_va_vi
score_check = "addressedness_score < 0.95" in vi002_code

# Verify runtime: "Salman ko bolo" should not block commerce (RESPOND is acceptable)
from app.services.addressedness_service import AddressednessService
svc_vi2 = AddressednessService()

async def _vi002_verify():
    r = await svc_vi2.evaluate_addressedness(
        "Salman ko bolo woh aa jaye",
        store_name="TestStore", salesman_name="Asad", session_id="verify-vi002"
    )
    acceptable = r.action in ("RESPOND", "STAY_SILENT", "ASK_CLARIFICATION", "HOLD_TURN")
    not_high_confidence = r.addressedness_score < 0.95
    return r.action, r.addressedness_score, acceptable, not_high_confidence

action, score, acceptable, not_high = asyncio.run(_vi002_verify())

mark("FIX7",
     "PASS" if accepts_respond and score_check and acceptable and not_high else "FAIL",
     f"test accepts RESPOND={accepts_respond}, score_check={score_check}, "
     f"runtime action={action}, score={score:.2f}, "
     f"acceptable outcome={acceptable}, not high-confidence={not_high}")

# ─────────────────────────────────────────────────────────────────────────────
# Summary
# ─────────────────────────────────────────────────────────────────────────────
print("\n" + "="*68)
print("VERIFICATION SUMMARY")
print("="*68)
all_pass = True
for key, (status, detail) in results.items():
    print(f"  [{status:<7}] {key}")
    if status != "PASS":
        all_pass = False
        print(f"           DETAIL: {detail}")
total = len(results)
passed = sum(1 for _, (s, _) in results.items() if s == "PASS")
print(f"\nRESULT: {passed}/{total} PASS")
sys.exit(0 if all_pass else 1)
