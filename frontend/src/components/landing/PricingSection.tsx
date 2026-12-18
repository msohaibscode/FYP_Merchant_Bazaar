"use client";

import React, { useState } from "react";
import { useAuthModal } from "@/context/AuthModalContext";

export default function PricingSection() {
  const { openSignUp } = useAuthModal();
  const [currency, setCurrency] = useState<"USD" | "PKR">("USD");

  const plans = [
    {
      id: "starter",
      name: "Starter Merchant",
      badge: "Free forever",
      priceUSD: "$0",
      pricePKR: "Rs 0",
      period: "/ forever",
      description:
        "For independent sellers and startups launching their first branded digital storefront.",
      features: [
        "1 branded digital storefront",
        "Dedicated store URL (.merchantbazaar.com)",
        "Up to 25 products and stock variants",
        "Seller console and order tracking",
        "Guest cart and checkout flow",
        "Community documentation access",
      ],
      popular: false,
      buttonText: "Start free store",
    },
    {
      id: "pro",
      name: "Pro Merchant",
      badge: "Recommended",
      priceUSD: "$29",
      pricePKR: "Rs 7,999",
      period: "/ month",
      description:
        "For growing retail brands that need unlimited catalog capacity and full customization.",
      features: [
        "Everything in Starter, plus:",
        "Unlimited products and categories",
        "Custom brand themes and color palettes",
        "Cloudinary media asset hosting",
        "Draft-to-live publishing controls",
        "Revenue and order analytics",
        "Priority merchant support",
      ],
      popular: true,
      buttonText: "Launch pro store",
    },
    {
      id: "enterprise",
      name: "Enterprise",
      badge: "Multi-store",
      priceUSD: "$99",
      pricePKR: "Rs 24,999",
      period: "/ month",
      description:
        "For high-volume retail networks, multi-brand operators, and custom integrations.",
      features: [
        "Everything in Pro, plus:",
        "Multiple storefronts management",
        "Custom domain mapping support",
        "Dedicated onboarding assistance",
        "Custom inventory and order exports",
        "Role-based admin governance",
        "24/7 SLA support channel",
      ],
      popular: false,
      buttonText: "Get enterprise access",
    },
  ];

  return (
    <section id="pricing" className="pricing-section">
      <div className="pricing-container">
        <div className="pricing-header">
          <div className="pricing-badge">
            <span>Transparent plans</span>
          </div>
          <h2 className="pricing-title">Simple, scale-ready pricing</h2>
          <p className="pricing-subtitle">
            Everything you need to launch, customize, and operate your storefront with zero hidden fees.
          </p>

          <div className="pricing-toggle-wrap" role="group" aria-label="Currency switcher">
            <button
              type="button"
              onClick={() => setCurrency("USD")}
              className={`pricing-toggle-btn ${currency === "USD" ? "active" : ""}`}
            >
              USD ($)
            </button>
            <button
              type="button"
              onClick={() => setCurrency("PKR")}
              className={`pricing-toggle-btn ${currency === "PKR" ? "active" : ""}`}
            >
              PKR (Rs)
              <span className="pricing-toggle-discount">Local</span>
            </button>
          </div>
        </div>

        <div className="pricing-grid">
          {plans.map((p) => {
            const price = currency === "USD" ? p.priceUSD : p.pricePKR;
            return (
              <div
                key={p.id}
                className={`pricing-card ${p.popular ? "popular" : ""}`}
              >
                <div className="pricing-card-header">
                  <h3 className="pricing-plan-name">{p.name}</h3>
                  <span className={`pricing-plan-badge ${p.popular ? "popular" : ""}`}>
                    {p.badge}
                  </span>
                </div>

                <div className="pricing-price-wrap">
                  <span className="pricing-price-amt">{price}</span>
                  <span className="pricing-price-period">{p.period}</span>
                </div>

                <p className="pricing-plan-desc">{p.description}</p>

                <ul className="pricing-features-list">
                  {p.features.map((feat, idx) => (
                    <li key={idx} className="pricing-feature-item">
                      <div className="pricing-feature-icon">
                        <svg
                          width="12"
                          height="12"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2.5"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <polyline points="20 6 9 17 4 12" />
                        </svg>
                      </div>
                      <span>{feat}</span>
                    </li>
                  ))}
                </ul>

                <button
                  type="button"
                  onClick={openSignUp}
                  className={`pricing-card-btn ${p.popular ? "primary" : "secondary"}`}
                >
                  {p.buttonText}
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
