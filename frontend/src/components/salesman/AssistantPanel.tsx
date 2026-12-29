"use client";

import React, { useEffect, useState } from "react";
import AnimatedSalesmanCharacter from "./AnimatedSalesmanCharacter";
import { OrderCollectionCard, OrderStatusCard, ProductMiniCard } from "./PanelOverlays";
import { formatSalesmanName, type CharacterAnimation } from "./salesmanState";
import type { SalesmanActionState } from "./useSalesmanActions";

/**
 * AssistantPanel (Mode B) — Minimal clean design
 *
 * Shows:
 *  1. Small animated character
 *  2. Agent's current reply text
 *  3. Text input + Send button (uses the same /chat + TTS pipeline as voice)
 *  4. Mic On/Off button + "Shop Manually" button
 */
export default function AssistantPanel({
  storeSlug = "",
  storeName,
  salesmanName,
  primaryColor,
  characterState,
  replyText,
  partialTranscript,
  finalTranscript,
  micError,
  sttError,
  reducedMotion,
  isListening,
  isSpeaking = false,
  isPaused = false,
  isStopped = false,
  isSending = false,
  interactionMode = "voice",
  manualMode = false,
  actions,
  onChangeInteractionMode,
  onToggleMic,
  onSendMessage,
  onManualMode,
  onToggleManualMode,
  onPause,
  onTogglePause,
  onResume,
  onPanelReopen,
  onPanelCollapse,
}: {
  storeSlug?: string;
  storeName: string;
  salesmanName: string;
  primaryColor: string;
  characterState: CharacterAnimation;
  statusLabel: string;
  replyText: string;
  partialTranscript: string;
  finalTranscript: string;
  micError: string;
  sttError: string;
  reducedMotion: boolean;
  isListening: boolean;
  isSpeaking: boolean;
  isMuted: boolean;
  isPaused: boolean;
  isStopped?: boolean;
  isSending?: boolean;
  interactionMode?: "voice" | "text";
  manualMode?: boolean;
  lang: "ur-PK" | "en-US";
  selectedVoiceId: string | null;
  actions: SalesmanActionState;
  onChangeInteractionMode?: (mode: "voice" | "text") => void;
  onToggleMic: () => void;
  onSendMessage?: (text: string) => void | Promise<void>;
  onToggleMute: () => void;
  onStopSpeaking: () => void;
  onPause?: () => void;
  onTogglePause: () => void;
  onResume?: () => void;
  onPanelReopen?: () => void;
  onPanelCollapse?: () => void;
  onDisableAgent: () => void;
  onManualMode: () => void;
  onToggleManualMode?: (nextManual: boolean) => void;
  onLanguageSwitch: () => void;
  onVoicePreview: (voiceId: string) => void;
  onVoiceSelect: (voiceId: string) => void;
  onReactivateWelcome: () => void;
}) {
  const [collapsed, setCollapsed] = useState(true);
  const [isNarrow, setIsNarrow] = useState(false);
  const [draft, setDraft] = useState("");
  const hasUserToggledRef = React.useRef(false);
  const touchStartYRef = React.useRef<number | null>(null);
  const textInputRef = React.useRef<HTMLInputElement | null>(null);
  const displaySalesmanName = formatSalesmanName(salesmanName, "AI Salesman");

  const persistCollapsedState = (nextCollapsed: boolean) => {
    setCollapsed(nextCollapsed);
    if (typeof window !== "undefined" && storeSlug) {
      try {
        sessionStorage.setItem(`mb_panel_open_${storeSlug}`, nextCollapsed ? "0" : "1");
      } catch {}
    }
  };

  useEffect(() => {
    if (typeof window === "undefined" || !storeSlug) return;
    try {
      const saved = sessionStorage.getItem(`mb_panel_open_${storeSlug}`);
      if (saved === "1") {
        hasUserToggledRef.current = true;
        setCollapsed(false);
      } else if (manualMode) {
        setCollapsed(true);
      }
    } catch {}
  }, [storeSlug, manualMode]);

  const renderModeSwitch = (inPanel = false) => (
    <div
      role="group"
      aria-label="Interaction mode"
      data-testid="interaction-mode-switch"
      style={{
        display: "inline-flex",
        alignItems: "center",
        background: inPanel ? "#f3f4f6" : "#ffffff",
        border: `1px solid ${primaryColor}35`,
        borderRadius: "9999px",
        padding: "2px",
        boxShadow: inPanel ? "none" : "0 4px 14px rgba(0,0,0,0.14)",
        gap: "2px",
      }}
    >
      {(["voice", "text"] as const).map((modeOption) => {
        const active = interactionMode === modeOption;
        return (
          <button
            key={modeOption}
            type="button"
            data-testid={modeOption === "voice" ? "mode-voice-btn" : "mode-text-btn"}
            aria-pressed={active}
            onClick={(e) => {
              e.stopPropagation();
              onChangeInteractionMode?.(modeOption);
              if (modeOption === "text") {
                if (collapsed) {
                  hasUserToggledRef.current = true;
                  persistCollapsedState(false);
                  onPanelReopen?.();
                }
                setTimeout(() => textInputRef.current?.focus(), 60);
              }
            }}
            style={{
              border: "none",
              borderRadius: "9999px",
              padding: inPanel ? "0.18rem 0.5rem" : "0.24rem 0.55rem",
              fontSize: "0.68rem",
              fontWeight: 700,
              cursor: "pointer",
              background: active ? primaryColor : "transparent",
              color: active ? "#ffffff" : "#4b5563",
              lineHeight: 1.2,
              whiteSpace: "nowrap",
            }}
          >
            {modeOption === "voice" ? "🎙️ Voice" : "💬 Text"}
          </button>
        );
      })}
    </div>
  );

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(max-width: 900px)");
    const apply = (matches: boolean) => {
      setIsNarrow(matches);
      // On mobile (<=900px / 375px), default to compact round corner icon unless user explicitly tapped open
      if (matches && !hasUserToggledRef.current) {
        setCollapsed(true);
      }
    };
    apply(mq.matches);
    const onChange = () => apply(mq.matches);
    mq.addEventListener("change", onChange);
    const onCollapseForCard = () => persistCollapsedState(true);
    window.addEventListener("salesman:collapse_for_card", onCollapseForCard);
    return () => {
      mq.removeEventListener("change", onChange);
      window.removeEventListener("salesman:collapse_for_card", onCollapseForCard);
    };
  }, []);

  /* ── Collapsed state: ONLY small corner icon (Voice/Text switch lives INSIDE expanded panel) ── */
  if (collapsed) {
    if (isNarrow) {
      return (
        <button
          type="button"
          data-testid="mobile-salesman-icon"
          onClick={() => {
            hasUserToggledRef.current = true;
            persistCollapsedState(false);
            onPanelReopen?.();
          }}
          aria-label={`Open ${displaySalesmanName} AI Salesman`}
          style={{
            position: "fixed",
            bottom: "16px",
            right: "16px",
            width: "52px",
            height: "52px",
            zIndex: 10020,
            background: primaryColor,
            color: "#fff",
            border: "none",
            borderRadius: "9999px",
            padding: 0,
            boxShadow: isSpeaking
              ? `0 0 0 5px ${primaryColor}33, 0 6px 20px rgba(0,0,0,0.24)`
              : "0 6px 20px rgba(0,0,0,0.22)",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: "1.35rem",
            transition: "box-shadow 0.25s ease",
          }}
        >
          <span aria-hidden="true">👨‍💼</span>
        </button>
      );
    }
    if (manualMode) {
      return (
        <button
          type="button"
          data-testid="salesman-reactivate-icon"
          onClick={() => {
            hasUserToggledRef.current = true;
            persistCollapsedState(false);
          }}
          aria-label={`Open ${displaySalesmanName} panel (Manual Shopping ON)`}
          style={{
            position: "fixed",
            bottom: "20px",
            right: "20px",
            height: "44px",
            zIndex: 10020,
            background: primaryColor,
            color: "#fff",
            border: "none",
            borderRadius: "9999px",
            padding: "0 0.95rem",
            fontWeight: 700,
            fontSize: "0.8rem",
            boxShadow: "0 6px 20px rgba(0,0,0,0.2)",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            gap: "0.4rem",
          }}
        >
          <span style={{ fontSize: "1.1rem" }}>👨‍💼</span>
          <span>AI Salesman · Manual</span>
        </button>
      );
    }
    return (
      <button
        type="button"
        data-testid="salesman-icon"
        onClick={() => {
          hasUserToggledRef.current = true;
          persistCollapsedState(false);
          onPanelReopen?.();
        }}
        aria-label={`Open ${displaySalesmanName} AI Salesman`}
        style={{
          position: "fixed",
          bottom: "20px",
          right: "20px",
          height: "44px",
          zIndex: 10020,
          background: primaryColor,
          color: "#fff",
          border: "none",
          borderRadius: "9999px",
          padding: "0 0.95rem",
          fontWeight: 700,
          fontSize: "0.8rem",
          boxShadow: isSpeaking
            ? `0 0 0 4px ${primaryColor}33, 0 6px 20px rgba(0,0,0,0.22)`
            : "0 6px 20px rgba(0,0,0,0.2)",
          cursor: "pointer",
          display: "flex",
          alignItems: "center",
          gap: "0.4rem",
        }}
      >
        <span style={{ fontSize: "1.1rem" }}>👨‍💼</span>
        <span>{displaySalesmanName}</span>
      </button>
    );
  }

  /* ── Panel position — bottom-sheet on mobile (<900px), corner card on desktop, always on top ── */
  const panelStyle: React.CSSProperties = isNarrow
    ? {
        position: "fixed",
        left: 0,
        right: 0,
        bottom: 0,
        width: "100%",
        maxWidth: "100vw",
        maxHeight: "34vh",
        overflowY: "auto",
        borderRadius: "16px 16px 0 0",
        padding: "0.55rem 0.75rem",
        zIndex: 10020,
      }
    : {
        position: "fixed",
        right: "20px",
        bottom: "20px",
        width: "280px",
        maxHeight: "min(420px, 58vh)",
        overflowY: "auto",
        borderRadius: "16px",
        padding: "0.75rem",
        zIndex: 10020,
      };

  const isCheckoutRoute =
    typeof window !== "undefined" && window.location?.pathname?.includes("/checkout");
  const displayText = manualMode
    ? "Manual Shopping ON — agent abhi band hai. Agent wapas chalane ke liye neeche Manual Shopping OFF karein."
    : isListening && !isStopped && !isPaused && partialTranscript
    ? `Listening: "${partialTranscript}"`
    : replyText && !replyText.toLowerCase().includes("unavailable") && replyText.length > 5
    ? replyText
    : isCheckoutRoute
    ? "Aap form khud fill kar sakte hain ya apna naam, email, mobile aur address bata dein — main fill kar deta hoon."
    : `Ji sir, batayein ${storeName} mein aaj kya dekhna chahenge?`;

  return (
    <aside
      aria-label="AI Salesman assistant panel"
      data-testid="assistant-panel"
      data-sending={isSending ? "true" : "false"}
      data-mobile-sheet={isNarrow ? "true" : "false"}
      onTouchStart={(e) => {
        touchStartYRef.current = e.touches?.[0]?.clientY ?? null;
      }}
      onTouchEnd={(e) => {
        const startY = touchStartYRef.current;
        const endY = e.changedTouches?.[0]?.clientY ?? null;
        touchStartYRef.current = null;
        if (isNarrow && startY !== null && endY !== null && endY - startY > 45) {
          hasUserToggledRef.current = true;
          onPanelCollapse?.();
          persistCollapsedState(true);
        }
      }}
      style={{
        background: "#ffffff",
        border: `2px solid ${primaryColor}20`,
        boxShadow: "0 -4px 24px rgba(0,0,0,0.14)",
        boxSizing: "border-box",
        fontFamily: "var(--font-geist-sans), sans-serif",
        ...panelStyle,
      }}
    >
      {/* Mobile swipe-down grabber handle */}
      {isNarrow && (
        <div
          aria-hidden="true"
          style={{
            width: "36px",
            height: "4px",
            borderRadius: "9999px",
            background: "#d1d5db",
            margin: "0 auto 0.35rem auto",
          }}
        />
      )}

      {/* Header: capitalized name + close */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.4rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", minWidth: 0 }}>
          {isNarrow && (
            <AnimatedSalesmanCharacter
              state={characterState}
              size={38}
              primaryColor={primaryColor}
              reducedMotion={reducedMotion}
            />
          )}
          <span style={{ fontSize: "0.75rem", fontWeight: 800, color: "#111827", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {displaySalesmanName} · {storeName}
          </span>
        </div>
        <button
          type="button"
          onClick={() => {
            hasUserToggledRef.current = true;
            onPanelCollapse?.();
            persistCollapsedState(true);
          }}
          aria-label="Collapse"
          style={{
            background: "transparent",
            border: "none",
            color: "#9ca3af",
            fontSize: "1.1rem",
            cursor: "pointer",
            lineHeight: 1,
            flexShrink: 0,
          }}
        >
          &times;
        </button>
      </div>

      {/* Voice / Text segmented mode switcher + clear Manual Shopping ON/OFF toggle */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "0.35rem",
          marginTop: "0.35rem",
        }}
      >
        {renderModeSwitch(true)}
        <span
          data-testid="interaction-mode-badge"
          style={{
            fontSize: "0.66rem",
            fontWeight: 700,
            color: manualMode ? "#b45309" : interactionMode === "text" ? primaryColor : "#6b7280",
          }}
        >
          {manualMode ? "Agent OFF" : interactionMode === "text" ? "Text reply only" : "Voice + Text"}
        </span>
      </div>

      {/* Explicit Manual Shopping ON/OFF toggle inside panel */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "0.4rem",
          marginTop: "0.35rem",
          padding: "0.3rem 0.5rem",
          borderRadius: "8px",
          background: manualMode ? "#fef3c7" : "#f9fafb",
          border: manualMode ? "1px solid #f59e0b" : "1px solid #e5e7eb",
        }}
      >
        <span style={{ fontSize: "0.69rem", fontWeight: 700, color: manualMode ? "#92400e" : "#374151" }}>
          Manual Shopping
        </span>
        <button
          type="button"
          data-testid="manual-mode-toggle"
          aria-pressed={manualMode}
          onClick={() => {
            if (manualMode) {
              onToggleManualMode?.(false);
            } else {
              persistCollapsedState(true);
              if (onToggleManualMode) onToggleManualMode(true);
              else onManualMode();
            }
          }}
          style={{
            border: "none",
            borderRadius: "9999px",
            padding: "0.18rem 0.65rem",
            fontSize: "0.68rem",
            fontWeight: 800,
            cursor: "pointer",
            background: manualMode ? "#d97706" : "#e5e7eb",
            color: manualMode ? "#ffffff" : "#374151",
          }}
        >
          {manualMode ? "ON · Turn Off" : "OFF"}
        </button>
      </div>

      {/* Small character on desktop */}
      {!isNarrow && (
        <div style={{ display: "flex", justifyContent: "center", marginTop: "0.4rem" }}>
          <AnimatedSalesmanCharacter
            state={characterState}
            size={80}
            primaryColor={primaryColor}
            reducedMotion={reducedMotion}
          />
        </div>
      )}

      {/* Agent reply bubble */}
      <div
        style={{
          marginTop: isNarrow ? "0.25rem" : "0.4rem",
          fontSize: isNarrow ? "0.74rem" : "0.78rem",
          color: "#1f2937",
          lineHeight: 1.4,
          background: "#f9fafb",
          padding: isNarrow ? "0.35rem 0.5rem" : "0.5rem 0.6rem",
          borderRadius: "10px",
          borderLeft: `3px solid ${primaryColor}`,
          maxHeight: isNarrow ? "3.2em" : undefined,
          overflowY: isNarrow ? "auto" : undefined,
        }}
      >
        {displayText}
      </div>

      {/* Customer transcript */}
      {!partialTranscript && finalTranscript && !isNarrow && (
        <div style={{ fontSize: "0.7rem", color: "#6b7280", marginTop: "0.3rem" }}>
          You: &ldquo;{finalTranscript}&rdquo;
        </div>
      )}

      {/* Module 9 overlays (product card hidden inside mobile sheet so full catalog card stays visible above) */}
      {!isNarrow && actions.recommendedProduct && !actions.orderField && (
        <ProductMiniCard
          product={actions.recommendedProduct}
          primaryColor={primaryColor}
          onView={() =>
            window.dispatchEvent(
              new CustomEvent("salesman:action", {
                detail: { action: "open_product", product: actions.recommendedProduct, userInitiated: true },
              })
            )
          }
        />
      )}
      {actions.orderField && (
        <OrderCollectionCard
          field={actions.orderField}
          summary={actions.orderSummary}
          primaryColor={primaryColor}
        />
      )}
      {actions.orderStatus && <OrderStatusCard status={actions.orderStatus} />}

      {/* Agent paused indicator (semantic stop mode) */}
      {(isStopped || isPaused) && (
        <div
          role="status"
          style={{
            marginTop: "0.35rem",
            padding: "0.35rem 0.55rem",
            borderRadius: "8px",
            background: "#fef3c7",
            color: "#92400e",
            fontSize: "0.7rem",
            fontWeight: 700,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "0.4rem",
          }}
        >
          <span>⏸ Paused — say &ldquo;{salesmanName}&rdquo;</span>
          {onResume && (
            <button
              type="button"
              onClick={onResume}
              style={{
                border: "none",
                borderRadius: "6px",
                padding: "0.2rem 0.45rem",
                background: primaryColor,
                color: "#ffffff",
                fontSize: "0.68rem",
                fontWeight: 700,
                cursor: "pointer",
              }}
            >
              Resume
            </button>
          )}
        </div>
      )}

      {/* Voice / STT error hint if browser doesn't support or mic blocked */}
      {(micError || sttError) && (
        <div style={{ fontSize: "0.68rem", color: "#b91c1c", marginTop: "0.35rem", lineHeight: 1.35 }}>
          {micError || sttError}
        </div>
      )}

      {/* Text chat / typing input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (manualMode) return;
          const msg = draft.trim();
          if (!msg || !onSendMessage) return;
          setDraft("");
          void onSendMessage(msg);
        }}
        style={{ display: "flex", gap: "0.35rem", marginTop: "0.5rem" }}
      >
        <input
          ref={textInputRef}
          type="text"
          disabled={manualMode}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Type a message..."
          aria-label="Type a message to AI Salesman"
          style={{
            flex: 1,
            minWidth: 0,
            padding: "0.4rem 0.55rem",
            borderRadius: "8px",
            border: interactionMode === "text" && !manualMode ? `1.5px solid ${primaryColor}` : "1px solid #d1d5db",
            fontSize: "0.74rem",
            color: "#111827",
            background: manualMode ? "#f3f4f6" : "#ffffff",
            outline: "none",
          }}
        />
        <button
          type="submit"
          disabled={manualMode || !draft.trim()}
          aria-label="Send message"
          style={{
            padding: "0.4rem 0.7rem",
            borderRadius: "8px",
            border: "none",
            background: manualMode || !draft.trim() ? "#e5e7eb" : primaryColor,
            color: manualMode || !draft.trim() ? "#6b7280" : "#ffffff",
            fontSize: "0.72rem",
            fontWeight: 700,
            cursor: manualMode || !draft.trim() ? "not-allowed" : "pointer",
            flexShrink: 0,
          }}
        >
          {isSending ? "Send" : "Send"}
        </button>
      </form>

      {/* Mic On/Off, Pause/Resume & Shop Manually controls (all visible inside compact panel) */}
      <div style={{ display: "flex", gap: "0.35rem", marginTop: "0.45rem" }}>
        <button
          type="button"
          data-testid="pipeline-mic-btn"
          disabled={manualMode}
          onClick={() => {
            if (manualMode) return;
            if (interactionMode === "text") {
              onChangeInteractionMode?.("voice");
            } else {
              onToggleMic();
            }
          }}
          aria-pressed={!manualMode && interactionMode === "voice" && isListening}
          aria-label={isListening ? "Turn microphone off" : "Turn microphone on"}
          style={{
            flex: 1,
            padding: "0.42rem 0.3rem",
            borderRadius: "8px",
            border: !manualMode && interactionMode === "voice" && isListening ? `1px solid ${primaryColor}` : "1px solid #d1d5db",
            background: !manualMode && interactionMode === "voice" && isListening ? `${primaryColor}12` : "#f9fafb",
            color: !manualMode && interactionMode === "voice" && isListening ? primaryColor : "#4b5563",
            fontSize: "0.69rem",
            fontWeight: 700,
            cursor: manualMode ? "not-allowed" : "pointer",
            opacity: manualMode ? 0.55 : 1,
            whiteSpace: "nowrap",
          }}
        >
          {!manualMode && interactionMode === "voice" && isListening ? "🎙️ Mic On" : "🎤 Mic Off"}
        </button>
        <button
          type="button"
          data-testid="pipeline-pause-btn"
          disabled={manualMode}
          onClick={() => {
            if (manualMode) return;
            if (isStopped || isPaused) {
              onResume?.();
            } else if (onPause) {
              onPause();
            } else {
              onTogglePause();
            }
          }}
          style={{
            padding: "0.42rem 0.45rem",
            borderRadius: "8px",
            border: "1px solid #d1d5db",
            background: isStopped || isPaused ? "#fef3c7" : "#f9fafb",
            color: isStopped || isPaused ? "#92400e" : "#374151",
            fontSize: "0.7rem",
            fontWeight: 700,
            cursor: manualMode ? "not-allowed" : "pointer",
            opacity: manualMode ? 0.55 : 1,
            whiteSpace: "nowrap",
          }}
        >
          {isStopped || isPaused ? "▶ Resume" : "⏸ Pause"}
        </button>
        <button
          type="button"
          onClick={() => {
            if (manualMode) {
              onToggleManualMode?.(false);
            } else {
              persistCollapsedState(true);
              if (onToggleManualMode) onToggleManualMode(true);
              else onManualMode();
            }
          }}
          style={{
            flex: 1,
            padding: "0.42rem 0.35rem",
            borderRadius: "8px",
            border: `1px solid ${primaryColor}40`,
            background: manualMode ? "#fef3c7" : "transparent",
            color: manualMode ? "#92400e" : primaryColor,
            fontSize: "0.7rem",
            fontWeight: 700,
            cursor: "pointer",
            whiteSpace: "nowrap",
          }}
        >
          {manualMode ? "Turn Agent ON" : "Shop Manually"}
        </button>
      </div>
    </aside>
  );
}
