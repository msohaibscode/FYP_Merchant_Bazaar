"""
Module 1 Verification Suite — Shared SalesmanCore, Gender Mapping, & Super Admin Voice Mode
============================================================================================
Zero ElevenLabs API calls. Runs completely against SQLite / FastAPI TestClient & local DB.
"""
import os
import sys
import uuid
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.database import SessionLocal
from app.config import settings
from app.models.store import Store
from app.models.user import User
from app.models.store_knowledge import StoreKnowledge
from app.models.product import Product, ProductStatus
from app.services import salesman_core, knowledge_service, tts_service
from app.schemas.assistant import StoreKnowledgeUpdate, ToolCallPayload
from app.utils.security import create_access_token


def run_tests():
    # 1. Verify all 11 canonical SalesmanCore event types
    expected_events = (
        "greeting",
        "name_captured",
        "show_product",
        "show_category",
        "book",
        "checkout",
        "pause",
        "resume",
        "manual_mode",
        "order_review",
        "order_placed",
    )
    assert salesman_core.CORE_EVENT_TYPES == expected_events, "Missing or altered core event contract"
    for ev_name in expected_events:
        ev = salesman_core.make_core_event(ev_name, "sohaibstore", session_id="s-1", payload={"ok": True})
        assert ev["event"] == ev_name and ev["store_slug"] == "sohaibstore"
    print("[PASS] 01. All 11 SalesmanCore events construct cleanly")

    # 2. Verify single gender/persona/voice mapping (no Asad/Ahmad/Salman mismatch)
    class DummyKnowledge:
        sales_pitch = None
        business_description = None
        return_policy = None
        max_discount_percent = 0
        raw_content = None
        def __init__(self, name, gender):
            self.salesman_name = name
            self.salesman_gender = gender

    p_default = salesman_core.resolve_salesman_persona(DummyKnowledge(None, None))
    assert p_default.name == "Asad"
    assert p_default.gender == "male"
    assert p_default.urdu_voice == "ur-PK-AsadNeural"
    assert p_default.english_voice == "en-US-AndrewNeural"
    assert tts_service.DEFAULT_VOICE == p_default.urdu_voice

    p_ahmad = salesman_core.resolve_salesman_persona(DummyKnowledge("ahamd", "male"))
    assert p_ahmad.name == "Ahamd"
    assert p_ahmad.gender == "male"
    assert p_ahmad.urdu_voice == "ur-PK-AsadNeural"
    assert "kar sakta hoon" in p_ahmad.urdu_grammar_instruction

    p_female = salesman_core.resolve_salesman_persona(DummyKnowledge("ayesha", "female"))
    assert p_female.name == "Ayesha"
    assert p_female.gender == "female"
    assert p_female.urdu_voice == "ur-PK-UzmaNeural"
    assert p_female.english_voice == "en-US-AvaNeural"
    assert tts_service.DEFAULT_FEMALE_VOICE == p_female.urdu_voice
    assert "kar sakti hoon" in p_female.urdu_grammar_instruction
    print("[PASS] 02. Gender & persona mapping unified across Asad/Ahamd/Uzma and TTS defaults")

    # 3. Verify system prompt injects gender grammar rule & configured salesman name
    class DummyStore:
        id = uuid.uuid4()
        name = "TestStore"
        slug = "teststore"
        business_category = "Fashion"

    prompt_f = knowledge_service.build_salesman_system_prompt(DummyStore(), DummyKnowledge("ayesha", "female"), [])
    assert "Ayesha" in prompt_f and "female persona" in prompt_f and "kar sakti hoon" in prompt_f
    prompt_m = knowledge_service.build_salesman_system_prompt(DummyStore(), DummyKnowledge("ahamd", "male"), [])
    assert "Ahamd" in prompt_m and "male persona" in prompt_m and "kar sakta hoon" in prompt_m
    print("[PASS] 03. System prompt enforces configured name and gender grammar persona")

    # 4. Verify shared DB tool layer & parity between pipeline ToolCall mapping & ElevenLabs core_tool handlers
    db = SessionLocal()
    client = TestClient(app)
    orig_mode = None
    store = None
    try:
        store = db.scalar(select(Store).where(Store.slug == "sohaibstore"))
        assert store is not None, "Expected sohaibstore in DB"
        knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
        orig_mode = knowledge.voice_mode

        # 4a. Store Admin CANNOT overwrite voice_mode via StoreKnowledgeUpdate / knowledge_service
        upd = StoreKnowledgeUpdate(salesman_name=knowledge.salesman_name, salesman_gender=knowledge.salesman_gender)
        assert not hasattr(upd, "voice_mode") or "voice_mode" not in StoreKnowledgeUpdate.model_fields
        print("[PASS] 04. Store Admin schema blocks voice_mode field")

        # 4b. Super Admin endpoint controls voice_mode on an isolated temporary test store
        # NEVER mutate real live stores (e.g. sohaibstore) during automated tests!
        tmp_suffix = uuid.uuid4().hex[:8]
        tmp_user = User(
            name="Test Seller",
            email=f"m1_tmp_{tmp_suffix}@example.com",
            hashed_password="x",
            is_active=True,
        )
        db.add(tmp_user)
        db.flush()
        tmp_store = Store(
            seller_id=tmp_user.id,
            name="TempVoiceStore",
            slug=f"tmpvoicestore-{tmp_suffix}",
        )
        db.add(tmp_store)
        db.flush()
        tmp_kn = knowledge_service.get_or_create_knowledge(db, tmp_store.id)
        tmp_kn.salesman_name = "ahamd"
        tmp_kn.salesman_gender = "male"
        db.commit()

        unauth = client.put(f"/api/admin/stores/{tmp_store.id}/voice-mode", json={"voice_mode": "pipeline"})
        assert unauth.status_code in (401, 403), f"Expected 401/403, got {unauth.status_code}"

        admin_token = create_access_token({"sub": "admin", "email": settings.ADMIN_EMAIL, "role": "admin"})
        admin_hdrs = {"Authorization": f"Bearer {admin_token}"}

        # Switch to pipeline -> pipeline /welcome succeeds with 200 & signed_url returns 400
        sw_pipe = client.put(
            f"/api/admin/stores/{tmp_store.id}/voice-mode",
            json={"voice_mode": "pipeline"},
            headers=admin_hdrs,
        )
        assert sw_pipe.status_code == 200 and sw_pipe.json()["voice_mode"] == "pipeline", sw_pipe.text
        w_pipe = client.get(f"/api/assistant/public/{tmp_store.slug}/welcome?language=ur-PK")
        assert w_pipe.status_code == 200, w_pipe.text
        w_json = w_pipe.json()
        assert w_json["voice_mode"] == "pipeline"
        assert w_json["salesman_name"] == "Ahamd"
        assert w_json["voice"] in ("ur-PK-AsadNeural", "ur-IN-SalmanNeural")
        assert w_json["core_event"]["event"] == "greeting"

        su_blocked = client.post("/api/assistant/elevenlabs/signed_url", json={"store_slug": tmp_store.slug})
        assert su_blocked.status_code == 400, f"Expected 400 on signed_url in pipeline mode, got {su_blocked.status_code}"

        # Switch to elevenlabs -> pipeline /welcome & /chat fail closed (409 Conflict, ZERO silent fallback!)
        sw_el = client.put(
            f"/api/admin/stores/{tmp_store.id}/voice-mode",
            json={"voice_mode": "elevenlabs"},
            headers=admin_hdrs,
        )
        assert sw_el.status_code == 200 and sw_el.json()["voice_mode"] == "elevenlabs"
        w_blocked = client.get(f"/api/assistant/public/{tmp_store.slug}/welcome?language=ur-PK")
        assert w_blocked.status_code == 409, f"Expected 409 when calling pipeline welcome in elevenlabs mode, got {w_blocked.status_code}"
        c_blocked = client.post(f"/api/assistant/public/{tmp_store.slug}/chat", json={"message": "watches dikhao", "history": []})
        assert c_blocked.status_code == 409, f"Expected 409 when calling pipeline chat in elevenlabs mode, got {c_blocked.status_code}"
        cfg_el = client.get(f"/api/assistant/elevenlabs/config/{tmp_store.slug}").json()
        assert cfg_el["voice_mode"] == "elevenlabs" and cfg_el["salesman_name"] == "Ahamd" and cfg_el["salesman_gender"] == "male"
        print("[PASS] 05. Super Admin voice_mode switch strictly enforced across both modes on isolated store (zero silent fallback)")

        # 5. Same scripted turns produce matching core events + DB prices on shared core layer
        watches_res = salesman_core.core_search_products(store, db, category="Watches", session_id="parity-1")
        assert watches_res["count"] >= 1 and watches_res["core_event"]["event"] == "show_category"
        first_watch = watches_res["products"][0]
        prod_res = salesman_core.core_get_product(store, db, product_id=first_watch["id"], session_id="parity-1")
        assert prod_res["price"] == first_watch["price"] and prod_res["core_event"]["event"] == "show_product"
        book_res = salesman_core.core_book_product(
            store, db, product_id=first_watch["id"], agreed_price=999999, session_key="parity-1"
        )
        assert book_res["ok"] is True
        assert book_res["db_price"] == first_watch["price"]
        assert book_res["price_mismatch"] is True
        assert book_res["core_event"]["event"] == "book"

        # Pipeline ToolCall mapping emits identical SalesmanCore events for same actions
        pipe_ev_cat = salesman_core.tool_call_to_core_events(
            ToolCallPayload(action="filter_products", products=[first_watch], filter_params={"category_name": "Watches"}),
            "sohaibstore",
            session_id="parity-1",
            newly_detected_name="Ali",
        )
        assert [e["event"] for e in pipe_ev_cat] == ["name_captured", "show_category"]
        pipe_ev_book = salesman_core.tool_call_to_core_events(
            ToolCallPayload(action="add_to_cart", cart_item=book_res["cart_item"]),
            "sohaibstore",
            session_id="parity-1",
        )
        assert [e["event"] for e in pipe_ev_book] == ["book"]
        pipe_ev_review = salesman_core.tool_call_to_core_events(
            ToolCallPayload(action="confirm_order", order_summary={"total_amount": first_watch["price"]}),
            "sohaibstore",
            session_id="parity-1",
        )
        assert [e["event"] for e in pipe_ev_review] == ["order_review"]
        pipe_ev_placed = salesman_core.tool_call_to_core_events(
            ToolCallPayload(action="order_placed", order_id="ord-123"),
            "sohaibstore",
            session_id="parity-1",
        )
        assert [e["event"] for e in pipe_ev_placed] == ["order_placed"]
        print("[PASS] 06. Shared DB tool layer & Pipeline/ElevenLabs core event parity verified (price tampering blocked)")

        # 6. ElevenLabs tool endpoints delegate cleanly & enforce auth
        bad_auth = client.post(
            "/api/assistant/elevenlabs/sohaibstore/search_products",
            json={"category": "Watches", "query": ""},
            headers={"X-ElevenLabs-Tool-Secret": "wrong-secret"},
        )
        assert bad_auth.status_code == 401
        if (settings.ELEVENLABS_TOOL_SECRET or "").strip():
            good_auth = client.post(
                "/api/assistant/elevenlabs/sohaibstore/search_products",
                json={"category": "Watches", "query": ""},
                headers={"X-ElevenLabs-Tool-Secret": settings.ELEVENLABS_TOOL_SECRET.strip()},
            )
            assert good_auth.status_code == 200
            gjson = good_auth.json()
            assert gjson["core_event"]["event"] == "show_category"
            assert gjson["count"] >= 2
        print("[PASS] 07. ElevenLabs webhook tool secret + core_event delegation verified (0 ElevenLabs API calls)")

    finally:
        # Clean up isolated temporary test store cleanly; sohaibstore voice_mode is NEVER mutated
        try:
            if "tmp_user" in locals() and tmp_user is not None:
                db.delete(tmp_user)
                db.commit()
        except Exception:
            db.rollback()
        db.close()

    print("ALL_MODULE1_BACKEND_TESTS_PASSED")


if __name__ == "__main__":
    run_tests()
