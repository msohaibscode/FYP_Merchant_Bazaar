"use client";

import React, { useState, useEffect, useRef } from "react";
import { useVoiceSalesman } from "@/hooks/useVoiceSalesman";

interface SalesmanWidgetProps {
  subdomain: string;
  storeName?: string;
  primaryColor?: string;
}

// ── Product Recommendation Card ───────────────────────────────────────────────
// Rendered inside the widget when the AI recommends a specific product.
// Displays verified data from the backend tool_call payload only.
interface RecommendedProduct {
  id: string;
  name: string;
  price: number;
  image_url?: string | null;
  available_colors?: string[];
  available_sizes?: string[];
  match_reasons?: string[];
}

function ProductRecommendationCard({
  product,
  primaryColor,
  onView,
  onAdd,
}: {
  product: RecommendedProduct;
  primaryColor: string;
  onView: () => void;
  onAdd: () => void;
}) {
  return (
    <div style={{
      marginTop: "0.5rem",
      border: `1px solid ${primaryColor}30`,
      borderRadius: "10px",
      overflow: "hidden",
      backgroundColor: "#f9fafb",
    }}>
      {product.image_url && (
        <img
          src={product.image_url}
          alt={product.name}
          style={{ width: "100%", height: "100px", objectFit: "cover" }}
          onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
        />
      )}
      <div style={{ padding: "0.6rem 0.75rem" }}>
        <div style={{ fontSize: "0.82rem", fontWeight: 700, color: "#111827", marginBottom: "2px" }}>
          {product.name}
        </div>
        <div style={{ fontSize: "0.9rem", fontWeight: 800, color: primaryColor, marginBottom: "4px" }}>
          Rs {Number(product.price).toLocaleString()}
        </div>
        {product.match_reasons && product.match_reasons.length > 0 && (
          <div style={{ fontSize: "0.68rem", color: "#6b7280", marginBottom: "6px", lineHeight: 1.4 }}>
            {product.match_reasons[0]}
          </div>
        )}
        <div style={{ display: "flex", gap: "6px" }}>
          <button
            type="button"
            onClick={onView}
            style={{
              flex: 1,
              padding: "5px 0",
              borderRadius: "6px",
              border: `1px solid ${primaryColor}`,
              backgroundColor: "#fff",
              color: primaryColor,
              fontSize: "0.72rem",
              fontWeight: 700,
              cursor: "pointer",
            }}
          >
            👁 View
          </button>
          <button
            type="button"
            onClick={onAdd}
            style={{
              flex: 1,
              padding: "5px 0",
              borderRadius: "6px",
              border: "none",
              backgroundColor: primaryColor,
              color: "#fff",
              fontSize: "0.72rem",
              fontWeight: 700,
              cursor: "pointer",
            }}
          >
            🛒 Add
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Order Collection Overlay ──────────────────────────────────────────────────
// Shown inside widget during voice order collection (name → email → phone → address → review → confirm)
interface OrderStep {
  field: string;
  label: string;
  done: boolean;
}

interface OrderSummaryData {
  customer_name?: string;
  customer_email?: string;
  customer_phone_masked?: string;
  delivery_address?: string;
  line_items?: Array<{
    product_name: string;
    variant_info?: string;
    quantity: number;
    unit_price: number;
    line_total: number;
  }>;
  product_subtotal?: number;
  delivery_charge?: number;
  total_amount?: number;
  delivery_note?: string;
  payment_method?: string;
}

function OrderCollectionOverlay({
  currentField,
  primaryColor,
  orderSummary,
}: {
  currentField: string | null;
  primaryColor: string;
  orderSummary?: OrderSummaryData | null;
}) {
  const steps: OrderStep[] = [
    { field: "name", label: "Name", done: false },
    { field: "email", label: "Email", done: false },
    { field: "phone", label: "Phone", done: false },
    { field: "address", label: "Address", done: false },
    { field: "review", label: "Review", done: false },
    { field: "confirm", label: "Confirm", done: false },
  ];

  const currentIdx = steps.findIndex((s) => s.field === currentField);
  steps.forEach((s, i) => { s.done = i < currentIdx; });

  const isReviewStep = currentField === "review" || currentField === "confirm";

  return (
    <div style={{
      marginTop: "0.5rem",
      backgroundColor: "#f0fdf4",
      border: "1px solid #bbf7d0",
      borderRadius: "10px",
      padding: "0.65rem 0.75rem",
    }}>
      <div style={{ fontSize: "0.72rem", fontWeight: 700, color: "#15803d", marginBottom: "0.5rem" }}>
        📦 Order Collection
      </div>

      {/* Step progress bar */}
      <div style={{ display: "flex", gap: "3px", alignItems: "center", marginBottom: isReviewStep ? "0.6rem" : "0" }}>
        {steps.map((step, i) => (
          <React.Fragment key={step.field}>
            <div style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: "2px",
            }}>
              <div style={{
                width: "18px",
                height: "18px",
                borderRadius: "50%",
                backgroundColor: step.done
                  ? primaryColor
                  : step.field === currentField
                  ? "#fef3c7"
                  : "#e5e7eb",
                border: step.field === currentField ? "2px solid #f59e0b" : "none",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: "0.55rem",
                color: step.done ? "#fff" : "#374151",
                fontWeight: 700,
                flexShrink: 0,
              }}>
                {step.done ? "✓" : i + 1}
              </div>
              <div style={{
                fontSize: "0.55rem",
                color: step.field === currentField ? "#92400e" : "#6b7280",
                fontWeight: step.field === currentField ? 700 : 400,
                whiteSpace: "nowrap",
              }}>
                {step.label}
              </div>
            </div>
            {i < steps.length - 1 && (
              <div style={{
                height: "1px",
                flex: 1,
                backgroundColor: step.done ? primaryColor : "#e5e7eb",
                marginBottom: "14px",
              }} />
            )}
          </React.Fragment>
        ))}
      </div>

      {/* Full order summary — shown at review and confirm steps */}
      {isReviewStep && orderSummary && (
        <div style={{
          backgroundColor: "#ffffff",
          border: "1px solid #d1fae5",
          borderRadius: "8px",
          padding: "0.6rem 0.65rem",
          fontSize: "0.72rem",
          color: "#1f2937",
          marginTop: "0.3rem",
        }}>
          {/* Items */}
          {orderSummary.line_items && orderSummary.line_items.map((item, i) => (
            <div key={i} style={{ display: "flex", justifyContent: "space-between", marginBottom: "2px" }}>
              <span style={{ color: "#374151" }}>
                {item.product_name}
                {item.variant_info ? ` (${item.variant_info})` : ""}
                {" "}×{item.quantity}
              </span>
              <span style={{ fontWeight: 700 }}>Rs {item.line_total.toLocaleString()}</span>
            </div>
          ))}
          <div style={{ borderTop: "1px solid #e5e7eb", marginTop: "4px", paddingTop: "4px" }}>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Subtotal</span>
              <span>Rs {(orderSummary.product_subtotal ?? 0).toLocaleString()}</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Delivery</span>
              <span style={{ color: "#15803d", fontWeight: 600 }}>
                {(orderSummary.delivery_charge ?? 0) === 0 ? "Free" : `Rs ${orderSummary.delivery_charge}`}
              </span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 800, fontSize: "0.78rem", marginTop: "2px" }}>
              <span>Total</span>
              <span style={{ color: primaryColor }}>Rs {(orderSummary.total_amount ?? 0).toLocaleString()}</span>
            </div>
          </div>
          {/* Delivery address */}
          {orderSummary.delivery_address && (
            <div style={{ marginTop: "4px", color: "#6b7280", fontSize: "0.68rem" }}>
              📍 {orderSummary.delivery_address}
            </div>
          )}
          {/* Payment method */}
          <div style={{ marginTop: "2px", color: "#6b7280", fontSize: "0.68rem" }}>
            💵 {orderSummary.payment_method || "Cash on Delivery"}
          </div>
          {/* Explicit confirmation instruction */}
          {currentField === "review" && (
            <div style={{
              marginTop: "6px",
              padding: "4px 6px",
              backgroundColor: "#fef3c7",
              borderRadius: "5px",
              fontSize: "0.68rem",
              color: "#92400e",
              fontWeight: 600,
            }}>
              Say &ldquo;confirm order&rdquo; or &ldquo;haan confirm karo&rdquo; to place order
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Main SalesmanWidget ───────────────────────────────────────────────────────

export default function SalesmanWidget({
  subdomain,
  storeName = "Store",
  primaryColor = "#1a5c38",
}: SalesmanWidgetProps) {
  const [isExpanded, setIsExpanded] = useState(true);

  // ── Voice Navigation State ──────────────────────────────────────────────
  // Tracks the most recent recommended product for the in-widget card.
  const [recommendedProduct, setRecommendedProduct] = useState<RecommendedProduct | null>(null);
  // Tracks current order collection field for the overlay.
  const [orderCollectionField, setOrderCollectionField] = useState<string | null>(null);
  // Tracks the current order summary (shown at review step).
  const [orderSummary, setOrderSummary] = useState<OrderSummaryData | null>(null);
  // Tracks the latest authorized order status lookup result.
  const [orderStatusData, setOrderStatusData] = useState<{
    found: boolean;
    order_id?: string;
    status?: string;
    total_amount?: number;
    detail?: string;
  } | null>(null);

  const {
    isListening,
    isSpeaking,
    isUserSpeaking,
    isSideTalk,
    isWaiting,
    isMuted,
    isTranscribing,
    salesmanName,
    salesmanGender,
    currentText,
    partialTranscript,
    finalTranscript,
    micError,
    sttError,
    salesmanReply,
    lang,
    setLang,
    toggleMic,
    toggleMute,
    stopSpeaking,
    triggerManualWelcome,
  } = useVoiceSalesman(subdomain);

  // ── Listen for action events to update widget-level UI ───────────────────
  // The storefront page handles navigation/cart actions.
  // The widget handles its own UI: recommendation cards + order overlay.
  useEffect(() => {
    const handleAction = (event: Event) => {
      const action = (event as CustomEvent).detail;
      if (!action?.action) return;

      switch (action.action) {
        // Show recommendation card for the first product when AI filters
        case "filter_products": {
          const prods = action.products;
          if (Array.isArray(prods) && prods.length > 0) {
            setRecommendedProduct(prods[0] as RecommendedProduct);
          } else {
            setRecommendedProduct(null);
          }
          setOrderCollectionField(null);
          setOrderStatusData(null);
          break;
        }

        // Show recommendation card for single opened product
        case "open_product": {
          if (action.product?.id) {
            setRecommendedProduct(action.product as RecommendedProduct);
          }
          setOrderCollectionField(null);
          setOrderStatusData(null);
          break;
        }

        // Start/update order collection overlay
        case "collect_order_info": {
          setOrderCollectionField(action.order_field ?? "name");
          // Store summary when available (review step)
          if (action.order_summary) {
            setOrderSummary(action.order_summary as OrderSummaryData);
          }
          setRecommendedProduct(null);
          setOrderStatusData(null);
          break;
        }

        // Order confirmation step — show summary with confirm prompt
        case "confirm_order": {
          setOrderCollectionField("review");
          if (action.order_summary) {
            setOrderSummary(action.order_summary as OrderSummaryData);
          }
          setOrderStatusData(null);
          break;
        }

        // Order placed — clear overlays
        case "order_placed": {
          setOrderCollectionField(null);
          setRecommendedProduct(null);
          setOrderSummary(null);
          setOrderStatusData(null);
          break;
        }

        // Authorized order status lookup result — show a compact status card
        case "order_status": {
          const status = action.order_status;
          setOrderCollectionField(null);
          setRecommendedProduct(null);
          setOrderSummary(null);
          setOrderStatusData({
            found: Boolean(status?.found),
            order_id: status?.order_id,
            status: status?.status,
            total_amount:
              typeof status?.total_amount === "number" ? status.total_amount : undefined,
            detail: status?.detail,
          });
          break;
        }

        // Add to cart — clear recommendation card (item is in cart now)
        case "add_to_cart": {
          setRecommendedProduct(null);
          setOrderStatusData(null);
          break;
        }

        default:
          break;
      }
    };

    window.addEventListener("salesman:action", handleAction);
    return () => window.removeEventListener("salesman:action", handleAction);
  }, []);

  // ── Dispatch actions from widget buttons ──────────────────────────────────
  // These re-dispatch the same event format so StorefrontContent handles them.
  const dispatchAction = (action: object) => {
    window.dispatchEvent(new CustomEvent("salesman:action", { detail: action }));
  };

  return (
    <aside
      aria-label="Autonomous AI Voice Salesman"
      style={{
        position: "fixed",
        bottom: "20px",
        right: "20px",
        zIndex: 9999,
        maxWidth: "360px",
        fontFamily: "var(--font-inter), sans-serif",
      }}
    >
      {isExpanded && (
        <div
          style={{
            background: "#ffffff",
            borderRadius: "18px",
            boxShadow: "0 12px 30px -5px rgba(0,0,0,0.15)",
            border: `2px solid ${primaryColor}25`,
            padding: "1rem",
            marginBottom: "12px",
            boxSizing: "border-box",
          }}
        >
          {/* Header */}
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.5rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <span style={{ fontSize: "1.25rem" }}>{salesmanGender === "female" ? "👩‍💼" : "👨‍💼"}</span>
              <div>
                <div style={{ fontSize: "0.875rem", fontWeight: 700, color: "#111827" }}>
                  {salesmanName} · {storeName} AI Salesman
                </div>
                <div
                  style={{
                    fontSize: "0.7rem",
                    color: isSpeaking
                      ? "#15803d"
                      : isWaiting
                      ? "#ea580c"
                      : isSideTalk
                      ? "#64748b"
                      : isTranscribing
                      ? "#d97706"
                      : isUserSpeaking
                      ? "#9333ea"
                      : isListening
                      ? "#1d4ed8"
                      : "#6b7280",
                    fontWeight: 600,
                  }}
                >
                  {isSpeaking
                    ? "🗣️ Speaking..."
                    : isWaiting
                    ? "⏸️ Paused (Waiting for you)"
                    : isSideTalk
                    ? "👥 Side-talk ignored"
                    : isTranscribing
                    ? "⚙️ Processing speech..."
                    : isUserSpeaking
                    ? "🎤 Customer speaking..."
                    : isListening
                    ? "👂 Listening..."
                    : "🟢 Ready"}
                </div>
              </div>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
              {isSpeaking && (
                <button
                  type="button"
                  onClick={stopSpeaking}
                  style={{
                    background: "#fee2e2",
                    color: "#b91c1c",
                    border: "1px solid #fca5a5",
                    borderRadius: "6px",
                    padding: "2px 7px",
                    fontSize: "0.7rem",
                    fontWeight: 700,
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: "3px",
                  }}
                  title="Stop assistant speaking immediately"
                >
                  🛑 Stop
                </button>
              )}
              <button
                type="button"
                onClick={() => setLang(lang === "ur-PK" ? "en-US" : "ur-PK")}
                style={{
                  background: "#f3f4f6",
                  border: "none",
                  borderRadius: "6px",
                  padding: "3px 6px",
                  fontSize: "0.7rem",
                  cursor: "pointer",
                  fontWeight: 600,
                }}
                title="Toggle Speech Language"
              >
                {lang === "ur-PK" ? "🇵🇰 Urdu" : "🌐 English"}
              </button>
              <button
                type="button"
                onClick={toggleMute}
                style={{
                  background: "#f3f4f6",
                  border: "none",
                  borderRadius: "6px",
                  padding: "4px 8px",
                  fontSize: "0.75rem",
                  cursor: "pointer",
                }}
                title={isMuted ? "Unmute Voice" : "Mute Voice"}
              >
                {isMuted ? "🔇" : "🔊"}
              </button>
              <button
                type="button"
                onClick={() => setIsExpanded(false)}
                style={{
                  background: "transparent",
                  border: "none",
                  color: "#9ca3af",
                  fontSize: "1.1rem",
                  cursor: "pointer",
                }}
                aria-label="Collapse Salesman"
              >
                &times;
              </button>
            </div>
          </div>

          {/* Soundwave Animation while Speaking / Listening */}
          {(isSpeaking || isListening || isTranscribing || isUserSpeaking) && (
            <div style={{ display: "flex", alignItems: "center", gap: "3px", height: "16px", margin: "0.4rem 0" }}>
              {[8, 14, 20, 12, 16, 22, 10, 18, 14, 8].map((h, i) => (
                <div
                  key={i}
                  style={{
                    width: "3px",
                    height: `${h}px`,
                    backgroundColor: isSpeaking
                      ? primaryColor
                      : isTranscribing
                      ? "#f59e0b"
                      : isUserSpeaking
                      ? "#9333ea"
                      : "#2563eb",
                    borderRadius: "2px",
                    opacity: 0.8,
                    animation: "pulse 1s infinite alternate",
                  }}
                />
              ))}
            </div>
          )}

          {/* Salesman Live Words */}
          <div
            onClick={triggerManualWelcome}
            style={{
              fontSize: "0.875rem",
              color: "#1f2937",
              lineHeight: 1.45,
              background: "#f9fafb",
              padding: "0.6rem 0.75rem",
              borderRadius: "10px",
              borderLeft: `3px solid ${primaryColor}`,
              cursor: "pointer",
            }}
            title="Click to hear again"
          >
            &ldquo;{salesmanReply}&rdquo;
          </div>

          {/* Partial (In-Flight) Transcript */}
          {partialTranscript && (
            <div style={{ fontSize: "0.75rem", color: "#2563eb", fontStyle: "italic", marginTop: "0.4rem" }}>
              🎙️ Listening: &ldquo;{partialTranscript}&rdquo;
            </div>
          )}

          {/* Final Customer Transcription */}
          {(finalTranscript || currentText) && !partialTranscript && (
            <div style={{ fontSize: "0.75rem", color: "#4b5563", fontWeight: 500, marginTop: "0.4rem" }}>
              You said: &ldquo;{finalTranscript || currentText}&rdquo;
            </div>
          )}

          {/* ── Product Recommendation Card ─────────────────────────── */}
          {recommendedProduct && !orderCollectionField && (
            <ProductRecommendationCard
              product={recommendedProduct}
              primaryColor={primaryColor}
              onView={() => {
                dispatchAction({ action: "open_product", product: recommendedProduct });
              }}
              onAdd={() => {
                // Build a minimal CartItem from the recommended product
                dispatchAction({
                  action: "add_to_cart",
                  cart_item: {
                    product_id: recommendedProduct.id,
                    product_name: recommendedProduct.name,
                    image_url: recommendedProduct.image_url,
                    price: recommendedProduct.price,
                    base_price: recommendedProduct.price,
                    quantity: 1,
                    variant_id: null,
                    variant_info: null,
                    available_variants: [],
                  },
                });
                setRecommendedProduct(null);
              }}
            />
          )}

          {/* ── Order Status Card ─────────────────────────────────────── */}
          {orderStatusData && (
            <div style={{
              marginTop: "0.5rem",
              backgroundColor: "#eff6ff",
              border: "1px solid #bfdbfe",
              borderRadius: "10px",
              padding: "0.6rem 0.75rem",
              fontSize: "0.72rem",
              color: "#1e3a8a",
            }}>
              <div style={{ fontWeight: 700, marginBottom: "3px" }}>🚚 Order Status</div>
              {orderStatusData.found ? (
                <>
                  <div>
                    Status: <strong>{orderStatusData.status}</strong>
                    {orderStatusData.total_amount != null &&
                      ` · Rs ${orderStatusData.total_amount.toLocaleString()}`}
                  </div>
                  {orderStatusData.order_id && (
                    <div style={{ color: "#6b7280", fontSize: "0.66rem", marginTop: "2px", wordBreak: "break-all" }}>
                      Ref: {orderStatusData.order_id}
                    </div>
                  )}
                </>
              ) : (
                <div>{orderStatusData.detail || "No matching order found for this store."}</div>
              )}
            </div>
          )}

          {/* ── Order Collection Overlay ─────────────────────────────── */}
          {orderCollectionField && (
            <OrderCollectionOverlay
              currentField={orderCollectionField}
              primaryColor={primaryColor}
              orderSummary={orderSummary}
            />
          )}

          {/* Waiting / Paused Notice */}
          {isWaiting && (
            <div
              style={{
                fontSize: "0.72rem",
                color: "#c2410c",
                background: "#fff7ed",
                padding: "5px 9px",
                borderRadius: "6px",
                marginTop: "0.4rem",
                border: "1px solid #fed7aa",
                display: "flex",
                alignItems: "center",
                gap: "6px",
              }}
            >
              <span>⏸️</span>
              <span><strong>Paused:</strong> Salesman is waiting quietly. Speak anytime!</span>
            </div>
          )}

          {/* Side-talk Ignored Notice */}
          {isSideTalk && (
            <div
              style={{
                fontSize: "0.72rem",
                color: "#475569",
                background: "#f1f5f9",
                padding: "4px 8px",
                borderRadius: "6px",
                marginTop: "0.4rem",
                border: "1px solid #cbd5e1",
              }}
            >
              👥 Ignored side conversation. Still listening for you...
            </div>
          )}

          {/* Error Notices */}
          {micError && (
            <div
              style={{
                fontSize: "0.7rem",
                color: "#dc2626",
                background: "#fef2f2",
                padding: "4px 8px",
                borderRadius: "6px",
                marginTop: "0.4rem",
                border: "1px solid #fecaca",
              }}
            >
              ⚠️ {micError}
            </div>
          )}
          {sttError && (
            <div
              style={{
                fontSize: "0.7rem",
                color: "#b45309",
                background: "#fffbeb",
                padding: "4px 8px",
                borderRadius: "6px",
                marginTop: "0.4rem",
                border: "1px solid #fde68a",
              }}
            >
              ⚠️ {sttError}
            </div>
          )}

          {/* Autonomous Status Bar */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              marginTop: "0.6rem",
              fontSize: "0.7rem",
              color: "#9ca3af",
            }}
          >
            <span>⚡ Whisper &amp; Groq LPU</span>
            <button
              type="button"
              onClick={toggleMic}
              style={{
                background: "none",
                border: "none",
                color: primaryColor,
                fontWeight: 600,
                cursor: "pointer",
                fontSize: "0.7rem",
              }}
            >
              {isListening ? "Pause Mic" : "Resume Mic"}
            </button>
          </div>
        </div>
      )}

      {/* Floating Toggle Avatar */}
      {!isExpanded && (
        <button
          type="button"
          onClick={() => setIsExpanded(true)}
          style={{
            background: primaryColor,
            color: "#ffffff",
            border: "none",
            borderRadius: "999px",
            padding: "0.65rem 1.15rem",
            display: "flex",
            alignItems: "center",
            gap: "8px",
            boxShadow: "0 8px 25px rgba(0,0,0,0.2)",
            cursor: "pointer",
            fontWeight: 700,
            fontSize: "0.85rem",
          }}
        >
          <span>👨‍💼</span>
          <span>
            AI Salesman{" "}
            {isSpeaking
              ? "(Speaking...)"
              : isTranscribing
              ? "(Transcribing...)"
              : isUserSpeaking
              ? "(Listening to you...)"
              : isListening
              ? "(Listening...)"
              : ""}
          </span>
        </button>
      )}
    </aside>
  );
}
