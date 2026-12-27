"use client";

import React from "react";
import AnimatedSalesmanCharacter from "./AnimatedSalesmanCharacter";
import type { CharacterAnimation } from "./salesmanState";

/**
 * WelcomeOverlay — Automated Greeting & Voice-Activated Entry
 *
 * Screen shows:
 *  1. Animated character (centered)
 *  2. Agent's warm automated greeting bubble
 *  3. Live voice status (Speaking / Listening for name / Tap to enable audio if blocked)
 *  4. Accessible fallback button: "Start Shopping →"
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
  onStartShopping,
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
  onNameSubmitted: (name: string | null, acknowledged: boolean) => void;
  onStartShopping: () => void;
  onEnableVoice: () => void;
  onUnlockAudio?: () => void;
  voiceEnabled: boolean;
}) {
  const displaySalesmanName = salesmanName
    ? salesmanName
        .trim()
        .split(/\s+/)
        .map((w) => (/^[a-zA-Z]/.test(w) ? w.charAt(0).toUpperCase() + w.slice(1) : w))
        .join(" ")
    : "AI Salesman";
  const greeting =
    replyText && replyText.length > 15
      ? replyText
      : `Assalam-o-Alaikum! ${storeName} mein khush amdeed. Mera naam ${displaySalesmanName} hai, aur main aaj aap ki shopping mein madad ke liye hazir hoon. Kya aap apna naam bata dein taake hum shuru karein?`;

  const statusText = detectedName
    ? `Khush amdeed, ${detectedName}! Store khol rahe hain...`
    : isSpeaking
    ? "Speaking..."
    : isTranscribing
    ? "Processing..."
    : isListening
    ? partialTranscript
      ? `Hearing: "${partialTranscript}"`
      : "Listening — please say your name..."
    : autoplayBlocked
    ? "Tap anywhere to hear greeting & speak your name"
    : "Connecting voice assistant...";

  return (
    <div
      role="dialog"
      aria-label={`${salesmanName} AI Salesman welcome`}
      onClick={() => {
        if ((autoplayBlocked || !isListening) && !isSpeaking && onUnlockAudio) {
          onUnlockAudio();
        }
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 10000,
        backgroundColor: "#000",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "1.5rem",
        fontFamily: "var(--font-geist-sans), sans-serif",
      }}
    >
      {/* Animated character */}
      <AnimatedSalesmanCharacter
        state={characterState}
        size={260}
        primaryColor={primaryColor}
        reducedMotion={reducedMotion}
      />

      {/* Agent speech bubble */}
      <div
        style={{
          marginTop: "1.5rem",
          maxWidth: "520px",
          width: "100%",
          textAlign: "center",
          fontSize: "1rem",
          lineHeight: 1.65,
          color: "#f1f5f9",
          background: "rgba(255,255,255,0.07)",
          border: "1px solid rgba(255,255,255,0.14)",
          borderRadius: "16px",
          padding: "1rem 1.25rem",
        }}
      >
        {greeting}
      </div>

      {/* Live voice status */}
      <div
        aria-live="polite"
        style={{
          marginTop: "0.9rem",
          fontSize: "0.85rem",
          color: detectedName
            ? "#86efac"
            : isListening
            ? "#93c5fd"
            : autoplayBlocked
            ? "#fde68a"
            : "#cbd5e1",
          textAlign: "center",
          minHeight: "1.25rem",
        }}
      >
        {micError || statusText}
      </div>

      {/* Accessible manual fallback button */}
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          onStartShopping();
        }}
        autoFocus
        style={{
          marginTop: "1.1rem",
          padding: "0.8rem 2.2rem",
          borderRadius: "10px",
          border: "1px solid rgba(255,255,255,0.3)",
          background: "transparent",
          color: "#f9fafb",
          fontWeight: 700,
          fontSize: "1rem",
          cursor: "pointer",
          letterSpacing: "0.02em",
        }}
      >
        Start Shopping →
      </button>
    </div>
  );
}
