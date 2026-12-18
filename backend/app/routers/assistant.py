import time
import logging
import urllib.parse
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import get_db
from app.models.user import User
from app.models.store import Store

logger = logging.getLogger("assistant")
from app.models.product import Product, ProductStatus
from app.dependencies.auth import get_current_seller
from app.services import store_service, knowledge_service, groq_service, pdf_service
from app.services.conversation_context_service import conversation_context_service
from app.services.addressedness_service import addressedness_service
from app.services.tts_service import tts_service
from app.services.voice_order_service import voice_order_service
from app.utils.rate_limiter import rate_limiter
from app.schemas.assistant import (
    StoreKnowledgeUpdate,
    StoreKnowledgeResponse,
    SalesmanChatRequest,
    SalesmanChatResponse,
    ToolCallPayload,
)

router = APIRouter()


# ── Seller Knowledge Management ───────────────────────────────────────────────

@router.get("/knowledge", response_model=StoreKnowledgeResponse, summary="Get Store Knowledge Base")
def get_knowledge(
    current_seller: User = Depends(get_current_seller),
    db: Session = Depends(get_db),
):
    """Fetch current seller's store knowledge configuration for the AI Salesman."""
    store = store_service.get_seller_store(db, current_seller.id)
    return knowledge_service.get_or_create_knowledge(db, store.id)


@router.post("/knowledge", response_model=StoreKnowledgeResponse, summary="Save Store Knowledge Base")
def save_knowledge(
    data: StoreKnowledgeUpdate,
    current_seller: User = Depends(get_current_seller),
    db: Session = Depends(get_db),
):
    """Save or update store knowledge, business description, and return policy."""
    store = store_service.get_seller_store(db, current_seller.id)
    return knowledge_service.update_store_knowledge(db, store.id, data)


