"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import api from "@/lib/api";
import ImageUpload from "@/components/common/ImageUpload";

interface Category {
  id: string;
  name: string;
}

interface VariantRow {
  variant_type: string;
  variant_value: string;
  extra_price: string;
  stock_qty: number;
}

export default function EditProductPage() {
  const params = useParams();
  const router = useRouter();
  const { user, isLoading: authLoading } = useAuth();
  const productId = (params?.id as string) || "";

  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [notFound, setNotFound] = useState(false);

  // Product Form State
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [price, setPrice] = useState("");
  const [stockQuantity, setStockQuantity] = useState("0");
  const [status, setStatus] = useState("active");
  const [images, setImages] = useState<string[]>([]);
  const [variants, setVariants] = useState<VariantRow[]>([]);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/");
      return;
    }
    if (user && productId) {
      loadData();
    }
  }, [user, authLoading, productId, router]);

  const loadData = async () => {
    try {
      setLoading(true);
      setErrorMsg("");
      setNotFound(false);

      const [catsRes, prodRes] = await Promise.all([
        api.get("/categories"),
        api.get(`/products/${productId}`),
      ]);

      setCategories(catsRes.data);

      const prod = prodRes.data;
      setName(prod.name || "");
      setDescription(prod.description || "");
      setCategoryId(prod.category_id || "");
      setPrice(prod.price ? String(prod.price) : "");
      setStockQuantity(prod.stock_quantity !== undefined ? String(prod.stock_quantity) : "0");
      setStatus(prod.status || "active");

      // Load existing Cloudinary images
      if (prod.images && Array.isArray(prod.images)) {
        setImages(prod.images.map((img: any) => img.image_url));
      }

      // Load existing variants
      if (prod.variants && Array.isArray(prod.variants)) {
        setVariants(
          prod.variants.map((v: any) => ({
            variant_type: v.variant_type || "size",
            variant_value: v.variant_value || "",
            extra_price: v.extra_price !== undefined ? String(v.extra_price) : "0",
            stock_qty: v.stock_qty !== undefined ? v.stock_qty : 0,
          }))
        );
      }
    } catch (err: any) {
      if (err.response?.status === 404) {
        setNotFound(true);
      } else {
        setErrorMsg(err.response?.data?.detail || "Failed to load product details.");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleAddImage = (newUrl: string) => {
    if (newUrl && !images.includes(newUrl)) {
      setImages((prev) => [...prev, newUrl]);
    }
  };

  const handleRemoveImage = (indexToRemove: number) => {
    setImages((prev) => prev.filter((_, idx) => idx !== indexToRemove));
  };

  const addVariantRow = () => {
    setVariants((prev) => [
      ...prev,
      { variant_type: "size", variant_value: "", extra_price: "0", stock_qty: 10 },
    ]);
  };

  const removeVariantRow = (index: number) => {
    setVariants((prev) => prev.filter((_, i) => i !== index));
  };

  const updateVariantRow = (index: number, field: keyof VariantRow, value: any) => {
    setVariants((prev) => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: value };
      return updated;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setErrorMsg("Product name is required.");
      return;
    }
    if (!price || parseFloat(price) <= 0) {
      setErrorMsg("Please enter a valid price in PKR greater than 0.");
      return;
    }

    setErrorMsg("");
    setSuccessMsg("");
    setSaving(true);

    try {
      const payload = {
        name: name.trim(),
        description: description.trim() || undefined,
        category_id: categoryId || undefined,
        price: parseFloat(price),
        stock_quantity: parseInt(stockQuantity, 10) || 0,
        status,
        images: images.filter(Boolean),
        variants: variants
          .filter((v) => v.variant_value.trim())
          .map((v) => ({
            variant_type: v.variant_type.toLowerCase(),
            variant_value: v.variant_value.trim(),
            extra_price: parseFloat(v.extra_price) || 0,
            stock_qty: v.stock_qty || 0,
          })),
      };

      await api.put(`/products/${productId}`, payload);
      setSuccessMsg("Product updated successfully! Redirecting...");
      setTimeout(() => {
        router.push("/dashboard/products");
      }, 1000);
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || "Failed to update product.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div style={{ maxWidth: "850px", margin: "2rem auto", textAlign: "center", color: "#6b7280" }}>
        Loading product details...
      </div>
    );
  }

  if (notFound) {
    return (
      <div style={{ maxWidth: "600px", margin: "3rem auto", textAlign: "center", background: "#ffffff", padding: "2.5rem", borderRadius: "12px", border: "1px solid #e5e7eb" }}>
        <h2 style={{ fontSize: "1.35rem", fontWeight: 800, color: "#111827", marginBottom: "0.5rem" }}>
          Product Not Found
        </h2>
        <p style={{ color: "#6b7280", fontSize: "0.9rem", marginBottom: "1.5rem" }}>
          This product either does not exist or does not belong to your store catalog.
        </p>
        <Link
          href="/dashboard/products"
          style={{
            padding: "0.6rem 1.25rem",
            background: "#F5B700",
            border: "1px solid #E0A400",
            color: "#111827",
            borderRadius: "8px",
            textDecoration: "none",
            fontWeight: 600,
            fontSize: "0.875rem",
          }}
        >
          &larr; Back to Products
        </Link>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: "850px", margin: "0 auto" }}>
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: "1.5rem" }}>
        <div>
          <h1 style={{ fontSize: "1.75rem", fontWeight: 800, color: "#111827", margin: 0 }}>
            Edit Product
          </h1>
          <p style={{ fontSize: "0.875rem", color: "#6b7280", marginTop: "0.25rem" }}>
            Update product details, pricing, Cloudinary imagery, and variant inventory.
          </p>
        </div>
        <Link
          href="/dashboard/products"
          style={{ fontSize: "0.875rem", color: "#D97706", fontWeight: 600, textDecoration: "none" }}
        >
          &larr; Back to Products
        </Link>
      </div>

      {errorMsg && (
        <div style={{ background: "#fef2f2", color: "#991b1b", border: "1px solid #fecaca", padding: "0.75rem 1rem", borderRadius: "8px", fontSize: "0.875rem", marginBottom: "1.5rem" }}>
          {errorMsg}
        </div>
      )}

      {successMsg && (
        <div style={{ background: "#ecfdf5", color: "#065f46", border: "1px solid #a7f3d0", padding: "0.75rem 1rem", borderRadius: "8px", fontSize: "0.875rem", marginBottom: "1.5rem" }}>
          {successMsg}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        {/* Basic Information Card */}
        <div style={{ background: "#ffffff", borderRadius: "12px", border: "1px solid #e5e7eb", padding: "1.75rem", marginBottom: "1.5rem" }}>
          <h2 style={{ fontSize: "1.05rem", fontWeight: 800, color: "#111827", marginBottom: "1.25rem" }}>
            Basic Information
          </h2>

          <div style={{ marginBottom: "1.25rem" }}>
            <label style={{ display: "block", fontSize: "0.875rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
              Product Name *
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              style={{ width: "100%", padding: "0.6rem 0.85rem", borderRadius: "8px", border: "1px solid #d1d5db" }}
            />
          </div>

          <div style={{ marginBottom: "1.25rem" }}>
            <label style={{ display: "block", fontSize: "0.875rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
              Description
            </label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              style={{ width: "100%", padding: "0.6rem 0.85rem", borderRadius: "8px", border: "1px solid #d1d5db", fontFamily: "inherit" }}
            />
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
            <div>
              <label style={{ display: "block", fontSize: "0.875rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
                Category
              </label>
              <select
                value={categoryId}
                onChange={(e) => setCategoryId(e.target.value)}
                style={{ width: "100%", padding: "0.6rem 0.85rem", borderRadius: "8px", border: "1px solid #d1d5db", background: "#ffffff" }}
              >
                <option value="">-- No Category --</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: "block", fontSize: "0.875rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
                Status
              </label>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                style={{ width: "100%", padding: "0.6rem 0.85rem", borderRadius: "8px", border: "1px solid #d1d5db", background: "#ffffff" }}
              >
                <option value="active">Active (Visible in Storefront)</option>
                <option value="inactive">Inactive (Hidden)</option>
              </select>
            </div>
          </div>
        </div>

        {/* Pricing & Stock Card */}
        <div style={{ background: "#ffffff", borderRadius: "12px", border: "1px solid #e5e7eb", padding: "1.75rem", marginBottom: "1.5rem" }}>
          <h2 style={{ fontSize: "1.05rem", fontWeight: 800, color: "#111827", marginBottom: "1.25rem" }}>
            Pricing & Inventory
          </h2>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
            <div>
              <label style={{ display: "block", fontSize: "0.875rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
                Price (PKR / Rs.) *
              </label>
              <input
                type="number"
                step="1"
                value={price}
                onChange={(e) => setPrice(e.target.value)}
                required
                style={{ width: "100%", padding: "0.6rem 0.85rem", borderRadius: "8px", border: "1px solid #d1d5db" }}
              />
            </div>

            <div>
              <label style={{ display: "block", fontSize: "0.875rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
                Available Stock Quantity
              </label>
              <input
                type="number"
                min="0"
                value={stockQuantity}
                onChange={(e) => setStockQuantity(e.target.value)}
                style={{ width: "100%", padding: "0.6rem 0.85rem", borderRadius: "8px", border: "1px solid #d1d5db" }}
              />
            </div>
          </div>
        </div>

        {/* Product Images Management */}
        <div style={{ background: "#ffffff", borderRadius: "12px", border: "1px solid #e5e7eb", padding: "1.75rem", marginBottom: "1.5rem" }}>
          <h2 style={{ fontSize: "1.05rem", fontWeight: 800, color: "#111827", marginBottom: "0.5rem" }}>
            Product Imagery (Cloudinary)
          </h2>
          <p style={{ fontSize: "0.8rem", color: "#6b7280", margin: "0 0 1rem 0" }}>
            Manage existing product photos or upload new images to your Cloudinary storage.
          </p>

          {/* Existing Image Gallery */}
          {images.length > 0 && (
            <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "1.25rem" }}>
              {images.map((url, idx) => (
                <div key={idx} style={{ position: "relative", width: "90px", height: "90px", borderRadius: "8px", overflow: "hidden", border: "1px solid #e5e7eb" }}>
                  <img src={url} alt={`Product ${idx}`} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                  <button
                    type="button"
                    onClick={() => handleRemoveImage(idx)}
                    title="Remove image"
                    style={{
                      position: "absolute",
                      top: "4px",
                      right: "4px",
                      background: "rgba(220, 38, 38, 0.85)",
                      color: "#ffffff",
                      border: "none",
                      borderRadius: "50%",
                      width: "20px",
                      height: "20px",
                      fontSize: "12px",
                      cursor: "pointer",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                    }}
                  >
                    &times;
                  </button>
                </div>
              ))}
            </div>
          )}

          <ImageUpload
            label={images.length > 0 ? "Add Another Image" : "Upload Product Image"}
            onChange={handleAddImage}
            folder="merchant_bazaar/products"
            helpText="Upload a product photo to add to this product's gallery."
          />
        </div>

        {/* Variants Card */}
        <div style={{ background: "#ffffff", borderRadius: "12px", border: "1px solid #e5e7eb", padding: "1.75rem", marginBottom: "2rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
            <div>
              <h2 style={{ fontSize: "1.05rem", fontWeight: 800, color: "#111827", margin: 0 }}>
                Variants & Options
              </h2>
              <p style={{ fontSize: "0.8rem", color: "#6b7280", margin: "0.2rem 0 0 0" }}>
                Manage Size, Color, or Material options with extra pricing and inventory.
              </p>
            </div>
            <button
              type="button"
              onClick={addVariantRow}
              style={{
                padding: "0.4rem 0.85rem",
                borderRadius: "6px",
                border: "1px solid #d1d5db",
                backgroundColor: "#ffffff",
                fontSize: "0.8rem",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              + Add Option
            </button>
          </div>

          {variants.length > 0 && (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
              {variants.map((v, idx) => (
                <div key={idx} style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
                  <select
                    value={v.variant_type.toLowerCase()}
                    onChange={(e) => updateVariantRow(idx, "variant_type", e.target.value)}
                    style={{ padding: "0.45rem", borderRadius: "6px", border: "1px solid #d1d5db", width: "110px" }}
                  >
                    <option value="size">Size</option>
                    <option value="color">Color</option>
                    <option value="material">Material</option>
                  </select>

                  <input
                    type="text"
                    placeholder="e.g. XL or Navy"
                    value={v.variant_value}
                    onChange={(e) => updateVariantRow(idx, "variant_value", e.target.value)}
                    style={{ padding: "0.45rem 0.6rem", borderRadius: "6px", border: "1px solid #d1d5db", flex: 1 }}
                  />

                  <input
                    type="number"
                    step="1"
                    placeholder="+ PKR"
                    value={v.extra_price}
                    onChange={(e) => updateVariantRow(idx, "extra_price", e.target.value)}
                    style={{ padding: "0.45rem 0.6rem", borderRadius: "6px", border: "1px solid #d1d5db", width: "90px" }}
                  />

                  <input
                    type="number"
                    min="0"
                    placeholder="Qty"
                    value={v.stock_qty}
                    onChange={(e) => updateVariantRow(idx, "stock_qty", parseInt(e.target.value, 10) || 0)}
                    style={{ padding: "0.45rem 0.6rem", borderRadius: "6px", border: "1px solid #d1d5db", width: "70px" }}
                  />

                  <button
                    type="button"
                    onClick={() => removeVariantRow(idx)}
                    style={{ background: "none", border: "none", color: "#dc2626", fontSize: "1.25rem", cursor: "pointer", padding: "0 0.5rem" }}
                  >
                    &times;
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Form Actions */}
        <div style={{ display: "flex", justifyContent: "flex-end", gap: "1rem" }}>
          <Link
            href="/dashboard/products"
            style={{
              padding: "0.6rem 1.25rem",
              borderRadius: "8px",
              border: "1px solid #d1d5db",
              backgroundColor: "#ffffff",
              color: "#374151",
              textDecoration: "none",
              fontWeight: 600,
              fontSize: "0.875rem",
            }}
          >
            Cancel
          </Link>
          <button
            type="submit"
            disabled={saving}
            style={{
              padding: "0.6rem 1.5rem",
              borderRadius: "8px",
              backgroundColor: "#F5B700",
              border: "1px solid #E0A400",
              color: "#111827",
              fontWeight: 600,
              fontSize: "0.875rem",
              cursor: saving ? "not-allowed" : "pointer",
            }}
          >
            {saving ? "Saving Changes..." : "Save Changes"}
          </button>
        </div>
      </form>
    </div>
  );
}

