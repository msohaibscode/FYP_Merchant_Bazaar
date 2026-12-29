"use client";

import { useEffect, useState } from "react";

/**
 * useSalesmanActions (Module 10 / Module 9 parity)
 * ------------------------------------------------
 * Subscribes to the existing global `salesman:action` events dispatched by
 * `useVoiceSalesman.ts` after each backend tool_call, and exposes them as
 * compact panel overlay state.
 *
 * The animated assistant panel therefore keeps every Module 9 capability
 * (product recommendations, order collection progress + full order summary,
 * and authorized order-status lookups) without modifying any existing file.
 */

export interface ActionProduct {
  id: string;
  name: string;
  price: number;
  image_url?: string | null;
  variant_info?: string | null;
  available_sizes?: string[];
}

export interface ActionOrderSummary {
  customer_name?: string;
  customer_phone_masked?: string;
  delivery_address?: string;
  line_items?: Array<{
    product_name: string;
    variant_info?: string | null;
    quantity: number;
    line_total: number;
  }>;
  product_subtotal?: number;
  delivery_charge?: number;
  total_amount?: number;
  payment_method?: string;
}

export interface ActionOrderStatus {
  found?: boolean;
  order_id?: string;
  status?: string;
  total_amount?: number;
  detail?: string;
}

export interface SalesmanActionState {
  recommendedProduct: ActionProduct | null;
  orderField: string | null;
  orderSummary: ActionOrderSummary | null;
  orderStatus: ActionOrderStatus | null;
}

interface ActionDetail extends SalesmanActionState {
  action?: string;
  product?: ActionProduct;
  products?: ActionProduct[];
  order_field?: string;
  order_summary?: ActionOrderSummary;
  order_status?: ActionOrderStatus;
}

export function useSalesmanActions(subdomain: string): SalesmanActionState {
  const [state, setState] = useState<SalesmanActionState>({
    recommendedProduct: null,
    orderField: null,
    orderSummary: null,
    orderStatus: null,
  });

  useEffect(() => {
    const clear = {
      recommendedProduct: null,
      orderField: null,
      orderSummary: null,
      orderStatus: null,
    };

    // Synchronize across Next.js route transitions / <Activity> cache restores:
    // if order collection was cancelled (go_home) or placed on another route, drop stale card.
    if (typeof window !== "undefined" && subdomain) {
      try {
        const draftRaw = sessionStorage.getItem(`mb_order_draft_${subdomain}`);
        const onCheckout = window.location.pathname.includes("/checkout");
        if (!draftRaw) {
          setState((prev) => (prev.orderField || prev.orderSummary ? { ...prev, orderField: null, orderSummary: null } : prev));
        } else if (onCheckout) {
          const parsed = JSON.parse(draftRaw);
          if (parsed?.order_summary) {
            setState((prev) => ({
              ...prev,
              recommendedProduct: null,
              orderField: parsed.order_field ?? (prev.orderField || "name"),
              orderSummary: parsed.order_summary,
              orderStatus: null,
            }));
          }
        }
      } catch {}
    }

    const handler = (event: Event) => {
      const action = (event as CustomEvent).detail as ActionDetail | undefined;
      if (!action?.action) return;

      switch (action.action) {
        case "filter_products":
        case "highlight_product":
        case "open_product": {
          const product =
            action.product ?? (Array.isArray(action.products) && action.products.length > 0
              ? action.products[0]
              : null);
          setState({ ...clear, recommendedProduct: product ?? null });
          break;
        }
        case "add_to_cart":
        case "go_home":
          setState({ ...clear });
          break;
        case "collect_order_info":
          setState({
            recommendedProduct: null,
            orderField: action.order_field ?? "name",
            orderSummary: action.order_summary ?? null,
            orderStatus: null,
          });
          break;
        case "confirm_order":
          setState({
            recommendedProduct: null,
            orderField: "review",
            orderSummary: action.order_summary ?? null,
            orderStatus: null,
          });
          break;
        case "order_placed":
          setState({ ...clear });
          break;
        case "order_status":
          setState({
            recommendedProduct: null,
            orderField: null,
            orderSummary: null,
            orderStatus: action.order_status ?? { found: false },
          });
          break;
        default:
          break;
      }
    };

    window.addEventListener("salesman:action", handler);
    return () => window.removeEventListener("salesman:action", handler);
  }, [subdomain]);

  return state;
}
