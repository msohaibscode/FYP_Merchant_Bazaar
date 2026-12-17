"use client";

import React from "react";
import Link from "next/link";
import { useAuthModal } from "@/context/AuthModalContext";
import { useAuth } from "@/context/AuthContext";
import { useReducedMotion } from "@/hooks/useReducedMotion";

const HERO_LINE_PRIMARY = ["Launch", "Your", "Store", "with"];
const HERO_LINE_ACCENT = ["AI", "That", "Sells", "Smarter."];

const HIGHLIGHTS = [
  {
    value: "AI Agents",
    label: "Autonomous Voice Sales",
  },
  {
    value: "Custom URL",
    label: "Dedicated Storefront Subdomain",
  },
  {
    value: "Zero-Touch",
    label: "Instant Cart & Order Tracking",
  },
];

export default function HeroSection() {
  const { openSignUp } = useAuthModal();
  const { isAuthenticated, isAdmin } = useAuth();
  const reducedMotion = useReducedMotion();

  const totalPrimary = HERO_LINE_PRIMARY.length;

  return (
    <section className="mb-hero-grid-stage">
      {/* Architectural grid + subtle intersection dots + calm hero-only line pulses */}
      <div className="mb-hero-grid-bg" aria-hidden="true">
        {!reducedMotion && (
          <>
            <span className="mb-grid-pulse mb-pulse-h1" />
            <span className="mb-grid-pulse mb-pulse-h2" />
            <span className="mb-grid-pulse-v mb-pulse-v1" />
            <span className="mb-grid-pulse-v mb-pulse-v2" />
          </>
        )}
      </div>

      <div className="mb-hero-center">
        {/* Centered Headline with per-word-crossfade */}
        <h1 className="mb-hero-title-center" aria-label="Launch Your Store with AI That Sells Smarter.">
          {HERO_LINE_PRIMARY.map((word, idx) => (
            <React.Fragment key={`p-${word}-${idx}`}>
              <span
                className={reducedMotion ? "mb-word-reveal-reduced" : "mb-word-reveal"}
                style={{ animationDelay: reducedMotion ? "0ms" : `${idx * 65}ms` }}
              >
                {word}
              </span>{" "}
            </React.Fragment>
          ))}
          <span className="mb-hero-title-accent">
            {HERO_LINE_ACCENT.map((word, idx) => (
              <React.Fragment key={`a-${word}-${idx}`}>
                <span
                  className={reducedMotion ? "mb-word-reveal-reduced" : "mb-word-reveal"}
                  style={{
                    animationDelay: reducedMotion ? "0ms" : `${(totalPrimary + idx) * 65}ms`,
                  }}
                >
                  {word}
                </span>
                {idx < HERO_LINE_ACCENT.length - 1 ? " " : ""}
              </React.Fragment>
            ))}
          </span>
        </h1>

        {/* Clean Monospace Subtitle */}
        <p
          className="mb-hero-mono-sub mb-hero-fade"
          style={{ animationDelay: reducedMotion ? "0ms" : "320ms" }}
        >
          Autonomous voice sales agents that guide shoppers and close orders
        </p>

        {/* Centered Elevated 3-Column Window Card */}
        <div
          className="mb-hero-window-card mb-hero-fade"
          style={{ animationDelay: reducedMotion ? "0ms" : "360ms" }}
        >
          <div className="mb-window-dots" aria-hidden="true">
            <span className="dot-red" />
            <span className="dot-yellow" />
            <span className="dot-green" />
          </div>

          <div className="mb-window-metrics-grid">
            {HIGHLIGHTS.map((item) => (
              <div key={item.value} className="mb-window-metric-col">
                <div className="mb-window-metric-val">{item.value}</div>
                <div className="mb-window-metric-lbl">{item.label}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Single Centered Golden Yellow CTA */}
        <div
          className="mb-hero-cta-wrap mb-hero-fade"
          style={{ animationDelay: reducedMotion ? "0ms" : "440ms" }}
        >
          {isAuthenticated ? (
            <Link
              href={isAdmin ? "/admin/dashboard" : "/dashboard"}
              className="mb-btn-primary mb-btn-hero"
            >
              <span>{isAdmin ? "Super Admin Console" : "Open Seller Console"}</span>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <polyline points="9 18 15 12 9 6" />
              </svg>
            </Link>
          ) : (
            <button
              type="button"
              onClick={openSignUp}
              className="mb-btn-primary mb-btn-hero"
            >
              <span>Create Your Store</span>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <polyline points="9 18 15 12 9 6" />
              </svg>
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
