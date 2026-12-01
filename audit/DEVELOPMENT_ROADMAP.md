# 🗺️ DEVELOPMENT ROADMAP — MERCHANT BAZAAR

> **Strategy:** Incremental, non-destructive phased rollout  
> **Golden Rule:** Preserve all existing Phase 0 functionality intact. Strictly modular additions (< 150 lines per file).  

---

## 1. Phased Development Roadmap

```mermaid
flowchart TD
    P0["Phase 0: Complete System Audit (COMPLETED)"] --> P1["Phase 1: E-Commerce UI Polish & Stabilization"]
    P1 --> P2["Phase 2: ChatGPT-Style Real-Time Voice Engine"]
    P2 --> P3["Phase 3: Tool Calling & Voice Cart Synchronization"]
    P3 --> P4["Phase 4: Automated Testing & Enterprise Deployment"]
```

---

## 2. Phase Breakdown & Deliverables

### Phase 0: Complete System Audit (CURRENT STATUS: COMPLETED ✅)
- Comprehensive discovery and audit of 15 top-level pages, 9 sub-views, 10 database tables, 32 API endpoints, and AI/Voice architecture.
- Documented in 10 audit reports in `/audit/`.
- Zero modifications to existing code.

---

### Phase 1: Core E-Commerce UI Polish & Feature Stabilization (NEXT ⏳)
- **Goal:** Fill the minor gaps identified in the existing e-commerce dashboard and buyer storefront.
- **Key Tasks:**
  1. **Product Edit Page (`src/app/dashboard/products/[id]/page.tsx`):** Build the frontend edit form connecting to existing `PUT /api/products/{id}`.
  2. **Buyer Order Tracking Page (`src/app/storefront/[slug]/track-order/page.tsx`):** Allow customers to enter their Order UUID and check fulfillment status (`pending`, `confirmed`, `delivered`).
  3. **Storefront Search & Sorting:** Add a search bar on `/storefront/[slug]` to filter products by title or price.
- **Estimated Scope:** 3 new files, ~120 lines each.

---

### Phase 2: ChatGPT Voice-Style Real-Time Voice Engine
- **Goal:** Upgrade voice communication from HTTP request/response to a full-duplex real-time audio stream.
- **Key Tasks:**
  1. **WebSocket Voice Gateway:** Create `backend/app/routers/assistant_ws.py` handling persistent bidirectional audio streaming at `/api/assistant/ws/{subdomain}`.
  2. **Streaming Whisper STT:** Stream incoming customer audio buffers directly to Groq's `whisper-large-v3-turbo` for near-instant transcription.
  3. **Voice Activity Detection (VAD):** Implement client-side energy thresholding and silence endpointing (450ms) to ensure seamless natural conversation turns without cutting off customer sentences.
  4. **Full-Duplex Barge-In:** When the customer speaks, immediately flush server-side audio generation queues.

---

### Phase 3: AI Tool Calling & Voice Cart Synchronization
- **Goal:** Give the AI Salesman the ability to take actions on behalf of the customer.
- **Key Tasks:**
  1. **Groq Function Calling:** Register tools:
     - `add_to_cart(product_id, quantity, variant_id)`
     - `check_stock(product_name)`
     - `filter_catalog(max_price, category_name)`
  2. **Dynamic Recommendation Cards:** When the salesman recommends a product, render an interactive, clickable card in the widget so the customer can tap "View" or "Buy Now".
  3. **Cart Synchronization Bridge:** Broadcast voice cart mutations to `CartContext` in real-time so the buyer sees items appear in their cart while the salesman speaks.

---

### Phase 4: Automated Testing, Security & Production Deployment
- **Goal:** Production readiness, high test coverage, and automated deployment.
- **Key Tasks:**
  1. **Pytest Integration Suite:** 100% test coverage for auth, multi-tenant product isolation, and checkout.
  2. **Playwright E2E Tests:** End-to-end browser tests for merchant registration, catalog setup, and buyer checkout.
  3. **Security Hardening:** Move JWT to `HttpOnly` cookies, activate rate-limiting on public routes.
  4. **Dockerization & CI/CD:** Multi-stage Dockerfiles for Next.js and FastAPI, GitHub Actions automated deployment.

---

## 3. Exact Files to be Added / Modified in Future Phases

| Phase | Action | File Path | Purpose |
|---|---|---|---|
| **Phase 1** | Create | `frontend/src/app/dashboard/products/[id]/page.tsx` | Product Edit Form |
| **Phase 1** | Create | `frontend/src/app/storefront/[slug]/track-order/page.tsx` | Public Order Lookup |
| **Phase 1** | Update | `frontend/src/app/dashboard/products/page.tsx` | Add "Edit" action button |
| **Phase 2** | Create | `backend/app/routers/assistant_ws.py` | Full-Duplex WebSocket Endpoint |
| **Phase 2** | Create | `backend/app/services/vad_service.py` | Voice Activity Detection & Turn Detection |
| **Phase 3** | Create | `backend/app/services/assistant_tools.py` | Groq Tool Calling Definitions |
| **Phase 3** | Create | `frontend/src/components/assistant/ProductRecommendationCard.tsx`| Interactive Spoken Product Card |
| **Phase 4** | Create | `backend/tests/` (all test modules) | Pytest API & Integration Suite |
| **Phase 4** | Create | `frontend/e2e/` (Playwright specs) | Browser End-to-End Test Suite |

