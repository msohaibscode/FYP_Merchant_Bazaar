import asyncio
import os
import sys
import time
import uuid

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.database import SessionLocal
from app.models.store import Store
from app.models.product import Product, ProductStatus
from app.services.knowledge_service import build_salesman_system_prompt, get_or_create_knowledge
from app.services.addressedness_service import addressedness_service, AddressednessClassification
from app.services.vad_service import vad_service, TurnState
from app.services.tts_service import tts_service, DEFAULT_VOICE
from app.services.conversation_context_service import conversation_context_service, MessageStatus
from app.schemas.assistant import SalesmanChatRequest
from app.routers.assistant import chat_with_salesman


async def run_phase3_suite():
    print("=" * 70, flush=True)
    print("  PHASE 3 — ADVANCED VOICE ENHANCEMENT INTEGRATION TEST SUITE", flush=True)
    print("=" * 70, flush=True)

    passed_count = 0
    failed_count = 0

    def record_pass(suite: str, test_id: str, name: str, detail: str = ""):
        nonlocal passed_count
        passed_count += 1
        print(f"  [PASS] [{suite}] {test_id}: {name} -> {detail}", flush=True)

    def record_fail(suite: str, test_id: str, name: str, err: str):
        nonlocal failed_count
        failed_count += 1
        print(f"  [FAIL] [{suite}] {test_id}: {name} -> ERROR: {err}", flush=True)

    db = SessionLocal()
    try:
        store = db.query(Store).filter(Store.slug == "sohaibcloth").first()
        if not store:
            store = db.query(Store).filter(Store.status == "published").first()
        assert store is not None, "At least one published store must exist."
        store_slug = store.slug
        store_id = store.id

        # -------------------------------------------------------------
        # 1. Module A: Addressedness & Side-Talk Discrimination
        # -------------------------------------------------------------
        print("\n--- 1. Module A: Smart Conversation Awareness & Addressedness ---", flush=True)
        session_a = f"sess-aware-{uuid.uuid4().hex[:6]}"

        # Test A1: Direct customer question to AI Salesman
        res_direct = await addressedness_service.evaluate_addressedness(
            "Kya aap ke paas printed lawn suit available hai?",
            store_name=store.name,
            session_id=session_a,
        )
        assert res_direct.classification == AddressednessClassification.DIRECTED_TO_AGENT
        assert res_direct.action == "RESPOND"
        record_pass("AWARENESS", "AWARE-01", "Direct Shopping Inquiries", "Accurately identified as DIRECTED_TO_AGENT with RESPOND action")

        # Test A2: Side-conversation directed at someone else in the room
        res_side = await addressedness_service.evaluate_addressedness(
            "Bhai chai le aao aur gate band karo",
            store_name=store.name,
            session_id=session_a,
        )
        assert res_side.classification == AddressednessClassification.SIDE_CONVERSATION
        assert res_side.action == "STAY_SILENT"
        record_pass("AWARENESS", "AWARE-02", "Side Conversation Discrimination", "Accurately flagged as SIDE_CONVERSATION with STAY_SILENT action (no LLM trigger)")

        # Test A3: Conversational Resume when customer turns back to AI
        res_resume = await addressedness_service.evaluate_addressedness(
            "Acha salesman, ab suit ki price batao",
            store_name=store.name,
            session_id=session_a,
        )
        assert res_resume.classification == AddressednessClassification.DIRECTED_TO_AGENT
        assert res_resume.action == "RESUME_CONTEXT"
        record_pass("AWARENESS", "AWARE-03", "Conversational Context Resumption", "Recognized return to agent after side-talk with RESUME_CONTEXT action")

        # -------------------------------------------------------------
        # 2. Module B: Smart Semantic Turn Detection & Dynamic Silence
        # -------------------------------------------------------------
        print("\n--- 2. Module B: Smart Turn Detection & Dynamic Silence ---", flush=True)
        sess_vad = f"sess-vad-{uuid.uuid4().hex[:6]}"
        await vad_service.start_listening(sess_vad)
        await vad_service.on_speech_started(sess_vad, timestamp=100.0)
        await vad_service.on_speech_ongoing(sess_vad, chunk_bytes=b"AUDIO_DATA", timestamp=100.5)
        await vad_service.on_speech_ended(sess_vad, timestamp=101.0)

        # B1: Standard 1200ms threshold check at 500ms (should NOT finish)
        turn_mid = await vad_service.check_turn_completion(sess_vad, current_time=101.5)
        assert turn_mid is None, "Should not finish turn at 500ms under standard 1200ms threshold"

        # B2: Dynamic fast-path threshold set to 400ms for short complete answer
        vad_service.set_dynamic_silence_threshold(sess_vad, 400.0)
        turn_fast = await vad_service.check_turn_completion(sess_vad, current_time=101.5)
        assert turn_fast is not None, "Dynamic 400ms fast-path should immediately complete turn at 500ms"
        assert turn_fast["duration_ms"] > 0
        record_pass("VAD-TURN", "TURN-01", "Dynamic Semantic Silence Endpointing", "Fast-path 400ms completed turn cleanly without sluggish delay")

        # -------------------------------------------------------------
        # 3. Module C & D: Barge-in Interruption & Streaming TTS
        # -------------------------------------------------------------
        print("\n--- 3. Module C & D: Intelligent Barge-in & Streaming Pipeline ---", flush=True)
        sess_tts = f"sess-tts-{uuid.uuid4().hex[:6]}"
        token = await tts_service.register_cancel_token(sess_tts)

        chunks_received = []
        async for chunk in tts_service.generate_sentence_stream(
            "Hamare paas behtareen kapray hain. Yeh pehla suit Rs 3000 ka hai. Kya aap ko delivery chahiye?",
            voice=DEFAULT_VOICE,
            cancel_token=token,
        ):
            chunks_received.append(chunk)
            # Simulate customer speaking and interrupting after sentence 1
            if len(chunks_received) == 1:
                await tts_service.cancel_session_tts(sess_tts)

        assert len(chunks_received) == 1, "TTS stream must halt immediately upon cancellation without outputting remaining sentences"
        assert token.is_set(), "Cancel token must remain set after interruption"
        record_pass("STREAMING", "BARGE-01", "Intelligent Barge-in Audio Cancellation", "Audio stream halted cleanly after sentence 1, remaining sentences purged")

        # -------------------------------------------------------------
        # 4. End-to-End Chat API with Addressedness Guard
        # -------------------------------------------------------------
        print("\n--- 4. End-to-End Chat API with Addressedness Guard ---", flush=True)
        sid_chat = f"sess-chat-{uuid.uuid4().hex[:6]}"

        # Scenario 1: Customer side-talk via chat endpoint
        side_res = await chat_with_salesman(
            store_slug,
            SalesmanChatRequest(message="Bhai chai le aao", session_id=sid_chat),
            db,
        )
        assert side_res.suggested_action == "stay_silent"
        assert side_res.reply == ""
        assert side_res.audio_url is None
        record_pass("E2E-AWARE", "E2E-01", "Side-Talk Silent Handling", "Chat API stayed politely silent (0 tokens wasted, 0 unwanted audio)")

        # Scenario 2: Customer asks actual store question
        real_res = await chat_with_salesman(
            store_slug,
            SalesmanChatRequest(message="Lawn suit kitne ka hai?", session_id=sid_chat),
            db,
        )
        assert real_res.suggested_action != "stay_silent"
        assert len(real_res.reply) > 5
        assert real_res.audio_url is not None
        record_pass("E2E-AWARE", "E2E-02", "Shopping Inquiry Audio Generation", f"Salesman replied with live pricing: '{real_res.reply[:50]}...'")

        # Scenario 3: Incomplete trailing thought
        inc_res = await chat_with_salesman(
            store_slug,
            SalesmanChatRequest(message="Mujhe kapra chahiye aur...", session_id=sid_chat),
            db,
        )
        assert inc_res.suggested_action == "hold_turn"
        assert inc_res.reply == ""
        record_pass("E2E-AWARE", "E2E-03", "Incomplete Thought Hold Turn", "Chat API held turn open without answering unfinished sentence")

        # -------------------------------------------------------------
        # 5. Multi-Tenant Store Data Isolation
        # -------------------------------------------------------------
        print("\n--- 5. Multi-Tenant Store Data Isolation ---", flush=True)
        store_b = db.query(Store).filter(Store.slug == "nexorabrand").first()
        if not store_b:
            store_b = db.query(Store).filter(Store.slug != store_slug, Store.status == "published").first()

        if store_b:
            sid_leak = f"sess-leak-{uuid.uuid4().hex[:6]}"
            conversation_context_service.create_or_get_context(sid_leak, store_id, store_slug)

            blocked = False
            try:
                conversation_context_service.get_context(sid_leak, store_slug=store_b.slug)
            except PermissionError:
                blocked = True
            assert blocked is True, "Cross-tenant access must be explicitly blocked by PermissionError"
            record_pass("TENANT", "ISOLATE-01", "Multi-Tenant Cross-Access Prevention", f"Store '{store_slug}' context strictly protected from Store '{store_b.slug}'")

    finally:
        db.close()

    print("\n" + "=" * 70, flush=True)
    print(f"  PHASE 3 ADVANCED SUITE COMPLETED: {passed_count} PASSED / {failed_count} FAILED", flush=True)
    print("=" * 70 + "\n", flush=True)

    if failed_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(run_phase3_suite())

