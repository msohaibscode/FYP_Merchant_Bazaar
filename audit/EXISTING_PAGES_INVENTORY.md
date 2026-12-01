# 📑 EXISTING PAGES & VIEWS INVENTORY

> **Total Discovered Top-Level Route Pages:** 15  
> **Total Embedded Sub-Pages, Drawers & Modal Views:** 9  
> **Total Interactive User Views:** 24  
> **Framework:** Next.js 16 (App Router) + React 19  

---

## 1. Top-Level Page Routes (15 Pages)

| # | Route Path | File Location | Purpose & Primary Role |
|---|---|---|---|
| **P-01** | `/` | `src/app/(main)/page.tsx` | Main Landing Page (Hero, Voice Agents Showcase, Features, How it Works, Pricing, FAQs, CTA, Footer) |
| **P-02** | `/login` | `src/app/(main)/login/page.tsx` | Merchant & Super Admin Login Page |
| **P-03** | `/signup` | `src/app/(main)/signup/page.tsx` | Merchant Registration Page (Creates user and auto-initializes store) |
| **P-04** | `/docs` | `src/app/(main)/docs/page.tsx` | Platform Knowledge Base & Technical Documentation |
| **P-05** | `/admin/dashboard` | `src/app/(main)/admin/dashboard/page.tsx` | Super Admin Platform Governance (Metrics, Store Status toggles, Merchant User listing) |
| **P-06** | `/dashboard` | `src/app/dashboard/page.tsx` | Merchant Overview Dashboard (Revenue, Orders, Products, Quick Actions) |
| **P-07** | `/dashboard/categories` | `src/app/dashboard/categories/page.tsx` | Category Management (Listing, Inline Create, Edit, and Delete) |
| **P-08** | `/dashboard/products` | `src/app/dashboard/products/page.tsx` | Product Catalog Management (Listing, Stock tracking, Category filter, Delete modal) |
| **P-09** | `/dashboard/products/new` | `src/app/dashboard/products/new/page.tsx` | Create Product Form (Pricing, Cloudinary image upload, Variants: Size/Color/Material) |
| **P-10** | `/dashboard/orders` | `src/app/dashboard/orders/page.tsx` | Merchant Order Management (Order breakdown, status filter, fulfillment state transitions) |
| **P-11** | `/dashboard/store/customize` | `src/app/dashboard/store/customize/page.tsx` | Store Branding & Theme Customizer (Logo, Hero Banner, Color Presets, Publish status) |
| **P-12** | `/dashboard/store/knowledge` | `src/app/dashboard/store/knowledge/page.tsx` | AI Salesman Knowledge Base (Store Description, Sales Pitch, Return Policy, PDF/TXT upload) |
| **P-13** | `/storefront/[slug]` | `src/app/storefront/[slug]/page.tsx` | Buyer Public Storefront (Branding, Category filter, Product grid, Quick view, AI voice widget) |
| **P-14** | `/storefront/[slug]/checkout` | `src/app/storefront/[slug]/checkout/page.tsx` | Buyer Checkout Screen (Guest shipping form, Cash on Delivery, Order submission) |
| **P-15** | `/storefront/[slug]/order-confirmed` | `src/app/storefront/[slug]/order-confirmed/page.tsx` | Order Success Screen (Confirmation badge, Order Reference UUID, Continue shopping link) |

---

## 2. Interactive Embedded Sub-Views, Modals & Drawers (9 Views)

| # | Component / View Name | File Location | Host Page / Trigger | Purpose |
|---|---|---|---|---|
| **V-16** | `AuthModal` (Tabbed Login/Register) | `src/components/auth/AuthModal.tsx` | Global Header / Navbar | Quick modal login or signup without page navigation |
| **V-17** | `CartDrawer` (Slide-Over Cart) | `src/components/storefront/CartDrawer.tsx` | Storefront Header (`Cart` button) | Slide-over cart displaying quantities, variant details, totals, and checkout CTA |
| **V-18** | `ProductQuickView` (Detail Modal) | `src/components/storefront/ProductQuickView.tsx` | Storefront Product Cards | Modal inspecting gallery, variants (Size/Color/Material), stock, and Add-to-Cart |
| **V-19** | `SalesmanWidget` (AI Voice Bubble) | `src/components/assistant/SalesmanWidget.tsx` | Storefront Bottom-Right Float | Real-time speech wave, Urdu/English language switch, live subtitles, audio playback |
| **V-20** | `DeleteModal` (Universal Dialog) | `src/components/common/DeleteModal.tsx` | Products & Categories tables | Confirmation modal preventing accidental product/category deletions |
| **V-21** | `AdminSidebar` (Admin Navigation) | `src/components/admin/AdminSidebar.tsx` | `/admin/dashboard` | Tabbed view selector (Overview, Stores Governance, Merchants Users) |
| **V-22** | `AdminHeader` (Admin Action Bar) | `src/components/admin/AdminHeader.tsx` | `/admin/dashboard` | Platform metrics header, Super Admin indicator, Logout trigger |
| **V-23** | `DashboardSidebar` (Merchant Nav) | `src/components/dashboard/Sidebar.tsx` | All `/dashboard/*` pages | Merchant navigation drawer (Overview, Products, Categories, Orders, Branding, AI Salesman) |
| **V-24** | `DashboardHeader` (Merchant Topbar) | `src/components/dashboard/Header.tsx` | All `/dashboard/*` pages | Live store subdomain preview link, seller profile info, Logout trigger |

---

## 3. Route Guard & Protection Mapping (`middleware.ts`)

| Route Group | Access Rule | Unauthenticated Action | Authenticated Action |
|---|---|---|---|
| `/` (Landing) | Public | Render landing page | Render landing page (with Dashboard link in header) |
| `/login`, `/signup` | Guest Only | Render form | Redirect to `/dashboard` (or `/admin/dashboard` if admin) |
| `/dashboard/*` | Merchant (Role: `seller`) | Redirect to `/` | Render merchant dashboard |
| `/admin/dashboard` | Super Admin (Role: `admin`) | Redirect to `/` | Render governance panel |
| `/storefront/[slug]/*` | Public (Buyer) | Render storefront | Render storefront (Guest checkout supported) |

