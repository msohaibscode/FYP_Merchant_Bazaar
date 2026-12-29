"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import api from "@/lib/api";
import { assistantWebSocket, TTSAudioChunk } from "@/services/assistantWebSocket";
import {
  createVoiceTransport,
  getConfiguredVoiceMode,
  VoiceTransport,
} from "@/services/voiceTransport";
import {
  DEFAULT_SALESMAN_NAME,
  isManualShoppingCommand,
  resolveFrontendPersona,
} from "@/components/salesman/salesmanCore";
import {
  extractCustomerName,
  formatSalesmanName,
  isSemanticStopCommand,
  isWakeOrResumeCommand,
  welcomeGreetedKey,
} from "@/components/salesman/salesmanState";

interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

// Cart persistence key — must stay in sync with CartContext.tsx
const CART_KEY_PREFIX = "mb_cart";

// Builds the server-side cart snapshot for the AI Salesman order pipeline.
// The backend reads this "CART:" system message (never sent to the LLM) to
// snapshot authoritative cart items when voice order collection begins.
function buildCartSnapshot(subdomain: string): Array<{
  product_id: string;
  variant_id: string | null;
  quantity: number;
  product_name: string;
  price: number;
  variant_info: string | null;
}> {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(`${CART_KEY_PREFIX}_${subdomain}`);
    if (!raw) return [];
    const items = JSON.parse(raw);
    if (!Array.isArray(items)) return [];
    return items
      .filter((i: any) => i && i.product_id && typeof i.price === "number")
      .map((i: any) => ({
        product_id: String(i.product_id),
        variant_id: i.variant_id ? String(i.variant_id) : null,
        quantity: Math.max(1, Number(i.quantity) || 1),
        product_name: String(i.product_name || ""),
        price: Number(i.price) || 0,
        variant_info: i.variant_info ? String(i.variant_info) : null,
      }));
  } catch {
    return [];
  }
}

export function isHoldOrStopCommand(text: string): boolean {
  return isSemanticStopCommand(text);
}

export interface UseVoiceSalesmanOptions {
  salesmanName?: string;
  preferredVoices?: { urdu: string; english: string } | null;
  onCustomerNameDetected?: (name: string) => void;
  onManualShoppingRequested?: () => void;
  onCorePayload?: (data: any) => void;
  onPauseRequested?: () => void;
  onResumeRequested?: () => void;
  interactionMode?: "voice" | "text";
  isWelcomeStage?: boolean;
  manualMode?: boolean;
}

