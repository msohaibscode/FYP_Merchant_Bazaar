/**
 * Real-Time Assistant WebSocket Client Service
 * Manages WebSocket connection lifecycle, heartbeats, reconnects,
 * streaming audio chunk delivery, and STT transcript events for the Storefront AI Salesman.
 */

export type WebSocketConnectionStatus =
  | "disconnected"
  | "connecting"
  | "connected"
  | "error";

export interface WebSocketEnvelope {
  type: string;
  session_id?: string | null;
  request_id?: string | null;
  timestamp?: number;
  data?: Record<string, any>;
}

export type TranscriptHandler = (data: {
  text: string;
  isFinal: boolean;
  latency_ms?: number;
  error?: string | null;
}) => void;

export interface TTSAudioChunk {
  audioChunkBase64: string;
  audioFormat: string;
  sentenceIndex: number;
  totalSentences: number;
  sentenceText: string;
  isFinalSentence: boolean;
  latencyMs?: number;
  elapsedTotalMs?: number;
}

export type TTSAudioHandler = (chunk: TTSAudioChunk) => void;
export type TTSEventHandler = (event: {
  type: "started" | "completed" | "cancelled" | "error";
  detail?: string;
  voice?: string;
}) => void;

export type TurnEventHandler = (event: {
  type: "started" | "completed" | "cancelled";
  turn_id?: string;
  duration_ms?: number;
  audio_bytes?: number;
  reason?: string;
}) => void;

export class AssistantWebSocketService {
  private ws: WebSocket | null = null;
  private storeSlug: string = "";
  private sessionId: string | null = null;
  private status: WebSocketConnectionStatus = "disconnected";
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 3;
  private reconnectTimeout: any = null;
  private heartbeatInterval: any = null;
  private explicitlyClosed = false;

  private onMessageCallback?: (message: WebSocketEnvelope) => void;
  private onStatusCallback?: (status: WebSocketConnectionStatus) => void;
  private onTranscriptCallback?: TranscriptHandler;
  private onTTSAudioCallback?: TTSAudioHandler;
  private onTTSEventCallback?: TTSEventHandler;
  private onTurnEventCallback?: TurnEventHandler;

  public connect(
    storeSlug: string,
    onMessage?: (msg: WebSocketEnvelope) => void,
    onStatusChange?: (status: WebSocketConnectionStatus) => void,
    onTranscript?: TranscriptHandler,
    onTTSAudio?: TTSAudioHandler,
    onTTSEvent?: TTSEventHandler,
    onTurnEvent?: TurnEventHandler
  ) {
    if (typeof window === "undefined") return;

    this.storeSlug = storeSlug;
    this.explicitlyClosed = false;
    this.onMessageCallback = onMessage;
    this.onStatusCallback = onStatusChange;
    this.onTranscriptCallback = onTranscript;
    this.onTTSAudioCallback = onTTSAudio;
    this.onTTSEventCallback = onTTSEvent;
    this.onTurnEventCallback = onTurnEvent;

    this.initiateConnection();
  }

