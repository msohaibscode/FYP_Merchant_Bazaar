"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import api from "@/lib/api";

interface OrderItem {
  product_name: string;
  variant_info?: string;
  unit_price: string | number;
  quantity: number;
}

interface TrackingData {
  order_id: string;
  order_date: string;
  status: string;
  total_amount: string | number;
  items: OrderItem[];
}

const STATUS_STEPS = [
  { key: "pending", label: "Order Placed", desc: "Order received by merchant" },
  { key: "confirmed", label: "Confirmed", desc: "Merchant accepted order" },
  { key: "processing", label: "Processing", desc: "Preparing & packing items" },
  { key: "delivered", label: "Delivered", desc: "Delivered via Cash on Delivery" },
];

function TrackOrderContent() {
  const params = useParams();
  const searchParams = useSearchParams();
  const slug = (params?.slug as string) || "";
  const initialOrderId = searchParams.get("orderId") || "";

  const [orderId, setOrderId] = useState(initialOrderId);
  const [contact, setContact] = useState("");
  const [storeName, setStoreName] = useState("");
  const [primaryColor, setPrimaryColor] = useState("#1a5c38");

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [trackingData, setTrackingData] = useState<TrackingData | null>(null);

  useEffect(() => {
    if (!slug) return;
    api.get(`/public/stores/${slug}`)
      .then((res) => {
        setStoreName(res.data.name || "Store");
        if (res.data.settings?.primary_color) {
          setPrimaryColor(res.data.settings.primary_color);
        }
      })
      .catch(() => {});
  }, [slug]);

  const handleTrack = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!orderId.trim()) {
      setErrorMsg("Please enter your Order Reference ID.");
      return;
    }
    if (!contact.trim()) {
      setErrorMsg("Please enter the email address or phone number used at checkout.");
      return;
    }

    setErrorMsg("");
    setLoading(true);
    setTrackingData(null);

    try {
      const res = await api.post(`/public/stores/${slug}/orders/track`, {
        order_id: orderId.trim(),
        contact: contact.trim(),
      });
      setTrackingData(res.data);
    } catch (err: any) {
      setErrorMsg(
        err.response?.data?.detail ||
        "No order found matching the provided reference and contact details. Please check your information and try again."
      );
    } finally {
      setLoading(false);
    }
  };

  const getStatusStepIndex = (status: string) => {
    switch (status.toLowerCase()) {
      case "pending": return 0;
      case "confirmed": return 1;
      case "processing": return 2;
      case "delivered": return 3;
      default: return -1;
    }
  };

  const currentStepIdx = trackingData ? getStatusStepIndex(trackingData.status) : -1;
  const isCancelled = trackingData?.status.toLowerCase() === "cancelled";

  return (
    <div style={{ minHeight: "100vh", backgroundColor: "#f8faf9", fontFamily: "var(--font-geist-sans), sans-serif" }}>
      {/* Header */}
      <header style={{
        backgroundColor: "#ffffff",
        borderBottom: "1px solid #e5e7eb",
        padding: "1rem 2rem",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between"
      }}>
        <Link href={`/storefront/${slug}`} style={{ textDecoration: "none", display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <span style={{ fontSize: "1.2rem", fontWeight: 800, color: "#111827" }}>
            {storeName || "Store"}
          </span>
          <span style={{ color: "#9ca3af" }}>/</span>
          <span style={{ fontSize: "0.95rem", color: "#6b7280" }}>Track Order</span>
        </Link>

        <Link
          href={`/storefront/${slug}`}
          style={{ fontSize: "0.875rem", color: primaryColor, fontWeight: 600, textDecoration: "none" }}
        >
          &larr; Back to Store
        </Link>
      </header>

      {/* Main Container */}
      <main style={{ maxWidth: "800px", margin: "2.5rem auto", padding: "0 1.5rem" }}>
        {/* Title */}
        <div style={{ textAlign: "center", marginBottom: "2rem" }}>
          <h1 style={{ fontSize: "1.85rem", fontWeight: 800, color: "#111827", margin: "0 0 0.5rem 0" }}>
            Track Your Order
          </h1>
          <p style={{ fontSize: "0.95rem", color: "#6b7280", margin: 0 }}>
            Enter your Order Reference ID and contact details to check real-time fulfillment status.
          </p>
        </div>

        {/* Lookup Card */}
        <div style={{
          backgroundColor: "#ffffff",
          borderRadius: "14px",
          border: "1px solid #e5e7eb",
          padding: "1.75rem",
          boxShadow: "0 4px 15px -2px rgba(0, 0, 0, 0.04)",
          marginBottom: "2rem"
        }}>
          <form onSubmit={handleTrack}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem", marginBottom: "1.25rem" }}>
              <div>
                <label style={{ display: "block", fontSize: "0.85rem", fontWeight: 700, color: "#374151", marginBottom: "0.35rem" }}>
                  Order Reference ID *
                </label>
                <input
                  type="text"
                  placeholder="e.g. 86dcbfcf-8685-4dab-b3ac..."
                  value={orderId}
                  onChange={(e) => setOrderId(e.target.value)}
                  required
                  style={{
                    width: "100%",
                    padding: "0.65rem 0.85rem",
                    borderRadius: "8px",
                    border: "1px solid #d1d5db",
                    fontSize: "0.875rem",
                    boxSizing: "border-box"
                  }}
                />
              </div>

              <div>
                <label style={{ display: "block", fontSize: "0.85rem", fontWeight: 700, color: "#374151", marginBottom: "0.35rem" }}>
                  Email or Phone *
                </label>
                <input
                  type="text"
                  placeholder="e.g. buyer@gmail.com or 03001234567"
                  value={contact}
                  onChange={(e) => setContact(e.target.value)}
                  required
                  style={{
                    width: "100%",
                    padding: "0.65rem 0.85rem",
                    borderRadius: "8px",
                    border: "1px solid #d1d5db",
                    fontSize: "0.875rem",
                    boxSizing: "border-box"
                  }}
                />
              </div>
            </div>

            {errorMsg && (
              <div style={{
                backgroundColor: "#fef2f2",
                color: "#991b1b",
                border: "1px solid #fecaca",
                padding: "0.75rem 1rem",
                borderRadius: "8px",
                fontSize: "0.875rem",
                marginBottom: "1.25rem"
              }}>
                {errorMsg}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              style={{
                width: "100%",
                padding: "0.75rem 1.5rem",
                borderRadius: "8px",
                backgroundColor: primaryColor,
                color: "#ffffff",
                border: "none",
                fontWeight: 700,
                fontSize: "0.95rem",
                cursor: loading ? "not-allowed" : "pointer",
                boxShadow: "0 2px 8px rgba(0, 0, 0, 0.1)"
              }}
            >
              {loading ? "Searching Order..." : "🔍 Track Order Status"}
            </button>
          </form>
        </div>

        {/* Tracking Result Card */}
        {trackingData && (
          <div style={{
            backgroundColor: "#ffffff",
            borderRadius: "14px",
            border: "1px solid #e5e7eb",
            padding: "2rem",
            boxShadow: "0 6px 20px -3px rgba(0, 0, 0, 0.05)"
          }}>
            {/* Header info */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "1rem", borderBottom: "1px solid #f3f4f6", paddingBottom: "1.25rem", marginBottom: "1.5rem" }}>
              <div>
                <span style={{ fontSize: "0.75rem", textTransform: "uppercase", fontWeight: 700, color: "#6b7280" }}>
                  Order Reference
                </span>
                <div style={{ fontSize: "1rem", fontWeight: 800, color: "#111827", marginTop: "0.15rem" }}>
                  {trackingData.order_id}
                </div>
                <div style={{ fontSize: "0.8rem", color: "#9ca3af", marginTop: "0.2rem" }}>
                  Placed on {new Date(trackingData.order_date).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" })}
                </div>
              </div>

              <div>
                <span style={{
                  display: "inline-block",
                  padding: "0.35rem 0.85rem",
                  borderRadius: "9999px",
                  fontSize: "0.85rem",
                  fontWeight: 700,
                  textTransform: "uppercase",
                  backgroundColor: isCancelled ? "#fef2f2" : trackingData.status === "delivered" ? "#ecfdf5" : "#eff6ff",
                  color: isCancelled ? "#991b1b" : trackingData.status === "delivered" ? "#065f46" : "#1d4ed8",
                  border: `1px solid ${isCancelled ? "#fecaca" : trackingData.status === "delivered" ? "#a7f3d0" : "#bfdbfe"}`
                }}>
                  {trackingData.status}
                </span>
              </div>
            </div>

            {/* Visual Progress Timeline */}
            {!isCancelled ? (
              <div style={{ marginBottom: "2rem" }}>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", position: "relative" }}>
                  {STATUS_STEPS.map((step, idx) => {
                    const isReached = currentStepIdx >= idx;
                    const isCurrent = currentStepIdx === idx;
                    return (
                      <div key={step.key} style={{ textAlign: "center", position: "relative", zIndex: 1 }}>
                        <div style={{
                          width: "36px",
                          height: "36px",
                          borderRadius: "50%",
                          backgroundColor: isReached ? primaryColor : "#f3f4f6",
                          color: isReached ? "#ffffff" : "#9ca3af",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          fontWeight: 800,
                          fontSize: "0.9rem",
                          margin: "0 auto 0.5rem auto",
                          boxShadow: isCurrent ? `0 0 0 4px ${primaryColor}25` : "none"
                        }}>
                          {isReached ? "✓" : idx + 1}
                        </div>
                        <div style={{ fontSize: "0.8rem", fontWeight: isCurrent ? 800 : 600, color: isReached ? "#111827" : "#9ca3af" }}>
                          {step.label}
                        </div>
                        <div style={{ fontSize: "0.7rem", color: "#9ca3af", marginTop: "0.15rem" }}>
                          {step.desc}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              <div style={{ backgroundColor: "#fef2f2", border: "1px solid #fecaca", padding: "1rem", borderRadius: "10px", marginBottom: "1.5rem", color: "#991b1b" }}>
                <strong>Order Cancelled:</strong> This order has been marked as cancelled by the merchant.
              </div>
            )}

            {/* Ordered Items Breakdown */}
            <div style={{ borderTop: "1px solid #f3f4f6", paddingTop: "1.5rem" }}>
              <h3 style={{ fontSize: "0.95rem", fontWeight: 800, color: "#111827", marginBottom: "0.75rem" }}>
                Order Items ({trackingData.items.length})
              </h3>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                {trackingData.items.map((item, idx) => (
                  <div key={idx} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.6rem 0", borderBottom: "1px dashed #f3f4f6" }}>
                    <div>
                      <div style={{ fontSize: "0.875rem", fontWeight: 700, color: "#111827" }}>
                        {item.product_name}
                      </div>
                      {item.variant_info && (
                        <div style={{ fontSize: "0.75rem", color: "#6b7280" }}>
                          {item.variant_info}
                        </div>
                      )}
                      <div style={{ fontSize: "0.75rem", color: "#9ca3af" }}>
                        Qty: {item.quantity} &times; PKR {Number(item.unit_price).toLocaleString()}
                      </div>
                    </div>
                    <div style={{ fontWeight: 700, fontSize: "0.9rem", color: "#111827" }}>
                      PKR {(Number(item.unit_price) * item.quantity).toLocaleString()}
                    </div>
                  </div>
                ))}
              </div>

              {/* Total Summary */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "1rem", paddingTop: "0.75rem", borderTop: "2px solid #f3f4f6" }}>
                <span style={{ fontSize: "0.95rem", fontWeight: 800, color: "#111827" }}>
                  Total (Cash on Delivery)
                </span>
                <span style={{ fontSize: "1.15rem", fontWeight: 800, color: primaryColor }}>
                  PKR {Number(trackingData.total_amount).toLocaleString()}
                </span>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

export default function TrackOrderPage() {
  return (
    <React.Suspense fallback={
      <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#f8faf9" }}>
        <div style={{ color: "#1a5c38", fontWeight: 600 }}>Loading order tracker...</div>
      </div>
    }>
      <TrackOrderContent />
    </React.Suspense>
  );
}

