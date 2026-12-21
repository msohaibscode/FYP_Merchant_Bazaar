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
    <div style={{
      backgroundColor: "#ffffff",
      borderRadius: "12px",
      padding: "1.25rem 1.35rem",
      border: "1px solid #e5e7eb",
    }}>
      <div style={{ fontSize: "0.8125rem", fontWeight: 500, color: "#6b7280", marginBottom: "0.5rem" }}>
        {title}
      </div>

      <div style={{
        fontSize: "1.75rem",
        fontWeight: 700,
        color: "#111827",
        lineHeight: 1.15,
        fontVariantNumeric: "tabular-nums",
        letterSpacing: "-0.02em",
      }}>
        {value}
      </div>

      {(subtitle || trend) && (
        <div style={{ fontSize: "0.78rem", color: "#6b7280", marginTop: "0.45rem", display: "flex", alignItems: "center", gap: "0.4rem", flexWrap: "wrap" }}>
          {trend && <span style={{ color: "#15803d", fontWeight: 600 }}>{trend}</span>}
          {subtitle && <span>{subtitle}</span>}
        </div>
      )}
    </div>
  );
}
