/**
 * VoiceTransport Abstraction (Module / Mode Switch Ready)
 * =======================================================
 * Isolates all speech-input (STT), audio-output (TTS queue), and
 * hardware-barge-in / noise-floor detection behind one clean interface.
 *
 * Business logic (name capture, stop mode, screen sync, orders) stays
 * completely outside this file so a future `"elevenlabs_realtime"` transport
 * can be plugged in via `NEXT_PUBLIC_VOICE_MODE` without rewriting the app.
 */

export type VoiceTransportMode = "browser" | "elevenlabs_realtime";

export interface TranscriptEvent {
  transcript: string;
  isFinal: boolean;
  lang: string;
}

export interface VoiceTransportCallbacks {
  onTranscript: (event: TranscriptEvent) => void;
  onListeningChange: (listening: boolean) => void;
  onSpeakingChange: (speaking: boolean) => void;
  onUserSpeechEnergy: (speaking: boolean) => void;
  onBargeInDetected: () => void;
  onAudioPlayStart: (url: string) => void;
  onAudioEnded: () => void;
  onMicError: (message: string) => void;
  onSttError: (message: string) => void;
  onPlaybackError: (err: unknown) => void;
  onAutoplayBlocked: () => void;
}

export interface VoiceTransport {
  readonly mode: VoiceTransportMode;
  startListening(lang: string): boolean;
  stopListening(): void;
  setLanguage(lang: string): void;
  speak(urls: string[], fallbackText: string, lang: string): void;
  stopSpeaking(): void;
  initAudioConstraints(): Promise<void>;
  destroy(): void;
}

export function getConfiguredVoiceMode(): VoiceTransportMode {
  const raw = (typeof process !== "undefined" ? process.env.NEXT_PUBLIC_VOICE_MODE : "") || "browser";
  return raw === "elevenlabs_realtime" ? "elevenlabs_realtime" : "browser";
}

/**
 * Default browser implementation:
 *  - Web Speech API (`SpeechRecognition`) for STT
 *  - Single HTML5 `<audio>` element playing sentence-by-sentence TTS queue
 *  - Web Audio `AnalyserNode` adaptive noise-floor + barge-in detector
 */
export class BrowserVoiceTransport implements VoiceTransport {
  public readonly mode: VoiceTransportMode = "browser";
  private callbacks: VoiceTransportCallbacks;
  private recognition: any = null;
  private audioEl: HTMLAudioElement | null = null;
  private audioStream: MediaStream | null = null;
  private audioCtx: AudioContext | null = null;
  private energyTimer: any = null;

  private currentLang = "ur-PK";
  private isListening = false;
  private isSpeaking = false;
  private autoListen = true;
  private intentionalAbort = false;
  private sentenceQueue: string[] = [];
  private currentFallbackText = "";
  private speakingStartedAt = 0;

  // Adaptive ambient noise floor (ignores steady fan/room hum)
  private ambientNoiseFloor = 0.012;
  private bargeInStreak = 0;
  private restartTimer: any = null;

  constructor(callbacks: VoiceTransportCallbacks) {
    this.callbacks = callbacks;
    if (typeof window !== "undefined") {
      const audio = new Audio();
      audio.preload = "auto";
      this.audioEl = audio;
    }
  }

