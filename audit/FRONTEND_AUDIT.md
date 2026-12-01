# 🎨 FRONTEND AUDIT — MERCHANT BAZAAR

> **Framework:** Next.js 16.0 (App Router)  
> **Library:** React 19.0 + TypeScript  
> **HTTP Client:** Axios with JWT interceptor & cookie persistence  
> **Status:** Audited (Read-Only)  

---

## 1. Frontend Architecture & Component Tree

```mermaid
flowchart TD
    RootLayout["Root Layout (layout.tsx)"] --> MainLayout["(main) Layout"]
    RootLayout --> DashboardLayout["Dashboard Layout (Sidebar + Header)"]
    RootLayout --> StorefrontLayout["Storefront Dynamic [slug] Layout"]

    MainLayout --> LandingPage["Landing Page (Hero, Features, Pricing, CTA)"]
    MainLayout --> AuthPages["Login / Signup Pages"]
    MainLayout --> DocsPage["Documentation (/docs)"]
    MainLayout --> AdminPage["Super Admin Dashboard"]

    DashboardLayout --> MerchantOverview["Overview (/dashboard)"]
    DashboardLayout --> CategoriesPage["Categories (/dashboard/categories)"]
    DashboardLayout --> ProductsList["Products (/dashboard/products)"]
    DashboardLayout --> ProductNew["New Product (/dashboard/products/new)"]
    DashboardLayout --> OrdersPage["Orders (/dashboard/orders)"]
    DashboardLayout --> StoreCustomize["Store Customize (/dashboard/store/customize)"]
    DashboardLayout --> AISalesmanKnowledge["AI Knowledge Base (/dashboard/store/knowledge)"]

    StorefrontLayout --> PublicStorefront["Storefront Catalog View"]
    StorefrontLayout --> PublicCheckout["Guest Checkout View"]
    StorefrontLayout --> OrderConfirmed["Order Confirmation View"]
    PublicStorefront --> SalesmanWidget["AI Voice Salesman Floating Widget"]
```

---

## 2. Global State Management

1. **`AuthContext.tsx` (`src/context/AuthContext.tsx`):**
   - Manages user session, token in `js-cookie` (`mb_token`), role validation (`seller` vs. `admin`), and login/logout handlers.
   - Status: `COMPLETED`
2. **`AuthModalContext.tsx` (`src/context/AuthModalContext.tsx`):**
   - Controls visibility and mode (`login` vs. `register`) of the global `AuthModal`.
   - Status: `COMPLETED`
3. **`CartContext.tsx` (`src/context/CartContext.tsx`):**
   - Manages client-side cart items with `localStorage` persistence scoped per store slug (`mb_cart_${slug}`).
   - Handles item addition, quantity adjustment, removal, variant price summation, and cart clearance.
   - Status: `COMPLETED`

---

## 3. Detailed Page & UI Audit Matrix

| Route / View | Component File | UI Completeness | Responsive | Status | Findings & Evidence |
|---|---|---|---|---|---|
| **Landing Page** | `src/app/(main)/page.tsx` | 100% | Yes | `COMPLETED` | Includes Hero, Features, Pricing, Admin Governance, Voice Showcase, and Footer. |
| **Login Page** | `src/app/(main)/login/page.tsx` | 100% | Yes | `COMPLETED` | Validates email & password, authenticates against `/api/auth/login`, redirects by role. |
| **Signup Page** | `src/app/(main)/signup/page.tsx` | 100% | Yes | `COMPLETED` | Merchant registration, creates seller account and store profile automatically. |
| **Documentation** | `src/app/(main)/docs/page.tsx` | 100% | Yes | `COMPLETED` | 5 major sections, mobile drawer navigation, responsive layout. |
| **Admin Dashboard** | `src/app/(main)/admin/dashboard/page.tsx` | 95% | Yes | `COMPLETED` | Platform metrics, store suspension/activation toggle, users list. |
| **Merchant Overview** | `src/app/dashboard/page.tsx` | 90% | Yes | `COMPLETED` | Revenue cards, order counts, product quick stats, direct action buttons. |
| **Categories Management** | `src/app/dashboard/categories/page.tsx` | 100% | Yes | `COMPLETED` | List table with product counts, inline create, rename modal, delete modal. |
| **Products List** | `src/app/dashboard/products/page.tsx` | 85% | Yes | `PARTIALLY_COMPLETED` | List, stock indicators, delete modal work. **Missing: Edit Product button/page**. |
| **Create Product** | `src/app/dashboard/products/new/page.tsx` | 100% | Yes | `COMPLETED` | Cloudinary multi-image upload, variant manager (Size, Color, Material), price, stock. |
| **Merchant Orders** | `src/app/dashboard/orders/page.tsx` | 95% | Yes | `COMPLETED` | Filter by status, item price breakdown, fulfillment status dropdown. |
| **Store Customizer** | `src/app/dashboard/store/customize/page.tsx` | 100% | Yes | `COMPLETED` | Logo & banner upload, color picker with 14 presets, live publish status toggle. |
| **AI Knowledge Base** | `src/app/dashboard/store/knowledge/page.tsx` | 100% | Yes | `COMPLETED` | Description, sales pitch, policy text, PDF/TXT document upload with preview. |
| **Buyer Storefront** | `src/app/storefront/[slug]/page.tsx` | 95% | Yes | `COMPLETED` | Store branding, category bar, product cards, QuickView modal, Cart drawer. |
| **Buyer Checkout** | `src/app/storefront/[slug]/checkout/page.tsx` | 100% | Yes | `COMPLETED` | Customer name, email, phone, address, Cash on Delivery, order creation. |
| **Order Confirmation** | `src/app/storefront/[slug]/order-confirmed/page.tsx` | 100% | Yes | `COMPLETED` | Order reference UUID display, continue shopping button. |
| **AI Salesman Widget** | `src/components/assistant/SalesmanWidget.tsx` | 100% | Yes | `COMPLETED` | Soundwave animation, Urdu/English language pill, live transcript bubble, Groq AI. |

---

## 4. UI Inconsistencies & Deficiencies Identified

1. **Missing Edit Product Screen:**
   - In `src/app/dashboard/products/page.tsx`, each product row contains only a "Delete" button.
   - The backend supports `PUT /api/products/{id}`, but there is no Edit button or `/dashboard/products/[id]/edit` page.
2. **Missing Buyer Order Tracking Page:**
   - Buyers can view the order reference UUID upon checkout completion (`order-confirmed`), but there is no public order lookup page (e.g. `/storefront/[slug]/track-order`).
3. **Styling Approach Hybridization:**
   - Certain components utilize Tailwind CSS utility classes, while others (like `storefront/[slug]/page.tsx` and `customize/page.tsx`) utilize extensive inline CSS styles. While fully functional and isolated, migrating to structured CSS modules or Tailwind classes in future refactoring will enhance maintainability.

