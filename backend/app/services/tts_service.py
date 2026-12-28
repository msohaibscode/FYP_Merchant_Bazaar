import re
import time
import asyncio
import logging
from typing import List, Optional, AsyncGenerator, Dict, Any
import edge_tts

from app.config import settings
from app.services import provider_resilience
from app.services.salesman_core import GENDER_PERSONA_TABLE
from app.services.usage_monitor import usage_monitor, PLATFORM_TENANT
from app.services.urdu_script_service import has_urdu_script, urdu_script_to_roman_fallback

logger = logging.getLogger("tts_service")

DEFAULT_VOICE = GENDER_PERSONA_TABLE["male"]["urdu_voice"]
DEFAULT_FEMALE_VOICE = GENDER_PERSONA_TABLE["female"]["urdu_voice"]
MALE_URDU_FALLBACK_VOICE = "ur-IN-SalmanNeural"
FEMALE_URDU_FALLBACK_VOICE = "ur-IN-GulNeural"
MALE_ENGLISH_VOICE = GENDER_PERSONA_TABLE["male"]["english_voice"]
FEMALE_ENGLISH_VOICE = GENDER_PERSONA_TABLE["female"]["english_voice"]
DEFAULT_PER_VOICE_TIMEOUT_SECONDS = 2.4

SUPPORTED_VOICES = {
    "ur-PK-AsadNeural": "Urdu (Pakistan) - Asad (Male)",
    "ur-PK-UzmaNeural": "Urdu (Pakistan) - Uzma (Female)",
    "ur-IN-SalmanNeural": "Urdu (India) - Salman (Male)",
    "ur-IN-GulNeural": "Urdu (India) - Gul (Female)",
    "en-US-AndrewNeural": "English (US) - Andrew (Warm Male)",
    "en-US-AvaNeural": "English (US) - Ava (Warm Female)",
    "en-US-AndrewMultilingualNeural": "English (US) - Andrew Multilingual (Male)",
    "en-US-AvaMultilingualNeural": "English (US) - Ava Multilingual (Female)",
    "en-US-EmmaNeural": "English (US) - Emma (Conversational Female)",
    "en-US-BrianNeural": "English (US) - Brian (Approachable Male)",
    "en-US-JennyNeural": "English (US) - Jenny (Female)",
    "en-US-GuyNeural": "English (US) - Guy (Male)",
}

MALE_VOICE_SET = {
    "ur-PK-AsadNeural",
    "ur-IN-SalmanNeural",
    "en-US-AndrewNeural",
    "en-US-AndrewMultilingualNeural",
    "en-US-BrianNeural",
    "en-US-GuyNeural",
}
FEMALE_VOICE_SET = {
    "ur-PK-UzmaNeural",
    "ur-IN-GulNeural",
    "en-US-AvaNeural",
    "en-US-AvaMultilingualNeural",
    "en-US-EmmaNeural",
    "en-US-JennyNeural",
}

# Tuned conversational prosody per voice (+0Hz pitch avoids Edge-TTS socket closes)
VOICE_PROSODY: Dict[str, Dict[str, str]] = {
    "ur-PK-AsadNeural": {"rate": "-3%", "pitch": "+0Hz"},
    "ur-PK-UzmaNeural": {"rate": "-4%", "pitch": "+0Hz"},
    "ur-IN-SalmanNeural": {"rate": "-3%", "pitch": "+0Hz"},
    "ur-IN-GulNeural": {"rate": "-3%", "pitch": "+0Hz"},
    "en-US-AndrewNeural": {"rate": "-3%", "pitch": "+0Hz"},
    "en-US-AvaNeural": {"rate": "-2%", "pitch": "+0Hz"},
    "en-US-AndrewMultilingualNeural": {"rate": "-3%", "pitch": "+0Hz"},
    "en-US-AvaMultilingualNeural": {"rate": "-2%", "pitch": "+0Hz"},
    "en-US-EmmaNeural": {"rate": "-2%", "pitch": "+0Hz"},
    "en-US-BrianNeural": {"rate": "-3%", "pitch": "+0Hz"},
    "en-US-JennyNeural": {"rate": "-3%", "pitch": "+0Hz"},
    "en-US-GuyNeural": {"rate": "-3%", "pitch": "+0Hz"},
}

# Tertiary resilient fallback when a primary regional voice times out
TERTIARY_MALE_FALLBACK = "en-US-AndrewNeural"
TERTIARY_FEMALE_FALLBACK = "en-US-AvaNeural"


def get_gender_consistent_fallback(target_voice: str) -> str:
    """Ensures fallback retains the exact same gender and language persona to prevent voice flipping."""
    if target_voice == DEFAULT_FEMALE_VOICE:
        return DEFAULT_FEMALE_VOICE
    if target_voice == DEFAULT_VOICE:
        return DEFAULT_VOICE
    if target_voice in FEMALE_VOICE_SET:
        return FEMALE_ENGLISH_VOICE
    return MALE_ENGLISH_VOICE


