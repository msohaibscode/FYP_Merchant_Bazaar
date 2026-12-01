"use client";

import React, { useState } from "react";
import { useVoiceSalesman } from "@/hooks/useVoiceSalesman";

interface SalesmanWidgetProps {
  subdomain: string;
  storeName?: string;
  primaryColor?: string;
}

export default function SalesmanWidget({
  subdomain,
  storeName = "Store",
  primaryColor = "#1a5c38",
}: SalesmanWidgetProps) {
  const [isExpanded, setIsExpanded] = useState(true);
  const {
    isListening,
    isSpeaking,
    isUserSpeaking,
    isSideTalk,
    isWaiting,
    isMuted,
    isTranscribing,
    salesmanName,
    salesmanGender,
    currentText,
    partialTranscript,
    finalTranscript,
    micError,
    sttError,
    salesmanReply,
    lang,
    setLang,
    toggleMic,
    toggleMute,
    stopSpeaking,
    triggerManualWelcome,
  } = useVoiceSalesman(subdomain);

  return (
    <aside
      aria-label="Autonomous AI Voice Salesman"
      style={{
        position: "fixed",
        bottom: "20px",
        right: "20px",
        zIndex: 9999,
        maxWidth: "360px",
        fontFamily: "var(--font-inter), sans-serif",
      }}
    >
      {isExpanded && (
        <div
          style={{
            background: "#ffffff",
            borderRadius: "18px",
            boxShadow: "0 12px 30px -5px rgba(0,0,0,0.15)",
            border: `2px solid ${primaryColor}25`,
            padding: "1rem",
            marginBottom: "12px",
            boxSizing: "border-box",
          }}
        >
          {/* Header */}
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.5rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <span style={{ fontSize: "1.25rem" }}>{salesmanGender === "female" ? "👩‍💼" : "👨‍💼"}</span>
              <div>
                <div style={{ fontSize: "0.875rem", fontWeight: 700, color: "#111827" }}>
                  {salesmanName} · {storeName} AI Salesman
                </div>
                <div
                  style={{
                    fontSize: "0.7rem",
                    color: isSpeaking
                      ? "#15803d"
                      : isWaiting
                      ? "#ea580c"
                      : isSideTalk
                      ? "#64748b"
                      : isTranscribing
                      ? "#d97706"
                      : isUserSpeaking
                      ? "#9333ea"
                      : isListening
                      ? "#1d4ed8"
                      : "#6b7280",
                    fontWeight: 600,
                  }}
                >
                  {isSpeaking
                    ? "🗣️ Speaking..."
                    : isWaiting
                    ? "⏸️ Paused (Waiting for you)"
                    : isSideTalk
                    ? "👥 Side-talk ignored"
                    : isTranscribing
                    ? "⚙️ Processing speech..."
                    : isUserSpeaking
                    ? "🎤 Customer speaking..."
                    : isListening
                    ? "👂 Listening..."
                    : "🟢 Ready"}
                </div>
              </div>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
              {isSpeaking && (
                <button
                  type="button"
                  onClick={stopSpeaking}
                  style={{
                    background: "#fee2e2",
                    color: "#b91c1c",
                    border: "1px solid #fca5a5",
                    borderRadius: "6px",
                    padding: "2px 7px",
                    fontSize: "0.7rem",
                    fontWeight: 700,
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: "3px",
                  }}
                  title="Stop assistant speaking immediately"
                >
                  🛑 Stop
                </button>
              )}
              <button
                type="button"
                onClick={() => setLang(lang === "ur-PK" ? "en-US" : "ur-PK")}
                style={{
                  background: "#f3f4f6",
                  border: "none",
                  borderRadius: "6px",
                  padding: "3px 6px",
                  fontSize: "0.7rem",
                  cursor: "pointer",
                  fontWeight: 600,
                }}
                title="Toggle Speech Language"
              >
                {lang === "ur-PK" ? "🇵🇰 Urdu" : "🌐 English"}
              </button>
              <button
                type="button"
                onClick={toggleMute}
                style={{
                  background: "#f3f4f6",
                  border: "none",
                  borderRadius: "6px",
                  padding: "4px 8px",
                  fontSize: "0.75rem",
                  cursor: "pointer",
                }}
                title={isMuted ? "Unmute Voice" : "Mute Voice"}
              >
                {isMuted ? "🔇" : "🔊"}
              </button>
              <button
                type="button"
                onClick={() => setIsExpanded(false)}
                style={{
                  background: "transparent",
                  border: "none",
                  color: "#9ca3af",
                  fontSize: "1.1rem",
                  cursor: "pointer",
                }}
                aria-label="Collapse Salesman"
              >
                &times;
              </button>
            </div>
          </div>

          {/* Soundwave Animation while Speaking / Listening */}
          {(isSpeaking || isListening || isTranscribing || isUserSpeaking) && (
            <div style={{ display: "flex", alignItems: "center", gap: "3px", height: "16px", margin: "0.4rem 0" }}>
              {[8, 14, 20, 12, 16, 22, 10, 18, 14, 8].map((h, i) => (
                <div
                  key={i}
                  style={{
                    width: "3px",
                    height: `${h}px`,
                    backgroundColor: isSpeaking
                      ? primaryColor
                      : isTranscribing
                      ? "#f59e0b"
                      : isUserSpeaking
                      ? "#9333ea"
                      : "#2563eb",
                    borderRadius: "2px",
                    opacity: 0.8,
                    animation: "pulse 1s infinite alternate",
                  }}
                />
              ))}
            </div>
          )}

          {/* Salesman Live Words */}
          <div
            onClick={triggerManualWelcome}
            style={{
              fontSize: "0.875rem",
              color: "#1f2937",
              lineHeight: 1.45,
              background: "#f9fafb",
              padding: "0.6rem 0.75rem",
              borderRadius: "10px",
              borderLeft: `3px solid ${primaryColor}`,
              cursor: "pointer",
            }}
            title="Click to hear again"
          >
            &ldquo;{salesmanReply}&rdquo;
          </div>

          {/* Partial (In-Flight) Transcript */}
          {partialTranscript && (
            <div style={{ fontSize: "0.75rem", color: "#2563eb", fontStyle: "italic", marginTop: "0.4rem" }}>
              🎙️ Listening: &ldquo;{partialTranscript}&rdquo;
            </div>
          )}

          {/* Final Customer Transcription */}
          {(finalTranscript || currentText) && !partialTranscript && (
            <div style={{ fontSize: "0.75rem", color: "#4b5563", fontWeight: 500, marginTop: "0.4rem" }}>
              You said: &ldquo;{finalTranscript || currentText}&rdquo;
            </div>
          )}

          {/* Waiting / Paused Notice */}
          {isWaiting && (
            <div
              style={{
                fontSize: "0.72rem",
                color: "#c2410c",
                background: "#fff7ed",
                padding: "5px 9px",
                borderRadius: "6px",
                marginTop: "0.4rem",
                border: "1px solid #fed7aa",
                display: "flex",
                alignItems: "center",
                gap: "6px",
              }}
            >
              <span>⏸️</span>
              <span><strong>Paused:</strong> Salesman is waiting quietly. Speak anytime!</span>
            </div>
          )}

          {/* Side-talk Ignored Notice */}
          {isSideTalk && (
            <div
              style={{
                fontSize: "0.72rem",
                color: "#475569",
                background: "#f1f5f9",
                padding: "4px 8px",
                borderRadius: "6px",
                marginTop: "0.4rem",
                border: "1px solid #cbd5e1",
              }}
            >
              👥 Ignored side conversation. Still listening for you...
            </div>
          )}

          {/* Error Notices */}
          {micError && (
            <div
              style={{
                fontSize: "0.7rem",
                color: "#dc2626",
                background: "#fef2f2",
                padding: "4px 8px",
                borderRadius: "6px",
                marginTop: "0.4rem",
                border: "1px solid #fecaca",
              }}
            >
              ⚠️ {micError}
            </div>
          )}
          {sttError && (
            <div
              style={{
                fontSize: "0.7rem",
                color: "#b45309",
                background: "#fffbeb",
                padding: "4px 8px",
                borderRadius: "6px",
                marginTop: "0.4rem",
                border: "1px solid #fde68a",
              }}
            >
              ⚠️ {sttError}
            </div>
          )}

          {/* Autonomous Status Bar */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              marginTop: "0.6rem",
              fontSize: "0.7rem",
              color: "#9ca3af",
            }}
          >
            <span>⚡ Whisper &amp; Groq LPU</span>
            <button
              type="button"
              onClick={toggleMic}
              style={{
                background: "none",
                border: "none",
                color: primaryColor,
                fontWeight: 600,
                cursor: "pointer",
                fontSize: "0.7rem",
              }}
            >
              {isListening ? "Pause Mic" : "Resume Mic"}
            </button>
          </div>
        </div>
      )}

      {/* Floating Toggle Avatar */}
      {!isExpanded && (
        <button
          type="button"
          onClick={() => setIsExpanded(true)}
          style={{
            background: primaryColor,
            color: "#ffffff",
            border: "none",
            borderRadius: "999px",
            padding: "0.65rem 1.15rem",
            display: "flex",
            alignItems: "center",
            gap: "8px",
            boxShadow: "0 8px 25px rgba(0,0,0,0.2)",
            cursor: "pointer",
            fontWeight: 700,
            fontSize: "0.85rem",
          }}
        >
          <span>👨‍💼</span>
          <span>
            AI Salesman{" "}
            {isSpeaking
              ? "(Speaking...)"
              : isTranscribing
              ? "(Transcribing...)"
              : isUserSpeaking
              ? "(Listening to you...)"
              : isListening
              ? "(Listening...)"
              : ""}
          </span>
        </button>
      )}
    </aside>
  );
}
