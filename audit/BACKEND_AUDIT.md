# ⚙️ BACKEND AUDIT — MERCHANT BAZAAR

> **Framework:** FastAPI (Python 3.14, Uvicorn)  
> **ORM & DB:** SQLAlchemy 2.0 + Psycopg 3 (PostgreSQL Neon Serverless)  
> **Validation:** Pydantic v2  
> **Security:** Bcrypt (Passlib) + JWT (python-jose)  
> **Status:** Audited (Read-Only)  

---

## 1. Backend Architecture & Flow

The backend follows a strictly decoupled, modular 3-tier architecture:
1. **Routers (`app/routers/`):** Request validation, dependency injection (DB sessions, authentication guards), and HTTP response wrapping.
2. **Services (`app/services/`):** Core business logic, transaction isolation, calculations, third-party integrations (Groq, Cloudinary, Edge-TTS).
3. **Data Models & Schemas (`app/models/`, `app/schemas/`):** Relational schema definitions and Pydantic request/response contracts.

---

## 2. Comprehensive API Endpoints Inventory (32 Endpoints)

### A. Authentication Router (`/api/auth`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/api/auth/register` | None (Public) | Registers new merchant user and initializes store | `COMPLETED` |
| `POST` | `/api/auth/login` | None (Public) | Authenticates seller or admin; returns JWT token | `COMPLETED` |
| `GET` | `/api/auth/me` | Seller | Returns authenticated user profile and store slug | `COMPLETED` |

### B. Stores Router (`/api/stores`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/stores/me` | Seller | Fetches current seller's store profile & settings | `COMPLETED` |
| `PUT` | `/api/stores/me` | Seller | Updates store name, description, category | `COMPLETED` |
| `PUT` | `/api/stores/me/settings` | Seller | Updates logo, hero banner, primary color | `COMPLETED` |
| `POST` | `/api/stores/me/publish` | Seller | Toggles store between draft and published | `COMPLETED` |

### C. Categories Router (`/api/categories`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/categories` | Seller | Lists all categories for the merchant's store | `COMPLETED` |
| `POST` | `/api/categories` | Seller | Creates a new category | `COMPLETED` |
| `PUT` | `/api/categories/{id}` | Seller | Renames an existing category | `COMPLETED` |
| `DELETE` | `/api/categories/{id}` | Seller | Deletes a category (sets products to NULL) | `COMPLETED` |

### D. Products Router (`/api/products`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/products` | Seller | Lists store products with category/status filter | `COMPLETED` |
| `POST` | `/api/products` | Seller | Creates product with images and variants | `COMPLETED` |
| `GET` | `/api/products/{id}` | Seller | Retrieves single product details | `COMPLETED` |
| `PUT` | `/api/products/{id}` | Seller | Updates product details, pricing, variants, stock | `COMPLETED` |
| `DELETE` | `/api/products/{id}` | Seller | Deletes product and cascades images/variants | `COMPLETED` |

### E. Public Storefront Router (`/api/public`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/public/stores/{subdomain}` | None (Public) | Returns published store branding & settings | `COMPLETED` |
| `GET` | `/api/public/stores/{subdomain}/categories` | None (Public) | Returns categories in published store | `COMPLETED` |
| `GET` | `/api/public/stores/{subdomain}/products` | None (Public) | Lists active products for buyers | `COMPLETED` |
| `GET` | `/api/public/stores/{subdomain}/products/{id}` | None (Public) | Single product details with variants & images | `COMPLETED` |
| `POST` | `/api/public/stores/{subdomain}/orders` | None (Public) | Guest checkout with inventory deduction | `COMPLETED` |

### F. Orders Router (`/api/orders`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/orders` | Seller | Lists orders received by the store | `COMPLETED` |
| `GET` | `/api/orders/{id}` | Seller | Retrieves order breakdown with item snapshot | `COMPLETED` |
| `PUT` | `/api/orders/{id}/status` | Seller | Updates order fulfillment status | `COMPLETED` |

### G. Super Admin Router (`/api/admin`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/admin/stats` | Super Admin | Platform governance metrics across all stores | `COMPLETED` |
| `GET` | `/api/admin/stores` | Super Admin | Lists all stores, product counts, and order stats | `COMPLETED` |
| `PUT` | `/api/admin/stores/{id}/status`| Super Admin | Suspends, drafts, or publishes any store | `COMPLETED` |
| `GET` | `/api/admin/users` | Super Admin | Lists all registered accounts and roles | `COMPLETED` |

### H. Media Upload Router (`/api/upload`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/api/upload/image` | None / Seller | Uploads image to Cloudinary and returns CDN URL | `COMPLETED` |

### I. AI Voice Salesman Router (`/api/assistant`)
| Method | Endpoint | Auth Required | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/assistant/knowledge` | Seller | Fetches store AI knowledge base & policies | `COMPLETED` |
| `POST` | `/api/assistant/knowledge` | Seller | Updates sales pitch, description, policies | `COMPLETED` |
| `POST` | `/api/assistant/knowledge/upload-doc`| Seller | Ingests PDF/TXT brand spec & policy documents | `COMPLETED` |
| `GET` | `/api/assistant/public/tts` | None (Public) | Streams real-time Pakistani Urdu audio (MP3) | `COMPLETED` |
| `GET` | `/api/assistant/public/{subdomain}/welcome` | None (Public) | Generates initial spoken welcome greeting | `COMPLETED` |
| `POST` | `/api/assistant/public/{subdomain}/chat` | None (Public) | Real-time Groq LLM conversation with RAG context | `COMPLETED` |

---

## 3. Security, Validation & Error Handling Review

1. **Authentication Dependencies:**
   - `get_current_seller`: Strictly verifies token validity, checks `role == "seller"`, and confirms `user.is_active == True`.
   - `get_current_admin`: Strictly checks `role == "admin"` and ensures email matches `settings.ADMIN_EMAIL`.
2. **Atomic Order Processing:**
   - `create_public_order` in `order_service.py` executes stock validation, variant verification, stock decrement, and order item price snapshotting within a single database transaction (`db.commit()`), preventing race conditions.
3. **Data Isolation:**
   - No route accepts arbitrary `store_id` parameters from sellers; the backend derives `store.id` directly from `current_seller.id`.

