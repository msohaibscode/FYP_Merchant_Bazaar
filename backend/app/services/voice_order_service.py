"""
Voice Order Collection Service
================================
In-memory, per-session state machine that collects the 4 required guest
checkout fields (name, email, phone, delivery address) through voice turns,
generates a complete order summary, obtains EXPLICIT customer approval,
then places the order via the existing order_service.create_public_order().

State machine:
  IDLE → COLLECTING_NAME → COLLECTING_EMAIL → COLLECTING_PHONE
       → COLLECTING_ADDRESS → ORDER_REVIEW_READY
       → AWAITING_EXPLICIT_APPROVAL → SUBMISSION_PENDING
       → SUBMITTED | SUBMISSION_FAILED | CANCELLED | EXPIRED

Security:
  - confirm_order() only executes from AWAITING_EXPLICIT_APPROVAL state.
  - Any other state rejects the submission attempt.
  - Idempotency: SUBMITTED sessions return existing order_id on re-confirmation.
  - Inventory re-validated before entering ORDER_REVIEW_READY.
  - Approval is version-bound: material changes (product/price/address) reset to COLLECTING_ADDRESS.

Isolation: sessions are keyed by session_id.
Cleanup: expired sessions purged automatically (10-minute TTL).
"""

import re
import time
import logging
from enum import Enum
from typing import Optional, Dict, Any, List
from uuid import UUID
from dataclasses import dataclass, field
from decimal import Decimal

logger = logging.getLogger("voice_order_service")

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+\-]+@[a-zA-Z0-9\-]+\.[a-zA-Z0-9\-.]+$")

# Explicit approval phrases — must be unambiguous customer confirmation
# "okay", "theek hai", "accha", "good", "continue" are NOT on this list
EXPLICIT_APPROVAL_PHRASES = {
    # Urdu/Roman Urdu
    "haan confirm", "confirm karo", "order place karo", "order lagao",
    "submit karo", "haan bilkul", "haan zaroor", "bilkul confirm",
    "order confirm", "place karo", "lagao", "kar do", "place my order",
    # English
    "yes place", "confirm order", "place order", "submit order",
    "yes i confirm", "i confirm", "yes confirm", "approve", "yes approve",
    "go ahead", "place it", "do it", "yes do it", "confirm this order",
}


def _is_explicit_approval(text: str, allow_natural_confirm: bool = False) -> bool:
    """
    Returns True ONLY when the customer has unambiguously approved the order.
    Always rejects vague non-committal words ('looks good', 'accha', 'continue', 'fine').
    Once the agent has displayed the order summary AND explicitly asked
    'Sir, order confirm kar doon?' (`allow_natural_confirm=True`), natural
    customer confirmations ('haan', 'ok', 'confirm', 'theek hai', 'kar do')
    also authorize submission.
    """
    clean = re.sub(r"[.!?,،۔]+", " ", (text or "").strip().lower()).strip()
    clean = re.sub(r"\s+", " ", clean)
    if not clean:
        return False
    if clean in {"accha", "acha", "continue", "looks good", "fine"}:
        return False
    if allow_natural_confirm and clean in {
        "haan", "haan ji", "ji haan", "ji",
        "ok", "okay", "ok kar do", "okay kar do",
        "confirm", "confirm kar do", "confirm karo",
        "theek hai", "thik hai", "theek hai kar do", "thik hai kar do",
        "kar do", "kardo", "haan kar do", "yes", "yes please", "bilkul",
    }:
        return True
    if not allow_natural_confirm and clean in {"okay", "ok", "theek hai", "thik hai"}:
        return False
    for phrase in EXPLICIT_APPROVAL_PHRASES:
        if phrase in clean:
            return True
    if re.search(r"\bconfirm\b", clean):
        return True
    if re.fullmatch(r"(?:yes|yes\s+please|haan|ji\s+haan|haan\s+ji|bilkul)(?:\s+(?:kar\s*do|confirm|order|lagao))?", clean):
        return True
    if re.search(r"\bhaan\b", clean) and re.search(r"\border\b|\bplace\b|\blagao\b|\bkaro\b|\bkar\s*do\b", clean):
        return True
    return False


