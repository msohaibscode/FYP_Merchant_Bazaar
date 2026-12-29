"use client";

import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import api from "@/lib/api";
import { useVoiceSalesman } from "@/hooks/useVoiceSalesman";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import WelcomeOverlay from "./WelcomeOverlay";
import AssistantPanel from "./AssistantPanel";
import ElevenLabsRealtimeExperience from "./ElevenLabsRealtimeExperience";
import { useSalesmanActions } from "./useSalesmanActions";
import {
  consumeWelcomeResetParam,
  createSalesmanCore,
  emitPipelineBackendEvents,
  isValidSavedCustomerName,
  resolveFrontendPersona,
} from "./salesmanCore";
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
  welcomeGreetedKey,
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
type Stage = "WELCOME" | "SHOPPING";

/** Shared session-stage resolver used identically by BOTH adapters.
 *  Welcome ALWAYS holds on fresh tabs/sessions until the customer gives their name
 *  or clicks Start Shopping / Manual Shopping. Only active-tab session flags
 *  keep SHOPPING across in-tab navigation (Store <-> Checkout) or same-tab refresh.
 */
export function resolveInitialStage(subdomain: string): { stage: "WELCOME" | "SHOPPING"; reason: string; customerName: string | null } {
  if (typeof window === "undefined" || !subdomain) {
    return { stage: "WELCOME", reason: "ssr_or_missing_slug", customerName: null };
  }
  try {
    if (consumeWelcomeResetParam(subdomain)) {
      return { stage: "WELCOME", reason: "query_reset", customerName: null };
    }
    const rawSaved = localStorage.getItem(customerNameKey(subdomain));
    const validName = isValidSavedCustomerName(rawSaved) ? rawSaved!.trim() : null;
    if (rawSaved !== null && !validName) {
      // Purge invalid/stale placeholder names (e.g. "guest", "Aoa", salesman name)
      localStorage.removeItem(customerNameKey(subdomain));
      sessionStorage.removeItem(welcomeKey(subdomain));
    }
    if (sessionStorage.getItem(welcomeKey(subdomain)) === "1") {
      return { stage: "SHOPPING", reason: validName ? `session_customer:${validName}` : "session_welcome_done", customerName: validName };
    }
    if (sessionStorage.getItem(manualModeKey(subdomain)) === "1") {
      return { stage: "SHOPPING", reason: "session_manual_mode", customerName: validName };
    }
    if (sessionStorage.getItem(agentDisabledKey(subdomain)) === "1") {
      return { stage: "SHOPPING", reason: "session_agent_disabled", customerName: validName };
    }
  } catch {}
  return { stage: "WELCOME", reason: "fresh_visitor", customerName: null };
}

