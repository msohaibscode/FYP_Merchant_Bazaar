"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ConversationProvider, useConversation } from "@elevenlabs/react";
import api from "@/lib/api";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import AssistantPanel from "./AssistantPanel";
import { useSalesmanActions } from "./useSalesmanActions";
import { buildElevenLabsClientTools } from "./elevenlabsClientTools";
import {
  agentDisabledKey,
  customerNameKey,
  findVoiceOption,
  formatSalesmanName,
  manualModeKey,
  resolveAssistantUiState,
  resolveCharacterAnimation,
  voicePrefKey,
} from "./salesmanState";

function ElevenLabsSessionInner({
  subdomain,
  storeName,
  salesmanName,
  primaryColor,
  customerName,
}: {
  subdomain: string;
  storeName: string;
  salesmanName: string;
  primaryColor: string;
  customerName: string | null;
}) {
  const reducedMotion = useReducedMotion();
  const actions = useSalesmanActions(subdomain);

  const [paused, setPaused] = useState(false);
  const pausedRef = useRef(false);
  const [, setLockedCategory] = useState<string | null>(null);
  const [agentDisabled, setAgentDisabled] = useState(false);
  const [manualMode, setManualMode] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [selectedVoiceId, setSelectedVoiceId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState(
    `Assalam-o-Alaikum! Main ${formatSalesmanName(salesmanName, "Ahamd")} hoon, ${storeName} ka AI Salesman.`
  );
  const [finalTranscript, setFinalTranscript] = useState("");
  const [errorText, setErrorText] = useState("");
  const [connecting, setConnecting] = useState(false);

  useEffect(() => {
    try {
      setAgentDisabled(sessionStorage.getItem(agentDisabledKey(subdomain)) === "1");
      setManualMode(sessionStorage.getItem(manualModeKey(subdomain)) === "1");
      const pref = localStorage.getItem(voicePrefKey(subdomain));
      setSelectedVoiceId(pref && findVoiceOption(pref) ? pref : null);
    } catch {}
  }, [subdomain]);

  const setPausedSynced = useCallback((next: boolean) => {
    pausedRef.current = next;
    setPaused(next);
  }, []);

  const clientTools = useMemo(
    () =>
      buildElevenLabsClientTools({
        getPaused: () => pausedRef.current,
        setPaused: setPausedSynced,
        setLockedCategory,
        onStatusMessage: (msg) => {
          if (msg === "Paused") setReplyText("Paused — tap Resume to continue.");
        },
      }),
    [setPausedSynced],
  );

  const conversation = useConversation({
    micMuted: isMuted || paused,
    onConnect: () => {
      setConnecting(false);
      setErrorText("");
    },
    onDisconnect: () => {
      setConnecting(false);
    },
    onError: (msg) => {
      setConnecting(false);
      setErrorText(typeof msg === "string" ? msg : "ElevenLabs connection error.");
    },
    onMessage: (evt) => {
      if (!evt || typeof evt !== "object") return;
      const e = evt as { source?: string; message?: string };
      if (e.source === "user" && e.message) setFinalTranscript(e.message);
      if (e.source === "ai" && e.message) setReplyText(e.message);
    },
  });

  const isConnected = conversation.status === "connected";
  const isListening = isConnected && !isMuted && !paused && !conversation.isSpeaking;

  const startElevenLabsCall = useCallback(async () => {
    if (isConnected || connecting) return;
    setConnecting(true);
    setErrorText("");
    try {
      const res = await api.post("/assistant/elevenlabs/signed_url", { store_slug: subdomain });
      const signedUrl = res.data?.signed_url;
      if (!signedUrl) {
        throw new Error("Missing signed URL from server.");
      }
      const dyn = res.data?.dynamic_variables || {};
      const resolvedCustomerName =
        customerName ||
        (typeof window !== "undefined" ? localStorage.getItem(customerNameKey(subdomain)) : null) ||
        undefined;

      await conversation.startSession({
        signedUrl,
        clientTools,
        dynamicVariables: {
          salesman_name: dyn.salesman_name || formatSalesmanName(salesmanName, "Ahamd"),
          store_name: dyn.store_name || storeName,
          store_slug: dyn.store_slug || subdomain,
          ...(resolvedCustomerName ? { customer_name: resolvedCustomerName } : {}),
        },
      });
    } catch (err: any) {
      setConnecting(false);
      setErrorText(err?.response?.data?.detail || err?.message || "Unable to connect ElevenLabs.");
    }
  }, [isConnected, connecting, subdomain, customerName, conversation, clientTools, salesmanName, storeName]);

  const toggleMic = useCallback(() => {
    if (!isConnected) {
      void startElevenLabsCall();
      return;
    }
    try {
      conversation.endSession();
    } catch {}
  }, [isConnected, startElevenLabsCall, conversation]);

  const signals = useMemo(
    () => ({
      agentDisabled,
      manualMode,
      paused,
      muted: isMuted,
      isSpeaking: conversation.isSpeaking,
      isTranscribing: connecting,
      isUserSpeaking: isListening && conversation.isListening,
      isListening,
      micPermissionDenied: false,
    }),
    [agentDisabled, manualMode, paused, isMuted, conversation.isSpeaking, connecting, isListening, conversation.isListening],
  );

  const characterState = resolveCharacterAnimation(signals);
  const uiState = resolveAssistantUiState(signals);
  const statusLabel =
    uiState === "SPEAKING"
      ? "🗣️ Speaking with you"
      : uiState === "THINKING"
      ? "⚙️ Connecting…"
      : uiState === "LISTENING"
      ? "👂 Listening to you"
      : uiState === "MUTED"
      ? "🔇 Muted"
      : uiState === "PAUSED"
      ? "⏸ Paused"
      : "🟢 Tap Mic to talk";

  if (agentDisabled || manualMode) {
    return (
      <button
        type="button"
        onClick={() => {
          setAgentDisabled(false);
          setManualMode(false);
          try {
            sessionStorage.removeItem(agentDisabledKey(subdomain));
            sessionStorage.removeItem(manualModeKey(subdomain));
          } catch {}
        }}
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
      salesmanName={formatSalesmanName(salesmanName, "Ahamd")}
      primaryColor={primaryColor}
      characterState={characterState}
      statusLabel={statusLabel}
      replyText={replyText}
      partialTranscript=""
      finalTranscript={finalTranscript}
      micError={errorText}
      sttError=""
      reducedMotion={reducedMotion}
      isListening={isListening}
      isSpeaking={conversation.isSpeaking}
      isMuted={isMuted}
      isPaused={paused}
      isStopped={paused}
      isSending={connecting}
      lang="ur-PK"
      selectedVoiceId={selectedVoiceId}
      actions={actions}
      onToggleMic={toggleMic}
      onSendMessage={(text) => {
        if (isConnected) {
          conversation.sendUserMessage(text);
          setFinalTranscript(text);
        } else {
          setErrorText("Tap Mic On to connect ElevenLabs Realtime first.");
        }
      }}
      onToggleMute={() => {
        const next = !isMuted;
        setIsMuted(next);
        try {
          conversation.setVolume({ volume: next ? 0 : 1 });
        } catch {}
      }}
      onStopSpeaking={() => setPausedSynced(true)}
      onTogglePause={() => setPausedSynced(!paused)}
      onResume={() => setPausedSynced(false)}
      onDisableAgent={() => {
        try {
          if (isConnected) conversation.endSession();
        } catch {}
        setAgentDisabled(true);
        try { sessionStorage.setItem(agentDisabledKey(subdomain), "1"); } catch {}
      }}
      onManualMode={() => {
        try {
          if (isConnected) conversation.endSession();
        } catch {}
        setManualMode(true);
        try { sessionStorage.setItem(manualModeKey(subdomain), "1"); } catch {}
      }}
      onLanguageSwitch={() => {}}
      onVoicePreview={() => {}}
      onVoiceSelect={(vid) => setSelectedVoiceId(vid || null)}
      onReactivateWelcome={() => {}}
    />
  );
}

export default function ElevenLabsRealtimeExperience({
  subdomain,
  storeName,
  salesmanName,
  primaryColor = "#1a5c38",
  customerName = null,
}: {
  subdomain: string;
  storeName: string;
  salesmanName: string;
  primaryColor?: string;
  customerName?: string | null;
}) {
  return (
    <ConversationProvider>
      <ElevenLabsSessionInner
        subdomain={subdomain}
        storeName={storeName}
        salesmanName={salesmanName}
        primaryColor={primaryColor}
        customerName={customerName}
      />
    </ConversationProvider>
  );
}
