"""
Shopping Context Manager
=========================
Maintains structured shopping requirements across conversation turns.
Attached to StoreSessionContext in conversation_context_service.py.

Key design decisions:
- Every field has an explicit 'explicit' flag: confirmed vs inferred.
- Preference changes update ONLY the changed field, preserving others.
- rejected_product_ids prevents re-recommending disliked products.
- last_search_product_ids enables positional references ("the second one").
- Serializes to a compact system-prompt addendum so Groq knows active context.
"""

import copy
import time
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

logger = logging.getLogger("shopping_context")


@dataclass
class ShoppingRequirements:
    """
    Structured representation of the customer's current shopping intent.
    Separates confirmed facts from inferences.
    """

    # ── Shopping stage ─────────────────────────────────────────────────────
    # BROWSING | SEARCHING | COMPARING | SELECTING | CONFIRMING_CART | ORDERING
    shopping_stage: str = "BROWSING"
    active_intent: Optional[str] = None

    # ── Category & keyword ──────────────────────────────────────────────────
    category: Optional[str] = None
    category_explicit: bool = False
    category_lock: Optional[str] = None

    keyword: Optional[str] = None
    keyword_explicit: bool = False

    # ── Purpose & occasion ─────────────────────────────────────────────────
    occasion: Optional[str] = None          # "wedding", "office", "casual", "gift"
    occasion_explicit: bool = False

    intended_use: Optional[str] = None      # "daily", "formal", "sport", "travel"
    use_explicit: bool = False

    # ── Attribute requirements ──────────────────────────────────────────────
    color: Optional[str] = None
    color_explicit: bool = False
    color_flexible: bool = True             # True = "around navy", False = "must be black"

    size: Optional[str] = None
    size_explicit: bool = False
    size_required_for_purchase: bool = False

    material: Optional[str] = None
    material_explicit: bool = False

    style: Optional[str] = None             # "formal", "casual", "traditional"
    style_explicit: bool = False

    # ── Budget ─────────────────────────────────────────────────────────────
    max_price: Optional[float] = None
    min_price: Optional[float] = None
    price_is_strict: bool = True            # "under X" = strict, "around X" = flexible
    budget_explicit: bool = False

    # ── Quantity ───────────────────────────────────────────────────────────
    quantity: int = 1

    # ── Session product tracking ───────────────────────────────────────────
    last_search_product_ids: List[str] = field(default_factory=list)
    discussed_product_ids: List[str] = field(default_factory=list)
    rejected_product_ids: List[str] = field(default_factory=list)
    selected_product_id: Optional[str] = None
    selected_variant_id: Optional[str] = None

    # ── Conversation tracking ──────────────────────────────────────────────
    awaiting_more_or_checkout: bool = False
    questions_asked: List[str] = field(default_factory=list)
    preference_change_count: int = 0
    last_updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "shopping_stage": self.shopping_stage,
            "active_intent": self.active_intent,
            "category": self.category,
            "keyword": self.keyword,
            "occasion": self.occasion,
            "color": self.color,
            "color_flexible": self.color_flexible,
            "size": self.size,
            "material": self.material,
            "style": self.style,
            "max_price": self.max_price,
            "min_price": self.min_price,
            "price_is_strict": self.price_is_strict,
            "last_search_product_ids": self.last_search_product_ids,
            "rejected_product_ids": self.rejected_product_ids,
            "selected_product_id": self.selected_product_id,
        }


