"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ConversationProvider, useConversation } from "@elevenlabs/react";
import api from "@/lib/api";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import AnimatedSalesmanCharacter from "./AnimatedSalesmanCharacter";
import WelcomeOverlay from "./WelcomeOverlay";
import { ProductMiniCard, OrderCollectionCard } from "./PanelOverlays";
import { useSalesmanActions } from "./useSalesmanActions";
import {
  buildCoreClientTools,
  createSalesmanCore,
  isManualShoppingCommand,
  isValidSavedCustomerName,
  resolveFrontendPersona,
} from "./salesmanCore";
import {
  customerNameKey,
  extractCustomerName,
  manualModeKey,
  resolveCharacterAnimation,
  welcomeGreetedKey,
  welcomeKey,
} from "./salesmanState";

interface TranscriptLine {
  id: string;
  role: "agent" | "user";
  text: string;
}

type MicPermissionState = "unknown" | "granted" | "denied";

function ElevenLabsSessionInner({
  subdomain,
  storeName,
  salesmanName,
  salesmanGender = "male",
  primaryColor,
  customerName,
  initialStage,
}: {
  subdomain: string;
  storeName: string;
  salesmanName: string;
  salesmanGender?: "male" | "female";
  primaryColor: string;
  customerName: string | null;
  initialStage?: "WELCOME" | "SHOPPING";
}) {
  const reducedMotion = useReducedMotion();
  const actions = useSalesmanActions(subdomain);
  const persona = resolveFrontendPersona(salesmanGender, salesmanName);
  const displaySalesmanName = persona.name;

  // Stage: WELCOME on first load (same black welcome screen), SHOPPING after valid name/skip/manual
  const [stage, setStage] = useState<"WELCOME" | "SHOPPING">(() => {
    if (initialStage) return initialStage;
    if (typeof window === "undefined" || !subdomain) return "WELCOME";
    try {
      const savedName = localStorage.getItem(customerNameKey(subdomain));
      if (isValidSavedCustomerName(savedName)) {
        sessionStorage.setItem(welcomeKey(subdomain), "1");
        return "SHOPPING";
      }
      if (sessionStorage.getItem(welcomeKey(subdomain)) === "1") return "SHOPPING";
      if (sessionStorage.getItem(manualModeKey(subdomain)) === "1") return "SHOPPING";
    } catch {}
    return "WELCOME";
  });
  const stageRef = useRef<"WELCOME" | "SHOPPING">(stage);
  useEffect(() => {
    stageRef.current = stage;
  }, [stage]);

  // Collapsed side icon by default once inside SHOPPING (or expanded when auto-entering after name)
  const [collapsed, setCollapsed] = useState(true);
  const [isNarrow, setIsNarrow] = useState(false);
  const [paused, setPaused] = useState(false);
  const [manualMode, setManualMode] = useState<boolean>(() => {
    if (typeof window === "undefined" || !subdomain) return false;
    try {
      return sessionStorage.getItem(manualModeKey(subdomain)) === "1";
    } catch {
      return false;
    }
  });
  const [detectedWelcomeName, setDetectedWelcomeName] = useState<string | null>(null);
  const [welcomeReply, setWelcomeReply] = useState<string>(
    `Assalam-o-Alaikum! Main ${displaySalesmanName} hoon, ${storeName} ka salesman. Aap ka naam kya hai?`
  );
  const [, setLockedCategory] = useState<string | null>(null);
  const [isMuted, setIsMuted] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [micPerm, setMicPerm] = useState<MicPermissionState>("unknown");
  const [errorText, setErrorText] = useState("");
  const [transcriptLines, setTranscriptLines] = useState<TranscriptLine[]>(() => {
    if (typeof window !== "undefined" && subdomain && (initialStage === "SHOPPING" || sessionStorage.getItem(welcomeKey(subdomain)) === "1")) {
      try {
        const saved = sessionStorage.getItem(`mb_el_transcript_${subdomain}`);
        if (saved) {
          const parsed = JSON.parse(saved);
          if (Array.isArray(parsed) && parsed.length > 0) return parsed;
        }
      } catch {}
      const isCheckout = window.location?.pathname?.includes("/checkout");
      return [
        {
          id: "resume-hint",
          role: "agent",
          text: isCheckout
            ? "Aap checkout form khud fill kar sakte hain ya mujhe apna naam, mobile aur address bata dein — main fill kar deta hoon."
            : "Ji sir, batayein kya dekhna chahenge?",
        },
      ];
    }
    return [
      {
        id: "welcome-hint",
        role: "agent",
        text: `Assalam-o-Alaikum! Main ${displaySalesmanName} hoon. Baat shuru karne ke liye Start Talking dabayein — main pehle aap ka naam jaanoonga.`,
      },
    ];
  });

  useEffect(() => {
    if (typeof window === "undefined" || !subdomain || stage !== "SHOPPING") return;
    try {
      sessionStorage.setItem(`mb_el_transcript_${subdomain}`, JSON.stringify(transcriptLines.slice(-10)));
    } catch {}
  }, [transcriptLines, subdomain, stage]);

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(max-width: 900px)");
    const apply = () => setIsNarrow(mq.matches);
    apply();
    mq.addEventListener("change", apply);
    const onCollapseForCard = () => setCollapsed(true);
    window.addEventListener("salesman:collapse_for_card", onCollapseForCard);
    return () => {
      mq.removeEventListener("change", apply);
      window.removeEventListener("salesman:collapse_for_card", onCollapseForCard);
    };
  }, []);

  const handleCustomerNameCapturedRef = useRef<(name: string) => void>(() => {});
  const handleManualModeActiveRef = useRef<(enabled: boolean) => void>(() => {});

  const core = useMemo(
    () =>
      createSalesmanCore({
        mode: "elevenlabs",
        storeSlug: subdomain,
        storeName,
        salesmanName: persona.name,
        salesmanGender: persona.gender,
        customerName,
        hooks: {
          onPausedChange: setPaused,
          onManualModeChange: (enabled) => handleManualModeActiveRef.current(enabled),
          onCustomerNameChange: (name) => handleCustomerNameCapturedRef.current(name),
          onCategoryChange: setLockedCategory,
          onStatusMessage: (msg) => {
            setTranscriptLines((prev) => [
              ...prev.slice(-14),
              {
                id: `sys-${Date.now()}`,
                role: "agent",
                text:
                  msg === "Paused"
                    ? "Paused — waiting silently."
                    : msg === "Manual Mode"
                    ? "Manual browsing active."
                    : "Resumed.",
              },
            ]);
          },
        },
      }),
    [subdomain, storeName, persona.name, persona.gender, customerName],
  );

  // Sync manual state + initial single greeting emission once per session on WELCOME
  useEffect(() => {
    if (manualMode) {
      core.state.manualMode = true;
    }
    if (stageRef.current === "WELCOME" && !manualMode) {
      try {
        if (sessionStorage.getItem(welcomeGreetedKey(subdomain)) !== "1") {
          sessionStorage.setItem(welcomeGreetedKey(subdomain), "1");
          core.emit("greeting", { salesman_name: persona.name, salesman_gender: persona.gender });
        }
      } catch {
        core.emit("greeting", { salesman_name: persona.name, salesman_gender: persona.gender });
      }
    }
  }, [core, subdomain, persona.name, persona.gender, manualMode]);

  const clientTools = useMemo(() => buildCoreClientTools(core), [core]);

  const setPausedSynced = useCallback(
    (next: boolean) => {
      core.emit(next ? "pause" : "resume", {});
    },
    [core],
  );

  const resolvedCustomerName = useMemo(() => {
    if (customerName && customerName.trim()) return customerName.trim();
    if (typeof window !== "undefined") {
      try {
        const stored = localStorage.getItem(customerNameKey(subdomain));
        if (stored && stored.trim()) return stored.trim();
      } catch {}
    }
    return undefined;
  }, [customerName, subdomain]);

  const conversation = useConversation({
    micMuted: isMuted || paused || manualMode,
    onConnect: () => {
      console.log("[ElevenLabs][Session] Connected", {
        store_slug: subdomain,
        salesman_name: displaySalesmanName,
        salesman_gender: persona.gender,
      });
      setConnecting(false);
      setErrorText("");
      // One greeting source only: NEVER send contextual_update onConnect that repeats greeting/name ask.
    },
    onDisconnect: () => {
      console.log("[ElevenLabs][Session] Disconnected");
      setConnecting(false);
    },
    onError: (msg) => {
      setConnecting(false);
      const errStr = typeof msg === "string" ? msg : "ElevenLabs connection error.";
      console.warn("[ElevenLabs][Session] Error:", errStr);
      setErrorText(errStr);
    },
    onMessage: (evt) => {
      if (!evt || typeof evt !== "object") return;
      if (core.state.manualMode) return;
      const e = evt as { source?: string; message?: string };
      const txt = (e.message || "").trim();
      if (!txt) return;
      const role: "agent" | "user" = e.source === "user" ? "user" : "agent";

      if (role === "user" && isManualShoppingCommand(txt)) {
        core.emit("manual_mode", { enabled: true, source: "voice" });
        return;
      }

      setTranscriptLines((prev) => [...prev.slice(-14), { id: `${Date.now()}-${Math.random()}`, role, text: txt }]);

      if (role === "agent" && stageRef.current === "WELCOME") {
        setWelcomeReply(txt);
      }

      if (role === "user") {
        if (!core.state.customerName) {
          const extracted = extractCustomerName(txt, { expectingName: true });
          if (extracted.kind === "name") {
            core.emit("name_captured", { customer_name: extracted.value });
            return;
          }
          // Non-name / salam / command during WELCOME -> stay on Welcome and polite re-ask once
          if (stageRef.current === "WELCOME") {
            setWelcomeReply("Aap ka naam kya hai sir?");
          }
        }
      }
    },
  });

  handleCustomerNameCapturedRef.current = (name: string) => {
    setDetectedWelcomeName(name);
    if (stageRef.current === "WELCOME") {
      try { sessionStorage.setItem(welcomeKey(subdomain), "1"); } catch {}
      setStage("SHOPPING");
      // Default to compact corner icon on both desktop & mobile unless explicitly opened
      setCollapsed(true);
    }
  };

  handleManualModeActiveRef.current = (enabled: boolean) => {
    setManualMode(enabled);
    if (enabled) {
      setConnecting(false);
      setStage("SHOPPING");
      try {
        sessionStorage.setItem(welcomeKey(subdomain), "1");
        sessionStorage.setItem(manualModeKey(subdomain), "1");
      } catch {}
      try {
        conversation.endSession();
      } catch {}
    } else {
      try {
        sessionStorage.removeItem(manualModeKey(subdomain));
      } catch {}
    }
  };

  const skipWelcome = useCallback(() => {
    try { sessionStorage.setItem(welcomeKey(subdomain), "1"); } catch {}
    setStage("SHOPPING");
  }, [subdomain]);

  const enterManualShopping = useCallback(() => {
    core.emit("manual_mode", { enabled: true });
  }, [core]);

  const reactivateFromManual = useCallback(() => {
    core.emit("resume", {});
    setCollapsed(false);
  }, [core]);

  const isConnected = conversation.status === "connected";
  const isSpeaking = isConnected && conversation.isSpeaking;
  const isListening = isConnected && !isMuted && !paused && !isSpeaking;

  // Test/runtime inspection hook for status/client tools without touching production UI behavior
  useEffect(() => {
    if (typeof window === "undefined") return;
    (window as any).__mbElevenLabsTools = clientTools;
    return () => {
      try { delete (window as any).__mbElevenLabsTools; } catch {}
    };
  }, [clientTools]);

  const startTalking = useCallback(async () => {
    if (isConnected || connecting) return;
    setConnecting(true);
    setErrorText("");

    // Explicitly request mic permission on user tap before starting ElevenLabs session
    if (typeof navigator !== "undefined" && navigator.mediaDevices?.getUserMedia) {
      try {
        const probeStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        probeStream.getTracks().forEach((t) => t.stop());
        setMicPerm("granted");
      } catch {
        setMicPerm("denied");
        setConnecting(false);
        setErrorText("Microphone permission denied. Please allow mic access in Chrome to talk.");
        return;
      }
    }

    try {
      const res = await api.post("/assistant/elevenlabs/signed_url", {
        store_slug: subdomain,
        ...(resolvedCustomerName ? { customer_name: resolvedCustomerName } : {}),
      });
      const signedUrl = res.data?.signed_url;
      if (!signedUrl) {
        throw new Error("Missing signed URL from server.");
      }
      const dyn = res.data?.dynamic_variables || {};

      await conversation.startSession({
        signedUrl,
        clientTools,
        dynamicVariables: {
          salesman_name: dyn.salesman_name || displaySalesmanName,
          salesman_gender: dyn.salesman_gender || persona.gender,
          persona_instruction: dyn.persona_instruction || persona.personaPromptNote,
          store_name: dyn.store_name || storeName,
          store_slug: dyn.store_slug || subdomain,
          ...(resolvedCustomerName ? { customer_name: resolvedCustomerName } : {}),
        },
      });
    } catch (err: any) {
      setConnecting(false);
      setErrorText(err?.response?.data?.detail || err?.message || "Unable to start ElevenLabs call.");
    }
  }, [isConnected, connecting, subdomain, resolvedCustomerName, conversation, clientTools, displaySalesmanName, storeName]);

  const endCall = useCallback(() => {
    core.emit("resume", {});
    setConnecting(false);
    try {
      conversation.endSession();
    } catch {}
  }, [conversation, core]);

  const characterState = resolveCharacterAnimation({
    agentDisabled: false,
    manualMode,
    paused,
    muted: isMuted,
    isSpeaking,
    isTranscribing: connecting,
    isUserSpeaking: isListening,
    isListening,
    micPermissionDenied: micPerm === "denied",
  });

  const statusText = manualMode
    ? "Manual"
    : paused
    ? "Paused"
    : connecting
    ? "Connecting..."
    : isSpeaking
    ? "Speaking"
    : isListening
    ? "Listening"
    : isConnected
    ? "Connected"
    : "Ready";

  /* ── Stage A: Full-screen black Welcome character (parity with pipeline) ── */
  if (stage === "WELCOME" && !manualMode) {
    return (
      <WelcomeOverlay
        storeName={storeName}
        salesmanName={displaySalesmanName}
        replyText={welcomeReply}
        partialTranscript=""
        micError={errorText || (micPerm === "denied" ? "Microphone permission denied." : "")}
        characterState={characterState}
        primaryColor={primaryColor}
        reducedMotion={reducedMotion}
        isListening={isListening}
        isSpeaking={isSpeaking}
        isTranscribing={connecting}
        autoplayBlocked={false}
        detectedName={detectedWelcomeName}
        showVoiceStartCta={!isConnected}
        voiceConnecting={connecting}
        onNameSubmitted={(name) => {
          if (name) {
            core.emit("name_captured", { customer_name: name });
          } else {
            skipWelcome();
          }
        }}
        onStartShopping={skipWelcome}
        onManualShopping={enterManualShopping}
        onStartVoice={() => void startTalking()}
        onEnableVoice={() => void startTalking()}
        voiceEnabled={isConnected}
      />
    );
  }

  /* ── Manual Shopping collapsed icon: opens panel ONLY (never auto-reactivates agent!) ── */
  if (manualMode && collapsed) {
    return (
      <button
        type="button"
        data-testid="salesman-reactivate-icon"
        onClick={() => setCollapsed(false)}
        aria-label="Open AI Salesman panel (Manual Shopping ON)"
        style={{
          position: "fixed",
          bottom: isNarrow ? "16px" : "20px",
          right: isNarrow ? "16px" : "20px",
          height: isNarrow ? "50px" : "44px",
          padding: "0 0.95rem",
          zIndex: 10020,
          background: primaryColor,
          color: "#ffffff",
          border: "none",
          borderRadius: "9999px",
          boxShadow: "0 8px 22px rgba(0,0,0,0.22)",
          cursor: "pointer",
          display: "flex",
          alignItems: "center",
          gap: "0.45rem",
          fontWeight: 700,
          fontSize: "0.8rem",
        }}
      >
        <span style={{ fontSize: "1.1rem" }} aria-hidden="true">👨‍💼</span>
        <span>AI Salesman · Manual</span>
      </button>
    );
  }

  /* ── Default compact side icon (leaves storefront completely open) ── */
  if (collapsed) {
    return (
      <button
        type="button"
        data-testid="elevenlabs-icon"
        onClick={() => setCollapsed(false)}
        aria-label={`Open ${displaySalesmanName} ElevenLabs Voice Salesman`}
        style={{
          position: "fixed",
          bottom: isNarrow ? "16px" : "20px",
          right: isNarrow ? "16px" : "20px",
          height: isNarrow ? "52px" : "44px",
          width: isNarrow ? "52px" : "auto",
          padding: isNarrow ? 0 : "0 0.95rem",
          zIndex: 10020,
          background: primaryColor,
          color: "#ffffff",
          border: "none",
          borderRadius: "9999px",
          boxShadow: isConnected
            ? `0 0 0 4px ${primaryColor}33, 0 8px 22px rgba(0,0,0,0.22)`
            : "0 8px 22px rgba(0,0,0,0.2)",
          cursor: "pointer",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: "0.45rem",
          fontWeight: 700,
          fontSize: "0.8rem",
        }}
      >
        <span style={{ fontSize: isNarrow ? "1.35rem" : "1.05rem" }} aria-hidden="true">
          🎙️
        </span>
        {!isNarrow && <span>{isConnected ? `${displaySalesmanName} · ${statusText}` : `Talk to ${displaySalesmanName}`}</span>}
      </button>
    );
  }

  /* ── Dedicated ElevenLabs Realtime Panel (zero pipeline Mic Off / text input) ── */
  const panelStyle: React.CSSProperties = isNarrow
    ? {
        position: "fixed",
        left: 0,
        right: 0,
        bottom: 0,
        width: "100%",
        maxWidth: "100vw",
        maxHeight: "42vh",
        overflowY: "auto",
        borderRadius: "16px 16px 0 0",
        padding: "0.65rem 0.85rem",
        zIndex: 10020,
      }
    : {
        position: "fixed",
        right: "20px",
        bottom: "20px",
        width: "290px",
        borderRadius: "16px",
        padding: "0.85rem",
        zIndex: 10020,
      };

  return (
    <aside
      aria-label="ElevenLabs Realtime Voice Salesman"
      data-testid="elevenlabs-panel"
      style={{
        background: "#ffffff",
        border: `2px solid ${primaryColor}25`,
        boxShadow: "0 10px 30px rgba(0,0,0,0.16)",
        boxSizing: "border-box",
        fontFamily: "var(--font-geist-sans), sans-serif",
        ...panelStyle,
      }}
    >
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.5rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", minWidth: 0 }}>
          <AnimatedSalesmanCharacter
            state={characterState}
            size={isNarrow ? 34 : 42}
            primaryColor={primaryColor}
            reducedMotion={reducedMotion}
          />
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: "0.78rem", fontWeight: 800, color: "#111827", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {displaySalesmanName} · {storeName}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.35rem", marginTop: "2px" }}>
              <span
                data-testid="elevenlabs-status"
                style={{
                  fontSize: "0.66rem",
                  fontWeight: 700,
                  padding: "1px 6px",
                  borderRadius: "9999px",
                  background: isConnected ? "#dcfce7" : "#f3f4f6",
                  color: isConnected ? "#166534" : "#374151",
                }}
              >
                {statusText}
              </span>
              <span style={{ fontSize: "0.64rem", color: micPerm === "denied" ? "#b91c1c" : "#6b7280" }}>
                Mic: {micPerm === "granted" ? "Allowed" : micPerm === "denied" ? "Blocked" : "Ready"}
              </span>
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setCollapsed(true)}
          aria-label="Minimize panel"
          style={{
            background: "transparent",
            border: "none",
            color: "#9ca3af",
            fontSize: "1.15rem",
            cursor: "pointer",
            lineHeight: 1,
          }}
        >
          &times;
        </button>
      </div>

      {/* Live transcript lines */}
      <div
        data-testid="elevenlabs-transcript"
        style={{
          marginTop: "0.55rem",
          background: "#f9fafb",
          borderRadius: "10px",
          padding: "0.5rem 0.6rem",
          maxHeight: isNarrow ? "92px" : "130px",
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: "0.35rem",
          borderLeft: `3px solid ${primaryColor}`,
        }}
      >
        {transcriptLines.map((line) => (
          <div
            key={line.id}
            style={{
              fontSize: "0.73rem",
              lineHeight: 1.38,
              color: line.role === "user" ? "#4b5563" : "#111827",
              fontWeight: line.role === "user" ? 500 : 600,
            }}
          >
            {line.role === "user" ? `You: ${line.text}` : line.text}
          </div>
        ))}
      </div>

      {/* Product / Order overlay from client tools */}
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
        <OrderCollectionCard field={actions.orderField} summary={actions.orderSummary} primaryColor={primaryColor} />
      )}

      {errorText && (
        <div role="alert" style={{ fontSize: "0.68rem", color: "#b91c1c", marginTop: "0.4rem", lineHeight: 1.35 }}>
          {errorText}
        </div>
      )}

      {/* Manual Shopping ON/OFF toggle control inside ElevenLabs panel */}
      <div
        style={{
          marginTop: "0.5rem",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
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
          onClick={() => (manualMode ? reactivateFromManual() : enterManualShopping())}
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

      {/* Primary Start Talking / Connected Controls (no pipeline Mic Off / Type a message) */}
      <div style={{ display: "flex", gap: "0.4rem", marginTop: "0.6rem" }}>
        {!isConnected ? (
          <button
            type="button"
            data-testid="elevenlabs-start-btn"
            disabled={connecting || manualMode}
            onClick={() => void startTalking()}
            style={{
              flex: 1,
              padding: "0.55rem 0.75rem",
              borderRadius: "10px",
              border: "none",
              background: manualMode ? "#9ca3af" : primaryColor,
              color: "#ffffff",
              fontSize: "0.78rem",
              fontWeight: 800,
              cursor: manualMode ? "not-allowed" : connecting ? "wait" : "pointer",
              opacity: connecting || manualMode ? 0.75 : 1,
            }}
          >
            {manualMode ? "Manual Shopping ON" : connecting ? "Connecting Voice..." : "🎙️ Start Talking"}
          </button>
        ) : (
          <>
            <button
              type="button"
              data-testid="elevenlabs-pause-btn"
              onClick={() => setPausedSynced(!paused)}
              style={{
                flex: 1,
                padding: "0.45rem 0.4rem",
                borderRadius: "8px",
                border: "1px solid #d1d5db",
                background: paused ? "#fef3c7" : "#ffffff",
                color: paused ? "#92400e" : "#111827",
                fontSize: "0.72rem",
                fontWeight: 700,
                cursor: "pointer",
              }}
            >
              {paused ? "▶ Resume" : "⏸ Pause"}
            </button>
            <button
              type="button"
              onClick={() => {
                const next = !isMuted;
                setIsMuted(next);
                try {
                  conversation.setVolume({ volume: next ? 0 : 1 });
                } catch {}
              }}
              style={{
                padding: "0.45rem 0.55rem",
                borderRadius: "8px",
                border: "1px solid #d1d5db",
                background: "#ffffff",
                color: "#374151",
                fontSize: "0.72rem",
                fontWeight: 700,
                cursor: "pointer",
              }}
            >
              {isMuted ? "🔇" : "🔊"}
            </button>
            <button
              type="button"
              data-testid="elevenlabs-manual-btn"
              onClick={() => core.emit(manualMode ? "resume" : "manual_mode", { enabled: !manualMode })}
              title="Toggle manual browsing mode"
              style={{
                padding: "0.45rem 0.5rem",
                borderRadius: "8px",
                border: "1px solid #d1d5db",
                background: manualMode ? "#e0f2fe" : "#ffffff",
                color: manualMode ? "#0369a1" : "#374151",
                fontSize: "0.7rem",
                fontWeight: 700,
                cursor: "pointer",
              }}
            >
              {manualMode ? "Auto" : "Manual"}
            </button>
            <button
              type="button"
              data-testid="elevenlabs-end-btn"
              onClick={endCall}
              style={{
                padding: "0.45rem 0.7rem",
                borderRadius: "8px",
                border: "none",
                background: "#dc2626",
                color: "#ffffff",
                fontSize: "0.72rem",
                fontWeight: 800,
                cursor: "pointer",
              }}
            >
              End
            </button>
          </>
        )}
      </div>
    </aside>
  );
}

export default function ElevenLabsRealtimeExperience({
  subdomain,
  storeName,
  salesmanName,
  salesmanGender = "male",
  primaryColor = "#1a5c38",
  customerName = null,
  initialStage,
}: {
  subdomain: string;
  storeName: string;
  salesmanName: string;
  salesmanGender?: "male" | "female";
  primaryColor?: string;
  customerName?: string | null;
  initialStage?: "WELCOME" | "SHOPPING";
}) {
  return (
    <ConversationProvider>
      <ElevenLabsSessionInner
        subdomain={subdomain}
        storeName={storeName}
        salesmanName={salesmanName}
        salesmanGender={salesmanGender}
        primaryColor={primaryColor}
        customerName={customerName}
        initialStage={initialStage}
      />
    </ConversationProvider>
  );
}
