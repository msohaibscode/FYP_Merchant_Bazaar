import asyncio
import time
import uuid
from uuid import UUID
from app.services.conversation_context_service import (
    ConversationContextService,
    MessageRole,
    MessageStatus,
)


def run_all_tests():
    print("=" * 60)
    print("  PHASE 2.7 CONVERSATION CONTEXT & SESSION SUITE")
    print("=" * 60)

    passed = 0
    failed = 0

    def record_pass(test_num: int, name: str, detail: str = ""):
        nonlocal passed
        passed += 1
        print(f"  [PASS] {test_num}. {name} -> {detail}", flush=True)

    def record_fail(test_num: int, name: str, err: str):
        nonlocal failed
        failed += 1
        print(f"  [FAIL] {test_num}. {name} -> ERROR: {err}", flush=True)

    svc = ConversationContextService()

    store_a_id = uuid.uuid4()
    store_b_id = uuid.uuid4()

    # 1. New conversation session
    try:
        sid_1 = "sess-test-01"
        ctx_1 = svc.create_or_get_context(sid_1, store_a_id, "store-alpha")
        assert ctx_1.session_id == sid_1
        assert ctx_1.store_slug == "store-alpha"
        assert ctx_1.current_turn_id == 0
        assert len(ctx_1.messages) == 0
        record_pass(1, "New Conversation Session", f"Session {sid_1} created for store-alpha")
    except Exception as e:
        record_fail(1, "New Conversation Session", str(e))

    # 2. Multiple consecutive user turns
    try:
        u1 = svc.add_user_message(sid_1, "Mujhe mobile phone chahiye.", store_slug="store-alpha")
        a1_prep = svc.start_assistant_message(sid_1, turn_id=u1.turn_id, store_slug="store-alpha")
        a1 = svc.complete_assistant_message(sid_1, a1_prep.message_id, "Aap kis budget mein dekhna chahte hain?", store_slug="store-alpha")

        time.sleep(0.01)
        u2 = svc.add_user_message(sid_1, "50,000 rupees tak.", store_slug="store-alpha")
        a2_prep = svc.start_assistant_message(sid_1, turn_id=u2.turn_id, store_slug="store-alpha")
        a2 = svc.complete_assistant_message(sid_1, a2_prep.message_id, "Is budget mein Samsung A15 aur Redmi Note 13 available hain.", store_slug="store-alpha")

        assert u1.turn_id == 1 and u2.turn_id == 2
        assert len(ctx_1.messages) == 4
        record_pass(2, "Multiple Consecutive User Turns", f"Turns 1 & 2 ordered cleanly (total messages: {len(ctx_1.messages)})")
    except Exception as e:
        record_fail(2, "Multiple Consecutive User Turns", str(e))

    # 3. Context passed correctly to the LLM
    try:
        history = svc.get_llm_history(sid_1, max_turns=6, store_slug="store-alpha")
        assert len(history) == 4
        assert history[0]["role"] == "user" and history[0]["content"] == "Mujhe mobile phone chahiye."
        assert history[1]["role"] == "assistant" and "budget" in history[1]["content"]
        assert history[2]["role"] == "user" and "50,000" in history[2]["content"]
        assert history[3]["role"] == "assistant" and "Samsung A15" in history[3]["content"]
        record_pass(3, "Context Passed Correctly to LLM", f"Generated {len(history)} formatted LLM turns")
    except Exception as e:
        record_fail(3, "Context Passed Correctly to LLM", str(e))

    # 4. Correct reference to previously discussed products
    try:
        u3 = svc.add_user_message(sid_1, "In mein se pehla wala kitne ka hai?", store_slug="store-alpha")
        history_for_turn3 = svc.get_llm_history(sid_1, max_turns=6, store_slug="store-alpha")
        # Turn 3 history must contain turn 2 assistant message mentioning Samsung A15
        contains_phone_reference = any("Samsung A15" in h["content"] for h in history_for_turn3)
        assert contains_phone_reference, "Context must preserve previously discussed phone names"
        record_pass(4, "Resolve Previously Discussed Products", "'pehla wala' contextually binds to Samsung A15 in history")
    except Exception as e:
        record_fail(4, "Resolve Previously Discussed Products", str(e))

    # 5. Interrupted assistant response
    try:
        sid_interrupt = "sess-test-interrupt"
        svc.create_or_get_context(sid_interrupt, store_a_id, "store-alpha")
        svc.add_user_message(sid_interrupt, "Mujhe details batao.", store_slug="store-alpha")
        asst_msg = svc.start_assistant_message(sid_interrupt, store_slug="store-alpha")
        interrupted = svc.interrupt_assistant_message(
            sid_interrupt,
            message_id=asst_msg.message_id,
            partial_content="Ji hamare paas yeh phone Rs. 48,000 ka...",
            store_slug="store-alpha",
        )
        assert interrupted.status == MessageStatus.INTERRUPTED
        assert "interrupted_at" in interrupted.metadata
        hist_interrupt = svc.get_llm_history(sid_interrupt, store_slug="store-alpha")
        assert "[Customer interrupted speech]" in hist_interrupt[-1]["content"]
        record_pass(5, "Interrupted Assistant Response", f"Status: {interrupted.status.value}, content tagged with interruption notice")
    except Exception as e:
        record_fail(5, "Interrupted Assistant Response", str(e))

    # 6. Failed assistant response
    try:
        sid_fail = "sess-test-fail"
        svc.create_or_get_context(sid_fail, store_a_id, "store-alpha")
        svc.add_user_message(sid_fail, "Delivery kitne din mein hoti hai?", store_slug="store-alpha")
        fail_msg = svc.start_assistant_message(sid_fail, store_slug="store-alpha")
        failed_res = svc.fail_assistant_message(
            sid_fail,
            message_id=fail_msg.message_id,
            error_detail="Groq upstream timeout (504)",
            store_slug="store-alpha",
        )
        assert failed_res.status == MessageStatus.FAILED
        hist_fail = svc.get_llm_history(sid_fail, store_slug="store-alpha")
        # Failed message should NOT be passed into subsequent LLM history
        assert len(hist_fail) == 1, "Failed assistant message must be excluded from LLM context"
        record_pass(6, "Failed Assistant Response", f"Status: {failed_res.status.value}, excluded from LLM context")
    except Exception as e:
        record_fail(6, "Failed Assistant Response", str(e))

    # 7. Duplicate transcript event
    try:
        sid_dup = "sess-test-dup"
        svc.create_or_get_context(sid_dup, store_a_id, "store-alpha")
        m1 = svc.add_user_message(sid_dup, "Kya COD available hai?", store_slug="store-alpha")
        m2 = svc.add_user_message(sid_dup, "Kya COD available hai?", store_slug="store-alpha")
        assert m1.message_id == m2.message_id, "Duplicate transcript within 2.5s must return the same message"
        ctx_dup = svc.get_context(sid_dup)
        assert len(ctx_dup.messages) == 1, "Context must have exactly 1 message"
        record_pass(7, "Duplicate Transcript Deduplication", f"Identical transcript deduplicated (msg_id: {m1.message_id})")
    except Exception as e:
        record_fail(7, "Duplicate Transcript Deduplication", str(e))

    # 8. Duplicate WebSocket event handling
    try:
        ctx_dup2 = svc.create_or_get_context("sess-ws-dup", store_a_id, "store-alpha")
        msg_a = svc.add_user_message("sess-ws-dup", "Pehla question", turn_id=1, store_slug="store-alpha")
        msg_b = svc.add_user_message("sess-ws-dup", "Pehla question", turn_id=1, store_slug="store-alpha")
        assert msg_a.message_id == msg_b.message_id
        record_pass(8, "Duplicate WebSocket Event", "Duplicate frame with same turn_id idempotently processed")
    except Exception as e:
        record_fail(8, "Duplicate WebSocket Event", str(e))

    # 9. Out-of-order turn events
    try:
        sid_ooo = "sess-test-ooo"
        svc.create_or_get_context(sid_ooo, store_a_id, "store-alpha")
        svc.add_user_message(sid_ooo, "Message 1", turn_id=1, store_slug="store-alpha")
        svc.add_user_message(sid_ooo, "Message 3", turn_id=3, store_slug="store-alpha")
        # Delayed turn 2 arrives late
        delayed = svc.add_user_message(sid_ooo, "Message 2 (delayed)", turn_id=2, store_slug="store-alpha")
        ctx_ooo = svc.get_context(sid_ooo)
        assert ctx_ooo.current_turn_id == 3, "current_turn_id must not roll backwards"
        record_pass(9, "Out-of-Order Turn Events", f"Current turn ID maintained at {ctx_ooo.current_turn_id}")
    except Exception as e:
        record_fail(9, "Out-of-Order Turn Events", str(e))

    # 10. Late response from an old turn
    try:
        sid_late = "sess-test-late"
        svc.create_or_get_context(sid_late, store_a_id, "store-alpha")
        u_old = svc.add_user_message(sid_late, "Old question", turn_id=1, store_slug="store-alpha")
        old_asst = svc.start_assistant_message(sid_late, turn_id=1, store_slug="store-alpha")

        # Newer turn completes
        u_new = svc.add_user_message(sid_late, "New question", turn_id=2, store_slug="store-alpha")
        new_asst = svc.start_assistant_message(sid_late, turn_id=2, store_slug="store-alpha")
        svc.complete_assistant_message(sid_late, new_asst.message_id, "New answer", store_slug="store-alpha")

        # Now old assistant message tries to complete late
        late_result = svc.complete_assistant_message(sid_late, old_asst.message_id, "Old answer late", store_slug="store-alpha")
        assert late_result.status == MessageStatus.FAILED
        assert late_result.metadata.get("late_rejected") is True
        record_pass(10, "Late Response Overwrite Prevention", "Old turn completion rejected; status set to FAILED with late_rejected=True")
    except Exception as e:
        record_fail(10, "Late Response Overwrite Prevention", str(e))

    # 11. Long conversation and context limits
    try:
        sid_long = "sess-test-long"
        svc.create_or_get_context(sid_long, store_a_id, "store-alpha")
        for i in range(1, 11):
            um = svc.add_user_message(sid_long, f"Question {i}", turn_id=i, store_slug="store-alpha")
            am = svc.start_assistant_message(sid_long, turn_id=i, store_slug="store-alpha")
            svc.complete_assistant_message(sid_long, am.message_id, f"Answer {i}", store_slug="store-alpha")

        # Total 20 messages in context
        ctx_long = svc.get_context(sid_long)
        assert len(ctx_long.messages) == 20
        # get_llm_history with max_turns=6 must return exactly 6 messages
        bounded_history = svc.get_llm_history(sid_long, max_turns=6, store_slug="store-alpha")
        assert len(bounded_history) == 6
        assert bounded_history[-1]["content"] == "Answer 10"
        record_pass(11, "Long Conversation Context Limits", f"20 turns stored; LLM history bounded to latest {len(bounded_history)} turns")
    except Exception as e:
        record_fail(11, "Long Conversation Context Limits", str(e))

    # 12. Session expiration
    try:
        sid_exp = "sess-test-exp"
        ctx_exp = svc.create_or_get_context(sid_exp, store_a_id, "store-alpha")
        ctx_exp.last_activity = time.time() - 700  # 700 seconds ago (>600s threshold)

        purged_count = svc.cleanup_expired_sessions(max_age_seconds=600)
        assert purged_count >= 1
        assert svc.get_context(sid_exp) is None
        record_pass(12, "Session Expiration & Auto-Purge", f"Successfully purged {purged_count} expired session(s)")
    except Exception as e:
        record_fail(12, "Session Expiration & Auto-Purge", str(e))

    # 13. Disconnect and reconnect
    try:
        sid_disc = "sess-test-disc"
        svc.create_or_get_context(sid_disc, store_a_id, "store-alpha")
        svc.add_user_message(sid_disc, "Pehle ki baat", store_slug="store-alpha")
        svc.clear_context(sid_disc)
        assert svc.get_context(sid_disc) is None

        # Reconnect starts fresh isolated context
        reconnected_ctx = svc.create_or_get_context(sid_disc, store_a_id, "store-alpha")
        assert len(reconnected_ctx.messages) == 0
        record_pass(13, "Disconnect and Reconnect", "Context cleared on disconnect; reconnected session starts clean")
    except Exception as e:
        record_fail(13, "Disconnect and Reconnect", str(e))

    # 14. Concurrent sessions
    try:
        from concurrent.futures import ThreadPoolExecutor

        def concurrent_worker(session_num: int):
            s_id = f"sess-conc-{session_num}"
            svc.create_or_get_context(s_id, store_a_id, "store-alpha")
            for t in range(1, 4):
                um = svc.add_user_message(s_id, f"Session {session_num} Turn {t}", turn_id=t, store_slug="store-alpha")
                am = svc.start_assistant_message(s_id, turn_id=t, store_slug="store-alpha")
                svc.complete_assistant_message(s_id, am.message_id, f"Reply {session_num}-{t}", store_slug="store-alpha")

        with ThreadPoolExecutor(max_workers=10) as executor:
            list(executor.map(concurrent_worker, range(10)))

        all_passed = True
        for i in range(10):
            c = svc.get_context(f"sess-conc-{i}")
            if not c or len(c.messages) != 6:
                all_passed = False
                break
        assert all_passed
        record_pass(14, "Concurrent Sessions Isolation", "10 concurrent worker sessions executed with complete isolation")
    except Exception as e:
        record_fail(14, "Concurrent Sessions Isolation", str(e))

    # 15. Two different stores with separate conversations
    try:
        sid_store_a = "sess-store-a"
        sid_store_b = "sess-store-b"
        svc.create_or_get_context(sid_store_a, store_a_id, "store-electronics")
        svc.create_or_get_context(sid_store_b, store_b_id, "store-fashion")

        svc.add_user_message(sid_store_a, "Kya iPhone 15 stock mein hai?", store_slug="store-electronics")
        svc.add_user_message(sid_store_b, "Kya lawn kurti size M available hai?", store_slug="store-fashion")

        hist_a = svc.get_llm_history(sid_store_a, store_slug="store-electronics")
        hist_b = svc.get_llm_history(sid_store_b, store_slug="store-fashion")

        assert any("iPhone" in h["content"] for h in hist_a) and not any("lawn" in h["content"] for h in hist_a)
        assert any("lawn" in h["content"] for h in hist_b) and not any("iPhone" in h["content"] for h in hist_b)
        record_pass(15, "Multi-Store Separate Conversations", "Store A (Electronics) and Store B (Fashion) contexts 100% isolated")
    except Exception as e:
        record_fail(15, "Multi-Store Separate Conversations", str(e))

    # 16. Cross-tenant access attempts
    try:
        # Try to access store-electronics session using store-fashion slug
        violation_caught = False
        try:
            svc.get_context("sess-store-a", store_slug="store-fashion")
        except PermissionError:
            violation_caught = True

        assert violation_caught, "Cross-tenant access must raise PermissionError"
        record_pass(16, "Cross-Tenant Access Defense", "PermissionError raised when querying session with wrong store_slug")
    except Exception as e:
        record_fail(16, "Cross-Tenant Access Defense", str(e))

    # 17. Empty or invalid transcript
    try:
        empty_caught = False
        try:
            svc.add_user_message("sess-test-01", "   \n\t  ", store_slug="store-alpha")
        except ValueError:
            empty_caught = True

        assert empty_caught, "Empty message must raise ValueError"
        record_pass(17, "Empty or Invalid Transcript Validation", "ValueError raised for whitespace-only transcripts")
    except Exception as e:
        record_fail(17, "Empty or Invalid Transcript Validation", str(e))

    # 18. Session cleanup
    try:
        clean_res = svc.clear_context(sid_1)
        assert clean_res is True
        assert svc.get_context(sid_1) is None
        record_pass(18, "Session Context Cleanup", f"Context for {sid_1} cleanly deleted")
    except Exception as e:
        record_fail(18, "Session Context Cleanup", str(e))

    print("-" * 60)
    print(f"  RESULTS: {passed} PASSED / {failed} FAILED (Total 18)")
    print("-" * 60)

    if failed > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    run_all_tests()
