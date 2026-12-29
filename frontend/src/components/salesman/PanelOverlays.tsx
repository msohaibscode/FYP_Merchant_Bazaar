"use client";

import React from "react";
import type {
  ActionOrderStatus,
  ActionOrderSummary,
  ActionProduct,
} from "./useSalesmanActions";

/**
 * PanelOverlays (Module 10 — Module 9 parity inside the animated panel)
 * ---------------------------------------------------------------------
 * Compact overlays rendered beneath the conversation view:
 *   1. Recommended product card (verified backend payload only).
 *   2. Order collection progress + full order summary review.
 *   3. Authorized order-status card.
 * All styling follows the storefront's existing inline-style conventions and
 * uses the store's own primary color.
 */

export function ProductMiniCard({
  product,
  primaryColor,
  onView,
}: {
  product: ActionProduct;
  primaryColor: string;
  onView: () => void;
}) {
  const [imgFailed, setImgFailed] = React.useState(false);
  return (
    <div
      style={{
        marginTop: "0.5rem",
        display: "flex",
        gap: "0.5rem",
        alignItems: "center",
        border: `1px solid ${primaryColor}30`,
        borderRadius: "10px",
        padding: "0.45rem 0.5rem",
        background: "#f9fafb",
      }}
    >
      {product.image_url && !imgFailed ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={product.image_url}
          alt={product.name}
          onError={() => setImgFailed(true)}
          style={{ width: 42, height: 42, borderRadius: "8px", objectFit: "cover" }}
        />
      ) : (
        <div
          style={{
            width: 42, height: 42, borderRadius: "8px", background: primaryColor,
            color: "#fff", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 800,
          }}
        >
          {(product.name || "P").charAt(0).toUpperCase()}
        </div>
      )}
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontSize: "0.74rem", fontWeight: 700, color: "#111827", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {product.name}
        </div>
        <div style={{ fontSize: "0.78rem", fontWeight: 800, color: primaryColor }}>
          {Number.isFinite(Number(product.price)) ? `Rs ${Number(product.price).toLocaleString()}` : "Price on card"}
        </div>
      </div>
      <button
        type="button"
        onClick={onView}
        style={{
          padding: "0.3rem 0.55rem",
          borderRadius: "7px",
          border: `1px solid ${primaryColor}`,
          background: "#fff",
          color: primaryColor,
          fontSize: "0.68rem",
          fontWeight: 700,
          cursor: "pointer",
        }}
      >
        View
      </button>
    </div>
  );
}

const ORDER_STEPS = ["name", "email", "phone", "address", "review", "confirm"];

export function OrderCollectionCard({
  field,
  summary,
  primaryColor,
}: {
  field: string;
  summary: ActionOrderSummary | null;
  primaryColor: string;
}) {
  const currentIdx = ORDER_STEPS.indexOf(field);
  return (
    <div
      style={{
        marginTop: "0.5rem",
        background: "#f0fdf4",
        border: "1px solid #bbf7d0",
        borderRadius: "10px",
        padding: "0.5rem 0.6rem",
        fontSize: "0.7rem",
        color: "#15803d",
      }}
    >
      <div style={{ fontWeight: 700, marginBottom: "0.35rem" }}>
        {field === "review" ? "Sir, apna order ek dafa check kar lein" : "Apki Order Details"}
      </div>
      <div style={{ display: "flex", gap: "3px", marginBottom: summary ? "0.5rem" : 0 }}>
        {ORDER_STEPS.map((step, idx) => (
          <div
            key={step}
            style={{
              flex: 1,
              height: "6px",
              borderRadius: "9999px",
              background: idx < currentIdx ? primaryColor : idx === currentIdx ? "#f59e0b" : "#e5e7eb",
            }}
          />
        ))}
      </div>
      {summary && (
        <div style={{ background: "#fff", border: "1px solid #d1fae5", borderRadius: "8px", padding: "0.45rem 0.5rem", color: "#1f2937" }}>
          {(summary.line_items ?? []).map((item, i) => (
            <div key={i} style={{ display: "flex", justifyContent: "space-between" }}>
              <span>
                {item.product_name}
                {item.variant_info ? ` (${item.variant_info})` : ""} ×{item.quantity}
              </span>
              <span style={{ fontWeight: 700 }}>Rs {item.line_total.toLocaleString()}</span>
            </div>
          ))}
          <div style={{ borderTop: "1px solid #e5e7eb", marginTop: "4px", paddingTop: "4px" }}>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Subtotal</span>
              <span>Rs {(summary.product_subtotal ?? 0).toLocaleString()}</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Delivery</span>
              <span>{(summary.delivery_charge ?? 0) === 0 ? "Free" : `Rs ${summary.delivery_charge}`}</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 800 }}>
              <span>Total</span>
              <span style={{ color: primaryColor }}>Rs {(summary.total_amount ?? 0).toLocaleString()}</span>
            </div>
          </div>
          {summary.delivery_address && (
            <div style={{ marginTop: "4px", color: "#6b7280", fontSize: "0.66rem" }}>
              📍 {summary.delivery_address}
            </div>
          )}
          {field === "review" && (
            <div style={{ marginTop: "6px", background: "#fef3c7", borderRadius: "5px", padding: "4px 6px", color: "#92400e", fontWeight: 600, fontSize: "0.66rem" }}>
              Sir, order confirm kar doon?
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function OrderStatusCard({ status }: { status: ActionOrderStatus }) {
  return (
    <div
      style={{
        marginTop: "0.5rem",
        background: "#eff6ff",
        border: "1px solid #bfdbfe",
        borderRadius: "10px",
        padding: "0.5rem 0.6rem",
        fontSize: "0.7rem",
        color: "#1e3a8a",
      }}
    >
      <div style={{ fontWeight: 700, marginBottom: "2px" }}>🚚 Order Status</div>
      {status.found ? (
        <>
          <div>
            Status: <strong>{status.status}</strong>
            {typeof status.total_amount === "number" && ` · Rs ${status.total_amount.toLocaleString()}`}
          </div>
          {status.order_id && (
            <div style={{ color: "#6b7280", fontSize: "0.64rem", wordBreak: "break-all" }}>
              Ref: {status.order_id}
            </div>
          )}
        </>
      ) : (
        <div>{status.detail || "No matching order found for this store."}</div>
      )}
    </div>
  );
}