  public async initAudioConstraints(): Promise<void> {
    if (typeof window === "undefined" || !navigator.mediaDevices?.getUserMedia) return;
    if (this.audioStream) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
        },
      });
      this.audioStream = stream;
      this.startEnergyMonitor(stream);
    } catch (err) {
      console.warn("[VoiceTransport] Hardware audio constraints notice:", err);
    }
  }

  private startEnergyMonitor(stream: MediaStream): void {
    if (typeof window === "undefined") return;
    const AudioCtx = (window as any).AudioContext || (window as any).webkitAudioContext;
    if (!AudioCtx || this.audioCtx) return;
    try {
      const ctx: AudioContext = new AudioCtx();
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      this.audioCtx = ctx;

      const data = new Float32Array(analyser.fftSize);
      this.energyTimer = setInterval(() => {
        if (!analyser.getFloatTimeDomainData) return;
        analyser.getFloatTimeDomainData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) {
          sum += data[i] * data[i];
        }
        const rms = Math.sqrt(sum / data.length);

        if (!this.isSpeaking) {
          // Adapt slowly to steady ambient fan/room noise (never exceed 0.03)
          if (rms < 0.035) {
            this.ambientNoiseFloor = Math.min(
              0.03,
              this.ambientNoiseFloor * 0.92 + rms * 0.08
            );
          }
          this.bargeInStreak = 0;
          return;
        }

        // Barge-in detection while agent is speaking:
        // Wait 300ms after playback starts so initial speaker ramp never self-triggers,
        // then require ~120ms (2 consecutive frames) clearly above ambient noise floor.
        if (Date.now() - this.speakingStartedAt < 300) {
          this.bargeInStreak = 0;
          return;
        }
        const bargeThreshold = Math.max(0.032, this.ambientNoiseFloor * 2.3);
        if (rms >= bargeThreshold) {
          this.bargeInStreak += 1;
          if (this.bargeInStreak >= 2) {
            this.bargeInStreak = 0;
            console.log("[VoiceTransport][BargeIn] Customer speech energy detected; interrupting TTS", {
              rms: Number(rms.toFixed(4)),
              threshold: Number(bargeThreshold.toFixed(4)),
            });
            this.stopSpeaking();
            this.callbacks.onBargeInDetected();
          }
        } else {
          this.bargeInStreak = 0;
        }
      }, 60);
    } catch (err) {
      console.warn("[VoiceTransport] Energy monitor unavailable:", err);
    }
  }

  public startListening(lang: string): boolean {
    this.currentLang = lang || "ur-PK";
    this.autoListen = true;
    if (typeof window === "undefined") return false;
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      this.callbacks.onSttError("Voice recognition requires Google Chrome or Microsoft Edge.");
      return false;
    }

    void this.initAudioConstraints();

    if (!this.recognition) {
      const recognition = new SpeechRec();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = this.currentLang;

      recognition.onstart = () => {
        this.isListening = true;
        this.intentionalAbort = false;
        this.callbacks.onListeningChange(true);
        console.log("[Voice][MicStart]", { lang: recognition.lang });
      };

      recognition.onend = () => {
        this.isListening = false;
        this.callbacks.onListeningChange(false);
        this.callbacks.onUserSpeechEnergy(false);
        if (this.autoListen && !this.isSpeaking && !this.intentionalAbort) {
          this.restartTimer = setTimeout(() => {
            if (this.autoListen && !this.isSpeaking && !this.intentionalAbort) {
              try {
                recognition.start();
              } catch {}
            }
          }, 250);
        }
      };

      recognition.onsoundstart = () => {
        if (this.autoListen && !this.intentionalAbort && !this.isSpeaking) {
          this.callbacks.onUserSpeechEnergy(true);
        }
      };

      recognition.onerror = (e: any) => {
        if (e.error === "not-allowed" || e.error === "permission-denied") {
          this.callbacks.onMicError("Microphone permission was denied. Please allow microphone in your browser.");
        } else if (e.error !== "no-speech" && e.error !== "aborted") {
          console.warn("[VoiceTransport] Speech recognition notice:", e.error);
        }
      };

      recognition.onresult = (e: any) => {
        if (!this.autoListen || this.intentionalAbort) return;
        const last = e.results.length - 1;
        const result = e.results[last];
        const transcript = result?.[0]?.transcript?.trim();
        if (!transcript) return;
        this.callbacks.onTranscript({
          transcript,
          isFinal: Boolean(result.isFinal),
          lang: recognition.lang || this.currentLang,
        });
      };

      this.recognition = recognition;
    } else {
      this.recognition.lang = this.currentLang;
    }

    if (this.restartTimer) {
      clearTimeout(this.restartTimer);
      this.restartTimer = null;
    }
    try {
      this.intentionalAbort = false;
      this.recognition.start();
      return true;
    } catch {
      this.restartTimer = setTimeout(() => {
        if (this.autoListen && !this.isSpeaking) {
          try {
            this.intentionalAbort = false;
            this.recognition?.start();
          } catch {}
        }
      }, 180);
      return true;
    }
  }

  public stopListening(): void {
    this.autoListen = false;
    this.intentionalAbort = true;
    if (this.restartTimer) {
      clearTimeout(this.restartTimer);
      this.restartTimer = null;
    }
    if (this.recognition) {
      try {
        this.recognition.stop();
      } catch {}
      try {
        this.recognition.abort();
      } catch {}
    }
    if (this.energyTimer) {
      clearInterval(this.energyTimer);
      this.energyTimer = null;
    }
    if (this.audioStream) {
      try {
        this.audioStream.getTracks().forEach((t) => t.stop());
      } catch {}
      this.audioStream = null;
    }
    if (this.audioCtx) {
      try {
        void this.audioCtx.close();
      } catch {}
      this.audioCtx = null;
    }
    this.isListening = false;
    this.callbacks.onListeningChange(false);
    this.callbacks.onUserSpeechEnergy(false);
  }

  public setLanguage(lang: string): void {
    this.currentLang = lang || "ur-PK";
    if (!this.recognition) return;
    try {
      this.intentionalAbort = true;
      this.recognition.abort();
      this.recognition.lang = this.currentLang;
      if (this.autoListen && !this.isSpeaking) {
        setTimeout(() => {
          try {
            this.intentionalAbort = false;
            this.recognition?.start();
          } catch {}
        }, 250);
      }
    } catch {}
  }

  public speak(urls: string[], fallbackText: string, lang: string): void {
    if (typeof window === "undefined") return;
    this.currentLang = lang || this.currentLang;
    this.currentFallbackText = fallbackText;
    this.sentenceQueue = urls.filter(Boolean);

    // Keep SpeechRecognition LIVE while agent speaks (Chrome echoCancellation filters
    // AI speaker output while allowing instant mid-sentence "chup karo" / barge-in transcripts).
    if (!this.audioEl) {
      this.audioEl = new Audio();
    }
    this.isSpeaking = true;
    this.speakingStartedAt = Date.now();
    this.callbacks.onSpeakingChange(true);

    if (this.sentenceQueue.length === 0) {
      this.speakBrowserFallback(fallbackText);
      return;
    }
    this.playNextSentence();
  }

  private playNextSentence(): void {
    const audio = this.audioEl;
    if (!audio || !this.isSpeaking) return;

    const nextUrl = this.sentenceQueue.shift();
    if (!nextUrl) {
      this.finishPlayback();
      return;
    }

    try {
      audio.pause();
      audio.currentTime = 0;
      audio.removeAttribute("src");
      audio.load();
    } catch {}

    audio.src = nextUrl;
    audio.onended = () => {
      if (!this.isSpeaking) return;
      if (this.sentenceQueue.length > 0) {
        this.playNextSentence();
      } else {
        this.finishPlayback();
      }
    };
    audio.onerror = (e) => {
      this.callbacks.onPlaybackError(e);
      if (this.sentenceQueue.length > 0) {
        this.playNextSentence();
      } else {
        this.speakBrowserFallback(this.currentFallbackText);
      }
    };

    audio
      .play()
      .then(() => {
        this.callbacks.onAudioPlayStart(nextUrl);
      })
      .catch(() => {
        this.isSpeaking = false;
        this.sentenceQueue = [];
        this.callbacks.onSpeakingChange(false);
        this.callbacks.onAutoplayBlocked();
      });
  }

  private speakBrowserFallback(text: string): void {
    if (typeof window === "undefined" || !window.speechSynthesis || !text) {
      this.finishPlayback();
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utt = new SpeechSynthesisUtterance(text);
      const voices = window.speechSynthesis.getVoices();
      const wantsUrdu = (this.currentLang || "").toLowerCase().startsWith("ur");
      const preferred =
        (wantsUrdu
          ? voices.find((v) => /ur-pk|ur-in|\burdu\b/i.test(`${v.lang} ${v.name}`))
          : null) ||
        voices.find((v) => /andrew|ava|emma|natural|google|samantha|aria/i.test(v.name));
      if (preferred) utt.voice = preferred;
      utt.lang = this.currentLang;
      utt.rate = 0.96;
      utt.pitch = 1.02;
      utt.onstart = () => {
        this.callbacks.onAudioPlayStart("browser:speechSynthesis");
      };
      utt.onend = () => this.finishPlayback();
      utt.onerror = () => this.finishPlayback();
      window.speechSynthesis.speak(utt);
    } catch {
      this.finishPlayback();
    }
  }

  private finishPlayback(): void {
    this.sentenceQueue = [];
    this.isSpeaking = false;
    this.intentionalAbort = false;
    this.callbacks.onSpeakingChange(false);
    this.callbacks.onAudioEnded();
  }

  public stopSpeaking(): void {
    this.sentenceQueue = [];
    if (this.audioEl) {
      try {
        this.audioEl.pause();
        this.audioEl.currentTime = 0;
        this.audioEl.removeAttribute("src");
        this.audioEl.load();
      } catch {}
    }
    if (typeof window !== "undefined" && window.speechSynthesis) {
      try {
        window.speechSynthesis.cancel();
      } catch {}
    }
    this.isSpeaking = false;
    this.callbacks.onSpeakingChange(false);
  }

  public destroy(): void {
    this.stopListening();
    this.stopSpeaking();
    if (this.energyTimer) {
      clearInterval(this.energyTimer);
      this.energyTimer = null;
    }
    if (this.audioCtx) {
      try {
        void this.audioCtx.close();
      } catch {}
      this.audioCtx = null;
    }
    if (this.audioStream) {
      try {
        this.audioStream.getTracks().forEach((t) => t.stop());
      } catch {}
      this.audioStream = null;
    }
    this.audioEl = null;
  }
}

/**
 * Factory for selecting voice transport via configuration.
 * Future ElevenLabs Realtime transport plugs in here without touching UI/business logic.
 */
export function createVoiceTransport(
  mode: VoiceTransportMode,
  callbacks: VoiceTransportCallbacks
): VoiceTransport {
  if (mode === "elevenlabs_realtime") {
    console.warn("[VoiceTransport] elevenlabs_realtime not plugged in yet; using browser transport.");
  }
  return new BrowserVoiceTransport(callbacks);
}
