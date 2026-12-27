import hmac
import logging
import re
from typing import Any, Dict, List, Optional
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.store import Store, StoreStatus
from app.schemas.order import OrderCreate, OrderItemCreate
from app.services import assistant_tools, knowledge_service, order_service

logger = logging.getLogger("elevenlabs_tools")
router = APIRouter()

# Per-(store_slug, session_id) authoritative server cart for ElevenLabs tool calls.
_ELEVENLABS_SESSION_CARTS: Dict[tuple[str, str], List[Dict[str, Any]]] = {}


def _verify_tool_secret(
    x_elevenlabs_tool_secret: Optional[str] = Header(None, alias="X-ElevenLabs-Tool-Secret"),
    authorization: Optional[str] = Header(None),
) -> None:
    """Enforces shared secret header on ElevenLabs server-tool webhook endpoints."""
    expected = (settings.ELEVENLABS_TOOL_SECRET or "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ElevenLabs tool secret is not configured on server.",
        )
    supplied = (x_elevenlabs_tool_secret or "").strip()
    if not supplied and authorization and authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid ElevenLabs tool secret.",
        )


def _resolve_store(db: Session, store_slug: str) -> Store:
    clean_slug = (store_slug or "").strip().lower()
    if not clean_slug:
        raise HTTPException(status_code=400, detail="store_slug is required.")
    store = db.scalar(
        select(Store).where(Store.slug == clean_slug, Store.status == StoreStatus.PUBLISHED)
    )
    if not store:
        store = db.scalar(select(Store).where(Store.slug == clean_slug))
    if not store:
        raise HTTPException(status_code=404, detail="Store not found.")
    return store


def _to_display_name(raw: Optional[str]) -> str:
    txt = (raw or "Ahamd").strip()
    if not txt:
        return "Ahamd"
    return " ".join((w[0].upper() + w[1:]) if len(w) > 1 else w.upper() for w in txt.split())


class SearchProductsRequest(BaseModel):
    store_slug: str = Field(..., min_length=1, max_length=100)
    category: Optional[str] = Field(None, max_length=100)
    query: Optional[str] = Field(None, max_length=150)


class GetProductRequest(BaseModel):
    store_slug: str = Field(..., min_length=1, max_length=100)
    product_id: str = Field(..., min_length=1, max_length=80)


class StoreSlugRequest(BaseModel):
    store_slug: str = Field(..., min_length=1, max_length=100)


class BookProductRequest(BaseModel):
    store_slug: str = Field(..., min_length=1, max_length=100)
    product_id: str = Field(..., min_length=1, max_length=80)
    session_id: str = Field(..., min_length=1, max_length=120)
    quantity: int = Field(1, ge=1, le=20)
    variant_id: Optional[str] = Field(None, max_length=80)


class PlaceOrderRequest(BaseModel):
    store_slug: str = Field(..., min_length=1, max_length=100)
    session_id: str = Field(..., min_length=1, max_length=120)
    customer_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=7, max_length=30)
    address: str = Field(..., min_length=5, max_length=400)
    product_id: Optional[str] = Field(None, max_length=80)


@router.post("/search_products", summary="ElevenLabs Server Tool: Search In-Stock Store Products")
def elevenlabs_search_products(
    payload: SearchProductsRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_tool_secret),
):
    store = _resolve_store(db, payload.store_slug)
    cat = (payload.category or "").strip() or None
    q = (payload.query or "").strip() or None

    # If caller put a category keyword in query (e.g. query="watches"), infer category cleanly
    if not cat and q:
        cat = assistant_tools.infer_category_from_text(q)
        if cat:
            q = None

    res = assistant_tools.search_products(
        store_id=store.id,
        db=db,
        category_name=cat,
        keyword=q,
        include_out_of_stock=False,
    )
    items = []
    for p in res.get("results", []):
        if int(p.get("stock_quantity", 0) or 0) <= 0:
            continue
        inferred = p.get("category_name") or p.get("category") or assistant_tools.infer_category_from_text(p.get("name"))
        items.append({
            "id": p["id"],
            "name": p["name"],
            "price": float(p["price"]),
            "stock": int(p["stock_quantity"]),
            "category": inferred,
        })
    return {"store_slug": store.slug, "count": len(items), "products": items}


