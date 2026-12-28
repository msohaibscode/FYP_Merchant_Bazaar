import hmac
import json
import logging
import re
import httpx
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.store import Store, StoreStatus
from app.services import knowledge_service, salesman_core

logger = logging.getLogger("elevenlabs_tools")
router = APIRouter()


def _parse_store_secrets() -> Dict[str, str]:
    raw = (settings.ELEVENLABS_STORE_SECRETS or "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return {
                str(k).strip().lower(): str(v).strip()
                for k, v in parsed.items()
                if str(k).strip() and str(v).strip()
            }
    except Exception:
        logger.warning("[ElevenLabs] Invalid JSON in ELEVENLABS_STORE_SECRETS")
    return {}


def _extract_supplied_secret(
    x_elevenlabs_tool_secret: Optional[str],
    authorization: Optional[str],
) -> str:
    supplied = (x_elevenlabs_tool_secret or "").strip()
    if not supplied and authorization and authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    return supplied


def _resolve_store_and_auth(
    db: Session,
    route_store_slug: Optional[str],
    query_store_slug: Optional[str],
    x_elevenlabs_tool_secret: Optional[str],
    authorization: Optional[str],
) -> Store:
    """
    Tenant-safe store resolver without requiring store_slug in webhook body:
      1. If ELEVENLABS_STORE_SECRETS is configured ({store_slug: secret}), resolve
         store directly from secret; if route/query store_slug is also provided, enforce
         strict equality so Store A's secret can NEVER access Store B.
      2. Otherwise validate shared ELEVENLABS_TOOL_SECRET and require store_slug in
         URL path (/elevenlabs/{store_slug}/<tool>) or query (?store_slug=...).
    """
    supplied = _extract_supplied_secret(x_elevenlabs_tool_secret, authorization)
    store_secrets = _parse_store_secrets()
    global_secret = (settings.ELEVENLABS_TOOL_SECRET or "").strip()

    if not store_secrets and not global_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ElevenLabs tool secret is not configured on server.",
        )

    requested_slug = (route_store_slug or query_store_slug or "").strip().lower() or None
    if route_store_slug and query_store_slug and route_store_slug.strip().lower() != query_store_slug.strip().lower():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Conflicting store identifiers.")

    resolved_slug: Optional[str] = None
    if store_secrets:
        matched_slug: Optional[str] = None
        for slug_key, sec_val in store_secrets.items():
            if supplied and hmac.compare_digest(supplied, sec_val):
                matched_slug = slug_key
                break
        if matched_slug:
            if requested_slug and requested_slug != matched_slug:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Tool secret is not authorized for this store.",
                )
            resolved_slug = matched_slug
        elif global_secret and supplied and hmac.compare_digest(supplied, global_secret) and requested_slug and requested_slug not in store_secrets:
            resolved_slug = requested_slug
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid ElevenLabs tool secret.",
            )
    else:
        if not supplied or not hmac.compare_digest(supplied, global_secret):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid ElevenLabs tool secret.",
            )
        if not requested_slug:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Store identifier required in tool URL path/query or per-store secret mapping.",
            )
        resolved_slug = requested_slug

    return _resolve_store(db, resolved_slug)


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


# ── Exact ElevenLabs Tool Bodies (NO store_slug in body) ──────────────────────

class SearchProductsRequest(BaseModel):
    category: Optional[str] = Field(None, max_length=100)
    query: Optional[str] = Field(None, max_length=150)


class GetProductRequest(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=80)


class GetStorePolicyRequest(BaseModel):
    topic: Optional[str] = Field(None, max_length=150)


class BookProductRequest(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=80)
    agreed_price: Optional[float | str] = None


class PlaceOrderRequest(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=80)
    customer_name: str = Field(..., min_length=2, max_length=120)
    mobile_number: str = Field(..., min_length=7, max_length=30)
    address: str = Field(..., min_length=5, max_length=400)
    total: Optional[float | str] = None


class SignedUrlRequest(BaseModel):
    store_slug: str = Field(..., min_length=1, max_length=100)
    customer_name: Optional[str] = Field(None, max_length=120)


# ── Shared Tool Handlers (delegated directly to SalesmanCore) ──────────────────

def _exec_search_products(store: Store, db: Session, payload: SearchProductsRequest) -> Dict[str, Any]:
    return salesman_core.core_search_products(
        store,
        db,
        category=payload.category,
        query=payload.query,
        include_out_of_stock=False,
    )


def _exec_get_product(store: Store, db: Session, payload: GetProductRequest) -> Dict[str, Any]:
    item = salesman_core.core_get_product(store, db, product_id=payload.product_id)
    if not item:
        raise HTTPException(status_code=404, detail="Product not found in this store.")
    return item


def _exec_get_store_policy(store: Store, db: Session, payload: GetStorePolicyRequest) -> Dict[str, Any]:
    return salesman_core.core_get_store_policy(store, db, topic=payload.topic)


