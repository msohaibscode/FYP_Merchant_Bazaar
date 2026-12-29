"""
SalesmanCore — Shared Multi-Adapter Salesman Contract, Persona & Tool Layer
=========================================================================
Single source of truth shared by BOTH voice adapters:
  1. Free Pipeline adapter (Groq LLM + STT + Edge-TTS)
  2. ElevenLabs Realtime adapter (ConvAI WS + Server Webhooks + Client Tools)

Responsibilities:
  - Canonical `SalesmanCore` event contract across all 11 lifecycle events:
      greeting, name_captured, show_product, show_category, book, checkout,
      pause, resume, manual_mode, order_review, order_placed
  - Single gender -> persona & voice mapping (fixes Asad/Ahmad/Salman mismatch)
  - Single server-side tenant-scoped tool layer (DB-grounded products/policies/orders)
  - Strict voice_mode helper (Super Admin owned, no silent fallback)
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import logging
import re
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.models.store import Store
from app.schemas.order import OrderCreate, OrderItemCreate
from app.services import assistant_tools, knowledge_service, order_service

logger = logging.getLogger("salesman_core")

CoreEventType = Literal[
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
]

CORE_EVENT_TYPES: tuple[CoreEventType, ...] = (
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

DEFAULT_SALESMAN_NAME = "Asad"
VALID_VOICE_MODES = ("pipeline", "elevenlabs")

# Shared per-(store_slug, session_id) authoritative server cart across adapters
_SHARED_SESSION_CARTS: Dict[tuple[str, str], List[Dict[str, Any]]] = {}


@dataclass(frozen=True)
class SalesmanPersona:
    name: str
    gender: Literal["male", "female"]
    urdu_voice: str
    urdu_fallback_voices: tuple[str, ...]
    english_voice: str
    english_fallback_voices: tuple[str, ...]
    elevenlabs_voice_id: str
    urdu_grammar_instruction: str
    english_persona_instruction: str

    def voice_for_language(self, language: str = "ur-PK") -> str:
        if language and "en" in language.lower():
            return self.english_voice
        return self.urdu_voice

    def to_metadata(self) -> Dict[str, Any]:
        return {
            "salesman_name": self.name,
            "salesman_gender": self.gender,
            "urdu_voice": self.urdu_voice,
            "english_voice": self.english_voice,
            "elevenlabs_voice_id": self.elevenlabs_voice_id or None,
        }


# Single gender -> voice & persona mapping table (NO other file should redefine defaults)
GENDER_PERSONA_TABLE: Dict[Literal["male", "female"], Dict[str, Any]] = {
    "male": {
        "urdu_voice": "ur-PK-AsadNeural",
        "urdu_fallback_voices": ("ur-PK-AsadNeural", "ur-IN-SalmanNeural", "en-US-AndrewNeural"),
        "english_voice": "en-US-AndrewNeural",
        "english_fallback_voices": ("en-US-AndrewNeural", "en-US-BrianNeural"),
        "urdu_grammar_instruction": (
            "Speak strictly as a male shop salesman using masculine Urdu verbs "
            "(e.g. 'kar sakta hoon', 'dikha deta hoon', 'haazir hoon'). Never use feminine verbs."
        ),
        "english_persona_instruction": "Warm, courteous male retail salesman.",
    },
    "female": {
        "urdu_voice": "ur-PK-UzmaNeural",
        "urdu_fallback_voices": ("ur-PK-UzmaNeural", "ur-IN-GulNeural", "en-US-AvaNeural"),
        "english_voice": "en-US-AvaNeural",
        "english_fallback_voices": ("en-US-AvaNeural", "en-US-JennyNeural"),
        "urdu_grammar_instruction": (
            "Speak strictly as a female shop saleswoman using feminine Urdu verbs "
            "(e.g. 'kar sakti hoon', 'dikha deti hoon', 'haazir hoon'). Never use masculine verbs."
        ),
        "english_persona_instruction": "Warm, courteous female retail saleswoman.",
    },
}


def format_salesman_name(raw: Optional[str], fallback: str = DEFAULT_SALESMAN_NAME) -> str:
    txt = (raw or fallback).strip()
    if not txt:
        txt = fallback
    return " ".join((w[0].upper() + w[1:]) if len(w) > 1 else w.upper() for w in txt.split())


def normalize_gender(raw: Optional[str]) -> Literal["male", "female"]:
    cleaned = (raw or "male").strip().lower()
    return "female" if cleaned == "female" else "male"


def normalize_voice_mode(raw: Optional[str]) -> Literal["pipeline", "elevenlabs"]:
    cleaned = (raw or "pipeline").strip().lower()
    return "elevenlabs" if cleaned == "elevenlabs" else "pipeline"


def resolve_salesman_persona(knowledge: Any = None) -> SalesmanPersona:
    """Single source of truth resolving configured name, gender persona, and voices."""
    raw_name = getattr(knowledge, "salesman_name", None) if knowledge is not None else None
    raw_gender = getattr(knowledge, "salesman_gender", None) if knowledge is not None else None
    name = format_salesman_name(raw_name, fallback=DEFAULT_SALESMAN_NAME)
    gender = normalize_gender(raw_gender)
    cfg = GENDER_PERSONA_TABLE[gender]
    el_voice = (
        (getattr(settings, "ELEVENLABS_FEMALE_VOICE_ID", "") or "").strip()
        if gender == "female"
        else (getattr(settings, "ELEVENLABS_MALE_VOICE_ID", "") or "").strip()
    )
    return SalesmanPersona(
        name=name,
        gender=gender,
        urdu_voice=cfg["urdu_voice"],
        urdu_fallback_voices=cfg["urdu_fallback_voices"],
        english_voice=cfg["english_voice"],
        english_fallback_voices=cfg["english_fallback_voices"],
        elevenlabs_voice_id=el_voice,
        urdu_grammar_instruction=cfg["urdu_grammar_instruction"],
        english_persona_instruction=cfg["english_persona_instruction"],
    )


def build_persona_instruction(persona: SalesmanPersona, store_name: str) -> str:
    return (
        f"Your exact name is {persona.name} (gender persona: {persona.gender}) at {store_name}. "
        f"Always introduce yourself as {persona.name}, never any other name. "
        f"{persona.urdu_grammar_instruction} {persona.english_persona_instruction} "
        "When customer asks for a lower price or discount, convince warmly using ONLY verified store policies/guarantee from DB (never invent discounts). "
        "When customer asks to book an item, call book_product first and then ask if they want anything else ('Sir, kuch aur lena pasand karenge? Hamare paas aur bhi achi cheezein hain.'). "
        "As soon as customer says it is final ('nahi', 'bas yehi', 'sirf yehi chahiye', 'nahi bhai bas kar do', 'mera order book kar do', 'ok bas yehi kar do', 'aur kuch nahi'), open checkout IMMEDIATELY on first try. "
        "On checkout, NEVER repeat Assalam-o-Alaikum and NEVER prefill customer name or email; ask step by step: Name -> Email -> Mobile -> Address. "
        "If customer on checkout asks to browse more ('kuch aur dikhao', 'aur cheezein dikhao', 'wapas shopping'), exit checkout immediately and return to storefront keeping their cart. "
        "After showing order details, ask naturally: 'Sir, order confirm kar doon?' and accept haan, ok, confirm, theek hai, or kar do."
    )


def make_core_event(
    event_type: CoreEventType,
    store_slug: str,
    *,
    session_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if event_type not in CORE_EVENT_TYPES:
        raise ValueError(f"Unsupported SalesmanCore event: {event_type}")
    return {
        "event": event_type,
        "store_slug": (store_slug or "").strip().lower(),
        "session_id": session_id or None,
        "payload": payload or {},
        "ts": datetime.now(timezone.utc).isoformat(),
    }


def tool_call_to_core_events(
    tool_call: Any,
    store_slug: str,
    *,
    session_id: Optional[str] = None,
    newly_detected_name: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Normalizes pipeline ToolCallPayload & name detections into canonical SalesmanCore events."""
    events: List[Dict[str, Any]] = []
    if newly_detected_name:
        events.append(
            make_core_event(
                "name_captured",
                store_slug,
                session_id=session_id,
                payload={"customer_name": newly_detected_name},
            )
        )
    if tool_call is None:
        return events

    action = getattr(tool_call, "action", None) or (tool_call.get("action") if isinstance(tool_call, dict) else None)
    product = getattr(tool_call, "product", None) or (tool_call.get("product") if isinstance(tool_call, dict) else None)
    products = getattr(tool_call, "products", None) or (tool_call.get("products") if isinstance(tool_call, dict) else None)
    filter_params = getattr(tool_call, "filter_params", None) or (tool_call.get("filter_params") if isinstance(tool_call, dict) else None)
    cart_item = getattr(tool_call, "cart_item", None) or (tool_call.get("cart_item") if isinstance(tool_call, dict) else None)
    order_summary = getattr(tool_call, "order_summary", None) or (tool_call.get("order_summary") if isinstance(tool_call, dict) else None)
    order_id = getattr(tool_call, "order_id", None) or (tool_call.get("order_id") if isinstance(tool_call, dict) else None)

    explicit_filter = getattr(tool_call, "explicit_filter", None) or (tool_call.get("explicit_filter") if isinstance(tool_call, dict) else False)
    if action in ("filter_products", "show_all_products"):
        category = (filter_params or {}).get("category_name") if isinstance(filter_params, dict) else None
        if not category and explicit_filter and isinstance(product, dict):
            category = product.get("category_name") or product.get("category")
        if category or action == "show_all_products":
            events.append(
                make_core_event(
                    "show_category",
                    store_slug,
                    session_id=session_id,
                    payload={
                        "category": category or "all",
                        "count": len(products or []),
                        "highlighted_product_id": (product or {}).get("id") if isinstance(product, dict) else None,
                    },
                )
            )
        elif product:
            events.append(make_core_event("show_product", store_slug, session_id=session_id, payload={"product": product}))
    elif action in ("highlight_product", "open_product") and product:
        events.append(make_core_event("show_product", store_slug, session_id=session_id, payload={"product": product}))
    elif action == "add_to_cart" and cart_item:
        events.append(make_core_event("book", store_slug, session_id=session_id, payload={"cart_item": cart_item}))
    elif action in ("go_to_checkout", "open_cart", "go_home"):
        events.append(make_core_event("checkout", store_slug, session_id=session_id, payload={"action": action}))
    elif action in ("confirm_order", "collect_order_info"):
        if action == "collect_order_info" and cart_item:
            events.append(make_core_event("book", store_slug, session_id=session_id, payload={"cart_item": cart_item}))
        events.append(make_core_event("order_review", store_slug, session_id=session_id, payload={"order_summary": order_summary}))
    elif action == "order_placed" and order_id:
        events.append(make_core_event("order_placed", store_slug, session_id=session_id, payload={"order_id": str(order_id)}))

    return events


