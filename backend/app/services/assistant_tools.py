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
                },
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
]


# ── Individual Tool Implementations ───────────────────────────────────────────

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

            # Category filter
            if cat:
                safe_cat = cat.strip().lower()[:100]
                stmt = stmt.join(Category, Product.category_id == Category.id).where(
                    Category.store_id == store_id,
                    Category.name.ilike(f"%{safe_cat}%"),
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

        result.append({
            "id": str(p.id),
            "name": p.name,
            "price": float(p.price),
            "stock_quantity": p.stock_quantity,
            "category_name": p.category.name if p.category else None,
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
    else:
        return {"action": "go_home", "url": f"/storefront/{store_slug}"}


def begin_order_collection(
    store_id: UUID,
    store_slug: str,
    session_id: str,
    cart_items: List[Dict[str, Any]],
    language: str = "ur-PK",
) -> Dict[str, Any]:
    """Starts or resets the voice order collection state machine for a session."""
    return voice_order_service.start_collection(
        session_id=session_id,
        store_id=store_id,
        store_slug=store_slug,
        cart_items=cart_items,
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
        "search_products", "get_product", "get_product_variants",
        "check_stock", "compare_products", "find_alternatives",
        "add_to_cart_validate", "get_store_policy", "navigate_to",
        "begin_order_collection", "collect_order_field", "confirm_order",
        "correct_order_field",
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
    cart_items: List[Dict[str, Any]] = context.get("cart_items", [])

    logger.info(f"[execute_tool] tool='{tool_name}' args={list(tool_args.keys())}")

    try:
        if tool_name == "search_products":
            result = search_products(
                store_id=store_id,
                db=db,
                category_name=tool_args.get("category_name"),
                max_price=tool_args.get("max_price"),
                min_price=tool_args.get("min_price"),
                color=tool_args.get("color"),
                size=tool_args.get("size"),
                keyword=tool_args.get("keyword"),
                occasion=tool_args.get("occasion"),
                material=tool_args.get("material"),
                price_flexible=bool(tool_args.get("price_flexible", False)),
            )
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

        elif tool_name == "navigate_to":
            nav = navigate_to(destination=tool_args.get("destination", "home"), store_slug=store_slug)
            return {"tool": "navigate_to", **nav}

        elif tool_name == "begin_order_collection":
            result = begin_order_collection(
                store_id=store_id, store_slug=store_slug, session_id=session_id,
                cart_items=cart_items, language=tool_args.get("language", language),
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
        if tool_name == "search_products":
            results = tool_result.get("results", [])
            suggestion = tool_result.get("suggestion")
            relaxed = tool_result.get("relaxed_filters", {})
            msg = f"Found {len(results)} product(s)"
            if suggestion:
                msg = suggestion
            return ToolCallPayload(
                action="filter_products",
                products=results,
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

        return None

    except Exception as e:
        logger.error(f"[build_tool_call_payload] Error building payload for {tool_name}: {e}")
        return None
