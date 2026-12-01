# Phase 1.2 — Public Buyer Order Tracking Test Report

**System:** Merchant Bazaar Multi-Tenant E-Commerce Platform  
**Component:** Public Order Tracking Module  
**Status:** **100% Passed (16 / 16 Tests Passed)**  
**Date:** November 2, 2026  

---

## 1. Executive Summary

Phase 1.2 delivers a zero-friction, secure public order tracking system allowing guest shoppers to look up their order status and delivery timeline using their **Order Reference ID (UUID)** and verification contact (**Email or Phone**) without creating an account or logging in.

Strict multi-tenant security safeguards were incorporated so buyers can only inspect orders placed at that specific store. Anti-enumeration protections ensure that incorrect contacts, invalid IDs, or cross-store queries return identical generic 404 responses, preventing attackers from confirming order existence or scraping buyer information.

---

## 2. Architecture & Implementation Summary

### 2.1 Backend Architecture

- **Pydantic Schemas (`backend/app/schemas/order.py`):**
  - `OrderTrackRequest`: Validates incoming payload (`order_id: str`, `contact: str`).
  - `OrderTrackItemResponse`: Safe item projection (`product_name`, `variant_info`, `unit_price`, `quantity`).
  - `OrderTrackResponse`: Safe tracking summary (`order_id`, `order_date`, `status`, `total_amount`, `items: list[OrderTrackItemResponse]`).

- **Service Layer (`backend/app/services/order_service.py`):**
  - Function: `track_public_order(db, subdomain, order_id_str, contact)`
  - Verifies store is active and published (`Store.status == StoreStatus.PUBLISHED`).
  - Validates UUID syntax with silent 404 fallback against probing.
  - Enforces strict tenant isolation: `Order.store_id == store.id`.
  - Verifies contact identity:
    - Case-insensitive email match (`customer_email.lower().strip() == clean_contact`).
    - Alphanumeric-stripped phone normalization (`clean_order_phone == clean_input_phone`).
  - Omits private customer street addresses and internal payment references.

- **API Endpoint (`backend/app/routers/public.py`):**
  - `POST /api/public/stores/{subdomain}/orders/track`
  - Public route (no JWT required).

### 2.2 Frontend Architecture

- **Order Tracking Page (`frontend/src/app/storefront/[slug]/track-order/page.tsx`):**
  - Brand-responsive design adapting to store theme and `primary_color`.
  - URL query parameter auto-fill support (`?orderId=...`).
  - Visual 4-stage delivery timeline:
    1. *Order Placed* (`pending`)
    2. *Confirmed* (`confirmed`)
    3. *Processing* (`processing`)
    4. *Delivered* (`delivered`)
  - Order cancellation alert badge for `cancelled` status.
  - Complete order item breakdown with variant pills, quantities, unit prices, and grand total.
  - Clean error feedback for non-matching or missing inputs.

- **Order Confirmation Page Integration (`frontend/src/app/storefront/[slug]/order-confirmed/page.tsx`):**
  - Added primary "🔍 Track Order" CTA button pre-filled with the order UUID.

---

## 3. Automated Test Suite Results

A dedicated automated test harness was executed against live PostgreSQL database instances (`naumanclothing` & `nexorabrand` stores):

| Test # | Test Name | Scenario / Criteria | Result | Notes |
|:---|:---|:---|:---:|:---|
| **01** | Track by Valid UUID + Email | Lookup with valid Order UUID & checkout email | **PASS** | HTTP 200 OK, 2 items, total Rs. 4,500.00 |
| **02** | Case-Insensitive Email | Lookup with `BUYER.TRACKER@EXAMPLE.COM` | **PASS** | HTTP 200 OK |
| **03** | Track by Phone (Exact & Stripped) | Lookup with exact `+92 300 1234567` and stripped `923001234567` | **PASS** | HTTP 200 OK on both formats |
| **04** | Privacy & Sensitive Data Leak Check | Ensure delivery street address is never returned in public payload | **PASS** | `delivery_address` omitted |
| **05a** | Status Transition — Confirmed | Verify timeline reflects status change to `confirmed` | **PASS** | State rendered: `confirmed` |
| **05b** | Status Transition — Processing | Verify timeline reflects status change to `processing` | **PASS** | State rendered: `processing` |
| **05c** | Status Transition — Delivered | Verify timeline reflects status change to `delivered` | **PASS** | State rendered: `delivered` |
| **05d** | Status Transition — Cancelled | Verify timeline reflects status change to `cancelled` | **PASS** | State rendered: `cancelled` |
| **06** | Invalid UUID Format Handling | Supply malformed UUID (`not-a-valid-uuid`) | **PASS** | HTTP 404 (Anti-probing) |
| **07** | Non-Existent UUID | Supply non-existent randomly generated UUIDv4 | **PASS** | HTTP 404 |
| **08** | Anti-Enumeration (Wrong Email) | Supply valid UUID but incorrect email | **PASS** | HTTP 404 (Prevents scraping) |
| **09** | Anti-Enumeration (Wrong Phone) | Supply valid UUID but incorrect phone | **PASS** | HTTP 404 (Prevents scraping) |
| **10** | Multi-Tenant Cross-Store Isolation | Attempt to track Store A's order using Store B's subdomain | **PASS** | HTTP 404 (Cross-store boundary enforced) |
| **11** | Non-Existent Storefront | Attempt tracking on non-existent store slug | **PASS** | HTTP 404 |
| **12** | Regression — Public Store Endpoint | `GET /api/public/stores/{slug}` | **PASS** | HTTP 200 OK |
| **13** | Regression — Public Products Catalog | `GET /api/public/stores/{slug}/products` | **PASS** | HTTP 200 OK |

**Total Tests:** 16  
**Passed:** 16  
**Failed:** 0  
**Compilation Check (`npx tsc --noEmit`):** 0 errors.

---

## 4. UI/UX Verification Matrix

1. **Empty State:**
   - Input fields for Order ID and Email/Phone cleanly rendered with placeholder text and tooltips.
2. **Auto-Population:**
   - Navigating from `/order-confirmed?orderId=XYZ` automatically populates the Order Reference ID field.
3. **Timeline Visualization:**
   - Active stages highlighted in store primary color; upcoming stages shown in soft neutral grey.
4. **Item Details:**
   - Product titles, optional variant specs (e.g. `Black / Standard`), quantity indicators, and formatted prices.
5. **Mobile Responsiveness:**
   - Fluid single-column responsive container with readable typography across all breakpoints.

---

## 5. Security & Isolation Compliance

- **No Public Session Leakage:** Endpoint does not expose auth tokens, seller notes, internal IDs, or customer physical addresses.
- **Tenant Isolation:** Queries strictly join on `Order.store_id == store.id`.
- **Anti-Enumeration Uniformity:** Identical 404 error strings returned for missing order, mismatched contact, or wrong store.
- **Data Cleanup:** All ephemeral test records deleted immediately after automated execution.