def serialize_for_prompt(req: ShoppingRequirements) -> str:
    """
    Compact serialization injected into the system prompt so Groq knows
    what has already been confirmed. This prevents the AI from re-asking
    for attributes the customer already stated.
    """
    parts = []

    if req.category_lock:
        parts.append(
            f"LOCKED CATEGORY: '{req.category_lock}' — ONLY recommend/show items in '{req.category_lock}' "
            f"(on 'aur dikhao' / follow-ups, pick another '{req.category_lock}', NEVER another category)."
        )
    if req.category:
        parts.append(f"Category: {req.category}")
    if req.keyword:
        parts.append(f"Looking for: {req.keyword}")
    if req.occasion:
        parts.append(f"Occasion: {req.occasion}")
    if req.intended_use:
        parts.append(f"Use: {req.intended_use}")
    if req.color:
        strictness = "flexible" if req.color_flexible else "strict"
        parts.append(f"Color: {req.color} ({strictness})")
    if req.size:
        parts.append(f"Size: {req.size}")
    if req.material:
        parts.append(f"Material: {req.material}")
    if req.style:
        parts.append(f"Style: {req.style}")
    if req.max_price:
        budget_type = "strict max" if req.price_is_strict else "approx"
        parts.append(f"Budget: Rs {req.max_price:.0f} ({budget_type})")
    if req.min_price:
        parts.append(f"Min price: Rs {req.min_price:.0f}")
    if req.rejected_product_ids:
        parts.append(f"Customer rejected {len(req.rejected_product_ids)} product(s) — do not re-recommend them")
    if req.discussed_product_ids:
        parts.append(
            "Already shown product IDs (on 'aur dikhao' / 'doosri dikhao' / 'next', skip these and show a DIFFERENT product): "
            + ", ".join(pid[:8] for pid in req.discussed_product_ids[-8:])
        )
    if req.last_search_product_ids:
        ids_preview = req.last_search_product_ids[:5]
        parts.append(
            "Last search result IDs (1-indexed): "
            + ", ".join(f"#{i + 1}={pid[:8]}" for i, pid in enumerate(ids_preview))
        )
    if req.selected_product_id:
        parts.append(f"Currently highlighted/selected product ID: {req.selected_product_id[:8]}")

    if not parts:
        return ""

    return "[CUSTOMER SHOPPING CONTEXT — DO NOT RE-ASK THESE]\n" + "\n".join(parts) + "\n[END CONTEXT]\n"


def update_requirements(
    current: ShoppingRequirements,
    updates: Dict[str, Any],
) -> tuple:
    """
    Updates shopping requirements preserving all unchanged preferences.
    Returns (updated_requirements, list_of_what_changed).

    updates keys match ShoppingRequirements field names.
    Special key 'reject_product_ids': List[str] appends to rejected list.
    Special key 'add_search_results': List[str] sets last_search_product_ids.
    """
    updated = copy.deepcopy(current)
    changes = []

    # Color change
    if "color" in updates:
        old = updated.color
        updated.color = updates["color"]
        updated.color_explicit = True
        updated.color_flexible = updates.get("color_flexible", False)
        if old and old != updated.color:
            changes.append(f"Color: {old} -> {updated.color}")
            updated.last_search_product_ids = []  # Stale

    # Keyword change
    if "keyword" in updates:
        old = updated.keyword
        updated.keyword = updates["keyword"]
        updated.keyword_explicit = True
        if old != updated.keyword:
            changes.append(f"Keyword: {old} -> {updated.keyword}")
            updated.last_search_product_ids = []

    # Category lock (unlock on explicit request)
    if updates.get("unlock_category"):
        updated.category_lock = None
        updated.category = None
        updated.last_search_product_ids = []
    if "category_lock" in updates and updates["category_lock"]:
        updated.category_lock = str(updates["category_lock"])

    # Category change
    if "category" in updates:
        old = updated.category
        updated.category = updates["category"]
        updated.category_explicit = True
        if old != updated.category:
            changes.append(f"Category: {old} -> {updated.category}")
            updated.last_search_product_ids = []

    # Budget change
    if "max_price" in updates:
        old = updated.max_price
        updated.max_price = updates["max_price"]
        updated.price_is_strict = updates.get("price_is_strict", True)
        updated.budget_explicit = True
        if old != updated.max_price:
            changes.append(f"Budget: {old} -> Rs {updated.max_price:.0f}")
            updated.last_search_product_ids = []

    if "min_price" in updates:
        updated.min_price = updates["min_price"]
        updated.budget_explicit = True

    # Size change
    if "size" in updates:
        old = updated.size
        updated.size = updates["size"]
        updated.size_explicit = True
        if old != updated.size:
            changes.append(f"Size: {old} -> {updated.size}")

    # Material change
    if "material" in updates:
        updated.material = updates["material"]
        updated.material_explicit = True

    # Style change
    if "style" in updates:
        updated.style = updates["style"]
        updated.style_explicit = True

    # Occasion change
    if "occasion" in updates:
        updated.occasion = updates["occasion"]
        updated.occasion_explicit = True

    # Product rejections
    if "reject_product_ids" in updates:
        new_rejects = updates["reject_product_ids"]
        updated.rejected_product_ids.extend(
            pid for pid in new_rejects if pid not in updated.rejected_product_ids
        )
        updated.last_search_product_ids = []
        changes.append(f"Rejected {len(new_rejects)} product(s)")

    # Search results tracking
    if "add_search_results" in updates:
        new_ids = updates["add_search_results"]
        updated.last_search_product_ids = new_ids
        for pid in new_ids:
            if pid not in updated.discussed_product_ids:
                updated.discussed_product_ids.append(pid)

    # Selection tracking
    if "selected_product_id" in updates:
        updated.selected_product_id = updates["selected_product_id"]
    if "selected_variant_id" in updates:
        updated.selected_variant_id = updates["selected_variant_id"]

    # Shopping stage
    if "shopping_stage" in updates:
        updated.shopping_stage = updates["shopping_stage"]

    # Active intent
    if "active_intent" in updates:
        updated.active_intent = updates["active_intent"]
    if "awaiting_more_or_checkout" in updates:
        updated.awaiting_more_or_checkout = bool(updates["awaiting_more_or_checkout"])

    updated.preference_change_count += len(changes)
    updated.last_updated_at = time.time()
    return updated, changes