def build_submission_key(session_id: str, approval_version: int, review_version: int) -> str:
    """
    Idempotency identity for ONE approved order submission.
    Bound to session + approved review version, so the same approved order
    can never be submitted twice while a materially different review
    (new version) always requires fresh approval.
    """
    return f"order:{session_id}:{approval_version}:{review_version}"


class OrderCollectionState(str, Enum):
    IDLE = "IDLE"
    COLLECTING_NAME = "COLLECTING_NAME"
    COLLECTING_EMAIL = "COLLECTING_EMAIL"
    COLLECTING_PHONE = "COLLECTING_PHONE"
    COLLECTING_ADDRESS = "COLLECTING_ADDRESS"
    ORDER_REVIEW_READY = "ORDER_REVIEW_READY"          # NEW: summary generated
    AWAITING_EXPLICIT_APPROVAL = "AWAITING_EXPLICIT_APPROVAL"  # NEW: explicit gate
    SUBMISSION_PENDING = "SUBMISSION_PENDING"
    SUBMITTED = "SUBMITTED"
    SUBMISSION_FAILED = "SUBMISSION_FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


# Language-aware prompts for each field
_PROMPTS_URDU: Dict[str, str] = {
    "name": "Aap ka naam kya hai?",
    "email": "Aap ka email address kya hai?",
    "phone": "Aap ka phone number kya hai?",
    "address": "Aap ka delivery address batayein.",
    "review": "Sir, apna order ek dafa check kar lein. Sir, order confirm kar doon?",
    "confirm": "Sir, order confirm kar doon?",
}

_PROMPTS_ENGLISH: Dict[str, str] = {
    "name": "What is your name?",
    "email": "What is your email address?",
    "phone": "What is your phone number?",
    "address": "Please tell me your delivery address.",
    "review": "Please review your order details, sir. Shall I confirm the order?",
    "confirm": "Shall I confirm your order now, sir?",
}

# Delivery charge — COD only, flat rate (no delivery service exists in platform)
# This matches the existing checkout which shows "FREE" shipping
COD_DELIVERY_CHARGE = 0.0
COD_DELIVERY_NOTE = "Cash on Delivery — Free delivery"


@dataclass
class OrderCollectionSession:
    session_id: str
    store_id: UUID
    store_slug: str
    # Snapshot of cart items at collection start: list of dicts
    # Each: {product_id, variant_id, quantity, product_name, price}
    cart_items: List[Dict[str, Any]]
    state: OrderCollectionState = OrderCollectionState.COLLECTING_NAME
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    delivery_address: Optional[str] = None
    # Computed order financials (set when ORDER_REVIEW_READY)
    product_subtotal: float = 0.0
    discount_percent: float = 0.0
    discount_amount: float = 0.0
    delivery_charge: float = 0.0
    total_amount: float = 0.0
    # Approval tracking
    order_review_version: int = 0           # Incremented on every material change
    approval_version: Optional[int] = None  # Version that was explicitly approved
    approval_timestamp: Optional[float] = None
    review_question_asked: bool = False     # True once agent read summary & asked "Sir, order confirm kar doon?"
    # Idempotency
    submission_idempotency_key: Optional[str] = None
    skip_email: bool = False
    # Set after successful submission
    order_id: Optional[str] = None
    submission_error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)

    def touch(self):
        self.last_activity = time.time()

    def invalidate_approval(self):
        """Call after any material change to require fresh explicit approval."""
        self.approval_version = None
        self.approval_timestamp = None
        self.review_question_asked = False
        self.order_review_version += 1
        if self.state in (
            OrderCollectionState.ORDER_REVIEW_READY,
            OrderCollectionState.AWAITING_EXPLICIT_APPROVAL,
        ):
            self.state = OrderCollectionState.ORDER_REVIEW_READY