def get_voice_fallback_chain(target_voice: str) -> List[str]:
    """
    Returns an ordered, duplicate-free fallback chain ordered by measured reliability:
      - Male Urdu:   ur-IN-SalmanNeural -> ur-PK-AsadNeural -> en-US-AndrewNeural
      - Female Urdu: ur-IN-GulNeural -> en-US-AvaNeural (ur-PK-UzmaNeural skipped on timeout)
      - English:     [target_voice] -> gender-consistent warm English voice
    """
    resolved = target_voice if target_voice in SUPPORTED_VOICES else DEFAULT_VOICE
    is_female = resolved in FEMALE_VOICE_SET

    if resolved == MALE_URDU_FALLBACK_VOICE:
        raw_chain = [MALE_URDU_FALLBACK_VOICE, DEFAULT_VOICE, MALE_ENGLISH_VOICE]
    elif resolved == DEFAULT_VOICE:
        raw_chain = [DEFAULT_VOICE, MALE_URDU_FALLBACK_VOICE, MALE_ENGLISH_VOICE]
    elif resolved in ("ur-PK-UzmaNeural", DEFAULT_FEMALE_VOICE):
        raw_chain = [DEFAULT_FEMALE_VOICE, FEMALE_ENGLISH_VOICE, "ur-PK-UzmaNeural"]
    elif resolved == FEMALE_ENGLISH_VOICE:
        raw_chain = [FEMALE_ENGLISH_VOICE, DEFAULT_FEMALE_VOICE]
    elif is_female:
        raw_chain = [resolved, FEMALE_ENGLISH_VOICE]
    else:
        raw_chain = [resolved, MALE_ENGLISH_VOICE]

    deduped: List[str] = []
    for v in raw_chain:
        if v not in deduped:
            deduped.append(v)
    return deduped