def should_search_immediately(req: ShoppingRequirements) -> bool:
    """
    Returns True when enough requirements exist to search without asking
    more follow-up questions.
    Rule: Search if any of these combinations exist.
    """
    return any([
        req.category and req.max_price and req.color,            # Complete: cat+budget+color
        req.category and req.keyword,                             # Category + keyword
        req.category and req.max_price,                           # Category + budget
        req.occasion and req.budget_explicit,                     # Occasion + budget
        req.keyword and req.color,                                # Keyword + color
        req.keyword and req.max_price,                            # Keyword + budget
        req.keyword and req.size,                                 # Keyword + size
        bool(req.keyword) and len(req.keyword) >= 4,              # Specific keyword alone
    ])


def get_next_question(req: ShoppingRequirements, language: str = "ur-PK") -> Optional[str]:
    """
    Returns the single most useful question to ask next.
    Returns None if search should proceed immediately.
    """
    is_urdu = "ur" in language.lower()

    # Already have enough to search
    if should_search_immediately(req):
        return None

    # Question priority ladder
    questions = [
        (
            req.category is None and req.keyword is None and req.occasion is None,
            "Kya aap kuch specific dhundh rahe hain? Jaise shirt, jacket, ya koi aur?" if is_urdu
            else "Are you looking for something specific, like a shirt, jacket, or something else?",
        ),
        (
            req.occasion is None and req.category is not None and req.intended_use is None,
            "Kisi khas occasion ke liye hai, ya rozana use ke liye?" if is_urdu
            else "Is this for a special occasion or everyday use?",
        ),
        (
            not req.budget_explicit and req.category is not None,
            "Koi budget prefer karein ge?" if is_urdu
            else "Do you have a budget in mind?",
        ),
        (
            req.color is None and req.category is not None and req.keyword is not None,
            "Koi color prefer hai?" if is_urdu
            else "Any color preference?",
        ),
    ]

    for condition, question in questions:
        if condition and question not in req.questions_asked:
            req.questions_asked.append(question)
            return question

    return None
