"use client";

import React, { useState } from "react";
import { useCart } from "@/context/CartContext";

interface Variant {
  id: string;
  variant_type: string;
  variant_value: string;
  extra_price: string | number;
  stock_qty: number;
}

interface ProductImage {
  id: string;
  image_url: string;
}

interface Product {
  id: string;
  name: string;
  description?: string;
  price: string | number;
  stock_quantity: number;
  images: ProductImage[];
  variants: Variant[];
}

interface ProductQuickViewProps {
  product: Product | null;
  onClose: () => void;
  primaryColor?: string;
  onAddToCartSuccess?: () => void;
}

export default function ProductQuickView({
  product,
  onClose,
  primaryColor = "#1a5c38",
  onAddToCartSuccess,
}: ProductQuickViewProps) {
  const { addItem } = useCart();
  const [selectedVariant, setSelectedVariant] = useState<Variant | null>(null);
  const [quantity, setQuantity] = useState(1);
  const [imgFailed, setImgFailed] = useState(false);

  if (!product) return null;

  const basePrice = typeof product.price === "string" ? parseFloat(product.price) : product.price;
  const extraPrice = selectedVariant
    ? (typeof selectedVariant.extra_price === "string" ? parseFloat(selectedVariant.extra_price) : selectedVariant.extra_price)
    : 0;
  const finalPrice = basePrice + extraPrice;
  const isOutOfStock =
    Number(product.stock_quantity ?? 0) <= 0 ||
    (selectedVariant != null && Number(selectedVariant.stock_qty ?? 0) <= 0);

  const handleAddToCart = () => {
    if (isOutOfStock) return;
    addItem({
      product_id: product.id,
      product_name: product.name,
      image_url: product.images?.[0]?.image_url || null,
      price: finalPrice,
      quantity,
      variant_id: selectedVariant?.id,
      variant_info: selectedVariant ? `${selectedVariant.variant_type}: ${selectedVariant.variant_value}` : undefined,
    });

    onClose();
    if (onAddToCartSuccess) {
      onAddToCartSuccess();
    }
  };

  return (
    <div style={{ position: "fixed", inset: 0, zIndex: 9998, display: "flex", alignItems: "center", justifyContent: "center", padding: "1rem" }}>
      {/* Backdrop */}
      <div
        onClick={onClose}
        style={{
          position: "absolute",
          inset: 0,
          backgroundColor: "rgba(0,0,0,0.5)",
          backdropFilter: "blur(3px)"
        }}
      />

      {/* Modal Box */}
      <div style={{
        position: "relative",
        backgroundColor: "#ffffff",
        borderRadius: "16px",
        width: "100%",
        maxWidth: "600px",
        maxHeight: "90vh",
        overflowY: "auto",
        zIndex: 9999,
        padding: "2rem",
        boxShadow: "0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04)"
      }}>
        {/* Close Button */}
        <button
          onClick={onClose}
          style={{
            position: "absolute",
            top: "1.25rem",
            right: "1.25rem",
            background: "none",
            border: "none",
            fontSize: "1.5rem",
            color: "#6b7280",
            cursor: "pointer",
            lineHeight: 1
          }}
        >
          &times;
        </button>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "1.75rem" }}>
          {/* Product Image */}
          <div style={{
            borderRadius: "12px",
            overflow: "hidden",
            backgroundColor: "#f9fafb",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            minHeight: "240px",
            border: "1px solid #f3f4f6"
          }}>
            {product.images?.[0]?.image_url && !imgFailed ? (
              <img
                src={product.images[0].image_url}
                alt={product.name}
                onError={() => setImgFailed(true)}
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
            ) : (
              <div
                aria-label={`${product.name} placeholder`}
                style={{
                  width: "84px",
                  height: "84px",
                  borderRadius: "9999px",
                  backgroundColor: `${primaryColor}18`,
                  color: primaryColor,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: "2rem",
                  fontWeight: 800,
                }}
              >
                {(product.name || "P").trim().charAt(0).toUpperCase()}
              </div>
            )}
          </div>

          {/* Product Details */}
          <div>
            <h2 style={{ fontSize: "1.35rem", fontWeight: 800, color: "#111827", margin: "0 0 0.5rem 0" }}>
              {product.name}
            </h2>

            <div style={{ fontSize: "1.5rem", fontWeight: 800, color: primaryColor, marginBottom: "0.75rem" }}>
              PKR {finalPrice.toLocaleString()}
            </div>

            {product.description && (
              <p style={{ fontSize: "0.875rem", color: "#6b7280", lineHeight: 1.6, marginBottom: "1.25rem" }}>
                {product.description}
              </p>
            )}

            {/* Variants Picker */}
            {product.variants && product.variants.length > 0 && (
              <div style={{ marginBottom: "1.25rem" }}>
                <label style={{ display: "block", fontSize: "0.85rem", fontWeight: 700, color: "#374151", marginBottom: "0.5rem" }}>
                  Select Option:
                </label>
                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
                  {product.variants.map((v) => {
                    const isSelected = selectedVariant?.id === v.id;
                    const vExtra = typeof v.extra_price === "string" ? parseFloat(v.extra_price) : v.extra_price;
                    return (
                      <button
                        key={v.id}
                        type="button"
                        onClick={() => setSelectedVariant(isSelected ? null : v)}
                        style={{
                          padding: "0.4rem 0.8rem",
                          borderRadius: "8px",
                          border: isSelected ? `2px solid ${primaryColor}` : "1px solid #d1d5db",
                          backgroundColor: isSelected ? "#f0fdf4" : "#ffffff",
                          color: isSelected ? primaryColor : "#374151",
                          fontWeight: 600,
                          fontSize: "0.825rem",
                          cursor: "pointer"
                        }}
                      >
                        {v.variant_value} {vExtra > 0 ? `(+PKR ${vExtra.toLocaleString()})` : ""}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Quantity */}
            <div style={{ display: "flex", alignItems: "center", gap: "1rem", marginBottom: "1.5rem" }}>
              <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "#374151" }}>Quantity:</span>
              <div style={{ display: "inline-flex", alignItems: "center", border: "1px solid #d1d5db", borderRadius: "6px" }}>
                <button
                  type="button"
                  onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                  style={{ padding: "0.25rem 0.6rem", border: "none", background: "none", cursor: "pointer", fontSize: "1rem" }}
                >
                  -
                </button>
                <span style={{ padding: "0 0.6rem", fontSize: "0.9rem", fontWeight: 700 }}>{quantity}</span>
                <button
                  type="button"
                  onClick={() => setQuantity((q) => q + 1)}
                  style={{ padding: "0.25rem 0.6rem", border: "none", background: "none", cursor: "pointer", fontSize: "1rem" }}
                >
                  +
                </button>
              </div>
            </div>

            {/* Add to Cart Button */}
            <button
              disabled={isOutOfStock}
              onClick={handleAddToCart}
              style={{
                width: "100%",
                padding: "0.8rem",
                borderRadius: "8px",
                backgroundColor: isOutOfStock ? "#e5e7eb" : primaryColor,
                color: isOutOfStock ? "#6b7280" : "#ffffff",
                fontWeight: 700,
                fontSize: "1rem",
                border: "none",
                cursor: isOutOfStock ? "not-allowed" : "pointer",
                boxShadow: isOutOfStock ? "none" : "0 2px 4px rgba(0,0,0,0.1)"
              }}
            >
              {isOutOfStock
                ? "Out of Stock"
                : `Add to Cart \u2022 PKR ${(finalPrice * quantity).toLocaleString()}`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
