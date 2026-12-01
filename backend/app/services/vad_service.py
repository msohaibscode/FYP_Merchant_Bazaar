"""
Voice Activity Detection (VAD) & Turn Detection Service.
Tracks conversational turn states per session, manages speech boundaries,
handles pre-roll buffering, silence detection, thinking pause tolerances,
and orchestrates seamless handoff to the STT service.
"""

import time
import uuid
import enum
import logging
from typing import Optional, Dict, Any, List
from collections import deque
from dataclasses import dataclass, field

logger = logging.getLogger("vad_service")


class TurnState(str, enum.Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    SPEECH_DETECTED = "SPEECH_DETECTED"
    SPEAKING = "SPEAKING"
    END_OF_TURN = "END_OF_TURN"
    PROCESSING = "PROCESSING"


@dataclass
class VADConfig:
    """Configurable thresholds for Voice Activity and Turn Detection."""
    silence_threshold_ms: float = 1200.0       # 1.2s silence finishes speaking turn
    min_speech_duration_ms: float = 300.0      # Discard clicks/coughs shorter than 300ms
    max_speech_duration_ms: float = 25000.0    # 25s continuous speech safety limit
    pre_roll_buffer_ms: float = 400.0          # Retain 400ms audio prior to speech onset
    energy_threshold: float = 0.015            # Relative RMS energy speech cutoff
    speech_band_min_hz: int = 100              # Human speech lower bound
    speech_band_max_hz: int = 3500             # Human speech upper bound


@dataclass
class SessionVADState:
    """Per-session isolated state tracking for VAD and Turn Management."""
    session_id: str
    state: TurnState = TurnState.IDLE
    turn_id: str = field(default_factory=lambda: f"turn_{uuid.uuid4().hex[:8]}")
    turn_count: int = 0
    speech_start_time: Optional[float] = None
    last_speech_time: Optional[float] = None
    silence_start_time: Optional[float] = None
    accumulated_speech_ms: float = 0.0
    dynamic_silence_threshold_ms: Optional[float] = None
    is_processing: bool = False

    # Audio buffers
    pre_roll_chunks: deque = field(default_factory=lambda: deque(maxlen=6))
    speech_chunks: List[bytes] = field(default_factory=list)
    audio_format: str = "audio/webm"


class VADService:
    """
    Real-time Voice Activity Detection and Turn Detection Service.
    Enforces store and visitor session isolation.
    """

    def __init__(self, config: Optional[VADConfig] = None):
        self.config = config or VADConfig()
        self._sessions: Dict[str, SessionVADState] = {}

    def get_or_create_session(self, session_id: str, audio_format: str = "audio/webm") -> SessionVADState:
        if session_id not in self._sessions:
            self._sessions[session_id] = SessionVADState(
                session_id=session_id,
                audio_format=audio_format,
            )
        return self._sessions[session_id]

    async def start_listening(self, session_id: str, audio_format: str = "audio/webm") -> Dict[str, Any]:
        """Transitions session to LISTENING state and readies buffers."""
        session = self.get_or_create_session(session_id, audio_format=audio_format)
        session.state = TurnState.LISTENING
        session.speech_start_time = None
        session.last_speech_time = None
        session.silence_start_time = None
        session.accumulated_speech_ms = 0.0
        session.speech_chunks = []
        session.is_processing = False
        return {
            "session_id": session_id,
            "state": session.state.value,
            "turn_id": session.turn_id,
        }

    async def on_speech_started(
        self,
        session_id: str,
        timestamp: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Handles speech onset detection."""
        session = self.get_or_create_session(session_id)
        now = timestamp or time.time()

        if session.state in (TurnState.IDLE, TurnState.LISTENING, TurnState.END_OF_TURN):
            session.state = TurnState.SPEECH_DETECTED
            session.speech_start_time = now
            session.last_speech_time = now
            session.silence_start_time = None
            session.accumulated_speech_ms = 0.0

            # Prepend pre-roll chunks so initial syllables are preserved
            session.speech_chunks = list(session.pre_roll_chunks)

        return {
            "session_id": session_id,
            "state": session.state.value,
            "turn_id": session.turn_id,
            "speech_start_time": session.speech_start_time,
        }

    async def on_speech_ongoing(
        self,
        session_id: str,
        chunk_bytes: Optional[bytes] = None,
        energy: Optional[float] = None,
        timestamp: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Updates active speech state and accumulates turn audio."""
        session = self.get_or_create_session(session_id)
        now = timestamp or time.time()

        if session.state in (TurnState.SPEECH_DETECTED, TurnState.LISTENING):
            session.state = TurnState.SPEAKING

        if session.speech_start_time:
            session.accumulated_speech_ms = (now - session.speech_start_time) * 1000.0

        session.last_speech_time = now
        session.silence_start_time = None

        if chunk_bytes:
            session.speech_chunks.append(chunk_bytes)

        # Check if max speech duration reached (force end of turn)
        force_end = session.accumulated_speech_ms >= self.config.max_speech_duration_ms

        return {
            "session_id": session_id,
            "state": session.state.value,
            "turn_id": session.turn_id,
            "duration_ms": session.accumulated_speech_ms,
            "force_end": force_end,
        }

    async def append_pre_roll(self, session_id: str, chunk_bytes: bytes):
        """Buffers chunks prior to speech onset."""
        session = self.get_or_create_session(session_id)
        if session.state in (TurnState.IDLE, TurnState.LISTENING):
            session.pre_roll_chunks.append(chunk_bytes)

    async def on_speech_ended(
        self,
        session_id: str,
        timestamp: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Marks speech pause/silence and starts turn completion countdown."""
        session = self.get_or_create_session(session_id)
        now = timestamp or time.time()

        if session.state in (TurnState.SPEECH_DETECTED, TurnState.SPEAKING):
            session.silence_start_time = now

        return {
            "session_id": session_id,
            "state": session.state.value,
            "turn_id": session.turn_id,
            "silence_start_time": session.silence_start_time,
        }

    async def check_turn_completion(
        self,
        session_id: str,
        current_time: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Evaluates whether customer has finished speaking turn based on silence threshold.
        Returns turn data if turn is completed, else None.
        """
        session = self._sessions.get(session_id)
        if not session:
            return None

        if session.is_processing or session.state in (TurnState.IDLE, TurnState.LISTENING, TurnState.PROCESSING):
            return None

        now = current_time or time.time()

        # Condition 1: Silence duration exceeded dynamic or static threshold
        effective_silence_threshold = (
            session.dynamic_silence_threshold_ms
            if session.dynamic_silence_threshold_ms is not None
            else self.config.silence_threshold_ms
        )

        silence_done = False
        if session.silence_start_time:
            silence_ms = (now - session.silence_start_time) * 1000.0
            if silence_ms >= effective_silence_threshold:
                silence_done = True

        # Condition 2: Max speech duration exceeded
        max_done = session.accumulated_speech_ms >= self.config.max_speech_duration_ms

        if silence_done or max_done:
            # Validate minimum speech duration guard (discard short clicks / pops)
            if session.accumulated_speech_ms < self.config.min_speech_duration_ms:
                logger.info(
                    f"[VAD] Discarding short noise fragment ({session.accumulated_speech_ms:.1f}ms) "
                    f"for session {session_id}"
                )
                session.state = TurnState.LISTENING
                session.speech_chunks = []
                session.speech_start_time = None
                session.silence_start_time = None
                return None

            # Transition to END_OF_TURN & PROCESSING
            session.state = TurnState.PROCESSING
            session.is_processing = True
            turn_audio = b"".join(session.speech_chunks)
            turn_info = {
                "session_id": session_id,
                "turn_id": session.turn_id,
                "turn_number": session.turn_count + 1,
                "duration_ms": int(session.accumulated_speech_ms),
                "audio_bytes": len(turn_audio),
                "raw_audio": turn_audio,
                "audio_format": session.audio_format,
            }

            # Increment turn count and generate next turn ID
            session.turn_count += 1
            session.turn_id = f"turn_{uuid.uuid4().hex[:8]}"
            session.speech_chunks = []
            session.speech_start_time = None
            session.silence_start_time = None
            session.accumulated_speech_ms = 0.0

            return turn_info

        return None

    async def finalize_turn_manual(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Immediately finishes active turn (e.g. user toggled mic or clicked submit)."""
        session = self._sessions.get(session_id)
        if not session or session.is_processing:
            return None

        if not session.speech_chunks:
            session.state = TurnState.LISTENING
            return None

        session.state = TurnState.PROCESSING
        session.is_processing = True
        turn_audio = b"".join(session.speech_chunks)
        turn_info = {
            "session_id": session_id,
            "turn_id": session.turn_id,
            "turn_number": session.turn_count + 1,
            "duration_ms": int(session.accumulated_speech_ms),
            "audio_bytes": len(turn_audio),
            "raw_audio": turn_audio,
            "audio_format": session.audio_format,
        }

        session.turn_count += 1
        session.turn_id = f"turn_{uuid.uuid4().hex[:8]}"
        session.speech_chunks = []
        session.speech_start_time = None
        session.silence_start_time = None
        session.accumulated_speech_ms = 0.0

        return turn_info

    async def reset_turn_processing(self, session_id: str):
        """Resets processing flag and returns session to LISTENING state."""
        session = self._sessions.get(session_id)
        if session:
            session.is_processing = False
            session.state = TurnState.LISTENING

    async def cancel_active_turn(self, session_id: str):
        """Cancels and discards active speaking turn."""
        session = self._sessions.get(session_id)
        if session:
            session.state = TurnState.LISTENING
            session.speech_chunks = []
            session.speech_start_time = None
            session.silence_start_time = None
            session.accumulated_speech_ms = 0.0
            session.is_processing = False

    def set_dynamic_silence_threshold(self, session_id: str, threshold_ms: float):
        """Allows dynamic adjustment of silence duration (e.g. 400ms for short complete thoughts, 1800ms for thinking pauses)."""
        session = self._sessions.get(session_id)
        if session:
            session.dynamic_silence_threshold_ms = threshold_ms

    def reset_silence_threshold(self, session_id: str):
        """Restores default silence duration."""
        session = self._sessions.get(session_id)
        if session:
            session.dynamic_silence_threshold_ms = None

    async def clear_session(self, session_id: str):
        """Frees all VAD state and buffers for a session upon disconnect."""
        self._sessions.pop(session_id, None)


vad_service = VADService()
