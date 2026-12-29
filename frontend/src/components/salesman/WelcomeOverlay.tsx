"use client";

import React, { useEffect, useState } from "react";
import AnimatedSalesmanCharacter from "./AnimatedSalesmanCharacter";
import type { CharacterAnimation } from "./salesmanState";

/**
 * WelcomeOverlay — Automated Greeting, Name Entry & Manual Shopping Switch
 * Preserves the full-screen black welcome character across BOTH voice adapters
 * and fits cleanly on mobile (375px) as well as desktop.
 */
export default function WelcomeOverlay({
  storeName,
  salesmanName,
  replyText,
  partialTranscript,
  micError,
  characterState,
  primaryColor,
  reducedMotion,
  isListening = false,
  isSpeaking = false,
  isTranscribing = false,
  autoplayBlocked = false,
  detectedName = null,
  showVoiceStartCta = false,
  voiceConnecting = false,
  onStartShopping,
  onManualShopping,
  onStartVoice,
  onUnlockAudio,
}: {
  storeName: string;
  salesmanName: string;
  replyText: string;
  partialTranscript: string;
  micError: string;
  characterState: CharacterAnimation;
  primaryColor: string;
  reducedMotion: boolean;
  isListening?: boolean;
  isSpeaking?: boolean;
  isTranscribing?: boolean;
  autoplayBlocked?: boolean;
  detectedName?: string | null;
  showVoiceStartCta?: boolean;
  voiceConnecting?: boolean;
  onNameSubmitted: (name: string | null, acknowledged: boolean) => void;
  onStartShopping: () => void;
  onEnableVoice: () => void;
  onManualShopping?: () => void;
  onStartVoice?: () => void;
  onUnlockAudio?: () => void;
  voiceEnabled: boolean;
}) {
  const [isMobile, setIsMobile] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(max-width: 480px)");
    const apply = () => setIsMobile(mq.matches);
    apply();
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, []);

  const displaySalesmanName = salesmanName
    ? salesmanName
        .trim()
        .split(/\s+/)
        .map((w) => (/^[a-zA-Z]/.test(w) ? w.charAt(0).toUpperCase() + w.slice(1) : w))
        .join(" ")
    : "Asad";
  const greeting =
    replyText && replyText.length > 10
      ? replyText
      : `Assalam-o-Alaikum! Main ${displaySalesmanName} hoon, ${storeName} ka salesman. Aap ka naam kya hai?`;

  const statusText = detectedName
    ? `Khush amdeed, ${detectedName}! Store khol rahe hain...`
    : voiceConnecting
    ? "Connecting voice assistant..."
    : isSpeaking
    ? "Speaking..."
    : isTranscribing
    ? "Processing..."
    : isListening
    ? partialTranscript
      ? `Hearing: "${partialTranscript}"`
      : "Listening — please say your name..."
    : showVoiceStartCta
    ? "Tap Start Talking to greet & say your name"
    : autoplayBlocked
    ? "Tap anywhere to hear greeting & speak your name"
    : "Connecting voice assistant...";

  return (
    <div
      role="dialog"
      aria-label={`${salesmanName} AI Salesman welcome`}
      data-testid="welcome-overlay"
      onClick={() => {
        if (autoplayBlocked && !isSpeaking && onUnlockAudio) {
          onUnlockAudio();
        }
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 10050,
        backgroundColor: "#000",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: isMobile ? "1rem" : "1.5rem",
        overflowY: "auto",
        boxSizing: "border-box",
        fontFamily: "var(--font-geist-sans), sans-serif",
      }}
    >
      {/* Animated character (scaled cleanly on 375px viewports) */}
      <AnimatedSalesmanCharacter
        state={characterState}
        size={isMobile ? 176 : 240}
        primaryColor={primaryColor}
        reducedMotion={reducedMotion}
      />

      {/* Agent greeting — soft clean text directly on dark welcome backdrop (no heavy border box) */}
      <div
        data-testid="welcome-greeting-text"
        style={{
          marginTop: isMobile ? "1.1rem" : "1.5rem",
          maxWidth: "500px",
          width: "100%",
          boxSizing: "border-box",
          textAlign: "center",
          fontSize: isMobile ? "1rem" : "1.12rem",
          fontWeight: 500,
          lineHeight: 1.6,
          letterSpacing: "0.01em",
          color: "#f8fafc",
          background: "transparent",
          border: "none",
          padding: isMobile ? "0.25rem 0.5rem" : "0.25rem 1rem",
        }}
      >
        {greeting}
      </div>

      {/* Live voice status */}
      <div
        aria-live="polite"
        data-testid="welcome-voice-status"
        style={{
          marginTop: "0.65rem",
          fontSize: isMobile ? "0.8rem" : "0.86rem",
          color: detectedName
            ? "#86efac"
            : isListening
            ? "#93c5fd"
            : autoplayBlocked
            ? "#fde68a"
            : "#94a3b8",
          textAlign: "center",
          minHeight: "1.25rem",
          maxWidth: "100%",
        }}
      >
        {micError || statusText}
      </div>

      {/* Action buttons — neat spacing and clean pill styling */}
      <div
        style={{
          marginTop: "1.35rem",
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "center",
          gap: "0.75rem",
          width: "100%",
          maxWidth: "420px",
        }}
      >
        {showVoiceStartCta && onStartVoice && (
          <button
            type="button"
            data-testid="welcome-voice-start-btn"
            disabled={voiceConnecting}
            onClick={(e) => {
              e.stopPropagation();
              onStartVoice();
            }}
            style={{
              padding: "0.75rem 1.5rem",
              borderRadius: "9999px",
              border: "none",
              background: primaryColor,
              color: "#ffffff",
              fontWeight: 700,
              fontSize: "0.92rem",
              boxShadow: "0 6px 20px rgba(0,0,0,0.35)",
              cursor: voiceConnecting ? "wait" : "pointer",
              opacity: voiceConnecting ? 0.75 : 1,
            }}
          >
            {voiceConnecting ? "Connecting..." : "🎙️ Start Talking"}
          </button>
        )}

        <button
          type="button"
          data-testid="welcome-start-shopping-btn"
          onClick={(e) => {
            e.stopPropagation();
            onStartShopping();
          }}
          autoFocus
          style={{
            padding: isMobile ? "0.72rem 1.45rem" : "0.78rem 1.9rem",
            borderRadius: "9999px",
            border: "none",
            background: showVoiceStartCta ? "rgba(255,255,255,0.14)" : primaryColor,
            color: "#ffffff",
            fontWeight: 700,
            fontSize: isMobile ? "0.9rem" : "0.95rem",
            boxShadow: "0 6px 20px rgba(0,0,0,0.32)",
            cursor: "pointer",
            letterSpacing: "0.015em",
          }}
        >
          Start Shopping →
        </button>
      </div>

      {onManualShopping && (
        <button
          type="button"
          data-testid="welcome-manual-btn"
          onClick={(e) => {
            e.stopPropagation();
            onManualShopping();
          }}
          style={{
            marginTop: "0.85rem",
            padding: "0.45rem 1.1rem",
            borderRadius: "9999px",
            border: "none",
            background: "rgba(255,255,255,0.08)",
            color: "#cbd5e1",
            fontWeight: 600,
            fontSize: "0.76rem",
            cursor: "pointer",
          }}
        >
          Manual Shopping
        </button>
      )}
    </div>
  );
}
