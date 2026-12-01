# 🗄️ DATABASE AUDIT — MERCHANT BAZAAR

> **Technology:** PostgreSQL (Neon Serverless Cloud)  
> **ORM:** SQLAlchemy 2.0  
> **Migration Engine:** Alembic  
> **Primary Key Standard:** UUIDv4 on all tables  
> **Status:** Audited (Read-Only)  

---

## 1. Database Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    USERS ||--o| STORES : "owns (1:1)"
    STORES ||--o| STORE_SETTINGS : "configures (1:1)"
    STORES ||--o| STORE_KNOWLEDGE : "trains AI (1:1)"
    STORES ||--o{ CATEGORIES : "has many"
    STORES ||--o{ PRODUCTS : "owns"
    STORES ||--o{ ORDERS : "receives"
    CATEGORIES ||--o{ PRODUCTS : "classifies"
    PRODUCTS ||--o{ PRODUCT_IMAGES : "has many"
    PRODUCTS ||--o{ PRODUCT_VARIANTS : "has variants"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "references (SET NULL)"
    PRODUCT_VARIANTS ||--o{ ORDER_ITEMS : "references (SET NULL)"

    USERS {
        uuid id PK
        string name
        string email UK
        string hashed_password
        boolean is_active
        datetime created_at
    }

    STORES {
        uuid id PK
        uuid seller_id FK,UK
        string name
        string slug UK
        string business_category
        enum status
        datetime created_at
    }

    STORE_SETTINGS {
        uuid id PK
        uuid store_id FK,UK
        string logo_url
        json hero_images
        string hero_heading
        text hero_description
        string primary_color
    }

    STORE_KNOWLEDGE {
        uuid id PK
        uuid store_id FK,UK
        text business_description
        text return_policy
        text sales_pitch
        text raw_content
        datetime updated_at
    }

    CATEGORIES {
        uuid id PK
        uuid store_id FK
        string name
        datetime created_at
    }

    PRODUCTS {
        uuid id PK
        uuid store_id FK
        uuid category_id FK
        string name
        numeric price
        integer stock_quantity
        enum status
        datetime created_at
    }

    PRODUCT_IMAGES {
        uuid id PK
        uuid product_id FK
        string image_url
        integer display_order
    }

    PRODUCT_VARIANTS {
        uuid id PK
        uuid product_id FK
        enum variant_type
        string variant_value
        numeric extra_price
        integer stock_quantity
    }

    ORDERS {
        uuid id PK
        uuid store_id FK
        string customer_name
        string customer_email
        string customer_phone
        text delivery_address
        numeric total_amount
        enum status
        datetime created_at
    }

    ORDER_ITEMS {
        uuid id PK
        uuid order_id FK
        uuid product_id FK
        uuid variant_id FK
        string product_name
        string variant_info
        numeric unit_price
        integer quantity
    }
```

---

## 2. Table Specifications & Foreign Key Relationships

### Table 1: `users`
- **Primary Key:** `id` (UUIDv4)
- **Unique Columns:** `email` (Indexed)
- **Relationships:** One-to-One with `stores`.

### Table 2: `stores`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:** `seller_id` -> `users.id` (`ON DELETE CASCADE`, Unique)
- **Unique Columns:** `slug` (Indexed; determines subdomain e.g. `naumanclothing`)
- **Status Enum:** `draft`, `published`
- **Relationships:** Cascades deletes to settings, categories, products, orders, knowledge.

### Table 3: `store_settings`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:** `store_id` -> `stores.id` (`ON DELETE CASCADE`, Unique)
- **Columns:** `logo_url`, `hero_images` (JSON array of URLs), `hero_heading`, `hero_description`, `promotional_text`, `primary_color`.

### Table 4: `store_knowledge`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:** `store_id` -> `stores.id` (`ON DELETE CASCADE`, Unique)
- **Columns:** `business_description`, `return_policy`, `sales_pitch`, `raw_content` (Text extracted from PDF/TXT documents).

### Table 5: `categories`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:** `store_id` -> `stores.id` (`ON DELETE CASCADE`)
- **Columns:** `name` (String 100), `created_at`.

### Table 6: `products`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:**
  - `store_id` -> `stores.id` (`ON DELETE CASCADE`)
  - `category_id` -> `categories.id` (`ON DELETE SET NULL`)
- **Columns:** `name`, `description`, `price` (Numeric 10,2), `stock_quantity`, `status` (`active`/`inactive`).

### Table 7: `product_images`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:** `product_id` -> `products.id` (`ON DELETE CASCADE`)
- **Columns:** `image_url` (Cloudinary HTTPS URL), `display_order`.

### Table 8: `product_variants`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:** `product_id` -> `products.id` (`ON DELETE CASCADE`)
- **Columns:** `variant_type` (`size`, `color`, `material`), `variant_value` (e.g. `XL`, `Red`), `extra_price`, `stock_quantity`.

### Table 9: `orders`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:** `store_id` -> `stores.id` (`ON DELETE CASCADE`)
- **Columns:** `customer_name`, `customer_email`, `customer_phone`, `delivery_address`, `total_amount`, `status` (`pending`, `confirmed`, `processing`, `delivered`, `cancelled`).

### Table 10: `order_items`
- **Primary Key:** `id` (UUIDv4)
- **Foreign Keys:**
  - `order_id` -> `orders.id` (`ON DELETE CASCADE`)
  - `product_id` -> `products.id` (`ON DELETE SET NULL`)
  - `variant_id` -> `product_variants.id` (`ON DELETE SET NULL`)
- **Historical Snapshot Columns:** `product_name`, `variant_info`, `unit_price`, `quantity`. (Ensures future product price modifications never alter historical order records).

---

## 3. Multi-Tenant Isolation Verification

- **Store Scoping:** Every operational record (category, product, variant, image, order, setting, knowledge) contains an explicit `store_id` foreign key.
- **Tenant Leakage Prevention:** All queries in `product_service`, `category_service`, `order_service`, and `knowledge_service` filter by `WHERE store_id = :store_id`.
- **Unique Subdomains:** The `slug` column on `stores` is unique, indexed, and sanitized, ensuring independent tenant storefront resolution.

