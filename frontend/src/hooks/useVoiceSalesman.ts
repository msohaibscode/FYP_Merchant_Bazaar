"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import api from "@/lib/api";
import { assistantWebSocket, TTSAudioChunk } from "@/services/assistantWebSocket";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

// Regular expression to detect customer hold / stop / silence commands in Urdu, Roman Urdu & English
const HOLD_WORDS_REGEX =
  /\b(wait|ruko|ruk\s*jao|rukna|thehro|stop|pause|chup|chup\s*raho|chup\s*ho\s*jao|shutup|quiet|silence|ek\s*minute|aik\s*minute|ek\s*second|aik\s*second|hold\s*on|just\s*a\s*minute|just\s*a\s*second|bas|bas\s*karo|suno\s*ruko|kuch\s*mat\s*bolo|aapse\s*nahi|aap\s*se\s*nahi)\b/i;

export function isHoldOrStopCommand(text: string): boolean {
  if (!text) return false;
  return HOLD_WORDS_REGEX.test(text.trim());
}

export function useVoiceSalesman(subdomain: string) {
  // Conversational states exposed to UI
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isUserSpeaking, setIsUserSpeaking] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [isSideTalk, setIsSideTalk] = useState(false);
  const [isWaiting, setIsWaiting] = useState(false);
  const [salesmanName, setSalesmanName] = useState("Salesman");
  const [salesmanGender, setSalesmanGender] = useState<"male" | "female">(() => {
    if (typeof window !== "undefined") {
      const saved = localStorage.getItem(`mb_salesman_gender_${subdomain}`);
      if (saved === "male" || saved === "female") return saved;
    }
    return "male";
  });

  const [currentText, setCurrentText] = useState("");
  const [partialTranscript, setPartialTranscript] = useState("");
  const [finalTranscript, setFinalTranscript] = useState("");
  const [micError, setMicError] = useState("");
  const [sttError, setSttError] = useState("");

  const [salesmanReply, setSalesmanReply] = useState(
    "Assalam-o-Alaikum! Welcome to our store. I am your personal AI sales assistant. How can I help you today?"
  );
  const [lang, setLang] = useState<"ur-PK" | "en-US">("ur-PK");

  // Single Persistent Audio Controller (Prevents multiple audio objects from ever playing simultaneously)
  const audioElRef = useRef<HTMLAudioElement | null>(null);

  // Synchronization and Echo Suppression Refs
  const isSpeakingRef = useRef<boolean>(false);
  const isMutedRef = useRef<boolean>(false);
  const autoListenRef = useRef<boolean>(true);
  const echoCooldownUntilRef = useRef<number>(0);
  const welcomePlayedRef = useRef<boolean>(false);
  const welcomeMessageRef = useRef<string>("");
  const welcomeAudioUrlRef = useRef<string>("");
  const lastSalesmanSpokenRef = useRef<string>("");
  const lastProcessedTextRef = useRef<string>("");
  const isHandlingChatRef = useRef<boolean>(false);
  const chatHistoryRef = useRef<ChatMessage[]>([]);
  const isAbortingIntentionallyRef = useRef<boolean>(false);
  const langRef = useRef<"ur-PK" | "en-US">("ur-PK");
  const salesmanGenderRef = useRef<"male" | "female">("male");
  const speechDebounceRef = useRef<any>(null);
  const lastPartialTranscriptRef = useRef<string>("");
  const isWaitingRef = useRef<boolean>(false);
  const activeTurnEpochRef = useRef<number>(0);
  const audioStreamRef = useRef<MediaStream | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  // Initialize persistent single HTML5 Audio element on client mount
  useEffect(() => {
    if (typeof window !== "undefined") {
      const audio = new Audio();
      audio.preload = "auto";
      audioElRef.current = audio;
    }
    return () => {
      if (audioElRef.current) {
        try {
          audioElRef.current.pause();
          audioElRef.current.removeAttribute("src");
          audioElRef.current.load();
        } catch {}
        audioElRef.current = null;
      }
    };
  }, []);

  // Initialize hardware microphone audio constraints (AEC, Noise Suppression, AGC)
  const initAudioHardwareConstraints = useCallback(async () => {
    if (typeof window === "undefined" || !navigator.mediaDevices?.getUserMedia) return;
    if (audioStreamRef.current) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
        },
      });
      audioStreamRef.current = stream;
    } catch (e) {
      console.warn("[VoiceSalesman] Hardware audio constraints notice:", e);
    }
  }, []);

  // Speech Recognition Ref
  const recognitionRef = useRef<any>(null);

  // Sync state to mutable refs
  isMutedRef.current = isMuted;
  isSpeakingRef.current = isSpeaking;
  langRef.current = lang;
  salesmanGenderRef.current = salesmanGender;

  // Forward declarations via refs to prevent circular callback dependencies
  const startRecognitionRef = useRef<() => void>(() => {});
  const stopAllAudioRef = useRef<() => void>(() => {});
  const playSpeechRef = useRef<(text: string, audioUrl?: string) => void>(() => {});
  const handleUserSpeechRef = useRef<(message: string) => Promise<void>>(async () => {});

  // 1. Terminate all active audio sources and cancel in-flight requests immediately
  const stopAllAudio = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    activeTurnEpochRef.current++;

    if (speechDebounceRef.current) {
      clearTimeout(speechDebounceRef.current);
      speechDebounceRef.current = null;
    }
    if (audioElRef.current) {
      try {
        audioElRef.current.pause();
        audioElRef.current.currentTime = 0;
        audioElRef.current.removeAttribute("src");
        audioElRef.current.load(); // Drops all buffered decoded audio frames in Chrome
      } catch {}
    }
    if (typeof window !== "undefined" && window.speechSynthesis) {
      try {
        window.speechSynthesis.cancel();
      } catch {}
    }
    assistantWebSocket.cancelTTS();
    isSpeakingRef.current = false;
    setIsSpeaking(false);
  }, []);
  stopAllAudioRef.current = stopAllAudio;

  // Manual or Voice Stop / Quiet controller (Immediate 0ms Silence)
  const stopSpeaking = useCallback(() => {
    stopAllAudioRef.current();
    setIsUserSpeaking(false);
    setIsTranscribing(false);
    isHandlingChatRef.current = false;
    isWaitingRef.current = true;
    setIsWaiting(true);
    setTimeout(() => {
      isWaitingRef.current = false;
      setIsWaiting(false);
    }, 8000);
  }, []);

  // 2. Play speech using high-definition Neural Edge-TTS (Zero dual-voice overlaps)
  const playSpeech = useCallback(
    (text: string, audioUrl?: string) => {
      if (isMutedRef.current || !text) return;

      // Immediately abort microphone so AI NEVER hears its own output
      if (recognitionRef.current) {
        try {
          isAbortingIntentionallyRef.current = true;
          recognitionRef.current.abort();
        } catch {}
      }
      setIsListening(false);
      setIsUserSpeaking(false);

      // Hard stop and purge any previous audio in progress
      if (audioElRef.current) {
        try {
          audioElRef.current.pause();
          audioElRef.current.currentTime = 0;
          audioElRef.current.removeAttribute("src");
          audioElRef.current.load();
        } catch {}
      }

      lastSalesmanSpokenRef.current = text;
      isSpeakingRef.current = true;
      setIsSpeaking(true);

      // Resolve full audio URL
      let targetUrl = audioUrl;
      const baseApi = api.defaults.baseURL || "http://localhost:8000/api";

      if (!targetUrl) {
        const isMale = salesmanGenderRef.current !== "female";
        let targetVoice = "ur-PK-AsadNeural";
        if (langRef.current === "ur-PK") {
          targetVoice = isMale ? "ur-PK-AsadNeural" : "ur-PK-UzmaNeural";
        } else {
          targetVoice = isMale ? "en-US-GuyNeural" : "en-US-JennyNeural";
        }
        const cleanText = text.replace(/[*_#`~>\[\]]/g, "").trim();
        const encoded = encodeURIComponent(cleanText);
        targetUrl = `${baseApi}/assistant/public/tts?text=${encoded}&voice=${targetVoice}`;
      } else if (!targetUrl.startsWith("http")) {
        const cleanPath = targetUrl.startsWith("/api") ? targetUrl.replace("/api", "") : targetUrl;
        targetUrl = `${baseApi}${cleanPath}`;
      }

      if (!audioElRef.current && typeof window !== "undefined") {
        audioElRef.current = new Audio();
      }

      const audio = audioElRef.current;
      if (!audio) return;

      audio.src = targetUrl;

      const finishSpeechPlayback = () => {
        isSpeakingRef.current = false;
        setIsSpeaking(false);
        isHandlingChatRef.current = false;
        isAbortingIntentionallyRef.current = false;

        // Echo protection: 350ms cooldown after speech ends before microphone opens
        echoCooldownUntilRef.current = Date.now() + 350;

        if (autoListenRef.current && !isMutedRef.current) {
          setTimeout(() => {
            if (!isSpeakingRef.current && autoListenRef.current && !isMutedRef.current) {
              startRecognitionRef.current();
            }
          }, 350);
        }
      };

      audio.onended = finishSpeechPlayback;
      audio.onerror = (e) => {
        console.warn("[VoiceSalesman] Neural audio playback notice:", e);
        finishSpeechPlayback();
      };

      audio.play().catch((err) => {
        // Autoplay blocked pending user gesture: do NOT enable microphone to avoid self-hearing!
        console.warn("[VoiceSalesman] Autoplay pending user interaction:", err);
        welcomePlayedRef.current = false;
        isSpeakingRef.current = false;
        setIsSpeaking(false);
        isHandlingChatRef.current = false;
        isAbortingIntentionallyRef.current = false;
      });
    },
    []
  );
  playSpeechRef.current = playSpeech;

  // 3. Send customer speech to Groq AI salesman backend
  const handleUserSpeech = useCallback(
    async (message: string) => {
      const trimmed = message.trim();
      if (!trimmed || !subdomain) return;

      // Duplicate & concurrency lock: ignore if already handling a query or assistant is speaking
      if (isHandlingChatRef.current || isSpeakingRef.current) {
        console.log("[VoiceSalesman] Dropped speech while assistant busy/speaking:", trimmed);
        return;
      }
      if (trimmed === lastProcessedTextRef.current) return;

      // Explicit Stop / Wait / Hold Command: Stay completely silent (0ms response)
      if (isHoldOrStopCommand(trimmed)) {
        console.log("[VoiceSalesman] Customer hold command intercepted in handleUserSpeech:", trimmed);
        if (abortControllerRef.current) {
          abortControllerRef.current.abort();
          abortControllerRef.current = null;
        }
        activeTurnEpochRef.current++;
        stopAllAudioRef.current();
        setIsTranscribing(false);
        isHandlingChatRef.current = false;
        setIsUserSpeaking(false);
        setIsWaiting(true);
        isWaitingRef.current = true;
        setCurrentText(trimmed);
        setFinalTranscript(trimmed);
        setTimeout(() => {
          lastProcessedTextRef.current = "";
        }, 1500);
        return;
      }

      // Acoustic echo guard: Discard if within echo cooldown or if speech matches AI recent output
      if (Date.now() < echoCooldownUntilRef.current) {
        console.warn("[VoiceSalesman] Echo guard suppressed speech inside cooldown:", trimmed);
        return;
      }

      const lower = trimmed.toLowerCase();
      const isEchoGreeting =
        (lower.includes("assalam") && lower.includes("welcome")) ||
        (welcomeMessageRef.current && lower.length > 8 && welcomeMessageRef.current.toLowerCase().includes(lower)) ||
        (lastSalesmanSpokenRef.current && lower.length > 8 && lastSalesmanSpokenRef.current.toLowerCase().includes(lower));

      if (isEchoGreeting) {
        console.warn("[VoiceSalesman] Echo guard suppressed self-hearing:", trimmed);
        return;
      }

      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      const currentAbort = new AbortController();
      abortControllerRef.current = currentAbort;

      const turnEpoch = ++activeTurnEpochRef.current;
      isHandlingChatRef.current = true;
      lastProcessedTextRef.current = trimmed;
      setCurrentText(trimmed);
      setFinalTranscript(trimmed);
      setPartialTranscript("");
      setIsTranscribing(true);

      chatHistoryRef.current.push({ role: "user", content: trimmed });

      try {
        const res = await api.post(
          `/assistant/public/${subdomain}/chat`,
          {
            message: trimmed,
            history: chatHistoryRef.current.slice(-4),
            session_id: assistantWebSocket.getSessionId() || undefined,
            language: langRef.current,
          },
          { signal: currentAbort.signal }
        );

        // Drop stale responses if user has initiated a newer speech turn during inflight request
        if (turnEpoch !== activeTurnEpochRef.current || currentAbort.signal.aborted) {
          console.log("[VoiceSalesman] Dropped stale response from turn epoch:", turnEpoch);
          return;
        }

        // 1. If addressedness engine detected side-talk, stay politely quiet
        if (res.data.suggested_action === "stay_silent") {
          setIsTranscribing(false);
          isHandlingChatRef.current = false;
          setIsSideTalk(true);
          setTimeout(() => setIsSideTalk(false), 4500);
          setTimeout(() => {
            lastProcessedTextRef.current = "";
          }, 2000);
          return;
        }

        // 2. If customer paused mid-thought or requested hold, hold turn without answering
        if (res.data.suggested_action === "hold_turn") {
          setIsTranscribing(false);
          isHandlingChatRef.current = false;
          setIsWaiting(true);
          isWaitingRef.current = true;
          setTimeout(() => {
            lastProcessedTextRef.current = "";
          }, 1500);
          return;
        }

        // 3. Clarification action: Customer addressed side-party during ongoing conversation, politely inquire
        if (res.data.suggested_action === "ask_clarification") {
          setIsTranscribing(false);
          isHandlingChatRef.current = false;
          setIsSideTalk(true);
          setTimeout(() => setIsSideTalk(false), 5000);

          const clarifyReply = res.data.reply || "Sir, kya aap mujhse mukhatab hain?";
          const clarifySpoken = res.data.spoken_text || clarifyReply;
          const clarifyAudio = res.data.audio_url;

          setSalesmanReply(clarifyReply);
          playSpeechRef.current(clarifySpoken, clarifyAudio);

          setTimeout(() => {
            lastProcessedTextRef.current = "";
          }, 2500);
          return;
        }

        // If backend returned empty text, stay completely silent
        if (!res.data.reply || !res.data.spoken_text) {
          setIsTranscribing(false);
          isHandlingChatRef.current = false;
          setTimeout(() => {
            lastProcessedTextRef.current = "";
          }, 1500);
          return;
        }

        const reply = res.data.reply || "Ji, main aap ki madad ke liye hazir hoon.";
        const spoken = res.data.spoken_text || reply;
        const audioUrl = res.data.audio_url;

        setSalesmanReply(reply);
        chatHistoryRef.current.push({ role: "assistant", content: reply });
        setIsTranscribing(false);
        isHandlingChatRef.current = false;

        // Play the neural voice reply
        playSpeechRef.current(spoken, audioUrl);

        // Reset duplicate lock after 3 seconds so customer can speak again
        setTimeout(() => {
          lastProcessedTextRef.current = "";
        }, 3000);
      } catch (err: any) {
        if (err?.name === "CanceledError" || err?.name === "AbortError" || currentAbort.signal.aborted) {
          console.log("[VoiceSalesman] In-flight speech request aborted.");
          setIsTranscribing(false);
          isHandlingChatRef.current = false;
          return;
        }
        console.warn("[VoiceSalesman] Chat API error:", err);
        const fallback =
          langRef.current === "ur-PK"
            ? "Hamare paas behtareen collection hai. Aap ko kis cheez ki talash hai?"
            : "We have an amazing collection. What are you looking for today?";
        setSalesmanReply(fallback);
        setIsTranscribing(false);
        isHandlingChatRef.current = false;

        playSpeechRef.current(fallback);

        setTimeout(() => {
          lastProcessedTextRef.current = "";
        }, 3000);
      }
    },
    [subdomain]
  );
  handleUserSpeechRef.current = handleUserSpeech;

  // 4. Primary Speech Recognition Engine (Web Speech API)
  const startWebSpeech = useCallback(() => {
    if (typeof window === "undefined") return false;
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setSttError("Voice recognition requires Google Chrome or Microsoft Edge.");
      return false;
    }

    initAudioHardwareConstraints();
    setMicError("");
    setSttError("");

    if (!recognitionRef.current) {
      const recognition = new SpeechRec();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = langRef.current;

      recognition.onstart = () => {
        setIsListening(true);
        isAbortingIntentionallyRef.current = false;
      };

      recognition.onend = () => {
        setIsListening(false);
        setIsUserSpeaking(false);
        // Only restart listening if autoListen is enabled, AI is not speaking, and it wasn't an intentional abort
        if (
          autoListenRef.current &&
          !isSpeakingRef.current &&
          !isMutedRef.current &&
          !isAbortingIntentionallyRef.current
        ) {
          setTimeout(() => {
            if (!isSpeakingRef.current && autoListenRef.current && !isMutedRef.current) {
              try {
                recognition.start();
              } catch {}
            }
          }, 300);
        }
      };

      recognition.onsoundstart = () => {
        // Only mark user speaking if assistant is not currently speaking
        if (!isSpeakingRef.current && Date.now() >= echoCooldownUntilRef.current) {
          setIsUserSpeaking(true);
        }
      };

      recognition.onerror = (e: any) => {
        if (e.error === "not-allowed" || e.error === "permission-denied") {
          setMicError("Microphone permission was denied. Please allow microphone in your browser.");
        } else if (e.error !== "no-speech" && e.error !== "aborted") {
          console.warn("[VoiceSalesman] Speech recognition notice:", e.error);
        }
      };

      recognition.onresult = (e: any) => {
        const last = e.results.length - 1;
        const result = e.results[last];
        const transcript = result[0]?.transcript?.trim();
        const isFinal = result.isFinal;

        if (!transcript) return;

        // 1. Instant Voice Interruption / Stop / Wait Intercept (0ms):
        if (isHoldOrStopCommand(transcript)) {
          console.log("[VoiceSalesman] Customer hold/stop command detected:", transcript);
          if (abortControllerRef.current) {
            abortControllerRef.current.abort();
            abortControllerRef.current = null;
          }
          activeTurnEpochRef.current++;
          stopAllAudioRef.current();
          if (speechDebounceRef.current) {
            clearTimeout(speechDebounceRef.current);
            speechDebounceRef.current = null;
          }
          setIsUserSpeaking(false);
          setPartialTranscript("");
          setCurrentText(transcript);
          setFinalTranscript(transcript);
          setIsTranscribing(false);
          isHandlingChatRef.current = false;
          lastProcessedTextRef.current = transcript;
          isWaitingRef.current = true;
          setIsWaiting(true);
          setIsSideTalk(false);
          return;
        }

        // Customer was paused/waiting and has now started speaking their query
        if (isWaitingRef.current) {
          isWaitingRef.current = false;
          setIsWaiting(false);
        }

        // Triple Echo Shield & Concurrency Guard:
        // 1. If AI is speaking OR currently handling chat -> ignore to prevent overlapping turns & echo
        // 2. If within post-speech cooldown grace period -> ignore
        if (isSpeakingRef.current || isHandlingChatRef.current || Date.now() < echoCooldownUntilRef.current) {
          return;
        }

        // 3. If transcript matches AI's own recent words -> ignore
        const lower = transcript.toLowerCase();
        if (
          lower.includes("assalam-o-alaikum") ||
          lower.includes("welcome to") ||
          (welcomeMessageRef.current && lower.length > 6 && welcomeMessageRef.current.toLowerCase().includes(lower)) ||
          (lastSalesmanSpokenRef.current && lower.length > 6 && lastSalesmanSpokenRef.current.toLowerCase().includes(lower))
        ) {
          return;
        }

        if (isFinal) {
          if (speechDebounceRef.current) {
            clearTimeout(speechDebounceRef.current);
            speechDebounceRef.current = null;
          }
          if (isSpeakingRef.current || isHandlingChatRef.current) return;
          setIsUserSpeaking(false);
          setPartialTranscript("");
          setFinalTranscript(transcript);
          handleUserSpeechRef.current(transcript);
        } else {
          if (isSpeakingRef.current || isHandlingChatRef.current) return;
          setIsUserSpeaking(true);
          setPartialTranscript(transcript);
          lastPartialTranscriptRef.current = transcript;

          // Fast-Path Dynamic Silence Endpointing:
          // Eliminate Chrome 2.5s finalization lag!
          // 380ms for multi-word queries, 450ms for single-word queries (e.g. "haan", "ji", "suit", "price").
          if (speechDebounceRef.current) {
            clearTimeout(speechDebounceRef.current);
          }
          const words = transcript.trim().split(/\s+/);
          const wordCount = words.length;
          const hasValidSpeech = wordCount >= 2 || (wordCount === 1 && transcript.trim().length >= 2);

          if (hasValidSpeech) {
            const debounceDelay = wordCount >= 2 ? 380 : 450;
            speechDebounceRef.current = setTimeout(() => {
              if (
                !isSpeakingRef.current &&
                !isHandlingChatRef.current &&
                lastPartialTranscriptRef.current.trim() &&
                lastPartialTranscriptRef.current.trim() !== lastProcessedTextRef.current
              ) {
                const immediateSpeech = lastPartialTranscriptRef.current.trim();
                setIsUserSpeaking(false);
                setPartialTranscript("");
                setFinalTranscript(immediateSpeech);
                handleUserSpeechRef.current(immediateSpeech);
              }
            }, debounceDelay);
          }
        }
      };

      recognitionRef.current = recognition;
    }

    try {
      isAbortingIntentionallyRef.current = false;
      recognitionRef.current.start();
      return true;
    } catch {
      return true;
    }
  }, []);

  const startRecognition = useCallback(() => {
    startWebSpeech();
  }, [startWebSpeech]);
  startRecognitionRef.current = startRecognition;

  // 5. Language Switcher: Update recognition language dynamically
  useEffect(() => {
    if (recognitionRef.current) {
      try {
        isAbortingIntentionallyRef.current = true;
        recognitionRef.current.abort();
        recognitionRef.current.lang = lang;
        if (autoListenRef.current && !isSpeakingRef.current) {
          setTimeout(() => {
            try {
              isAbortingIntentionallyRef.current = false;
              recognitionRef.current.start();
            } catch {}
          }, 300);
        }
      } catch {}
    }
  }, [lang]);

  // 6. Connect WebSocket for Real-Time Telemetry (Bound strictly to subdomain)
  useEffect(() => {
    if (!subdomain) return;

    assistantWebSocket.connect(
      subdomain,
      undefined,
      undefined,
      // onTranscript:
      ({ text, isFinal, error }) => {
        if (error) {
          setSttError(error);
          setIsTranscribing(false);
        } else if (isFinal && text.trim()) {
          setIsTranscribing(false);
          setPartialTranscript("");
          setFinalTranscript(text.trim());
          handleUserSpeechRef.current(text.trim());
        } else if (!isFinal) {
          setPartialTranscript(text);
        }
      },
      // onTTSAudio:
      (chunk: TTSAudioChunk) => {
        // Enqueue or handle streaming chunks if WebSocket streaming TTS is active
      },
      // onTTSEvent:
      (event) => {
        if (event.type === "started") {
          setIsSpeaking(true);
        } else if (event.type === "cancelled" || event.type === "error") {
          setIsSpeaking(false);
        }
      },
      // onTurnEvent:
      (turnEvent) => {
        if (turnEvent.type === "started") {
          setIsUserSpeaking(true);
        } else if (turnEvent.type === "completed") {
          setIsUserSpeaking(false);
          setIsTranscribing(true);
        } else if (turnEvent.type === "cancelled") {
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

  // 7. Initial Welcome Greeting & User Interaction Handler (Runs ONCE on mount)
  useEffect(() => {
    if (typeof window === "undefined" || !subdomain) return;

    let isMounted = true;

    // Fetch welcome message from backend
    api
      .get(`/assistant/public/${subdomain}/welcome?language=${langRef.current}`)
      .then((res) => {
        if (!isMounted) return;
        if (res.data.salesman_name) {
          setSalesmanName(res.data.salesman_name);
        }
        if (res.data.salesman_gender) {
          const cleanGender = res.data.salesman_gender.toLowerCase().trim() === "female" ? "female" : "male";
          setSalesmanGender(cleanGender);
          salesmanGenderRef.current = cleanGender;
          try {
            localStorage.setItem(`mb_salesman_gender_${subdomain}`, cleanGender);
          } catch {}
        }
        const welcome =
          res.data.reply ||
          "Assalam-o-Alaikum! Welcome to our store. I am your personal AI sales assistant. How can I help you today?";
        const spoken = res.data.spoken_text || welcome;
        const audioUrl = res.data.audio_url;

        welcomeMessageRef.current = spoken;
        welcomeAudioUrlRef.current = audioUrl;
        setSalesmanReply(welcome);

        // Play welcome speech once on initial load
        if (!welcomePlayedRef.current) {
          welcomePlayedRef.current = true;
          playSpeechRef.current(spoken, audioUrl);
        }
      })
      .catch((err) => {
        console.warn("[VoiceSalesman] Failed to load welcome:", err);
      });

    // If browser blocks autoplay, unlock on the first user interaction
    const handleFirstInteraction = () => {
      window.removeEventListener("pointerdown", handleFirstInteraction);
      window.removeEventListener("click", handleFirstInteraction);
      window.removeEventListener("keydown", handleFirstInteraction);

      initAudioHardwareConstraints();

      if (!welcomePlayedRef.current && welcomeMessageRef.current) {
        welcomePlayedRef.current = true;
        playSpeechRef.current(welcomeMessageRef.current, welcomeAudioUrlRef.current);
      } else if (!isSpeakingRef.current && autoListenRef.current) {
        startRecognitionRef.current();
      }
    };

    window.addEventListener("pointerdown", handleFirstInteraction, { once: true });
    window.addEventListener("click", handleFirstInteraction, { once: true });
    window.addEventListener("keydown", handleFirstInteraction, { once: true });

    return () => {
      isMounted = false;
      window.removeEventListener("pointerdown", handleFirstInteraction);
      window.removeEventListener("click", handleFirstInteraction);
      window.removeEventListener("keydown", handleFirstInteraction);
      stopAllAudioRef.current();
      if (recognitionRef.current) {
        try {
          isAbortingIntentionallyRef.current = true;
          recognitionRef.current.abort();
        } catch {}
      }
      if (audioStreamRef.current) {
        try {
          audioStreamRef.current.getTracks().forEach((track) => track.stop());
        } catch {}
        audioStreamRef.current = null;
      }
    };
  }, [subdomain]);

  // 8. Public Manual Controls
  const toggleMic = () => {
    if (isListening) {
      autoListenRef.current = false;
      if (recognitionRef.current) {
        try {
          isAbortingIntentionallyRef.current = true;
          recognitionRef.current.abort();
        } catch {}
      }
      setIsListening(false);
      setIsUserSpeaking(false);
    } else {
      autoListenRef.current = true;
      startRecognition();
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

  return {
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
  };
}
