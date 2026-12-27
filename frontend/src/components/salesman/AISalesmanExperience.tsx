"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import api from "@/lib/api";
import { useVoiceSalesman } from "@/hooks/useVoiceSalesman";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import { assistantWebSocket } from "@/services/assistantWebSocket";
import WelcomeOverlay from "./WelcomeOverlay";
import AssistantPanel from "./AssistantPanel";
import ElevenLabsRealtimeExperience from "./ElevenLabsRealtimeExperience";
import { useSalesmanActions } from "./useSalesmanActions";
import {
  agentDisabledKey,
  customerNameKey,
  extractCustomerName,
  findVoiceOption,
  formatSalesmanName,
  manualModeKey,
  resolveAssistantUiState,
  resolveCharacterAnimation,
  voiceForLanguage,
  voicePrefKey,
  welcomeKey,
} from "./salesmanState";

/**
 * AISalesmanExperience (Module 10 orchestrator)
 * ---------------------------------------------
 * Layers the animated AI Salesman experience over the EXISTING storefront:
 *
 *   Mode A: full-screen black welcome (character centered, greeting,
 *           optional customer-name interaction, voice-enable consent).
 *   Transition: welcome fades out, panel slides in from center toward the
 *           left, existing storefront is revealed untouched underneath.
 *   Mode B: persistent left-side (desktop) / bottom-sheet (mobile) assistant
 *           panel with microphone, mute, stop, pause, disable, manual-mode
 *           and neutral voice-preference controls.
 *
 * It reuses the existing voice hook, WebSocket session id, chat endpoint and
 * global `salesman:action` event contract — no existing file had to change.
 */
type Stage = "WELCOME" | "TRANSITIONING" | "SHOPPING";

export default function AISalesmanExperience({
  subdomain,
  storeName,
  primaryColor = "#1a5c38",
}: {
  subdomain: string;
  storeName: string;
  primaryColor?: string;
}) {
  const [voiceMode, setVoiceMode] = useState<"loading" | "pipeline" | "elevenlabs">("loading");
  const [salesmanName, setSalesmanName] = useState<string>("Ahamd");
  const [customerName, setCustomerName] = useState<string | null>(null);

  useEffect(() => {
    if (!subdomain) return;
    let active = true;
    try {
      setCustomerName(localStorage.getItem(customerNameKey(subdomain)));
    } catch {}
    api
      .get(`/assistant/elevenlabs/config/${subdomain}`)
      .then((res) => {
        if (!active) return;
        const mode = res.data?.voice_mode === "elevenlabs" ? "elevenlabs" : "pipeline";
        if (res.data?.salesman_name) setSalesmanName(String(res.data.salesman_name));
        setVoiceMode(mode);
      })
      .catch(() => {
        if (active) setVoiceMode("pipeline");
      });
    return () => {
      active = false;
    };
  }, [subdomain]);

  if (voiceMode === "loading") {
    return null;
  }

  if (voiceMode === "elevenlabs") {
    return (
      <ElevenLabsRealtimeExperience
        subdomain={subdomain}
        storeName={storeName}
        salesmanName={salesmanName}
        primaryColor={primaryColor}
        customerName={customerName}
      />
    );
  }

  return (
    <PipelineSalesmanExperience
      subdomain={subdomain}
      storeName={storeName}
      primaryColor={primaryColor}
    />
  );
}

