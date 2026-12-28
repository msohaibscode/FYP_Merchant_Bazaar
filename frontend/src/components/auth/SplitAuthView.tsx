"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import api from "@/lib/api";

interface SplitAuthViewProps {
  initialMode?: "signin" | "signup";
  onClose?: () => void;
  onSwitchMode?: (mode: "signin" | "signup") => void;
}

export default function SplitAuthView({
  initialMode = "signin",
  onClose,
  onSwitchMode,
}: SplitAuthViewProps) {
  const router = useRouter();
  const { login } = useAuth();

  const [mode, setMode] = useState<"signin" | "signup">(initialMode);

  // Sign In fields
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");

  // Sign Up fields
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [storeName, setStoreName] = useState("");
  const [storeSlug, setStoreSlug] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setMode(initialMode);
    setError(null);
  }, [initialMode]);

  const handleSwitch = (newMode: "signin" | "signup") => {
    setMode(newMode);
    setError(null);
    if (onSwitchMode) onSwitchMode(newMode);
  };

  const handleStoreNameChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = e.target.value;
    setStoreName(val);
    const suggested = val
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
    setStoreSlug(suggested);
  };

  const handleSlugChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const clean = e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "");
    setStoreSlug(clean);
  };

  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!loginEmail.trim() || !loginPassword) {
      setError("Please provide both email and password.");
      return;
    }

    setLoading(true);
    try {
      const res = await api.post("/auth/login", {
        email: loginEmail.trim(),
        password: loginPassword,
      });

      const { access_token, role, user } = res.data;
      login(access_token);
      if (onClose) onClose();

      if (role === "admin") {
        router.push("/admin/dashboard");
      } else if (user && user.is_active === false) {
        router.push("/pending-approval");
      } else {
        router.push("/dashboard");
      }
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      if (typeof detail === "string") {
        setError(detail);
      } else {
        setError("Invalid email address or password. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSignupSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!name.trim() || !email.trim() || !password || !storeName.trim() || !storeSlug.trim()) {
      setError("Please fill in all required fields.");
      return;
    }

    if (password.length < 6) {
      setError("Password must be at least 6 characters long.");
      return;
    }

    const cleanSlug = storeSlug
      .trim()
      .toLowerCase()
      .replace(/^-+|-+$/g, "")
      .replace(/-+/g, "-");

    if (cleanSlug.length < 2) {
      setError("Store subdomain must be at least 2 characters long.");
      return;
    }

    setLoading(true);
    try {
      const res = await api.post("/auth/register", {
        name: name.trim(),
        email: email.trim(),
        password,
        store_name: storeName.trim(),
        store_slug: cleanSlug,
      });

      const { access_token, user } = res.data;
      login(access_token);
      if (onClose) onClose();
      if (user && user.is_active === false) {
        router.push("/pending-approval");
      } else {
        router.push("/dashboard");
      }
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      if (typeof detail === "string") {
        setError(detail);
      } else if (Array.isArray(detail)) {
        setError(detail.map((d: any) => d.msg).join(", "));
      } else {
        setError("Registration failed. Please check your details and try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mb-split-auth">
      {/* Crisp sweeping top-center golden curve (unclipped across split) */}
      <svg
        className="mb-split-curve-divider"
        viewBox="0 0 180 520"
        fill="none"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path d="M120 0C55 110 20 250 38 420C10 240 28 105 88 0H120Z" fill="#F5B700" fillOpacity="0.45" />
        <path d="M92 0C36 95 14 215 24 340C4 210 18 95 66 0H92Z" fill="#FDE047" fillOpacity="0.55" />
      </svg>

      {/* Left Side: Bright Frosted Studio Image with MERCHANT BAZAAR Overlay */}
      <div className="mb-split-visual">
        <Image
          src="/auth-showcase.jpg"
          alt="Merchant Bazaar curated products showcase"
          fill
          sizes="(max-width: 900px) 100vw, 50vw"
          className="mb-split-bg-img"
          priority
        />
        <div className="mb-split-scrim" />
        {/* Crisp bottom-left golden corner wave */}
        <svg
          className="mb-split-curve-bl"
          viewBox="0 0 260 180"
          fill="none"
          aria-hidden="true"
        >
          <path d="M0 40C70 115 160 155 260 180H0V40Z" fill="#F5B700" fillOpacity="0.88" />
          <path d="M0 95C55 135 120 162 200 180H0V95Z" fill="#FCD34D" fillOpacity="0.65" />
        </svg>
        <div className="mb-split-overlay-content">
          <h1 className="mb-split-brand-title">
            <span className="mb-split-brand-dark">MERCHANT</span>
            <span className="mb-split-brand-gold">BAZAAR</span>
          </h1>
          <div className="mb-split-brand-divider" aria-hidden="true" />
          <p className="mb-split-brand-sub">
            Your <strong>branded</strong> digital storefront, built to sell from day one.
          </p>
        </div>
      </div>

      {/* Right Side: Light Backdrop with Crisp Gold Curves & Floating White Card */}
      <div className="mb-split-form-panel">
        {/* Crisp top-left golden corner wave (mobile balance) */}
        <svg
          className="mb-split-curve-tl"
          viewBox="0 0 220 220"
          fill="none"
          aria-hidden="true"
        >
          <path d="M0 175C45 85 110 32 205 0H0V175Z" fill="#F5B700" fillOpacity="0.92" />
          <path d="M0 115C35 58 85 22 150 0H0V115Z" fill="#FDE047" fillOpacity="0.5" />
        </svg>
        {/* Crisp bottom-right golden corner wave */}
        <svg
          className="mb-split-curve-br"
          viewBox="0 0 220 220"
          fill="none"
          aria-hidden="true"
        >
          <path d="M220 45C175 135 110 188 15 220H220V45Z" fill="#F5B700" fillOpacity="0.92" />
          <path d="M220 105C185 162 135 198 70 220H220V105Z" fill="#FDE047" fillOpacity="0.5" />
        </svg>
        <div className="mb-split-top-bar">
          {onClose ? (
            <button
              type="button"
              onClick={onClose}
              className="mb-split-close-btn mb-split-close-icon-only"
              aria-label="Close"
              title="Close"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <line x1="18" y1="6" x2="6" y2="18" />
                <line x1="6" y1="6" x2="18" y2="18" />
              </svg>
            </button>
          ) : (
            <Link href="/" className="mb-split-close-btn">
              Back to home
            </Link>
          )}
        </div>

        <div className="mb-split-card">
          <div className="mb-split-form-wrap">
            <div className="mb-split-tabs" role="tablist" aria-label="Authentication mode">
              <button
                type="button"
                role="tab"
                aria-selected={mode === "signup"}
                onClick={() => handleSwitch("signup")}
                className={`mb-split-tab ${mode === "signup" ? "active" : ""}`}
              >
                Create Your Store
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "signin"}
                onClick={() => handleSwitch("signin")}
                className={`mb-split-tab ${mode === "signin" ? "active" : ""}`}
              >
                Sign In
              </button>
            </div>

            <div className={`mb-split-form-body ${mode === "signin" ? "mb-split-form-body--signin" : ""}`}>
              <div className="mb-split-form-header">
                <h2>
                  {mode === "signup" ? "Create your merchant store" : "Sign in to your store"}
                </h2>
                <p>
                  {mode === "signup"
                    ? "Enter your details to claim your storefront subdomain and open your seller console."
                    : "Access your dashboard, products, and incoming customer orders."}
                </p>
              </div>

              {error && (
                <div className="alert alert-error" style={{ marginBottom: "1rem" }}>
                  {error}
                </div>
              )}

              {mode === "signin" ? (
                <form onSubmit={handleLoginSubmit} className="mb-split-form">
                  <div className="form-group">
                    <label className="form-label" htmlFor="split-login-email">
                      Email address
                    </label>
                    <div className="mb-input-with-icon">
                      <span className="mb-input-icon" aria-hidden="true">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                          <rect x="2" y="4" width="20" height="16" rx="2" />
                          <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
                        </svg>
                      </span>
                      <input
                        id="split-login-email"
                        type="email"
                        className="form-input"
                        placeholder="you@brand.com"
                        value={loginEmail}
                        onChange={(e) => setLoginEmail(e.target.value)}
                        disabled={loading}
                        required
                      />
                    </div>
                  </div>

                  <div className="form-group">
                    <label className="form-label" htmlFor="split-login-password">
                      Password
                    </label>
                    <div className="mb-input-with-icon">
                      <span className="mb-input-icon" aria-hidden="true">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                          <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                          <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                        </svg>
                      </span>
                      <input
                        id="split-login-password"
                        type="password"
                        className="form-input"
                        placeholder="Enter your password"
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        disabled={loading}
                        required
                      />
                    </div>
                  </div>

                  <button
                    type="submit"
                    className="mb-btn-primary"
                    style={{ width: "100%", marginTop: "0.35rem" }}
                    disabled={loading}
                  >
                    {loading && <span className="mb-btn-spinner" aria-hidden="true" />}
                    <span>{loading ? "Signing in..." : "Sign in to Dashboard"}</span>
                  </button>
                </form>
              ) : (
                <form onSubmit={handleSignupSubmit} className="mb-split-form">
                  <div className="mb-split-row-2">
                    <div className="form-group">
                      <label className="form-label" htmlFor="split-signup-name">
                        Full name
                      </label>
                      <div className="mb-input-with-icon">
                        <span className="mb-input-icon" aria-hidden="true">
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" />
                            <circle cx="12" cy="7" r="4" />
                          </svg>
                        </span>
                        <input
                          id="split-signup-name"
                          type="text"
                          className="form-input"
                          placeholder="Ali Khan"
                          value={name}
                          onChange={(e) => setName(e.target.value)}
                          disabled={loading}
                          required
                        />
                      </div>
                    </div>

                    <div className="form-group">
                      <label className="form-label" htmlFor="split-signup-email">
                        Email address
                      </label>
                      <div className="mb-input-with-icon">
                        <span className="mb-input-icon" aria-hidden="true">
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                            <rect x="2" y="4" width="20" height="16" rx="2" />
                            <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
                          </svg>
                        </span>
                        <input
                          id="split-signup-email"
                          type="email"
                          className="form-input"
                          placeholder="ali@brand.com"
                          value={email}
                          onChange={(e) => setEmail(e.target.value)}
                          disabled={loading}
                          required
                        />
                      </div>
                    </div>
                  </div>

                  <div className="form-group">
                    <label className="form-label" htmlFor="split-signup-password">
                      Password
                    </label>
                    <div className="mb-input-with-icon">
                      <span className="mb-input-icon" aria-hidden="true">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                          <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                          <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                        </svg>
                      </span>
                      <input
                        id="split-signup-password"
                        type="password"
                        className="form-input"
                        placeholder="Minimum 8 characters"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        disabled={loading}
                        required
                        minLength={6}
                      />
                    </div>
                  </div>

                  <div className="form-group">
                    <label className="form-label" htmlFor="split-signup-store">
                      Store name
                    </label>
                    <div className="mb-input-with-icon">
                      <span className="mb-input-icon" aria-hidden="true">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                          <path d="m2 7 4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7" />
                          <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8" />
                          <path d="M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4" />
                          <path d="M2 7h20" />
                          <path d="M22 7v3a2 2 0 0 1-2 2v0a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 16 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 12 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 8 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 4 12v0a2 2 0 0 1-2-2V7" />
                        </svg>
                      </span>
                      <input
                        id="split-signup-store"
                        type="text"
                        className="form-input"
                        placeholder="Khaas Studio"
                        value={storeName}
                        onChange={handleStoreNameChange}
                        disabled={loading}
                        required
                      />
                    </div>
                  </div>

                  <div className="form-group">
                    <label className="form-label" htmlFor="split-signup-slug">
                      Storefront URL
                    </label>
                    <div className="slug-input-group">
                      <div className="mb-input-with-icon mb-slug-input-wrap">
                        <span className="mb-input-icon" aria-hidden="true">
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
                            <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
                          </svg>
                        </span>
                        <input
                          id="split-signup-slug"
                          type="text"
                          className="form-input slug-field"
                          placeholder="khaas-studio"
                          value={storeSlug}
                          onChange={handleSlugChange}
                          disabled={loading}
                          required
                        />
                      </div>
                      <span className="slug-suffix">.merchantbazaar.com</span>
                    </div>
                  </div>

                  <button
                    type="submit"
                    className="mb-btn-primary"
                    style={{ width: "100%", marginTop: "0.35rem" }}
                    disabled={loading}
                  >
                    {loading && <span className="mb-btn-spinner" aria-hidden="true" />}
                    <span>{loading ? "Creating your store..." : "Create My Store"}</span>
                  </button>
                </form>
              )}

              <p className="mb-split-footer-note">
                {mode === "signup" ? "Already have a merchant store?" : "New to Merchant Bazaar?"}{" "}
                <button
                  type="button"
                  onClick={() => handleSwitch(mode === "signup" ? "signin" : "signup")}
                  className="mb-split-switch-link"
                >
                  {mode === "signup" ? "Sign in here" : "Create your store"}
                </button>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
