import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.addressedness_service import addressedness_service, AddressednessClassification
from app.services.conversation_context_service import conversation_context_service

def sync_eval(coro):
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value

print("1. Testing Hold Command:")
r1 = sync_eval(addressedness_service.evaluate_addressedness("wait"))
print("Hold action:", r1.action, "Classification:", r1.classification)
assert r1.action == "HOLD_TURN"

print("2. Testing Salesman Name Match:")
r2 = sync_eval(addressedness_service.evaluate_addressedness("Asad bhai suit dikhao", salesman_name="Asad"))
print("Asad action:", r2.action, "Score:", r2.addressedness_score)
assert r2.action == "RESPOND"
assert r2.addressedness_score >= 0.98

print("3. Testing Side Talk without history:")
r3 = sync_eval(addressedness_service.evaluate_addressedness("Mama ko bolo phone uthayein", session_id="s1"))
print("Side talk silent action:", r3.action)
assert r3.action == "STAY_SILENT"

print("4. Testing Side Talk with ongoing conversation:")
history = [
    {"role": "user", "content": "Suit dekhna hai"},
    {"role": "assistant", "content": "Hamare paas behtareen collection hai."},
]
r4 = sync_eval(addressedness_service.evaluate_addressedness("Mama ko bolo phone uthayein", session_id="s1", history=history))
print("Side talk clarify action:", r4.action)
assert r4.action == "ASK_CLARIFICATION"

print("5. Testing Customer Name Extraction:")
import uuid
sess = f"sess-{uuid.uuid4().hex[:6]}"
ctx = conversation_context_service.create_or_get_context(sess, uuid.uuid4(), "teststore")
conversation_context_service.add_user_message(sess, "Mera naam Farhan hai", store_slug="teststore")
print("Extracted customer name:", ctx.customer_name)
assert ctx.customer_name == "Farhan"

print("\n>>> ALL 5 VOICE & REASONING VALIDATIONS PASSED (100%) <<<")
