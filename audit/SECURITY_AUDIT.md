# 🔒 SECURITY AUDIT — MERCHANT BAZAAR

> **Focus Area:** Multi-Tenant Isolation, Authentication, Authorization, API Security, and Data Protection  
> **Status:** Audited (Read-Only)  

---

## 1. Authentication & Token Management

| Security Control | Implementation Detail | Source File | Status |
|---|---|---|---|
| **Password Hashing** | Bcrypt with automated salt generation | `app/utils/security.py` | `COMPLETED` |
| **Token Algorithm** | JWT (JSON Web Token) with HS256 | `app/utils/security.py` | `COMPLETED` |
| **Token Expiry** | 7 days (10,080 minutes) | `app/config.py` | `COMPLETED` |
| **Client Storage** | `js-cookie` (`mb_token`) with Axios interceptor | `src/lib/api.ts` | `COMPLETED` |
| **Route Middleware** | Next.js Edge Middleware redirecting unauthenticated requests | `src/middleware.ts` | `COMPLETED` |

---

## 2. Multi-Tenant Isolation & Cross-Store Data Access

### A. Principle of Tenant Scoping
In a multi-tenant SaaS platform, the most critical security vulnerability is **Cross-Tenant Data Leakage** (e.g. Seller A seeing or modifying Seller B's orders, products, or AI knowledge).

### B. Audit Evidence:
1. **No User-Supplied Store IDs:**
   - In `backend/app/routers/products.py`, `categories.py`, `orders.py`, `stores.py`, and `assistant.py`, endpoints **never** accept `store_id` as a client-controlled URL parameter or request body field.
   - Instead, the backend derives the store strictly from the authenticated seller:
     ```python
     store = store_service.get_seller_store(db, current_seller.id)
     ```
2. **Strict Query Predicates:**
   - All product mutations verify both `product.id == product_id` AND `product.store_id == store.id`:
     ```python
     # product_service.py
     product = db.scalar(select(Product).where(Product.id == product_id, Product.store_id == store_id))
     if not product:
         raise HTTPException(status_code=404, detail="Product not found in this store")
     ```
3. **AI Knowledge Base Isolation:**
   - AI RAG retrieval queries store knowledge and catalog strictly by the store UUID resolved from the verified storefront subdomain. Seller A's private documents or sales pitches can never leak into Seller B's salesman prompt.

**Verdict on Tenant Isolation:** `SECURE (COMPLETED)`

---

## 3. Role-Based Access Control (RBAC)

1. **Merchant Privileges (`get_current_seller`):**
   - Validates that `payload.get("role") == "seller"`.
   - Checks that the user account is active (`user.is_active == True`). Deactivated merchants are instantly blocked with `403 Forbidden`.
2. **Super Admin Privileges (`get_current_admin`):**
   - Strictly validates `role == "admin"` AND `email == settings.ADMIN_EMAIL`.
   - Prevents privilege escalation from regular merchant tokens.

---

## 4. API Security, File Uploads & Input Validation

1. **CORS Policy (`main.py`):**
   - Restricts API access to `settings.FRONTEND_URL` and `http://localhost:3000`.
2. **File Upload Restrictions (`upload.py` & `assistant.py`):**
   - Image uploads: Restricted to `{"image/jpeg", "image/png", "image/webp", "image/gif", "image/svg+xml"}` with a hard 10MB limit.
   - Document uploads: Restricted to `.pdf` and `.txt`/`.md` with a 10MB size cap.
3. **Input Validation (Pydantic v2):**
   - String length caps on all inputs (e.g. `name` max 100, `email` max 255, `price` numeric precision `(10, 2)`).
   - SQL Injection protection guaranteed by SQLAlchemy parameterized query compilation.

---

## 5. Security Recommendations for Future Phases

1. **HTTP-Only Cookies:**
   - Migrate JWT storage from client-accessible cookies (`js-cookie`) to `HttpOnly`, `SameSite=Lax`, `Secure` cookies to fully mitigate Cross-Site Scripting (XSS) token theft risks.
2. **API Rate Limiting Enforcement:**
   - Activate the built-in `rate_limiter.py` middleware on public checkout and AI assistant endpoints to prevent automated scraping or denial-of-service attempts.