def _exec_book_product(store: Store, db: Session, payload: BookProductRequest, session_key: str) -> Dict[str, Any]:
    res = salesman_core.core_book_product(
        store,
        db,
        product_id=payload.product_id,
        agreed_price=payload.agreed_price,
        session_key=session_key,
        quantity=1,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error") or "Booking failed.")
    return res


def _exec_place_order(store: Store, db: Session, payload: PlaceOrderRequest, session_key: str) -> Dict[str, Any]:
    res = salesman_core.core_place_order(
        store,
        db,
        product_id=payload.product_id,
        customer_name=payload.customer_name,
        mobile_number=payload.mobile_number,
        address=payload.address,
        total=payload.total,
        session_key=session_key,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error") or "Order placement failed.")
    return res


# ── Tool Routes: per-secret root (/elevenlabs/<tool>) & store-path (/elevenlabs/{store_slug}/<tool>) ──

@router.post("/search_products", summary="ElevenLabs Tool: search_products(category, query)")
@router.post("/{store_slug}/search_products", summary="ElevenLabs Tool (Store URL): search_products(category, query)")
def elevenlabs_search_products(
    payload: SearchProductsRequest,
    store_slug: Optional[str] = None,
    q_store_slug: Optional[str] = Query(None, alias="store_slug"),
    x_elevenlabs_tool_secret: Optional[str] = Header(None, alias="X-ElevenLabs-Tool-Secret"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    store = _resolve_store_and_auth(db, store_slug, q_store_slug, x_elevenlabs_tool_secret, authorization)
    return _exec_search_products(store, db, payload)


@router.post("/get_product", summary="ElevenLabs Tool: get_product(product_id)")
@router.post("/{store_slug}/get_product", summary="ElevenLabs Tool (Store URL): get_product(product_id)")
def elevenlabs_get_product(
    payload: GetProductRequest,
    store_slug: Optional[str] = None,
    q_store_slug: Optional[str] = Query(None, alias="store_slug"),
    x_elevenlabs_tool_secret: Optional[str] = Header(None, alias="X-ElevenLabs-Tool-Secret"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    store = _resolve_store_and_auth(db, store_slug, q_store_slug, x_elevenlabs_tool_secret, authorization)
    return _exec_get_product(store, db, payload)


@router.post("/get_store_policy", summary="ElevenLabs Tool: get_store_policy(topic)")
@router.post("/{store_slug}/get_store_policy", summary="ElevenLabs Tool (Store URL): get_store_policy(topic)")
def elevenlabs_get_store_policy(
    payload: GetStorePolicyRequest,
    store_slug: Optional[str] = None,
    q_store_slug: Optional[str] = Query(None, alias="store_slug"),
    x_elevenlabs_tool_secret: Optional[str] = Header(None, alias="X-ElevenLabs-Tool-Secret"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    store = _resolve_store_and_auth(db, store_slug, q_store_slug, x_elevenlabs_tool_secret, authorization)
    return _exec_get_store_policy(store, db, payload)


@router.post("/book_product", summary="ElevenLabs Tool: book_product(product_id, agreed_price)")
@router.post("/{store_slug}/book_product", summary="ElevenLabs Tool (Store URL): book_product(product_id, agreed_price)")
def elevenlabs_book_product(
    payload: BookProductRequest,
    store_slug: Optional[str] = None,
    q_store_slug: Optional[str] = Query(None, alias="store_slug"),
    x_session_id: Optional[str] = Header(None, alias="X-Session-Id"),
    x_elevenlabs_tool_secret: Optional[str] = Header(None, alias="X-ElevenLabs-Tool-Secret"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    store = _resolve_store_and_auth(db, store_slug, q_store_slug, x_elevenlabs_tool_secret, authorization)
    return _exec_book_product(store, db, payload, (x_session_id or "default").strip())


@router.post("/place_order", summary="ElevenLabs Tool: place_order(product_id, customer_name, mobile_number, address, total)")
@router.post("/{store_slug}/place_order", summary="ElevenLabs Tool (Store URL): place_order(...)")
def elevenlabs_place_order(
    payload: PlaceOrderRequest,
    store_slug: Optional[str] = None,
    q_store_slug: Optional[str] = Query(None, alias="store_slug"),
    x_session_id: Optional[str] = Header(None, alias="X-Session-Id"),
    x_elevenlabs_tool_secret: Optional[str] = Header(None, alias="X-ElevenLabs-Tool-Secret"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    store = _resolve_store_and_auth(db, store_slug, q_store_slug, x_elevenlabs_tool_secret, authorization)
    return _exec_place_order(store, db, payload, (x_session_id or "default").strip())


@router.post("/signed_url", summary="Get Short-Lived ElevenLabs Signed Conversation URL for Storefront")
async def elevenlabs_signed_url(
    payload: SignedUrlRequest,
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

    session_cfg = salesman_core.core_build_elevenlabs_session_config(
        store,
        knowledge,
        customer_name=payload.customer_name,
    )
    return {
        "signed_url": signed_url,
        "voice_mode": session_cfg["voice_mode"],
        "persona": session_cfg["persona"],
        "dynamic_variables": session_cfg["dynamic_variables"],
        "core_event": session_cfg["core_event"],
    }


@router.get("/config/{store_slug}", summary="Get Store Public Salesman Mode (Zero Secrets)")
def elevenlabs_store_config(
    store_slug: str,
    db: Session = Depends(get_db),
):
    """Returns per-store voice mode ('pipeline' or 'elevenlabs') and unified SalesmanPersona metadata."""
    store = _resolve_store(db, store_slug)
    knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
    voice_mode = salesman_core.normalize_voice_mode(getattr(knowledge, "voice_mode", None) if knowledge else None)
    persona = salesman_core.resolve_salesman_persona(knowledge)
    return {
        "store_slug": store.slug,
        "store_name": store.name,
        "salesman_name": persona.name,
        "salesman_gender": persona.gender,
        "urdu_voice": persona.urdu_voice,
        "english_voice": persona.english_voice,
        "voice_mode": voice_mode,
    }
