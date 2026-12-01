import time
import uuid
import asyncio
from typing import Optional, Dict, Set, List, Any
from uuid import UUID
from dataclasses import dataclass, field


@dataclass
class VoiceSession:
    """Represents an active, isolated voice session for a storefront visitor."""
    session_id: str
    store_id: UUID
    store_slug: str
    store_name: str
    websocket: Any
    connection_state: str = "connected"
    created_at: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)
    correlation_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    history: List[Dict[str, str]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def touch(self):
        """Update last active timestamp."""
        self.last_activity = time.time()


class VoiceSessionManager:
    """
    In-memory, thread-safe session manager for real-time voice sessions.
    Enforces store-level isolation and concurrency limits without external Redis dependencies.
    """

    MAX_SESSIONS_PER_STORE: int = 50
    GLOBAL_MAX_SESSIONS: int = 500
    SESSION_TIMEOUT_SECONDS: int = 600  # 10 minutes max session age

    def __init__(self):
        self._sessions: Dict[str, VoiceSession] = {}
        self._store_sessions: Dict[str, Set[str]] = {}
        self._lock = asyncio.Lock()

    async def create_session(
        self,
        store_id: UUID,
        store_slug: str,
        store_name: str,
        websocket: Any,
    ) -> VoiceSession:
        """Creates and registers a new isolated voice session for a storefront."""
        async with self._lock:
            # Check global limits
            if len(self._sessions) >= self.GLOBAL_MAX_SESSIONS:
                raise ValueError("System voice gateway capacity reached. Please try again shortly.")

            # Check per-store limits
            active_store_sessions = self._store_sessions.setdefault(store_slug, set())
            if len(active_store_sessions) >= self.MAX_SESSIONS_PER_STORE:
                raise ValueError(f"Active voice connections limit reached for store '{store_slug}'.")

            session_id = str(uuid.uuid4())
            session = VoiceSession(
                session_id=session_id,
                store_id=store_id,
                store_slug=store_slug,
                store_name=store_name,
                websocket=websocket,
            )

            self._sessions[session_id] = session
            active_store_sessions.add(session_id)
            return session

    def get_session(self, session_id: str) -> Optional[VoiceSession]:
        """Retrieve an active session by its ID."""
        return self._sessions.get(session_id)

    def touch_session(self, session_id: str) -> bool:
        """Mark session as active."""
        session = self._sessions.get(session_id)
        if session:
            session.touch()
            return True
        return False

    async def remove_session(self, session_id: str) -> Optional[VoiceSession]:
        """Safely clean up and unregister a disconnected voice session."""
        async with self._lock:
            session = self._sessions.pop(session_id, None)
            if session:
                session.connection_state = "disconnected"
                store_slug = session.store_slug
                if store_slug in self._store_sessions:
                    self._store_sessions[store_slug].discard(session_id)
                    if not self._store_sessions[store_slug]:
                        del self._store_sessions[store_slug]
            return session

    def get_store_active_session_count(self, store_slug: str) -> int:
        """Returns the number of active voice sessions for a given store."""
        return len(self._store_sessions.get(store_slug, set()))

    def get_total_active_sessions(self) -> int:
        """Returns total active voice sessions across all stores."""
        return len(self._sessions)


# Global singleton instance for the FastAPI process
voice_session_manager = VoiceSessionManager()

