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
        setStatusMessage("Your account is still waiting for Super Admin approval.");
      }
    } catch {
      if (manual) {
        setStatusMessage("Unable to check status right now. Please try again.");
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
  }, [user, isLoading, isAdmin, router, checkApprovalStatus]);

  return (
    <div style={{
      minHeight: "100dvh",
      backgroundColor: "#F8FAFC",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      padding: "1.5rem",
      fontFamily: "var(--font-jakarta), var(--font-inter), sans-serif",
    }}>
      <div style={{
        width: "100%",
        maxWidth: "480px",
        backgroundColor: "#FFFFFF",
        border: "1px solid #E5E7EB",
        borderRadius: "20px",
        padding: "2.25rem 2rem",
        textAlign: "center",
        boxShadow: "0 20px 44px -18px rgba(15, 23, 42, 0.1)",
      }}>
        <Link href="/" style={{ display: "inline-flex", alignItems: "center", gap: "0.55rem", textDecoration: "none", marginBottom: "1.5rem" }}>
          <Image src="/brand-logo.png" alt="Merchant Bazaar" width={66} height={44} style={{ width: "auto", height: "42px", objectFit: "contain" }} unoptimized />
          <span style={{ fontSize: "1.25rem", fontWeight: 700, color: "#111827", letterSpacing: "-0.025em" }}>
            Merchant<span style={{ color: "#F5B700" }}>Bazaar</span>
          </span>
        </Link>

        <div style={{
          display: "inline-flex",
          alignItems: "center",
          gap: "0.45rem",
          padding: "0.3rem 0.85rem",
          borderRadius: "9999px",
          backgroundColor: "#FEF3C7",
          color: "#92400E",
          fontSize: "0.78rem",
          fontWeight: 600,
          marginBottom: "1rem",
        }}>
          <span style={{ width: "7px", height: "7px", borderRadius: "50%", backgroundColor: "#F5B700" }} />
          <span>Waiting for Admin Approval</span>
        </div>

        <h1 style={{ fontSize: "1.5rem", fontWeight: 700, color: "#111827", margin: "0 0 0.65rem 0", letterSpacing: "-0.02em" }}>
          Your store account is under review
        </h1>

        <p style={{ fontSize: "0.925rem", lineHeight: 1.6, color: "#4B5563", margin: "0 0 1.25rem 0" }}>
          Your merchant registration has been received. Once the Super Admin activates your account, you will receive an email confirmation and your Seller Dashboard will open automatically.
        </p>

        {profile && (
          <div style={{
            backgroundColor: "#F8FAFC",
            border: "1px solid #E5E7EB",
            borderRadius: "12px",
            padding: "0.9rem 1rem",
            marginBottom: "1.35rem",
            textAlign: "left",
            fontSize: "0.84rem",
            color: "#374151",
          }}>
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.35rem" }}>
              <span style={{ color: "#6B7280" }}>Account</span>
              <span style={{ fontWeight: 600, color: "#111827" }}>{profile.email}</span>
            </div>
            {profile.store && (
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span style={{ color: "#6B7280" }}>Storefront</span>
                <span style={{ fontWeight: 600, color: "#111827" }}>{profile.store.name}</span>
              </div>
            )}
          </div>
        )}

        {statusMessage && (
          <div style={{
            padding: "0.65rem 0.9rem",
            borderRadius: "8px",
            backgroundColor: "#FFFBEB",
            border: "1px solid #FDE68A",
            color: "#92400E",
            fontSize: "0.825rem",
            marginBottom: "1rem",
          }}>
            {statusMessage}
          </div>
        )}

        <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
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
            }}
          >
            {checking ? "Checking approval..." : "Check Approval Status"}
          </button>

          <button
            type="button"
            onClick={logout}
            style={{
              width: "100%",
              height: "42px",
              borderRadius: "10px",
              backgroundColor: "#FFFFFF",
              border: "1px solid #E5E7EB",
              color: "#374151",
              fontWeight: 500,
              fontSize: "0.875rem",
              cursor: "pointer",
            }}
          >
            Sign Out
          </button>
        </div>
      </div>
    </div>
  );
}
