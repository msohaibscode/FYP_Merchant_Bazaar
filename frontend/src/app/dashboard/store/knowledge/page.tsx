"use client";

import React, { useState, useEffect } from "react";
import api from "@/lib/api";

export default function StoreKnowledgePage() {
  const [salesmanName, setSalesmanName] = useState("");
  const [salesmanGender, setSalesmanGender] = useState<"male" | "female">("male");
  const [description, setDescription] = useState("");
  const [pitch, setPitch] = useState("");
  const [policy, setPolicy] = useState("");
  const [docPreview, setDocPreview] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploadingDoc, setUploadingDoc] = useState(false);
  const [successMsg, setSuccessMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    loadKnowledge();
  }, []);

  const loadKnowledge = async () => {
    try {
      setLoading(true);
      const res = await api.get("/assistant/knowledge");
      if (res.data) {
        setSalesmanName(res.data.salesman_name || "");
        setSalesmanGender(res.data.salesman_gender || "male");
        setDescription(res.data.business_description || "");
        setPitch(res.data.sales_pitch || "");
        setPolicy(res.data.return_policy || "");
        if (res.data.raw_content) {
          setDocPreview(res.data.raw_content.slice(0, 240) + "...");
        }
      }
    } catch {
      setErrorMsg("Failed to load store knowledge base.");
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploadingDoc(true);
    setSuccessMsg("");
    setErrorMsg("");

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await api.post("/assistant/knowledge/upload-doc", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setSuccessMsg(`Document '${res.data.filename}' ingested successfully! (${res.data.characters_extracted} characters)`);
      setDocPreview(res.data.preview);
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || "Failed to parse document.");
    } finally {
      setUploadingDoc(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!salesmanName.trim()) {
      setErrorMsg("AI Salesman Name is required! Please enter a name for your store's salesman.");
      return;
    }

    setSaving(true);
    setSuccessMsg("");
    setErrorMsg("");

    try {
      await api.post("/assistant/knowledge", {
        salesman_name: salesmanName.trim(),
        salesman_gender: salesmanGender,
        business_description: description.trim(),
        sales_pitch: pitch.trim(),
        return_policy: policy.trim(),
      });
      setSuccessMsg("AI Salesman configuration & knowledge updated successfully!");
    } catch {
      setErrorMsg("Failed to save knowledge. Please try again.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div style={{ padding: "2rem", color: "#6b7280" }}>Loading AI Salesman knowledge...</div>;

  return (
    <div style={{ maxWidth: "800px", margin: "0 auto", padding: "1.5rem", fontFamily: "var(--font-inter), sans-serif" }}>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ fontSize: "1.5rem", fontWeight: 700, color: "#111827", margin: 0 }}>
          🤖 AI Voice Salesman Knowledge &amp; Identity
        </h1>
        <p style={{ color: "#6b7280", fontSize: "0.875rem", marginTop: "0.35rem" }}>
          Configure your autonomous salesman&apos;s name, gender persona, and brand sales pitch. (Salesman Name is required before making store live).
        </p>
      </div>

      {successMsg && <div style={{ padding: "0.75rem", background: "#ecfdf5", border: "1px solid #a7f3d0", color: "#065f46", borderRadius: "8px", marginBottom: "1rem", fontSize: "0.85rem" }}>{successMsg}</div>}
      {errorMsg && <div style={{ padding: "0.75rem", background: "#fef2f2", border: "1px solid #fecaca", color: "#991b1b", borderRadius: "8px", marginBottom: "1rem", fontSize: "0.85rem" }}>{errorMsg}</div>}

      <form onSubmit={handleSave} style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
        {/* Mandatory Salesman Name & Gender Persona Card */}
        <div style={{ background: "#f0fdf4", border: "1.5px solid #bbf7d0", borderRadius: "12px", padding: "1.25rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "0.75rem" }}>
            <span style={{ fontSize: "1.25rem" }}>👨‍💼</span>
            <div>
              <div style={{ fontWeight: 700, fontSize: "0.95rem", color: "#166534" }}>
                AI Salesman Identity (Mandatory for Live Store)
              </div>
              <div style={{ fontSize: "0.75rem", color: "#15803d" }}>
                Your AI salesman will introduce himself by this name and speak with authentic tone.
              </div>
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
            <div>
              <label style={{ display: "block", fontSize: "0.85rem", fontWeight: 700, color: "#166534", marginBottom: "0.35rem" }}>
                Salesman Name *
              </label>
              <input
                type="text"
                required
                value={salesmanName}
                onChange={(e) => setSalesmanName(e.target.value)}
                placeholder="e.g. Asad, Hamza, Bilal, Ayesha"
                style={{
                  width: "100%",
                  padding: "0.75rem",
                  borderRadius: "8px",
                  border: "1.5px solid #86efac",
                  fontSize: "0.9rem",
                  fontWeight: 600,
                  boxSizing: "border-box",
                  backgroundColor: "#ffffff",
                }}
              />
            </div>

            <div>
              <label style={{ display: "block", fontSize: "0.85rem", fontWeight: 700, color: "#166534", marginBottom: "0.35rem" }}>
                Voice Persona / Gender
              </label>
              <select
                value={salesmanGender}
                onChange={(e) => setSalesmanGender(e.target.value as "male" | "female")}
                style={{
                  width: "100%",
                  padding: "0.75rem",
                  borderRadius: "8px",
                  border: "1.5px solid #86efac",
                  fontSize: "0.9rem",
                  fontWeight: 600,
                  boxSizing: "border-box",
                  backgroundColor: "#ffffff",
                }}
              >
                <option value="male">👨 Male (Asad - Natural Urdu / Guy - English)</option>
                <option value="female">👩 Female (Uzma - Natural Urdu / Jenny - English)</option>
              </select>
            </div>
          </div>
        </div>

        {/* PDF Document Upload Card */}
        <div style={{ background: "#f8fafc", border: "1px dashed #cbd5e1", borderRadius: "10px", padding: "1rem" }}>
          <div style={{ fontWeight: 600, fontSize: "0.9rem", color: "#1e293b", marginBottom: "0.25rem" }}>
            📄 Upload Brand Policy / Specs Document (PDF or TXT)
          </div>
          <p style={{ fontSize: "0.75rem", color: "#64748b", margin: "0 0 0.75rem 0" }}>
            Upload your official store PDF. Text will be extracted and grounded by the AI Salesman.
          </p>
          <input type="file" accept=".pdf,.txt" onChange={handleFileUpload} disabled={uploadingDoc} style={{ fontSize: "0.85rem" }} />
          {uploadingDoc && <span style={{ marginLeft: "10px", fontSize: "0.8rem", color: "#1a5c38" }}>Extracting text...</span>}
          {docPreview && (
            <div style={{ marginTop: "0.75rem", background: "#ffffff", padding: "0.6rem", borderRadius: "6px", border: "1px solid #e2e8f0", fontSize: "0.75rem", color: "#475569" }}>
              <strong>Ingested Knowledge Preview:</strong> {docPreview}
            </div>
          )}
        </div>

        <div>
          <label style={{ display: "block", fontSize: "0.85rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
            1. Store Description &amp; Specialty
          </label>
          <textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="e.g. Handmade leather shoes for men and women." style={{ width: "100%", padding: "0.75rem", borderRadius: "8px", border: "1px solid #d1d5db", fontSize: "0.85rem", boxSizing: "border-box" }} />
        </div>

        <div>
          <label style={{ display: "block", fontSize: "0.85rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
            2. Sales Pitch &amp; Why Buy From Us
          </label>
          <textarea rows={3} value={pitch} onChange={(e) => setPitch(e.target.value)} placeholder="e.g. 100% full-grain leather, free 3-day delivery, 30-day wear guarantee." style={{ width: "100%", padding: "0.75rem", borderRadius: "8px", border: "1px solid #d1d5db", fontSize: "0.85rem", boxSizing: "border-box" }} />
        </div>

        <div>
          <label style={{ display: "block", fontSize: "0.85rem", fontWeight: 600, color: "#374151", marginBottom: "0.35rem" }}>
            3. Return, Refund &amp; Damaged Item Policy
          </label>
          <textarea rows={3} value={policy} onChange={(e) => setPolicy(e.target.value)} placeholder="e.g. 7-day photo submission for replacement on broken parcels." style={{ width: "100%", padding: "0.75rem", borderRadius: "8px", border: "1px solid #d1d5db", fontSize: "0.85rem", boxSizing: "border-box" }} />
        </div>

        <div style={{ display: "flex", justifyContent: "flex-end", marginTop: "0.5rem" }}>
          <button type="submit" disabled={saving} style={{ background: "#1a5c38", color: "#ffffff", padding: "0.6rem 1.5rem", borderRadius: "8px", border: "none", fontWeight: 600, fontSize: "0.875rem", cursor: saving ? "not-allowed" : "pointer" }}>
            {saving ? "Saving Knowledge..." : "Save AI Knowledge & Persona"}
          </button>
        </div>
      </form>
    </div>
  );
}
