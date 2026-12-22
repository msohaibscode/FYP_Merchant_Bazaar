"use client";

import React from "react";
import Link from "next/link";
import Image from "next/image";
import { useAuthModal } from "@/context/AuthModalContext";

export default function Footer() {
  const { openSignIn, openSignUp } = useAuthModal();

  return (
    <footer className="ref-footer">
      <div className="ref-footer-container">
        <div className="ref-footer-grid">
          {/* Column 1: Brand Identity */}
          <div className="ref-footer-col-brand">
            <Link href="/" className="ref-footer-logo-link">
              <Image
                src="/brand-logo.png"
                alt="Merchant Bazaar"
                width={72}
                height={48}
                className="ref-footer-logo"
                unoptimized
              />
              <span className="ref-footer-brand-title">Merchant Bazaar</span>
            </Link>
            <p className="ref-footer-brand-bio">
              Multi-tenant digital storefront platform for independent merchants
              to customize branding, manage inventory, and process guest orders.
            </p>
          </div>

          {/* Column 2: Platform */}
          <div className="ref-footer-col">
            <h4 className="ref-footer-heading">Platform</h4>
            <ul className="ref-footer-links">
              <li><a href="/#how-it-works" className="ref-footer-link">How it works</a></li>
              <li><a href="/#pricing" className="ref-footer-link">Pricing</a></li>
              <li><Link href="/docs" className="ref-footer-link">Documentation</Link></li>
              <li><Link href="/docs#quickstart" className="ref-footer-link">Quickstart guide</Link></li>
            </ul>
          </div>

          {/* Column 3: Merchant Portal */}
          <div className="ref-footer-col">
            <h4 className="ref-footer-heading">For merchants</h4>
            <ul className="ref-footer-links">
              <li>
                <button type="button" onClick={openSignUp} className="ref-footer-link-btn">
                  Create your store
                </button>
              </li>
              <li>
                <button type="button" onClick={openSignIn} className="ref-footer-link-btn">
                  Merchant sign in
                </button>
              </li>
              <li>
                <Link href="/docs#store-management" className="ref-footer-link">
                  Store customization
                </Link>
              </li>
            </ul>
          </div>

          {/* Column 4: Architecture & Status */}
          <div className="ref-footer-col">
            <h4 className="ref-footer-heading">Trust &amp; security</h4>
            <ul className="ref-footer-links">
              <li><Link href="/docs#data-protection" className="ref-footer-link">Tenant isolation</Link></li>
              <li><Link href="/docs#rag-policies" className="ref-footer-link">Store policies</Link></li>
              <li>
                <span className="ref-status-indicator">
                  <span className="ref-status-dot" />
                  Platform operational
                </span>
              </li>
            </ul>
          </div>
        </div>

        <div className="ref-footer-bottom">
          <p className="ref-footer-copy">
            &copy; 2026 Merchant Bazaar. Final Year Project.
          </p>
          <div className="ref-footer-bottom-tech">
            <span>Multi-Tenant E-Commerce Platform</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
