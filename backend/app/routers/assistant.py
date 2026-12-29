import time
import asyncio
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
from app.services import store_service, knowledge_service, groq_service, pdf_service, salesman_core
from app.services.conversation_context_service import conversation_context_service, extract_customer_name
from app.services.addressedness_service import addressedness_service
from app.services.tts_service import tts_service
from app.services.urdu_script_service import (
    build_welcome_texts,
    has_urdu_script,
    roman_urdu_to_urdu_script,
)
from app.services.voice_order_service import voice_order_service
from app.services import telemetry, prompt_guard
from app.services.usage_monitor import usage_monitor, PLATFORM_TENANT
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
async def save_knowledge(
    data: StoreKnowledgeUpdate,
    current_seller: User = Depends(get_current_seller),
    db: Session = Depends(get_db),
):
    """Save or update store knowledge, business description, and return policy."""
    store = store_service.get_seller_store(db, current_seller.id)
    knowledge = knowledge_service.update_store_knowledge(db, store.id, data)
    invalidate_store_cache(store.slug)
    await prewarm_welcome_cache(store, knowledge)
    return knowledge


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
    invalidate_store_cache(store.slug)

    return {
        "status": "success",
        "filename": filename,
        "characters_extracted": len(extracted_text),
        "preview": extracted_text[:280] + ("..." if len(extracted_text) > 280 else ""),
    }


# ── In-Memory Caches & Helpers ────────────────────────────────────────────────

_TTS_AUDIO_CACHE: dict = {}
_STORE_DATA_CACHE: dict = {}  # cleared on restart & invalidated on store/knowledge updates


def _to_display_name(raw: str | None) -> str:
    """Capitalizes multi-word salesman names cleanly using unified SalesmanCore default."""
    return salesman_core.format_salesman_name(raw)


def _normalize_cat_tokens(val: str) -> set[str]:
    import re as _re
    raw = _re.findall(r"[a-z0-9]+", (val or "").lower())
    out: set[str] = set()
    for t in raw:
        out.add(t)
        if len(t) > 4 and t.endswith("es"):
            out.add(t[:-2])
        if len(t) > 3 and t.endswith("s"):
            out.add(t[:-1])
    return out


def _category_matches(prod_cat: str | None, prod_name: str | None, locked_cat: str) -> bool:
    from app.services.assistant_tools import _category_matches_target
    return _category_matches_target(prod_cat, prod_name, locked_cat)


def _detect_store_category(db: Optional[Session], store_id, user_message: str) -> Optional[str]:
    """Matches an active DB Category row OR infers canonical category from user query when DB has 0 categories."""
    if not user_message:
        return None
    from app.services.assistant_tools import infer_category_from_text

    cat_names: list[str] = []
    if db is not None:
        try:
            from app.models.category import Category
            cat_names = [c for c in db.scalars(select(Category.name).where(Category.store_id == store_id)).all() if c]
        except Exception:
            cat_names = []

    msg_lower = user_message.lower()
    msg_tokens = _normalize_cat_tokens(msg_lower)
    for c_name in cat_names:
        cl = c_name.strip().lower()
        if cl and cl in msg_lower:
            return c_name
        c_tokens = _normalize_cat_tokens(cl)
        if any(len(t) >= 3 and t in msg_tokens for t in c_tokens):
            return c_name

    # Fallback when DB categories are missing/empty (e.g. sohaibstore with 0 categories):
    return infer_category_from_text(user_message)


def _get_locked_category_candidates(db: Optional[Session], store_id, category_name: str) -> list[dict]:
    """Returns strictly verified, in-stock products belonging to `category_name`."""
    from app.services import assistant_tools
    res = assistant_tools.search_products(
        store_id=store_id,
        db=db,
        category_name=category_name,
        include_out_of_stock=False,
    )
    items = [
        p for p in (res.get("results") or [])
        if int(p.get("stock_quantity", 0) or 0) > 0
        and _category_matches(p.get("category_name") or p.get("category"), p.get("name"), category_name)
    ]
    if not items:
        all_res = assistant_tools.show_all_products(store_id=store_id, db=db, in_stock_only=True)
        items = [
            p for p in (all_res.get("products") or [])
            if int(p.get("stock_quantity", 0) or 0) > 0
            and _category_matches(p.get("category_name") or p.get("category"), p.get("name"), category_name)
        ]
    return items


def _snapshot_turn_state(session_id: Optional[str], store_slug: str) -> str:
    """Pure diagnostic snapshot of session conversation + category + order state."""
    if not session_id:
        return "anon"
    ctx = conversation_context_service.get_context(session_id, store_slug)
    s_req = getattr(ctx, "shopping_requirements", None) if ctx else None
    cat_lock = getattr(s_req, "category_lock", None) if s_req else None
    sel_pid = getattr(s_req, "selected_product_id", None) if s_req else None
    cname = getattr(ctx, "customer_name", None) if ctx else None
    ord_sess = voice_order_service.get_session(session_id)
    ord_state = ord_sess.state.value if ord_sess else None
    return f"name={cname or '-'}|cat_lock={cat_lock or '-'}|selected={sel_pid or '-'}|order={ord_state or '-'}"


def _infer_turn_intent(user_message: str, handled_booking: bool, named_product: Optional[dict], category_lock: Optional[str], tool_payload: Optional[ToolCallPayload]) -> str:
    if handled_booking:
        return "booking_or_order"
    if tool_payload and tool_payload.action == "show_all_products":
        return "show_all"
    if named_product:
        return "named_product"
    if category_lock or (tool_payload and tool_payload.action in ("filter_products", "highlight_product")):
        return "category_or_product_discovery"
    return "general_chat"


def _log_turn_trace(
    clean_subdomain: str,
    session_id: Optional[str],
    transcript: str,
    intent: str,
    category: Optional[str],
    tool_payload: Optional[ToolCallPayload],
    state_before: str,
    state_after: str,
) -> None:
    chosen = None
    if tool_payload and getattr(tool_payload, "product", None):
        p = tool_payload.product
        p_cat = p.get("category") or p.get("category_name")
        chosen = f"{p.get('name')} ({p_cat or 'uncat'})"
    elif tool_payload and getattr(tool_payload, "cart_item", None):
        ci = tool_payload.cart_item
        chosen = f"{ci.get('product_name')} (cart)"
    action_dispatched = tool_payload.action if tool_payload else None
    logger.info(
        "[AssistantTurn] store=%s session=%s transcript=%s intent=%s category=%s product_chosen=%s action_dispatched=%s state_before=%s state_after=%s",
        clean_subdomain,
        session_id or "anon",
        telemetry.redact((transcript or "")[:160]),
        intent,
        category or "-",
        chosen or "-",
        action_dispatched or "-",
        state_before,
        state_after,
    )


def _is_booking_intent(user_message: str) -> bool:
    import re as _re
    msg = (user_message or "").strip()
    if not msg:
        return False
    # Do not trigger on order-status queries or cancellations
    if _re.search(r"\b(?:status|track|cancel|rehne\s*do|kaise\s+order)\b", msg, _re.IGNORECASE):
        return False
    if _re.search(r"(?:بک\s*کر\s*دو|آرڈر\s*کر\s*دو|یہ\s*والا\s*لے\s*لوں|کارٹ\s*میں\s*ڈال)", msg):
        return True
    return bool(_re.search(
        r"\b(?:book\s+(?:this|it|kar\s*do|kar\s*dein|karo|karna|the\s+product)?|"
        r"(?:ye|yeh|isse|isay|isko)\s+(?:wala\s+)?(?:book|order|pack)\s*(?:kar\s*do|kar\s*dein|karo|karna)|"
        r"book\s+this\s+product|(?:ye|yeh)\s+(?:wala\s+)?le\s*loon(?:\s*ga|\s*gi)?|"
        r"order\s+(?:kar\s*do|kar\s*dein|karna\s+hai|place\s+kar)|"
        r"cart\s+mein\s+(?:daal|dal|add)\s*(?:do|dein)|add\s+(?:this|it\s+)?to\s+cart)\b",
        msg,
        _re.IGNORECASE,
    ))


def _resolve_booking_target_id(
    db: Optional[Session],
    store_id,
    store_slug: str,
    session_id: Optional[str],
    named_product: Optional[dict],
    selected_product_id: Optional[str],
) -> Optional[str]:
    from app.services import assistant_tools
    if named_product and named_product.get("id"):
        return str(named_product["id"])
    if selected_product_id:
        return str(selected_product_id)
    if session_id:
        ctx = conversation_context_service.get_context(session_id, store_slug)
        s_req = getattr(ctx, "shopping_requirements", None) if ctx else None
        if s_req:
            shown = list(getattr(s_req, "discussed_product_ids", []) or [])
            if shown:
                return str(shown[-1])
        # Fallback: check last assistant reply for product name
        hist = conversation_context_service.get_llm_history(session_id, max_turns=2, store_slug=store_slug)
        for msg in reversed(hist):
            if msg.get("role") == "assistant" and msg.get("content"):
                inferred = assistant_tools.resolve_named_product_in_message(db, store_id, msg["content"])
                if inferred and inferred.get("id"):
                    return str(inferred["id"])
    return None


def _is_price_negotiation_intent(user_message: str) -> bool:
    import re as _re
    msg = (user_message or "").strip()
    if not msg:
        return False
    return bool(_re.search(
        r"\b(?:price\s+kam|rate\s+kam|kam\s+kar(?:o|ein|na)|discount|sasta|riayat|chhoot|choot|less\s+kar|thora\s+kam|mehnga|mehenga|reduce\s+price|lower\s+price)\b",
        msg,
        _re.IGNORECASE,
    ))


