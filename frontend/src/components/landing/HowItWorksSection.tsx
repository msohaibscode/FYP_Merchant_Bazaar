"use client";

import React from "react";

const STEPS = [
  {
    number: "01",
    title: "Create your store",
    description:
      "Register a merchant account and claim your isolated storefront URL like yourbrand.merchantbazaar.com.",
  },
  {
    number: "02",
    title: "Customize branding and catalog",
    description:
      "Upload your logo and hero banner, pick your primary brand color, organize categories, and add products with stock.",
  },
  {
    number: "03",
    title: "Publish and manage orders",
    description:
      "Switch your store from draft to live with one click, accept guest checkouts, and track deliveries from your console.",
  },
];

const CAPABILITIES = [
  {
    title: "Isolated subdomains",
    description: "Every merchant gets a dedicated storefront route with its own branding and catalog.",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="10" />
        <line x1="2" y1="12" x2="22" y2="12" />
        <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
      </svg>
    ),
  },
  {
    title: "Live theme customization",
    description: "Preview and update your store logo, hero banner, headline, and brand color palette anytime.",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 20h9" />
        <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" />
      </svg>
    ),
  },
  {
    title: "Inventory and variants",
    description: "Manage product pricing, stock quantities, categories, and multi-image uploads via Cloudinary.",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
        <polyline points="3.27 6.96 12 12.01 20.73 6.96" />
        <line x1="12" y1="22.08" x2="12" y2="12" />
      </svg>
    ),
  },
  {
    title: "Guest checkout and tracking",
    description: "Shoppers browse your storefront, add items to cart, and place orders without friction.",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z" />
        <line x1="3" y1="6" x2="21" y2="6" />
        <path d="M16 10a4 4 0 0 1-8 0" />
      </svg>
    ),
  },
];

export default function HowItWorksSection() {
  return (
    <section id="how-it-works" className="mb-workflow-section">
      <div className="mb-section-container">
        <div className="mb-section-header">
          <span className="mb-section-kicker">How it works</span>
          <h2 className="mb-section-title">From signup to live storefront in three steps</h2>
          <p className="mb-section-subtitle">
            Built around a guided merchant workflow so every store launches with complete branding and real inventory.
          </p>
        </div>

        <div className="mb-steps-grid">
          {STEPS.map((step) => (
            <div key={step.number} className="mb-step-card">
              <div className="mb-step-num">{step.number}</div>
              <h3 className="mb-step-title">{step.title}</h3>
              <p className="mb-step-desc">{step.description}</p>
            </div>
          ))}
        </div>

        <div className="mb-capabilities-grid">
          {CAPABILITIES.map((cap) => (
            <div key={cap.title} className="mb-capability-item">
              <div className="mb-capability-icon">{cap.icon}</div>
              <div>
                <h4 className="mb-capability-title">{cap.title}</h4>
                <p className="mb-capability-desc">{cap.description}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
