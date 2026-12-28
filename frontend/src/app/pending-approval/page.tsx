"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import api from "@/lib/api";

interface ProfileInfo {
  name: string;
  email: string;
  is_active: boolean;
  is_pending?: boolean;
  store?: {
    name: string;
    slug: string;
  } | null;
}

export default function PendingApprovalPage() {
  const router = useRouter();
  const { user, isLoading, isAdmin, logout } = useAuth();
  const [profile, setProfile] = useState<ProfileInfo | null>(null);
  const [checking, setChecking] = useState(true);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const checkApprovalStatus = useCallback(async (manual = false) => {
    try {
      if (manual) {
        setChecking(true);
        setStatusMessage(null);
      }
      const res = await api.get("/auth/me");
      setProfile(res.data);
      if (res.data?.is_active) {
        router.replace("/dashboard");
        return;
      }
      if (manual) {
        const suspended = res.data?.is_pending === false;
        setStatusMessage(
          suspended
            ? "Your account is still suspended. Once the Super Admin reactivates it, your dashboard will open automatically."
            : "Still awaiting Super Admin approval. You will receive an email once activated."
        );
      }
    } catch {
      if (manual) {
        setStatusMessage("Unable to verify status right now. Please try again.");
      }
    } finally {
      setChecking(false);
    }
  }, [router]);

  useEffect(() => {
    if (isLoading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (isAdmin) {
      router.replace("/admin/dashboard");
      return;
    }
    checkApprovalStatus(false);

    const interval = setInterval(() => {
      if (document.visibilityState === "visible") {
        checkApprovalStatus(false);
      }
    }, 5000);

    const handleFocus = () => checkApprovalStatus(false);
    window.addEventListener("focus", handleFocus);

    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", handleFocus);
    };
  }, [user, isLoading, isAdmin, router, checkApprovalStatus]);

  return (
    <div style={{
      minHeight: "100dvh",
      backgroundColor: "#F8FAFC",
      display: "flex",
      flexDirection: "column",
      fontFamily: "var(--font-jakarta), var(--font-inter), sans-serif",
    }}>
      {/* Quiet Top Bar */}
      <header style={{
        backgroundColor: "#FFFFFF",
        borderBottom: "1px solid #E5E7EB",
        padding: "0.85rem 1.75rem",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
      }}>
        <Link href="/" style={{ display: "inline-flex", alignItems: "center", gap: "0.55rem", textDecoration: "none" }}>
          <Image src="/brand-logo.png" alt="Merchant Bazaar" width={60} height={40} style={{ width: "auto", height: "38px", objectFit: "contain" }} unoptimized />
          <span style={{ fontSize: "1.15rem", fontWeight: 700, color: "#111827", letterSpacing: "-0.025em" }}>
            Merchant<span style={{ color: "#F5B700" }}>Bazaar</span>
          </span>
        </Link>

        <button
          type="button"
          onClick={logout}
          style={{
            padding: "0.45rem 0.9rem",
            borderRadius: "8px",
            border: "1px solid #E5E7EB",
            backgroundColor: "#FFFFFF",
            color: "#374151",
            fontSize: "0.825rem",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          Sign Out
        </button>
      </header>

      {/* Main Content */}
      <main style={{
        flex: 1,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "2rem 1.25rem",
      }}>
        {(() => {
          const isSuspended = Boolean(profile && !profile.is_active && profile.is_pending === false);
          return (
            <div style={{
              width: "100%",
              maxWidth: "520px",
              backgroundColor: "#FFFFFF",
              border: isSuspended ? "1px solid #FECACA" : "1px solid #E5E7EB",
              borderRadius: "16px",
              padding: "2rem",
            }}>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "1rem" }}>
                <span style={{
                  width: "8px",
                  height: "8px",
                  borderRadius: "50%",
                  backgroundColor: isSuspended ? "#DC2626" : "#F5B700",
                }} />
                <span style={{
                  fontSize: "0.8125rem",
                  fontWeight: 600,
                  color: isSuspended ? "#B91C1C" : "#4B5563",
                }}>
                  {isSuspended ? "Account suspended" : "Pending admin approval"}
                </span>
              </div>

              <h1 style={{ fontSize: "1.5rem", fontWeight: 700, color: "#111827", margin: "0 0 0.5rem 0", letterSpacing: "-0.02em" }}>
                {isSuspended ? "Your merchant account is suspended" : "Your store account is under review"}
              </h1>

              <p style={{ fontSize: "0.9rem", lineHeight: 1.6, color: "#4B5563", margin: "0 0 1.5rem 0" }}>
                {isSuspended
                  ? "Your account has been suspended by the Super Admin. Please wait until the Super Admin reactivates your account, and your Seller Dashboard will open automatically."
                  : "Your registration is complete. Once the Super Admin activates your account, we will send an email confirmation and unlock your Seller Dashboard."}
              </p>

              {isSuspended ? (
                <div style={{
                  padding: "1rem",
                  borderRadius: "12px",
                  backgroundColor: "#FEF2F2",
                  border: "1px solid #FECACA",
                  marginBottom: "1.25rem",
                  fontSize: "0.85rem",
                  color: "#991B1B",
                  lineHeight: 1.55,
                }}>
                  Your storefront and seller console are temporarily paused until your account is reactivated by the Super Admin.
                </div>
              ) : (
                <div style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "0.65rem",
                  padding: "1rem",
                  borderRadius: "12px",
                  backgroundColor: "#F8FAFC",
                  border: "1px solid #E5E7EB",
                  marginBottom: "1.25rem",
                  fontSize: "0.84rem",
                }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", color: "#111827", fontWeight: 600 }}>
                    <span style={{ width: "18px", height: "18px", borderRadius: "50%", backgroundColor: "#ecfdf5", color: "#065f46", display: "inline-flex", alignItems: "center", justifyContent: "center", fontSize: "0.7rem" }}>
                      &#10003;
                    </span>
                    <span>Storefront details submitted</span>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", color: "#111827", fontWeight: 600 }}>
                    <span style={{ width: "18px", height: "18px", borderRadius: "50%", backgroundColor: "#FEF3C7", color: "#92400E", display: "inline-flex", alignItems: "center", justifyContent: "center", fontSize: "0.7rem" }}>
                      2
                    </span>
                    <span>Super Admin verification in progress</span>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", color: "#6B7280" }}>
                    <span style={{ width: "18px", height: "18px", borderRadius: "50%", backgroundColor: "#F3F4F6", color: "#6B7280", display: "inline-flex", alignItems: "center", justifyContent: "center", fontSize: "0.7rem" }}>
                      3
                    </span>
                    <span>Seller Dashboard access unlocked via email</span>
                  </div>
                </div>
              )}

              {profile && (
                <div style={{
                  display: "grid",
                  gridTemplateColumns: "1fr 1fr",
                  gap: "0.75rem",
                  padding: "0.85rem 1rem",
                  borderRadius: "10px",
                  border: "1px solid #E5E7EB",
                  marginBottom: "1.25rem",
                  fontSize: "0.825rem",
                }}>
                  <div>
                    <div style={{ color: "#6B7280", marginBottom: "0.15rem" }}>Account</div>
                    <div style={{ fontWeight: 600, color: "#111827", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {profile.email}
                    </div>
                  </div>
                  <div>
                    <div style={{ color: "#6B7280", marginBottom: "0.15rem" }}>Storefront</div>
                    <div style={{ fontWeight: 600, color: "#111827", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {profile.store?.name || "Pending"}
                    </div>
                  </div>
                </div>
              )}

              {statusMessage && (
                <div style={{
                  padding: "0.65rem 0.9rem",
                  borderRadius: "8px",
                  backgroundColor: isSuspended ? "#FEF2F2" : "#F8FAFC",
                  border: isSuspended ? "1px solid #FECACA" : "1px solid #E5E7EB",
                  color: isSuspended ? "#991B1B" : "#374151",
                  fontSize: "0.825rem",
                  marginBottom: "1rem",
                }}>
                  {statusMessage}
                </div>
              )}

              <button
                type="button"
                onClick={() => checkApprovalStatus(true)}
                disabled={checking}
                style={{
                  width: "100%",
                  height: "44px",
                  borderRadius: "10px",
                  backgroundColor: "#F5B700",
                  border: "1px solid #E0A400",
                  color: "#111827",
                  fontWeight: 600,
                  fontSize: "0.9rem",
                  cursor: "pointer",
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "0.5rem",
                }}
              >
                {checking && <span className="mb-btn-spinner" aria-hidden="true" />}
                <span>
                  {checking
                    ? "Checking status..."
                    : isSuspended
                      ? "Check account status"
                      : "Check approval status"}
                </span>
              </button>
            </div>
          );
        })()}
      </main>
    </div>
  );
}