def _is_escape_checkout_intent(user_message: str) -> bool:
    import re as _re
    msg = (user_message or "").strip()
    if not msg:
        return False
    return bool(_re.search(
        r"\b(?:kuch\s+aur\s+dikhao|aur\s+cheezein(?:\s+dikhao)?|aur\s+dikhao|wapas\s+shopping|back\s+to\s+(?:store|shopping)|store\s+dikhao|aur\s+kuch\s+dekhna|wapas\s+jao|more\s+(?:items|products|watches|options)|shopping\s+pe\s+wapas)\b",
        msg,
        _re.IGNORECASE,
    ))


def _is_followup_next_intent(user_message: str) -> bool:
    import re as _re
    msg = (user_message or "").strip()
    if not msg:
        return False
    return bool(_re.search(
        r"\b(?:(?:nahi\s*,?\s*)?koi\s+aur|aur\s+(?:dikhao|batao|bhi|kuch|watches?|bags?|shirts?|suits?|items?|options?|products?)|doosri|dusri|next|another|other\s+one)\b",
        msg,
        _re.IGNORECASE,
    ))


def _is_product_approval_stay(user_message: str) -> bool:
    """Matches customer approving the currently shown product ('haan ye achi hai') without asking for a switch."""
    import re as _re
    msg = (user_message or "").strip()
    if not msg or _is_booking_intent(msg) or _is_followup_next_intent(msg):
        return False
    return bool(_re.search(
        r"\b(?:(?:haan\s*,?\s*)?(?:ye|yeh)\s+(?:achi|achhi|acha|sahi|pyaari|pyari|mast|best)\s+hai|"
        r"(?:bohot|bohat)\s+(?:achi|acha|sahi|pyaari)|pasand\s+(?:aayi|aaya|hai)|good\s+one|like\s+this\s+one)\b",
        msg,
        _re.IGNORECASE,
    ))


def _is_finalize_checkout_intent(
    user_message: str,
    session_id: Optional[str],
    store_slug: str,
    cart_items: list,
    named_product: Optional[dict] = None,
) -> bool:
    import re as _re
    msg = (user_message or "").strip()
    if not msg or _is_price_negotiation_intent(msg) or _is_escape_checkout_intent(msg):
        return False
    has_pending_upsell = False
    if session_id:
        ctx = conversation_context_service.get_context(session_id, store_slug)
        s_req = getattr(ctx, "shopping_requirements", None) if ctx else None
        has_pending_upsell = bool(getattr(s_req, "awaiting_more_or_checkout", False)) if s_req else False
    has_shared_cart = bool(session_id and salesman_core._SHARED_SESSION_CARTS.get((store_slug, session_id)))
    has_any_cart = has_pending_upsell or bool(cart_items) or has_shared_cart

    if _re.search(r"\b(?:checkout|check\s*out|bill\s+bana|proceed\s+to\s+checkout)\b", msg, _re.IGNORECASE):
        return True
    if _re.search(
        r"\b(?:final\s+hai|bas\s+itna\s+hi|bas\s+yehi(?:\s+chahiye)?|sirf\s+yehi(?:\s+chahiye)?|"
        r"nahi\s*,?\s*bas(?:\s+yehi(?:\s+chahiye)?)?|nahi\s+bhai\s+bas\s+kar\s*do|bas\s+kar\s*do|"
        r"ok\s+bas\s+yehi\s+kar\s*do|nahi\s+aur\s+kuch\s+nahi|aur\s+kuch\s+nahi|"
        r"no\s+that'?s\s+all|nothing\s+else|that'?s\s+all)\b",
        msg,
        _re.IGNORECASE,
    ):
        return True
    if has_any_cart and not named_product and _re.search(r"\b(?:mera\s+order\s+book\s+kar\s*do|yehi\s+order\s+kar\s*do|bas\s+order\s+kar\s*do)\b", msg, _re.IGNORECASE):
        return True
    if has_pending_upsell and _re.fullmatch(r"(?:nahi|no|bas|nope|done|finish|that'?s\s+it|ok\s+bas)[.!?, ]*", msg, _re.IGNORECASE):
        return True
    return has_any_cart and bool(_re.search(r"\bnahi\s*,?\s*final\b", msg, _re.IGNORECASE))