export function useVoiceSalesman(subdomain: string, options?: UseVoiceSalesmanOptions) {
  const initialManual =
    Boolean(options?.manualMode) ||
    (typeof window !== "undefined" && Boolean(subdomain) && sessionStorage.getItem(`mb_manual_mode_${subdomain}`) === "1");
  const isCheckoutPath =
    typeof window !== "undefined" && Boolean(window.location?.pathname?.includes("/checkout"));
  const initialSavedReply = (() => {
    if (typeof window === "undefined" || !subdomain || options?.isWelcomeStage) return "";
    try {
      return (sessionStorage.getItem(`mb_last_reply_${subdomain}`) || "").trim();
    } catch {
      return "";
    }
  })();
  const initialSavedUser = (() => {
    if (typeof window === "undefined" || !subdomain || options?.isWelcomeStage) return "";
    try {
      return (sessionStorage.getItem(`mb_last_user_${subdomain}`) || "").trim();
    } catch {
      return "";
    }
  })();
  // Conversational states exposed to UI
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isUserSpeaking, setIsUserSpeaking] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [isHandlingChat, setIsHandlingChat] = useState(false);
  const [isSideTalk, setIsSideTalk] = useState(false);
  const [isWaiting, setIsWaiting] = useState(false);
  const [isStopped, setIsStopped] = useState(false);
  const [autoplayBlocked, setAutoplayBlocked] = useState(false);
  const [detectedCustomerName, setDetectedCustomerName] = useState<string | null>(null);
  const initialSalesmanName = formatSalesmanName(options?.salesmanName, DEFAULT_SALESMAN_NAME);
  const [salesmanName, setSalesmanName] = useState(initialSalesmanName);
  const [salesmanGender, setSalesmanGender] = useState<"male" | "female">(() => {
    if (typeof window !== "undefined") {
      const saved = localStorage.getItem(`mb_salesman_gender_${subdomain}`);
      if (saved === "male" || saved === "female") return saved;
    }
    return "male";
  });

  const [currentText, setCurrentText] = useState(initialSavedUser);
  const [partialTranscript, setPartialTranscript] = useState("");
  const [finalTranscript, setFinalTranscript] = useState(initialSavedUser);
  const [micError, setMicError] = useState("");
  const [sttError, setSttError] = useState("");

  const [salesmanReply, setSalesmanReply] = useState(() => {
    if (options?.isWelcomeStage) {
      return `Assalam-o-Alaikum! Main ${initialSalesmanName} hoon. Aap ka naam kya hai?`;
    }
    if (initialSavedReply) return initialSavedReply;
    if (isCheckoutPath) {
      return "Aap form khud fill kar sakte hain ya apna naam, mobile number aur delivery address bata dein — main fill kar deta hoon.";
    }
    return "Ji sir, batayein kya dekhna chahenge?";
  });
  const [lang, setLang] = useState<"ur-PK" | "en-US">("ur-PK");

  // VoiceTransport abstraction (ready for elevenlabs_realtime swap via env)
  const transportRef = useRef<VoiceTransport | null>(null);

  // Synchronization and state refs
  const manualModeRef = useRef<boolean>(initialManual);
  const isSpeakingRef = useRef<boolean>(false);
  const isMutedRef = useRef<boolean>(false);
  const autoListenRef = useRef<boolean>(!initialManual);
  const echoCooldownUntilRef = useRef<number>(0);
  const welcomePlayedRef = useRef<boolean>(false);
  const welcomeDismissedRef = useRef<boolean>(false);
  const welcomeMessageRef = useRef<string>("");
  const welcomeTtsTextRef = useRef<string>("");
  const welcomeAudioUrlRef = useRef<string>("");
  const welcomeBlockedPendingTapRef = useRef<boolean>(false);
  const welcomeRepromptCountRef = useRef<number>(0);
  const lastWelcomeRepromptAtRef = useRef<number>(0);
  const firstInteractionDoneRef = useRef<boolean>(false);
  const lastSalesmanSpokenRef = useRef<string>("");
  const lastProcessedTextRef = useRef<string>("");
  const isHandlingChatRef = useRef<boolean>(false);
  const chatHistoryRef = useRef<ChatMessage[]>([]);
  const langRef = useRef<"ur-PK" | "en-US">("ur-PK");
  const salesmanNameRef = useRef<string>(DEFAULT_SALESMAN_NAME);
  const salesmanGenderRef = useRef<"male" | "female">("male");
  const preferredVoicesRef = useRef<{ urdu: string; english: string } | null>(
    options?.preferredVoices ?? null
  );
  const isWelcomeStageRef = useRef<boolean>(Boolean(options?.isWelcomeStage));
  const lockedVoiceRef = useRef<string | null>(null);
  const turnTimingRef = useRef<{
    speechEndAt: number;
    transcriptAt: number;
    chatDoneAt: number;
    ttsReadyAt?: number;
    voiceStartAt?: number;
    backendMetrics?: Record<string, any>;
  } | null>(null);
  const onCustomerNameDetectedRef = useRef<((name: string) => void) | undefined>(
    options?.onCustomerNameDetected
  );
  const onManualShoppingRequestedRef = useRef<(() => void) | undefined>(
    options?.onManualShoppingRequested
  );
  const onCorePayloadRef = useRef<((data: any) => void) | undefined>(
    options?.onCorePayload
  );
  const onPauseRequestedRef = useRef<(() => void) | undefined>(
    options?.onPauseRequested
  );
  const onResumeRequestedRef = useRef<(() => void) | undefined>(
    options?.onResumeRequested
  );
  const textOnlyModeRef = useRef<boolean>(options?.interactionMode === "text");
  const fallbackSessionIdRef = useRef<string>(
    `s-${Math.random().toString(36).slice(2)}-${Date.now()}`
  );
  const stickySessionIdRef = useRef<string | null>(null);
  const getStickySessionId = useCallback((): string => {
    if (!stickySessionIdRef.current) {
      let persisted: string | null = null;
      if (typeof window !== "undefined" && subdomain) {
        try {
          persisted = sessionStorage.getItem(`mb_salesman_session_${subdomain}`);
        } catch {}
      }
      stickySessionIdRef.current =
        persisted || assistantWebSocket.getSessionId() || fallbackSessionIdRef.current;
      if (typeof window !== "undefined" && subdomain && stickySessionIdRef.current) {
        try {
          sessionStorage.setItem(`mb_salesman_session_${subdomain}`, stickySessionIdRef.current);
        } catch {}
      }
    }
    return stickySessionIdRef.current;
  }, [subdomain]);
  const speechDebounceRef = useRef<any>(null);
  const lastPartialTranscriptRef = useRef<string>("");
  const isWaitingRef = useRef<boolean>(false);
  const isStoppedRef = useRef<boolean>(false);
  const activeTurnEpochRef = useRef<number>(0);
  const abortControllerRef = useRef<AbortController | null>(null);
  const chatWatchdogRef = useRef<any>(null);
  const holdingTimerRef = useRef<any>(null);
  const holdingSpokenForEpochRef = useRef<number>(-1);
  const pendingScrollTargetRef = useRef<{ productId: string; productName: string } | null>(null);
  const micOffByUserRef = useRef<boolean>(false);
  const [micManuallyOff, setMicManuallyOff] = useState<boolean>(false);
  const clearTranscriptState = useCallback(() => {
    if (speechDebounceRef.current) {
      clearTimeout(speechDebounceRef.current);
      speechDebounceRef.current = null;
    }
    lastPartialTranscriptRef.current = "";
    setPartialTranscript("");
    setIsUserSpeaking(false);
  }, []);
  const scrollFallbackTimerRef = useRef<any>(null);
  const lastProductContextRef = useRef<{ name: string; price?: number; category?: string } | null>(null);

  const exitManualLock = useCallback(() => {
    manualModeRef.current = false;
  }, []);

  useEffect(() => {
    langRef.current = lang;
    transportRef.current?.setLanguage(lang);
  }, [lang]);

  useEffect(() => {
    isMutedRef.current = isMuted;
  }, [isMuted]);

  useEffect(() => {
    salesmanGenderRef.current = salesmanGender;
  }, [salesmanGender]);

  useEffect(() => {
    salesmanNameRef.current = salesmanName;
  }, [salesmanName]);

  useEffect(() => {
    preferredVoicesRef.current = options?.preferredVoices ?? null;
  }, [options?.preferredVoices]);

  useEffect(() => {
    isWelcomeStageRef.current = Boolean(options?.isWelcomeStage);
  }, [options?.isWelcomeStage]);

  useEffect(() => {
    onCustomerNameDetectedRef.current = options?.onCustomerNameDetected;
  }, [options?.onCustomerNameDetected]);

  useEffect(() => {
    onManualShoppingRequestedRef.current = options?.onManualShoppingRequested;
  }, [options?.onManualShoppingRequested]);

  useEffect(() => {
    onCorePayloadRef.current = options?.onCorePayload;
  }, [options?.onCorePayload]);

  useEffect(() => {
    onPauseRequestedRef.current = options?.onPauseRequested;
  }, [options?.onPauseRequested]);

  useEffect(() => {
    onResumeRequestedRef.current = options?.onResumeRequested;
  }, [options?.onResumeRequested]);

  useEffect(() => {
    const isText = options?.interactionMode === "text";
    textOnlyModeRef.current = isText;
    if (isText) {
      autoListenRef.current = false;
      stopAllAudioRef.current();
      transportRef.current?.stopListening();
      setIsListening(false);
      clearTranscriptState();
    }
  }, [options?.interactionMode, clearTranscriptState]);

  // Hard lock when customer enters Manual Shopping: mic OFF, TTS OFF, zero actions/restarts
  const enterManualLock = useCallback(() => {
    manualModeRef.current = true;
    autoListenRef.current = false;
    micOffByUserRef.current = true;
    setMicManuallyOff(true);
    welcomeDismissedRef.current = true;
    welcomePlayedRef.current = true;
    welcomeBlockedPendingTapRef.current = false;
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    activeTurnEpochRef.current++;
    if (chatWatchdogRef.current) {
      clearTimeout(chatWatchdogRef.current);
      chatWatchdogRef.current = null;
    }
    if (holdingTimerRef.current) {
      clearTimeout(holdingTimerRef.current);
      holdingTimerRef.current = null;
    }
    if (scrollFallbackTimerRef.current) {
      clearTimeout(scrollFallbackTimerRef.current);
      scrollFallbackTimerRef.current = null;
    }
    pendingScrollTargetRef.current = null;
    transportRef.current?.stopListening();
    setIsListening(false);
    transportRef.current?.stopSpeaking();
    isSpeakingRef.current = false;
    setIsSpeaking(false);
    isHandlingChatRef.current = false;
    setIsHandlingChat(false);
    setIsTranscribing(false);
    assistantWebSocket.cancelTTS();
    clearTranscriptState();
  }, [clearTranscriptState]);

  useEffect(() => {
    const isManual = Boolean(options?.manualMode);
    manualModeRef.current = isManual;
    if (isManual) {
      enterManualLock();
    }
  }, [options?.manualMode, enterManualLock]);

  const syncedRouteReplyRef = useRef<string>(salesmanReply);
  const syncedRouteUserRef = useRef<string>(finalTranscript);

  useEffect(() => {
    if (typeof window === "undefined" || !subdomain || options?.isWelcomeStage) return;
    try {
      const savedR = (sessionStorage.getItem(`mb_last_reply_${subdomain}`) || "").trim();
      const savedU = (sessionStorage.getItem(`mb_last_user_${subdomain}`) || "").trim();
      if (savedR && savedR !== syncedRouteReplyRef.current) {
        syncedRouteReplyRef.current = savedR;
        setSalesmanReply(savedR);
      }
      if (savedU && savedU !== syncedRouteUserRef.current) {
        syncedRouteUserRef.current = savedU;
        setFinalTranscript(savedU);
        setCurrentText(savedU);
      }
    } catch {}
  }, [subdomain, options?.isWelcomeStage]);

  useEffect(() => {
    if (typeof window === "undefined" || !subdomain || isWelcomeStageRef.current) return;
    if (!salesmanReply || salesmanReply.includes("Aap ka naam kya hai?")) return;
    if (salesmanReply === syncedRouteReplyRef.current) return;
    syncedRouteReplyRef.current = salesmanReply;
    try {
      sessionStorage.setItem(`mb_last_reply_${subdomain}`, salesmanReply);
    } catch {}
  }, [salesmanReply, subdomain]);

  useEffect(() => {
    if (typeof window === "undefined" || !subdomain || isWelcomeStageRef.current || !finalTranscript) return;
    if (finalTranscript === syncedRouteUserRef.current) return;
    syncedRouteUserRef.current = finalTranscript;
    try {
      sessionStorage.setItem(`mb_last_user_${subdomain}`, finalTranscript);
    } catch {}
  }, [finalTranscript, subdomain]);

  // Ref-bridged handlers so transport callbacks always see latest hook closures
  const handleUserSpeechRef = useRef<(message: string) => Promise<void>>(async () => {});
  const playSpeechRef = useRef<
    (text: string, audioUrl?: string | null, ttsTextOverride?: string, audioUrls?: string[] | null) => void
  >(() => {});
  const startMicRef = useRef<() => boolean>(() => false);
  const stopAllAudioRef = useRef<() => void>(() => {});
  const enterStoppedModeRef = useRef<(transcript: string) => void>(() => {});
  const handleTranscriptInputRef = useRef<(transcript: string, isFinal: boolean) => void>(() => {});
  const handleBargeInRef = useRef<() => void>(() => {});

  const resolveTtsUrls = useCallback(
    (text: string, audioUrl?: string | null, ttsTextOverride?: string, audioUrls?: string[] | null): string[] => {
      const baseApi = api.defaults.baseURL || "http://localhost:8000/api";
      const normalize = (url: string): string => {
        if (url.startsWith("http")) return url;
        const cleanPath = url.startsWith("/api") ? url.replace("/api", "") : url;
        return `${baseApi}${cleanPath}`;
      };

      if (!preferredVoicesRef.current && Array.isArray(audioUrls) && audioUrls.length > 0) {
        return audioUrls.filter(Boolean).map(normalize);
      }
      if (!preferredVoicesRef.current && audioUrl) {
        return [normalize(audioUrl)];
      }
      // If backend explicitly skipped slow Edge-TTS (audioUrl === null), return []
      // so VoiceTransport speaks immediately via browser speechSynthesis instead of re-polling TTS.
      if (!preferredVoicesRef.current && audioUrl === null) {
        return [];
      }

      const persona = resolveFrontendPersona(salesmanGenderRef.current, salesmanNameRef.current);
      let targetVoice = lockedVoiceRef.current || persona.urduVoice;
      if (preferredVoicesRef.current) {
        targetVoice =
          langRef.current === "ur-PK"
            ? preferredVoicesRef.current.urdu
            : preferredVoicesRef.current.english;
      } else if (!lockedVoiceRef.current) {
        targetVoice = langRef.current === "ur-PK" ? persona.urduVoice : persona.englishVoice;
      }
      const sourceForTts = (ttsTextOverride || text).replace(/[*_#`~>\[\]]/g, "").trim();
      if (!sourceForTts) return [];
      return [
        `${baseApi}/assistant/public/tts?text=${encodeURIComponent(sourceForTts)}&voice=${targetVoice}`,
      ];
    },
    []
  );

  // Hard stop all active speech playback cleanly
  const stopAllAudio = useCallback(() => {
    if (speechDebounceRef.current) {
      clearTimeout(speechDebounceRef.current);
      speechDebounceRef.current = null;
    }
    transportRef.current?.stopSpeaking();
    isSpeakingRef.current = false;
    setIsSpeaking(false);
    isHandlingChatRef.current = false;
    setIsHandlingChat(false);
    assistantWebSocket.cancelTTS();
  }, []);
  stopAllAudioRef.current = stopAllAudio;

  const stopSpeaking = useCallback(() => {
    stopAllAudio();
    echoCooldownUntilRef.current = 0;
    if (autoListenRef.current && !isMutedRef.current) {
      setTimeout(() => {
        if (!isSpeakingRef.current && autoListenRef.current && !isMutedRef.current) {
          startMicRef.current();
        }
      }, 150);
    }
  }, [stopAllAudio]);

  // Enter silent semantic stop mode cleanly
  const enterStoppedMode = useCallback((transcript: string) => {
    console.log("[Voice][SemanticStop] Entering silent pause mode:", transcript);
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    activeTurnEpochRef.current++;
    if (chatWatchdogRef.current) {
      clearTimeout(chatWatchdogRef.current);
      chatWatchdogRef.current = null;
    }
    stopAllAudioRef.current();
    if (scrollFallbackTimerRef.current) {
      clearTimeout(scrollFallbackTimerRef.current);
      scrollFallbackTimerRef.current = null;
    }
    pendingScrollTargetRef.current = null;
    if (typeof window !== "undefined") {
      try {
        window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
      } catch {}
    }
    setIsUserSpeaking(false);
    setPartialTranscript("");
    setCurrentText(transcript);
    setFinalTranscript(transcript);
    setIsTranscribing(false);
    isHandlingChatRef.current = false;
    setIsHandlingChat(false);
    lastProcessedTextRef.current = transcript;
    isWaitingRef.current = true;
    setIsWaiting(true);
    isStoppedRef.current = true;
    setIsStopped(true);
    setIsSideTalk(false);
    // Keep mic listening quietly only in Voice mode
    if (autoListenRef.current && !isMutedRef.current && !textOnlyModeRef.current) {
      setTimeout(() => {
        if (!textOnlyModeRef.current) {
          transportRef.current?.startListening(langRef.current);
        }
      }, 150);
    }
  }, []);
  enterStoppedModeRef.current = enterStoppedMode;

  const resumeFromStop = useCallback(
    (followUpMessage?: string) => {
      console.log("[Voice][SemanticStop] Resuming agent", followUpMessage ? "with query" : "via cue/button");
      isStoppedRef.current = false;
      setIsStopped(false);
      isWaitingRef.current = false;
      setIsWaiting(false);
      lastProcessedTextRef.current = "";
      autoListenRef.current = !textOnlyModeRef.current;

      if (followUpMessage && followUpMessage.trim().split(/\s+/).length >= 3) {
        void handleUserSpeechRef.current(followUpMessage.trim());
        return;
      }

      const ctxProd = lastProductContextRef.current;
      const reply = ctxProd
        ? langRef.current === "ur-PK"
          ? `Ji sir, aap ${ctxProd.name} dekh rahe the${ctxProd.price ? ` (Rs ${Math.round(ctxProd.price)})` : ""} — kya aap isay book karein ya agla option dekhein?`
          : `Yes sir, continuing with ${ctxProd.name}${ctxProd.price ? ` at Rs ${Math.round(ctxProd.price)}` : ""} — would you like to book it or see another option?`
        : langRef.current === "ur-PK"
        ? "Ji sir, batayein kaun si category ya item dekhna chahenge?"
        : "Yes sir, which category or product would you like to check next?";
      const tts =
        langRef.current === "ur-PK"
          ? ctxProd
            ? `جی سر، آپ ${ctxProd.name} دیکھ رہے تھے، کیا میں یہ بک کر دوں یا اگلا آپشن دکھاؤں؟`
            : "جی سر، بتائیں کون سی کیٹیگری یا آئٹم دیکھنا چاہیں گے؟"
          : reply;
      setSalesmanReply(reply);

      if (!textOnlyModeRef.current && !isMutedRef.current) {
        playSpeechRef.current(reply, undefined, tts);
      } else if (!textOnlyModeRef.current) {
        transportRef.current?.startListening(langRef.current);
      }
    },
    []
  );

  // Play single or sentence-queued TTS URLs via VoiceTransport (silent in Text or Manual mode)
  const playSpeech = useCallback(
    (text: string, audioUrl?: string | null, ttsTextOverride?: string, audioUrls?: string[] | null) => {
      if (manualModeRef.current) return;
      if (textOnlyModeRef.current || isMutedRef.current || !text || isStoppedRef.current) return;

      lastSalesmanSpokenRef.current = text;
      const urls = resolveTtsUrls(text, audioUrl, ttsTextOverride, audioUrls);
      if (turnTimingRef.current) {
        turnTimingRef.current.ttsReadyAt = Date.now();
      }
      isSpeakingRef.current = true;
      setIsSpeaking(true);
      setIsListening(false);
      transportRef.current?.speak(urls, text, langRef.current);
    },
    [resolveTtsUrls]
  );
  playSpeechRef.current = playSpeech;

  // Immediate store-screen personal greeting after name capture
  const greetWithName = useCallback((name: string) => {
    if (manualModeRef.current) return;
    const clean = (name || "").trim();
    if (!clean) return;
    console.log("[Voice][ScreenAction] Greeting customer on store screen:", clean);
    setDetectedCustomerName(clean);
    welcomeDismissedRef.current = true;
    welcomePlayedRef.current = true;
    isStoppedRef.current = false;
    setIsStopped(false);
    isWaitingRef.current = false;
    setIsWaiting(false);
    autoListenRef.current = !textOnlyModeRef.current;

    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    stopAllAudioRef.current();

    const greetingText = `Shukriya ${clean} bhai, batayein kya dekhna chahenge?`;
    const greetingTts = `شکریہ ${clean} بھائی، بتائیں کیا دیکھنا چاہیں گے؟`;
    setSalesmanReply(greetingText);
    chatHistoryRef.current.push({ role: "assistant", content: greetingText });

    if (!textOnlyModeRef.current && !isMutedRef.current) {
      playSpeechRef.current(greetingText, undefined, greetingTts);
    } else if (!textOnlyModeRef.current) {
      startMicRef.current();
    }
  }, []);

  const activeTypedTurnEpochRef = useRef<number>(-1);
  // Barge-in callback: customer interrupted while AI audio was playing
  const handleBargeIn = useCallback(() => {
    if (isHandlingChatRef.current && activeTypedTurnEpochRef.current === activeTurnEpochRef.current) {
      console.log("[Voice][BargeIn] Ignored ambient STT interruption while explicit typed request is in flight");
      return;
    }
    console.log("[Voice][BargeIn] Customer interrupted AI speech — switching to listening");
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    activeTurnEpochRef.current++;
    if (chatWatchdogRef.current) {
      clearTimeout(chatWatchdogRef.current);
      chatWatchdogRef.current = null;
    }
    isSpeakingRef.current = false;
    setIsSpeaking(false);
    isHandlingChatRef.current = false;
    setIsHandlingChat(false);
    echoCooldownUntilRef.current = 0;
    assistantWebSocket.cancelTTS();
  }, []);
  handleBargeInRef.current = handleBargeIn;

  // Shared /chat turn dispatcher for both spoken voice and typed text input
  const dispatchChatTurn = useCallback(
    async (message: string, opts?: { fromTextInput?: boolean }) => {
      if (manualModeRef.current) return;
      const trimmed = message.trim();
      if (!trimmed || !subdomain) return;
      const fromTextInput = Boolean(opts?.fromTextInput);
      const wasStopped = isStoppedRef.current;

      if (fromTextInput) {
        stopAllAudioRef.current();
        isHandlingChatRef.current = false;
        setIsHandlingChat(false);
        isWaitingRef.current = false;
        setIsWaiting(false);
        isStoppedRef.current = false;
        setIsStopped(false);
      } else {
        if (isHandlingChatRef.current) {
          console.log("[Voice][Drop] Dropped speech while turn lock active:", trimmed);
          return;
        }
        if (trimmed === lastProcessedTextRef.current) return;
      }

      if (isManualShoppingCommand(trimmed)) {
        stopAllAudioRef.current();
        autoListenRef.current = false;
        transportRef.current?.stopListening();
        setIsListening(false);
        setIsTranscribing(false);
        clearTranscriptState();
        onManualShoppingRequestedRef.current?.();
        return;
      }

      if (isSemanticStopCommand(trimmed)) {
        enterStoppedModeRef.current(trimmed);
        onPauseRequestedRef.current?.();
        return;
      }

      if (
        fromTextInput &&
        wasStopped &&
        trimmed.split(/\s+/).filter(Boolean).length <= 3 &&
        isWakeOrResumeCommand(trimmed, salesmanNameRef.current)
      ) {
        onResumeRequestedRef.current?.();
        resumeFromStop();
        return;
      }

      if (!fromTextInput) {
        if (Date.now() < echoCooldownUntilRef.current) {
          console.warn("[Voice][EchoGuard] Suppressed inside cooldown:", trimmed);
          return;
        }

        const lower = trimmed.toLowerCase();
        const lowerWords = lower.split(/\s+/).filter(Boolean);
        const isEchoGreeting =
          lower.length >= 18 &&
          lowerWords.length >= 4 &&
          ((welcomeMessageRef.current && welcomeMessageRef.current.toLowerCase().includes(lower)) ||
            (lastSalesmanSpokenRef.current && lastSalesmanSpokenRef.current.toLowerCase().includes(lower)));

        if (isEchoGreeting) {
          console.warn("[Voice][EchoGuard] Suppressed AI self-hearing:", trimmed);
          return;
        }
      }

      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      const currentAbort = new AbortController();
      abortControllerRef.current = currentAbort;

      const turnEpoch = ++activeTurnEpochRef.current;
      activeTypedTurnEpochRef.current = fromTextInput ? turnEpoch : -1;
      const nowTranscript = Date.now();
      if (!turnTimingRef.current || fromTextInput) {
        turnTimingRef.current = {
          speechEndAt: nowTranscript,
          transcriptAt: nowTranscript,
          chatDoneAt: nowTranscript,
        };
      } else {
        turnTimingRef.current.transcriptAt = nowTranscript;
      }

      isHandlingChatRef.current = true;
      setIsHandlingChat(true);
      setIsWaiting(false);
      isWaitingRef.current = false;
      setIsSideTalk(false);
      setCurrentText(trimmed);
      setFinalTranscript(trimmed);
      setIsTranscribing(true);

      if (chatWatchdogRef.current) clearTimeout(chatWatchdogRef.current);
      if (holdingTimerRef.current) clearTimeout(holdingTimerRef.current);
      holdingTimerRef.current = setTimeout(() => {
        if (
          isHandlingChatRef.current &&
          activeTurnEpochRef.current === turnEpoch &&
          !textOnlyModeRef.current &&
          !isMutedRef.current &&
          !isStoppedRef.current &&
          holdingSpokenForEpochRef.current !== turnEpoch
        ) {
          holdingSpokenForEpochRef.current = turnEpoch;
          const holdDisplay =
            langRef.current === "ur-PK"
              ? "Ek second sir, check kar raha hoon."
              : "One second please, let me check that.";
          const holdTts =
            langRef.current === "ur-PK"
              ? "ایک سیکنڈ سر، چیک کر رہا ہوں۔"
              : holdDisplay;
          console.log("[Voice][HoldingLine] Spoken after 3.2s deadline for turn:", turnEpoch);
          const holdUrls = resolveTtsUrls(holdDisplay, undefined, holdTts);
          transportRef.current?.speak(holdUrls, holdDisplay, langRef.current);
        }
      }, 3200);
      chatWatchdogRef.current = setTimeout(() => {
        if (isHandlingChatRef.current && activeTurnEpochRef.current === turnEpoch) {
          console.warn("[Voice][Watchdog] Unlocking stuck isHandlingChatRef after 15s");
          isHandlingChatRef.current = false;
          setIsHandlingChat(false);
          setIsTranscribing(false);
        }
      }, 15000);

      lastProcessedTextRef.current = trimmed;
      chatHistoryRef.current.push({ role: "user", content: trimmed });
      if (chatHistoryRef.current.length > 10) {
        chatHistoryRef.current = chatHistoryRef.current.slice(-10);
      }

      const activeSid = getStickySessionId();
      const cartSnapshot = buildCartSnapshot(subdomain);
      const requestHistory: ChatMessage[] = chatHistoryRef.current.slice(-4);
      console.log("[Voice][ChatRequest]", { subdomain, language: langRef.current, message: trimmed });

      try {
        const res = await api.post(
          `/assistant/public/${subdomain}/chat`,
          {
            message: trimmed,
            history: requestHistory,
            session_id: activeSid,
            language: langRef.current,
            text_only: textOnlyModeRef.current,
            on_checkout: typeof window !== "undefined" && Boolean(window.location?.pathname?.includes("/checkout")),
            cart_items: cartSnapshot,
            preferred_voice: preferredVoicesRef.current
              ? langRef.current === "ur-PK"
                ? preferredVoicesRef.current.urdu
                : preferredVoicesRef.current.english
              : lockedVoiceRef.current || undefined,
          },
          { signal: currentAbort.signal }
        );

        if (turnEpoch !== activeTurnEpochRef.current || isStoppedRef.current) {
          console.log("[Voice][Stale] Discarding superseded/stopped chat response.");
          setIsTranscribing(false);
          return;
        }

        if (holdingTimerRef.current) {
          clearTimeout(holdingTimerRef.current);
          holdingTimerRef.current = null;
        }
        if (res.data.salesman_name) {
          setSalesmanName(formatSalesmanName(res.data.salesman_name, DEFAULT_SALESMAN_NAME));
        }

        // Silent / Stop / Side-talk handling
        if (res.data.addressed === false) {
          setIsTranscribing(false);
          if (res.data.mode === "waiting") {
            console.log("[Voice][SemanticStop] Backend indicated waiting mode.");
            isWaitingRef.current = true;
            setIsWaiting(true);
            isStoppedRef.current = true;
            setIsStopped(true);
            setIsSideTalk(false);
            setTimeout(() => {
              lastProcessedTextRef.current = "";
            }, 1200);
            return;
          }
          if (res.data.mode === "ignore") {
            console.log("[Voice][SideTalk] Backend ignored background/side talk.");
            setIsSideTalk(true);
            setTimeout(() => {
              lastProcessedTextRef.current = "";
            }, 1200);
            return;
          }
          if (res.data.mode === "clarify") {
            setIsSideTalk(true);
            const clarifyReply = res.data.reply || "Sir, kya aap mujhse mukhatab hain?";
            const clarifySpoken = res.data.spoken_text || clarifyReply;
            const clarifyAudio = res.data.audio_url;
            setSalesmanReply(clarifyReply);
            playSpeechRef.current(clarifySpoken, clarifyAudio, res.data.tts_text, res.data.audio_urls);
            setTimeout(() => {
              lastProcessedTextRef.current = "";
            }, 1500);
            return;
          }
        }

        if (!res.data.reply && !res.data.spoken_text) {
          console.error("[Voice][Error] EMPTY_REPLY", res.data);
          const retryMsg =
            langRef.current === "ur-PK"
              ? "Thora waqt lag raha hai, aap apna sawal dubara pooch lein ya card par click karein."
              : "Connection is slow; please tap any product or ask again.";
          const retryTts =
            langRef.current === "ur-PK" ? "تھوڑا وقت لگ رہا ہے، آپ اپنا سوال دوبارہ پوچھ لیں۔" : retryMsg;
          setSalesmanReply(retryMsg);
          setIsTranscribing(false);
          playSpeechRef.current(retryMsg, undefined, retryTts);
          setTimeout(() => {
            lastProcessedTextRef.current = "";
          }, 1500);
          return;
        }

        const ctxFallback = lastProductContextRef.current
          ? `Sir aap ${lastProductContextRef.current.name} dekh rahe hain — kya aap is ki booking ya agla option dekhna chahenge?`
          : "Batayein sir, aap ko kaun si category ya cheez dikhaoon?";
        const reply = res.data.reply || res.data.spoken_text || ctxFallback;
        const spoken = res.data.spoken_text || reply;
        const ttsText = res.data.tts_text || undefined;
        const audioUrl = res.data.audio_url;
        const audioUrls: string[] | undefined = Array.isArray(res.data.audio_urls)
          ? res.data.audio_urls
          : undefined;

        console.log("[Voice][ChatReply]", {
          reply,
          tool_call: res.data.tool_call?.action || null,
          sentences: audioUrls?.length || (audioUrl ? 1 : 0),
        });

        if (res.data.voice && !preferredVoicesRef.current) {
          lockedVoiceRef.current = res.data.voice;
        }
        if (turnTimingRef.current) {
          turnTimingRef.current.chatDoneAt = Date.now();
          turnTimingRef.current.backendMetrics = res.data.metrics || undefined;
        }

        if (res.data.customer_name && !welcomeDismissedRef.current) {
          setDetectedCustomerName(res.data.customer_name);
          onCustomerNameDetectedRef.current?.(res.data.customer_name);
        }
        onCorePayloadRef.current?.(res.data);

        setSalesmanReply(reply);
        if (typeof window !== "undefined" && subdomain && !isWelcomeStageRef.current) {
          try {
            if (reply && !reply.includes("Aap ka naam kya hai?")) {
              sessionStorage.setItem(`mb_last_reply_${subdomain}`, reply);
            }
            if (trimmed) {
              sessionStorage.setItem(`mb_last_user_${subdomain}`, trimmed);
            }
          } catch {}
        }
        chatHistoryRef.current.push({ role: "assistant", content: reply });
        setIsTranscribing(false);

        // Dispatch tool action immediately for grid/highlight state sync
        const toolCall = res.data.tool_call;
        if (toolCall && typeof toolCall.action === "string") {
          console.log("[Voice][ScreenAction]", toolCall);
          const scrollTarget = toolCall.product ?? toolCall.products?.[0] ?? null;
          if (scrollTarget?.name) {
            lastProductContextRef.current = {
              name: String(scrollTarget.name),
              price: typeof scrollTarget.price === "number" ? scrollTarget.price : undefined,
              category: scrollTarget.category_name || scrollTarget.category || undefined,
            };
          } else if (toolCall.cart_item?.product_name) {
            lastProductContextRef.current = {
              name: String(toolCall.cart_item.product_name),
              price: typeof toolCall.cart_item.price === "number" ? toolCall.cart_item.price : undefined,
            };
          }
          const scrollTargetId = scrollTarget?.id ? String(scrollTarget.id) : "";
          const scrollTargetName = scrollTarget?.name ? String(scrollTarget.name) : "";
          const isScrollableProduct =
            Boolean(scrollTargetId) &&
            (toolCall.action === "highlight_product" ||
              toolCall.action === "filter_products" ||
              toolCall.action === "open_product");

          if (isScrollableProduct) {
            pendingScrollTargetRef.current = {
              productId: scrollTargetId,
              productName: scrollTargetName,
            };
          } else {
            pendingScrollTargetRef.current = null;
          }

          if (toolCall.action === "collect_order_info" || toolCall.action === "confirm_order") {
            try {
              sessionStorage.setItem(
                `mb_order_draft_${subdomain}`,
                JSON.stringify({
                  order_field: toolCall.order_field || (toolCall.action === "confirm_order" ? "review" : "name"),
                  order_summary: toolCall.order_summary || null,
                })
              );
            } catch {}
          } else if (toolCall.action === "go_home") {
            try {
              sessionStorage.removeItem(`mb_order_draft_${subdomain}`);
            } catch {}
          }
          try {
            window.dispatchEvent(
              new CustomEvent("salesman:action", {
                detail: { ...toolCall, deferScroll: isScrollableProduct },
              })
            );
          } catch {}
          if (toolCall.action === "order_placed" && toolCall.order_id) {
            try {
              localStorage.removeItem(`${CART_KEY_PREFIX}_${subdomain}`);
              sessionStorage.removeItem(`mb_order_draft_${subdomain}`);
              sessionStorage.removeItem(`mb_last_reply_${subdomain}`);
              sessionStorage.removeItem(`mb_last_user_${subdomain}`);
            } catch {}
          }
          // Typed commands (or muted / audio-less turns) scroll immediately instead of waiting 2.2s for audio start
          if (isScrollableProduct) {
            if (scrollFallbackTimerRef.current) clearTimeout(scrollFallbackTimerRef.current);
            const hasAudioTrack = Boolean(audioUrl || (audioUrls && audioUrls.length > 0));
            const immediateDelay =
              fromTextInput || textOnlyModeRef.current || isMutedRef.current || !hasAudioTrack ? 40 : 2200;
            scrollFallbackTimerRef.current = setTimeout(() => {
              const pending = pendingScrollTargetRef.current;
              if (pending) {
                pendingScrollTargetRef.current = null;
                try {
                  window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
                  window.dispatchEvent(new CustomEvent("salesman:speak_scroll", { detail: pending }));
                } catch {}
              }
            }, immediateDelay);
          }
        }

        // Start sentence-by-sentence voice playback (or immediate browser speechSynthesis if audio_urls is null)
        playSpeechRef.current(spoken, audioUrl ?? null, ttsText, audioUrls);

        setTimeout(() => {
          lastProcessedTextRef.current = "";
        }, 2500);
      } catch (err: any) {
        if (err?.name === "CanceledError" || err?.name === "AbortError" || err?.code === "ERR_CANCELED") {
          setIsTranscribing(false);
          return;
        }
        console.error("[Voice][Error] CHAT_FAILED", err?.response?.status || err?.message);
        if (turnEpoch !== activeTurnEpochRef.current) return;
        setIsTranscribing(false);
        const fallback =
          langRef.current === "ur-PK"
            ? "Network thora slow hai sir, aap dobara bol lein ya kisi item par click karein."
            : "Connection is slow right now, please try again.";
        const fallbackTts =
          langRef.current === "ur-PK"
            ? "نیٹ ورک تھوڑا سلو ہے سر، آپ دوبارہ بول لیں۔"
            : fallback;
        setSalesmanReply(fallback);
        playSpeechRef.current(fallback, undefined, fallbackTts);
        setTimeout(() => {
          lastProcessedTextRef.current = "";
        }, 1500);
      } finally {
        if (holdingTimerRef.current) {
          clearTimeout(holdingTimerRef.current);
          holdingTimerRef.current = null;
        }
        if (chatWatchdogRef.current) {
          clearTimeout(chatWatchdogRef.current);
          chatWatchdogRef.current = null;
        }
        if (activeTurnEpochRef.current === turnEpoch) {
          isHandlingChatRef.current = false;
          setIsHandlingChat(false);
        }
      }
    },
    [subdomain]
  );

  const handleUserSpeech = useCallback(
    async (message: string) => dispatchChatTurn(message, { fromTextInput: false }),
    [dispatchChatTurn]
  );
  handleUserSpeechRef.current = handleUserSpeech;

  const sendTextMessage = useCallback(
    async (message: string) => dispatchChatTurn(message, { fromTextInput: true }),
    [dispatchChatTurn]
  );

  // Process interim and final STT transcripts from VoiceTransport
  const handleTranscriptInput = useCallback((transcript: string, isFinal: boolean) => {
    if (!transcript || manualModeRef.current) return;

    // -1. Explicit Manual Shopping command ("manual shopping karni hai") in Welcome or Shopping -> exit to full manual mode
    if (isManualShoppingCommand(transcript)) {
      console.log("[Voice][ManualShopping] Customer requested manual shopping:", transcript);
      autoListenRef.current = false;
      stopAllAudioRef.current();
      transportRef.current?.stopListening();
      setIsListening(false);
      setIsTranscribing(false);
      clearTranscriptState();
      onManualShoppingRequestedRef.current?.();
      return;
    }

    // 0. Welcome-stage single-shot name capture (never fall through to /chat small talk on welcome!)
    if (isWelcomeStageRef.current && !welcomeDismissedRef.current) {
      if (isSpeakingRef.current) {
        setPartialTranscript("");
        return;
      }
      if (isFinal) {
        const lowerW = transcript.toLowerCase();
        const activeNameLower = (salesmanNameRef.current || "").toLowerCase();
        const isWelcomeEcho =
          lowerW.includes("aap ka naam kya hai") ||
          (activeNameLower && lowerW.includes(`main ${activeNameLower} hoon`)) ||
          lowerW.includes("main aap ka salesman") ||
          (welcomeMessageRef.current && welcomeMessageRef.current.toLowerCase().includes(lowerW));
        if (isWelcomeEcho) {
          setPartialTranscript("");
          return;
        }
        const extracted = extractCustomerName(transcript, { expectingName: true });
        if (extracted.kind === "name") {
          console.log("[Voice][WelcomeName] Captured customer name:", extracted.value);
          welcomeDismissedRef.current = true;
          welcomePlayedRef.current = true;
          welcomeBlockedPendingTapRef.current = false;
          stopAllAudioRef.current();
          setIsUserSpeaking(false);
          setPartialTranscript("");
          setFinalTranscript(transcript);
          setDetectedCustomerName(extracted.value);
          onCustomerNameDetectedRef.current?.(extracted.value);
          return;
        }
        // Salam / non-name reply (e.g. "Wa alaikum assalam", "Salam"): NEVER open store, ask name politely
        setIsUserSpeaking(false);
        setPartialTranscript("");
        setFinalTranscript(transcript);
        if (Date.now() - lastWelcomeRepromptAtRef.current > 2500) {
          lastWelcomeRepromptAtRef.current = Date.now();
          welcomeRepromptCountRef.current += 1;
          const askNameText =
            langRef.current === "en-US"
              ? "May I have your name please?"
              : "Aap ka naam kya hai sir?";
          const askNameTts =
            langRef.current === "en-US" ? askNameText : "آپ کا نام کیا ہے سر؟";
          welcomeMessageRef.current = askNameText;
          setSalesmanReply(askNameText);
          if (!isMutedRef.current && welcomeRepromptCountRef.current <= 2) {
            playSpeechRef.current(askNameText, null, askNameTts);
          }
        }
        return;
      }
    }

    // 1. Semantic Stop Command -> ALWAYS intercept even while speaking/busy
    if (isSemanticStopCommand(transcript)) {
      enterStoppedModeRef.current(transcript);
      return;
    }

    // 2. If currently paused in Semantic Stop Mode -> remain completely silent & frozen until woken by name/cue
    if (isStoppedRef.current) {
      if (speechDebounceRef.current) {
        clearTimeout(speechDebounceRef.current);
        speechDebounceRef.current = null;
      }
      setIsUserSpeaking(false);
      setPartialTranscript("");
      if (isWakeOrResumeCommand(transcript, salesmanNameRef.current)) {
        console.log("[Voice][WakeByName] Woken from stop mode:", { transcript, isFinal, salesman: salesmanNameRef.current });
        resumeFromStop(isFinal ? transcript : undefined);
      } else if (isFinal) {
        console.log("[Voice][SemanticStop] Staying silent (paused), ignoring:", transcript);
      }
      return;
    }

    // Never process STT audio if user turned the microphone Off outside Welcome stage
    if (!autoListenRef.current && !isWelcomeStageRef.current) {
      return;
    }

    // Check echo of AI's own spoken text before deciding barge-in
    const lower = transcript.toLowerCase();
    const lowerWords = lower.split(/\s+/).filter(Boolean);
    if (
      lower.length >= 14 &&
      lowerWords.length >= 3 &&
      ((welcomeMessageRef.current && welcomeMessageRef.current.toLowerCase().includes(lower)) ||
        (lastSalesmanSpokenRef.current && lastSalesmanSpokenRef.current.toLowerCase().includes(lower)))
    ) {
      return;
    }

    // 3. Real customer speech while agent is speaking or processing previous pitch ->
    // IMMEDIATE BARGE-IN: cancel previous TTS + pending scroll actions, listen/override cleanly.
    // Never interrupt an active typed command with background room noise.
    if (isHandlingChatRef.current && activeTypedTurnEpochRef.current === activeTurnEpochRef.current) {
      return;
    }
    if (isSpeakingRef.current || isHandlingChatRef.current) {
      const words = transcript.trim().split(/\s+/).filter(Boolean);
      if (isFinal || words.length >= 2) {
        console.log("[Voice][OverrideBargeIn] New speech interrupted ongoing pitch:", transcript);
        handleBargeInRef.current();
        stopAllAudioRef.current();
        if (scrollFallbackTimerRef.current) {
          clearTimeout(scrollFallbackTimerRef.current);
          scrollFallbackTimerRef.current = null;
        }
        pendingScrollTargetRef.current = null;
        try {
          window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
        } catch {}
        echoCooldownUntilRef.current = 0;
        lastProcessedTextRef.current = "";
        if (!isFinal) {
          // Let debounce/final below collect full new sentence cleanly
        }
      } else {
        return;
      }
    }

    if (Date.now() < echoCooldownUntilRef.current) {
      return;
    }

    if (isFinal) {
      if (speechDebounceRef.current) {
        clearTimeout(speechDebounceRef.current);
        speechDebounceRef.current = null;
      }
      console.log("[Voice][Transcript] FINAL:", transcript);
      turnTimingRef.current = {
        speechEndAt: Date.now(),
        transcriptAt: Date.now(),
        chatDoneAt: Date.now(),
      };
      if (scrollFallbackTimerRef.current) {
      clearTimeout(scrollFallbackTimerRef.current);
      scrollFallbackTimerRef.current = null;
    }
    pendingScrollTargetRef.current = null;
    if (typeof window !== "undefined") {
      try {
        window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
      } catch {}
    }
    setIsUserSpeaking(false);
      setPartialTranscript("");
      setFinalTranscript(transcript);
      void handleUserSpeechRef.current(transcript);
    } else {
      setIsUserSpeaking(true);
      setPartialTranscript(transcript);
      lastPartialTranscriptRef.current = transcript;

      if (speechDebounceRef.current) {
        clearTimeout(speechDebounceRef.current);
      }
      const words = transcript.trim().split(/\s+/);
      const wordCount = words.length;
      const hasValidSpeech = wordCount >= 2 || (wordCount === 1 && transcript.trim().length >= 2);
      if (hasValidSpeech) {
        const debounceDelay = wordCount >= 3 ? 650 : 800;
        speechDebounceRef.current = setTimeout(() => {
          if (
            !isSpeakingRef.current &&
            !isHandlingChatRef.current &&
            !isStoppedRef.current &&
            lastPartialTranscriptRef.current.trim() &&
            lastPartialTranscriptRef.current.trim() !== lastProcessedTextRef.current
          ) {
            const immediateSpeech = lastPartialTranscriptRef.current.trim();
            if (isWelcomeStageRef.current && !welcomeDismissedRef.current) {
              const extracted = extractCustomerName(immediateSpeech, { expectingName: true });
              if (extracted.kind === "name") {
                console.log("[Voice][WelcomeName] Immediate capture on debounced speech:", extracted.value);
                welcomeDismissedRef.current = true;
                welcomePlayedRef.current = true;
                welcomeBlockedPendingTapRef.current = false;
                stopAllAudioRef.current();
                if (scrollFallbackTimerRef.current) {
                  clearTimeout(scrollFallbackTimerRef.current);
                  scrollFallbackTimerRef.current = null;
                }
                pendingScrollTargetRef.current = null;
                if (typeof window !== "undefined") {
                  try {
                    window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
                  } catch {}
                }
                setIsUserSpeaking(false);
                setPartialTranscript("");
                setFinalTranscript(immediateSpeech);
                setDetectedCustomerName(extracted.value);
                onCustomerNameDetectedRef.current?.(extracted.value);
              }
              return;
            }
            console.log("[Voice][Transcript] DEBOUNCED:", immediateSpeech);
            turnTimingRef.current = {
              speechEndAt: Date.now(),
              transcriptAt: Date.now(),
              chatDoneAt: Date.now(),
            };
            if (scrollFallbackTimerRef.current) {
      clearTimeout(scrollFallbackTimerRef.current);
      scrollFallbackTimerRef.current = null;
    }
    pendingScrollTargetRef.current = null;
    if (typeof window !== "undefined") {
      try {
        window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
      } catch {}
    }
    setIsUserSpeaking(false);
            setPartialTranscript("");
            setFinalTranscript(immediateSpeech);
            void handleUserSpeechRef.current(immediateSpeech);
          }
        }, debounceDelay);
      }
    }
  }, [resumeFromStop]);
  handleTranscriptInputRef.current = handleTranscriptInput;

  const startMic = useCallback((opts?: { userInitiated?: boolean }): boolean => {
    if (manualModeRef.current) {
      return false;
    }
    if (opts?.userInitiated) {
      textOnlyModeRef.current = false;
    }
    if (textOnlyModeRef.current) {
      return false;
    }
    if (micOffByUserRef.current && !opts?.userInitiated) {
      console.log("[Voice][MicStart] Suppressed automatic mic start because user turned mic off");
      return false;
    }
    console.log("[Voice][MicStart] Activating mic", { lang: langRef.current, stopped: isStoppedRef.current });
    micOffByUserRef.current = false;
    setMicManuallyOff(false);
    autoListenRef.current = true;
    isWaitingRef.current = false;
    setIsWaiting(false);
    isStoppedRef.current = false;
    setIsStopped(false);
    setMicError("");
    setSttError("");
    const transport = transportRef.current;
    if (!transport) return false;
    void transport.initAudioConstraints();
    return transport.startListening(langRef.current);
  }, []);
  startMicRef.current = startMic;

  // Create VoiceTransport once on mount (browser only)
  useEffect(() => {
    if (typeof window === "undefined") return;
    const mode = getConfiguredVoiceMode();
    const transport = createVoiceTransport(mode, {
      onListeningChange: (listening) => setIsListening(listening),
      onSpeakingChange: (speaking) => {
        isSpeakingRef.current = speaking;
        setIsSpeaking(speaking);
      },
      onUserSpeechEnergy: (speaking) => {
        if (!isSpeakingRef.current && !isStoppedRef.current) {
          setIsUserSpeaking(speaking);
          if (speaking && turnTimingRef.current) {
            turnTimingRef.current.speechEndAt = Date.now();
          }
        }
      },
      onTranscript: ({ transcript, isFinal }) => {
        handleTranscriptInputRef.current(transcript, isFinal);
      },
      onBargeInDetected: () => handleBargeInRef.current(),
      onAudioPlayStart: (_url) => {
        isSpeakingRef.current = true;
        setIsSpeaking(true);
        // Trigger smooth 900-1200ms eased scroll at exact moment voice starts speaking
        if (scrollFallbackTimerRef.current) {
          clearTimeout(scrollFallbackTimerRef.current);
          scrollFallbackTimerRef.current = null;
        }
        const pendingScroll = pendingScrollTargetRef.current;
        if (pendingScroll) {
          pendingScrollTargetRef.current = null;
          try {
            window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
            window.dispatchEvent(
              new CustomEvent("salesman:speak_scroll", { detail: pendingScroll })
            );
          } catch {}
        }
        const now = Date.now();
        const timing = turnTimingRef.current;
        if (timing) {
          timing.voiceStartAt = now;
          const latencyPayload = {
            stt_ms: Math.max(0, timing.transcriptAt - timing.speechEndAt),
            llm_ms: Math.max(0, timing.chatDoneAt - timing.transcriptAt),
            tts_ms: Math.max(0, now - timing.chatDoneAt),
            total_ms: Math.max(0, now - timing.speechEndAt),
            backend: timing.backendMetrics || null,
          };
          if (typeof window !== "undefined") {
            const list = Array.isArray((window as any).__mbLatencyLog) ? (window as any).__mbLatencyLog : [];
            list.push(latencyPayload);
            (window as any).__mbLatencyLog = list;
          }
          console.log("[Voice][Latency]", latencyPayload);
          turnTimingRef.current = null;
        }
      },
      onAudioEnded: () => {
        isSpeakingRef.current = false;
        setIsSpeaking(false);
        isHandlingChatRef.current = false;
        setIsHandlingChat(false);
        // Short 220ms settle before mic opens, without blocking real queries
        echoCooldownUntilRef.current = Date.now() + 220;
        if (!manualModeRef.current && autoListenRef.current && !isMutedRef.current && !textOnlyModeRef.current) {
          setTimeout(() => {
            echoCooldownUntilRef.current = 0;
            if (!manualModeRef.current && !isSpeakingRef.current && autoListenRef.current && !isMutedRef.current && !textOnlyModeRef.current) {
              transportRef.current?.startListening(langRef.current);
            }
          }, 240);
        }
      },
      onPlaybackError: (err) => {
        console.warn("[Voice][PlaybackError]", err);
      },
      onAutoplayBlocked: () => {
        isSpeakingRef.current = false;
        setIsSpeaking(false);
        setAutoplayBlocked(true);
        if (manualModeRef.current) return;
        if (isWelcomeStageRef.current && !welcomeDismissedRef.current) {
          welcomeBlockedPendingTapRef.current = true;
        }
        const pendingScroll = pendingScrollTargetRef.current;
        if (pendingScroll) {
          pendingScrollTargetRef.current = null;
          if (scrollFallbackTimerRef.current) {
            clearTimeout(scrollFallbackTimerRef.current);
            scrollFallbackTimerRef.current = null;
          }
          try {
            window.dispatchEvent(new CustomEvent("salesman:speak_scroll", { detail: pendingScroll }));
          } catch {}
        }
        if (!manualModeRef.current && autoListenRef.current && !isMutedRef.current && !textOnlyModeRef.current) {
          setTimeout(() => {
            if (!manualModeRef.current && !isSpeakingRef.current && autoListenRef.current && !isMutedRef.current && !textOnlyModeRef.current) {
              transportRef.current?.startListening(langRef.current);
            }
          }, 250);
        }
      },
      onMicError: (err) => setMicError(err),
      onSttError: (err) => setSttError(err),
    });

    transportRef.current = transport;
    return () => {
      transport.destroy();
      transportRef.current = null;
    };
  }, []);

  // Connect WebSocket for telemetry/streamed events
  useEffect(() => {
    if (!subdomain) return;
    assistantWebSocket.connect(
      subdomain,
      undefined,
      undefined,
      ({ text, isFinal, error }) => {
        if (manualModeRef.current) return;
        if (error) {
          setSttError(error);
          setIsTranscribing(false);
        } else if (isFinal && text.trim()) {
          setIsTranscribing(false);
          setPartialTranscript("");
          setFinalTranscript(text.trim());
          handleTranscriptInputRef.current(text.trim(), true);
        } else if (!isFinal) {
          setPartialTranscript(text);
        }
      },
      (_chunk: TTSAudioChunk) => {},
      (event) => {
        if (event.type === "started") setIsSpeaking(true);
        else if (event.type === "cancelled" || event.type === "error") setIsSpeaking(false);
      },
      (turnEvent) => {
        if (turnEvent.type === "started") setIsUserSpeaking(true);
        else if (turnEvent.type === "completed") {
          if (scrollFallbackTimerRef.current) {
      clearTimeout(scrollFallbackTimerRef.current);
      scrollFallbackTimerRef.current = null;
    }
    pendingScrollTargetRef.current = null;
    if (typeof window !== "undefined") {
      try {
        window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
      } catch {}
    }
    setIsUserSpeaking(false);
          setIsTranscribing(true);
        } else if (turnEvent.type === "cancelled") {
          if (scrollFallbackTimerRef.current) {
      clearTimeout(scrollFallbackTimerRef.current);
      scrollFallbackTimerRef.current = null;
    }
    pendingScrollTargetRef.current = null;
    if (typeof window !== "undefined") {
      try {
        window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
      } catch {}
    }
    setIsUserSpeaking(false);
          setIsTranscribing(false);
        }
      }
    );

    return () => {
      stopAllAudioRef.current();
      assistantWebSocket.disconnect();
    };
  }, [subdomain]);

  // Initial welcome greeting + single-shot user interaction unlock (no double greeting loop)
  useEffect(() => {
    if (typeof window === "undefined" || !subdomain) return;
    let isMounted = true;
    const activeSid = getStickySessionId();

    if (!isWelcomeStageRef.current || manualModeRef.current) {
      welcomeDismissedRef.current = true;
      welcomePlayedRef.current = true;
      return;
    }

    // Single greeting source on first WELCOME load (wait until greeting audio finishes before starting mic!)
    const alreadyGreetedSession = (() => {
      try {
        return sessionStorage.getItem(welcomeGreetedKey(subdomain)) === "1";
      } catch {
        return false;
      }
    })();

    api
      .get(
        `/assistant/public/${subdomain}/welcome?language=${langRef.current}&session_id=${encodeURIComponent(
          activeSid
        )}`
      )
      .then((res) => {
        if (!isMounted || manualModeRef.current || welcomeDismissedRef.current || !isWelcomeStageRef.current) return;
        if (res.data.salesman_name) {
          setSalesmanName(formatSalesmanName(res.data.salesman_name, DEFAULT_SALESMAN_NAME));
        }
        if (res.data.voice && !preferredVoicesRef.current) {
          lockedVoiceRef.current = res.data.voice;
        }
        if (res.data.salesman_gender) {
          const cleanGender =
            res.data.salesman_gender.toLowerCase().trim() === "female" ? "female" : "male";
          setSalesmanGender(cleanGender);
          salesmanGenderRef.current = cleanGender;
          try {
            localStorage.setItem(`mb_salesman_gender_${subdomain}`, cleanGender);
          } catch {}
        }
        const welcome =
          res.data.reply ||
          "Assalam-o-Alaikum! Aap ka naam kya hai?";
        const spoken = res.data.spoken_text || welcome;
        const ttsText = res.data.tts_text || undefined;
        const audioUrl = res.data.audio_url;

        welcomeMessageRef.current = spoken;
        welcomeTtsTextRef.current = ttsText || "";
        welcomeAudioUrlRef.current = audioUrl;
        setSalesmanReply(welcome);

        if (alreadyGreetedSession) {
          // Refresh during WELCOME: keep greeting text visible without duplicating spoken audio
          welcomePlayedRef.current = true;
        } else if (!welcomePlayedRef.current && !welcomeDismissedRef.current && isWelcomeStageRef.current) {
          welcomePlayedRef.current = true;
          try { sessionStorage.setItem(welcomeGreetedKey(subdomain), "1"); } catch {}
          playSpeechRef.current(spoken, audioUrl ?? null, ttsText);
        }
      })
      .catch((err) => {
        console.warn("[Voice][Welcome] Greeting fetch failed:", err);
        if (!isMounted || manualModeRef.current || welcomeDismissedRef.current || !isWelcomeStageRef.current) return;
        const fallback = "Assalam-o-Alaikum! Aap ka naam kya hai?";
        welcomeMessageRef.current = fallback;
        setSalesmanReply(fallback);
        if (alreadyGreetedSession) {
          welcomePlayedRef.current = true;
        } else if (!welcomePlayedRef.current && !welcomeDismissedRef.current && isWelcomeStageRef.current) {
          welcomePlayedRef.current = true;
          try { sessionStorage.setItem(welcomeGreetedKey(subdomain), "1"); } catch {}
          playSpeechRef.current(fallback);
        }
      });

    const handleFirstInteraction = () => {
      if (firstInteractionDoneRef.current) return;
      firstInteractionDoneRef.current = true;
      if (manualModeRef.current) return;
      void transportRef.current?.initAudioConstraints();
      setAutoplayBlocked(false);
      if (welcomeBlockedPendingTapRef.current && !welcomeDismissedRef.current && welcomeMessageRef.current) {
        welcomeBlockedPendingTapRef.current = false;
        welcomePlayedRef.current = true;
        playSpeechRef.current(
          welcomeMessageRef.current,
          welcomeAudioUrlRef.current ?? null,
          welcomeTtsTextRef.current || undefined,
        );
      } else if (!welcomePlayedRef.current && !welcomeDismissedRef.current && welcomeMessageRef.current) {
        welcomePlayedRef.current = true;
        playSpeechRef.current(
          welcomeMessageRef.current,
          welcomeAudioUrlRef.current ?? null,
          welcomeTtsTextRef.current || undefined,
        );
      } else if (!manualModeRef.current && !isSpeakingRef.current && autoListenRef.current && !isMutedRef.current && !textOnlyModeRef.current) {
        transportRef.current?.startListening(langRef.current);
      }
    };

    window.addEventListener("pointerdown", handleFirstInteraction, { once: true });
    window.addEventListener("click", handleFirstInteraction, { once: true });
    window.addEventListener("keydown", handleFirstInteraction, { once: true });
    window.addEventListener("touchstart", handleFirstInteraction, { once: true });

    return () => {
      isMounted = false;
      window.removeEventListener("pointerdown", handleFirstInteraction);
      window.removeEventListener("click", handleFirstInteraction);
      window.removeEventListener("keydown", handleFirstInteraction);
      window.removeEventListener("touchstart", handleFirstInteraction);
      if (chatWatchdogRef.current) clearTimeout(chatWatchdogRef.current);
      stopAllAudioRef.current();
    };
  }, [subdomain]);

  const toggleMic = () => {
    if (isListening || autoListenRef.current) {
      console.log("[Voice][MicOff] Stopping SpeechRecognition and clearing partial state");
      micOffByUserRef.current = true;
      setMicManuallyOff(true);
      autoListenRef.current = false;
      transportRef.current?.stopListening();
      setIsListening(false);
      clearTranscriptState();
      if (scrollFallbackTimerRef.current) {
        clearTimeout(scrollFallbackTimerRef.current);
        scrollFallbackTimerRef.current = null;
      }
      pendingScrollTargetRef.current = null;
      if (typeof window !== "undefined") {
        try {
          window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
        } catch {}
      }
    } else {
      startMic({ userInitiated: true });
    }
  };

  const toggleMute = () => {
    if (!isMuted) {
      stopAllAudioRef.current();
    }
    setIsMuted((prev) => !prev);
  };

  const triggerManualWelcome = () => {
    if (welcomeMessageRef.current) {
      playSpeechRef.current(welcomeMessageRef.current, welcomeAudioUrlRef.current);
    }
  };

  const unlockAudioAndListen = useCallback(() => {
    void transportRef.current?.initAudioConstraints();
    setAutoplayBlocked(false);
    if (welcomeBlockedPendingTapRef.current && !welcomeDismissedRef.current && welcomeMessageRef.current) {
      welcomeBlockedPendingTapRef.current = false;
      welcomePlayedRef.current = true;
      playSpeechRef.current(
        welcomeMessageRef.current,
        welcomeAudioUrlRef.current ?? null,
        welcomeTtsTextRef.current || undefined,
      );
    } else if (!welcomePlayedRef.current && !welcomeDismissedRef.current && welcomeMessageRef.current) {
      welcomePlayedRef.current = true;
      playSpeechRef.current(
        welcomeMessageRef.current,
        welcomeAudioUrlRef.current ?? null,
        welcomeTtsTextRef.current || undefined,
      );
    } else if (!isSpeakingRef.current && autoListenRef.current) {
      startMic();
    }
  }, [startMic]);

  const markWelcomeDismissed = useCallback(() => {
    welcomeDismissedRef.current = true;
    welcomePlayedRef.current = true;
  }, []);

  return {
    isListening,
    isSpeaking,
    isUserSpeaking,
    isSideTalk,
    isWaiting,
    isStopped,
    isMuted,
    isTranscribing,
    isHandlingChat,
    autoplayBlocked,
    detectedCustomerName,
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
    startMic,
    toggleMic,
    toggleMute,
    stopSpeaking,
    pauseFromUi: (reason?: string) => enterStoppedMode(reason || "pause"),
    resumeFromStop,
    greetWithName,
    sendTextMessage,
    triggerManualWelcome,
    unlockAudioAndListen,
    micManuallyOff,
    clearTranscriptState,
    markWelcomeDismissed,
    enterManualLock,
    exitManualLock,
  };
}
