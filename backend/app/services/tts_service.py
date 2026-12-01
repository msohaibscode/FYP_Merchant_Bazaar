import re
import time
import asyncio
import logging
from typing import List, Optional, AsyncGenerator, Dict, Any
import edge_tts

logger = logging.getLogger("tts_service")

DEFAULT_VOICE = "ur-PK-AsadNeural"
DEFAULT_FEMALE_VOICE = "ur-PK-UzmaNeural"
MALE_ENGLISH_VOICE = "en-US-GuyNeural"
FEMALE_ENGLISH_VOICE = "en-US-JennyNeural"

SUPPORTED_VOICES = {
    "ur-PK-AsadNeural": "Urdu (Pakistan) - Asad (Male)",
    "ur-PK-UzmaNeural": "Urdu (Pakistan) - Uzma (Female)",
    "en-US-JennyNeural": "English (US) - Jenny (Female)",
    "en-US-GuyNeural": "English (US) - Guy (Male)",
}

MALE_VOICE_SET = {"ur-PK-AsadNeural", "en-US-GuyNeural"}
FEMALE_VOICE_SET = {"ur-PK-UzmaNeural", "en-US-JennyNeural"}


def get_gender_consistent_fallback(target_voice: str) -> str:
    """Ensures fallback retains the exact same gender and language persona to prevent voice flipping."""
    if target_voice == DEFAULT_FEMALE_VOICE:
        return DEFAULT_FEMALE_VOICE
    if target_voice == DEFAULT_VOICE:
        return DEFAULT_VOICE
    if target_voice in FEMALE_VOICE_SET:
        return FEMALE_ENGLISH_VOICE
    return MALE_ENGLISH_VOICE


class TTSService:
    """
    Streaming & Sentence-Pipelined Text-to-Speech service.
    Segments conversational AI replies into natural sentence boundaries,
    synthesizes audio via Microsoft Edge Neural TTS, and delivers chunked
    audio frames with cancellation support.
    """

    def __init__(self):
        self._cancel_tokens: Dict[str, asyncio.Event] = {}
        self._lock: Optional[asyncio.Lock] = None

    @property
    def lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def clean_text_for_speech(self, text: str) -> str:
        """Strip markdown markers, asterisks, URLs, and code blocks for human-like speech."""
        cleaned = re.sub(r"```[\s\S]*?```", "", text)
        cleaned = re.sub(r"`.*?`", "", cleaned)
        cleaned = re.sub(r"[*_#~>\[\]\(\)]", "", cleaned)
        cleaned = re.sub(r"https?://\S+", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def split_sentences(self, text: str) -> List[str]:
        """
        Segments text into natural sentence boundaries.
        Preserves abbreviations (e.g. Rs. or decimal numbers like 1.5) and Urdu punctuation (۔).
        Merges short fragments (< 4 words) with adjacent sentences to prevent choppy audio.
        """
        cleaned = self.clean_text_for_speech(text)
        if not cleaned:
            return []

        # Protect currency abbreviations and numeric decimals: e.g. Rs. 1500 or 2.5
        protected = re.sub(r"(?<=\bRs)\.", "@DOT@", cleaned, flags=re.IGNORECASE)
        protected = re.sub(r"(?<=\d)\.(?=\d)", "@DOT@", protected)

        # Split on sentence terminals: . ! ? \n and Urdu khatam (۔)
        raw_parts = re.split(r"([.!?۔\n]+)", protected)
        sentences: List[str] = []
        current = ""

        for i in range(0, len(raw_parts), 2):
            part = raw_parts[i]
            sep = raw_parts[i + 1] if i + 1 < len(raw_parts) else ""
            candidate = (current + " " + part + sep).strip()
            candidate = candidate.replace("@DOT@", ".")
            words = candidate.split()

            if len(words) < 4 and i + 2 < len(raw_parts):
                current = candidate
            else:
                if candidate:
                    sentences.append(candidate)
                current = ""

        if current.strip():
            candidate = current.replace("@DOT@", ".").strip()
            if sentences:
                sentences[-1] = sentences[-1] + " " + candidate
            else:
                sentences.append(candidate)

        return [s.strip() for s in sentences if s.strip()]

    async def register_cancel_token(self, session_id: str) -> asyncio.Event:
        """Creates or resets the cancellation token for a session's TTS stream."""
        async with self.lock:
            # Trigger any existing token first
            if session_id in self._cancel_tokens:
                self._cancel_tokens[session_id].set()
            token = asyncio.Event()
            self._cancel_tokens[session_id] = token
            return token

    async def cancel_session_tts(self, session_id: str) -> bool:
        """Cancels any in-flight TTS generation for a session."""
        async with self.lock:
            token = self._cancel_tokens.get(session_id)
            if token and not token.is_set():
                token.set()
                logger.info(f"[TTSService] Cancelled active TTS for session {session_id}")
                return True
            return False

    async def clear_cancel_token(self, session_id: str):
        """Removes the session cancellation token."""
        async with self.lock:
            self._cancel_tokens.pop(session_id, None)

    async def synthesize_single_sentence(
        self,
        sentence: str,
        voice: str = DEFAULT_VOICE,
    ) -> bytes:
        """Synthesizes a single sentence to MP3 audio bytes using Edge-TTS with gender-consistent retries."""
        target_voice = voice if voice in SUPPORTED_VOICES else DEFAULT_VOICE
        fallback = get_gender_consistent_fallback(target_voice)
        voices_to_try = [target_voice, fallback]

        last_error = None
        for v in voices_to_try:
            for attempt in range(2):
                try:
                    comm = edge_tts.Communicate(sentence, v)
                    chunks = []
                    async for chunk in comm.stream():
                        if chunk["type"] == "audio":
                            chunks.append(chunk["data"])
                    if chunks:
                        return b"".join(chunks)
                except Exception as exc:
                    last_error = exc
                    logger.warning(f"[TTSService] Voice {v} attempt {attempt + 1} notice: {exc}")
                    await asyncio.sleep(0.2)

        logger.error(f"[TTSService] All synthesis attempts failed for '{sentence[:30]}': {last_error}")
        return b""

    async def generate_sentence_stream(
        self,
        text: str,
        voice: str = DEFAULT_VOICE,
        cancel_token: Optional[asyncio.Event] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Pipelined sentence generator.
        Yields sequential MP3 audio payloads for each sentence with latency metadata.
        Aborts instantly if cancel_token is set.
        """
        sentences = self.split_sentences(text)
        if not sentences:
            return

        total_sentences = len(sentences)
        t_start = time.time()

        for idx, sentence in enumerate(sentences):
            if cancel_token and cancel_token.is_set():
                logger.info("[TTSService] Stream interrupted by cancellation token.")
                break

            t0 = time.time()
            audio_bytes = await self.synthesize_single_sentence(sentence, voice=voice)
            if not audio_bytes:
                logger.warning(f"[TTSService] Empty audio generated for sentence {idx}, skipping")
                continue

            latency_ms = int((time.time() - t0) * 1000)
            elapsed_total_ms = int((time.time() - t_start) * 1000)

            is_final = (idx == total_sentences - 1)

            yield {
                "sentence_index": idx,
                "total_sentences": total_sentences,
                "sentence_text": sentence,
                "audio_bytes": audio_bytes,
                "audio_format": "audio/mpeg",
                "latency_ms": latency_ms,
                "elapsed_total_ms": elapsed_total_ms,
                "is_final_sentence": is_final,
            }


tts_service = TTSService()

