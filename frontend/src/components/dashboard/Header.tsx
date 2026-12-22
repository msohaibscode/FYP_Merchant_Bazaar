"use client";

import React from "react";

interface HeaderProps {
  storeName?: string;
  isPublished: boolean;
  toggling: boolean;
  onTogglePublish: () => void;
  onOpenMobile: () => void;
}

export default function Header({
  storeName,
  isPublished,
  toggling,
  onTogglePublish,
  onOpenMobile,
}: HeaderProps) {
  return (
    <header
      className="dashboard-header"
      style={{
        backgroundColor: "#ffffff",
        borderBottom: "1px solid #e5e7eb",
        padding: "0.85rem 1.75rem",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        position: "sticky",
        top: 0,
        zIndex: 90,
      }}
    >
      {/* Mobile hamburger & Store Title */}
      <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", minWidth: 0, flex: 1 }}>
        <button
          onClick={onOpenMobile}
          className="dashboard-hamburger"
          style={{
            display: "none",
            background: "#FFFFFF",
            border: "1px solid #E5E7EB",
            borderRadius: "8px",
            padding: "0.4rem",
            cursor: "pointer",
            color: "#111827",
            flexShrink: 0,
          }}
          aria-label="Open sidebar"
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <line x1="3" y1="12" x2="21" y2="12" />
            <line x1="3" y1="6" x2="21" y2="6" />
            <line x1="3" y1="18" x2="21" y2="18" />
          </svg>
        </button>
        <div
          className="dashboard-header-title"
          style={{
            fontSize: "0.95rem",
            fontWeight: 700,
            color: "#111827",
            minWidth: 0,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {storeName || "My Store"}{" "}
          <span className="dashboard-header-role" style={{ color: "#6b7280", fontWeight: 500 }}>
            &bull; Seller Console
          </span>
        </div>
      </div>

      {/* Right: Status Badge & Toggle Button */}
      <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexShrink: 0 }}>
        <span
          className="dashboard-header-status"
          style={{
            fontSize: "0.75rem",
            fontWeight: 600,
            padding: "0.25rem 0.65rem",
            borderRadius: "9999px",
            backgroundColor: isPublished ? "#ecfdf5" : "#fef3c7",
            color: isPublished ? "#065f46" : "#92400e",
            border: isPublished ? "1px solid #a7f3d0" : "1px solid #fde68a",
            display: "inline-flex",
            alignItems: "center",
            gap: "0.35rem",
            whiteSpace: "nowrap",
          }}
        >
          <span
            style={{
              width: "6px",
              height: "6px",
              borderRadius: "50%",
              backgroundColor: isPublished ? "#10b981" : "#f59e0b",
            }}
          />
          <span>{isPublished ? "Live" : "Draft"}</span>
        </span>

        <button
          onClick={onTogglePublish}
          disabled={toggling}
          className="header-publish-btn"
          style={{
            padding: "0.45rem 0.85rem",
            borderRadius: "8px",
            fontSize: "0.8rem",
            fontWeight: 600,
            border: isPublished ? "1px solid #d1d5db" : "1px solid #E0A400",
            backgroundColor: isPublished ? "#ffffff" : "#F5B700",
            color: "#111827",
            cursor: "pointer",
            whiteSpace: "nowrap",
          }}
        >
          {toggling ? "Updating..." : isPublished ? "Set draft" : "Publish"}
        </button>
      </div>

      <style jsx>{`
        @media (max-width: 640px) {
          .dashboard-header {
            padding: 0.75rem 1rem !important;
          }
          .dashboard-header-role,
          .dashboard-header-status {
            display: none !important;
          }
        }
      `}</style>

    </header>
  );
}