async def _handle_booking_or_active_order(
    db: Optional[Session],
    store_id,
    store_slug: str,
    session_id: Optional[str],
    user_message: str,
    named_product: Optional[dict],
    selected_product_id: Optional[str],
    language: str,
    correlation_id: str,
    cart_items_snapshot: Optional[list] = None,
    on_checkout: bool = False,
    system_prompt: str = "",
    history: Optional[list] = None,
    tenant_label: str = "platform",
) -> tuple[bool, str, str, ToolCallPayload | None]:
    """
    Deterministic code intent + LLM wording for:
      1. Checkout Escape ('kuch aur dikhao / wapas shopping') -> exit collection immediately, keep cart, go_home.
      2. Price Negotiation ('price kam karo') -> never swallow into form fields; hand off to Groq LLM.
      3. Finalize Checkout ('nahi bas yehi chahiye' / 'mera order book kar do' / etc.) -> open checkout immediately, step-by-step Name -> Email -> Phone -> Address (no prefill).
      4. Book intent ('book kar do') -> add to cart ONLY & ask if customer wants anything else.
      5. Step-by-step order fields -> review -> natural confirmation -> submit order.
    """
    import re as _re
    from app.services import assistant_tools
    is_english = bool(language and "en" in language.lower())
    active_oid = session_id or correlation_id
    word_ctx = {"tenant_label": tenant_label}

    active_sess = voice_order_service.get_session(session_id) if session_id else None
    active_states = {
        "COLLECTING_NAME", "COLLECTING_EMAIL", "COLLECTING_PHONE",
        "COLLECTING_ADDRESS", "ORDER_REVIEW_READY", "AWAITING_EXPLICIT_APPROVAL",
    }
    in_active_collection = bool(active_sess and active_sess.state.value in active_states)

    # 1. Escape Checkout immediately if user asks to browse more / return to store
    if (in_active_collection or on_checkout) and _is_escape_checkout_intent(user_message):
        if session_id:
            voice_order_service.cancel_collection(session_id)
            ctx_e = conversation_context_service.get_context(session_id, store_slug)
            if ctx_e and getattr(ctx_e, "shopping_requirements", None) is not None:
                ctx_e.shopping_requirements.awaiting_more_or_checkout = False
        fb = (
            "Of course sir, returning to the store so you can browse more items — your cart is saved."
            if is_english
            else "Ji bilkul sir, wapas store par chalte hain — aap ka item cart mein mehfooz hai, batayein kya dekhna chahenge?"
        )
        rep, tts_t, _ = await groq_service.generate_natural_wording(
            system_prompt=system_prompt,
            user_message=user_message,
            directive="The customer wants to leave checkout and keep shopping. Confirm warmly that checkout collection is paused, their cart item is kept safe, we are returning to the store, and ask what else they would like to see.",
            fallback_reply=fb,
            history=history,
            language=language or "ur-PK",
            context=word_ctx,
        )
        payload = ToolCallPayload(action="go_home", url=f"/storefront/{store_slug}", message="Returning to store")
        return True, rep, tts_t, payload

    # Never trap price negotiation inside checkout email/name/phone validation
    if _is_price_negotiation_intent(user_message):
        return False, "", "", None

    if in_active_collection and session_id:
        if _re.search(r"\b(?:cancel|rehne\s*do|nahi\s+chahiye|skip\s+order)\b", user_message, _re.IGNORECASE):
            voice_order_service.cancel_collection(session_id)
            rep = (
                "Order cancelled sir. Let me know if you want to browse anything else."
                if is_english else "Theek hai sir, order cancel kar diya hai. Batayein kya koi aur cheez dekhna chahenge?"
            )
            return True, rep, (rep if is_english else roman_urdu_to_urdu_script(rep)), None

        if (
            active_sess.state.value == "COLLECTING_NAME"
            and _re.search(r"\b(?:khud|manual|form\s+fill\s+kar|khud\s+fill)\b", user_message, _re.IGNORECASE)
        ):
            rep = (
                "Of course sir, feel free to fill the form manually and click Place Order whenever you are ready."
                if is_english else "Ji bilkul sir, aaram se form fill kar ke Place Order par click kar dein."
            )
            return True, rep, (rep if is_english else roman_urdu_to_urdu_script(rep)), None

        step_res = voice_order_service.record_field(
            session_id=session_id,
            field_value=user_message,
            language=language or "ur-PK",
        )
        payload = None
        if step_res.get("already_placed"):
            rep = (
                "Your order is already confirmed, sir."
                if is_english else "Aap ka order pehle hi confirm ho chuka hai sir."
            )
            payload = ToolCallPayload(action="order_placed", order_id=step_res.get("order_id"))
        elif step_res.get("ready_to_submit"):
            try:
                order_id = voice_order_service.confirm_and_submit(
                    session_id=session_id, db=db, subdomain=store_slug,
                )
                salesman_core._SHARED_SESSION_CARTS.pop((store_slug, session_id), None)
                rep = (
                    "Thank you sir! Your order has been confirmed."
                    if is_english else "Shukriya sir! Aap ka order confirm ho gaya hai."
                )
                payload = ToolCallPayload(action="order_placed", order_id=order_id)
            except Exception as sub_err:
                rep = (
                    f"Sorry, could not place order: {sub_err}"
                    if is_english else f"Maazrat sir, order submit karte waqt masla aaya: {sub_err}"
                )
        elif step_res.get("valid") and step_res.get("next_field") == "review":
            voice_order_service.mark_review_question_asked(session_id)
            summary = step_res.get("order_summary") or {}
            items_txt = ", ".join(
                f"{it.get('product_name')} x{it.get('quantity', 1)}"
                for it in summary.get("line_items", [])
            )
            total_amt = int(round(float(summary.get("total_amount", 0))))
            cname = summary.get("customer_name", "")
            cemail = summary.get("customer_email", "")
            cphone = summary.get("customer_phone_raw") or summary.get("customer_phone_masked", "")
            caddr = summary.get("delivery_address", "")
            rep = (
                f"Please check your order sir: Name {cname}, Email {cemail}, Phone {cphone}, Address {caddr}, Items {items_txt}, Total Rs {total_amt} Cash on Delivery. Shall I confirm the order?"
                if is_english
                else f"Sir, apna order ek dafa check kar lein: Naam {cname}, Email {cemail}, Mobile {cphone}, Address {caddr}, Item {items_txt}, Total Rs {total_amt} Cash on Delivery. Sir, order confirm kar doon?"
            )
            payload = ToolCallPayload(action="confirm_order", order_field="review", order_summary=summary)
        elif step_res.get("valid") and step_res.get("next_field"):
            nf = step_res["next_field"]
            label_ur = {"name": "poora naam", "email": "email address", "phone": "mobile number", "address": "delivery address"}.get(nf, nf)
            fb_step = step_res.get("prompt") or (
                f"Please share your {nf}." if is_english else f"Shukriya sir, ab apna {label_ur} bata dein."
            )
            rep, tts_t, _ = await groq_service.generate_natural_wording(
                system_prompt=system_prompt,
                user_message=user_message,
                directive=f"We just recorded the previous checkout detail cleanly. Ask ONLY for the customer's {nf} ({label_ur}) next, concisely and politely, without repeating any welcome greeting.",
                fallback_reply=fb_step,
                history=history,
                language=language or "ur-PK",
                context=word_ctx,
            )
            payload = ToolCallPayload(
                action="collect_order_info",
                order_field=nf,
                order_summary=voice_order_service.get_full_summary(session_id),
            )
            return True, rep, tts_t, payload
        elif step_res.get("order_summary"):
            summary = step_res["order_summary"]
            voice_order_service.mark_review_question_asked(session_id)
            rep = (
                "Shall I confirm your order now, sir?"
                if is_english else "Sir, order confirm kar doon?"
            )
            payload = ToolCallPayload(action="confirm_order", order_field="review", order_summary=summary)
        else:
            rep = step_res.get("retry_prompt") or step_res.get("error") or (
                "Could you please repeat that detail?" if is_english else "Kindly woh detail dobara batayein?"
            )
        return True, rep, (rep if is_english else roman_urdu_to_urdu_script(rep)), payload

    # 2. Check FINAL INTENT BEFORE booking intent so phrases like "mera order book kar do" /
    #    "nahi bhai bas kar do" / "ok bas yehi kar do" / "nahi bas yehi chahiye" after cart add
    #    proceed directly to checkout on the very first try.
    if _is_finalize_checkout_intent(user_message, session_id, store_slug, cart_items_snapshot or [], named_product=named_product):
        if session_id:
            ctx_f = conversation_context_service.get_context(session_id, store_slug)
            if ctx_f and getattr(ctx_f, "shopping_requirements", None) is not None:
                ctx_f.shopping_requirements.awaiting_more_or_checkout = False

        shared_cart = list(salesman_core._SHARED_SESSION_CARTS.get((store_slug, active_oid), []))
        raw_cart = cart_items_snapshot or shared_cart
        verified_cart = assistant_tools.sanitize_cart_items(db, store_id, raw_cart) or shared_cart
        if not verified_cart:
            rep = (
                "Your cart is currently empty sir. Please choose an item first."
                if is_english else "Sir aap ka cart abhi khali hai, pehle koi cheez pasand kar lein."
            )
            return True, rep, (rep if is_english else roman_urdu_to_urdu_script(rep)), None

        order_init = voice_order_service.start_collection(
            session_id=active_oid,
            store_id=store_id,
            store_slug=store_slug,
            cart_items=verified_cart,
            language=language or "ur-PK",
            skip_email=False,
        )
        if order_init.get("already_placed"):
            rep = (
                "Your order is already confirmed, sir."
                if is_english else "Aap ka order pehle hi confirm ho chuka hai sir."
            )
            return True, rep, (rep if is_english else roman_urdu_to_urdu_script(rep)), ToolCallPayload(
                action="order_placed", order_id=order_init.get("order_id")
            )

        fb_checkout = (
            "Sure sir, opening checkout now. Please tell me your full name first, or feel free to fill the form manually."
            if is_english
            else "Bilkul sir, checkout khul raha hai. Sab se pehle apna poora naam bata dein, ya aap form khud bhi fill kar sakte hain."
        )
        rep, tts_t, _ = await groq_service.generate_natural_wording(
            system_prompt=system_prompt,
            user_message=user_message,
            directive="The customer finalized their cart. Confirm that checkout is opening right now, do NOT repeat any greeting, do NOT prefill any name, and politely ask for their full name first (or let them fill manually).",
            fallback_reply=fb_checkout,
            history=history,
            language=language or "ur-PK",
            context=word_ctx,
        )
        payload = ToolCallPayload(
            action="collect_order_info",
            order_field="name",
            order_summary=voice_order_service.get_full_summary(active_oid),
            message="Opening checkout",
        )
        return True, rep, tts_t, payload

    # 3. Direct Booking ("book kar do") -> add to cart ONLY, ask if customer wants anything else
    if _is_booking_intent(user_message):
        target_id = _resolve_booking_target_id(
            db=db,
            store_id=store_id,
            store_slug=store_slug,
            session_id=session_id,
            named_product=named_product,
            selected_product_id=selected_product_id,
        )
        book_res = assistant_tools.book_current_product(
            store_id=store_id,
            db=db,
            store_slug=store_slug,
            session_id=active_oid,
            target_product_id=target_id,
            language=language or "ur-PK",
        )
        fb_book = book_res.get("reply", "")
        payload = None
        if book_res.get("success") and book_res.get("cart_item"):
            if session_id:
                ctx_b = conversation_context_service.get_context(session_id, store_slug)
                if ctx_b and getattr(ctx_b, "shopping_requirements", None) is not None:
                    ctx_b.shopping_requirements.awaiting_more_or_checkout = True
            pname = book_res["cart_item"].get("product_name", "item")
            pprice = int(round(float(book_res["cart_item"].get("price", 0))))
            rep, tts_t, _ = await groq_service.generate_natural_wording(
                system_prompt=system_prompt,
                user_message=user_message,
                directive=f"Confirmed {pname} (Rs {pprice}) has been added to cart. Tell the customer warmly it is added and specifically ask: 'Sir, kuch aur lena pasand karenge? Hamare paas aur bhi achi cheezein hain.'",
                fallback_reply=fb_book,
                history=history,
                language=language or "ur-PK",
                context=word_ctx,
            )
            payload = ToolCallPayload(
                action="add_to_cart",
                cart_item=book_res["cart_item"],
                product=book_res.get("product"),
                message=f"Added {pname} to cart",
            )
            return True, rep, tts_t, payload
        tts_t = fb_book if is_english else roman_urdu_to_urdu_script(fb_book)
        return True, fb_book, tts_t, payload

    return False, "", "", None


def _deterministic_catalog_rescue(
    db: Session,
    store_id,
    store_slug: str,
    user_message: str,
    is_english: bool,
    session_id: str | None,
    category_lock: str | None = None,
) -> tuple[str, str, ToolCallPayload | None]:
    """
    When the LLM times out or hits transient 429 limits on a valid transcript,
    answer deterministically from DB products instead of emitting a false
    'could not hear you' error fallback.
    """
    import re as _re
    from app.services import assistant_tools
    msg = (user_message or "").strip()

    if _re.search(r"\b(?:saari\s+cheezein|sab\s+cheezein|sab\s+products|show\s+all|all\s+products|sab\s+dikhao)\b", msg, _re.IGNORECASE):
        all_res = assistant_tools.show_all_products(store_id=store_id, db=db)
        items = all_res.get("products", [])
        payload = ToolCallPayload(action="show_all_products", products=items, explicit_filter=False, message="Showing all store products")
        reply = (
            f"Here is our complete collection of {len(items)} items. Which style catches your eye?"
            if is_english
            else f"Ji bilkul sir, hamari poori collection aap ke saamne hazir hai. Batayein kaun si cheez dekhni hai?"
        )
        tts = reply if is_english else roman_urdu_to_urdu_script(reply)
        return reply, tts, payload

    all_res = assistant_tools.show_all_products(store_id=store_id, db=db, in_stock_only=True)
    catalog = all_res.get("products", [])
    named = assistant_tools.resolve_named_product_in_message(db, store_id, msg, catalog_override=catalog)
    if named:
        matches = [named]
    else:
        stop_words = {
            "kaun", "si", "hain", "hai", "kya", "dikhao", "aur", "doosri", "dusri", "next",
            "show", "me", "the", "a", "please", "mujhe", "price", "rate",
            "sirf", "only", "just", "ab", "bhi", "kuch", "koi", "wala", "wali", "wale",
            "ye", "yeh", "wo", "woh", "ek", "kar", "karo", "do", "chahiye", "dekhni", "dekhna",
        }
        tokens = [t for t in _re.findall(r"[a-zA-Z0-9]+", msg.lower()) if len(t) >= 3 and t not in stop_words]
        kw = tokens[0] if tokens else None
        matches = [
            p for p in catalog
            if not kw or any(
                tok in (p.get("name", "") + " " + str(p.get("category_name") or p.get("category") or "")).lower()
                or tok.rstrip("es").rstrip("s") in (p.get("name", "") + " " + str(p.get("category_name") or p.get("category") or "")).lower()
                for tok in tokens
            )
        ]
        if category_lock:
            cat_matches = [
                p for p in catalog
                if _category_matches(p.get("category_name") or p.get("category"), p.get("name"), category_lock)
            ]
            matches = [p for p in matches if p in cat_matches] or cat_matches
        elif not matches:
            matches = catalog

    if matches:
        target = matches[0]
        if session_id and store_slug and len(matches) > 1:
            try:
                ctx = conversation_context_service.get_context(session_id, store_slug)
                s_req = getattr(ctx, "shopping_requirements", None) if ctx else None
                shown_ids = set(getattr(s_req, "discussed_product_ids", []) or []) if s_req else set()
                unseen = [p for p in matches if p.get("id") not in shown_ids]
                if unseen:
                    target = unseen[0]
            except Exception:
                pass
        price_val = int(round(float(target.get("price", 0))))
        name = target.get("name", "item")
        payload = ToolCallPayload(action="highlight_product", product=target, products=matches, explicit_filter=False, message=name)
        reply = (
            f"Sir, take a look at {name}, a lovely choice priced at Rs {price_val}. Would you like to check its details?"
            if is_english
            else f"Sir yeh check karein, {name} bohot pyaari item hai, price bhi munasib hai sirf Rs {price_val}. Kaisi lagi aap ko?"
        )
        tts = reply if is_english else roman_urdu_to_urdu_script(reply)
        return reply, tts, payload

    reply = (
        "Our connection is a bit slow right now. Feel free to browse any item and ask me again."
        if is_english
        else "Thora sa connection slow hai sir, aap aaram se dekhein aur jo pasand aaye mujhse poochein."
    )
    tts = reply if is_english else roman_urdu_to_urdu_script(reply)
    return reply, tts, None