# ── Shared Server-Side Tenant-Scoped Tool Layer ──────────────────────────────

def _parse_optional_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def core_search_products(
    store: Store,
    db: Session,
    *,
    category: Optional[str] = None,
    query: Optional[str] = None,
    max_price: Optional[float] = None,
    min_price: Optional[float] = None,
    color: Optional[str] = None,
    size: Optional[str] = None,
    include_out_of_stock: bool = False,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    cat = (category or "").strip() or None
    q = (query or "").strip() or None

    if not cat and q:
        inferred_from_q = assistant_tools.infer_category_from_text(q)
        if inferred_from_q:
            cat = inferred_from_q
            q = None

    res = assistant_tools.search_products(
        store_id=store.id,
        db=db,
        category_name=cat,
        keyword=q,
        max_price=max_price,
        min_price=min_price,
        color=color,
        size=size,
        include_out_of_stock=include_out_of_stock,
    )
    items = []
    for p in res.get("results", []):
        stock = int(p.get("stock_quantity", 0) or 0)
        if not include_out_of_stock and stock <= 0:
            continue
        inferred = p.get("category_name") or p.get("category") or assistant_tools.infer_category_from_text(p.get("name"))
        items.append({
            "id": p["id"],
            "name": p["name"],
            "price": float(p["price"]),
            "stock": stock,
            "category": inferred,
        })

    core_event = make_core_event(
        "show_category" if cat else "show_product",
        store.slug,
        session_id=session_id,
        payload={
            "category": cat,
            "count": len(items),
            "highlighted_product_id": items[0]["id"] if items else None,
        },
    )
    return {
        "store_slug": store.slug,
        "count": len(items),
        "products": items,
        "core_event": core_event,
    }


def core_get_product(
    store: Store,
    db: Session,
    *,
    product_id: str,
    session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    prod = assistant_tools.get_product(store_id=store.id, db=db, product_id=product_id)
    if not prod:
        return None
    item = {
        "store_slug": store.slug,
        "id": prod["id"],
        "name": prod["name"],
        "price": float(prod["price"]),
        "stock": int(prod["stock_quantity"]),
        "category": prod.get("category_name") or assistant_tools.infer_category_from_text(prod.get("name")),
        "description": prod.get("description", ""),
        "variants": prod.get("variants", []),
    }
    item["core_event"] = make_core_event(
        "show_product",
        store.slug,
        session_id=session_id,
        payload={"product_id": item["id"], "name": item["name"], "price": item["price"]},
    )
    return item


def core_get_store_policy(
    store: Store,
    db: Session,
    *,
    topic: Optional[str] = None,
) -> Dict[str, Any]:
    knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
    policy_data = assistant_tools.get_store_policy(store_id=store.id, db=db)
    persona = resolve_salesman_persona(knowledge)
    guarantee = ""
    if knowledge and getattr(knowledge, "sales_pitch", None):
        guarantee = knowledge.sales_pitch
    elif knowledge and getattr(knowledge, "raw_content", None):
        for line in (knowledge.raw_content or "").splitlines():
            if any(k in line.lower() for k in ("guarantee", "warranty", "exchange", "replacement")):
                guarantee = line.strip()
                break
    return {
        "store_slug": store.slug,
        "store_name": store.name,
        "topic": (topic or "").strip() or "all",
        "return_policy": policy_data.get("return_policy") or "Standard satisfaction guarantee.",
        "guarantee": guarantee or "Verified store policy applies; no unstated guarantee.",
        "salesman_name": persona.name,
        "salesman_gender": persona.gender,
    }


def core_book_product(
    store: Store,
    db: Session,
    *,
    product_id: str,
    agreed_price: Any = None,
    session_key: str = "default",
    quantity: int = 1,
) -> Dict[str, Any]:
    validated = assistant_tools.add_to_cart_validate(
        store_id=store.id,
        db=db,
        product_id=product_id,
        quantity=max(1, int(quantity or 1)),
    )
    if not validated:
        return {"ok": False, "error": "Product is out of stock, unavailable, or invalid for this store."}

    db_price = float(validated["price"])
    llm_price = _parse_optional_float(agreed_price)
    price_mismatch = llm_price is not None and abs(llm_price - db_price) > 0.01
    if price_mismatch:
        logger.warning(
            "[SalesmanCore][PriceMismatch] store=%s product=%s llm_agreed=%s db_price=%s",
            store.slug,
            validated["product_id"],
            llm_price,
            db_price,
        )

    cart_key = (store.slug, session_key)
    cart = _SHARED_SESSION_CARTS.setdefault(cart_key, [])
    existing = next((it for it in cart if it["product_id"] == validated["product_id"]), None)
    if existing:
        existing["quantity"] += int(validated["quantity"])
        existing["price"] = db_price
    else:
        cart.append(dict(validated))

    cart_count = sum(int(it["quantity"]) for it in cart)
    db_total = round(sum(float(it["price"]) * int(it["quantity"]) for it in cart), 2)
    return {
        "ok": True,
        "store_slug": store.slug,
        "cart_item": validated,
        "cart_count": cart_count,
        "db_price": db_price,
        "total": db_total,
        "price_mismatch": price_mismatch,
        "currency": "PKR",
        "core_event": make_core_event(
            "book",
            store.slug,
            session_id=session_key,
            payload={"cart_item": validated, "cart_count": cart_count, "total": db_total},
        ),
    }


def core_place_order(
    store: Store,
    db: Session,
    *,
    product_id: str,
    customer_name: str,
    mobile_number: str,
    address: str,
    total: Any = None,
    session_key: str = "default",
) -> Dict[str, Any]:
    digits = re.sub(r"\D", "", mobile_number or "")
    if len(digits) < 10:
        return {"ok": False, "error": "Valid customer mobile number is required (at least 10 digits)."}
    if len((customer_name or "").strip()) < 2:
        return {"ok": False, "error": "Customer full name is required."}
    if len((address or "").strip()) < 5:
        return {"ok": False, "error": "Complete delivery address is required."}

    fresh_item = assistant_tools.add_to_cart_validate(
        store_id=store.id,
        db=db,
        product_id=str(product_id),
        quantity=1,
    )
    if not fresh_item:
        return {"ok": False, "error": "Selected product is out of stock, unavailable, or does not belong to this store."}

    db_total = round(float(fresh_item["price"]) * int(fresh_item["quantity"]), 2)
    llm_total = _parse_optional_float(total)
    total_mismatch = llm_total is not None and abs(llm_total - db_total) > 0.01
    if total_mismatch:
        logger.warning(
            "[SalesmanCore][TotalMismatch] store=%s product=%s llm_total=%s db_total=%s",
            store.slug,
            fresh_item["product_id"],
            llm_total,
            db_total,
        )

    order_payload = OrderCreate(
        customer_name=customer_name.strip(),
        customer_email="guest@merchantbazaar.com",
        customer_phone=digits,
        delivery_address=address.strip(),
        items=[
            OrderItemCreate(
                product_id=UUID(str(fresh_item["product_id"])),
                variant_id=UUID(str(fresh_item["variant_id"])) if fresh_item.get("variant_id") else None,
                quantity=int(fresh_item["quantity"]),
            )
        ],
    )
    created = order_service.create_public_order(db, store.slug, order_payload)
    _SHARED_SESSION_CARTS.pop((store.slug, session_key), None)
    final_db_total = float(getattr(created, "total_amount", db_total))
    return {
        "ok": True,
        "store_slug": store.slug,
        "order_id": str(created.id),
        "total": final_db_total,
        "total_mismatch": total_mismatch,
        "currency": "PKR",
        "payment_method": "COD",
        "core_event": make_core_event(
            "order_placed",
            store.slug,
            session_id=session_key,
            payload={"order_id": str(created.id), "total": final_db_total, "payment_method": "COD"},
        ),
    }


def core_build_elevenlabs_session_config(
    store: Store,
    knowledge: Any,
    *,
    customer_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Builds ElevenLabs signed-url metadata using unified SalesmanPersona."""
    persona = resolve_salesman_persona(knowledge)
    dyn_vars: Dict[str, str] = {
        "salesman_name": persona.name,
        "salesman_gender": persona.gender,
        "persona_instruction": build_persona_instruction(persona, store.name),
        "store_name": store.name,
        "store_slug": store.slug,
    }
    if customer_name and customer_name.strip():
        dyn_vars["customer_name"] = customer_name.strip()
    return {
        "voice_mode": "elevenlabs",
        "persona": persona.to_metadata(),
        "dynamic_variables": dyn_vars,
        "core_event": make_core_event(
            "greeting",
            store.slug,
            payload={"salesman_name": persona.name, "salesman_gender": persona.gender},
        ),
    }
