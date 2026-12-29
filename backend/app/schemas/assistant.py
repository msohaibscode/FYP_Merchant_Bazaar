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
    voice_mode: str = "pipeline"
    max_discount_percent: int = 0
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
    text_only: bool = Field(False, description="When true (Text mode), skip backend TTS synthesis completely")
    on_checkout: bool = Field(False, description="True when customer is currently on the checkout page")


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
        "highlight_product",
        "show_all_products",
        "open_product",
        "add_to_cart",
        "go_to_checkout",
        "go_home",
        "collect_order_info",
        "confirm_order",
        "order_placed",
        "order_status",
        "get_policy",
    ]

    # Optional route destination for go_home / go_to_checkout
    url: Optional[str] = None

    # Populated for action == "filter_products" or "show_all_products"
    products: Optional[List[Dict[str, Any]]] = None

    # Populated for action == "open_product" or "highlight_product"
    product: Optional[Dict[str, Any]] = None

    # True only when customer explicitly asked to filter/narrow the grid
    explicit_filter: Optional[bool] = False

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

    # Populated for action == "order_status" (safe public tracking payload)
    order_status: Optional[Dict[str, Any]] = None

    # Optional UI display message
    message: Optional[str] = None


class SalesmanChatResponse(BaseModel):
    reply: str
    spoken_text: str
    tts_text: Optional[str] = None
    voice: Optional[str] = None
    suggested_action: Optional[str] = None
    audio_url: Optional[str] = None
    audio_urls: Optional[List[str]] = None
    customer_name: Optional[str] = None
    salesman_name: Optional[str] = None
    # Backward-compatible: None when AI responds with text only
    tool_call: Optional[ToolCallPayload] = None
    core_events: Optional[List[Dict[str, Any]]] = None
    # Module 11 observability / graceful-degradation fields (all optional)
    correlation_id: Optional[str] = None
    error_category: Optional[str] = None
    degraded_mode: Optional[str] = None  # "text_only" | "capped" | None
    metrics: Optional[Dict[str, Any]] = None