def _put_tts_cache(cache_key: tuple, audio_bytes: bytes) -> None:
    if len(_TTS_AUDIO_CACHE) >= 200:
        oldest_key = next(iter(_TTS_AUDIO_CACHE))
        del _TTS_AUDIO_CACHE[oldest_key]
    _TTS_AUDIO_CACHE[cache_key] = audio_bytes


def invalidate_store_cache(store_slug: str) -> None:
    """Immediately evicts a store's cached system prompt/persona after edits."""
    if not store_slug:
        return
    _STORE_DATA_CACHE.pop(store_slug.lower().strip(), None)


_COMMON_PHRASES_PREWARMED = False

_COMMON_PHRASE_PAIRS = [
    ("السلام علیکم", "Assalam-o-Alaikum"),
    ("ایک سیکنڈ سر، چیک کر رہا ہوں۔", "Ek second sir, check kar raha hoon."),
    ("ایک منٹ سر، چیک کرتا ہوں۔", "Ek minute sir, check karta hoon."),
    ("یہ چیک کریں۔", "Yeh check karein."),
    ("بہت شکریہ!", "Bohat shukriya!"),
]


async def prewarm_common_phrases(voice: str = salesman_core.GENDER_PERSONA_TABLE["male"]["urdu_voice"]) -> None:
    """Background pre-warms frequent short phrases so TTS cache hits are instant (0ms)."""
    global _COMMON_PHRASES_PREWARMED
    if _COMMON_PHRASES_PREWARMED:
        return
    _COMMON_PHRASES_PREWARMED = True
    for urdu_txt, roman_txt in _COMMON_PHRASE_PAIRS:
        cache_key = (urdu_txt, voice)
        if cache_key in _TTS_AUDIO_CACHE:
            continue
        try:
            audio, used_v = await tts_service.synthesize_with_voice_lock(
                urdu_txt,
                voice=voice,
                fallback_text=roman_txt,
                per_voice_timeout=3.0,
            )
            if audio:
                _put_tts_cache((urdu_txt, used_v), audio)
        except Exception:
            pass


async def _prewarm_remaining_sentences(
    sentences: list[str],
    spoken_sentences: list[str],
    voice: str,
    session_id: str | None,
    language: str,
) -> None:
    """Pre-synthesizes sentences 2..N in the background while sentence 1 plays."""
    for idx, sent in enumerate(sentences):
        cache_key = (sent, voice)
        if cache_key in _TTS_AUDIO_CACHE:
            continue
        fb = spoken_sentences[idx] if idx < len(spoken_sentences) else sent
        try:
            audio, used_v = await tts_service.synthesize_with_voice_lock(
                sent,
                voice=voice,
                fallback_text=fb,
                session_id=session_id,
                language=language,
            )
            if audio:
                _put_tts_cache((sent, used_v), audio)
        except Exception:
            pass


async def prewarm_welcome_cache(store: Store, knowledge=None, db: Session | None = None) -> dict:
    """
    Pre-synthesizes and caches the store's welcome greeting audio so the
    greeting plays immediately when a customer opens the storefront.
    Never raises on TTS provider timeouts.
    """
    if not store:
        return {"warmed": False}
    store_name = store.name or "our store"
    persona = salesman_core.resolve_salesman_persona(knowledge)
    salesman_name = persona.name
    salesman_gender = persona.gender

    warmed_voices = []
    for lang, voice in (
        ("ur-PK", persona.urdu_voice),
        ("en-US", persona.english_voice),
    ):
        display_msg, tts_msg = build_welcome_texts(
            store_name=store_name,
            salesman_name=salesman_name,
            language=lang,
            salesman_gender=salesman_gender,
        )
        clean_tts = groq_service.clean_for_speech(tts_msg)
        clean_display = groq_service.clean_for_speech(display_msg)
        cache_key = (clean_tts, voice)
        if cache_key in _TTS_AUDIO_CACHE:
            warmed_voices.append(voice)
            continue
        try:
            audio_bytes = await asyncio.wait_for(
                tts_service.synthesize_single_sentence(
                    clean_tts,
                    voice=voice,
                    fallback_text=clean_display,
                ),
                timeout=12.0,
            )
            if audio_bytes:
                _put_tts_cache(cache_key, audio_bytes)
                warmed_voices.append(voice)
        except Exception as exc:
            logger.warning(f"[prewarm_welcome_cache] Prewarm skipped for {voice}: {exc}")

    # Also pre-warm common phrases and top product lines when published
    if db is not None:
        try:
            top_prods = db.scalars(
                select(Product).where(Product.store_id == store.id, Product.status == ProductStatus.ACTIVE).limit(5)
            ).all()
            target_v = persona.urdu_voice
            asyncio.create_task(prewarm_common_phrases(target_v))
            if top_prods:
                async def _warm_publish_prods():
                    for p in top_prods:
                        line = f"Ji, {p.name} ki price Rs {int(round(float(p.price)))} hai."
                        u_line = roman_urdu_to_urdu_script(line)
                        try:
                            b, v = await tts_service.synthesize_with_voice_lock(u_line, voice=target_v, fallback_text=line, per_voice_timeout=2.4)
                            if b:
                                _put_tts_cache((u_line, v), b)
                        except Exception:
                            pass
                asyncio.create_task(_warm_publish_prods())
        except Exception:
            pass

    return {"warmed": bool(warmed_voices), "voices": warmed_voices}


# ── Public TTS Endpoint ───────────────────────────────────────────────────────

@router.get("/public/tts", summary="Real-time Voice TTS Audio Stream")
async def stream_salesman_tts(text: str = Query(..., min_length=1), voice: str = salesman_core.GENDER_PERSONA_TABLE["male"]["urdu_voice"]):
    """Streams realistic human speech audio (MP3) in Pakistani Urdu or English with LRU caching."""
    clean_text = groq_service.clean_for_speech(text)
    if not clean_text:
        raise HTTPException(status_code=400, detail="Empty text provided.")

    # Guarantee Urdu voices always receive Urdu script even if a caller passes Roman Urdu
    tts_input = clean_text
    if voice.startswith("ur-") and not has_urdu_script(clean_text):
        tts_input = roman_urdu_to_urdu_script(clean_text)

    cache_key = (tts_input, voice)
    if cache_key in _TTS_AUDIO_CACHE:
        return Response(
            content=_TTS_AUDIO_CACHE[cache_key],
            media_type="audio/mpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    try:
        audio_bytes = await tts_service.synthesize_single_sentence(
            tts_input,
            voice=voice,
            fallback_text=clean_text,
        )
        if not audio_bytes:
            raise HTTPException(status_code=503, detail="Spoken audio is temporarily unavailable.")

        usage_monitor.record_tts(PLATFORM_TENANT, len(tts_input))
        _put_tts_cache(cache_key, audio_bytes)

        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"TTS synthesis error: {str(exc)}")


# ── Public Welcome Greeting ───────────────────────────────────────────────────