@router.post("/knowledge/upload-doc", summary="Upload Brand Policy / Knowledge PDF Document")
async def upload_knowledge_document(
    file: UploadFile = File(...),
    current_seller: User = Depends(get_current_seller),
    db: Session = Depends(get_db),
):
    """Extract and index brand policy or product specs from an uploaded PDF or TXT file."""
    store = store_service.get_seller_store(db, current_seller.id)
    filename = file.filename or "document.pdf"
    content_bytes = await file.read()

    if len(content_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size exceeds maximum 10MB limit.")

    extracted_text = ""
    if filename.lower().endswith(".pdf"):
        try:
            extracted_text = pdf_service.extract_text_from_pdf(content_bytes)
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    elif filename.lower().endswith((".txt", ".md")):
        extracted_text = pdf_service.clean_text(content_bytes.decode("utf-8", errors="ignore"))
    else:
        raise HTTPException(status_code=400, detail="Unsupported file format. Please upload PDF or TXT.")

    if not extracted_text:
        raise HTTPException(status_code=400, detail="No readable text found in document.")

    knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
    knowledge.raw_content = extracted_text
    db.commit()
    db.refresh(knowledge)

    return {
        "status": "success",
        "filename": filename,
        "characters_extracted": len(extracted_text),
        "preview": extracted_text[:280] + ("..." if len(extracted_text) > 280 else ""),
    }


# ── In-Memory Caches (unchanged from original) ────────────────────────────────

_TTS_AUDIO_CACHE: dict = {}
_STORE_DATA_CACHE: dict = {}  # key: clean_subdomain -> (expiry_ts, store_id, store_name, system_prompt, salesman_name, salesman_gender)


# ── Public TTS Endpoint ───────────────────────────────────────────────────────

@router.get("/public/tts", summary="Real-time Voice TTS Audio Stream")
async def stream_salesman_tts(text: str = Query(..., min_length=1), voice: str = "ur-PK-AsadNeural"):
    """Streams realistic human speech audio (MP3) in Pakistani Urdu or English with LRU caching."""
    clean_text = groq_service.clean_for_speech(text)
    if not clean_text:
        raise HTTPException(status_code=400, detail="Empty text provided.")

    cache_key = (clean_text, voice)
    if cache_key in _TTS_AUDIO_CACHE:
        return Response(
            content=_TTS_AUDIO_CACHE[cache_key],
            media_type="audio/mpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    try:
        audio_bytes = await tts_service.synthesize_single_sentence(clean_text, voice=voice)
        if not audio_bytes:
            raise HTTPException(status_code=502, detail="TTS synthesis returned no audio.")

        # LRU-style eviction: remove oldest entry when cache is full
        if len(_TTS_AUDIO_CACHE) >= 200:
            oldest_key = next(iter(_TTS_AUDIO_CACHE))
            del _TTS_AUDIO_CACHE[oldest_key]
        _TTS_AUDIO_CACHE[cache_key] = audio_bytes

        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"TTS synthesis error: {str(exc)}")


# ── Public Welcome Greeting ───────────────────────────────────────────────────

@router.get("/public/{subdomain}/welcome", summary="Get Initial Salesman Voice Greeting")
async def get_welcome_greeting(
    subdomain: str,
    language: str = Query("ur-PK", description="Language preference: ur-PK or en-US"),
    db: Session = Depends(get_db),
):
    """Generates an initial greeting when customer enters the storefront."""
    clean_subdomain = subdomain.lower().strip()
    store = db.scalar(select(Store).where(Store.slug == clean_subdomain))
    store_name = store.name if store else "our store"

    knowledge = knowledge_service.get_or_create_knowledge(db, store.id) if store else None
    salesman_name = (knowledge.salesman_name if knowledge and knowledge.salesman_name else "Asad")
    salesman_gender = (knowledge.salesman_gender.lower().strip() if knowledge and knowledge.salesman_gender else "male")

    is_english = bool(language and "en" in language.lower())
    if salesman_gender == "female":
        voice = "en-US-JennyNeural" if is_english else "ur-PK-UzmaNeural"
    else:
        voice = "en-US-GuyNeural" if is_english else "ur-PK-AsadNeural"

    if is_english:
        welcome_msg = f"Welcome to {store_name}! My name is {salesman_name}. How can I help you today?"
    else:
        welcome_msg = f"Assalam-o-Alaikum! Welcome to {store_name}. Mera naam {salesman_name} hai. Main aap ki kya madad kar sakta hoon?"

    clean_spoken = groq_service.clean_for_speech(welcome_msg)
    encoded = urllib.parse.quote(clean_spoken)

    # Pre-cache TTS audio
    cache_key = (clean_spoken, voice)
    if cache_key not in _TTS_AUDIO_CACHE:
        try:
            audio_bytes = await tts_service.synthesize_single_sentence(clean_spoken, voice=voice)
            if audio_bytes:
                if len(_TTS_AUDIO_CACHE) >= 200:
                    oldest_key = next(iter(_TTS_AUDIO_CACHE))
                    del _TTS_AUDIO_CACHE[oldest_key]
                _TTS_AUDIO_CACHE[cache_key] = audio_bytes
        except Exception:
            pass

    return {
        "reply": welcome_msg,
        "spoken_text": clean_spoken,
        "store_name": store_name,
        "salesman_name": salesman_name,
        "salesman_gender": salesman_gender,
        "audio_url": f"/api/assistant/public/tts?text={encoded}&voice={voice}",
    }


# ── Public AI Chat Endpoint ───────────────────────────────────────────────────

@router.post(
    "/public/{subdomain}/chat",
    response_model=SalesmanChatResponse,
    summary="Voice Salesman Conversation",
)
async def chat_with_salesman(
    subdomain: str,
    req: SalesmanChatRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Main conversational endpoint for the buyer speaking with the AI Salesman.

    What's new vs the original:
    - Rate limiting per IP (20 requests/minute)
    - Tool calling via call_groq_salesman_with_tools()
    - voice_order_service integration for voice checkout flow
    - tool_call field in SalesmanChatResponse
    - LRU TTS cache eviction (no thundering herd)
    """
    clean_subdomain = subdomain.lower().strip()
    now_ts = time.time()

    # ── Rate Limiting ──────────────────────────────────────────────────────
    client_ip = rate_limiter.get_client_ip(request)
    rate_limiter.check_rate_limit(
        key=f"ai_chat:{client_ip}",
        max_requests=20,
        window_seconds=60,
        error_message="Too many AI chat requests. Please slow down and try again shortly.",
    )

    # ── Store Data (cached 5 minutes) ──────────────────────────────────────
    cached = _STORE_DATA_CACHE.get(clean_subdomain)
    if cached and cached[0] > now_ts:
        _, store_id, store_name, system_prompt, salesman_name, salesman_gender = cached
    else:
        store = db.scalar(select(Store).where(Store.slug == clean_subdomain))
        if not store:
            raise HTTPException(status_code=404, detail="Storefront not found.")
        store_id = store.id
        store_name = store.name
        knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
        salesman_name = (knowledge.salesman_name if knowledge and knowledge.salesman_name else "Asad")
        salesman_gender = (knowledge.salesman_gender if knowledge and knowledge.salesman_gender else "male")
        products = db.scalars(
            select(Product)
            .where(Product.store_id == store.id, Product.status == ProductStatus.ACTIVE)
            .limit(10)
        ).all()
        system_prompt = knowledge_service.build_salesman_system_prompt(store, knowledge, products)
        _STORE_DATA_CACHE[clean_subdomain] = (
            now_ts + 300, store_id, store_name, system_prompt, salesman_name, salesman_gender
        )    # ── Voice/TTS Selection ────────────────────────────────────────────────
    is_english = bool(req.language and "en" in req.language.lower())
    if salesman_gender == "female":
        voice = "en-US-JennyNeural" if is_english else "ur-PK-UzmaNeural"
    else:
        voice = "en-US-GuyNeural" if is_english else "ur-PK-AsadNeural"

    # ── Addressedness Gate ─────────────────────────────────────────────────
    eval_res = await addressedness_service.evaluate_addressedness(
        transcript=req.message,
        store_name=store_name,
        salesman_name=salesman_name,
        session_id=req.session_id,
        history=[{"role": m.role, "content": m.content} for m in req.history],
    )

    if eval_res.action == "STAY_SILENT":
        return SalesmanChatResponse(reply="", spoken_text="", suggested_action="stay_silent", audio_url=None)

    if eval_res.action == "HOLD_TURN":
        return SalesmanChatResponse(reply="", spoken_text="", suggested_action="hold_turn", audio_url=None)

    if eval_res.action == "ASK_CLARIFICATION":
        clarify_reply = "Sir, are you speaking with me?" if is_english else "Sir, kya aap mujhse mukhatab hain?"
        clean_clarify = groq_service.clean_for_speech(clarify_reply)
        encoded_clarify = urllib.parse.quote(clean_clarify)
        return SalesmanChatResponse(
            reply=clarify_reply,
            spoken_text=clean_clarify,
            suggested_action="ask_clarification",
            audio_url=f"/api/assistant/public/tts?text={encoded_clarify}&voice={voice}",
        )

    # ── Conversation Context ───────────────────────────────────────────────
    asst_msg_id = None
    effective_prompt = system_prompt

    if req.session_id:
        ctx = conversation_context_service.create_or_get_context(
            req.session_id, store_id, clean_subdomain
        )
        user_msg = conversation_context_service.add_user_message(
            session_id=req.session_id,
            content=req.message,
            store_slug=clean_subdomain,
        )
        if ctx.customer_name:
            effective_prompt = (
                f"{system_prompt}\n\n"
                f"CURRENT CUSTOMER: The customer's name is '{ctx.customer_name}'. "
                f"Address them respectfully by name."
            )
        raw_history = conversation_context_service.get_llm_history(
            session_id=req.session_id,
            max_turns=6,
            store_slug=clean_subdomain,
        )
        history_dicts = [
            h for h in raw_history
            if not (h.get("role") == "user" and h.get("content") == req.message)
        ]
        asst_msg = conversation_context_service.start_assistant_message(
            session_id=req.session_id,
            turn_id=user_msg.turn_id,
            store_slug=clean_subdomain,
        )
        asst_msg_id = asst_msg.message_id

        # ── Inject shopping context into system prompt ─────────────────
        shopping_ctx = getattr(ctx, "shopping_requirements", None)
        if shopping_ctx:
            from app.services.shopping_context import serialize_for_prompt
            ctx_str = serialize_for_prompt(shopping_ctx)
            if ctx_str:
                # Rebuild prompt with shopping context included
                effective_prompt = knowledge_service.build_salesman_system_prompt(
                    store if "store" in dir() else type("S", (), {"name": store_name, "business_category": None})(),
                    None,
                    [],
                    shopping_context_str=ctx_str,
                )
                # Re-attach customer name if known
                if ctx.customer_name:
                    effective_prompt += (
                        f"\n\nCURRENT CUSTOMER: The customer's name is '{ctx.customer_name}'. "
                        f"Address them respectfully by name."
                    )
    else:
        history_dicts = [{"role": m.role, "content": m.content} for m in req.history]

    # ── Build tool execution context ───────────────────────────────────────
    # Retrieve the latest cart items for order collection (passed from client history if present)
    # For order collection, we snapshot the cart from the client history context
    cart_items_snapshot = _extract_cart_items_from_request(req)

    tool_context = {
        "store_id": store_id,
        "db": db,
        "store_slug": clean_subdomain,
        "session_id": req.session_id or "",
        "language": req.language or "ur-PK",
        "cart_items": cart_items_snapshot,
    }

    # ── LLM Call with Tool Support ─────────────────────────────────────────
    tool_call_payload: ToolCallPayload | None = None
    try:
        raw_reply, tool_call_payload = await groq_service.call_groq_salesman_with_tools(
            system_prompt=effective_prompt,
            user_message=req.message,
            history=history_dicts,
            tool_executor_context=tool_context,
        )

        # Handle order_placed: clear conversation context if order was placed
        if tool_call_payload and tool_call_payload.action == "order_placed":
            if req.session_id:
                try:
                    conversation_context_service.interrupt_assistant_message(
                        session_id=req.session_id,
                        store_slug=clean_subdomain,
                    )
                except Exception:
                    pass

        # ── Update shopping context after search results ────────────────
        if req.session_id and tool_call_payload:
            try:
                from app.services.shopping_context import update_requirements, ShoppingRequirements
                ctx = conversation_context_service.get_context(req.session_id, clean_subdomain)
                if ctx:
                    if not hasattr(ctx, "shopping_requirements") or ctx.shopping_requirements is None:
                        ctx.shopping_requirements = ShoppingRequirements()
                    shopping_req = ctx.shopping_requirements

                    # Track product IDs from search results
                    if tool_call_payload.action == "filter_products" and tool_call_payload.products:
                        product_ids = [p["id"] for p in tool_call_payload.products if "id" in p]
                        shopping_req, _ = update_requirements(
                            shopping_req, {"add_search_results": product_ids}
                        )
                        ctx.shopping_requirements = shopping_req

                    # Track selected product from open_product
                    elif tool_call_payload.action == "open_product" and tool_call_payload.product:
                        pid = tool_call_payload.product.get("id")
                        if pid:
                            shopping_req, _ = update_requirements(
                                shopping_req, {"selected_product_id": pid}
                            )
                            ctx.shopping_requirements = shopping_req
            except Exception as ctx_err:
                logger.warning(f"[assistant] Shopping context update failed (non-blocking): {ctx_err}")

        if req.session_id and asst_msg_id:
            conversation_context_service.complete_assistant_message(
                session_id=req.session_id,
                message_id=asst_msg_id,
                content=raw_reply,
                store_slug=clean_subdomain,
            )

    except Exception as exc:
        if req.session_id and asst_msg_id:
            try:
                conversation_context_service.fail_assistant_message(
                    session_id=req.session_id,
                    message_id=asst_msg_id,
                    error_detail=str(exc),
                    store_slug=clean_subdomain,
                )
            except Exception:
                pass
        raise

    # ── TTS Pre-Warming ────────────────────────────────────────────────────
    spoken = groq_service.clean_for_speech(raw_reply)
    encoded = urllib.parse.quote(spoken)

    cache_key = (spoken, voice)
    if spoken and cache_key not in _TTS_AUDIO_CACHE:
        try:
            audio_bytes = await tts_service.synthesize_single_sentence(spoken, voice=voice)
            if audio_bytes:
                if len(_TTS_AUDIO_CACHE) >= 200:
                    oldest_key = next(iter(_TTS_AUDIO_CACHE))
                    del _TTS_AUDIO_CACHE[oldest_key]
                _TTS_AUDIO_CACHE[cache_key] = audio_bytes
        except Exception:
            pass

    audio_url = f"/api/assistant/public/tts?text={encoded}&voice={voice}" if spoken else None

    return SalesmanChatResponse(
        reply=raw_reply,
        spoken_text=spoken,
        suggested_action=None,
        audio_url=audio_url,
        tool_call=tool_call_payload,
    )


def _extract_cart_items_from_request(req: SalesmanChatRequest) -> list:
    """
    Extracts a cart snapshot from the request for voice order collection.
    The frontend embeds cart_items in the message history when beginning checkout.
    Format expected: a message with role="system" and content starting with "CART:"
    followed by JSON.
    """
    import json as _json
    for msg in req.history:
        if msg.role == "system" and msg.content.startswith("CART:"):
            try:
                raw = msg.content[5:].strip()
                return _json.loads(raw)
            except Exception:
                pass
    return []