@router.post("/get_product", summary="ElevenLabs Server Tool: Get Verified Product Details")
def elevenlabs_get_product(
    payload: GetProductRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_tool_secret),
):
    store = _resolve_store(db, payload.store_slug)
    prod = assistant_tools.get_product(store_id=store.id, db=db, product_id=payload.product_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found in this store.")
    return {
        "store_slug": store.slug,
        "id": prod["id"],
        "name": prod["name"],
        "price": float(prod["price"]),
        "stock": int(prod["stock_quantity"]),
        "category": prod.get("category_name") or assistant_tools.infer_category_from_text(prod.get("name")),
        "description": prod.get("description", ""),
        "variants": prod.get("variants", []),
    }


@router.post("/get_store_policy", summary="ElevenLabs Server Tool: Get Store Policy & Salesman Identity")
def elevenlabs_get_store_policy(
    payload: StoreSlugRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_tool_secret),
):
    store = _resolve_store(db, payload.store_slug)
    knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
    policy_data = assistant_tools.get_store_policy(store_id=store.id, db=db)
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
        "return_policy": policy_data.get("return_policy") or "Standard satisfaction guarantee.",
        "guarantee": guarantee or "Verified store policy applies; no unstated guarantee.",
        "max_discount_percent": int(getattr(knowledge, "max_discount_percent", 0) or 0) if knowledge else 0,
        "salesman_name": _to_display_name(getattr(knowledge, "salesman_name", None) if knowledge else None),
        "salesman_gender": (getattr(knowledge, "salesman_gender", "male") or "male").lower() if knowledge else "male",
    }


@router.post("/book_product", summary="ElevenLabs Server Tool: Validate Stock/Price and Add Product to Session Cart")
def elevenlabs_book_product(
    payload: BookProductRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_tool_secret),
):
    store = _resolve_store(db, payload.store_slug)
    validated = assistant_tools.add_to_cart_validate(
        store_id=store.id,
        db=db,
        product_id=payload.product_id,
        quantity=payload.quantity,
        variant_id=payload.variant_id,
    )
    if not validated:
        raise HTTPException(
            status_code=400,
            detail="Product is out of stock, unavailable, or invalid for this store.",
        )

    cart_key = (store.slug, payload.session_id.strip())
    cart = _ELEVENLABS_SESSION_CARTS.setdefault(cart_key, [])
    existing = next(
        (
            it for it in cart
            if it["product_id"] == validated["product_id"]
            and it.get("variant_id") == validated.get("variant_id")
        ),
        None,
    )
    if existing:
        existing["quantity"] += int(validated["quantity"])
        existing["price"] = float(validated["price"])
    else:
        cart.append(dict(validated))

    cart_count = sum(int(it["quantity"]) for it in cart)
    total = round(sum(float(it["price"]) * int(it["quantity"]) for it in cart), 2)
    return {
        "ok": True,
        "store_slug": store.slug,
        "session_id": payload.session_id.strip(),
        "cart_item": validated,
        "cart_count": cart_count,
        "total": total,
        "currency": "PKR",
    }