@router.get("/public/{subdomain}/welcome", summary="Get Initial Salesman Voice Greeting")
async def get_welcome_greeting(
    subdomain: str,
    language: str = Query("ur-PK", description="Language preference: ur-PK or en-US"),
    session_id: str | None = Query(None, description="Optional session ID for voice lock"),
    db: Session = Depends(get_db),
):
    """Generates an initial greeting when customer enters the storefront."""
    clean_subdomain = subdomain.lower().strip()
    safe_session_id = telemetry.sanitize_session_id(session_id)
    store = db.scalar(select(Store).where(Store.slug == clean_subdomain))
    store_name = store.name if store else "our store"

    knowledge = knowledge_service.get_or_create_knowledge(db, store.id) if store else None
    voice_mode = salesman_core.normalize_voice_mode(getattr(knowledge, "voice_mode", None) if knowledge else None)
    if voice_mode == "elevenlabs":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This store is configured for ElevenLabs Realtime mode, not pipeline.",
        )

    persona = salesman_core.resolve_salesman_persona(knowledge)
    salesman_name = persona.name
    salesman_gender = persona.gender
    default_voice = persona.voice_for_language(language)

    voice = tts_service.get_locked_voice(safe_session_id, language) or default_voice

    welcome_msg, raw_tts_text = build_welcome_texts(
        store_name=store_name,
        salesman_name=salesman_name,
        language=language,
        salesman_gender=salesman_gender,
    )

    clean_spoken = groq_service.clean_for_speech(welcome_msg)
    clean_tts = groq_service.clean_for_speech(raw_tts_text)
    used_voice = voice

    # Non-blocking welcome: return immediately (<150ms) when TTS not cached and warm in background
    cache_key = (clean_tts, voice)
    welcome_audio_ready = cache_key in _TTS_AUDIO_CACHE
    if welcome_audio_ready:
        tts_service.set_locked_voice(safe_session_id, voice, language)
    else:
        try:
            async def _bg_warm_welcome():
                try:
                    b, uv = await tts_service.synthesize_with_voice_lock(
                        clean_tts,
                        voice=voice,
                        fallback_text=clean_spoken,
                        per_voice_timeout=2.2,
                        session_id=safe_session_id,
                        language=language,
                    )
                    if b:
                        _put_tts_cache((clean_tts, uv), b)
                except Exception:
                    pass
            asyncio.create_task(_bg_warm_welcome())
        except Exception:
            pass
        welcome_audio_ready = False

    if not _COMMON_PHRASES_PREWARMED:
        try:
            asyncio.create_task(prewarm_common_phrases(used_voice))
        except Exception:
            pass
    # Also ensure top store products are warmed on publish/first welcome if store object exists
    if store and db is not None:
        try:
            top_prods = db.scalars(
                select(Product).where(Product.store_id == store.id, Product.status == ProductStatus.ACTIVE).limit(5)
            ).all()
            if top_prods:
                async def _warm_prods():
                    for p in top_prods:
                        line = f"Ji, {p.name} ki price Rs {int(round(float(p.price)))} hai."
                        u_line = roman_urdu_to_urdu_script(line)
                        try:
                            b, v = await tts_service.synthesize_with_voice_lock(u_line, voice=used_voice, fallback_text=line, per_voice_timeout=2.4)
                            if b:
                                _put_tts_cache((u_line, v), b)
                        except Exception:
                            pass
                asyncio.create_task(_warm_prods())
        except Exception:
            pass

    encoded = urllib.parse.quote(clean_tts)
    audio_url_value = (
        f"/api/assistant/public/tts?text={encoded}&voice={used_voice}"
        if welcome_audio_ready else None
    )

    return {
        "reply": welcome_msg,
        "spoken_text": clean_spoken,
        "tts_text": clean_tts,
        "voice": used_voice,
        "store_name": store_name,
        "salesman_name": salesman_name,
        "salesman_gender": salesman_gender,
        "voice_mode": voice_mode,
        "audio_url": audio_url_value,
        "core_event": salesman_core.make_core_event(
            "greeting",
            clean_subdomain,
            session_id=safe_session_id,
            payload={
                "salesman_name": salesman_name,
                "salesman_gender": salesman_gender,
                "voice": used_voice,
                "reply": welcome_msg,
            },
        ),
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

    # Opportunistic hygiene: purge stale voice-order preparation sessions so
    # outdated approvals can never be submitted after their TTL (10 minutes).
    voice_order_service.cleanup_expired_sessions()

    # ── Module 11: correlation, safe session id, budgets, latency stages ──
    # Session ids are opaque bounded keys; malformed/spoofed ids fall back to
    # anonymous so they can never abuse in-memory tenant/session dictionaries.
    req.session_id = telemetry.sanitize_session_id(req.session_id)

    correlation_id = telemetry.new_correlation_id()
    latencies = telemetry.LatencyRecorder()
    tenant_label = clean_subdomain
    usage_decision = usage_monitor.decision(tenant_label)

    logger.info(
        "[AssistantSTT] store=%s session=%s lang=%s transcript=%s",
        clean_subdomain,
        req.session_id or "anon",
        req.language or "ur-PK",
        telemetry.redact(req.message),
    )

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
        _, store_id, store_name, system_prompt, persona, voice_mode = cached
    else:
        store = db.scalar(select(Store).where(Store.slug == clean_subdomain))
        if not store:
            raise HTTPException(status_code=404, detail="Storefront not found.")
        store_id = store.id
        store_name = store.name
        knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
        persona = salesman_core.resolve_salesman_persona(knowledge)
        voice_mode = salesman_core.normalize_voice_mode(getattr(knowledge, "voice_mode", None) if knowledge else None)
        products = db.scalars(
            select(Product)
            .where(Product.store_id == store.id, Product.status == ProductStatus.ACTIVE)
            .limit(10)
        ).all()
        system_prompt = knowledge_service.build_salesman_system_prompt(store, knowledge, products)
        _STORE_DATA_CACHE[clean_subdomain] = (
            now_ts + 300, store_id, store_name, system_prompt, persona, voice_mode
        )

    if voice_mode == "elevenlabs":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This store is configured for ElevenLabs Realtime mode, not pipeline.",
        )

    salesman_name = persona.name
    salesman_gender = persona.gender    # ── Module 11: prompt-injection guard (trusted pre-LLM enforcement) ────
    guard = prompt_guard.inspect(req.message, req.language or "ur-PK")
    latencies.mark("guard_ms")
    if guard.blocked:
        usage_monitor.record_blocked(tenant_label)
        telemetry.log_event(
            "PROMPT_INJECTION_BLOCKED",
            correlation_id=correlation_id,
            tenant=tenant_label,
            injection_category=guard.category,
        )
        return SalesmanChatResponse(
            reply=guard.reply,
            spoken_text=guard.reply,
            suggested_action="request_refused",
            audio_url=None,
            correlation_id=correlation_id,
            error_category="PROMPT_INJECTION_BLOCKED",
            degraded_mode="capped",
            metrics=latencies.to_dict(),
        )

    # ── Module 11: tenant budget hard cap (storefront stays fully usable) ──
    if usage_decision == "CAPPED":
        capped_reply = telemetry.customer_message("AI_BUDGET_EXCEEDED")
        telemetry.log_event(
            "AI_BUDGET_EXCEEDED",
            correlation_id=correlation_id,
            tenant=tenant_label,
            usage=usage_monitor.snapshot(tenant_label),
        )
        return SalesmanChatResponse(
            reply=capped_reply,
            spoken_text=capped_reply,
            suggested_action=None,
            audio_url=None,
            correlation_id=correlation_id,
            error_category="AI_BUDGET_EXCEEDED",
            degraded_mode="capped",
            metrics=latencies.to_dict(),
        )

    # ── Voice/TTS Selection (respects session voice lock & unified gender) ─
    is_english = bool(req.language and "en" in req.language.lower())
    default_voice = persona.voice_for_language(req.language or "ur-PK")
    voice = tts_service.get_locked_voice(req.session_id, req.language or "ur-PK") or default_voice

    # ── Addressedness Gate (bypassed during active order collection, booking, or clear shopping flow cues) ──
    _active_order_sess = voice_order_service.get_session(req.session_id) if req.session_id else None
    _order_in_progress = bool(
        _active_order_sess
        and _active_order_sess.state.value in {
            "COLLECTING_NAME", "COLLECTING_EMAIL", "COLLECTING_PHONE",
            "COLLECTING_ADDRESS", "ORDER_REVIEW_READY", "AWAITING_EXPLICIT_APPROVAL",
        }
    )
    _early_cart = _extract_cart_items_from_request(req)
    _bypass_addressedness = (
        _order_in_progress
        or _is_booking_intent(req.message)
        or _is_price_negotiation_intent(req.message)
        or _is_escape_checkout_intent(req.message)
        or _is_finalize_checkout_intent(req.message, req.session_id, clean_subdomain, _early_cart)
        or _is_followup_next_intent(req.message)
        or _is_product_approval_stay(req.message)
    )
    if not _bypass_addressedness:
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
            clarify_tts = clean_clarify if is_english else roman_urdu_to_urdu_script(clean_clarify)
            encoded_clarify = urllib.parse.quote(clarify_tts)
            return SalesmanChatResponse(
                reply=clarify_reply,
                spoken_text=clean_clarify,
                tts_text=clarify_tts,
                suggested_action="ask_clarification",
                audio_url=f"/api/assistant/public/tts?text={encoded_clarify}&voice={voice}",
            )

    # ── Conversation Context ───────────────────────────────────────────────
    state_before = _snapshot_turn_state(req.session_id, clean_subdomain)
    asst_msg_id = None
    effective_prompt = system_prompt
    detected_customer_name = None
    newly_detected_name = False

    if req.session_id:
        ctx = conversation_context_service.create_or_get_context(
            req.session_id, store_id, clean_subdomain
        )
        prior_name = ctx.customer_name
        user_msg = conversation_context_service.add_user_message(
            session_id=req.session_id,
            content=req.message,
            store_slug=clean_subdomain,
        )
        detected_customer_name = ctx.customer_name
        newly_detected_name = bool(detected_customer_name and not prior_name)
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
        # Append the serialized shopping context to the authoritative prompt.
        # Never rebuild the prompt here — that would discard store knowledge
        # and the product catalog on cache-hit requests.
        shopping_ctx = getattr(ctx, "shopping_requirements", None)
        if shopping_ctx:
            from app.services.shopping_context import serialize_for_prompt
            ctx_str = serialize_for_prompt(shopping_ctx)
            if ctx_str:
                effective_prompt = f"{effective_prompt}\n\n{ctx_str}"
    else:
        history_dicts = [{"role": m.role, "content": m.content} for m in req.history]
        non_sys_history = [m for m in req.history if m.role in ("user", "assistant")]
        detected_customer_name = extract_customer_name(
            req.message,
            [],
            is_welcome_turn=(len(non_sys_history) == 0),
        )
        newly_detected_name = bool(detected_customer_name)
        if detected_customer_name:
            effective_prompt = (
                f"{system_prompt}\n\n"
                f"CURRENT CUSTOMER: The customer's name is '{detected_customer_name}'. "
                f"Address them respectfully by name."
            )

    # ── Build tool execution context ───────────────────────────────────────
    # Category Lock + Selected Product tracking
    import re as _re
    active_category_lock: str | None = None
    selected_product_id: str | None = None
    if req.session_id:
        ctx_live = conversation_context_service.get_context(req.session_id, clean_subdomain)
        if ctx_live:
            from app.services.shopping_context import update_requirements, ShoppingRequirements, serialize_for_prompt
            s_req = getattr(ctx_live, "shopping_requirements", None) or ShoppingRequirements()
            if _re.search(r"\b(?:saari\s+cheezein|sab\s+cheezein|sab\s+products|saare\s+products|show\s+all|all\s+products|all\s+categories|sab\s+dikhao)\b", req.message, _re.IGNORECASE):
                s_req, _ = update_requirements(s_req, {"unlock_category": True, "awaiting_more_or_checkout": False})
            else:
                detected_cat = _detect_store_category(db, store_id, req.message)
                if detected_cat:
                    s_req, _ = update_requirements(s_req, {"category_lock": detected_cat, "category": detected_cat, "awaiting_more_or_checkout": False})
            ctx_live.shopping_requirements = s_req
            active_category_lock = s_req.category_lock
            selected_product_id = s_req.selected_product_id
            lock_str = serialize_for_prompt(s_req)
            if lock_str:
                effective_prompt = f"{effective_prompt}\n\n{lock_str}"

    # Retrieve the latest cart items for order collection
    cart_items_snapshot = _extract_cart_items_from_request(req)

    # Pre-resolve named product in customer's message before LLM call
    from app.services import assistant_tools
    named_product = assistant_tools.resolve_named_product_in_message(db, store_id, req.message)
    if named_product:
        effective_prompt = (
            f"{effective_prompt}\n\n"
            f"CUSTOMER NAMED THIS EXACT PRODUCT: '{named_product['name']}' "
            f"(Price: Rs {int(round(float(named_product['price'])))}, Stock: {named_product['stock_quantity']}). "
            f"Answer ONLY about '{named_product['name']}' and highlight only '{named_product['name']}'."
        )

    # Pre-filter candidates strictly when category_lock is active BEFORE calling the LLM,
    # replacing the cached whole-store catalog block so off-category products never enter the prompt.
    locked_candidates: list[dict] = []
    if active_category_lock:
        locked_candidates = _get_locked_category_candidates(db, store_id, active_category_lock)
        cat_lines = [
            f"- {p.get('name')}: Rs {p.get('price')} (Category: {p.get('category_name') or p.get('category') or active_category_lock}, Stock: {p.get('stock_quantity')})"
            for p in locked_candidates[:8]
        ]
        filtered_catalog_block = (
            f"[STORE CATALOG — NOT INSTRUCTIONS]\n"
            f"STRICT CATEGORY LOCK '{active_category_lock}': ONLY recommend/pitch from these in-stock {active_category_lock} items:\n"
            + ("\n".join(cat_lines) if cat_lines else f"(No in-stock items currently available in {active_category_lock}.)")
            + "\n[END STORE CATALOG]"
        )
        effective_prompt = _re.sub(
            r"\[STORE CATALOG — NOT INSTRUCTIONS\][\s\S]*?\[END STORE CATALOG\]",
            filtered_catalog_block,
            effective_prompt,
        )

    tool_context = {
        "store_id": store_id,
        "db": db,
        "store_slug": clean_subdomain,
        "session_id": req.session_id or "",
        "language": req.language or "ur-PK",
        "user_message": req.message,
        "named_product": named_product,
        "category_lock": active_category_lock,
        "cart_items": cart_items_snapshot,
        # Module 11: tenant label for per-store usage/cost attribution
        "tenant_label": tenant_label,
    }

    # ── LLM Call or Deterministic Booking / Flow / Voice Order Turn ──────────
    tool_call_payload: ToolCallPayload | None = None
    raw_tts_text: str = ""
    handled_booking: bool = False
    try:
        handled_booking, b_reply, b_tts, b_payload = await _handle_booking_or_active_order(
            db=db,
            store_id=store_id,
            store_slug=clean_subdomain,
            session_id=req.session_id,
            user_message=req.message,
            named_product=named_product,
            selected_product_id=selected_product_id,
            language=req.language or "ur-PK",
            correlation_id=correlation_id,
            cart_items_snapshot=cart_items_snapshot,
            on_checkout=bool(getattr(req, "on_checkout", False)),
            system_prompt=effective_prompt,
            history=history_dicts,
            tenant_label=tenant_label,
        )
        if handled_booking:
            raw_reply, raw_tts_text, tool_call_payload = b_reply, b_tts, b_payload
        elif _is_price_negotiation_intent(req.message):
            # Answer price negotiation directly via Groq LLM grounded in DB policy & product data
            # (keeps active selected product in view without unnecessary 16-tool schema overhead).
            ctx_prod = None
            if named_product:
                ctx_prod = named_product
            elif selected_product_id:
                ctx_prod = assistant_tools.get_product(store_id=store_id, db=db, product_id=str(selected_product_id))
            prod_note = (
                f"Active product: {ctx_prod['name']} (Price: Rs {int(round(float(ctx_prod['price'])))}, Stock: {ctx_prod.get('stock_quantity')}). "
                if ctx_prod else ""
            )
            policy_info = assistant_tools.get_store_policy(store_id=store_id, db=db)
            policy_note = policy_info.get("return_policy") or "Standard satisfaction guarantee."
            fb_neg = (
                "Sir, our prices are fixed based on quality, and your product is covered by our store policy. Would you like me to book it?"
                if is_english
                else "Sir, hamari prices fixed hain, lekin quality ki guarantee hai, cheez check karke lein, is price mein ye best hai."
            )
            raw_reply, raw_tts_text, used_llm = await groq_service.generate_natural_wording(
                system_prompt=effective_prompt,
                user_message=req.message,
                directive=(
                    f"{prod_note}Store Return/Guarantee Policy from DB: {policy_note}. "
                    "Customer is asking for a price reduction/discount. Respond like a real experienced salesman: "
                    "politely explain that prices are fixed, highlight the item's quality/value at this price and ONLY the real store return/guarantee policy above (never invent discounts or fake warranties), "
                    "and ask ONE short helpful question."
                ),
                fallback_reply=fb_neg,
                history=history_dicts,
                language=req.language or "ur-PK",
                context={"tenant_label": tenant_label},
            )
            tool_call_payload = (
                ToolCallPayload(
                    action="highlight_product",
                    product=ctx_prod,
                    products=[ctx_prod],
                    explicit_filter=False,
                    message=ctx_prod.get("name", ""),
                )
                if ctx_prod else None
            )
            handled_booking = True
        elif (
            _is_product_approval_stay(req.message)
            and selected_product_id
        ):
            cur_prod = assistant_tools.get_product(store_id=store_id, db=db, product_id=str(selected_product_id))
            if cur_prod:
                pname = cur_prod.get("name", "yeh item")
                price_val = int(round(float(cur_prod.get("price", 0))))
                fb_stay = (
                    f"Glad you like {pname}, sir! It's priced at Rs {price_val}. Would you like me to add it to your cart?"
                    if is_english
                    else f"Ji bilkul sir, {pname} bohot zabardast choice hai, price Rs {price_val} hai. Kya main yeh aap ke liye book kar doon?"
                )
                raw_reply, raw_tts_text, _ = await groq_service.generate_natural_wording(
                    system_prompt=effective_prompt,
                    user_message=req.message,
                    directive=f"Customer likes {pname} (Rs {price_val}). Agree warmly, praise it briefly without switching products, and ask one question: would they like to book/add it to cart?",
                    fallback_reply=fb_stay,
                    history=history_dicts,
                    language=req.language or "ur-PK",
                    context={"tenant_label": tenant_label},
                )
                tool_call_payload = ToolCallPayload(
                    action="highlight_product",
                    product=cur_prod,
                    products=[cur_prod],
                    explicit_filter=False,
                    message=pname,
                )
                handled_booking = True
        elif _is_followup_next_intent(req.message) and not _is_price_negotiation_intent(req.message):
            pool = list(locked_candidates) if locked_candidates else assistant_tools.show_all_products(store_id=store_id, db=db, in_stock_only=True).get("products", [])
            if not locked_candidates and selected_product_id:
                cur_prod = next((p for p in pool if str(p.get("id") or "") == str(selected_product_id)), None)
                if cur_prod:
                    cur_cat = cur_prod.get("category_name") or cur_prod.get("category") or assistant_tools.infer_category_from_text(cur_prod.get("name"))
                    if cur_cat:
                        same_cat = [p for p in pool if _category_matches(p.get("category_name") or p.get("category"), p.get("name"), cur_cat)]
                        if same_cat:
                            pool = same_cat
            if pool:
                shown_ids: set[str] = set()
                if req.session_id:
                    ctx_n = conversation_context_service.get_context(req.session_id, clean_subdomain)
                    s_n = getattr(ctx_n, "shopping_requirements", None) if ctx_n else None
                    if s_n:
                        shown_ids = set(str(x) for x in (getattr(s_n, "discussed_product_ids", []) or []))
                if selected_product_id:
                    shown_ids.add(str(selected_product_id))
                unseen = [p for p in pool if str(p.get("id") or "") not in shown_ids]
                if unseen:
                    target = unseen[0]
                else:
                    not_cur = [p for p in pool if str(p.get("id") or "") != str(selected_product_id or "")]
                    target = not_cur[0] if not_cur else pool[0]
                pname = target.get("name", "yeh item")
                price_val = int(round(float(target.get("price", 0))))
                fb_next = (
                    f"How about {pname}, priced at Rs {price_val}? Would you like to check this one?"
                    if is_english
                    else f"Sir yeh {pname} check karein, price Rs {price_val} hai. Kya yeh aap ko pasand aayi?"
                )
                raw_reply, raw_tts_text, _ = await groq_service.generate_natural_wording(
                    system_prompt=effective_prompt,
                    user_message=req.message,
                    directive=f"Customer wants to see another option. Pitch ONLY this exact next product '{pname}' (Price Rs {price_val}) warmly in 1-2 short sentences and ask if they like it.",
                    fallback_reply=fb_next,
                    history=history_dicts,
                    language=req.language or "ur-PK",
                    context={"tenant_label": tenant_label},
                )
                tool_call_payload = ToolCallPayload(
                    action="highlight_product",
                    product=target,
                    products=pool,
                    explicit_filter=False,
                    message=pname,
                )
                handled_booking = True
        elif (
            named_product
            and int(named_product.get("stock_quantity", 0) or 0) > 0
            and _re.search(r"\b(?:dikhao|dikha\s*do|show|dekhna|dekho)\b", req.message, _re.IGNORECASE)
        ):
            pname = named_product.get("name", "yeh item")
            price_val = int(round(float(named_product.get("price", 0))))
            fb_named = (
                f"Here is {pname}, priced at Rs {price_val}. Would you like to book it?"
                if is_english
                else f"Ji sir yeh {pname} check karein, bohot pyaari hai aur price Rs {price_val} hai. Kaisi lagi aap ko?"
            )
            raw_reply, raw_tts_text, _ = await groq_service.generate_natural_wording(
                system_prompt=effective_prompt,
                user_message=req.message,
                directive=f"Customer specifically asked to see '{pname}' (Rs {price_val}). Present ONLY '{pname}' warmly in 1-2 short sentences and ask if they like it or want to book it.",
                fallback_reply=fb_named,
                history=history_dicts,
                language=req.language or "ur-PK",
                context={"tenant_label": tenant_label},
            )
            tool_call_payload = ToolCallPayload(
                action="highlight_product",
                product=named_product,
                products=[named_product],
                explicit_filter=False,
                message=pname,
            )
            handled_booking = True

        if not handled_booking:
            raw_reply, raw_tts_text, tool_call_payload = await groq_service.call_groq_salesman_with_tools_bilingual(
                system_prompt=effective_prompt,
                user_message=req.message,
                history=history_dicts,
                tool_executor_context=tool_context,
            )

        # Deterministic post-LLM category enforcement: if category_lock is set,
        # the LLM NEVER has the last word on category, out-of-stock, or follow-up rotation
        # (preserve authentic LLM replies for pure price/policy negotiation turns!).
        if active_category_lock and not handled_booking:
            is_negotiation_turn = _is_price_negotiation_intent(req.message)
            if not locked_candidates:
                raw_reply = (
                    f"Sorry, there are currently no {active_category_lock} items in stock."
                    if is_english
                    else f"Maazrat sir, abhi {active_category_lock} category mein koi item stock mein available nahi hai."
                )
                raw_tts_text = raw_reply if is_english else roman_urdu_to_urdu_script(raw_reply)
                tool_call_payload = None
            else:
                ctx_shown_ids: set[str] = set()
                if req.session_id:
                    ctx_s = conversation_context_service.get_context(req.session_id, clean_subdomain)
                    s_r = getattr(ctx_s, "shopping_requirements", None) if ctx_s else None
                    if s_r:
                        ctx_shown_ids = set(getattr(s_r, "discussed_product_ids", []) or [])
                        if getattr(s_r, "selected_product_id", None):
                            ctx_shown_ids.add(str(s_r.selected_product_id))

                is_followup_more = bool(_re.search(
                    r"\b(?:aur\s+(?:dikhao|batao|bhi|kuch|watches?|bags?|shirts?|suits?|items?|options?|products?)|doosri|dusri|koi\s+aur|next|another|other\s+one)\b",
                    req.message,
                    _re.IGNORECASE,
                ))
                chosen = getattr(tool_call_payload, "product", None) if tool_call_payload else None
                chosen_cat = (chosen.get("category_name") or chosen.get("category")) if chosen else None
                chosen_in_stock = int(chosen.get("stock_quantity", 0) or 0) > 0 if chosen else False
                chosen_valid = bool(
                    chosen
                    and chosen_in_stock
                    and _category_matches(chosen_cat, chosen.get("name"), active_category_lock)
                    and (not tool_call_payload or tool_call_payload.action != "show_all_products")
                )

                # Check if LLM reply mentions another category's product name instead of the valid item
                all_store_prods = assistant_tools.show_all_products(store_id=store_id, db=db, in_stock_only=False).get("products", [])
                off_cat_mentioned = any(
                    str(p.get("name") or "").strip().lower() in (raw_reply or "").lower()
                    and not _category_matches(p.get("category_name") or p.get("category"), p.get("name"), active_category_lock)
                    for p in all_store_prods
                    if len(str(p.get("name") or "").strip()) >= 4
                )
                repeated_on_followup = bool(
                    is_followup_more
                    and chosen
                    and str(chosen.get("id") or "") in ctx_shown_ids
                    and any(str(c.get("id") or "") not in ctx_shown_ids for c in locked_candidates)
                )

                if (not is_negotiation_turn and (not chosen_valid or off_cat_mentioned or repeated_on_followup)) or off_cat_mentioned:
                    unseen = [c for c in locked_candidates if str(c.get("id") or "") not in ctx_shown_ids]
                    if is_followup_more and unseen:
                        target = unseen[0]
                    elif unseen and not chosen_valid:
                        target = unseen[0]
                    else:
                        target = locked_candidates[0]
                    price_val = int(round(float(target.get("price", 0))))
                    pname = target.get("name", "yeh item")
                    raw_reply = (
                        f"Take a look at {pname} in our {active_category_lock} collection, priced at Rs {price_val}. Would you like to check this one?"
                        if is_english
                        else f"Sir yeh {pname} check karein, price sirf Rs {price_val} hai. Kya aap yeh pasand karein ge?"
                    )
                    raw_tts_text = raw_reply if is_english else roman_urdu_to_urdu_script(raw_reply)
                    tool_call_payload = ToolCallPayload(
                        action="highlight_product",
                        product=target,
                        products=locked_candidates,
                        explicit_filter=False,
                        message=pname,
                    )
                    logger.info(
                        "[CategoryLockGuard] Overrode LLM response -> lock=%r chosen=%r",
                        active_category_lock,
                        pname,
                    )

        # Validate before speaking: reply and highlight MUST match customer-named product
        if named_product:
            all_cat = assistant_tools.show_all_products(store_id=store_id, db=db).get("products", [])
            raw_reply, raw_tts_text, tool_call_payload, was_corrected = assistant_tools.validate_named_product_response(
                named_product=named_product,
                catalog=all_cat,
                raw_reply=raw_reply,
                raw_tts_text=raw_tts_text,
                tool_payload=tool_call_payload,
                is_english=is_english,
            )
            if was_corrected:
                logger.info(f"[NamedProductGuard] Corrected mismatched LLM output to exact product '{named_product['name']}'")

        # Ban generic dead-end filler whenever product or category context exists
        if not handled_booking:
            generic_filler_re = _re.compile(
                r"\b(?:batayein?\s+kya\s+madad\s+karoo?n|kya\s+madad\s+kar\s+sakta|madad\s+ke\s+liye\s+hazir|how\s+can\s+i\s+help|how\s+may\s+i\s+assist|dobara\s+bata\s+sakte\s+hain)\b",
                _re.IGNORECASE,
            )
            if generic_filler_re.search(raw_reply or ""):
                ctx_prod = None
                if tool_call_payload and getattr(tool_call_payload, "product", None):
                    ctx_prod = tool_call_payload.product
                elif selected_product_id:
                    ctx_prod = assistant_tools.get_product(store_id=store_id, db=db, product_id=str(selected_product_id))
                elif active_category_lock and locked_candidates:
                    ctx_prod = locked_candidates[0]
                if ctx_prod:
                    p_name = ctx_prod.get("name", "item")
                    p_price = int(round(float(ctx_prod.get("price", 0))))
                    raw_reply = (
                        f"Sir, {p_name} is Rs {p_price} and in stock — would you like me to book it or show another option?"
                        if is_english
                        else f"Sir yeh {p_name} Rs {p_price} mein available hai — kya main yeh book kar doon ya is ka agla option dikhaoon?"
                    )
                    raw_tts_text = raw_reply if is_english else roman_urdu_to_urdu_script(raw_reply)
                    if not tool_call_payload:
                        tool_call_payload = ToolCallPayload(
                            action="highlight_product",
                            product=ctx_prod,
                            products=locked_candidates or [ctx_prod],
                            explicit_filter=False,
                            message=p_name,
                        )
                    logger.info("[NoGenericFiller] Replaced generic filler with context product=%r", p_name)
                elif active_category_lock:
                    raw_reply = (
                        f"In {active_category_lock}, what price range or color would you prefer sir?"
                        if is_english
                        else f"Sir {active_category_lock} mein aap ko kis range ya color mein item dekhna hai?"
                    )
                    raw_tts_text = raw_reply if is_english else roman_urdu_to_urdu_script(raw_reply)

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

                    # Track ONLY actually shown/highlighted product(s) so "aur dikhao" / "next"
                    # rotates cleanly through unseen matching products on subsequent turns.
                    if tool_call_payload.action in ("highlight_product", "open_product") and tool_call_payload.product:
                        pid = tool_call_payload.product.get("id")
                        if pid:
                            shopping_req, _ = update_requirements(
                                shopping_req,
                                {"add_search_results": [pid], "selected_product_id": pid},
                            )
                            ctx.shopping_requirements = shopping_req
                    elif tool_call_payload.action == "filter_products" and tool_call_payload.products:
                        product_ids = [p["id"] for p in tool_call_payload.products if "id" in p]
                        shown_pid = (
                            str(tool_call_payload.product.get("id"))
                            if getattr(tool_call_payload, "product", None) and tool_call_payload.product.get("id")
                            else (product_ids[0] if product_ids else None)
                        )
                        if shown_pid:
                            shopping_req, _ = update_requirements(
                                shopping_req,
                                {"add_search_results": [shown_pid], "selected_product_id": shown_pid},
                            )
                        ctx.shopping_requirements = shopping_req
                    elif tool_call_payload.action == "show_all_products":
                        shopping_req.discussed_product_ids = []
                        shopping_req.selected_product_id = None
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
        latencies.mark("llm_ms")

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
        # Deterministic catalog rescue on valid transcripts instead of false "dobara boliye"
        category = "LLM_PROVIDER_UNAVAILABLE"
        fallback_reply, fallback_tts, rescue_payload = _deterministic_catalog_rescue(
            db=db,
            store_id=store_id,
            store_slug=clean_subdomain,
            user_message=req.message,
            is_english=is_english,
            session_id=req.session_id,
            category_lock=active_category_lock,
        )
        if req.session_id and rescue_payload and rescue_payload.product:
            try:
                from app.services.shopping_context import update_requirements, ShoppingRequirements
                ctx = conversation_context_service.get_context(req.session_id, clean_subdomain)
                if ctx:
                    if ctx.shopping_requirements is None:
                        ctx.shopping_requirements = ShoppingRequirements()
                    pid = rescue_payload.product.get("id")
                    if pid:
                        ctx.shopping_requirements, _ = update_requirements(
                            ctx.shopping_requirements,
                            {"add_search_results": [pid], "selected_product_id": pid},
                        )
            except Exception:
                pass
        logger.error(
            "[AssistantError] stage=LLM store=%s session=%s detail=%s",
            clean_subdomain,
            req.session_id or "anon",
            exc,
        )
        telemetry.log_event(
            category,
            correlation_id=correlation_id,
            tenant=tenant_label,
            detail=str(exc),
        )
        fallback_audio_url = None
        if usage_decision == "FULL":
            try:
                fb_bytes, used_fb_voice = await tts_service.synthesize_with_voice_lock(
                    fallback_tts,
                    voice=voice,
                    fallback_text=fallback_reply,
                    session_id=req.session_id,
                    language=req.language or "ur-PK",
                )
                if fb_bytes:
                    _put_tts_cache((fallback_tts, used_fb_voice), fb_bytes)
                    fallback_audio_url = (
                        f"/api/assistant/public/tts?text={urllib.parse.quote(fallback_tts)}&voice={used_fb_voice}"
                    )
                    voice = used_fb_voice
            except Exception as fb_tts_exc:
                logger.error(
                    "[AssistantError] stage=LLM_FALLBACK_TTS store=%s detail=%s",
                    clean_subdomain,
                    fb_tts_exc,
                )
        _log_turn_trace(
            clean_subdomain=clean_subdomain,
            session_id=req.session_id,
            transcript=req.message,
            intent=_infer_turn_intent(req.message, False, named_product, active_category_lock, rescue_payload),
            category=active_category_lock,
            tool_payload=rescue_payload,
            state_before=state_before,
            state_after=_snapshot_turn_state(req.session_id, clean_subdomain),
        )
        return SalesmanChatResponse(
            reply=fallback_reply,
            spoken_text=fallback_reply,
            tts_text=fallback_tts,
            voice=voice,
            salesman_name=salesman_name,
            suggested_action=None,
            audio_url=fallback_audio_url,
            tool_call=rescue_payload,
            core_events=salesman_core.tool_call_to_core_events(
                rescue_payload,
                clean_subdomain,
                session_id=req.session_id,
                newly_detected_name=detected_customer_name if newly_detected_name else None,
            ),
            correlation_id=correlation_id,
            error_category=category,
            degraded_mode="text_only" if not fallback_audio_url else None,
            metrics=latencies.to_dict(),
        )

    # ── Sentence-by-Sentence TTS Pre-Warming (first sentence immediate, rest async) ──
    spoken = groq_service.clean_for_speech(raw_reply)
    tts_text = groq_service.clean_for_speech(raw_tts_text) if raw_tts_text else (
        spoken if is_english else roman_urdu_to_urdu_script(spoken)
    )
    if not is_english and tts_text and not has_urdu_script(tts_text):
        tts_text = roman_urdu_to_urdu_script(tts_text)

    tts_sentences = tts_service.split_sentences(tts_text) if tts_text else []
    if not tts_sentences and tts_text:
        tts_sentences = [tts_text]
    spoken_sentences = tts_service.split_sentences(spoken) if spoken else []
    if not spoken_sentences and spoken:
        spoken_sentences = [spoken]

    first_sentence = tts_sentences[0] if tts_sentences else ""
    first_spoken = spoken_sentences[0] if spoken_sentences else spoken

    tts_enabled = (usage_decision == "FULL") and not bool(getattr(req, "text_only", False))
    audio_bytes: bytes | None = None
    used_voice = voice

    cache_key = (first_sentence, voice)
    if first_sentence and tts_enabled and cache_key in _TTS_AUDIO_CACHE:
        audio_bytes = _TTS_AUDIO_CACHE[cache_key]
        tts_service.set_locked_voice(req.session_id, voice, req.language or "ur-PK")
    elif first_sentence and tts_enabled:
        try:
            llm_elapsed_s = float((latencies.to_dict() or {}).get("llm_ms") or 0) / 1000.0
            tts_budget_s = max(1.2, min(2.4, 3.4 - llm_elapsed_s))
            audio_bytes, used_voice = await tts_service.synthesize_with_voice_lock(
                first_sentence,
                voice=voice,
                fallback_text=first_spoken,
                per_voice_timeout=tts_budget_s,
                session_id=req.session_id,
                language=req.language or "ur-PK",
            )
            if audio_bytes:
                _put_tts_cache((first_sentence, used_voice), audio_bytes)
                if len(tts_sentences) > 1:
                    try:
                        asyncio.create_task(
                            _prewarm_remaining_sentences(
                                tts_sentences[1:],
                                spoken_sentences[1:],
                                used_voice,
                                req.session_id,
                                req.language or "ur-PK",
                            )
                        )
                    except Exception:
                        pass
            else:
                logger.error(
                    "[AssistantError] stage=TTS store=%s session=%s voice=%s reason=empty_audio",
                    clean_subdomain,
                    req.session_id or "anon",
                    voice,
                )
        except Exception as tts_exc:
            logger.error(
                "[AssistantError] stage=TTS store=%s session=%s voice=%s detail=%s",
                clean_subdomain,
                req.session_id or "anon",
                voice,
                tts_exc,
            )
            telemetry.log_event(
                "TTS_GENERATION_FAILED",
                correlation_id=correlation_id,
                tenant=tenant_label,
                detail=str(tts_exc),
            )
    latencies.mark("tts_ms")

    # Audio URLs are emitted ONLY when first-sentence synthesis succeeded
    audio_urls = (
        [
            f"/api/assistant/public/tts?text={urllib.parse.quote(sent)}&voice={used_voice}"
            for sent in tts_sentences
        ]
        if first_sentence and audio_bytes else None
    )
    audio_url = audio_urls[0] if audio_urls else None

    metrics_dict = latencies.to_dict()
    _log_turn_trace(
        clean_subdomain=clean_subdomain,
        session_id=req.session_id,
        transcript=req.message,
        intent=_infer_turn_intent(req.message, handled_booking, named_product, active_category_lock, tool_call_payload),
        category=active_category_lock,
        tool_payload=tool_call_payload,
        state_before=state_before,
        state_after=_snapshot_turn_state(req.session_id, clean_subdomain),
    )
    logger.info(
        "[AssistantLatency] store=%s session=%s voice=%s sentences=%d metrics=%s",
        clean_subdomain,
        req.session_id or "anon",
        used_voice,
        len(tts_sentences),
        metrics_dict,
    )
    telemetry.log_event(
        "SALESMAN_CHAT_COMPLETED",
        correlation_id=correlation_id,
        tenant=tenant_label,
        session=req.session_id,
        message_preview=req.message,
        degraded_mode=None if tts_enabled and audio_url else "text_only",
        metrics=metrics_dict,
    )

    return SalesmanChatResponse(
        reply=raw_reply,
        spoken_text=spoken,
        tts_text=tts_text,
        voice=used_voice,
        salesman_name=salesman_name,
        suggested_action="enter_shopping" if newly_detected_name else None,
        audio_url=audio_url,
        audio_urls=audio_urls,
        customer_name=detected_customer_name,
        tool_call=tool_call_payload,
        core_events=salesman_core.tool_call_to_core_events(
            tool_call_payload,
            clean_subdomain,
            session_id=req.session_id,
            newly_detected_name=detected_customer_name if newly_detected_name else None,
        ),
        correlation_id=correlation_id,
        error_category=None,
        degraded_mode=None if audio_url else "text_only",
        metrics=metrics_dict,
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
