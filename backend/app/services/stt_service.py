import io
import time
import asyncio
import logging
import httpx
from typing import Optional, Dict, Any
from app.config import settings

logger = logging.getLogger("stt_service")

GROQ_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
PRIMARY_MODEL = "whisper-large-v3-turbo"
FALLBACK_MODEL = "whisper-large-v3"

# Operational Limits
MAX_CHUNK_BYTES = 256 * 1024       # 256 KB per individual chunk
MAX_BUFFER_BYTES = 5 * 1024 * 1024   # 5 MB max total per utterance (~1-2 minutes)
PROVIDER_TIMEOUT = 15.0            # 15s timeout for Groq API call


class STTService:
    """
    Streaming & Chunk-based Speech-to-Text service.
    Buffers incoming microphone audio chunks per voice session,
    validates constraints, and performs low-latency transcription via Groq Whisper.
    """

    def __init__(self):
        self._session_buffers: Dict[str, bytearray] = {}
        self._session_formats: Dict[str, str] = {}
        self._session_chunks: Dict[str, int] = {}
        self._session_start_times: Dict[str, float] = {}
        self._lock: Optional[asyncio.Lock] = None

    @property
    def lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def start_audio_stream(
        self,
        session_id: str,
        audio_format: str = "audio/webm",
    ) -> Dict[str, Any]:
        """Initializes or resets the audio buffer for an utterance."""
        # Sanitize mime format (strip codec parameters like ;codecs=opus)
        clean_format = audio_format.split(";")[0].strip().lower()

        async with self.lock:
            self._session_buffers[session_id] = bytearray()
            self._session_formats[session_id] = clean_format
            self._session_chunks[session_id] = 0
            self._session_start_times[session_id] = time.time()

        return {
            "status": "stream_started",
            "format": clean_format,
            "session_id": session_id,
        }

    async def append_audio_chunk(
        self,
        session_id: str,
        chunk_bytes: bytes,
    ) -> Dict[str, Any]:
        """
        Appends raw binary audio bytes to the active session buffer with size guards.
        """
        if len(chunk_bytes) > MAX_CHUNK_BYTES:
            raise ValueError(
                f"Audio chunk of {len(chunk_bytes)} bytes exceeds maximum allowed size ({MAX_CHUNK_BYTES} bytes)."
            )

        async with self.lock:
            if session_id not in self._session_buffers:
                self._session_buffers[session_id] = bytearray()
                self._session_formats[session_id] = "audio/webm"
                self._session_chunks[session_id] = 0
                self._session_start_times[session_id] = time.time()

            current_size = len(self._session_buffers[session_id])
            if current_size + len(chunk_bytes) > MAX_BUFFER_BYTES:
                raise ValueError(
                    f"Session audio buffer exceeds maximum size of {MAX_BUFFER_BYTES} bytes."
                )

            self._session_buffers[session_id].extend(chunk_bytes)
            self._session_chunks[session_id] += 1
            total_bytes = len(self._session_buffers[session_id])
            chunk_num = self._session_chunks[session_id]

        return {
            "session_id": session_id,
            "chunk_number": chunk_num,
            "total_bytes": total_bytes,
        }

    async def transcribe_session_audio(
        self,
        session_id: str,
        prompt: Optional[str] = None,
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Sends buffered audio to Groq Whisper and returns the transcribed text.
        Flushes and cleans up the buffer upon completion.
        """
        async with self.lock:
            audio_buffer = self._session_buffers.pop(session_id, None)
            mime_format = self._session_formats.pop(session_id, "audio/webm")
            self._session_chunks.pop(session_id, None)
            self._session_start_times.pop(session_id, None)

        if not audio_buffer or len(audio_buffer) == 0:
            return {
                "text": "",
                "latency_ms": 0,
                "error": "No audio data was received for transcription.",
            }

        api_key = (settings.GROQ_API_KEY or "").strip()
        if not api_key:
            return {
                "text": "",
                "latency_ms": 0,
                "error": "GROQ_API_KEY is not configured.",
            }

        raw_audio_bytes = bytes(audio_buffer)

        # Minimum audio frame threshold guard (tiny fragments < 2000 bytes cannot contain valid speech)
        if len(raw_audio_bytes) < 2000:
            logger.info(f"Audio buffer too small ({len(raw_audio_bytes)} bytes) to transcribe. Discarding noise.")
            return {
                "text": "",
                "latency_ms": 0,
                "error": None,
            }

        # Normalize and clean MIME format (strip codec suffixes like ;codecs=opus)
        clean_mime = mime_format.split(";")[0].strip().lower()
        ext = "webm"
        if "wav" in clean_mime:
            ext = "wav"
            clean_mime = "audio/wav"
        elif "mp3" in clean_mime or "mpeg" in clean_mime:
            ext = "mp3"
            clean_mime = "audio/mpeg"
        elif "mp4" in clean_mime:
            ext = "mp4"
            clean_mime = "audio/mp4"
        elif "ogg" in clean_mime:
            ext = "ogg"
            clean_mime = "audio/ogg"
        else:
            ext = "webm"
            clean_mime = "audio/webm"

        filename = f"audio_{session_id[:8]}.{ext}"

        headers = {
            "User-Agent": "MerchantBazaar-AI/1.0",
            "Authorization": f"Bearer {api_key}",
        }

        # Domain vocabulary biasing prompt for Pakistani e-commerce
        default_prompt = (
            "Urdu and English speech, Pakistani e-commerce storefront, "
            "products, prices, delivery, Assalam-o-Alaikum, order status."
        )
        effective_prompt = prompt or default_prompt

        t0 = time.time()
        last_error = ""

        from app.services import provider_resilience
        from app.services.usage_monitor import usage_monitor, PLATFORM_TENANT

        for model_name in [PRIMARY_MODEL, FALLBACK_MODEL]:
            files = {
                "file": (filename, raw_audio_bytes, clean_mime),
            }
            data: Dict[str, Any] = {
                "model": model_name,
                "response_format": "json",
                "prompt": effective_prompt,
            }
            if language:
                data["language"] = language

            try:
                async with httpx.AsyncClient(timeout=PROVIDER_TIMEOUT) as client:
                    resp = await provider_resilience.execute(
                        "groq_stt",
                        lambda: client.post(
                            GROQ_STT_URL,
                            headers=headers,
                            files=files,
                            data=data,
                        ),
                        retries=int(getattr(settings, "PROVIDER_RETRIES", 2) or 0),
                        deadline_seconds=PROVIDER_TIMEOUT,
                    )
                    usage_monitor.record_stt(
                        PLATFORM_TENANT, len(raw_audio_bytes)
                    )
                    latency_ms = int((time.time() - t0) * 1000)

                    if resp.status_code == 200:
                        payload = resp.json()
                        raw_text = payload.get("text", "").strip()
                        return {
                            "text": raw_text,
                            "latency_ms": latency_ms,
                            "model_used": model_name,
                            "audio_bytes": len(raw_audio_bytes),
                            "error": None,
                        }
                    elif resp.status_code == 400 and "invalid_media_file" in resp.text:
                        # Non-speech fragment or broken header: treat gracefully as silence
                        logger.info(f"Groq rejected audio fragment ({len(raw_audio_bytes)} bytes) as invalid media. Treating as empty.")
                        return {
                            "text": "",
                            "latency_ms": latency_ms,
                            "model_used": model_name,
                            "audio_bytes": len(raw_audio_bytes),
                            "error": None,
                        }
                    else:
                        last_error = f"Model {model_name} returned HTTP {resp.status_code}: {resp.text}"
                        logger.warning(f"[STT Error] {last_error}")
            except provider_resilience.ProviderUnavailable as exc:
                last_error = f"Provider outage ({exc.category}) for model {model_name}."
                logger.warning(f"[STT Outage] {last_error}")
                break
            except Exception as exc:
                last_error = f"Exception calling {model_name}: {str(exc)}"
                logger.warning(f"[STT Exception] {last_error}")

        latency_ms = int((time.time() - t0) * 1000)
        return {
            "text": "",
            "latency_ms": latency_ms,
            "error": last_error or "Transcription failed across all models.",
        }

    async def clear_session_buffer(self, session_id: str):
        """Immediately discard in-memory audio for a session (e.g. on client disconnect)."""
        async with self.lock:
            self._session_buffers.pop(session_id, None)
            self._session_formats.pop(session_id, None)
            self._session_chunks.pop(session_id, None)
            self._session_start_times.pop(session_id, None)


stt_service = STTService()