export default function AISalesmanExperience({
  subdomain,
  storeName,
  primaryColor = "#1a5c38",
}: {
  subdomain: string;
  storeName: string;
  primaryColor?: string;
}) {
  const [voiceMode, setVoiceMode] = useState<"loading" | "pipeline" | "elevenlabs" | "error">("loading");
  const [salesmanName, setSalesmanName] = useState<string>("Asad");
  const [salesmanGender, setSalesmanGender] = useState<"male" | "female">("male");
  const [initialDecision, setInitialDecision] = useState<{ stage: "WELCOME" | "SHOPPING"; reason: string; customerName: string | null }>({
    stage: "WELCOME",
    reason: "initial",
    customerName: null,
  });
  const [retryTick, setRetryTick] = useState(0);

  useLayoutEffect(() => {
    if (!subdomain) return;
    const decision = resolveInitialStage(subdomain);
    setInitialDecision(decision);
    console.log("[WelcomeStageInit]", { subdomain, stage: decision.stage, reason: decision.reason });
  }, [subdomain]);

  useEffect(() => {
    if (!subdomain) return;
    let active = true;
    api
      .get(`/assistant/elevenlabs/config/${subdomain}`)
      .then((res) => {
        if (!active) return;
        const rawMode = String(res.data?.voice_mode || "").trim().toLowerCase();
        if (rawMode !== "elevenlabs" && rawMode !== "pipeline") {
          setVoiceMode("error");
          return;
        }
        const persona = resolveFrontendPersona(res.data?.salesman_gender, res.data?.salesman_name);
        setSalesmanName(persona.name);
        setSalesmanGender(persona.gender);
        setVoiceMode(rawMode);
      })
      .catch(() => {
        // Strictly NO silent fallback to another engine when config fails to load.
        if (active) setVoiceMode("error");
      });
    return () => {
      active = false;
    };
  }, [subdomain, retryTick]);

  if (voiceMode === "loading") {
    if (initialDecision.stage !== "WELCOME") {
      const isManualSaved =
        typeof window !== "undefined" &&
        Boolean(subdomain) &&
        sessionStorage.getItem(manualModeKey(subdomain)) === "1";
      const isPanelOpenSaved =
        typeof window !== "undefined" &&
        Boolean(subdomain) &&
        sessionStorage.getItem(`mb_panel_open_${subdomain}`) === "1";
      if (isManualSaved && !isPanelOpenSaved) {
        return (
          <button
            type="button"
            data-testid="salesman-reactivate-icon"
            onClick={() => {
              try {
                sessionStorage.setItem(`mb_panel_open_${subdomain}`, "1");
              } catch {}
              setInitialDecision((prev) => ({ ...prev, reason: "user_icon_click_manual" }));
            }}
            aria-label="Open AI Salesman panel (Manual Shopping ON)"
            style={{
              position: "fixed",
              bottom: "20px",
              right: "20px",
              zIndex: 10020,
              background: primaryColor,
              color: "#fff",
              border: "none",
              borderRadius: "9999px",
              padding: "0.55rem 1rem",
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
      return null;
    }
    return (
      <WelcomeOverlay
        storeName={storeName}
        salesmanName={salesmanName}
        replyText={`Assalam-o-Alaikum! Main ${salesmanName} hoon, ${storeName} ka salesman. Aap ka naam kya hai?`}
        partialTranscript=""
        micError=""
        characterState="greeting"
        primaryColor={primaryColor}
        reducedMotion={false}
        isListening={false}
        isSpeaking={false}
        isTranscribing={true}
        autoplayBlocked={false}
        detectedName={null}
        voiceConnecting={true}
        onNameSubmitted={() => {}}
        onStartShopping={() => {
          try { sessionStorage.setItem(welcomeKey(subdomain), "1"); } catch {}
          setInitialDecision((prev) => ({ ...prev, stage: "SHOPPING", reason: "user_start_click" }));
        }}
        onManualShopping={() => {
          try {
            sessionStorage.setItem(welcomeKey(subdomain), "1");
            sessionStorage.setItem(manualModeKey(subdomain), "1");
          } catch {}
          setInitialDecision((prev) => ({ ...prev, stage: "SHOPPING", reason: "user_manual_click" }));
        }}
        onEnableVoice={() => {}}
        voiceEnabled={false}
      />
    );
  }

  if (voiceMode === "error") {
    return (
      <button
        type="button"
        data-testid="salesman-config-error"
        onClick={() => {
          setVoiceMode("loading");
          setRetryTick((n) => n + 1);
        }}
        style={{
          position: "fixed",
          bottom: "20px",
          right: "20px",
          zIndex: 10020,
          background: "#fef2f2",
          color: "#991b1b",
          border: "1px solid #fecaca",
          borderRadius: "9999px",
          padding: "0.45rem 0.9rem",
          fontSize: "0.78rem",
          fontWeight: 700,
          cursor: "pointer",
        }}
      >
        Voice mode unavailable · Retry
      </button>
    );
  }

  if (voiceMode === "elevenlabs") {
    return (
      <ElevenLabsRealtimeExperience
        subdomain={subdomain}
        storeName={storeName}
        salesmanName={salesmanName}
        salesmanGender={salesmanGender}
        primaryColor={primaryColor}
        customerName={initialDecision.customerName}
        initialStage={initialDecision.stage}
      />
    );
  }

  return (
    <PipelineSalesmanExperience
      subdomain={subdomain}
      storeName={storeName}
      salesmanName={salesmanName}
      salesmanGender={salesmanGender}
      primaryColor={primaryColor}
      initialStage={initialDecision.stage}
    />
  );
}

function PipelineSalesmanExperience({
  subdomain,
  storeName,
  salesmanName: configuredSalesmanName = "Asad",
  salesmanGender = "male",
  primaryColor = "#1a5c38",
  initialStage,
}: {
  subdomain: string;
  storeName: string;
  salesmanName?: string;
  salesmanGender?: "male" | "female";
  primaryColor?: string;
  initialStage?: Stage;
}) {
  const reducedMotion = useReducedMotion();
  const actions = useSalesmanActions(subdomain);
  const configuredPersona = resolveFrontendPersona(salesmanGender, configuredSalesmanName);

  const core = useMemo(
    () =>
      createSalesmanCore({
        mode: "pipeline",
        storeSlug: subdomain,
        storeName,
        salesmanName: configuredPersona.name,
        salesmanGender: configuredPersona.gender,
      }),
    [subdomain, storeName, configuredPersona.name, configuredPersona.gender],
  );

  const [stage, setStage] = useState<Stage>(() => initialStage || resolveInitialStage(subdomain).stage);
  const [agentDisabled, setAgentDisabled] = useState<boolean>(() => {
    if (typeof window === "undefined" || !subdomain) return false;
    try { return sessionStorage.getItem(agentDisabledKey(subdomain)) === "1"; } catch { return false; }
  });
  const [manualMode, setManualMode] = useState<boolean>(() => {
    if (typeof window === "undefined" || !subdomain) return false;
    try { return sessionStorage.getItem(manualModeKey(subdomain)) === "1"; } catch { return false; }
  });
  const [paused, setPaused] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [interactionMode, setInteractionMode] = useState<"voice" | "text">(() => {
    if (typeof window === "undefined" || !subdomain) return "voice";
    try {
      return sessionStorage.getItem(`mb_interaction_mode_${subdomain}`) === "text" ? "text" : "voice";
    } catch {
      return "voice";
    }
  });
  const [selectedVoiceId, setSelectedVoiceId] = useState<string | null>(null);
  const [pendingRedirectName, setPendingRedirectName] = useState<string | null>(null);
  const redirectTriggeredRef = useRef(false);
  const greetingEmittedRef = useRef(false);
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
    // Guarantee configured male/female store persona never gets overridden by an opposite-gender browser preference
    const expectedOptId = configuredPersona.gender === "female" ? "voice2" : "voice1";
    const resolvedOpt = opt && opt.id === expectedOptId ? opt : findVoiceOption(expectedOptId);
    return resolvedOpt ? { urdu: resolvedOpt.urduVoice, english: resolvedOpt.englishVoice } : null;
  }, [selectedVoiceId, configuredPersona.gender]);

  const handleBackendCustomerName = useCallback(
    (name: string) => {
      if (!name || welcomeStateRef.current === "STORE_OPEN" || redirectTriggeredRef.current) return;
      if (!nameCapturedAtRef.current) nameCapturedAtRef.current = Date.now();
      core.emit("name_captured", { customer_name: name });
      setPendingRedirectName((prev) => prev || name);
    },
    [core],
  );

  const activateManualModeRef = useRef<() => void>(() => {});
  const voice = useVoiceSalesman(subdomain, {
    salesmanName: configuredPersona.name,
    preferredVoices,
    isWelcomeStage: stage === "WELCOME",
    manualMode,
    interactionMode,
    onCustomerNameDetected: handleBackendCustomerName,
    onManualShoppingRequested: () => activateManualModeRef.current(),
    onCorePayload: (data) => emitPipelineBackendEvents(core, data),
    onPauseRequested: () => core.emit("pause", {}),
    onResumeRequested: () => core.emit("resume", {}),
  });

  const switchInteractionMode = useCallback(
    (nextMode: "voice" | "text") => {
      if (nextMode === interactionMode) return;
      setInteractionMode(nextMode);
      try {
        sessionStorage.setItem(`mb_interaction_mode_${subdomain}`, nextMode);
      } catch {}
      if (nextMode === "text") {
        if (voice.isListening) voice.toggleMic();
        voice.stopSpeaking();
      } else {
        voice.startMic({ userInitiated: true });
      }
    },
    [interactionMode, voice, subdomain],
  );

  // Restore persisted per-store experience flags (session storage only).
  // One-time mount initialization of session-scoped UI flags; no cascading
  // re-renders occur afterwards, which keeps the Module 10 rerender budget.
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    if (typeof window === "undefined" || !subdomain) return;
    try {
      const seenWelcome = (initialStage || resolveInitialStage(subdomain).stage) === "SHOPPING";
      if (redirectTriggeredRef.current || welcomeStateRef.current === "STORE_OPEN") {
        setStage("SHOPPING");
      } else {
        setStage(seenWelcome ? "SHOPPING" : "WELCOME");
        if (seenWelcome) {
          logWelcomeTransition("STORE_OPEN");
        } else {
          logWelcomeTransition("GREETING");
          logWelcomeTransition("WAITING_FOR_NAME");
          if (!greetingEmittedRef.current && sessionStorage.getItem(welcomeGreetedKey(subdomain)) !== "1") {
            greetingEmittedRef.current = true;
            core.emit("greeting", { salesman_name: configuredPersona.name, salesman_gender: configuredPersona.gender });
          }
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
  const defaultGreeting = `Assalam-o-Alaikum! Main ${configuredPersona.name} hoon. Aap ka naam kya hai?`;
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
      core.emit("name_captured", { customer_name: name });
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
    if (stage !== "WELCOME" || voice.isSpeaking) return;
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
  }, [stage, voice.finalTranscript, voice.currentText, voice.isSpeaking, subdomain]);

  useEffect(() => {
    if (stage !== "WELCOME" || !pendingRedirectName || redirectTriggeredRef.current) return;
    transitionToStoreWithName(pendingRedirectName);
  }, [stage, pendingRedirectName, transitionToStoreWithName]);

  // Ensure microphone starts/restarts cleanly whenever entering SHOPPING stage
  // Respect explicit user Mic Off (`voice.micManuallyOff`) — never fight user controls
  useEffect(() => {
    if (stage !== "SHOPPING") return;
    if (agentDisabled || manualMode || paused || interactionMode === "text" || voice.isStopped || voice.micManuallyOff || voice.micError) return;
    if (!voice.isSpeaking && !voice.isListening) {
      const t = window.setTimeout(() => {
        if (!voice.isSpeaking && !voice.isStopped && !voice.micManuallyOff && !voice.micError) {
          console.log("[Voice][StageSync] SHOPPING active — starting mic");
          voice.startMic();
        }
      }, 200);
      return () => window.clearTimeout(t);
    }
  }, [stage, agentDisabled, manualMode, paused, interactionMode, voice.isStopped, voice.micManuallyOff, voice.micError, voice.isSpeaking, voice.isListening, voice]);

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
      core.emit("resume", {});
      setPaused(false);
    } else {
      if (voice.isListening) voice.toggleMic();
      voice.stopSpeaking();
      core.emit("pause", {});
      setPaused(true);
    }
  }, [paused, voice, core]);

  const disableAgent = useCallback(() => {
    if (voice.isListening) voice.toggleMic();
    voice.stopSpeaking();
    core.emit("pause", { reason: "disabled" });
    setAgentDisabled(true);
    try { sessionStorage.setItem(agentDisabledKey(subdomain), "1"); } catch {}
  }, [voice, subdomain, core]);

  const activateManualMode = useCallback(() => {
    redirectTriggeredRef.current = true;
    try {
      sessionStorage.setItem(welcomeKey(subdomain), "1");
      sessionStorage.setItem(manualModeKey(subdomain), "1");
      sessionStorage.setItem(`mb_panel_open_${subdomain}`, "0");
    } catch {}
    voice.enterManualLock();
    setManualMode(true);
    setStage("SHOPPING");
    core.emit("manual_mode", { enabled: true });
  }, [voice, subdomain, core]);
  activateManualModeRef.current = activateManualMode;

  const reactivateAgent = useCallback(() => {
    try {
      sessionStorage.removeItem(agentDisabledKey(subdomain));
      sessionStorage.removeItem(manualModeKey(subdomain));
      sessionStorage.setItem(`mb_panel_open_${subdomain}`, "1");
    } catch {}
    voice.exitManualLock();
    setAgentDisabled(false);
    setManualMode(false);
    setPaused(false);
    core.emit("resume", {});
    if (interactionMode !== "text") {
      setTimeout(() => voice.startMic({ userInitiated: true }), 40);
    }
  }, [subdomain, voice, core, interactionMode]);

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
        salesmanName={formatSalesmanName(voice.salesmanName, configuredPersona.name)}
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
        onManualShopping={activateManualMode}
        onEnableVoice={enableVoice}
        onUnlockAudio={voice.unlockAudioAndListen}
        voiceEnabled={voiceEnabled || voice.isListening}
      />
    );
  }

  if (agentDisabled || paused) {
    return (
      <button
        type="button"
        data-testid="salesman-reactivate-icon"
        onClick={reactivateAgent}
        aria-label="Reactivate AI Salesman"
        style={{
          position: "fixed",
          bottom: "20px",
          right: "20px",
          zIndex: 10020,
          background: primaryColor,
          color: "#fff",
          border: "none",
          borderRadius: "9999px",
          padding: "0.55rem 1rem",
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
      storeSlug={subdomain}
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
      interactionMode={interactionMode}
      manualMode={manualMode}
      lang={voice.lang}
      selectedVoiceId={selectedVoiceId}
      actions={actions}
      onChangeInteractionMode={switchInteractionMode}
      onToggleMic={voice.toggleMic}
      onSendMessage={voice.sendTextMessage}
      onToggleMute={voice.toggleMute}
      onStopSpeaking={voice.stopSpeaking}
      onTogglePause={togglePause}
      onPause={() => {
        core.emit("pause", {});
        voice.pauseFromUi();
      }}
      onResume={() => {
        core.emit("resume", {});
        voice.resumeFromStop();
      }}
      onPanelCollapse={() => voice.clearTranscriptState()}
      onPanelReopen={() => {
        if (manualMode) return;
        if (interactionMode !== "text" && !voice.isListening && !voice.isSpeaking && !voice.isStopped && !voice.micManuallyOff) {
          console.log("[Voice][PanelReopen] Restarting mic after panel reopen");
          voice.startMic();
        }
      }}
      onDisableAgent={disableAgent}
      onManualMode={activateManualMode}
      onToggleManualMode={(nextManual) => {
        if (nextManual) activateManualMode();
        else reactivateAgent();
      }}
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
