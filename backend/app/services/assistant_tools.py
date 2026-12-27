"""
AI Salesman Tool Executor
==========================
Provides validated, store-scoped tool functions for the AI Salesman.

SECURITY CONTRACT:
- store_id always comes from server-side validated request context.
- store_id is NEVER read from Groq tool arguments.
- All UUID parameters validated before DB access.
- All string parameters stripped and length-capped before SQL LIKE queries.
- Read-only operations never mutate the database.
- Only confirm_order triggers a DB write, and only via the existing order_service.

Tool definitions (TOOL_SCHEMAS) are in Groq function-calling JSON format.
execute_tool() is the single dispatch entry point called by groq_service.

Phase R-1 additions (product discovery engine):
  - search_products: description search, color synonyms, occasion keyword search,
                     price_flexible flag, match_reasons, zero-result fallback
  - compare_products: verified side-by-side comparison with data-gap reporting
  - find_alternatives: similarity-based alternative search
  - get_product_variants: list all variants with stock status per variant
  - rank_products_in_memory: scoring against ShoppingRequirements
"""

import logging
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, or_
from sqlalchemy.orm import Session, joinedload

from app.models.product import Product, ProductStatus
from app.models.product_variant import ProductVariant, VariantType
from app.models.category import Category
from app.schemas.assistant import ToolCallPayload
from app.services import knowledge_service
from app.services.voice_order_service import voice_order_service

logger = logging.getLogger("assistant_tools")

# ── Color Synonym Map ─────────────────────────────────────────────────────────
# Expands customer color queries to match merchant-entered variant values.
# Keeps recall high without sacrificing precision on exact colors.

_COLOR_SYNONYMS: Dict[str, List[str]] = {
    "navy": ["navy", "navy blue", "dark blue"],
    "navy blue": ["navy", "navy blue", "dark blue"],
    "dark blue": ["navy", "navy blue", "dark blue"],
    "sky blue": ["sky blue", "light blue", "baby blue"],
    "light blue": ["sky blue", "light blue", "baby blue"],
    "maroon": ["maroon", "dark red", "wine", "burgundy"],
    "dark red": ["maroon", "dark red", "wine", "burgundy"],
    "off white": ["off white", "off-white", "cream", "ivory", "beige"],
    "off-white": ["off white", "off-white", "cream", "ivory", "beige"],
    "cream": ["off white", "off-white", "cream", "ivory"],
    "charcoal": ["charcoal", "dark grey", "dark gray"],
    "grey": ["grey", "gray", "charcoal"],
    "gray": ["grey", "gray", "charcoal"],
    "dark brown": ["dark brown", "coffee", "chocolate"],
    "brown": ["brown", "tan", "khaki"],
    "light grey": ["light grey", "light gray", "silver"],
    "light gray": ["light grey", "light gray", "silver"],
}

# Occasion → keyword hints for description search
_OCCASION_KEYWORDS: Dict[str, List[str]] = {
    "wedding": ["formal", "wedding", "shadi", "elegant", "embroidered", "party"],
    "office": ["office", "formal", "professional", "work", "business"],
    "casual": ["casual", "everyday", "daily", "comfortable", "relaxed"],
    "summer": ["breathable", "light", "summer", "lawn", "cotton", "linen"],
    "winter": ["warm", "winter", "wool", "fleece", "thick", "jacket"],
    "party": ["party", "evening", "festive", "glamour", "celebration"],
    "gift": ["gift", "premium", "special", "luxury", "elegant"],
    "sport": ["sport", "athletic", "gym", "active", "workout", "jersey"],
    "travel": ["comfortable", "lightweight", "travel", "easy"],
}


def _expand_color_synonyms(color: str) -> List[str]:
    """Return all ILIKE search terms for a given color."""
    lower = color.strip().lower()
    return _COLOR_SYNONYMS.get(lower, [lower])


def _occasion_to_keywords(occasion: str) -> List[str]:
    """Return product description keywords relevant for an occasion."""
    return _OCCASION_KEYWORDS.get(occasion.strip().lower(), [occasion.strip().lower()])


# ── Groq Function-Calling Tool Schemas ────────────────────────────────────────

TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Search the current store's product catalog. Use when the customer asks to "
                "see, browse, or find products — including by category, price range, color, "
                "size, occasion, or general keyword. Never invent products; always call this tool."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category_name": {
                        "type": "string",
                        "description": "Product category name to filter by (e.g. 'shirts', 'lawn suits')",
                    },
                    "max_price": {
                        "type": "number",
                        "description": "Maximum product price in PKR",
                    },
                    "min_price": {
                        "type": "number",
                        "description": "Minimum product price in PKR",
                    },
                    "color": {
                        "type": "string",
                        "description": "Color preference to filter variants (e.g. 'blue', 'navy', 'off-white')",
                    },
                    "size": {
                        "type": "string",
                        "description": "Size preference to filter variants (e.g. 'M', 'XL', '32')",
                    },
                    "keyword": {
                        "type": "string",
                        "description": "Keyword to search in product name or description",
                    },
                    "occasion": {
                        "type": "string",
                        "description": "Customer occasion for description-based search (e.g. 'wedding', 'office', 'casual', 'summer')",
                    },
                    "material": {
                        "type": "string",
                        "description": "Material preference to filter variants (e.g. 'cotton', 'linen', 'polyester')",
                    },
                    "price_flexible": {
                        "type": "boolean",
                        "description": "If true, max_price is approximate; allow up to 15% over. Use for 'around Rs X' requests.",
                    },
                    "explicit_filter": {
                        "type": "boolean",
                        "description": "True ONLY if the customer explicitly asked to narrow/hide everything else in the grid (e.g. 'sirf 5000 se kam dikhao'). Default false keeps the full catalog visible and highlights matches.",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "show_all_products",
            "description": (
                "Reset any active filters or highlights and show ALL products in the store again. "
                "Use when customer says 'saari cheezein dikhao', 'sab dikhao', 'all products', "
                "'saari watches dikhao', or 'show everything'."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product",
            "description": (
                "Get full details for a specific product including all variants, images, and stock. "
                "Use when the customer asks to 'open', 'view', or 'see details' of a named product, "
                "or references 'the first one', 'the second one', etc."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "UUID of the product to retrieve",
                    },
                },
                "required": ["product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_variants",
            "description": (
                "List all variants (sizes, colors, materials) for a specific product with per-variant stock. "
                "Use when customer asks 'what sizes are available?' or 'do you have this in XL?'"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "UUID of the product",
                    },
                },
                "required": ["product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_stock",
            "description": "Check current stock availability for a product or a specific variant.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "UUID of the product",
                    },
                    "variant_id": {
                        "type": "string",
                        "description": "UUID of the specific variant (optional)",
                    },
                },
                "required": ["product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_products",
            "description": (
                "Compare two products side-by-side using verified catalog data. "
                "Use when customer says 'compare these two', 'which one is better', "
                "'what is the difference', or 'why is this more expensive'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id_a": {
                        "type": "string",
                        "description": "UUID of the first product",
                    },
                    "product_id_b": {
                        "type": "string",
                        "description": "UUID of the second product",
                    },
                },
                "required": ["product_id_a", "product_id_b"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_alternatives",
            "description": (
                "Find similar or alternative products when the requested product is unavailable, "
                "too expensive, or the customer dislikes the options shown. "
                "Use when customer says 'show me something similar', 'cheaper option', "
                "'out of stock alternative', or 'I don't like any of these'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "reference_product_id": {
                        "type": "string",
                        "description": "UUID of the product to find alternatives for",
                    },
                    "reason": {
                        "type": "string",
                        "enum": ["cheaper", "out_of_stock", "different_color", "disliked", "general"],
                        "description": "Why an alternative is needed",
                    },
                    "max_price": {
                        "type": "number",
                        "description": "Maximum price for the alternative",
                    },
                },
                "required": ["reference_product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_to_cart_validate",
            "description": (
                "Validate that a product (and optional variant) can be added to the cart. "
                "Call this when the customer says 'add to cart', 'lena hai', 'cart mein daal do', "
                "or indicates intent to purchase a specific item. This does NOT modify the database; "
                "it returns the validated cart item for the frontend to add."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "UUID of the product to add",
                    },
                    "quantity": {
                        "type": "integer",
                        "description": "Quantity to add (default 1)",
                    },
                    "variant_id": {
                        "type": "string",
                        "description": "UUID of the selected variant (optional)",
                    },
                },
                "required": ["product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_store_policy",
            "description": (
                "Retrieve store policies: return/refund policy, business description, sales pitch. "
                "Use when customer asks about returns, exchange, refund, shipping, or store information."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "navigate_to",
            "description": (
                "Navigate the customer to a specific storefront page: checkout, cart, or home. "
                "Use when customer says 'checkout', 'go to cart', 'proceed to payment', or similar."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "destination": {
                        "type": "string",
                        "enum": ["checkout", "cart", "home"],
                        "description": "Target destination page",
                    },
                },
                "required": ["destination"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "begin_order_collection",
            "description": (
                "Start collecting the customer's order information through voice conversation "
                "(name, email, phone, delivery address). Call when customer says "
                "'order karna hai', 'buy', 'purchase', 'checkout', or confirms they want to place an order."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "language": {
                        "type": "string",
                        "description": "Conversation language: 'ur-PK' or 'en-US'",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "collect_order_field",
            "description": (
                "Record the customer's spoken answer for the current order collection field "
                "(name, email, phone, or address). Call during active order collection when "
                "the customer provides their information."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "field_value": {
                        "type": "string",
                        "description": "The value the customer spoke for the current field",
                    },
                    "language": {
                        "type": "string",
                        "description": "Conversation language: 'ur-PK' or 'en-US'",
                    },
                },
                "required": ["field_value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "confirm_order",
            "description": (
                "Place the order after the customer gives EXPLICIT confirmation of the order summary. "
                "Only call this when the customer clearly says 'confirm order', 'place order', "
                "'haan confirm karo', 'order lagao', or an equivalent UNAMBIGUOUS affirmation. "
                "Do NOT call for: 'okay', 'theek hai', 'accha', 'looks good', 'continue', 'fine'."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "correct_order_field",
            "description": (
                "Correct a specific order field (name, email, phone, or address) after the order "
                "summary has been shown. Use when the customer says 'change my address', "
                "'update my phone number', 'my name is different', etc. "
                "Any correction invalidates the previous approval and requires fresh confirmation."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "field_name": {
                        "type": "string",
                        "enum": ["name", "email", "phone", "address"],
                        "description": "Which order field to correct",
                    },
                    "new_value": {
                        "type": "string",
                        "description": "The corrected value for the field",
                    },
                    "language": {
                        "type": "string",
                        "description": "Conversation language: 'ur-PK' or 'en-US'",
                    },
                },
                "required": ["field_name", "new_value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_order_status",
            "description": (
                "Look up the status of a customer's previously placed order in THIS store. "
                "Use when customer asks 'where is my order', 'has my order been confirmed', "
                "'order status'. Requires BOTH the order reference ID and the contact "
                "(email or phone) used at checkout — never guess or invent statuses."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_reference": {
                        "type": "string",
                        "description": "Order reference ID given to the customer after checkout",
                    },
                    "contact": {
                        "type": "string",
                        "description": "Email address or phone number used when the order was placed",
                    },
                },
                "required": ["order_reference", "contact"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "apply_discount",
            "description": (
                "Validate and apply a percentage discount ONLY to close a sale when allowed "
                "by this store's admin max_discount_percent limit. Never invent or exceed the limit."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "requested_percent": {
                        "type": "number",
                        "description": "Requested discount percentage (e.g. 5 or 10)",
                    },
                },
                "required": ["requested_percent"],
            },
        },
    },
]


# ── Individual Tool Implementations ───────────────────────────────────────────

_INFERRED_CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("Watches", ("watch", "watches", "ghari", "ghadi", "ghariyan", "wristwatch", "timepiece")),
    ("Headphones", ("headphone", "headphones", "earbud", "earbuds", "earphone", "earphones", "airpod", "airpods", "handsfree")),
    ("Rings", ("ring", "rings", "angoothi")),
    ("Wallets", ("wallet", "wallets", "batwa")),
    ("Bags", ("bag", "bags", "handbag", "handbags", "tote", "purse", "backpack")),
    ("Dupattas", ("dupatta", "dupattas", "scarf", "shawl")),
    ("Shoes", ("shoe", "shoes", "sneaker", "sneakers", "joota", "jootay", "sandal", "sandals", "chappal")),
    ("Sunglasses", ("sunglass", "sunglasses", "glasses", "chashma", "goggles")),
    ("Bottles", ("bottle", "bottles", "flask", "thermos")),
    ("Kurtas", ("kurta", "kurtas", "kameez")),
    ("Chains", ("chain", "chains", "necklace", "locket")),
]


def infer_category_from_text(text: Optional[str]) -> Optional[str]:
    """Infers canonical category from product name or user query when DB category_id is NULL."""
    import re as _re
    tokens = set(_re.findall(r"[a-z0-9]+", (text or "").lower()))
    if not tokens:
        return None
    for canonical, kws in _INFERRED_CATEGORY_RULES:
        for kw in kws:
            if kw in tokens:
                return canonical
    # Substring fallback for concatenated product names (e.g. "smartwatch")
    raw = (text or "").lower()
    for canonical, kws in _INFERRED_CATEGORY_RULES:
        for kw in kws:
            if len(kw) >= 4 and kw in raw:
                return canonical
    return None


def effective_product_category(prod: Any) -> Optional[str]:
    """Returns DB category name if present, otherwise infers from product name."""
    if isinstance(prod, dict):
        explicit = str(prod.get("category_name") or prod.get("category") or "").strip()
        return explicit or infer_category_from_text(prod.get("name"))
    cat_obj = getattr(prod, "category", None)
    explicit = str(getattr(cat_obj, "name", "") or "").strip() if cat_obj else ""
    return explicit or infer_category_from_text(getattr(prod, "name", None))


def _category_matches_target(prod_cat: Optional[str], prod_name: Optional[str], target_cat: Optional[str]) -> bool:
    tc = (target_cat or "").strip().lower()
    if not tc:
        return True
    inferred_target = (infer_category_from_text(tc) or tc).lower()
    inferred_prod = (prod_cat or infer_category_from_text(prod_name) or "").strip().lower()
    if inferred_prod:
        if inferred_prod == tc or inferred_prod == inferred_target:
            return True
        if tc in inferred_prod or inferred_prod in tc or inferred_target in inferred_prod or inferred_prod in inferred_target:
            return True
    tc_stem = tc.rstrip("es").rstrip("s") if len(tc) > 3 else tc
    pn = (prod_name or "").strip().lower()
    return len(tc_stem) >= 4 and tc_stem in pn


def search_products(
    store_id: UUID,
    db: Session,
    category_name: Optional[str] = None,
    max_price: Optional[float] = None,
    min_price: Optional[float] = None,
    color: Optional[str] = None,
    size: Optional[str] = None,
    keyword: Optional[str] = None,
    # Phase R-1 new parameters:
    occasion: Optional[str] = None,
    material: Optional[str] = None,
    price_flexible: bool = False,
    include_out_of_stock: bool = False,
) -> Dict[str, Any]:
    """
    Enhanced product search with:
    - Description + name keyword search
    - Color synonym expansion
    - Occasion-based description keyword search
    - Material variant filtering
    - Flexible price range support
    - Zero-result fallback with progressive constraint relaxation
    - match_reasons for each result (grounding)

    SECURITY: store_id always from server context. All strings sanitized.
    Returns a dict with 'results', 'count', 'zero_results', 'relaxed_filters', 'suggestion'.
    """
    def _run_query(
        cat: Optional[str],
        max_p: Optional[float],
        min_p: Optional[float],
        col: Optional[str],
        sz: Optional[str],
        kw: Optional[str],
        occ: Optional[str],
        mat: Optional[str],
    ) -> Tuple[List, bool]:
        """Execute the query with given parameters. Returns (products, used_flexible_price)."""
        try:
            stmt = (
                select(Product)
                .options(
                    joinedload(Product.category),
                    joinedload(Product.images),
                    joinedload(Product.variants),
                )
                .where(
                    Product.store_id == store_id,
                    Product.status == ProductStatus.ACTIVE,
                )
            )
            if not include_out_of_stock:
                stmt = stmt.where(Product.stock_quantity > 0)

            # Category filter — support explicit Category rows AND fallback inferred keyword matching
            # when products have category_id IS NULL (zero categories in store).
            if cat:
                safe_cat = cat.strip().lower()[:100]
                inferred_cat = infer_category_from_text(safe_cat)
                cat_terms = {safe_cat}
                if inferred_cat:
                    for canon, kws in _INFERRED_CATEGORY_RULES:
                        if canon.lower() == inferred_cat.lower():
                            cat_terms.update(kws)
                kw_or = [Product.name.ilike(f"%{t}%") for t in cat_terms]
                cat_name_match = select(Category.id).where(
                    Category.store_id == store_id,
                    Category.name.ilike(f"%{safe_cat}%"),
                )
                stmt = stmt.where(
                    or_(
                        Product.category_id.in_(cat_name_match),
                        *kw_or,
                    )
                )

            # Price filters
            used_flex = False
            if max_p is not None:
                effective_max = max_p * 1.15 if price_flexible else max_p
                if price_flexible:
                    used_flex = True
                try:
                    stmt = stmt.where(Product.price <= Decimal(str(effective_max)))
                except Exception:
                    pass
            if min_p is not None:
                try:
                    stmt = stmt.where(Product.price >= Decimal(str(min_p)))
                except Exception:
                    pass

            # Keyword: search name AND description
            if kw:
                safe_kw = kw.strip().lower()[:100]
                stmt = stmt.where(
                    or_(
                        Product.name.ilike(f"%{safe_kw}%"),
                        Product.description.ilike(f"%{safe_kw}%"),
                    )
                )

            # Occasion: search description for occasion-related keywords
            if occ:
                occ_keywords = _occasion_to_keywords(occ)
                occ_conditions = [Product.description.ilike(f"%{kw}%") for kw in occ_keywords]
                occ_conditions += [Product.name.ilike(f"%{kw}%") for kw in occ_keywords]
                if occ_conditions:
                    stmt = stmt.where(or_(*occ_conditions))

            # Color filter with synonym expansion
            if col:
                color_terms = _expand_color_synonyms(col.strip().lower()[:100])
                color_conditions = [
                    ProductVariant.variant_value.ilike(f"%{term}%") for term in color_terms
                ]
                color_sub = select(ProductVariant.product_id).distinct().where(
                    ProductVariant.variant_type == VariantType.COLOR,
                    or_(*color_conditions),
                )
                stmt = stmt.where(Product.id.in_(color_sub))

            # Size filter
            if sz:
                safe_sz = sz.strip().lower()[:100]
                size_sub = select(ProductVariant.product_id).distinct().where(
                    ProductVariant.variant_type == VariantType.SIZE,
                    ProductVariant.variant_value.ilike(f"%{safe_sz}%"),
                )
                stmt = stmt.where(Product.id.in_(size_sub))

            # Material filter
            if mat:
                safe_mat = mat.strip().lower()[:100]
                mat_sub = select(ProductVariant.product_id).distinct().where(
                    ProductVariant.variant_type == VariantType.MATERIAL,
                    ProductVariant.variant_value.ilike(f"%{safe_mat}%"),
                )
                stmt = stmt.where(Product.id.in_(mat_sub))

            products = db.scalars(stmt).unique().all()
            return list(products), used_flex

        except Exception as e:
            logger.error(f"[search_products._run_query] Error: {e}")
            return [], False

    # ── Primary search ────────────────────────────────────────────────────
    products, used_flex = _run_query(
        category_name, max_price, min_price, color, size, keyword, occasion, material
    )

    relaxed_filters: Dict[str, str] = {}
    suggestion: Optional[str] = None

    # ── Zero-result fallback: progressive relaxation ──────────────────────
    if not products:
        # Step 1: Remove color constraint
        if color:
            products, _ = _run_query(
                category_name, max_price, min_price, None, size, keyword, occasion, material
            )
            if products:
                relaxed_filters["removed"] = "color"
                suggestion = (
                    f"No '{color}' variants found. Showing other available colors."
                )

        # Step 2: Extend price range by 15%
        if not products and max_price and not price_flexible:
            products, _ = _run_query(
                category_name, max_price * 1.15, min_price, color, size, keyword, occasion, material
            )
            if products:
                relaxed_filters["price_range"] = "slightly extended (+15%)"
                suggestion = (
                    f"No exact matches under Rs {max_price:.0f}. "
                    f"Showing nearest alternatives slightly above budget."
                )

        # Step 3: Remove size constraint
        if not products and size:
            products, _ = _run_query(
                category_name, max_price, min_price, color, None, keyword, occasion, material
            )
            if products:
                relaxed_filters["removed_size"] = size
                suggestion = f"Size '{size}' not found. Showing products with other sizes."

        # Step 4: Keyword in name only (remove description search)
        if not products and keyword:
            products, _ = _run_query(
                category_name, max_price, min_price, color, size, None, occasion, material
            )

    # ── Build result dicts with match_reasons ─────────────────────────────
    result = []
    for p in products[:12]:
        first_image = p.images[0].image_url if p.images else None

        # Collect available colors, sizes, materials from variants
        available_colors = []
        available_sizes = []
        available_materials = []
        for v in p.variants:
            vt = v.variant_type.value if hasattr(v.variant_type, "value") else str(v.variant_type)
            if vt == "color" and v.stock_quantity > 0:
                available_colors.append(v.variant_value)
            elif vt == "size" and v.stock_quantity > 0:
                available_sizes.append(v.variant_value)
            elif vt == "material":
                available_materials.append(v.variant_value)

        # Match reasons — grounded in verified data only
        match_reasons = []
        if category_name and p.category and category_name.lower() in p.category.name.lower():
            match_reasons.append(f"Category: {p.category.name}")
        if keyword and (keyword.lower() in p.name.lower()):
            match_reasons.append(f"Name matches '{keyword}'")
        elif keyword and p.description and keyword.lower() in p.description.lower():
            match_reasons.append(f"Description mentions '{keyword}'")
        if color and available_colors:
            matched_colors = [c for c in available_colors if color.lower() in c.lower()]
            if matched_colors:
                match_reasons.append(f"Available in {matched_colors[0]}")
        if size and size in available_sizes:
            match_reasons.append(f"Size {size} available")
        if material and available_materials:
            matched_mats = [m for m in available_materials if material.lower() in m.lower()]
            if matched_mats:
                match_reasons.append(f"Material: {matched_mats[0]}")
        if max_price and float(p.price) <= max_price:
            match_reasons.append(f"Price Rs {float(p.price):.0f} within budget")
        if occasion:
            match_reasons.append(f"May suit {occasion} (from description)")

        variants_summary = [
            {
                "id": str(v.id),
                "type": v.variant_type.value if hasattr(v.variant_type, "value") else str(v.variant_type),
                "value": v.variant_value,
                "extra_price": float(v.extra_price),
                "stock": v.stock_quantity,
            }
            for v in p.variants
        ]

        cat_name = effective_product_category(p)
        result.append({
            "id": str(p.id),
            "name": p.name,
            "price": float(p.price),
            "stock_quantity": p.stock_quantity,
            "category_name": cat_name,
            "category": cat_name,
            "image_url": first_image,
            "description": (p.description or "")[:200],
            "variants": variants_summary,
            "available_colors": available_colors,
            "available_sizes": available_sizes,
            "available_materials": available_materials,
            "match_reasons": match_reasons,
        })

    return {
        "results": result,
        "count": len(result),
        "zero_results": len(result) == 0,
        "relaxed_filters": relaxed_filters,
        "suggestion": suggestion,
    }


def get_product(
    store_id: UUID,
    db: Session,
    product_id: str,
) -> Optional[Dict[str, Any]]:
    """Returns full product details for a specific product UUID.
    store_id enforced — cannot return another store's product."""
    try:
        pid = UUID(str(product_id))
    except (ValueError, AttributeError):
        logger.warning(f"[assistant_tools.get_product] Invalid UUID: {product_id}")
        return None

    try:
        stmt = (
            select(Product)
            .options(
                joinedload(Product.category),
                joinedload(Product.images),
                joinedload(Product.variants),
            )
            .where(
                Product.id == pid,
                Product.store_id == store_id,
                Product.status == ProductStatus.ACTIVE,
            )
        )
        p = db.scalar(stmt)
        if not p:
            return None

        return {
            "id": str(p.id),
            "name": p.name,
            "description": p.description or "",
            "price": float(p.price),
            "stock_quantity": p.stock_quantity,
            "category_name": p.category.name if p.category else None,
            "images": [
                {"id": str(i.id), "image_url": i.image_url, "display_order": i.display_order}
                for i in p.images
            ],
            "variants": [
                {
                    "id": str(v.id),
                    "variant_type": v.variant_type.value if hasattr(v.variant_type, "value") else str(v.variant_type),
                    "variant_value": v.variant_value,
                    "extra_price": float(v.extra_price),
                    "stock_qty": v.stock_quantity,
                }
                for v in p.variants
            ],
        }
    except Exception as e:
        logger.error(f"[assistant_tools.get_product] Error: {e}")
        return None


def get_product_variants(
    store_id: UUID,
    db: Session,
    product_id: str,
) -> Dict[str, Any]:
    """
    Returns all variants for a product grouped by type, with per-variant stock.
    Useful for 'what sizes are available?' or 'do you have this in XL?'
    store_id enforced.
    """
    product_detail = get_product(store_id, db, product_id)
    if not product_detail:
        return {"error": "Product not found in this store.", "variants_by_type": {}}

    variants_by_type: Dict[str, List[Dict[str, Any]]] = {}
    for v in product_detail.get("variants", []):
        vtype = v["variant_type"]
        if vtype not in variants_by_type:
            variants_by_type[vtype] = []
        variants_by_type[vtype].append({
            "id": v["id"],
            "value": v["variant_value"],
            "extra_price": v["extra_price"],
            "stock": v["stock_qty"],
            "in_stock": v["stock_qty"] > 0,
        })

    return {
        "product_id": product_detail["id"],
        "product_name": product_detail["name"],
        "base_price": product_detail["price"],
        "variants_by_type": variants_by_type,
        "has_variants": bool(variants_by_type),
    }


def check_stock(
    store_id: UUID,
    db: Session,
    product_id: str,
    variant_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Returns stock availability for a product and optional variant.
    store_id enforced — only current store's products."""
    try:
        pid = UUID(str(product_id))
    except (ValueError, AttributeError):
        return {"available": False, "stock": 0, "variant_stock": None, "error": "Invalid product ID"}

    try:
        product = db.scalar(
            select(Product).where(Product.id == pid, Product.store_id == store_id)
        )
        if not product:
            return {"available": False, "stock": 0, "variant_stock": None}

        variant_stock = None
        variant_name = None
        if variant_id:
            try:
                vid = UUID(str(variant_id))
                variant = db.scalar(
                    select(ProductVariant).where(
                        ProductVariant.id == vid,
                        ProductVariant.product_id == product.id,
                    )
                )
                if variant:
                    variant_stock = variant.stock_quantity
                    variant_name = f"{variant.variant_type.value}: {variant.variant_value}"
            except (ValueError, AttributeError):
                pass

        stock = product.stock_quantity
        return {
            "available": stock > 0,
            "stock": stock,
            "variant_stock": variant_stock,
            "variant_name": variant_name,
        }
    except Exception as e:
        logger.error(f"[assistant_tools.check_stock] Error: {e}")
        return {"available": False, "stock": 0, "variant_stock": None}


def compare_products(
    store_id: UUID,
    db: Session,
    product_id_a: str,
    product_id_b: str,
) -> Dict[str, Any]:
    """
    Compares two products side-by-side using verified catalog data.
    Both products must belong to the active store (store_id enforced).
    Returns structured comparison with differences and data gaps documented.
    Never invents quality, durability, or comfort claims.
    """
    prod_a = get_product(store_id, db, product_id_a)
    prod_b = get_product(store_id, db, product_id_b)

    if not prod_a:
        return {"error": f"Product A not found in this store."}
    if not prod_b:
        return {"error": f"Product B not found in this store."}

    def _extract_by_type(variants: List[Dict], vtype: str) -> List[str]:
        return [v["variant_value"] for v in variants if v["variant_type"] == vtype]

    def _in_stock_by_type(variants: List[Dict], vtype: str) -> List[str]:
        return [v["variant_value"] for v in variants if v["variant_type"] == vtype and v["stock_qty"] > 0]

    differences = []
    data_gaps = []

    # Price comparison
    price_a, price_b = prod_a["price"], prod_b["price"]
    if price_a != price_b:
        diff = abs(price_b - price_a)
        cheaper = "A" if price_a < price_b else "B"
        differences.append({
            "dimension": "price",
            "a_value": f"Rs {price_a:.0f}",
            "b_value": f"Rs {price_b:.0f}",
            "note": f"Product {cheaper} is Rs {diff:.0f} cheaper",
        })

    # Color comparison
    colors_a = _in_stock_by_type(prod_a["variants"], "color")
    colors_b = _in_stock_by_type(prod_b["variants"], "color")
    if colors_a != colors_b:
        differences.append({
            "dimension": "available_colors",
            "a_value": colors_a or ["Not specified"],
            "b_value": colors_b or ["Not specified"],
            "note": "Available colors differ",
        })

    # Size comparison
    sizes_a = _in_stock_by_type(prod_a["variants"], "size")
    sizes_b = _in_stock_by_type(prod_b["variants"], "size")
    if sizes_a != sizes_b:
        differences.append({
            "dimension": "available_sizes",
            "a_value": sizes_a or ["Not specified"],
            "b_value": sizes_b or ["Not specified"],
            "note": "Available sizes differ",
        })

    # Material comparison
    mats_a = _extract_by_type(prod_a["variants"], "material")
    mats_b = _extract_by_type(prod_b["variants"], "material")
    if mats_a or mats_b:
        differences.append({
            "dimension": "material",
            "a_value": mats_a or ["Not specified by store"],
            "b_value": mats_b or ["Not specified by store"],
            "note": "Material information" if (mats_a or mats_b) else "Material not specified for either",
        })

    # Stock comparison
    stock_a, stock_b = prod_a["stock_quantity"], prod_b["stock_quantity"]
    differences.append({
        "dimension": "stock",
        "a_value": f"{stock_a} units",
        "b_value": f"{stock_b} units",
        "note": "Stock levels",
    })

    # Document data gaps honestly
    for label, prod in [("Product A", prod_a), ("Product B", prod_b)]:
        if not prod.get("description"):
            data_gaps.append(f"{label}: No description provided by store.")
        mats = _extract_by_type(prod["variants"], "material")
        if not mats:
            data_gaps.append(f"{label}: Material not specified.")

    return {
        "product_a": {
            "id": prod_a["id"],
            "name": prod_a["name"],
            "price": price_a,
            "available_colors": colors_a,
            "available_sizes": sizes_a,
            "materials": mats_a,
            "stock": stock_a,
            "description_snippet": (prod_a.get("description") or "")[:150],
        },
        "product_b": {
            "id": prod_b["id"],
            "name": prod_b["name"],
            "price": price_b,
            "available_colors": colors_b,
            "available_sizes": sizes_b,
            "materials": mats_b,
            "stock": stock_b,
            "description_snippet": (prod_b.get("description") or "")[:150],
        },
        "differences": differences,
        "data_gaps": data_gaps,
    }


def find_alternatives(
    store_id: UUID,
    db: Session,
    reference_product_id: str,
    reason: str = "general",
    max_price: Optional[float] = None,
    exclude_product_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Finds alternative products to a reference product.
    store_id enforced — all alternatives must be from the same store.
    Uses the reference product's category as similarity anchor.
    Never recommends products from other stores.
    """
    ref = get_product(store_id, db, reference_product_id)
    if not ref:
        return {"alternatives": [], "error": "Reference product not found in this store.", "count": 0}

    excluded = set(exclude_product_ids or [])
    excluded.add(reference_product_id)

    # Determine search constraints based on reason
    search_max_price = max_price
    if reason == "cheaper" and not search_max_price:
        search_max_price = float(ref["price"]) * 0.90  # Under 90% of reference price

    # Search in same category
    search_result = search_products(
        store_id=store_id,
        db=db,
        category_name=ref.get("category_name"),
        max_price=search_max_price,
    )

    candidates = [
        p for p in search_result["results"]
        if p["id"] not in excluded
    ]

    # Simple ranking: closest price to reference (for general), or cheapest (for cheaper)
    if reason == "cheaper":
        candidates.sort(key=lambda p: p["price"])
    else:
        ref_price = float(ref["price"])
        candidates.sort(key=lambda p: abs(p["price"] - ref_price))

    return {
        "alternatives": candidates[:5],
        "reference_product_name": ref["name"],
        "reference_price": float(ref["price"]),
        "reason": reason,
        "count": len(candidates),
    }


def add_to_cart_validate(
    store_id: UUID,
    db: Session,
    product_id: str,
    quantity: int = 1,
    variant_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Validates a cart addition request and returns a CartItem-compatible dict.
    Does NOT write to the database.
    Returns None if validation fails; callers should check for None.
    store_id enforced — cannot validate another store's product.
    """
    try:
        pid = UUID(str(product_id))
    except (ValueError, AttributeError):
        logger.warning(f"[assistant_tools.add_to_cart_validate] Invalid product UUID: {product_id}")
        return None

    try:
        quantity = max(1, int(quantity))
    except (ValueError, TypeError):
        quantity = 1

    try:
        stmt = (
            select(Product)
            .options(joinedload(Product.images), joinedload(Product.variants))
            .where(
                Product.id == pid,
                Product.store_id == store_id,
                Product.status == ProductStatus.ACTIVE,
            )
        )
        product = db.scalar(stmt)
        if not product:
            logger.info(f"[assistant_tools.add_to_cart_validate] Product not found: {product_id}")
            return None

        if product.stock_quantity < quantity:
            logger.info(f"[assistant_tools.add_to_cart_validate] Insufficient stock: {product.name}")
            return None

        base_price = float(product.price)
        image_url = product.images[0].image_url if product.images else None
        selected_variant = None
        variant_info = None
        final_price = base_price

        if variant_id:
            try:
                vid = UUID(str(variant_id))
                variant = db.scalar(
                    select(ProductVariant).where(
                        ProductVariant.id == vid,
                        ProductVariant.product_id == product.id,
                    )
                )
                if not variant:
                    logger.info(f"[assistant_tools.add_to_cart_validate] Variant not found: {variant_id}")
                    return None
                if variant.stock_quantity < quantity:
                    logger.info(f"[assistant_tools.add_to_cart_validate] Variant insufficient stock")
                    return None
                selected_variant = variant
                variant_info = (
                    f"{variant.variant_type.value if hasattr(variant.variant_type, 'value') else variant.variant_type}"
                    f": {variant.variant_value}"
                )
                final_price = base_price + float(variant.extra_price)
            except (ValueError, AttributeError):
                logger.warning(f"[assistant_tools.add_to_cart_validate] Invalid variant UUID: {variant_id}")
                return None

        available_variants = [
            {
                "id": str(v.id),
                "variant_type": v.variant_type.value if hasattr(v.variant_type, "value") else str(v.variant_type),
                "variant_value": v.variant_value,
                "extra_price": float(v.extra_price),
            }
            for v in product.variants
        ]

        return {
            "product_id": str(product.id),
            "product_name": product.name,
            "image_url": image_url,
            "base_price": base_price,
            "price": final_price,
            "quantity": quantity,
            "variant_id": str(selected_variant.id) if selected_variant else None,
            "variant_info": variant_info,
            "available_variants": available_variants,
        }

    except Exception as e:
        logger.error(f"[assistant_tools.add_to_cart_validate] Error: {e}")
        return None


def validate_store_discount(
    db: Optional[Session],
    store_id: UUID,
    requested_percent: Any,
    session_id: str = "",
) -> Dict[str, Any]:
    """
    Authoritative server-side discount validation against `store_knowledge.max_discount_percent`.
    Fail-closed: returns allowed=False if DB unavailable or store limit is 0%.
    """
    try:
        req_pct = float(requested_percent or 0.0)
    except (TypeError, ValueError):
        return {
            "allowed": False,
            "applied_percent": 0,
            "max_discount_percent": 0,
            "reason": "Invalid discount percentage.",
        }

    max_limit = 0
    if db is not None:
        try:
            knowledge = knowledge_service.get_or_create_knowledge(db, store_id)
            max_limit = int(getattr(knowledge, "max_discount_percent", 0) or 0)
        except Exception as exc:
            logger.warning(f"[assistant_tools.validate_store_discount] DB error: {exc}")
            max_limit = 0

    if max_limit <= 0:
        return {
            "allowed": False,
            "applied_percent": 0,
            "max_discount_percent": 0,
            "reason": "No discount is permitted for this store (limit is 0%).",
        }
    if req_pct <= 0 or req_pct > max_limit:
        return {
            "allowed": False,
            "applied_percent": 0,
            "max_discount_percent": max_limit,
            "reason": f"Requested {req_pct}% exceeds this store's maximum limit of {max_limit}%.",
        }

    if session_id:
        try:
            voice_order_service.apply_discount(session_id, req_pct)
        except Exception:
            pass

    return {
        "allowed": True,
        "applied_percent": round(req_pct, 2),
        "max_discount_percent": max_limit,
        "reason": f"{round(req_pct, 2)}% discount approved within {max_limit}% store limit.",
    }


def get_store_policy(
    store_id: UUID,
    db: Session,
) -> Dict[str, Any]:
    """Returns the store's configured policies from store_knowledge.
    store_id enforced."""
    try:
        knowledge = knowledge_service.get_or_create_knowledge(db, store_id)
        return {
            "return_policy": knowledge.return_policy or "Standard satisfaction guarantee.",
            "business_description": knowledge.business_description or "",
            "sales_pitch": knowledge.sales_pitch or "",
        }
    except Exception as e:
        logger.error(f"[assistant_tools.get_store_policy] Error: {e}")
        return {
            "return_policy": "Standard satisfaction guarantee.",
            "business_description": "",
            "sales_pitch": "",
        }


def navigate_to(destination: str, store_slug: str) -> Dict[str, Any]:
    """Returns a navigation intent payload for the frontend to act on.
    Pure function — no database access."""
    dest = (destination or "").strip().lower()
    if dest == "checkout":
        return {"action": "go_to_checkout", "url": f"/storefront/{store_slug}/checkout"}
    elif dest == "cart":
        return {"action": "open_cart", "url": f"/storefront/{store_slug}"}
    return {
        "action": "go_home",
        "url": f"/storefront/{store_slug}",
    }


def resolve_named_product_in_message(
    db: Optional[Session],
    store_id: UUID,
    user_message: str,
    catalog_override: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Resolves an explicitly named product in the customer's message against the
    authoritative store catalog (strictly scoped to store_id).
    """
    import re as _re
    msg = (user_message or "").strip().lower()
    if not msg:
        return None

    # Do not lock onto single named product if user explicitly compares or asks for all
    if _re.search(r"\b(?:compare|vs|versus|saari\s+cheezein|sab\s+products|show\s+all|aur\s+watches|aur\s+dikhao|doosri|next)\b", msg):
        return None

    catalog: List[Dict[str, Any]] = []
    if catalog_override is not None:
        catalog = catalog_override
    elif db is not None:
        try:
            stmt = (
                select(Product)
                .options(joinedload(Product.category), joinedload(Product.images))
                .where(Product.store_id == store_id, Product.status == ProductStatus.ACTIVE)
                .limit(100)
            )
            prods = db.scalars(stmt).unique().all()
            for p in prods:
                catalog.append({
                    "id": str(p.id),
                    "name": p.name,
                    "price": float(p.price),
                    "stock_quantity": p.stock_quantity,
                    "category": p.category.name if getattr(p, "category", None) else None,
                    "image_url": p.images[0].image_url if getattr(p, "images", None) else None,
                })
        except Exception as exc:
            logger.warning(f"[resolve_named_product_in_message] DB lookup failed: {exc}")
            return None

    if not catalog:
        return None

    # 1. Exact full product name substring match (longest name wins)
    exact_hits = [
        p for p in catalog
        if p.get("name") and p["name"].strip().lower() in msg
    ]
    if exact_hits:
        exact_hits.sort(key=lambda x: len(x["name"]), reverse=True)
        return exact_hits[0]

    # 2. Distinctive token overlap (requires unique distinguishing tokens, not just category nouns)
    generic_words = {
        "the", "and", "for", "with", "ki", "ka", "ke", "kya", "hai", "hain", "price", "rate",
        "kitne", "kitni", "dikhao", "batao", "watch", "watches", "shirt", "shirts", "suit", "suits",
        "shoes", "bag", "bags", "item", "product", "please", "mujhe", "is", "ye", "yeh", "mein", "stock",
    }
    msg_tokens = set(_re.findall(r"[a-z0-9]+", msg))
    best_prod = None
    best_score = 0
    for p in catalog:
        p_tokens = [t for t in _re.findall(r"[a-z0-9]+", (p.get("name") or "").lower()) if len(t) >= 3]
        if not p_tokens:
            continue
        matched = [t for t in p_tokens if t in msg_tokens]
        distinctive = [t for t in matched if t not in generic_words]
        if distinctive:
            score = len(distinctive) * 10 + len(matched)
            if score > best_score:
                best_score = score
                best_prod = p
    return best_prod


def validate_named_product_response(
    named_product: Optional[Dict[str, Any]],
    catalog: List[Dict[str, Any]],
    raw_reply: str,
    raw_tts_text: str,
    tool_payload: Optional[ToolCallPayload],
    is_english: bool = False,
) -> tuple[str, str, Optional[ToolCallPayload], bool]:
    """
    Validates before speaking that both the spoken reply and highlighted product
    match `named_product`. If mismatched (e.g. LLM answered Blue Watch when customer
    asked for Classic Gold Watch), returns the deterministic DB answer instead.
    Returns `(reply, tts_text, tool_payload, was_corrected)`.
    """
    if not named_product:
        return raw_reply, raw_tts_text, tool_payload, False

    target_id = str(named_product.get("id") or "")
    target_name = str(named_product.get("name") or "").strip()
    target_lower = target_name.lower()
    reply_lower = (raw_reply or "").lower()

    payload_id = str((getattr(tool_payload, "product", None) or {}).get("id") or "") if tool_payload else ""
    highlight_matches = (
        tool_payload is not None
        and tool_payload.action in ("highlight_product", "open_product", "filter_products")
        and payload_id == target_id
    )

    # Out-of-stock guard: if customer named an unavailable item, refuse honestly and suggest in-stock alternative
    stock_qty = int(named_product.get("stock_quantity", 0) or 0)
    if stock_qty <= 0:
        cat_name = named_product.get("category")
        alt = next(
            (
                p for p in catalog
                if str(p.get("id") or "") != target_id
                and int(p.get("stock_quantity", 0) or 0) > 0
                and (not cat_name or str(p.get("category") or "").lower() == str(cat_name).lower())
            ),
            None,
        )
        if not alt:
            alt = next(
                (p for p in catalog if str(p.get("id") or "") != target_id and int(p.get("stock_quantity", 0) or 0) > 0),
                None,
            )
        if is_english:
            oos_reply = (
                f"Sorry sir, {target_name} is currently out of stock. "
                + (
                    f"We do have {alt['name']} available at Rs {int(round(float(alt['price'])))}, would you like to see it?"
                    if alt else "Would you like to check another category?"
                )
            )
            oos_tts = oos_reply
        else:
            from app.services.urdu_script_service import roman_urdu_to_urdu_script
            oos_reply = (
                f"Maazrat sir, {target_name} abhi out of stock hai. "
                + (
                    f"Is ki jagah hamare paas {alt['name']} available hai sirf Rs {int(round(float(alt['price'])))} mein, kya aap yeh check karein ge?"
                    if alt else "Kya aap koi aur collection dekhna chahenge?"
                )
            )
            oos_tts = roman_urdu_to_urdu_script(oos_reply)

        alt_payload = (
            ToolCallPayload(
                action="highlight_product",
                product=alt,
                products=[alt],
                explicit_filter=False,
                message=alt.get("name", ""),
            )
            if alt else None
        )
        return oos_reply, oos_tts, alt_payload, True

    import re as _re
    # Check whether reply explicitly mentions target product name (all core words)
    core_tokens = [t for t in _re.findall(r"[a-z0-9]+", target_lower) if len(t) >= 3]
    reply_mentions_target = target_lower in reply_lower or (
        len(core_tokens) >= 2 and all(t in reply_lower for t in core_tokens[:2])
    )
    # Also ensure reply doesn't name a different catalog product instead
    wrong_prod_mentioned = False
    for other in catalog:
        other_id = str(other.get("id") or "")
        other_name = str(other.get("name") or "").strip().lower()
        if other_id and other_id != target_id and other_name and other_name in reply_lower:
            wrong_prod_mentioned = True
            break

    if highlight_matches and reply_mentions_target and not wrong_prod_mentioned and raw_reply.strip():
        return raw_reply, raw_tts_text, tool_payload, False

    # Override with verified deterministic DB answer for the exact named product
    price_val = int(round(float(named_product.get("price", 0))))
    stock_qty = int(named_product.get("stock_quantity", 0) or 0)
    cat_label = str(named_product.get("category") or "").strip()
    feature_hint = f" {cat_label} collection ki bohot pyaari choice hai," if cat_label else " bohot pyaari choice hai,"
    if is_english:
        det_reply = (
            f"Take a look at {target_name}, a lovely choice at Rs {price_val} with {stock_qty} available in stock. Would you like to know more about it?"
            if stock_qty > 0
            else f"{target_name} is priced at Rs {price_val}, though it is currently out of stock. Shall I show you a similar one?"
        )
        det_tts = det_reply
    else:
        from app.services.urdu_script_service import roman_urdu_to_urdu_script
        det_reply = (
            f"Sir yeh check karein, {target_name}{feature_hint} price bhi munasib hai sirf Rs {price_val} aur {stock_qty} pieces maujood hain. Kaisi lagi aap ko?"
            if stock_qty > 0
            else f"Maazrat sir, {target_name} ki price Rs {price_val} hai lekin abhi yeh out of stock hai. Kya main is jaisi doosri dikhaoon?"
        )
        det_tts = roman_urdu_to_urdu_script(det_reply)

    corrected_payload = ToolCallPayload(
        action="highlight_product",
        product=named_product,
        products=[named_product],
        explicit_filter=False,
        message=target_name,
    )
    return det_reply, det_tts, corrected_payload, True


def show_all_products(store_id: UUID, db: Session, in_stock_only: bool = True) -> Dict[str, Any]:
    """Return active products for this tenant store (excludes out-of-stock by default)."""
    try:
        stmt = (
            select(Product)
            .options(
                joinedload(Product.category),
                joinedload(Product.images),
                joinedload(Product.variants),
            )
            .where(
                Product.store_id == store_id,
                Product.status == ProductStatus.ACTIVE,
            )
        )
        if in_stock_only:
            stmt = stmt.where(Product.stock_quantity > 0)
        stmt = stmt.limit(50)
        products = db.scalars(stmt).unique().all() if db is not None else []
        results = []
        for p in products:
            cat_name = effective_product_category(p)
            results.append({
                "id": str(p.id),
                "name": p.name,
                "price": float(p.price),
                "stock_quantity": p.stock_quantity,
                "category": cat_name,
                "category_name": cat_name,
                "image_url": p.images[0].image_url if getattr(p, "images", None) else None,
            })
        return {"tool": "show_all_products", "products": results, "count": len(results)}
    except Exception as exc:
        logger.error(f"[assistant_tools.show_all_products] Error: {exc}")
        return {"tool": "show_all_products", "products": [], "count": 0}


def book_current_product(
    store_id: UUID,
    db: Optional[Session],
    store_slug: str,
    session_id: str,
    target_product_id: Optional[str],
    language: str = "ur-PK",
) -> Dict[str, Any]:
    """
    Immediate server-validated booking path ('ye book kar do', 'ye wala le loon ga', 'order kar do'):
      1. Resolves target_product_id against store_id in DB.
      2. Checks stock > 0 and validates price authoritatively via add_to_cart_validate.
      3. Initializes voice order collection (name -> mobile -> address) skipping email stall.
    """
    is_english = bool(language and "en" in language.lower())
    if not target_product_id:
        msg = (
            "Please pick or point to a product first so I can add it to your cart."
            if is_english
            else "Sir pehle koi item pasand kar lein ya naam batayein, phir main book kar deta hoon."
        )
        return {"success": False, "reason": "no_selected_product", "reply": msg}

    cart_item = add_to_cart_validate(
        store_id=store_id,
        db=db,
        product_id=str(target_product_id),
        quantity=1,
    )
    if not cart_item:
        # Check if out-of-stock specifically for accurate message
        prod = get_product(store_id=store_id, db=db, product_id=str(target_product_id))
        if prod and int(prod.get("stock_quantity", 0) or 0) <= 0:
            msg = (
                f"Sorry sir, {prod['name']} is currently out of stock. Would you like another in-stock option?"
                if is_english
                else f"Maazrat sir, {prod['name']} abhi out of stock hai. Kya aap is jaisi koi aur available cheez dekhna chahenge?"
            )
            return {"success": False, "reason": "out_of_stock", "reply": msg}
        msg = (
            "Could not add that item to cart. Please pick an available item."
            if is_english
            else "Maazrat sir, yeh item abhi available nahi hai. Koi aur available item batayein."
        )
        return {"success": False, "reason": "unavailable", "reply": msg}

    order_init = voice_order_service.start_collection(
        session_id=session_id,
        store_id=store_id,
        store_slug=store_slug,
        cart_items=[cart_item],
        language=language,
        skip_email=True,
    )
    if order_init.get("already_placed"):
        msg = (
            f"Your order ({order_init.get('order_id')}) is already placed!"
            if is_english
            else f"Sir aap ka order pehle hi place ho chuka hai (ID: {order_init.get('order_id')})."
        )
        return {"success": True, "already_placed": True, "order_id": order_init.get("order_id"), "reply": msg}

    price_val = int(round(float(cart_item.get("price", 0))))
    pname = cart_item.get("product_name", "item")
    reply = (
        f"Great choice sir! I've added {pname} (Rs {price_val}) to your cart. May I have your full name for delivery?"
        if is_english
        else f"Ji bilkul sir! Maine {pname} aap ke cart mein add kar di hai, price Rs {price_val}. Order ke liye apna poora naam bata dein?"
    )
    return {
        "success": True,
        "cart_item": cart_item,
        "order_field": "name",
        "reply": reply,
    }


def normalize_cart_entry(entry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Pure normalization of ONE client-supplied cart snapshot entry.
    Whitelists keys, clamps quantity to 1..99, coerces price to float, and
    rejects entries without a usable product reference. Spoofed privilege
    fields (role/admin/store_id/tenant_id) can never survive this step.
    """
    if not isinstance(entry, dict):
        return None
    product_id = str(entry.get("product_id") or "").strip()
    if not product_id:
        return None
    try:
        quantity = int(entry.get("quantity") or 1)
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, min(99, quantity))
    try:
        price = float(entry.get("price") or 0.0)
    except (TypeError, ValueError):
        price = 0.0
    variant_id = entry.get("variant_id")
    variant_info = entry.get("variant_info")
    return {
        "product_id": product_id,
        "variant_id": str(variant_id).strip() if variant_id else None,
        "quantity": quantity,
        "product_name": str(entry.get("product_name") or "")[:200],
        "price": price,
        "variant_info": str(variant_info)[:200] if variant_info else None,
    }


def verify_cart_items_against_store(
    db: Optional[Session],
    store_id: UUID,
    entries: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Revalidates a normalized cart snapshot against the authoritative catalog:
    product must be ACTIVE in THIS store; variant (if any) must belong to the
    product; unit price is recomputed from product.price + variant.extra_price;
    product name and variant info come from the database — never the client.
    Unverifiable entries are dropped so a spoofed CART: payload can never
    reach an order summary. (Final order submission revalidates again in
    order_service.create_public_order.)
    """
    if db is None:
        # No trusted session available: only shape-normalized entries pass.
        return [e for e in entries if e.get("product_name")]

    verified: List[Dict[str, Any]] = []
    for entry in entries:
        try:
            pid = UUID(entry["product_id"])
        except (KeyError, ValueError):
            continue
        try:
            product = db.scalar(
                select(Product)
                .options(joinedload(Product.variants))
                .where(
                    Product.id == pid,
                    Product.store_id == store_id,
                    Product.status == ProductStatus.ACTIVE,
                )
            )
        except Exception as exc:
            logger.warning(f"[verify_cart_items_against_store] DB unavailable: {exc}")
            return []
        if not product:
            continue

        unit_price = float(product.price)
        variant_info = None
        variant_id = entry.get("variant_id")
        if variant_id:
            variant = next(
                (v for v in product.variants if str(v.id) == str(variant_id)), None
            )
            if variant is None:
                continue
            unit_price += float(variant.extra_price)
            vtype = variant.variant_type.value if hasattr(variant.variant_type, "value") else variant.variant_type
            variant_info = f"{vtype}: {variant.variant_value}"

        verified.append({
            "product_id": str(product.id),
            "variant_id": str(variant_id) if variant_id else None,
            "quantity": entry.get("quantity", 1),
            "product_name": product.name,
            "price": unit_price,
            "variant_info": variant_info,
        })
    return verified


def sanitize_cart_items(
    db: Optional[Session],
    store_id: UUID,
    cart_items: Any,
) -> List[Dict[str, Any]]:
    """Normalize + tenant-verify a client-supplied cart snapshot."""
    if not isinstance(cart_items, list):
        return []
    normalized: List[Dict[str, Any]] = []
    for entry in cart_items[:25]:  # bounded snapshot size
        clean = normalize_cart_entry(entry)
        if clean:
            normalized.append(clean)
    return verify_cart_items_against_store(db, store_id, normalized)


def begin_order_collection(
    store_id: UUID,
    store_slug: str,
    session_id: str,
    cart_items: List[Dict[str, Any]],
    language: str = "ur-PK",
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """Starts/resets the voice order collection machine with an
    authoritative, tenant-verified cart snapshot (client spoofing dropped)."""
    safe_items = sanitize_cart_items(db, store_id, cart_items)
    if cart_items and not safe_items:
        return {
            "started": False,
            "already_placed": False,
            "error": (
                "Your cart could not be verified against this store's current "
                "catalog. Please review your cart and try again."
            ),
        }
    return voice_order_service.start_collection(
        session_id=session_id,
        store_id=store_id,
        store_slug=store_slug,
        cart_items=safe_items,
        language=language,
    )


def collect_order_field(
    session_id: str,
    field_value: str,
    language: str = "ur-PK",
) -> Dict[str, Any]:
    """Records the customer's spoken answer for the current order field."""
    return voice_order_service.record_field(
        session_id=session_id,
        field_value=field_value,
        language=language,
    )


def confirm_order(
    session_id: str,
    db: Session,
    subdomain: str,
) -> Dict[str, Any]:
    """
    Places the order after EXPLICIT voice confirmation.
    SECURITY: voice_order_service.confirm_and_submit() enforces that the
    session must be in AWAITING_EXPLICIT_APPROVAL state — any other state
    raises ValueError, preventing unauthorized submission.
    """
    try:
        order_id = voice_order_service.confirm_and_submit(
            session_id=session_id,
            db=db,
            subdomain=subdomain,
        )
        return {"success": True, "order_id": order_id}
    except Exception as e:
        logger.error(f"[assistant_tools.confirm_order] Error: {e}")
        return {"success": False, "error": str(e)}


def correct_order_field(
    session_id: str,
    field_name: str,
    new_value: str,
    language: str = "ur-PK",
) -> Dict[str, Any]:
    """
    Corrects a specific order field (name, email, phone, address).
    Any correction invalidates the current approval — fresh review required.
    """
    return voice_order_service.correct_field(
        session_id=session_id,
        field_name=field_name,
        new_value=new_value,
        language=language,
    )


def check_order_status(
    db: Session,
    store_slug: str,
    order_reference: str,
    contact: str,
) -> Dict[str, Any]:
    """
    Authorized public order status lookup for the AI Salesman.

    Reuses the existing order_service.track_public_order() (Phase 1.2) which
    enforces: store-scoped lookup, UUID validation, and buyer contact
    verification (email or phone). Possession of an order reference alone is
    NEVER sufficient — the contact must match the order record.

    Returns a safe payload: found flag, status, total, order date and item
    summaries. Never exposes the customer's address or raw contact details.
    """
    from fastapi import HTTPException
    from app.services import order_service

    ref = (order_reference or "").strip()
    buyer_contact = (contact or "").strip()

    if not ref or not buyer_contact:
        return {
            "found": False,
            "detail": (
                "Order reference and the contact used at checkout "
                "(email or phone) are both required to check order status."
            ),
        }

    try:
        tracked = order_service.track_public_order(db, store_slug, ref, buyer_contact)
    except HTTPException as http_err:
        return {
            "found": False,
            "detail": getattr(http_err, "detail", None) or "No matching order found for this store.",
        }
    except Exception as exc:
        logger.error(f"[assistant_tools.check_order_status] Error: {exc}")
        return {
            "found": False,
            "detail": "Order status is temporarily unavailable. Please try again shortly.",
        }

    return {
        "found": True,
        "order_id": str(tracked.order_id),
        "status": tracked.status,
        "total_amount": float(tracked.total_amount),
        "order_date": str(tracked.order_date),
        "item_count": len(tracked.items),
        "items": [
            {
                "product_name": it.product_name,
                "variant_info": it.variant_info,
                "quantity": it.quantity,
                "unit_price": float(it.unit_price),
            }
            for it in tracked.items
        ],
    }


# ── Central Dispatch ───────────────────────────────────────────────────────────

def execute_tool(
    tool_name: str,
    tool_args: Dict[str, Any],
    context: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Single entry point for all tool calls from groq_service.

    SECURITY: store_id from server context, never from tool_args.
    Strips store_id/tenant_id from tool_args before execution.
    Unknown tools are rejected (whitelist enforced).
    """
    # Security: whitelist check
    ALLOWED_TOOLS = {
        "search_products", "show_all_products", "get_product", "get_product_variants",
        "check_stock", "compare_products", "find_alternatives",
        "add_to_cart_validate", "get_store_policy", "apply_discount", "navigate_to",
        "begin_order_collection", "collect_order_field", "confirm_order",
        "correct_order_field", "check_order_status",
    }
    if tool_name not in ALLOWED_TOOLS:
        logger.warning(f"[execute_tool] Rejected unknown tool: {tool_name}")
        return {"tool": tool_name, "error": f"Tool '{tool_name}' is not available."}

    # Security: strip any tenant fields Groq might hallucinate
    for field in ("store_id", "tenant_id", "store_slug", "admin", "role"):
        tool_args.pop(field, None)

    store_id: UUID = context["store_id"]
    db: Session = context["db"]
    store_slug: str = context.get("store_slug", "")
    session_id: str = context.get("session_id", "")
    language: str = context.get("language", "ur-PK")
    user_message: str = str(context.get("user_message", "") or "")
    cart_items: List[Dict[str, Any]] = context.get("cart_items", [])

    logger.info(f"[execute_tool] tool='{tool_name}' args={list(tool_args.keys())}")

    try:
        if tool_name == "show_all_products":
            import re as _re
            locked_cat = context.get("category_lock")
            is_explicit_unlock = bool(_re.search(
                r"\b(?:saari\s+cheezein|sab\s+cheezein|sab\s+products|saare\s+products|show\s+all|all\s+products|sab\s+dikhao|wapas\s+sab|all\s+categories)\b",
                user_message,
                _re.IGNORECASE,
            ))
            if locked_cat and not is_explicit_unlock:
                tool_name = "search_products"
                tool_args = {"category_name": locked_cat}
            else:
                return show_all_products(store_id=store_id, db=db, in_stock_only=True)

        if tool_name == "search_products":
            import re as _re
            if _re.search(r"\b(?:saari\s+cheezein|sab\s+cheezein|sab\s+products|saare\s+products|show\s+all|all\s+products|sab\s+dikhao|wapas\s+sab)\b", user_message, _re.IGNORECASE):
                return show_all_products(store_id=store_id, db=db, in_stock_only=True)

            # Enforce active category lock unless user explicitly asks for another or show-all
            locked_cat = context.get("category_lock")
            effective_category = locked_cat if locked_cat else tool_args.get("category_name")

            result = search_products(
                store_id=store_id,
                db=db,
                category_name=effective_category,
                max_price=tool_args.get("max_price"),
                min_price=tool_args.get("min_price"),
                color=tool_args.get("color"),
                size=tool_args.get("size"),
                keyword=tool_args.get("keyword"),
                occasion=tool_args.get("occasion"),
                material=tool_args.get("material"),
                price_flexible=bool(tool_args.get("price_flexible", False)),
                include_out_of_stock=False,
            )

            # Normalize category key + inferred product-name category when DB category_id is NULL
            raw_results = [
                p for p in (result.get("results") or [])
                if int(p.get("stock_quantity", 0) or 0) > 0
                and (not locked_cat or _category_matches_target(p.get("category_name") or p.get("category"), p.get("name"), str(locked_cat)))
            ]
            result["results"] = raw_results
            result["count"] = len(raw_results)

            results = list(raw_results)
            highlight_prod = results[0] if results else None

            # If caller pre-resolved an exact named product in user_message, prioritize it first
            named_p = context.get("named_product")
            if named_p:
                named_id = str(named_p.get("id") or "")
                matched_in_results = [p for p in results if str(p.get("id") or "") == named_id]
                if matched_in_results:
                    highlight_prod = matched_in_results[0]
                    results = [highlight_prod] + [p for p in results if str(p.get("id") or "") != named_id]
                else:
                    highlight_prod = named_p
                    results = [named_p] + results
                result["results"] = results

            # Follow-up next/other product rotation ("aur dikhao", "aur watches dikhao", "doosri dikhao", "next")
            is_followup_more = bool(_re.search(
                r"\b(?:aur\s+(?:dikhao|batao|bhi|kuch|watches?|shirts?|suits?|items?|options?|products?)|doosri|dusri|koi\s+aur|next|another|other\s+one)\b",
                user_message,
                _re.IGNORECASE,
            ))
            if is_followup_more and len(results) > 1 and session_id and store_slug:
                try:
                    from app.services.conversation_context_service import conversation_context_service
                    ctx = conversation_context_service.get_context(session_id, store_slug)
                    s_req = getattr(ctx, "shopping_requirements", None) if ctx else None
                    shown_ids = set(getattr(s_req, "discussed_product_ids", []) or []) if s_req else set()
                    selected_id = getattr(s_req, "selected_product_id", None) if s_req else None
                    if selected_id:
                        shown_ids.add(selected_id)
                    unseen = [p for p in results if p.get("id") not in shown_ids]
                    if unseen:
                        highlight_prod = unseen[0]
                    elif selected_id:
                        alt = [p for p in results if p.get("id") != selected_id]
                        if alt:
                            highlight_prod = alt[0]
                    if highlight_prod:
                        results = [highlight_prod] + [p for p in results if p.get("id") != highlight_prod.get("id")]
                        result["results"] = results
                except Exception as ctx_exc:
                    logger.warning(f"[execute_tool.search_products] follow-up lookup error: {ctx_exc}")

            result["highlight_product"] = highlight_prod
            result["explicit_filter"] = bool(tool_args.get("explicit_filter", False))
            return {"tool": "search_products", **result}

        elif tool_name == "get_product":
            product = get_product(store_id=store_id, db=db, product_id=tool_args.get("product_id", ""))
            return {"tool": "get_product", "product": product}

        elif tool_name == "get_product_variants":
            variants = get_product_variants(store_id=store_id, db=db, product_id=tool_args.get("product_id", ""))
            return {"tool": "get_product_variants", **variants}

        elif tool_name == "check_stock":
            stock = check_stock(
                store_id=store_id, db=db,
                product_id=tool_args.get("product_id", ""),
                variant_id=tool_args.get("variant_id"),
            )
            return {"tool": "check_stock", **stock}

        elif tool_name == "compare_products":
            comparison = compare_products(
                store_id=store_id, db=db,
                product_id_a=tool_args.get("product_id_a", ""),
                product_id_b=tool_args.get("product_id_b", ""),
            )
            return {"tool": "compare_products", **comparison}

        elif tool_name == "find_alternatives":
            alternatives = find_alternatives(
                store_id=store_id, db=db,
                reference_product_id=tool_args.get("reference_product_id", ""),
                reason=tool_args.get("reason", "general"),
                max_price=tool_args.get("max_price"),
            )
            return {"tool": "find_alternatives", **alternatives}

        elif tool_name == "add_to_cart_validate":
            cart_item = add_to_cart_validate(
                store_id=store_id, db=db,
                product_id=tool_args.get("product_id", ""),
                quantity=tool_args.get("quantity", 1),
                variant_id=tool_args.get("variant_id"),
            )
            return {"tool": "add_to_cart_validate", "cart_item": cart_item, "success": cart_item is not None}

        elif tool_name == "get_store_policy":
            policy = get_store_policy(store_id=store_id, db=db)
            return {"tool": "get_store_policy", **policy}

        elif tool_name == "apply_discount":
            res = validate_store_discount(
                db=db,
                store_id=store_id,
                requested_percent=tool_args.get("requested_percent", 0),
                session_id=session_id,
            )
            return {"tool": "apply_discount", **res}

        elif tool_name == "navigate_to":
            nav = navigate_to(destination=tool_args.get("destination", "home"), store_slug=store_slug)
            return {"tool": "navigate_to", **nav}

        elif tool_name == "begin_order_collection":
            result = begin_order_collection(
                store_id=store_id, store_slug=store_slug, session_id=session_id,
                cart_items=cart_items, language=tool_args.get("language", language),
                db=db,
            )
            return {"tool": "begin_order_collection", **result}

        elif tool_name == "collect_order_field":
            result = collect_order_field(
                session_id=session_id,
                field_value=tool_args.get("field_value", ""),
                language=tool_args.get("language", language),
            )
            return {"tool": "collect_order_field", **result}

        elif tool_name == "confirm_order":
            result = confirm_order(session_id=session_id, db=db, subdomain=store_slug)
            return {"tool": "confirm_order", **result}

        elif tool_name == "correct_order_field":
            result = correct_order_field(
                session_id=session_id,
                field_name=tool_args.get("field_name", ""),
                new_value=tool_args.get("new_value", ""),
                language=tool_args.get("language", language),
            )
            return {"tool": "correct_order_field", **result}

        elif tool_name == "check_order_status":
            status = check_order_status(
                db=db,
                store_slug=store_slug,
                order_reference=tool_args.get("order_reference", ""),
                contact=tool_args.get("contact", ""),
            )
            return {"tool": "check_order_status", **status}

        else:
            return {"tool": tool_name, "error": f"Unknown tool: {tool_name}"}

    except Exception as e:
        logger.error(f"[execute_tool] Unhandled exception in tool '{tool_name}': {e}")
        return {"tool": tool_name, "error": str(e)}


def build_tool_call_payload(
    tool_name: str,
    tool_result: Dict[str, Any],
    store_slug: str,
) -> Optional[ToolCallPayload]:
    """
    Converts raw tool execution results into a typed ToolCallPayload
    for the SalesmanChatResponse.
    """
    try:
        if tool_name == "show_all_products":
            results = tool_result.get("products", [])
            return ToolCallPayload(
                action="show_all_products",
                products=results,
                explicit_filter=False,
                message="Showing all store products",
            )

        if tool_name == "search_products":
            results = tool_result.get("results", [])
            target = tool_result.get("highlight_product") or (results[0] if results else None)
            explicit_filter = bool(tool_result.get("explicit_filter", False))
            suggestion = tool_result.get("suggestion")
            relaxed = tool_result.get("relaxed_filters", {})
            msg = f"Found {len(results)} product(s)"
            if suggestion:
                msg = suggestion
            return ToolCallPayload(
                action="filter_products" if explicit_filter else "highlight_product",
                products=results,
                product=target,
                explicit_filter=explicit_filter,
                filter_params=relaxed if relaxed else None,
                message=msg,
            )

        elif tool_name == "get_product":
            product = tool_result.get("product")
            if product:
                return ToolCallPayload(action="open_product", product=product)
            return None

        elif tool_name == "get_product_variants":
            # Surface as an open_product action with variant data
            product_id = tool_result.get("product_id")
            if product_id and not tool_result.get("error"):
                return ToolCallPayload(
                    action="open_product",
                    product=tool_result,
                    message=f"Variants for {tool_result.get('product_name', '')}",
                )
            return None

        elif tool_name == "compare_products":
            if tool_result.get("error"):
                return None
            # Send both products as a list for the frontend to show side-by-side
            prod_a = tool_result.get("product_a", {})
            prod_b = tool_result.get("product_b", {})
            return ToolCallPayload(
                action="filter_products",
                products=[prod_a, prod_b],
                message=f"Comparing {prod_a.get('name', '')} and {prod_b.get('name', '')}",
            )

        elif tool_name == "find_alternatives":
            alternatives = tool_result.get("alternatives", [])
            if alternatives:
                return ToolCallPayload(
                    action="filter_products",
                    products=alternatives,
                    message=f"Found {len(alternatives)} alternative(s) for {tool_result.get('reference_product_name', '')}",
                )
            return None

        elif tool_name == "add_to_cart_validate":
            cart_item = tool_result.get("cart_item")
            if cart_item:
                return ToolCallPayload(action="add_to_cart", cart_item=cart_item)
            return None

        elif tool_name == "navigate_to":
            nav_action = tool_result.get("action", "")
            if nav_action == "go_to_checkout":
                return ToolCallPayload(action="go_to_checkout", message=tool_result.get("url"))
            return None

        elif tool_name == "get_store_policy":
            return ToolCallPayload(action="get_policy", message=tool_result.get("return_policy"))

        elif tool_name == "begin_order_collection":
            if tool_result.get("already_placed"):
                return ToolCallPayload(
                    action="order_placed",
                    order_id=tool_result.get("order_id"),
                    message="Order already placed.",
                )
            return ToolCallPayload(
                action="collect_order_info",
                order_field="name",
                message=tool_result.get("prompt"),
            )

        elif tool_name == "collect_order_field":
            if tool_result.get("already_placed"):
                return ToolCallPayload(action="order_placed", order_id=tool_result.get("order_id"))
            if tool_result.get("ready_to_submit"):
                return ToolCallPayload(
                    action="confirm_order",
                    order_summary=tool_result.get("order_summary"),
                )
            # ORDER_REVIEW_READY: show full summary in widget
            if tool_result.get("state") == "ORDER_REVIEW_READY":
                return ToolCallPayload(
                    action="collect_order_info",
                    order_field="review",
                    order_summary=tool_result.get("order_summary"),
                    message=tool_result.get("prompt"),
                )
            next_field = tool_result.get("next_field")
            if next_field:
                return ToolCallPayload(
                    action="collect_order_info",
                    order_field=next_field,
                    order_summary=tool_result.get("order_summary"),
                    message=tool_result.get("prompt"),
                )
            return None

        elif tool_name == "correct_order_field":
            # Field corrected — show updated summary and require fresh review
            if tool_result.get("valid"):
                return ToolCallPayload(
                    action="collect_order_info",
                    order_field="review",
                    order_summary=tool_result.get("order_summary"),
                    message=tool_result.get("prompt"),
                )
            return None

        elif tool_name == "confirm_order":
            if tool_result.get("success"):
                return ToolCallPayload(
                    action="order_placed",
                    order_id=tool_result.get("order_id"),
                    message="Order placed successfully!",
                )
            return None

        elif tool_name == "check_order_status":
            if tool_result.get("found"):
                return ToolCallPayload(
                    action="order_status",
                    order_status={
                        k: v for k, v in tool_result.items()
                        if k not in ("tool", "found")
                    },
                    message=(
                        f"Order {tool_result.get('status', '')} — "
                        f"Rs {float(tool_result.get('total_amount', 0)):.0f}"
                    ),
                )
            return ToolCallPayload(
                action="order_status",
                order_status={"found": False, "detail": tool_result.get("detail", "")},
                message=tool_result.get("detail", "Order not found."),
            )

        return None

    except Exception as e:
        logger.error(f"[build_tool_call_payload] Error building payload for {tool_name}: {e}")
        return None
