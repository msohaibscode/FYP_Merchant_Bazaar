from datetime import datetime, timedelta
from typing import List, Literal, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select, func
from pydantic import BaseModel

from app.database import get_db
from app.models.user import User
from app.models.store import Store, StoreStatus
from app.models.store_knowledge import StoreKnowledge
from app.models.product import Product
from app.models.order import Order, OrderStatus
from app.dependencies.auth import get_current_admin
from app.config import settings
from app.services.email_service import send_account_status_email
from app.services import knowledge_service, salesman_core
from app.routers.assistant import invalidate_store_cache

router = APIRouter()


class AdminStoreResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    status: str
    voice_mode: str = "pipeline"
    seller_name: str
    seller_email: str
    products_count: int
    orders_count: int
    revenue: float
    created_at: str


class AdminUserResponse(BaseModel):
    id: UUID
    name: str
    email: str
    role: str
    is_active: bool
    is_pending: bool = False
    store_name: Optional[str] = None
    created_at: str


class StoreStatusUpdate(BaseModel):
    status: str


class StoreVoiceModeUpdate(BaseModel):
    voice_mode: Literal["pipeline", "elevenlabs"]


class UserStatusUpdate(BaseModel):
    is_active: bool


@router.get("/stats", summary="Get Platform Platform Stats")
def get_platform_stats(
    admin: dict = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Retrieve platform-wide governance metrics."""
    total_stores = db.scalar(select(func.count(Store.id))) or 0
    published_stores = db.scalar(select(func.count(Store.id)).where(Store.status == StoreStatus.PUBLISHED)) or 0
    draft_stores = db.scalar(select(func.count(Store.id)).where(Store.status == StoreStatus.DRAFT)) or 0
    total_users = db.scalar(select(func.count(User.id))) or 0
    total_products = db.scalar(select(func.count(Product.id))) or 0
    total_orders = db.scalar(select(func.count(Order.id))) or 0
    total_revenue = db.scalar(
        select(func.coalesce(func.sum(Order.total_amount), 0)).where(
            Order.status != OrderStatus.CANCELLED
        )
    ) or 0

    return {
        "total_stores": total_stores,
        "published_stores": published_stores,
        "draft_stores": draft_stores,
        "total_users": total_users,
        "total_products": total_products,
        "total_orders": total_orders,
        "total_revenue": float(total_revenue),
    }


@router.get("/stores", response_model=List[AdminStoreResponse], summary="List All Stores")
def get_all_stores(
    admin: dict = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all registered stores across the multi-tenant platform."""
    stores = db.scalars(
        select(Store).options(joinedload(Store.seller)).order_by(Store.created_at.desc())
    ).all()

    result = []
    for s in stores:
        prod_count = db.scalar(select(func.count(Product.id)).where(Product.store_id == s.id)) or 0
        ord_count = db.scalar(select(func.count(Order.id)).where(Order.store_id == s.id)) or 0
        store_rev = db.scalar(
            select(func.coalesce(func.sum(Order.total_amount), 0)).where(
                Order.store_id == s.id,
                Order.status != OrderStatus.CANCELLED,
            )
        ) or 0
        kn_mode = db.scalar(select(StoreKnowledge.voice_mode).where(StoreKnowledge.store_id == s.id))
        result.append(
            AdminStoreResponse(
                id=s.id,
                name=s.name,
                slug=s.slug,
                status=s.status.value if hasattr(s.status, "value") else str(s.status),
                voice_mode=salesman_core.normalize_voice_mode(kn_mode),
                seller_name=s.seller.name if s.seller else "Unknown",
                seller_email=s.seller.email if s.seller else "Unknown",
                products_count=prod_count,
                orders_count=ord_count,
                revenue=float(store_rev),
                created_at=s.created_at.isoformat(),
            )
        )
    return result


@router.put("/stores/{store_id}/status", summary="Update Store Status (Governance)")
def update_store_status(
    store_id: UUID,
    data: StoreStatusUpdate,
    admin: dict = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Suspend, draft, or publish a store."""
    store = db.scalar(select(Store).where(Store.id == store_id))
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    try:
        store.status = StoreStatus(data.status.lower())
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid store status")

    db.commit()
    db.refresh(store)
    return {"message": "Store status updated", "status": store.status.value}


@router.put("/stores/{store_id}/voice-mode", summary="Update Store Voice Engine Mode (Super Admin Only)")
def update_store_voice_mode(
    store_id: UUID,
    data: StoreVoiceModeUpdate,
    admin: dict = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Assigns 'pipeline' or 'elevenlabs' voice engine mode for a specific store."""
    store = db.scalar(select(Store).where(Store.id == store_id))
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
    knowledge.voice_mode = salesman_core.normalize_voice_mode(data.voice_mode)
    db.commit()
    db.refresh(knowledge)
    invalidate_store_cache(store.slug)
    return {
        "message": f"Voice mode updated to {knowledge.voice_mode}",
        "store_slug": store.slug,
        "voice_mode": knowledge.voice_mode,
    }


@router.get("/users", response_model=List[AdminUserResponse], summary="List All Platform Users")
def get_all_users(
    admin: dict = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all merchants and registered accounts."""
    users = db.scalars(
        select(User).options(joinedload(User.store)).order_by(User.created_at.desc())
    ).all()

    return [
        AdminUserResponse(
            id=u.id,
            name=u.name,
            email=u.email,
            role="seller",
            is_active=u.is_active,
            is_pending=(not u.is_active) and abs((u.updated_at - u.created_at).total_seconds()) < 2,
            store_name=u.store.name if u.store else None,
            created_at=u.created_at.isoformat(),
        )
        for u in users
    ]


@router.put("/users/{user_id}/status", summary="Activate or Suspend a Merchant Account")
def update_user_status(
    user_id: UUID,
    data: UserStatusUpdate,
    admin: dict = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Activate or suspend a merchant account and notify them via SMTP email."""
    user = db.scalar(select(User).options(joinedload(User.store)).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Merchant not found")

    if user.email.lower() == settings.ADMIN_EMAIL.lower():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot modify Super Admin account")

    user.is_active = data.is_active
    user.updated_at = max(datetime.utcnow(), user.created_at + timedelta(seconds=10))
    db.commit()
    db.refresh(user)

    store_name = user.store.name if user.store else None
    email_sent, email_note = send_account_status_email(
        to_email=user.email,
        merchant_name=user.name,
        store_name=store_name,
        is_active=user.is_active,
    )

    action_label = "activated" if user.is_active else "suspended"
    return {
        "message": f"Merchant account {action_label}",
        "is_active": user.is_active,
        "email_sent": email_sent,
        "email_note": email_note,
    }


@router.delete("/stores/{store_id}", summary="Delete a Store")
def delete_store(
    store_id: UUID,
    admin: dict = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Permanently delete a tenant store and its catalog/orders."""
    store = db.scalar(select(Store).where(Store.id == store_id))
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    store_name = store.name
    db.delete(store)
    db.commit()
    return {"message": f"Store '{store_name}' deleted"}


@router.delete("/users/{user_id}", summary="Delete a Merchant Account")
def delete_user(
    user_id: UUID,
    admin: dict = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Permanently delete a merchant account and their associated store."""
    user = db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Merchant not found")

    if user.email.lower() == settings.ADMIN_EMAIL.lower():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete Super Admin account")

    user_email = user.email
    if user.store:
        db.delete(user.store)
        db.flush()
    db.delete(user)
    db.commit()
    return {"message": f"Merchant '{user_email}' deleted"}
