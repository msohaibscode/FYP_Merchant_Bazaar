import time
import enum
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class ClientMessageType(str, enum.Enum):
    SESSION_START = "session.start"
    SESSION_PING = "session.ping"
    SESSION_END = "session.end"
    CONVERSATION_TEXT = "conversation.text"
    CONVERSATION_USER_MESSAGE = "conversation.user_message"
    CONVERSATION_INTERRUPT = "conversation.interrupt"
    AUDIO_START = "audio.start"
    AUDIO_CHUNK = "audio.chunk"
    AUDIO_STOP = "audio.stop"
    TTS_REQUEST = "tts.request"
    TTS_CANCEL = "tts.cancel"
    VAD_SPEECH_STARTED = "vad.speech_started"
    VAD_SPEECH_ONGOING = "vad.speech_ongoing"
    VAD_SPEECH_ENDED = "vad.speech_ended"
    TURN_CANCELLED = "turn.cancelled"


class ServerMessageType(str, enum.Enum):
    SESSION_READY = "session.ready"
    SESSION_ERROR = "session.error"
    SESSION_PONG = "session.pong"
    CONVERSATION_ACK = "conversation.ack"
    CONVERSATION_STARTED = "conversation.started"
    CONVERSATION_USER_MESSAGE = "conversation.user_message"
    CONVERSATION_ASSISTANT_MESSAGE = "conversation.assistant_message"
    CONVERSATION_TURN_STARTED = "conversation.turn_started"
    CONVERSATION_TURN_COMPLETED = "conversation.turn_completed"
    CONVERSATION_TURN_INTERRUPTED = "conversation.turn_interrupted"
    CONVERSATION_CONTEXT_UPDATED = "conversation.context_updated"
    CONVERSATION_ENDED = "conversation.ended"
    CONVERSATION_ERROR = "conversation.error"
    AUDIO_ACK = "audio.ack"
    AUDIO_ACCEPTED = "audio.accepted"
    TRANSCRIPT_PARTIAL = "transcript.partial"
    TRANSCRIPT_FINAL = "transcript.final"
    TRANSCRIPT_ERROR = "transcript.error"
    TTS_STARTED = "tts.started"
    TTS_AUDIO = "tts.audio"
    TTS_COMPLETED = "tts.completed"
    TTS_CANCELLED = "tts.cancelled"
    TTS_ERROR = "tts.error"
    VAD_STATE = "vad.state"
    TURN_STARTED = "turn.started"
    TURN_COMPLETED = "turn.completed"
    TURN_CANCELLED = "turn.cancelled"
    SESSION_CLOSED = "session.closed"


class WebSocketMessageEnvelope(BaseModel):
    """Base standard envelope for all WebSocket messages."""
    type: str
    session_id: Optional[str] = None
    request_id: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)
    data: Optional[Dict[str, Any]] = Field(default_factory=dict)


class ClientMessage(WebSocketMessageEnvelope):
    """Validated message sent from browser client to server."""
    pass


class ServerMessage(WebSocketMessageEnvelope):
    """Validated message dispatched from server to client."""
    pass