  private initiateConnection() {
    if (this.ws) {
      if (
        (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING) &&
        this.status === "connected"
      ) {
        return;
      }
      try {
        this.ws.close();
      } catch {}
      this.ws = null;
    }

    this.updateStatus("connecting");

    // Resolve WS Protocol & Host from API or Window location
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host =
      process.env.NEXT_PUBLIC_WS_HOST ||
      process.env.NEXT_PUBLIC_API_URL?.replace(/^http(s?):\/\//, "") ||
      "localhost:8000";

    const cleanHost = host.replace(/\/api\/?$/, "").replace(/\/+$/, "");
    const wsUrl = `${protocol}//${cleanHost}/ws/assistant/${encodeURIComponent(this.storeSlug)}`;

    try {
      this.ws = new WebSocket(wsUrl);

      this.ws.onopen = () => {
        this.reconnectAttempts = 0;
        this.startHeartbeat();
      };

      this.ws.onmessage = (event) => {
        try {
          const parsed: WebSocketEnvelope = JSON.parse(event.data);
          if (parsed.type === "session.ready") {
            this.sessionId = parsed.session_id || null;
            this.updateStatus("connected");
          }

          // Handle STT transcript frames
          if (parsed.type === "transcript.partial") {
            this.onTranscriptCallback?.({
              text: parsed.data?.text || "",
              isFinal: false,
              latency_ms: parsed.data?.latency_ms,
            });
          } else if (parsed.type === "transcript.final") {
            this.onTranscriptCallback?.({
              text: parsed.data?.text || "",
              isFinal: true,
              latency_ms: parsed.data?.latency_ms,
            });
          } else if (parsed.type === "transcript.error") {
            this.onTranscriptCallback?.({
              text: "",
              isFinal: true,
              error: parsed.data?.detail || "Transcription error occurred.",
            });
          }

          // Handle Streaming TTS frames
          if (parsed.type === "tts.audio" && parsed.data) {
            this.onTTSAudioCallback?.({
              audioChunkBase64: parsed.data.audio_chunk || "",
              audioFormat: parsed.data.audio_format || "audio/mpeg",
              sentenceIndex: parsed.data.sentence_index ?? 0,
              totalSentences: parsed.data.total_sentences ?? 1,
              sentenceText: parsed.data.sentence_text || "",
              isFinalSentence: Boolean(parsed.data.is_final_sentence),
              latencyMs: parsed.data.latency_ms,
              elapsedTotalMs: parsed.data.elapsed_total_ms,
            });
          } else if (parsed.type === "tts.started") {
            this.onTTSEventCallback?.({
              type: "started",
              voice: parsed.data?.voice,
            });
          } else if (parsed.type === "tts.completed") {
            this.onTTSEventCallback?.({
              type: "completed",
            });
          } else if (parsed.type === "tts.cancelled") {
            this.onTTSEventCallback?.({
              type: "cancelled",
              detail: parsed.data?.reason,
            });
          } else if (parsed.type === "tts.error") {
            this.onTTSEventCallback?.({
              type: "error",
              detail: parsed.data?.detail || "TTS generation failed.",
            });
          }

          // Handle Turn Detection frames
          if (parsed.type === "turn.started") {
            this.onTurnEventCallback?.({
              type: "started",
              turn_id: parsed.data?.turn_id,
            });
          } else if (parsed.type === "turn.completed") {
            this.onTurnEventCallback?.({
              type: "completed",
              turn_id: parsed.data?.turn_id,
              duration_ms: parsed.data?.duration_ms,
              audio_bytes: parsed.data?.audio_bytes,
            });
          } else if (parsed.type === "turn.cancelled") {
            this.onTurnEventCallback?.({
              type: "cancelled",
              reason: parsed.data?.reason,
            });
          }

          this.onMessageCallback?.(parsed);
        } catch (err) {
          console.warn("[AssistantWS] Error parsing incoming message:", err);
        }
      };

      this.ws.onerror = (err) => {
        console.warn("[AssistantWS] WebSocket error:", err);
        this.updateStatus("error");
      };

      this.ws.onclose = () => {
        this.stopHeartbeat();
        this.ws = null;

        if (!this.explicitlyClosed) {
          this.updateStatus("disconnected");
          this.scheduleReconnect();
        } else {
          this.updateStatus("disconnected");
        }
      };
    } catch (err) {
      console.warn("[AssistantWS] Connection initialization failed:", err);
      this.updateStatus("error");
      this.scheduleReconnect();
    }
  }

  private scheduleReconnect() {
    if (this.explicitlyClosed) return;

    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts += 1;
      const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts - 1), 5000);
      this.reconnectTimeout = setTimeout(() => {
        if (!this.explicitlyClosed) {
          this.initiateConnection();
        }
      }, delay);
    }
  }

  private startHeartbeat() {
    this.stopHeartbeat();
    this.heartbeatInterval = setInterval(() => {
      this.ping();
    }, 30000);
  }

  private stopHeartbeat() {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
      this.heartbeatInterval = null;
    }
  }

  public send(type: string, data: Record<string, any> = {}, requestId?: string): boolean {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return false;
    }

    const envelope: WebSocketEnvelope = {
      type,
      session_id: this.sessionId,
      request_id: requestId || Math.random().toString(36).substring(2, 10),
      timestamp: Date.now() / 1000,
      data,
    };

    try {
      this.ws.send(JSON.stringify(envelope));
      return true;
    } catch {
      return false;
    }
  }

  public ping(echo = "ping"): boolean {
    return this.send("session.ping", { echo });
  }

  public sendText(text: string): boolean {
    return this.send("conversation.text", { text });
  }

  public startAudioStream(format = "audio/webm"): boolean {
    return this.send("audio.start", { format });
  }

  public sendAudioChunk(chunkBase64: string): boolean {
    return this.send("audio.chunk", { chunk: chunkBase64 });
  }

  public sendBinaryAudio(data: ArrayBuffer | Blob): boolean {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return false;
    }
    try {
      this.ws.send(data);
      return true;
    } catch {
      return false;
    }
  }

  public stopAudioStream(options?: { language?: string; prompt?: string }): boolean {
    return this.send("audio.stop", options || {});
  }

  public requestTTS(text: string, voice = "ur-PK-AsadNeural", requestId?: string): boolean {
    return this.send("tts.request", { text, voice }, requestId);
  }

  public cancelTTS(requestId?: string): boolean {
    return this.send("tts.cancel", {}, requestId);
  }

  public sendSpeechStarted(requestId?: string): boolean {
    return this.send("vad.speech_started", {}, requestId);
  }

  public sendSpeechOngoing(energy?: number, requestId?: string): boolean {
    return this.send("vad.speech_ongoing", { energy }, requestId);
  }

  public sendSpeechEnded(requestId?: string): boolean {
    return this.send("vad.speech_ended", {}, requestId);
  }

  public cancelTurn(requestId?: string): boolean {
    return this.send("turn.cancelled", {}, requestId);
  }

  public disconnect() {
    this.explicitlyClosed = true;
    this.stopHeartbeat();

    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout);
      this.reconnectTimeout = null;
    }

    if (this.ws) {
      try {
        if (this.ws.readyState === WebSocket.OPEN) {
          this.send("session.end");
        }
        this.ws.close(1000, "Client unmount or disconnect");
      } catch {}
      this.ws = null;
    }

    this.sessionId = null;
    this.updateStatus("disconnected");
  }

  private updateStatus(newStatus: WebSocketConnectionStatus) {
    this.status = newStatus;
    this.onStatusCallback?.(newStatus);
  }

  public getStatus(): WebSocketConnectionStatus {
    return this.status;
  }

  public getSessionId(): string | null {
    return this.sessionId;
  }
}

export const assistantWebSocket = new AssistantWebSocketService();