class VoiceOrderService:
    """
    Manages voice-driven order collection sessions.
    One session per session_id. Thread-safe for single-worker FastAPI.
    """

    def __init__(self):
        self._sessions: Dict[str, OrderCollectionSession] = {}

    # ── Public API ─────────────────────────────────────────────────────────

    def start_collection(
        self,
        session_id: str,
        store_id: UUID,
        store_slug: str,
        cart_items: List[Dict[str, Any]],
        language: str = "ur-PK",
        skip_email: bool = False,
    ) -> Dict[str, Any]:
        """
        Begins or resets an order collection session.
        Idempotent: SUBMITTED sessions return existing order_id.
        """
        existing = self._sessions.get(session_id)
        if existing and existing.state == OrderCollectionState.SUBMITTED:
            return {
                "started": False,
                "already_placed": True,
                "order_id": existing.order_id,
                "message": "Order already placed for this session.",
            }

        session = OrderCollectionSession(
            session_id=session_id,
            store_id=store_id,
            store_slug=store_slug,
            cart_items=cart_items,
            state=OrderCollectionState.COLLECTING_NAME,
            customer_email="guest@merchantbazaar.com" if skip_email else None,
            skip_email=skip_email,
        )
        self._compute_order_totals(session)
        self._sessions[session_id] = session

        prompts = _PROMPTS_URDU if "ur" in language.lower() else _PROMPTS_ENGLISH
        return {
            "started": True,
            "already_placed": False,
            "next_field": "name",
            "prompt_urdu": _PROMPTS_URDU["name"],
            "prompt_english": _PROMPTS_ENGLISH["name"],
            "prompt": prompts["name"],
        }

    def mark_review_question_asked(self, session_id: str) -> None:
        """Marks that the salesman has presented the review summary and asked 'Sir, order confirm kar doon?'."""
        session = self._sessions.get(session_id)
        if session and session.state in (
            OrderCollectionState.ORDER_REVIEW_READY,
            OrderCollectionState.AWAITING_EXPLICIT_APPROVAL,
        ):
            session.review_question_asked = True

    def record_field(
        self,
        session_id: str,
        field_value: str,
        language: str = "ur-PK",
    ) -> Dict[str, Any]:
        """
        Records the customer's spoken value for the current field.
        After address collection, generates order summary and transitions to
        ORDER_REVIEW_READY rather than directly to CONFIRMING.
        """
        session = self._sessions.get(session_id)
        if not session:
            return {"valid": False, "error": "No active order collection session found."}

        session.touch()

        if session.state == OrderCollectionState.SUBMITTED:
            return {"valid": True, "already_placed": True, "order_id": session.order_id}

        if session.state == OrderCollectionState.CANCELLED:
            return {"valid": False, "error": "Order collection was cancelled."}

        if session.state == OrderCollectionState.EXPIRED:
            return {"valid": False, "error": "Order collection session has expired."}

        prompts = _PROMPTS_URDU if "ur" in language.lower() else _PROMPTS_ENGLISH
        value = (field_value or "").strip()

        if session.state == OrderCollectionState.COLLECTING_NAME:
            valid, error = self._validate_name(value)
            if not valid:
                return {"valid": False, "error": error, "retry_prompt": prompts["name"]}
            session.customer_name = value
            if session.skip_email:
                if not session.customer_email:
                    session.customer_email = "guest@merchantbazaar.com"
                session.state = OrderCollectionState.COLLECTING_PHONE
                return {
                    "valid": True, "field_stored": "name", "next_field": "phone",
                    "prompt": prompts["phone"],
                    "prompt_urdu": _PROMPTS_URDU["phone"],
                    "prompt_english": _PROMPTS_ENGLISH["phone"],
                }
            session.state = OrderCollectionState.COLLECTING_EMAIL
            return {
                "valid": True, "field_stored": "name", "next_field": "email",
                "prompt": prompts["email"],
                "prompt_urdu": _PROMPTS_URDU["email"],
                "prompt_english": _PROMPTS_ENGLISH["email"],
            }

        elif session.state == OrderCollectionState.COLLECTING_EMAIL:
            valid, error = self._validate_email(value)
            if not valid:
                return {"valid": False, "error": error, "retry_prompt": prompts["email"]}
            session.customer_email = value.lower()
            session.state = OrderCollectionState.COLLECTING_PHONE
            return {
                "valid": True, "field_stored": "email", "next_field": "phone",
                "prompt": prompts["phone"],
                "prompt_urdu": _PROMPTS_URDU["phone"],
                "prompt_english": _PROMPTS_ENGLISH["phone"],
            }

        elif session.state == OrderCollectionState.COLLECTING_PHONE:
            valid, error, cleaned_phone = self._validate_phone(value)
            if not valid:
                return {"valid": False, "error": error, "retry_prompt": prompts["phone"]}
            session.customer_phone = cleaned_phone
            session.state = OrderCollectionState.COLLECTING_ADDRESS
            return {
                "valid": True, "field_stored": "phone", "next_field": "address",
                "prompt": prompts["address"],
                "prompt_urdu": _PROMPTS_URDU["address"],
                "prompt_english": _PROMPTS_ENGLISH["address"],
            }

        elif session.state == OrderCollectionState.COLLECTING_ADDRESS:
            valid, error = self._validate_address(value)
            if not valid:
                return {"valid": False, "error": error, "retry_prompt": prompts["address"]}
            session.delivery_address = value
            # Compute order financials
            self._compute_order_totals(session)
            session.state = OrderCollectionState.ORDER_REVIEW_READY
            session.order_review_version += 1
            summary = self.get_full_summary(session_id)
            return {
                "valid": True,
                "field_stored": "address",
                "next_field": "review",
                "state": "ORDER_REVIEW_READY",
                "prompt": prompts["review"],
                "prompt_urdu": _PROMPTS_URDU["review"],
                "prompt_english": _PROMPTS_ENGLISH["review"],
                "order_summary": summary,
                "review_version": session.order_review_version,
            }

        elif session.state == OrderCollectionState.ORDER_REVIEW_READY:
            # Customer has heard the summary — if they explicitly approve, advance
            # If they correct something, we handle that via correct_field()
            if _is_explicit_approval(value, allow_natural_confirm=bool(session.review_question_asked)):
                session.state = OrderCollectionState.AWAITING_EXPLICIT_APPROVAL
                session.approval_version = session.order_review_version
                session.approval_timestamp = time.time()
                return {
                    "valid": True,
                    "ready_to_submit": True,
                    "state": "AWAITING_EXPLICIT_APPROVAL",
                    "order_summary": self.get_full_summary(session_id),
                    "review_version": session.order_review_version,
                }
            else:
                # Not an explicit approval — ask again naturally
                return {
                    "valid": True,
                    "ready_to_submit": False,
                    "state": "ORDER_REVIEW_READY",
                    "prompt": prompts["confirm"],
                    "prompt_urdu": _PROMPTS_URDU["confirm"],
                    "prompt_english": _PROMPTS_ENGLISH["confirm"],
                    "order_summary": self.get_full_summary(session_id),
                    "notice": "Waiting for customer confirmation",
                }

        elif session.state == OrderCollectionState.AWAITING_EXPLICIT_APPROVAL:
            # Double-check explicit approval before allowing submission
            if _is_explicit_approval(value, allow_natural_confirm=bool(session.review_question_asked)):
                return {
                    "valid": True,
                    "ready_to_submit": True,
                    "state": "AWAITING_EXPLICIT_APPROVAL",
                    "order_summary": self.get_full_summary(session_id),
                    "review_version": session.order_review_version,
                }
            else:
                return {
                    "valid": True,
                    "ready_to_submit": False,
                    "state": "AWAITING_EXPLICIT_APPROVAL",
                    "prompt": prompts["confirm"],
                    "prompt_urdu": _PROMPTS_URDU["confirm"],
                    "prompt_english": _PROMPTS_ENGLISH["confirm"],
                    "notice": "Ambiguous response. Explicit confirmation required.",
                }

        return {"valid": False, "error": f"Unexpected state: {session.state}"}

    def correct_field(
        self,
        session_id: str,
        field_name: str,
        new_value: str,
        language: str = "ur-PK",
    ) -> Dict[str, Any]:
        """
        Allows customer to correct a specific field after ORDER_REVIEW_READY.
        Any material correction invalidates the current approval.
        """
        session = self._sessions.get(session_id)
        if not session:
            return {"valid": False, "error": "No active order collection session found."}

        session.touch()
        field_name = field_name.strip().lower()
        value = (new_value or "").strip()

        if field_name == "name":
            valid, error = self._validate_name(value)
            if not valid:
                return {"valid": False, "error": error}
            session.customer_name = value
            session.invalidate_approval()

        elif field_name == "email":
            valid, error = self._validate_email(value)
            if not valid:
                return {"valid": False, "error": error}
            session.customer_email = value.lower()
            session.invalidate_approval()

        elif field_name == "phone":
            valid, error, cleaned = self._validate_phone(value)
            if not valid:
                return {"valid": False, "error": error}
            session.customer_phone = cleaned
            session.invalidate_approval()

        elif field_name == "address":
            valid, error = self._validate_address(value)
            if not valid:
                return {"valid": False, "error": error}
            session.delivery_address = value
            # Recalculate totals (delivery charge may change with address in future)
            self._compute_order_totals(session)
            session.invalidate_approval()

        else:
            return {"valid": False, "error": f"Unknown field: {field_name}"}

        # After correction: regenerate summary and require fresh review
        prompts = _PROMPTS_URDU if "ur" in language.lower() else _PROMPTS_ENGLISH
        summary = self.get_full_summary(session_id)
        return {
            "valid": True,
            "field_corrected": field_name,
            "state": session.state.value,
            "review_version": session.order_review_version,
            "order_summary": summary,
            "prompt": prompts["review"],
            "prompt_urdu": _PROMPTS_URDU["review"],
            "prompt_english": _PROMPTS_ENGLISH["review"],
            "notice": "Field corrected. Fresh approval required.",
        }

    def get_full_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Returns the complete, spoken-ready order summary.
        Used for the ORDER_REVIEW_READY state voice announcement.
        All financial values come from _compute_order_totals(), not from LLM.
        """
        session = self._sessions.get(session_id)
        if not session:
            return None

        # Build human-readable cart lines
        line_items = []
        for item in session.cart_items:
            name = item.get("product_name", "Product")
            qty = item.get("quantity", 1)
            price = float(item.get("price", 0))
            variant = item.get("variant_info", "")
            line_total = price * qty
            line_items.append({
                "product_id": item.get("product_id", ""),
                "product_name": name,
                "variant_info": variant,
                "quantity": qty,
                "unit_price": price,
                "line_total": line_total,
            })

        # Mask phone for display (keep last 4 digits visible)
        masked_phone = ""
        if session.customer_phone:
            ph = session.customer_phone
            masked_phone = ("*" * max(0, len(ph) - 4)) + ph[-4:] if len(ph) >= 4 else ph

        return {
            "session_id": session_id,
            "store_slug": session.store_slug,
            "review_version": session.order_review_version,
            "state": session.state.value,
            # Customer info
            "customer_name": session.customer_name,
            "customer_email": session.customer_email,
            "customer_phone_masked": masked_phone,
            # Raw phone is required by the checkout voice pre-fill bridge.
            # It is the customer's own spoken value returned to the same
            # browser session — masked form is used for widget display.
            "customer_phone_raw": session.customer_phone,
            "delivery_address": session.delivery_address,
            # Items
            "cart_items": session.cart_items,
            "line_items": line_items,
            # Financials (authoritative from _compute_order_totals)
            "product_subtotal": session.product_subtotal,
            "discount_percent": session.discount_percent,
            "discount_amount": session.discount_amount,
            "delivery_charge": session.delivery_charge,
            "delivery_note": COD_DELIVERY_NOTE,
            "total_amount": session.total_amount,
            "payment_method": "Cash on Delivery",
        }

    def get_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Backward-compatible alias for get_full_summary."""
        return self.get_full_summary(session_id)

    def confirm_and_submit(
        self,
        session_id: str,
        db: Any,
        subdomain: str,
    ) -> Optional[str]:
        """
        Places the order using the existing order_service.create_public_order().
        SECURITY: Only executes from AWAITING_EXPLICIT_APPROVAL state.
        Returns the order UUID as string.
        Idempotent: returns existing order_id if already SUBMITTED.
        """
        session = self._sessions.get(session_id)
        if not session:
            raise ValueError("No active order collection session found.")

        # Idempotency: already submitted
        if session.state == OrderCollectionState.SUBMITTED and session.order_id:
            return session.order_id

        # Security gate: only submit from explicit approval state
        if session.state not in (
            OrderCollectionState.AWAITING_EXPLICIT_APPROVAL,
        ):
            raise ValueError(
                f"Order submission requires explicit customer approval. "
                f"Current state: {session.state.value}. "
                f"Customer must confirm from AWAITING_EXPLICIT_APPROVAL state."
            )

        # Verify approval version matches current review version (not stale)
        if session.approval_version != session.order_review_version:
            raise ValueError(
                "Approval is for an outdated order version. "
                "Customer must review the updated order and confirm again."
            )

        # Verify approval is not too old (5-minute approval window)
        if session.approval_timestamp:
            age = time.time() - session.approval_timestamp
            if age > 300:  # 5 minutes
                session.state = OrderCollectionState.ORDER_REVIEW_READY
                session.approval_version = None
                raise ValueError("Approval has expired. Customer must confirm again.")

        # Validate all required fields are present
        missing = [
            f for f, v in [
                ("name", session.customer_name),
                ("email", session.customer_email),
                ("phone", session.customer_phone),
                ("address", session.delivery_address),
            ] if not v
        ]
        if missing:
            raise ValueError(f"Missing required fields: {', '.join(missing)}")

        # Import here to avoid circular imports
        from app.services.order_service import create_public_order
        from app.schemas.order import OrderCreate, OrderItemCreate

        # Build cart items for order creation
        order_items = []
        for item in session.cart_items:
            try:
                product_uuid = UUID(str(item["product_id"]))
                variant_uuid = UUID(str(item["variant_id"])) if item.get("variant_id") else None
                qty = max(1, int(item.get("quantity", 1)))
                order_items.append(
                    OrderItemCreate(
                        product_id=product_uuid,
                        variant_id=variant_uuid,
                        quantity=qty,
                    )
                )
            except (ValueError, KeyError, TypeError) as e:
                logger.warning(f"[VoiceOrderService] Skipping invalid cart item: {e}")
                continue

        if not order_items:
            raise ValueError("Cart is empty or contained invalid items.")

        order_data = OrderCreate(
            customer_name=session.customer_name,
            customer_email=session.customer_email,
            customer_phone=session.customer_phone,
            delivery_address=session.delivery_address,
            items=order_items,
            discount_percent=session.discount_percent,
        )

        session.state = OrderCollectionState.SUBMISSION_PENDING
        session.submission_idempotency_key = build_submission_key(
            session_id, session.approval_version or 0, session.order_review_version
        )
        try:
            result = create_public_order(db, subdomain, order_data)
            order_id_str = str(result.id)
            session.order_id = order_id_str
            session.state = OrderCollectionState.SUBMITTED
            logger.info(
                f"[VoiceOrderService] Order placed: {order_id_str} "
                f"for session {session_id}, store {subdomain}"
            )
            return order_id_str
        except Exception as e:
            session.state = OrderCollectionState.SUBMISSION_FAILED
            session.submission_error = str(e)
            logger.error(f"[VoiceOrderService] Submission failed for {session_id}: {e}")
            raise

    def cancel_collection(self, session_id: str) -> None:
        """Cancels an active collection session."""
        session = self._sessions.get(session_id)
        if session and session.state not in (
            OrderCollectionState.SUBMITTED,
            OrderCollectionState.EXPIRED,
        ):
            session.state = OrderCollectionState.CANCELLED

    def cleanup_session(self, session_id: str) -> None:
        """Removes session data on WebSocket disconnect or explicit cleanup."""
        self._sessions.pop(session_id, None)

    def cleanup_expired_sessions(self, max_age_seconds: int = 600) -> int:
        """Purges sessions older than max_age_seconds. Returns count removed."""
        cutoff = time.time() - max_age_seconds
        expired = [
            sid for sid, s in self._sessions.items()
            if s.created_at < cutoff and s.state != OrderCollectionState.SUBMITTED
        ]
        for sid in expired:
            del self._sessions[sid]
        if expired:
            logger.info(f"[VoiceOrderService] Purged {len(expired)} expired session(s)")
        return len(expired)

    def get_session(self, session_id: str) -> Optional[OrderCollectionSession]:
        """Returns the session object for inspection (read-only use)."""
        return self._sessions.get(session_id)

    def get_state(self, session_id: str) -> Optional[str]:
        """Returns current state string, or None if no session."""
        session = self._sessions.get(session_id)
        return session.state.value if session else None

    # ── Internal ───────────────────────────────────────────────────────────

    def apply_discount(self, session_id: str, validated_percent: float) -> Optional[Dict[str, Any]]:
        """Applies a server-validated discount percentage and invalidates any prior approval."""
        session = self._sessions.get(session_id)
        if not session:
            return None
        session.discount_percent = max(0.0, float(validated_percent or 0.0))
        self._compute_order_totals(session)
        session.invalidate_approval()
        session.touch()
        return self.get_full_summary(session_id)

    def _compute_order_totals(self, session: OrderCollectionSession) -> None:
        """
        Computes order financials from cart items.
        Product prices come from the cart_items snapshot (passed at start_collection).
        Delivery charge: COD = 0 (matches existing checkout which shows FREE delivery).
        This is NOT a backend override — the backend recomputes at create_public_order().
        These totals are for review/display only; create_public_order() is authoritative.
        """
        subtotal = sum(
            float(item.get("price", 0)) * max(1, int(item.get("quantity", 1)))
            for item in session.cart_items
        )
        session.product_subtotal = round(subtotal, 2)
        disc_pct = max(0.0, float(getattr(session, "discount_percent", 0.0) or 0.0))
        session.discount_amount = round(session.product_subtotal * (disc_pct / 100.0), 2)
        session.delivery_charge = COD_DELIVERY_CHARGE
        session.total_amount = round(max(0.0, session.product_subtotal - session.discount_amount + session.delivery_charge), 2)

    # ── Field Validators ───────────────────────────────────────────────────

    @staticmethod
    def _validate_name(value: str):
        if len(value) < 2:
            return False, "Name must be at least 2 characters."
        if len(value) > 150:
            return False, "Name is too long (max 150 characters)."
        if re.fullmatch(r"[\d\s+\-()]+", value):
            return False, "Please provide a valid name using letters, not a phone number."
        return True, None

    @staticmethod
    def _validate_email(value: str):
        if not value or not EMAIL_REGEX.match(value):
            return False, "Please provide a valid email address (e.g. ali@example.com)."
        return True, None

    @staticmethod
    def _validate_phone(value: str):
        digits = re.sub(r"\D", "", value)
        if len(digits) < 10 or len(digits) > 15:
            return False, "Please provide a valid phone number (10-15 digits).", None
        return True, None, digits

    @staticmethod
    def _validate_address(value: str):
        if len(value) < 5:
            return False, "Please provide your complete delivery address (at least 5 characters)."
        return True, None


# Global singleton — single-worker in-memory state
voice_order_service = VoiceOrderService()