class TTSService:
    """
    Streaming & Sentence-Pipelined Text-to-Speech service.
    Segments conversational AI replies into natural sentence boundaries,
    synthesizes audio via Microsoft Edge Neural TTS, and delivers chunked
    audio frames with cancellation support.
    """

    def __init__(self):
        self._cancel_tokens: Dict[str, asyncio.Event] = {}
        self._session_voices: Dict[str, str] = {}
        self._failed_voices_by_session: Dict[str, set[str]] = {}
        self._audio_cache: Dict[tuple, bytes] = {}
        self._lock: Optional[asyncio.Lock] = None

    def _put_cache(self, sentence: str, voice: str, audio: bytes) -> None:
        if not audio:
            return
        if len(self._audio_cache) >= 300:
            oldest = next(iter(self._audio_cache))
            del self._audio_cache[oldest]
        self._audio_cache[(sentence, voice)] = audio

    def get_failed_voices(self, session_id: Optional[str]) -> set[str]:
        if not session_id:
            return set()
        return self._failed_voices_by_session.get(session_id, set())

    def mark_voice_failed(self, session_id: Optional[str], voice: str) -> None:
        if not session_id or not voice:
            return
        self._failed_voices_by_session.setdefault(session_id, set()).add(voice)

    def get_locked_voice(self, session_id: Optional[str], language: str = "ur-PK") -> Optional[str]:
        """Returns the locked voice for a `(session_id, language_bucket)` if already established."""
        if not session_id:
            return None
        lang_bucket = "en" if (language and "en" in language.lower()) else "ur"
        return self._session_voices.get(f"{session_id}:{lang_bucket}")

    def set_locked_voice(self, session_id: Optional[str], voice: str, language: str = "ur-PK") -> None:
        """Locks the active voice for the rest of this session's conversation."""
        if not session_id or not voice:
            return
        lang_bucket = "en" if (language and "en" in language.lower()) else "ur"
        self._session_voices[f"{session_id}:{lang_bucket}"] = voice

    def clear_locked_voice(self, session_id: Optional[str]) -> None:
        if not session_id:
            return
        self._session_voices.pop(f"{session_id}:ur", None)
        self._session_voices.pop(f"{session_id}:en", None)
        self._failed_voices_by_session.pop(session_id, None)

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

    def polish_text_for_natural_speech(self, text: str) -> str:
        """
        Normalizes written tokens (currency, percentages, symbols, dashes)
        into warm, natural spoken phrasing right before synthesis.
        """
        polished = self.clean_text_for_speech(text)
        if not polished:
            return ""
        # Strip emojis / pictographs that cause awkward pauses
        polished = re.sub(r"[\U00010000-\U0010ffff]", "", polished)
        # Speak prices naturally: "Rs. 1,500" or "PKR 1500"
        currency_word = "روپے" if has_urdu_script(polished) else "rupees"
        polished = re.sub(
            r"\b(?:Rs\.?|PKR)\s*([\d,]+(?:\.\d+)?)\b",
            lambda m: f"{m.group(1).replace(',', '')} {currency_word}",
            polished,
            flags=re.IGNORECASE,
        )
        # Remove thousands commas inside remaining numbers so TTS reads them smoothly
        polished = re.sub(r"(?<=\d),(?=\d{3}\b)", "", polished)
        # Natural spoken symbols & clause breathing pauses
        polished = polished.replace("&", " and ").replace("%", " percent")
        polished = re.sub(r"\s*[—–;]+\s*", ", ", polished)
        polished = re.sub(r"\s+-\s+", ", ", polished)
        polished = re.sub(r"\s+", " ", polished).strip()
        return polished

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
        fallback_text: Optional[str] = None,
        per_voice_timeout: Optional[float] = None,
    ) -> bytes:
        audio_bytes, _ = await self.synthesize_with_voice_lock(
            sentence=sentence,
            voice=voice,
            fallback_text=fallback_text,
            per_voice_timeout=per_voice_timeout,
            session_id=None,
            language="ur-PK",
        )
        return audio_bytes

    async def synthesize_with_voice_lock(
        self,
        sentence: str,
        voice: str = DEFAULT_VOICE,
        fallback_text: Optional[str] = None,
        per_voice_timeout: Optional[float] = None,
        session_id: Optional[str] = None,
        language: str = "ur-PK",
    ) -> tuple[bytes, str]:
        """
        Resilient single-sentence synthesis with:
          - Global in-memory cache lookup (0ms on hits)
          - Per-session failed-voice blacklist (never retries a timed-out voice in same session)
          - Parallel race between primary and first healthy fallback (capped ~2.4s)
          - Session voice lock on the winning voice
        """
        requested_voice = voice if voice in SUPPORTED_VOICES else DEFAULT_VOICE
        locked_voice = self.get_locked_voice(session_id, language)
        target_voice = locked_voice if (locked_voice and locked_voice in SUPPORTED_VOICES) else requested_voice
        failed_in_session = self.get_failed_voices(session_id)
        candidate_voices = [v for v in get_voice_fallback_chain(target_voice) if v not in failed_in_session]
        if not candidate_voices:
            return b"", target_voice

        spoken_sentence = self.polish_text_for_natural_speech(sentence) or sentence.strip()
        if not spoken_sentence:
            return b"", target_voice

        # Instant cache hit across any healthy candidate voice
        for v in candidate_voices:
            cached = self._audio_cache.get((spoken_sentence, v))
            if cached:
                self.set_locked_voice(session_id, v, language)
                return cached, v

        voice_timeout = float(
            per_voice_timeout
            if per_voice_timeout is not None
            else getattr(settings, "TTS_VOICE_TIMEOUT_SECONDS", DEFAULT_PER_VOICE_TIMEOUT_SECONDS)
            or DEFAULT_PER_VOICE_TIMEOUT_SECONDS
        )
        voice_timeout = min(max(voice_timeout, 1.0), 3.0)

        async def _synth(v: str, text_to_speak: str) -> bytes:
            prosody = VOICE_PROSODY.get(v, {"rate": "-2%", "pitch": "+0Hz"})
            comm = edge_tts.Communicate(
                text_to_speak,
                v,
                rate=prosody["rate"],
                pitch=prosody["pitch"],
                connect_timeout=max(1, min(2, int(voice_timeout))),
                receive_timeout=max(2, int(voice_timeout) + 1),
            )
            chunks = []
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    chunks.append(chunk["data"])
            return b"".join(chunks) if chunks else b""

        async def _try_one(v: str) -> tuple[str, bytes]:
            text_for_voice = spoken_sentence
            if v.startswith("en-") and has_urdu_script(spoken_sentence):
                raw_fallback = fallback_text or urdu_script_to_roman_fallback(spoken_sentence)
                text_for_voice = self.polish_text_for_natural_speech(raw_fallback) or raw_fallback

            audio = await asyncio.wait_for(
                provider_resilience.execute(
                    f"edge_tts:{v}",
                    lambda vv=v, tt=text_for_voice: _synth(vv, tt),
                    retries=0,
                    deadline_seconds=voice_timeout,
                ),
                timeout=voice_timeout,
            )
            usage_monitor.record_tts(PLATFORM_TENANT, len(text_for_voice))
            if not audio:
                raise RuntimeError(f"Empty audio from {v}")
            return v, audio

        # If already locked on a proven voice for this session, run it directly (1 network call).
        # Otherwise race top 2 healthy candidates in parallel and lock the winner.
        race_voices = [candidate_voices[0]] if (locked_voice and locked_voice == candidate_voices[0]) else candidate_voices[:2]
        tasks = {asyncio.create_task(_try_one(v)): v for v in race_voices}
        pending = set(tasks.keys())

        try:
            while pending:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    v_name = tasks[task]
                    try:
                        win_voice, audio = task.result()
                        if audio:
                            for p_task in pending:
                                p_task.cancel()
                            self.set_locked_voice(session_id, win_voice, language)
                            self._put_cache(spoken_sentence, win_voice, audio)
                            return audio, win_voice
                    except Exception as exc:
                        self.mark_voice_failed(session_id, v_name)
                        logger.warning(f"[TTSService] Voice {v_name} failed/timed out ({type(exc).__name__}); skipping for session.")
        finally:
            if pending:
                for p_task in pending:
                    p_task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)

        logger.warning(f"[TTSService] Fast TTS race returned no audio within {voice_timeout}s; delegating to browser speechSynthesis.")
        return b"", candidate_voices[0]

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

