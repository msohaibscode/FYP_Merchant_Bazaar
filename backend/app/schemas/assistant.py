from pydantic import BaseModel, Field
from typing import Optional, List, Any, Dict, Literal
from uuid import UUID
from datetime import datetime


class StoreKnowledgeUpdate(BaseModel):
    salesman_name: Optional[str] = Field(None, max_length=100)
    salesman_gender: Optional[str] = Field("male", max_length=20)
    business_description: Optional[str] = Field(None, max_length=5000)
    return_policy: Optional[str] = Field(None, max_length=3000)
    sales_pitch: Optional[str] = Field(None, max_length=2000)
    raw_content: Optional[str] = Field(None, max_length=15000)


class StoreKnowledgeResponse(BaseModel):
    id: UUID
    store_id: UUID
    salesman_name: Optional[str] = None
    salesman_gender: Optional[str] = "male"
    business_description: Optional[str] = None
    return_policy: Optional[str] = None
    sales_pitch: Optional[str] = None
    raw_content: Optional[str] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class SalesmanChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    history: List[ChatMessage] = Field(default_factory=list)
    session_id: Optional[str] = Field(None, description="Optional conversation session ID for persistent context")
    language: Optional[str] = Field("ur-PK", description="Language preference: ur-PK or en-US")


# ── Tool Calling Schemas ───────────────────────────────────────────────────────

class ToolCallPayload(BaseModel):
    """
    Structured payload returned alongside the spoken reply when the AI Salesman
    takes an action on the storefront (filter products, open product, add to cart,
    begin checkout, collect order info, place order).

    Frontend reads this field and dispatches the appropriate UI action via
    window.dispatchEvent(new CustomEvent('salesman:action', { detail: tool_call }))
    """
    action: Literal[
        "filter_products",
        "open_product",
        "add_to_cart",
        "go_to_checkout",
        "collect_order_info",
        "confirm_order",
        "order_placed",
        "get_policy",
    ]

    # Populated for action == "filter_products"
    products: Optional[List[Dict[str, Any]]] = None

    # Populated for action == "open_product"
    product: Optional[Dict[str, Any]] = None

    # Populated for action == "add_to_cart"
    # Shape mirrors CartContext.CartItem interface
    cart_item: Optional[Dict[str, Any]] = None

    # Populated for action == "filter_products" (describes applied filters)
    filter_params: Optional[Dict[str, Any]] = None

    # Populated for action == "collect_order_info" (which field is being collected)
    order_field: Optional[str] = None

    # Populated for action == "confirm_order" (full summary for customer confirmation)
    order_summary: Optional[Dict[str, Any]] = None

    # Populated for action == "order_placed"
    order_id: Optional[str] = None

    # Optional UI display message
    message: Optional[str] = None


class SalesmanChatResponse(BaseModel):
    reply: str
    spoken_text: str
    suggested_action: Optional[str] = None
    audio_url: Optional[str] = None
    # Backward-compatible: None when AI responds with text only
    tool_call: Optional[ToolCallPayload] = None