function PipelineSalesmanExperience({
  subdomain,
  storeName,
  primaryColor = "#1a5c38",
}: {
  subdomain: string;
  storeName: string;
  primaryColor?: string;
}) {
  const reducedMotion = useReducedMotion();
  const actions = useSalesmanActions(subdomain);

  const [stage, setStage] = useState<Stage>(() => {
    if (typeof window !== "undefined" && subdomain) {
      try {
        return sessionStorage.getItem(welcomeKey(subdomain)) === "1" ? "SHOPPING" : "WELCOME";
      } catch {}
    }
    return "WELCOME";
  });
  const [agentDisabled, setAgentDisabled] = useState(false);
  const [manualMode, setManualMode] = useState(false);
  const [paused, setPaused] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [selectedVoiceId, setSelectedVoiceId] = useState<string | null>(null);
  const [pendingRedirectName, setPendingRedirectName] = useState<string | null>(null);
  const redirectTriggeredRef = useRef(false);
  const welcomeStateRef = useRef<"GREETING" | "WAITING_FOR_NAME" | "NAME_CAPTURED" | "STORE_OPEN">("GREETING");
  const transitionLogRef = useRef<Array<{ state: string; ts: string; name?: string }>>([]);
  const nameCapturedAtRef = useRef<number | null>(null);

  const logWelcomeTransition = useCallback((nextState: "GREETING" | "WAITING_FOR_NAME" | "NAME_CAPTURED" | "STORE_OPEN", name?: string) => {
    const entry = { state: nextState, ts: new Date().toISOString(), ...(name ? { name } : {}) };
    transitionLogRef.current.push(entry);
    welcomeStateRef.current = nextState;
    if (typeof window !== "undefined") {
      (window as any).__mbStateTransitions = transitionLogRef.current;
    }
    console.log("[StateTransition]", entry);
  }, []);

  const preferredVoices = useMemo(() => {
    const opt = findVoiceOption(selectedVoiceId);
    return opt ? { urdu: opt.urduVoice, english: opt.englishVoice } : null;
  }, [selectedVoiceId]);

  const handleBackendCustomerName = useCallback(
    (name: string) => {
      if (!name || welcomeStateRef.current === "STORE_OPEN" || redirectTriggeredRef.current) return;
      if (!nameCapturedAtRef.current) nameCapturedAtRef.current = Date.now();
      try { localStorage.setItem(customerNameKey(subdomain), name); } catch {}
      setPendingRedirectName((prev) => prev || name);
    },
    [subdomain],
  );

  const voice = useVoiceSalesman(subdomain, {
    preferredVoices,
    isWelcomeStage: stage === "WELCOME",
    onCustomerNameDetected: handleBackendCustomerName,
  });

  // Restore persisted per-store experience flags (session storage only).
  // One-time mount initialization of session-scoped UI flags; no cascading
  // re-renders occur afterwards, which keeps the Module 10 rerender budget.
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    if (typeof window === "undefined" || !subdomain) return;
    try {
      const seenWelcome = sessionStorage.getItem(welcomeKey(subdomain)) === "1";
      if (redirectTriggeredRef.current || welcomeStateRef.current === "STORE_OPEN") {
        setStage("SHOPPING");
      } else {
        setStage(seenWelcome ? "SHOPPING" : "WELCOME");
        if (seenWelcome) {
          logWelcomeTransition("STORE_OPEN");
        } else {
          logWelcomeTransition("GREETING");
          logWelcomeTransition("WAITING_FOR_NAME");
        }
      }
      setAgentDisabled(sessionStorage.getItem(agentDisabledKey(subdomain)) === "1");
      setManualMode(sessionStorage.getItem(manualModeKey(subdomain)) === "1");
      const pref = localStorage.getItem(voicePrefKey(subdomain));
      setSelectedVoiceId(pref && findVoiceOption(pref) ? pref : null);
    } catch {}
  }, [subdomain, logWelcomeTransition]);
  /* eslint-enable react-hooks/set-state-in-effect */

  const micPermissionDenied = Boolean(voice.micError);

  const signals = useMemo(
    () => ({
      agentDisabled,
      manualMode,
      paused,
      muted: voice.isMuted,
      isSpeaking: voice.isSpeaking,
      isTranscribing: voice.isTranscribing,
      isUserSpeaking: voice.isListening && voice.isUserSpeaking,
      isListening: voice.isListening,
      micPermissionDenied,
    }),
    [agentDisabled, manualMode, paused, voice.isMuted, voice.isSpeaking, voice.isTranscribing,
      voice.isUserSpeaking, voice.isListening, micPermissionDenied],
  );

  const characterState = resolveCharacterAnimation(signals);
  const uiState = resolveAssistantUiState(signals);
  const statusLabel =
    uiState === "SPEAKING" ? "🗣️ Speaking with you"
    : uiState === "THINKING" ? "⚙️ Thinking…"
    : uiState === "LISTENING" ? "👂 Listening to you"
    : uiState === "MUTED" ? "🔇 Muted"
    : uiState === "PAUSED" ? "⏸ Paused"
    : "🟢 Ready to help";

  // Welcome-stage character behaves as greeting until real audio events arrive.
  const welcomeCharacterState =
    voice.isSpeaking
      ? "speaking"
      : voice.isTranscribing
      ? "thinking"
      : voice.isUserSpeaking || voice.isListening
      ? "listening"
      : "greeting";

  // Build a warm greeting using store name and salesman name.
  // Falls back to voice.salesmanReply when backend welcome is loaded.
  const defaultGreeting = `Assalam-o-Alaikum! Main ${formatSalesmanName(voice.salesmanName, "Ahamd")} hoon. Aap ka naam kya hai?`;
  const greetingReply =
    voice.salesmanReply &&
    voice.salesmanReply.length > 20 &&
    !voice.salesmanReply.toLowerCase().includes("unavailable") &&
    !voice.salesmanReply.toLowerCase().includes("swaagat")
      ? voice.salesmanReply
      : defaultGreeting;

  // Voice-activated navigation: immediately on name capture during WELCOME,
  // latch permanently so duplicate name events can NEVER re-trigger welcome
  // or revert to WAITING_FOR_NAME.
  const transitionToStoreWithName = useCallback(
    (name: string) => {
      if (redirectTriggeredRef.current || welcomeStateRef.current === "STORE_OPEN") {
        console.log("[StateTransition] Duplicate welcome redirect blocked for:", name);
        return;
      }
      redirectTriggeredRef.current = true;
      const capturedAt = nameCapturedAtRef.current || Date.now();
      logWelcomeTransition("NAME_CAPTURED", name);
      try { sessionStorage.setItem(welcomeKey(subdomain), "1"); } catch {}
      try { localStorage.setItem(customerNameKey(subdomain), name); } catch {}
      voice.markWelcomeDismissed();
      setPendingRedirectName(null);
      setStage("SHOPPING");
      logWelcomeTransition("STORE_OPEN", name);
      const redirectMs = Math.max(0, Date.now() - capturedAt);
      console.log("[Voice][Nav] Welcome -> Store redirect completed in ms:", redirectMs, { name });
      voice.greetWithName(name);
    },
    [subdomain, voice, logWelcomeTransition],
  );

  useEffect(() => {
    if (stage !== "WELCOME") return;
    const spoken = (voice.finalTranscript || voice.currentText || "").trim();
    if (!spoken) return;
    const extracted = extractCustomerName(spoken, { expectingName: true });
    if (extracted.kind === "name") {
      if (!nameCapturedAtRef.current) {
        nameCapturedAtRef.current = Date.now();
      }
      try { localStorage.setItem(customerNameKey(subdomain), extracted.value); } catch {}
      setPendingRedirectName((prev) => prev || extracted.value);
    }
  }, [stage, voice.finalTranscript, voice.currentText, subdomain]);

  useEffect(() => {
    if (stage !== "WELCOME" || !pendingRedirectName || redirectTriggeredRef.current) return;
    transitionToStoreWithName(pendingRedirectName);
  }, [stage, pendingRedirectName, transitionToStoreWithName]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const onCancelActions = () => {};
    window.addEventListener("salesman:cancel_actions", onCancelActions);
    return () => window.removeEventListener("salesman:cancel_actions", onCancelActions);
  }, []);

  // Ensure microphone starts/restarts cleanly whenever entering SHOPPING stage
  useEffect(() => {
    if (stage !== "SHOPPING") return;
    if (agentDisabled || manualMode || paused || voice.isStopped) return;
    if (!voice.isSpeaking && !voice.isListening) {
      const t = window.setTimeout(() => {
        if (!voice.isSpeaking && !voice.isStopped) {
          console.log("[Voice][StageSync] SHOPPING active — starting mic");
          voice.startMic();
        }
      }, 200);
      return () => window.clearTimeout(t);
    }
  }, [stage, agentDisabled, manualMode, paused, voice.isStopped, voice.isSpeaking, voice.isListening, voice]);

  // Optional typed-name submission — immediately moves to store and greets by name.
  const submitName = useCallback(
    async (name: string | null, acknowledged: boolean) => {
      if (name && acknowledged) {
        if (!nameCapturedAtRef.current) nameCapturedAtRef.current = Date.now();
        setPendingRedirectName(name);
        transitionToStoreWithName(name);
        return;
      }
      try { sessionStorage.setItem(welcomeKey(subdomain), "1"); } catch {}
      voice.markWelcomeDismissed();
      setStage("SHOPPING");
      voice.startMic();
    },
    [subdomain, transitionToStoreWithName, voice],
  );

  const skipWelcome = useCallback(() => {
    redirectTriggeredRef.current = true;
    voice.markWelcomeDismissed();
    try { sessionStorage.setItem(welcomeKey(subdomain), "1"); } catch {}
    setStage("SHOPPING");
    voice.startMic();
  }, [subdomain, voice]);

  const enableVoice = useCallback(() => {
    setVoiceEnabled(true);
    if (!voice.isListening) voice.toggleMic();
  }, [voice]);

  const togglePause = useCallback(() => {
    if (paused) {
      setPaused(false);
    } else {
      if (voice.isListening) voice.toggleMic();
      voice.stopSpeaking();
      setPaused(true);
    }
  }, [paused, voice]);

  const disableAgent = useCallback(() => {
    if (voice.isListening) voice.toggleMic();
    voice.stopSpeaking();
    setAgentDisabled(true);
    try { sessionStorage.setItem(agentDisabledKey(subdomain), "1"); } catch {}
  }, [voice, subdomain]);

  const activateManualMode = useCallback(() => {
    if (voice.isListening) voice.toggleMic();
    voice.stopSpeaking();
    setManualMode(true);
    try { sessionStorage.setItem(manualModeKey(subdomain), "1"); } catch {}
  }, [voice, subdomain]);

  const reactivateAgent = useCallback(() => {
    setAgentDisabled(false);
    setManualMode(false);
    setPaused(false);
    try {
      sessionStorage.removeItem(agentDisabledKey(subdomain));
      sessionStorage.removeItem(manualModeKey(subdomain));
    } catch {}
    voice.startMic();
  }, [subdomain, voice]);

  const previewVoice = useCallback(
    (voiceId: string) => {
      const option = findVoiceOption(voiceId);
      if (!option || typeof window === "undefined") return;
      const text = voice.lang === "ur-PK"
        ? "Assalam-o-Alaikum! Main aap ka AI shopping assistant hoon."
        : "Hello! I am your AI shopping assistant.";
      const base = api.defaults.baseURL || "http://localhost:8000/api";
      const url = `${base}/assistant/public/tts?text=${encodeURIComponent(text)}&voice=${voiceForLanguage(option, voice.lang)}`;
      try {
        const audio = new Audio(url);
        audio.play().catch(() => {});
      } catch {}
    },
    [voice.lang],
  );

  const selectVoice = useCallback(
    (voiceId: string) => {
      const option = findVoiceOption(voiceId);
      setSelectedVoiceId(option ? option.id : null);
      try {
        if (option) localStorage.setItem(voicePrefKey(subdomain), option.id);
        else localStorage.removeItem(voicePrefKey(subdomain));
      } catch {}
    },
    [subdomain],
  );

  if (stage === "WELCOME") {
    return (
      <WelcomeOverlay
        storeName={storeName}
        salesmanName={formatSalesmanName(voice.salesmanName, "AI Salesman")}
        replyText={greetingReply}
        partialTranscript={voice.partialTranscript}
        micError={voice.micError}
        characterState={welcomeCharacterState}
        primaryColor={primaryColor}
        reducedMotion={reducedMotion}
        isListening={voice.isListening}
        isSpeaking={voice.isSpeaking}
        isTranscribing={voice.isTranscribing}
        autoplayBlocked={voice.autoplayBlocked}
        detectedName={pendingRedirectName}
        onNameSubmitted={submitName}
        onStartShopping={skipWelcome}
        onEnableVoice={enableVoice}
        onUnlockAudio={voice.unlockAudioAndListen}
        voiceEnabled={voiceEnabled || voice.isListening}
      />
    );
  }

  if (agentDisabled || manualMode || paused) {
    return (
      <button
        type="button"
        onClick={reactivateAgent}
        aria-label="Reactivate AI Salesman"
        style={{
          position: "fixed",
          bottom: "20px",
          left: "20px",
          zIndex: 9999,
          background: primaryColor,
          color: "#fff",
          border: "none",
          borderRadius: "9999px",
          padding: "0.5rem 1rem",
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
        <span>AI Salesman</span>
      </button>
    );
  }

  return (
    <AssistantPanel
      storeName={storeName}
      salesmanName={formatSalesmanName(voice.salesmanName, "AI Salesman")}
      primaryColor={primaryColor}
      characterState={characterState}
      statusLabel={statusLabel}
      replyText={voice.salesmanReply}
      partialTranscript={voice.partialTranscript}
      finalTranscript={voice.finalTranscript || voice.currentText}
      micError={voice.micError}
      sttError={voice.sttError}
      reducedMotion={reducedMotion}
      isListening={voice.isListening}
      isSpeaking={voice.isSpeaking}
      isMuted={voice.isMuted}
      isPaused={paused || voice.isStopped}
      isStopped={voice.isStopped}
      isSending={voice.isHandlingChat}
      lang={voice.lang}
      selectedVoiceId={selectedVoiceId}
      actions={actions}
      onToggleMic={voice.toggleMic}
      onSendMessage={voice.sendTextMessage}
      onToggleMute={voice.toggleMute}
      onStopSpeaking={voice.stopSpeaking}
      onTogglePause={togglePause}
      onResume={() => voice.resumeFromStop()}
      onPanelCollapse={() => voice.clearTranscriptState()}
      onPanelReopen={() => {
        if (!voice.isListening && !voice.isSpeaking && !voice.isStopped && !voice.micManuallyOff) {
          console.log("[Voice][PanelReopen] Restarting mic after panel reopen");
          voice.startMic();
        }
      }}
      onDisableAgent={disableAgent}
      onManualMode={activateManualMode}
      onLanguageSwitch={() => voice.setLang(voice.lang === "ur-PK" ? "en-US" : "ur-PK")}
      onVoicePreview={previewVoice}
      onVoiceSelect={selectVoice}
      onReactivateWelcome={() => {
        redirectTriggeredRef.current = false;
        setPendingRedirectName(null);
        try { sessionStorage.removeItem(welcomeKey(subdomain)); } catch {}
        setStage("WELCOME");
      }}
    />
  );
}
