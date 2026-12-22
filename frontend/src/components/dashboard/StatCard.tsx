"use client";

import React from "react";

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ReactNode;
  trend?: string;
}

export default function StatCard({ title, value, subtitle, trend }: StatCardProps) {
  return (
    <div
      className="mb-stat-card"
      style={{
        backgroundColor: "#ffffff",
        borderRadius: "12px",
        padding: "1.2rem 1.25rem",
        border: "1px solid #e5e7eb",
        minWidth: 0,
      }}
    >
      <div style={{ fontSize: "0.8rem", fontWeight: 500, color: "#6b7280", marginBottom: "0.45rem" }}>
        {title}
      </div>

      <div
        className="mb-stat-value"
        style={{
          fontSize: "clamp(1.25rem, 2.2vw, 1.7rem)",
          fontWeight: 700,
          color: "#111827",
          lineHeight: 1.15,
          fontVariantNumeric: "tabular-nums",
          letterSpacing: "-0.02em",
          overflowWrap: "anywhere",
        }}
      >
        {value}
      </div>

      {(subtitle || trend) && (
        <div style={{ fontSize: "0.75rem", color: "#6b7280", marginTop: "0.4rem", display: "flex", alignItems: "center", gap: "0.35rem", flexWrap: "wrap" }}>
          {trend && <span style={{ color: "#15803d", fontWeight: 600 }}>{trend}</span>}
          {subtitle && <span>{subtitle}</span>}
        </div>
      )}
    </div>
  );
}
