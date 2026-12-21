"use client";

import React from "react";

interface PreloaderProps {
  label?: string;
  size?: number;
  fullScreen?: boolean;
}

export default function Preloader({
  label = "Loading portal...",
  size = 54,
  fullScreen = true,
}: PreloaderProps) {
  const effectiveSize = Math.max(size, 52);

  const containerStyle: React.CSSProperties = fullScreen
    ? {
        minHeight: "100dvh",
        width: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: "#F8FAFC",
        padding: "1.5rem",
        fontFamily: "var(--font-jakarta), var(--font-inter), sans-serif",
      }
    : {
        padding: "2.5rem 1rem",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "var(--font-jakarta), var(--font-inter), sans-serif",
      };

  return (
    <div style={containerStyle} role="status" aria-label={label}>
      <div
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: "1rem",
          padding: "0.95rem 1.4rem",
          backgroundColor: "#FFFFFF",
          border: "1px solid #E5E7EB",
          borderRadius: "14px",
          boxShadow: "0 8px 24px -10px rgba(15, 23, 42, 0.08)",
        }}
      >
        {label && (
          <span
            style={{
              color: "#111827",
              fontSize: "0.975rem",
              fontWeight: 600,
              letterSpacing: "-0.01em",
            }}
          >
            {label}
          </span>
        )}

        <div
          style={{
            position: "relative",
            width: `${effectiveSize}px`,
            height: `${effectiveSize}px`,
            flexShrink: 0,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <span
            style={{
              position: "absolute",
              inset: 0,
              borderRadius: "50%",
              border: "3.5px solid #F1F5F9",
              borderTopColor: "#F5B700",
              borderRightColor: "#F5B700",
              animation: "mbPreloaderSpin 0.8s cubic-bezier(0.45, 0.05, 0.55, 0.95) infinite",
            }}
          />
          <span
            style={{
              width: `${Math.round(effectiveSize * 0.58)}px`,
              height: `${Math.round(effectiveSize * 0.58)}px`,
              borderRadius: "50%",
              border: "2.5px solid transparent",
              borderBottomColor: "#111827",
              animation: "mbPreloaderSpinRev 1.1s linear infinite",
            }}
          />
        </div>
      </div>

      <style jsx>{`
        @keyframes mbPreloaderSpin {
          0% {
            transform: rotate(0deg);
          }
          100% {
            transform: rotate(360deg);
          }
        }
        @keyframes mbPreloaderSpinRev {
          0% {
            transform: rotate(360deg);
          }
          100% {
            transform: rotate(0deg);
          }
        }
      `}</style>
    </div>
  );
}
