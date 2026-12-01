import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.addressedness_service import addressedness_service, AddressednessClassification


async def run_tests():
    print("=" * 60, flush=True)
    print("  TESTING ADDRESSEDNESS & CONVERSATION AWARENESS SERVICE", flush=True)
    print("=" * 60, flush=True)

    # 1. Direct Commerce Inquiries (Should RESPOND)
    direct_queries = [
        "Kya aap ke paas suit available hai?",
        "What products do you have in stock?",
        "Assalam-o-Alaikum, mujhe lawn suit dekhna hai",
        "Pehla wala kitne ka hai?",
        "Do you provide cash on delivery?",
        "Koi sasta kapra show karein",
    ]

    for q in direct_queries:
        res = await addressedness_service.evaluate_addressedness(q, store_name="sohaibcloth")
        print(f"[DIRECT] \"{q}\" -> {res.classification.value} (Score: {res.addressedness_score}, Action: {res.action})", flush=True)
        assert res.classification == AddressednessClassification.DIRECTED_TO_AGENT
        assert res.action in ["RESPOND", "RESUME_CONTEXT"]

    # 2. Side-talk / Background Conversations without prior active turns (Should STAY_SILENT)
    side_talk_queries = [
        "Bhai chai le aao",
        "Mama ko bolo phone uthayein",
        "Yaar sun TV band kar de",
        "Abbu ko bolo meeting chal rahi hai",
    ]

    session_id = "test-session-123"
    for st in side_talk_queries:
        res = await addressedness_service.evaluate_addressedness(st, store_name="sohaibcloth", session_id=session_id)
        print(f"[SIDE-TALK-SILENT] \"{st}\" -> {res.classification.value} (Score: {res.addressedness_score}, Action: {res.action})", flush=True)
        assert res.classification == AddressednessClassification.SIDE_CONVERSATION
        assert res.action == "STAY_SILENT"

    # 2b. Side-talk during active ongoing conversation (Should ASK_CLARIFICATION: "Sir, kya aap mujhse mukhatab hain?")
    active_history = [
        {"role": "user", "content": "Suit dekhna hai"},
        {"role": "assistant", "content": "Hamare paas behtareen lawn collection hai."},
    ]
    res_clarify = await addressedness_service.evaluate_addressedness(
        "Mama ko bolo phone uthayein",
        store_name="sohaibcloth",
        salesman_name="Asad",
        session_id=session_id,
        history=active_history,
    )
    print(f"[SIDE-TALK-CLARIFY] -> {res_clarify.classification.value} (Action: {res_clarify.action})", flush=True)
    assert res_clarify.classification == AddressednessClassification.SIDE_CONVERSATION
    assert res_clarify.action == "ASK_CLARIFICATION"

    # 2c. Direct Salesman Name Vocative (Should recognize with 0.98 score)
    res_name = await addressedness_service.evaluate_addressedness(
        "Asad bhai suit ki price kitni hai?",
        store_name="sohaibcloth",
        salesman_name="Asad",
        session_id=session_id,
    )
    print(f"[SALESMAN-NAME] -> Action: {res_name.action}, Score: {res_name.addressedness_score}", flush=True)
    assert res_name.classification == AddressednessClassification.DIRECTED_TO_AGENT
    assert res_name.addressedness_score >= 0.98

    # 3. Conversational Resumption (After side-talk, user addresses AI again)
    res_resume = await addressedness_service.evaluate_addressedness(
        "Acha salesman bhai, ab suit dikhao",
        store_name="sohaibcloth",
        session_id=session_id,
    )
    print(f"[RESUME] \"Acha salesman bhai, ab suit dikhao\" -> Action: {res_resume.action}", flush=True)
    assert res_resume.classification == AddressednessClassification.DIRECTED_TO_AGENT
    assert res_resume.action == "RESUME_CONTEXT"

    # 4. Incomplete Thoughts (Should HOLD_TURN)
    incomplete_queries = [
        "Mujhe aik khadar suit chahiye aur...",
        "I was thinking about the price but...",
    ]

    for inc in incomplete_queries:
        res = await addressedness_service.evaluate_addressedness(inc, store_name="sohaibcloth")
        print(f"[INCOMPLETE] \"{inc}\" -> {res.classification.value} (Action: {res.action})", flush=True)
        assert res.classification == AddressednessClassification.INCOMPLETE_OR_PAUSE
        assert res.action == "HOLD_TURN"

    # 5. Explicit Stop / Hold Commands (Should HOLD_TURN / STAY_SILENT with 0 words spoken)
    hold_commands = [
        "wait",
        "wait karo",
        "wait please",
        "ruko",
        "ruko zara",
        "stop",
        "chup",
        "chup raho",
        "ek minute",
        "hold on",
        "bas",
        "bas karo",
    ]

    for cmd in hold_commands:
        res = await addressedness_service.evaluate_addressedness(cmd, store_name="sohaibcloth")
        print(f"[HOLD/STOP] \"{cmd}\" -> {res.classification.value} (Action: {res.action})", flush=True)
        assert res.classification == AddressednessClassification.INCOMPLETE_OR_PAUSE
        assert res.action == "HOLD_TURN"

    # 6. Customer Name Extraction in Session Context
    from app.services.conversation_context_service import conversation_context_service
    import uuid

    dummy_store_id = uuid.uuid4()
    sess_id = f"test-name-{uuid.uuid4().hex[:6]}"
    ctx = conversation_context_service.create_or_get_context(sess_id, dummy_store_id, "sohaibcloth")

    # Initial AI asks for name
    conversation_context_service.add_user_message(sess_id, "Assalam-o-Alaikum", store_slug="sohaibcloth")
    asst_m = conversation_context_service.start_assistant_message(sess_id, store_slug="sohaibcloth")
    conversation_context_service.complete_assistant_message(
        sess_id,
        asst_m.message_id,
        "Walaikum Assalam! Main aap ka naam jaan sakta hoon?",
        store_slug="sohaibcloth"
    )

    # Customer responds with their name: "Mera naam Bilal hai"
    conversation_context_service.add_user_message(sess_id, "Mera naam Bilal hai", store_slug="sohaibcloth")
    print(f"[CUSTOMER-NAME] Extracted: '{ctx.customer_name}'", flush=True)
    assert ctx.customer_name == "Bilal"

    print("\n>>> ALL ADDRESSEDNESS & CONVERSATION TESTS PASSED (100% SUCCESS) <<<", flush=True)


if __name__ == "__main__":
    asyncio.run(run_tests())