@router.post("/place_order", summary="ElevenLabs Server Tool: Place Order with Authoritative DB Pricing")
def elevenlabs_place_order(
    payload: PlaceOrderRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_tool_secret),
):
    store = _resolve_store(db, payload.store_slug)
    digits = re.sub(r"\D", "", payload.phone or "")
    if len(digits) < 10:
        raise HTTPException(status_code=400, detail="Valid customer mobile number is required.")
    if len((payload.customer_name or "").strip()) < 2:
        raise HTTPException(status_code=400, detail="Customer full name is required.")
    if len((payload.address or "").strip()) < 5:
        raise HTTPException(status_code=400, detail="Complete delivery address is required.")

    cart_key = (store.slug, payload.session_id.strip())
    session_cart = list(_ELEVENLABS_SESSION_CARTS.get(cart_key, []))
    if not session_cart and payload.product_id:
        single = assistant_tools.add_to_cart_validate(
            store_id=store.id, db=db, product_id=payload.product_id, quantity=1
        )
        if single:
            session_cart = [single]

    if not session_cart:
        raise HTTPException(
            status_code=400,
            detail="No booked items found for this session. Call book_product first.",
        )

    # Re-validate every item directly from DB right before checkout submission
    order_items: List[OrderItemCreate] = []
    verified_total = 0.0
    for entry in session_cart:
        fresh = assistant_tools.add_to_cart_validate(
            store_id=store.id,
            db=db,
            product_id=str(entry["product_id"]),
            quantity=int(entry.get("quantity", 1)),
            variant_id=entry.get("variant_id"),
        )
        if not fresh:
            raise HTTPException(
                status_code=400,
                detail=f"Item {entry.get('product_name', entry['product_id'])} is no longer in stock.",
            )
        verified_total += float(fresh["price"]) * int(fresh["quantity"])
        order_items.append(
            OrderItemCreate(
                product_id=UUID(str(fresh["product_id"])),
                variant_id=UUID(str(fresh["variant_id"])) if fresh.get("variant_id") else None,
                quantity=int(fresh["quantity"]),
            )
        )

    order_payload = OrderCreate(
        customer_name=payload.customer_name.strip(),
        customer_email="guest@merchantbazaar.com",
        customer_phone=digits,
        delivery_address=payload.address.strip(),
        items=order_items,
    )
    created = order_service.create_public_order(db, store.slug, order_payload)
    _ELEVENLABS_SESSION_CARTS.pop(cart_key, None)
    return {
        "ok": True,
        "store_slug": store.slug,
        "order_id": str(created.id),
        "total": float(getattr(created, "total_amount", verified_total)),
        "currency": "PKR",
        "payment_method": "COD",
    }


@router.post("/signed_url", summary="Get Short-Lived ElevenLabs Signed Conversation URL for Storefront")
async def elevenlabs_signed_url(
    payload: StoreSlugRequest,
    db: Session = Depends(get_db),
):
    """Issues a short-lived ElevenLabs signed URL using backend .env secrets only (never sent to client)."""
    store = _resolve_store(db, payload.store_slug)
    knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
    voice_mode = (getattr(knowledge, "voice_mode", None) or "pipeline").strip().lower()
    if voice_mode != "elevenlabs":
        raise HTTPException(
            status_code=400,
            detail="This store is configured for free pipeline mode, not elevenlabs.",
        )

    api_key = (settings.ELEVENLABS_API_KEY or "").strip()
    agent_id = (settings.ELEVENLABS_AGENT_ID or "").strip()
    if not api_key or not agent_id:
        raise HTTPException(
            status_code=503,
            detail="ElevenLabs credentials are not configured in backend environment.",
        )

    url = "https://api.elevenlabs.io/v1/convai/conversation/get-signed-url"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                url,
                params={"agent_id": agent_id},
                headers={"xi-api-key": api_key},
            )
    except Exception as exc:
        logger.warning("[ElevenLabs] Signed URL request failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Unable to reach ElevenLabs signed URL endpoint.")

    if resp.status_code != 200:
        logger.warning("[ElevenLabs] Signed URL returned status=%s", resp.status_code)
        raise HTTPException(status_code=502, detail="ElevenLabs rejected signed URL request.")

    signed_url = (resp.json() or {}).get("signed_url")
    if not signed_url:
        raise HTTPException(status_code=502, detail="ElevenLabs response omitted signed_url.")

    return {
        "signed_url": signed_url,
        "voice_mode": "elevenlabs",
        "dynamic_variables": {
            "salesman_name": _to_display_name(getattr(knowledge, "salesman_name", None) if knowledge else None),
            "store_name": store.name,
            "store_slug": store.slug,
        },
    }


@router.get("/config/{store_slug}", summary="Get Store Public Salesman Mode (Zero Secrets)")
def elevenlabs_store_config(
    store_slug: str,
    db: Session = Depends(get_db),
):
    """Returns per-store voice mode ('pipeline' or 'elevenlabs') and salesman display metadata."""
    store = _resolve_store(db, store_slug)
    knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
    voice_mode = (getattr(knowledge, "voice_mode", None) or "pipeline").strip().lower()
    if voice_mode not in ("pipeline", "elevenlabs"):
        voice_mode = "pipeline"
    return {
        "store_slug": store.slug,
        "store_name": store.name,
        "salesman_name": _to_display_name(getattr(knowledge, "salesman_name", None) if knowledge else None),
        "salesman_gender": (getattr(knowledge, "salesman_gender", "male") or "male").lower() if knowledge else "male",
        "voice_mode": voice_mode,
    }
