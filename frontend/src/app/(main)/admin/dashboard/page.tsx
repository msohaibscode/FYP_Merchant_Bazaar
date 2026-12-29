"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import api from "@/lib/api";
import AdminSidebar, { AdminTabKey } from "@/components/admin/AdminSidebar";
import AdminHeader from "@/components/admin/AdminHeader";
import StatCard from "@/components/dashboard/StatCard";
import Preloader from "@/components/common/Preloader";

interface PlatformStats {
  total_stores: number;
  published_stores: number;
  draft_stores: number;
  total_users: number;
  total_products: number;
  total_orders: number;
  total_revenue: number;
}

interface AdminStore {
  id: string;
  name: string;
  slug: string;
  status: string;
  voice_mode: "pipeline" | "elevenlabs";
  seller_name: string;
  seller_email: string;
  products_count: number;
  orders_count: number;
  revenue: number;
  created_at: string;
}

interface AdminUser {
  id: string;
  name: string;
  email: string;
  role: string;
  is_active: boolean;
  is_pending?: boolean;
  store_name?: string | null;
  created_at: string;
}

export default function AdminDashboardPage() {
  const router = useRouter();
  const { user, isAdmin, isLoading, logout } = useAuth();

  const [activeTab, setActiveTab] = useState<AdminTabKey>("overview");
  const [stats, setStats] = useState<PlatformStats | null>(null);
  const [stores, setStores] = useState<AdminStore[]>([]);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loadingData, setLoadingData] = useState(true);
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [actionNotice, setActionNotice] = useState<{ type: "success" | "warning"; text: string } | null>(null);
  const [deleteConfirm, setDeleteConfirm] = useState<{ type: "store" | "user"; id: string; label: string } | null>(null);

  useEffect(() => {
    if (!isLoading && (!user || !isAdmin)) {
      router.push("/");
    }
  }, [user, isAdmin, isLoading, router]);

  const fetchData = useCallback(async (silent = false) => {
    try {
      if (!silent) setLoadingData(true);
      const [statsRes, storesRes, usersRes] = await Promise.all([
        api.get("/admin/stats"),
        api.get("/admin/stores"),
        api.get("/admin/users"),
      ]);
      setStats(statsRes.data);
      setStores(storesRes.data);
      setUsers(usersRes.data);
    } catch (err) {
      if (!silent) console.error("Failed to load admin platform data:", err);
    } finally {
      if (!silent) setLoadingData(false);
    }
  }, []);

  useEffect(() => {
    if (user && isAdmin) {
      fetchData(false);
    }
  }, [user, isAdmin, fetchData]);

  // Silent live auto-sync so newly signed-up merchants/stores appear smoothly without manual refresh
  useEffect(() => {
    if (!user || !isAdmin) return;

    const interval = setInterval(() => {
      if (document.visibilityState === "visible") {
        fetchData(true);
      }
    }, 5000);

    const handleFocus = () => fetchData(true);
    window.addEventListener("focus", handleFocus);

    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", handleFocus);
    };
  }, [user, isAdmin, fetchData]);

  useEffect(() => {
    if (!actionNotice) return;
    const timer = setTimeout(() => {
      setActionNotice(null);
    }, 2000);
    return () => clearTimeout(timer);
  }, [actionNotice]);

  const handleToggleStoreStatus = async (storeId: string, currentStatus: string) => {
    const nextStatus = currentStatus === "published" ? "draft" : "published";
    try {
      setTogglingId(storeId);
      await api.put(`/admin/stores/${storeId}/status`, { status: nextStatus });
      setStores((prev) =>
        prev.map((s) => (s.id === storeId ? { ...s, status: nextStatus } : s))
      );
      const statsRes = await api.get("/admin/stats");
      setStats(statsRes.data);
    } catch (err) {
      alert("Failed to update store status. Please try again.");
    } finally {
      setTogglingId(null);
    }
  };

  const handleChangeStoreVoiceMode = async (
    storeId: string,
    storeName: string,
    nextMode: "pipeline" | "elevenlabs",
  ) => {
    try {
      setTogglingId(storeId);
      setActionNotice(null);
      await api.put(`/admin/stores/${storeId}/voice-mode`, { voice_mode: nextMode });
      setStores((prev) =>
        prev.map((s) => (s.id === storeId ? { ...s, voice_mode: nextMode } : s))
      );
      setActionNotice({
        type: "success",
        text: `${storeName} voice engine switched to ${nextMode === "elevenlabs" ? "ElevenLabs Realtime" : "Free Pipeline"}.`,
      });
    } catch (err: any) {
      alert(err?.response?.data?.detail || "Failed to update store voice mode.");
    } finally {
      setTogglingId(null);
    }
  };

  const handleToggleUserStatus = async (userId: string, currentActive: boolean) => {
    const nextActive = !currentActive;
    try {
      setTogglingId(userId);
      setActionNotice(null);
      const res = await api.put(`/admin/users/${userId}/status`, { is_active: nextActive });
      setUsers((prev) =>
        prev.map((u) => (u.id === userId ? { ...u, is_active: nextActive, is_pending: false } : u))
      );
      const emailSent = Boolean(res.data?.email_sent);
      const emailNote = res.data?.email_note || "";
      setActionNotice({
        type: emailSent ? "success" : "warning",
        text: emailSent
          ? `${res.data?.message}. ${emailNote}`
          : `${res.data?.message}. (${emailNote})`,
      });
    } catch (err: any) {
      alert(err?.response?.data?.detail || "Failed to update merchant status.");
    } finally {
      setTogglingId(null);
    }
  };

  const handleDeleteStore = (storeId: string, storeName: string) => {
    setDeleteConfirm({ type: "store", id: storeId, label: storeName });
  };

  const handleDeleteUser = (userId: string, userEmail: string) => {
    setDeleteConfirm({ type: "user", id: userId, label: userEmail });
  };

  const handleConfirmDelete = async () => {
    if (!deleteConfirm) return;
    const { type, id, label } = deleteConfirm;
    try {
      setDeletingId(id);
      if (type === "store") {
        await api.delete(`/admin/stores/${id}`);
        setStores((prev) => prev.filter((s) => s.id !== id));
        setActionNotice({ type: "success", text: `Store "${label}" deleted.` });
      } else {
        const targetUser = users.find((u) => u.id === id);
        await api.delete(`/admin/users/${id}`);
        setUsers((prev) => prev.filter((u) => u.id !== id));
        if (targetUser?.store_name) {
          setStores((prev) => prev.filter((s) => s.seller_email !== targetUser.email));
        }
        setActionNotice({ type: "success", text: `Merchant "${label}" deleted.` });
      }
      setDeleteConfirm(null);
      api.get("/admin/stats").then((res) => setStats(res.data)).catch(() => {});
    } catch (err: any) {
      setActionNotice({
        type: "warning",
        text: err?.response?.data?.detail || `Failed to delete ${type}.`,
      });
      setDeleteConfirm(null);
    } finally {
      setDeletingId(null);
    }
  };

  if (isLoading || !isAdmin) {
    return <Preloader label="Authenticating Super Admin session..." size={44} fullScreen={true} />;
  }

  const filteredStores = stores.filter(
    (s) =>
      s.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.slug.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.seller_email.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div style={{ minHeight: "100vh", backgroundColor: "#F8FAFC", display: "flex", fontFamily: "var(--font-jakarta), var(--font-inter), sans-serif" }}>
      {/* Modular Dark Admin Sidebar */}
      <AdminSidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        storesCount={stores.length}
        usersCount={users.length}
        adminEmail={user?.email}
        onLogout={logout}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      {/* Main Admin Workspace */}
      <div style={{ flex: 1, marginLeft: "260px", minWidth: 0, display: "flex", flexDirection: "column" }} className="admin-main-wrapper">
        <AdminHeader
          activeTab={activeTab}
          loading={loadingData}
          onRefresh={fetchData}
          onOpenMobile={() => setMobileMenuOpen(true)}
        />

        <main style={{ flex: 1, padding: "1.75rem 2rem", maxWidth: "1440px", width: "100%", margin: "0 auto" }}>
          {actionNotice && (
            <div style={{
              marginBottom: "1rem",
              padding: "0.75rem 1rem",
              borderRadius: "10px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "0.75rem",
              fontSize: "0.85rem",
              backgroundColor: actionNotice.type === "success" ? "#ecfdf5" : "#fffbeb",
              border: actionNotice.type === "success" ? "1px solid #a7f3d0" : "1px solid #fde68a",
              color: actionNotice.type === "success" ? "#065f46" : "#92400e",
            }}>
              <span>{actionNotice.text}</span>
              <button
                type="button"
                onClick={() => setActionNotice(null)}
                style={{ background: "none", border: "none", color: "inherit", cursor: "pointer", fontSize: "1.1rem", lineHeight: 1 }}
                aria-label="Dismiss notice"
              >
                &times;
              </button>
            </div>
          )}
          {/* TAB 1: OVERVIEW */}
          {activeTab === "overview" && (
            <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
              {/* Top Metric Strip */}
              <div className="admin-kpi-grid" style={{
                display: "grid",
                gridTemplateColumns: "repeat(4, 1fr)",
                gap: "1rem",
              }}>
                <StatCard
                  title="Platform revenue"
                  value={`PKR ${(stats?.total_revenue ?? 0).toLocaleString()}`}
                  subtitle={`From ${stats?.total_orders ?? 0} total orders`}
                  icon={null}
                />

                <StatCard
                  title="Total stores"
                  value={stats?.total_stores ?? 0}
                  subtitle={`${stats?.published_stores ?? 0} live, ${stats?.draft_stores ?? 0} draft`}
                  icon={null}
                />

                <StatCard
                  title="Registered merchants"
                  value={stats?.total_users ?? 0}
                  subtitle="Active seller accounts"
                  icon={null}
                />

                <StatCard
                  title="Catalog products"
                  value={stats?.total_products ?? 0}
                  subtitle={`Across ${stats?.total_stores ?? 0} storefronts`}
                  icon={null}
                />
              </div>

              {/* Asymmetric Overview Grid: Recent Stores + Storefront Breakdown */}
              <div className="admin-overview-split" style={{
                display: "grid",
                gridTemplateColumns: "1.4fr 1fr",
                gap: "1.25rem",
                alignItems: "start",
              }}>
                {/* Recent Tenant Stores */}
                <div style={{ background: "#ffffff", borderRadius: "14px", border: "1px solid #e5e7eb", padding: "1.35rem" }}>
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "1rem", marginBottom: "1rem" }}>
                    <div>
                      <h3 style={{ fontSize: "1rem", fontWeight: 700, color: "#111827", margin: 0 }}>
                        Recent tenant stores
                      </h3>
                      <p style={{ fontSize: "0.8rem", color: "#6b7280", margin: "0.2rem 0 0 0" }}>
                        Latest storefronts and live status
                      </p>
                    </div>
                    <button
                      onClick={() => setActiveTab("stores")}
                      style={{ background: "none", border: "none", color: "#111827", fontSize: "0.825rem", fontWeight: 600, cursor: "pointer", whiteSpace: "nowrap" }}
                    >
                      View all &rarr;
                    </button>
                  </div>

                  {stores.length === 0 ? (
                    <div style={{ padding: "2rem", textAlign: "center", color: "#9ca3af", fontSize: "0.875rem" }}>
                      No stores registered yet.
                    </div>
                  ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                      {stores.slice(0, 6).map((s) => (
                        <div
                          key={s.id}
                          style={{
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "space-between",
                            gap: "0.75rem",
                            padding: "0.8rem 1rem",
                            borderRadius: "10px",
                            backgroundColor: "#f9fafb",
                            border: "1px solid #f1f5f9"
                          }}
                        >
                          <div style={{ minWidth: 0, flex: 1 }}>
                            <div style={{ fontWeight: 600, fontSize: "0.9rem", color: "#111827", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                              {s.name}
                            </div>
                            <div style={{ fontSize: "0.76rem", color: "#6b7280", marginTop: "2px", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                              {s.slug}.merchantbazaar.com &bull; {s.seller_name || s.seller_email}
                            </div>
                          </div>
                          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexShrink: 0 }}>
                            <span style={{ fontSize: "0.825rem", fontWeight: 600, fontVariantNumeric: "tabular-nums", color: "#111827" }}>
                              PKR {(s.revenue ?? 0).toLocaleString()}
                            </span>
                            <span style={{
                              display: "inline-flex",
                              alignItems: "center",
                              gap: "0.35rem",
                              fontSize: "0.72rem",
                              fontWeight: 600,
                              padding: "0.2rem 0.55rem",
                              borderRadius: "9999px",
                              backgroundColor: s.status === "published" ? "#ecfdf5" : "#f3f4f6",
                              color: s.status === "published" ? "#065f46" : "#4b5563"
                            }}>
                              <span style={{
                                width: "6px",
                                height: "6px",
                                borderRadius: "50%",
                                backgroundColor: s.status === "published" ? "#10b981" : "#9ca3af"
                              }} />
                              {s.status === "published" ? "Live" : "Draft"}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Storefront Health & Distribution Card */}
                <div style={{ background: "#ffffff", borderRadius: "14px", border: "1px solid #e5e7eb", padding: "1.35rem", display: "flex", flexDirection: "column", gap: "1.25rem" }}>
                  <div>
                    <h3 style={{ fontSize: "1rem", fontWeight: 700, color: "#111827", margin: 0 }}>
                      Storefront distribution
                    </h3>
                    <p style={{ fontSize: "0.8rem", color: "#6b7280", margin: "0.2rem 0 0 0" }}>
                      Live vs draft tenant ratio across the platform
                    </p>
                  </div>

                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.825rem", marginBottom: "0.45rem" }}>
                      <span style={{ color: "#111827", fontWeight: 600 }}>
                        {stats?.published_stores ?? 0} Live stores
                      </span>
                      <span style={{ color: "#6b7280", fontVariantNumeric: "tabular-nums" }}>
                        {stats?.total_stores
                          ? `${Math.round(((stats.published_stores ?? 0) / stats.total_stores) * 100)}%`
                          : "0%"}
                      </span>
                    </div>
                    <div style={{ height: "10px", width: "100%", borderRadius: "9999px", backgroundColor: "#f3f4f6", overflow: "hidden" }}>
                      <div style={{
                        height: "100%",
                        width: stats?.total_stores
                          ? `${Math.round(((stats.published_stores ?? 0) / stats.total_stores) * 100)}%`
                          : "0%",
                        backgroundColor: "#F5B700",
                        borderRadius: "9999px",
                        transition: "width 0.3s ease"
                      }} />
                    </div>
                  </div>

                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", paddingTop: "0.5rem", borderTop: "1px solid #f1f5f9" }}>
                    <div style={{ padding: "0.85rem", borderRadius: "10px", backgroundColor: "#f9fafb", border: "1px solid #f1f5f9" }}>
                      <div style={{ fontSize: "0.75rem", color: "#6b7280", marginBottom: "0.25rem" }}>Total orders</div>
                      <div style={{ fontSize: "1.35rem", fontWeight: 700, color: "#111827", fontVariantNumeric: "tabular-nums" }}>
                        {stats?.total_orders ?? 0}
                      </div>
                    </div>
                    <div style={{ padding: "0.85rem", borderRadius: "10px", backgroundColor: "#f9fafb", border: "1px solid #f1f5f9" }}>
                      <div style={{ fontSize: "0.75rem", color: "#6b7280", marginBottom: "0.25rem" }}>Draft stores</div>
                      <div style={{ fontSize: "1.35rem", fontWeight: 700, color: "#111827", fontVariantNumeric: "tabular-nums" }}>
                        {stats?.draft_stores ?? 0}
                      </div>
                    </div>
                  </div>

                  <button
                    onClick={() => setActiveTab("stores")}
                    style={{
                      width: "100%",
                      padding: "0.65rem 1rem",
                      borderRadius: "8px",
                      backgroundColor: "#F5B700",
                      border: "1px solid #E0A400",
                      color: "#111827",
                      fontSize: "0.85rem",
                      fontWeight: 600,
                      cursor: "pointer"
                    }}
                  >
                    Manage all stores
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: STORES GOVERNANCE */}
          {activeTab === "stores" && (
            <div style={{ background: "#ffffff", borderRadius: "14px", border: "1px solid #e5e7eb", padding: "1.35rem" }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "1.25rem", flexWrap: "wrap", gap: "1rem" }}>
                <div>
                  <h2 style={{ fontSize: "1.125rem", fontWeight: 700, color: "#111827", margin: 0 }}>
                    Stores registry
                  </h2>
                  <p style={{ fontSize: "0.825rem", color: "#6b7280", margin: "0.2rem 0 0 0" }}>
                    Audit tenant stores, revenue, and live visibility
                  </p>
                </div>

                <input
                  type="text"
                  placeholder="Search stores or email"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  style={{
                    padding: "0.55rem 0.9rem",
                    borderRadius: "8px",
                    border: "1px solid #d1d5db",
                    fontSize: "0.85rem",
                    width: "100%",
                    maxWidth: "280px",
                    outline: "none",
                    color: "#111827"
                  }}
                />
              </div>

              {/* Desktop Table */}
              <div className="admin-desktop-table" style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.875rem" }}>
                  <thead>
                    <tr style={{ borderBottom: "1px solid #e5e7eb", textAlign: "left", color: "#6b7280", fontSize: "0.75rem" }}>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Store</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Merchant</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Catalog</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Orders</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Revenue</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Status</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Voice Engine</th>
                      <th style={{ padding: "0.75rem 1rem", textAlign: "right", fontWeight: 600 }}>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredStores.length === 0 ? (
                      <tr>
                        <td colSpan={8} style={{ padding: "2.5rem", textAlign: "center", color: "#9ca3af" }}>
                          No stores match your search query.
                        </td>
                      </tr>
                    ) : (
                      filteredStores.map((s) => (
                        <tr key={s.id} style={{ borderBottom: "1px solid #f3f4f6" }}>
                          <td style={{ padding: "0.9rem 1rem" }}>
                            <div style={{ fontWeight: 600, color: "#111827" }}>{s.name}</div>
                            <Link
                              href={`/storefront/${s.slug}`}
                              target="_blank"
                              style={{ fontSize: "0.78rem", color: "#4b5563", textDecoration: "none", display: "inline-flex", alignItems: "center", gap: "0.3rem" }}
                            >
                              <span>{s.slug}.merchantbazaar.com</span>
                            </Link>
                          </td>
                          <td style={{ padding: "0.9rem 1rem" }}>
                            <div style={{ fontWeight: 500, color: "#111827" }}>{s.seller_name}</div>
                            <div style={{ fontSize: "0.75rem", color: "#6b7280" }}>{s.seller_email}</div>
                          </td>
                          <td style={{ padding: "0.9rem 1rem", color: "#111827", fontVariantNumeric: "tabular-nums" }}>
                            {s.products_count}
                          </td>
                          <td style={{ padding: "0.9rem 1rem", color: "#111827", fontVariantNumeric: "tabular-nums" }}>
                            {s.orders_count}
                          </td>
                          <td style={{ padding: "0.9rem 1rem", color: "#111827", fontWeight: 600, fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }}>
                            PKR {(s.revenue ?? 0).toLocaleString()}
                          </td>
                          <td style={{ padding: "0.9rem 1rem" }}>
                            <span style={{
                              fontSize: "0.75rem",
                              fontWeight: 600,
                              padding: "0.2rem 0.6rem",
                              borderRadius: "9999px",
                              backgroundColor: s.status === "published" ? "#ecfdf5" : "#f3f4f6",
                              color: s.status === "published" ? "#065f46" : "#4b5563"
                            }}>
                              {s.status === "published" ? "Live" : "Draft"}
                            </span>
                          </td>
                          <td style={{ padding: "0.9rem 1rem" }}>
                            <select
                              aria-label={`Voice engine for ${s.slug}`}
                              data-testid={`admin-voice-mode-${s.slug}`}
                              value={s.voice_mode === "elevenlabs" ? "elevenlabs" : "pipeline"}
                              disabled={togglingId === s.id}
                              onChange={(e) =>
                                void handleChangeStoreVoiceMode(
                                  s.id,
                                  s.name,
                                  e.target.value === "elevenlabs" ? "elevenlabs" : "pipeline",
                                )
                              }
                              style={{
                                padding: "0.35rem 0.55rem",
                                borderRadius: "8px",
                                border: "1px solid #d1d5db",
                                fontSize: "0.78rem",
                                fontWeight: 600,
                                color: s.voice_mode === "elevenlabs" ? "#065f46" : "#111827",
                                backgroundColor: s.voice_mode === "elevenlabs" ? "#ecfdf5" : "#ffffff",
                                cursor: togglingId === s.id ? "wait" : "pointer",
                              }}
                            >
                              <option value="pipeline">Free Pipeline</option>
                              <option value="elevenlabs">ElevenLabs Realtime</option>
                            </select>
                          </td>
                          <td style={{ padding: "0.9rem 1rem", textAlign: "right" }}>
                            <button
                              type="button"
                              onClick={() => handleDeleteStore(s.id, s.name)}
                              disabled={deletingId === s.id}
                              title={`Delete ${s.name}`}
                              aria-label={`Delete ${s.name}`}
                              style={{
                                width: "32px",
                                height: "32px",
                                borderRadius: "6px",
                                border: "1px solid #e5e7eb",
                                backgroundColor: "#ffffff",
                                color: "#dc2626",
                                display: "inline-flex",
                                alignItems: "center",
                                justifyContent: "center",
                                cursor: "pointer"
                              }}
                            >
                              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                <polyline points="3 6 5 6 21 6" />
                                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                              </svg>
                            </button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              {/* Mobile Stacked Cards */}
              <div className="admin-mobile-cards" style={{ display: "none", flexDirection: "column", gap: "0.75rem" }}>
                {filteredStores.length === 0 ? (
                  <div style={{ padding: "2rem", textAlign: "center", color: "#9ca3af", fontSize: "0.875rem" }}>
                    No stores match your search query.
                  </div>
                ) : (
                  filteredStores.map((s) => (
                    <div key={s.id} style={{ padding: "1rem", borderRadius: "10px", border: "1px solid #e5e7eb", backgroundColor: "#f9fafb" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem", marginBottom: "0.5rem" }}>
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontWeight: 600, color: "#111827", fontSize: "0.95rem" }}>{s.name}</div>
                          <div style={{ fontSize: "0.76rem", color: "#6b7280", wordBreak: "break-all" }}>{s.slug}.merchantbazaar.com</div>
                        </div>
                        <span style={{
                          fontSize: "0.72rem",
                          fontWeight: 600,
                          padding: "0.2rem 0.55rem",
                          borderRadius: "9999px",
                          backgroundColor: s.status === "published" ? "#ecfdf5" : "#f3f4f6",
                          color: s.status === "published" ? "#065f46" : "#4b5563",
                          flexShrink: 0
                        }}>
                          {s.status === "published" ? "Live" : "Draft"}
                        </span>
                      </div>

                      <div style={{ fontSize: "0.8rem", color: "#4b5563", marginBottom: "0.5rem" }}>
                        Seller: {s.seller_name} ({s.seller_email})
                      </div>

                      <div style={{ marginBottom: "0.65rem", display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.5rem" }}>
                        <span style={{ fontSize: "0.75rem", color: "#6b7280", fontWeight: 600 }}>Voice Engine</span>
                        <select
                          aria-label={`Mobile voice engine for ${s.slug}`}
                          data-testid={`admin-mobile-voice-mode-${s.slug}`}
                          value={s.voice_mode === "elevenlabs" ? "elevenlabs" : "pipeline"}
                          disabled={togglingId === s.id}
                          onChange={(e) =>
                            void handleChangeStoreVoiceMode(
                              s.id,
                              s.name,
                              e.target.value === "elevenlabs" ? "elevenlabs" : "pipeline",
                            )
                          }
                          style={{
                            padding: "0.3rem 0.5rem",
                            borderRadius: "7px",
                            border: "1px solid #d1d5db",
                            fontSize: "0.76rem",
                            fontWeight: 600,
                            color: s.voice_mode === "elevenlabs" ? "#065f46" : "#111827",
                            backgroundColor: s.voice_mode === "elevenlabs" ? "#ecfdf5" : "#ffffff",
                          }}
                        >
                          <option value="pipeline">Free Pipeline</option>
                          <option value="elevenlabs">ElevenLabs Realtime</option>
                        </select>
                      </div>

                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem", paddingTop: "0.65rem", borderTop: "1px solid #e5e7eb" }}>
                        <div style={{ fontSize: "0.8rem", color: "#111827", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                          PKR {(s.revenue ?? 0).toLocaleString()} &bull; {s.orders_count} orders
                        </div>
                        <button
                          type="button"
                          onClick={() => handleDeleteStore(s.id, s.name)}
                          disabled={deletingId === s.id}
                          title={`Delete ${s.name}`}
                          aria-label={`Delete ${s.name}`}
                          style={{
                            width: "32px",
                            height: "32px",
                            borderRadius: "6px",
                            border: "1px solid #e5e7eb",
                            backgroundColor: "#ffffff",
                            color: "#dc2626",
                            display: "inline-flex",
                            alignItems: "center",
                            justifyContent: "center",
                            cursor: "pointer"
                          }}
                        >
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <polyline points="3 6 5 6 21 6" />
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                          </svg>
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {/* TAB 3: MERCHANTS */}
          {activeTab === "users" && (
            <div style={{ background: "#ffffff", borderRadius: "14px", border: "1px solid #e5e7eb", padding: "1.35rem" }}>
              <div style={{ marginBottom: "1.25rem" }}>
                <h2 style={{ fontSize: "1.125rem", fontWeight: 700, color: "#111827", margin: 0 }}>
                  Merchants
                </h2>
                <p style={{ fontSize: "0.825rem", color: "#6b7280", margin: "0.2rem 0 0 0" }}>
                  Registered merchant accounts across the platform
                </p>
              </div>

              <div className="admin-desktop-table" style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.875rem" }}>
                  <thead>
                    <tr style={{ borderBottom: "1px solid #e5e7eb", textAlign: "left", color: "#6b7280", fontSize: "0.75rem" }}>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>User</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Role</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Store</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Status</th>
                      <th style={{ padding: "0.75rem 1rem", fontWeight: 600 }}>Registered</th>
                      <th style={{ padding: "0.75rem 1rem", textAlign: "right", fontWeight: 600 }}>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u) => (
                      <tr key={u.id} style={{ borderBottom: "1px solid #f3f4f6" }}>
                        <td style={{ padding: "0.9rem 1rem" }}>
                          <div style={{ fontWeight: 600, color: "#111827" }}>{u.name}</div>
                          <div style={{ fontSize: "0.78rem", color: "#6b7280" }}>{u.email}</div>
                        </td>
                        <td style={{ padding: "0.9rem 1rem" }}>
                          <span style={{
                            fontSize: "0.72rem",
                            fontWeight: 600,
                            padding: "0.2rem 0.55rem",
                            borderRadius: "6px",
                            backgroundColor: "#f3f4f6",
                            color: "#374151",
                          }}>
                            {u.role}
                          </span>
                        </td>
                        <td style={{ padding: "0.9rem 1rem", color: "#111827", fontWeight: 500 }}>
                          {u.store_name || <span style={{ color: "#9ca3af" }}>No store linked</span>}
                        </td>
                        <td style={{ padding: "0.9rem 1rem" }}>
                          <span style={{
                            fontSize: "0.75rem",
                            fontWeight: 600,
                            padding: "0.2rem 0.55rem",
                            borderRadius: "9999px",
                            backgroundColor: u.is_active ? "#ecfdf5" : u.is_pending ? "#FEF3C7" : "#fee2e2",
                            color: u.is_active ? "#065f46" : u.is_pending ? "#92400E" : "#991b1b"
                          }}>
                            {u.is_active ? "Active" : u.is_pending ? "Waiting" : "Suspended"}
                          </span>
                        </td>
                        <td style={{ padding: "0.9rem 1rem", color: "#6b7280", fontSize: "0.8rem", fontVariantNumeric: "tabular-nums" }}>
                          {new Date(u.created_at).toLocaleDateString()}
                        </td>
                        <td style={{ padding: "0.9rem 1rem", textAlign: "right" }}>
                          <div style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
                            <button
                              type="button"
                              onClick={() => handleToggleUserStatus(u.id, u.is_active)}
                              disabled={togglingId === u.id || deletingId === u.id}
                              style={{
                                padding: "0.4rem 0.85rem",
                                borderRadius: "6px",
                                fontSize: "0.78rem",
                                fontWeight: 600,
                                border: u.is_active ? "1px solid #fca5a5" : "1px solid #E0A400",
                                backgroundColor: u.is_active ? "#ffffff" : "#F5B700",
                                color: u.is_active ? "#dc2626" : "#111827",
                                cursor: "pointer",
                                display: "inline-flex",
                                alignItems: "center",
                                gap: "0.4rem"
                              }}
                            >
                              {togglingId === u.id && <span className="mb-btn-spinner" aria-hidden="true" />}
                              <span>
                                {togglingId === u.id
                                  ? (u.is_active ? "Suspending..." : "Activating...")
                                  : (u.is_active ? "Suspend" : "Activate")}
                              </span>
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteUser(u.id, u.email)}
                              disabled={deletingId === u.id}
                              title={`Delete ${u.email}`}
                              aria-label={`Delete ${u.email}`}
                              style={{
                                width: "32px",
                                height: "32px",
                                borderRadius: "6px",
                                border: "1px solid #e5e7eb",
                                backgroundColor: "#ffffff",
                                color: "#dc2626",
                                display: "inline-flex",
                                alignItems: "center",
                                justifyContent: "center",
                                cursor: "pointer"
                              }}
                            >
                              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                <polyline points="3 6 5 6 21 6" />
                                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                              </svg>
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Mobile Stacked Merchant Cards */}
              <div className="admin-mobile-cards" style={{ display: "none", flexDirection: "column", gap: "0.75rem" }}>
                {users.map((u) => (
                  <div key={u.id} style={{ padding: "1rem", borderRadius: "10px", border: "1px solid #e5e7eb", backgroundColor: "#f9fafb" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem" }}>
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 600, color: "#111827", fontSize: "0.925rem" }}>{u.name}</div>
                        <div style={{ fontSize: "0.78rem", color: "#6b7280", wordBreak: "break-all" }}>{u.email}</div>
                      </div>
                      <span style={{
                        fontSize: "0.72rem",
                        fontWeight: 600,
                        padding: "0.2rem 0.55rem",
                        borderRadius: "9999px",
                        backgroundColor: u.is_active ? "#ecfdf5" : u.is_pending ? "#FEF3C7" : "#fee2e2",
                        color: u.is_active ? "#065f46" : u.is_pending ? "#92400E" : "#991b1b",
                        flexShrink: 0
                      }}>
                        {u.is_active ? "Active" : u.is_pending ? "Waiting" : "Suspended"}
                      </span>
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", fontSize: "0.78rem", color: "#4b5563", marginTop: "0.65rem", paddingTop: "0.6rem", borderTop: "1px solid #e5e7eb" }}>
                      <span>{u.store_name || "No store"}</span>
                      <div style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
                        <button
                          type="button"
                          onClick={() => handleToggleUserStatus(u.id, u.is_active)}
                          disabled={togglingId === u.id || deletingId === u.id}
                          style={{
                            padding: "0.35rem 0.75rem",
                            borderRadius: "6px",
                            fontSize: "0.75rem",
                            fontWeight: 600,
                            border: u.is_active ? "1px solid #fca5a5" : "1px solid #E0A400",
                            backgroundColor: u.is_active ? "#ffffff" : "#F5B700",
                            color: u.is_active ? "#dc2626" : "#111827",
                            cursor: "pointer",
                            display: "inline-flex",
                            alignItems: "center",
                            gap: "0.35rem"
                          }}
                        >
                          {togglingId === u.id && <span className="mb-btn-spinner" aria-hidden="true" />}
                          <span>
                            {togglingId === u.id
                              ? (u.is_active ? "Suspending..." : "Activating...")
                              : (u.is_active ? "Suspend" : "Activate")}
                          </span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteUser(u.id, u.email)}
                          disabled={deletingId === u.id}
                          title={`Delete ${u.email}`}
                          aria-label={`Delete ${u.email}`}
                          style={{
                            width: "30px",
                            height: "30px",
                            borderRadius: "6px",
                            border: "1px solid #e5e7eb",
                            backgroundColor: "#ffffff",
                            color: "#dc2626",
                            display: "inline-flex",
                            alignItems: "center",
                            justifyContent: "center",
                            cursor: "pointer"
                          }}
                        >
                          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <polyline points="3 6 5 6 21 6" />
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                          </svg>
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

        </main>
      </div>

      {/* In-App Delete Confirmation Modal */}
      {deleteConfirm && (
        <div
          onClick={() => {
            if (!deletingId) setDeleteConfirm(null);
          }}
          style={{
            position: "fixed",
            inset: 0,
            backgroundColor: "rgba(15, 23, 42, 0.5)",
            backdropFilter: "blur(4px)",
            WebkitBackdropFilter: "blur(4px)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 9999,
            padding: "1rem",
          }}
          role="dialog"
          aria-modal="true"
          aria-label="Confirm deletion"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              width: "100%",
              maxWidth: "360px",
              backgroundColor: "#FFFFFF",
              border: "1px solid #E5E7EB",
              borderRadius: "14px",
              padding: "1.35rem 1.5rem",
              boxShadow: "0 20px 44px -16px rgba(15, 23, 42, 0.25)",
            }}
          >
            <p style={{ fontSize: "0.95rem", fontWeight: 600, color: "#111827", lineHeight: 1.45, margin: "0 0 1.25rem 0" }}>
              {deleteConfirm.type === "store"
                ? "Are you sure you want to delete this store?"
                : "Are you sure you want to delete this merchant?"}
            </p>

            <div style={{ display: "flex", gap: "0.65rem", justifyContent: "flex-end" }}>
              <button
                type="button"
                onClick={() => setDeleteConfirm(null)}
                disabled={deletingId === deleteConfirm.id}
                style={{
                  padding: "0.55rem 1rem",
                  borderRadius: "8px",
                  border: "1px solid #E5E7EB",
                  backgroundColor: "#FFFFFF",
                  color: "#374151",
                  fontSize: "0.85rem",
                  fontWeight: 600,
                  cursor: "pointer",
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={deletingId === deleteConfirm.id}
                style={{
                  padding: "0.55rem 1.05rem",
                  borderRadius: "8px",
                  border: "1px solid #DC2626",
                  backgroundColor: "#DC2626",
                  color: "#FFFFFF",
                  fontSize: "0.85rem",
                  fontWeight: 600,
                  cursor: "pointer",
                }}
              >
                {deletingId === deleteConfirm.id ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}

      <style jsx global>{`
        @media (max-width: 1120px) {
          .admin-kpi-grid {
            grid-template-columns: repeat(2, 1fr) !important;
          }
          .admin-overview-split {
            grid-template-columns: 1fr !important;
          }
        }
        @media (max-width: 900px) {
          .admin-sidebar {
            transform: translateX(-100%);
          }
          .admin-main-wrapper {
            margin-left: 0 !important;
          }
          .admin-hamburger {
            display: block !important;
          }
          .admin-sidebar-close {
            display: block !important;
          }
          .admin-main-wrapper main {
            padding: 1.15rem 1rem !important;
          }
        }
        @media (max-width: 768px) {
          .admin-desktop-table {
            display: none !important;
          }
          .admin-mobile-cards {
            display: flex !important;
          }
        }
        @media (max-width: 480px) {
          .admin-kpi-grid {
            grid-template-columns: 1fr !important;
          }
        }
      `}</style>
    </div>
  );
}
