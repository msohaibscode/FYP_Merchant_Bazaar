"use client";

import React from "react";
import { VOICE_OPTIONS } from "./salesmanState";

/**
 * VoiceControls + VoicePreferenceSelector (Module 10)
 * ---------------------------------------------------
 * Compact customer controls for the persistent assistant:
 *   microphone toggle · mute · stop speaking · pause/resume ·
 *   disable agent · manual shopping mode · language switch ·
 *   neutral voice preference with preview.
 *
 * Controls are plain buttons styled with the store's existing primary color so
 * the panel follows the storefront's established design language.
 */
export default function VoiceControls({
  primaryColor,
  isListening,
  isSpeaking,
  isMuted,
  isPaused,
  lang,
  selectedVoiceId,
  onToggleMic,
  onToggleMute,
  onStopSpeaking,
  onTogglePause,
  onDisableAgent,
  onManualMode,
  onLanguageSwitch,
  onVoicePreview,
  onVoiceSelect,
}: {
  primaryColor: string;
  isListening: boolean;
  isSpeaking: boolean;
  isMuted: boolean;
  isPaused: boolean;
  lang: "ur-PK" | "en-US";
  selectedVoiceId: string | null;
  onToggleMic: () => void;
  onToggleMute: () => void;
  onStopSpeaking: () => void;
  onTogglePause: () => void;
  onDisableAgent: () => void;
  onManualMode: () => void;
  onLanguageSwitch: () => void;
  onVoicePreview: (voiceId: string) => void;
  onVoiceSelect: (voiceId: string) => void;
}) {
  const baseBtn: React.CSSProperties = {
    flex: 1,
    padding: "0.35rem 0.2rem",
    borderRadius: "7px",
    border: "1px solid #e5e7eb",
    background: "#ffffff",
    cursor: "pointer",
    fontSize: "0.68rem",
    fontWeight: 700,
    minWidth: 0,
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", marginTop: "0.5rem" }}>
      <div style={{ display: "flex", gap: "0.35rem" }} role="group" aria-label="AI Salesman voice controls">
        <button
          type="button"
          onClick={onToggleMic}
          aria-pressed={isListening}
          title={isListening ? "Pause microphone" : "Activate microphone"}
          style={{ ...baseBtn, color: isListening ? "#1d4ed8" : "#374151" }}
        >
          {isListening ? "🎙 Listening" : "🎤 Mic"}
        </button>
        <button
          type="button"
          onClick={onToggleMute}
          aria-pressed={isMuted}
          title={isMuted ? "Unmute assistant audio" : "Mute assistant audio"}
          style={{ ...baseBtn, color: isMuted ? "#b45309" : "#374151" }}
        >
          {isMuted ? "🔇 Muted" : "🔊 Sound"}
        </button>
        <button
          type="button"
          onClick={onStopSpeaking}
          disabled={!isSpeaking}
          title="Stop speaking immediately"
          style={{ ...baseBtn, color: "#b91c1c", cursor: isSpeaking ? "pointer" : "not-allowed", opacity: isSpeaking ? 1 : 0.5 }}
        >
          🛑 Stop
        </button>
        <button
          type="button"
          onClick={onTogglePause}
          aria-pressed={isPaused}
          title={isPaused ? "Resume assistant" : "Pause assistant"}
          style={{ ...baseBtn, color: isPaused ? "#c2410c" : "#374151" }}
        >
          {isPaused ? "▶ Resume" : "⏸ Pause"}
        </button>
      </div>

      <div style={{ display: "flex", gap: "0.35rem" }} role="group" aria-label="AI Salesman mode controls">
        <button
          type="button"
          onClick={onLanguageSwitch}
          title="Switch spoken language"
          style={{ ...baseBtn, color: "#374151" }}
        >
          {lang === "ur-PK" ? "🇵🇰 اردو" : "🌐 EN"}
        </button>
        <button
          type="button"
          onClick={onManualMode}
          title="Hide assistant and shop manually"
          style={{ ...baseBtn, color: "#4b5563" }}
        >
          🛍 Manual
        </button>
        <button
          type="button"
          onClick={onDisableAgent}
          title="Temporarily disable the AI Salesman"
          style={{ ...baseBtn, color: "#991b1b" }}
        >
          ⏏ Disable
        </button>
      </div>

      <div style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
        <label
          htmlFor="mb-voice-pref"
          style={{ fontSize: "0.66rem", color: "#6b7280", fontWeight: 600 }}
        >
          Voice
        </label>
        <select
          id="mb-voice-pref"
          value={selectedVoiceId ?? ""}
          onChange={(e) => onVoiceSelect(e.target.value)}
          style={{
            flex: 1,
            fontSize: "0.68rem",
            padding: "0.3rem 0.35rem",
            borderRadius: "6px",
            border: "1px solid #e5e7eb",
            background: "#fff",
            minWidth: 0,
          }}
        >
          <option value="">Default</option>
          {VOICE_OPTIONS.map((option) => (
            <option key={option.id} value={option.id}>
              {option.label}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={() => onVoicePreview(selectedVoiceId || VOICE_OPTIONS[0].id)}
          title="Preview this voice"
          style={{ ...baseBtn, flex: "0 0 auto", padding: "0.3rem 0.5rem", color: primaryColor }}
        >
          ▶
        </button>
      </div>
    </div>
  );
}
