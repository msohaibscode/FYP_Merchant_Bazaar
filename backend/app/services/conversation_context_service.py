import time
import uuid
import asyncio
import logging
import re
from typing import Optional, Dict, List, Any
from uuid import UUID
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger("conversation_context_service")

CUSTOMER_NAME_PATTERNS = [
    re.compile(r"(?:mera\s+naam|naam\s+hai|my\s+name\s+is|i\s+am|main\s+hoon)\s+([A-Za-z]+)", re.IGNORECASE),
    re.compile(r"^([A-Za-z]+)\s+mera\s+naam", re.IGNORECASE),
]

COMMON_NON_NAMES = {
    "hello", "hi", "suno", "bhai", "haan", "nahi", "no", "yes", "theek", "ok", "okay",
    "kya", "kaise", "wait", "ruko", "stop", "chup", "good", "morning", "sir", "madam",
    "please", "kindly", "shukriya", "thanks", "thank", "you", "store", "price", "rate",
}


def extract_customer_name(text: str, previous_messages: List["ConversationMessage"]) -> Optional[str]:
    text_clean = text.strip()
    for pat in CUSTOMER_NAME_PATTERNS:
        match = pat.search(text_clean)
        if match:
            candidate = match.group(1).strip()
            if candidate.lower() not in COMMON_NON_NAMES and len(candidate) >= 3:
                return candidate.capitalize()

    if previous_messages:
        last_asst = next((m for m in reversed(previous_messages) if m.role == MessageRole.ASSISTANT), None)
        if last_asst and any(w in last_asst.content.lower() for w in ["naam", "name"]):
            tokens = text_clean.split()
            if 1 <= len(tokens) <= 2:
                candidate = tokens[0]
                if candidate.isalpha() and candidate.lower() not in COMMON_NON_NAMES and len(candidate) >= 3:
                    return " ".join(t.capitalize() for t in tokens if t.isalpha())
    return None


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class MessageStatus(str, Enum):
    COMPLETED = "completed"
    INTERRUPTED = "interrupted"
    PROCESSING = "processing"
    FAILED = "failed"


@dataclass
class ConversationMessage:
    """Represents a single message inside a session's conversation context."""
    message_id: str
    session_id: str
    turn_id: int
    role: MessageRole
    content: str
    status: MessageStatus
    created_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "session_id": self.session_id,
            "turn_id": self.turn_id,
            "role": self.role.value if isinstance(self.role, MessageRole) else str(self.role),
            "content": self.content,
            "status": self.status.value if isinstance(self.status, MessageStatus) else str(self.status),
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


@dataclass
class StoreSessionContext:
    """Session-level conversation context bound to a single store (tenant)."""
    session_id: str
    store_id: UUID
    store_slug: str
    current_turn_id: int = 0
    messages: List[ConversationMessage] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)
    max_turns: int = 6  # Sliding window of last completed turns
    customer_name: Optional[str] = None
    # Phase R-3: Shopping context — tracks customer's active requirements
    shopping_requirements: Optional[Any] = None  # ShoppingRequirements from shopping_context.py

    def touch(self):
        self.last_activity = time.time()


class ConversationContextService:
    """
    Session context & conversation state manager for the AI Voice Salesman.
    Enforces multi-tenant store isolation, turn sequencing, interruption tracking,
    and LLM context window budgeting without cross-worker or database bloat.
    """

    def __init__(self):
        self._contexts: Dict[str, StoreSessionContext] = {}
        self._lock: Optional[asyncio.Lock] = None

    @property
    def lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def _validate_tenant(self, context: StoreSessionContext, store_slug: Optional[str] = None):
        """Strict multi-tenant isolation guard."""
        if store_slug is not None:
            clean_expected = context.store_slug.strip().lower()
            clean_given = store_slug.strip().lower()
            if clean_expected != clean_given:
                raise PermissionError(
                    f"Cross-tenant access violation: session '{context.session_id}' belongs to store "
                    f"'{context.store_slug}', but access was requested for store '{store_slug}'."
                )

    def create_or_get_context(
        self,
        session_id: str,
        store_id: UUID,
        store_slug: str,
    ) -> StoreSessionContext:
        """Initializes or retrieves an isolated conversation context for a voice session."""
        clean_slug = store_slug.strip().lower()
        if session_id in self._contexts:
            ctx = self._contexts[session_id]
            self._validate_tenant(ctx, clean_slug)
            ctx.touch()
            return ctx

        ctx = StoreSessionContext(
            session_id=session_id,
            store_id=store_id,
            store_slug=clean_slug,
        )
        self._contexts[session_id] = ctx
        logger.info(f"[ConversationContext] Created new context for session {session_id} on store '{clean_slug}'")
        return ctx

    def get_context(
        self,
        session_id: str,
        store_slug: Optional[str] = None,
    ) -> Optional[StoreSessionContext]:
        """Retrieves active conversation context with tenant verification."""
        ctx = self._contexts.get(session_id)
        if not ctx:
            return None
        self._validate_tenant(ctx, store_slug)
        ctx.touch()
        return ctx

    def add_user_message(
        self,
        session_id: str,
        content: str,
        turn_id: Optional[int] = None,
        store_slug: Optional[str] = None,
    ) -> ConversationMessage:
        """
        Appends a finalized user speech turn to the session context.
        Deduplicates rapid identical transcripts and guards against out-of-order events.
        """
        clean_content = content.strip()
        if not clean_content:
            raise ValueError("User message content cannot be empty or whitespace.")

        ctx = self.get_context(session_id, store_slug)
        if not ctx:
            raise KeyError(f"Session context '{session_id}' does not exist.")

        # Deduplication Guard: Check if the last message was an identical user turn within 2.5s
        if ctx.messages:
            last_msg = ctx.messages[-1]
            if (
                last_msg.role == MessageRole.USER
                and last_msg.content == clean_content
                and (time.time() - last_msg.created_at) < 2.5
            ):
                logger.info(f"[ConversationContext] Deduplicated identical user message in session {session_id}")
                return last_msg

        # Turn sequence increment
        if turn_id is not None:
            # Out-of-order guard
            if turn_id < ctx.current_turn_id:
                logger.warning(
                    f"[ConversationContext] Stale out-of-order turn {turn_id} received (current: {ctx.current_turn_id})"
                )
            ctx.current_turn_id = max(ctx.current_turn_id, turn_id)
        else:
            ctx.current_turn_id += 1

        assigned_turn = ctx.current_turn_id
        msg_id = f"msg-user-{uuid.uuid4().hex[:8]}"

        msg = ConversationMessage(
            message_id=msg_id,
            session_id=session_id,
            turn_id=assigned_turn,
            role=MessageRole.USER,
            content=clean_content,
            status=MessageStatus.COMPLETED,
        )
        ctx.messages.append(msg)

        # Name Extraction: Learn customer's name when they state it
        if not ctx.customer_name:
            extracted_name = extract_customer_name(clean_content, ctx.messages[:-1])
            if extracted_name:
                ctx.customer_name = extracted_name
                logger.info(f"[ConversationContext] Recognized customer name '{extracted_name}' for session {session_id}")

        ctx.touch()
        return msg

    def start_assistant_message(
        self,
        session_id: str,
        turn_id: Optional[int] = None,
        store_slug: Optional[str] = None,
    ) -> ConversationMessage:
        """Creates an in-flight assistant response turn in 'processing' status."""
        ctx = self.get_context(session_id, store_slug)
        if not ctx:
            raise KeyError(f"Session context '{session_id}' does not exist.")

        assigned_turn = turn_id if turn_id is not None else ctx.current_turn_id
        msg_id = f"msg-asst-{uuid.uuid4().hex[:8]}"

        msg = ConversationMessage(
            message_id=msg_id,
            session_id=session_id,
            turn_id=assigned_turn,
            role=MessageRole.ASSISTANT,
            content="",
            status=MessageStatus.PROCESSING,
        )
        ctx.messages.append(msg)
        ctx.touch()
        return msg

    def complete_assistant_message(
        self,
        session_id: str,
        message_id: str,
        content: str,
        store_slug: Optional[str] = None,
    ) -> Optional[ConversationMessage]:
        """
        Marks an assistant response turn as completed.
        Guards against late responses from older turns overwriting newer turns.
        """
        clean_content = content.strip()
        ctx = self.get_context(session_id, store_slug)
        if not ctx:
            return None

        # Find the target message
        target_msg = next((m for m in ctx.messages if m.message_id == message_id), None)
        if not target_msg:
            # Fallback to the latest processing assistant message
            for m in reversed(ctx.messages):
                if m.role == MessageRole.ASSISTANT and m.status == MessageStatus.PROCESSING:
                    target_msg = m
                    break

        if not target_msg:
            logger.warning(f"[ConversationContext] Message {message_id} not found to complete")
            return None

        # Late response guard: Check if a newer turn has already completed
        newer_turns = [
            m for m in ctx.messages
            if m.turn_id > target_msg.turn_id and m.status == MessageStatus.COMPLETED
        ]
        if newer_turns:
            logger.warning(
                f"[ConversationContext] Rejected late completion for turn {target_msg.turn_id}; "
                f"newer turn {newer_turns[0].turn_id} is already completed."
            )
            target_msg.status = MessageStatus.FAILED
            target_msg.metadata["late_rejected"] = True
            return target_msg

        target_msg.content = clean_content
        target_msg.status = MessageStatus.COMPLETED
        ctx.touch()
        return target_msg

    def interrupt_assistant_message(
        self,
        session_id: str,
        message_id: Optional[str] = None,
        partial_content: Optional[str] = None,
        store_slug: Optional[str] = None,
    ) -> Optional[ConversationMessage]:
        """
        Marks an in-flight or current assistant response as interrupted by customer barge-in.
        Preserves whatever partial text was spoken before the interruption.
        """
        ctx = self.get_context(session_id, store_slug)
        if not ctx:
            return None

        target_msg = None
        if message_id:
            target_msg = next((m for m in ctx.messages if m.message_id == message_id), None)
        else:
            # Target the most recent assistant message (either PROCESSING or latest COMPLETED)
            for m in reversed(ctx.messages):
                if m.role == MessageRole.ASSISTANT:
                    target_msg = m
                    break

        if not target_msg:
            return None

        target_msg.status = MessageStatus.INTERRUPTED
        if partial_content is not None:
            target_msg.content = partial_content.strip()
        target_msg.metadata["interrupted_at"] = time.time()
        ctx.touch()
        logger.info(f"[ConversationContext] Marked assistant message {target_msg.message_id} as INTERRUPTED")
        return target_msg

    def fail_assistant_message(
        self,
        session_id: str,
        message_id: Optional[str] = None,
        error_detail: Optional[str] = None,
        store_slug: Optional[str] = None,
    ) -> Optional[ConversationMessage]:
        """Marks an assistant response as failed."""
        ctx = self.get_context(session_id, store_slug)
        if not ctx:
            return None

        target_msg = None
        if message_id:
            target_msg = next((m for m in ctx.messages if m.message_id == message_id), None)
        else:
            for m in reversed(ctx.messages):
                if m.role == MessageRole.ASSISTANT and m.status == MessageStatus.PROCESSING:
                    target_msg = m
                    break

        if target_msg:
            target_msg.status = MessageStatus.FAILED
            if error_detail:
                target_msg.metadata["error"] = error_detail
            ctx.touch()
        return target_msg

    def get_llm_history(
        self,
        session_id: str,
        max_turns: int = 6,
        store_slug: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """
        Constructs bounded sliding-window conversation history for Groq LLM inference.
        - Excludes failed messages.
        - Indicates interruptions so the LLM understands the customer interrupted.
        - Respects token limits by capping to recent `max_turns`.
        """
        ctx = self.get_context(session_id, store_slug)
        if not ctx:
            return []

        # Filter valid messages
        valid_messages: List[ConversationMessage] = []
        for msg in ctx.messages:
            if msg.status == MessageStatus.FAILED or not msg.content:
                continue
            valid_messages.append(msg)

        # Slice the last `max_turns` messages
        selected = valid_messages[-max_turns:] if len(valid_messages) > max_turns else valid_messages

        history: List[Dict[str, str]] = []
        for m in selected:
            content = m.content
            if m.status == MessageStatus.INTERRUPTED:
                content = f"{content} [Customer interrupted speech]"

            history.append({
                "role": m.role.value if isinstance(m.role, MessageRole) else str(m.role),
                "content": content,
            })

        return history

    def get_conversation_turns(
        self,
        session_id: str,
        store_slug: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Returns detailed telemetry of all conversation turns for WebSocket or audit sync."""
        ctx = self.get_context(session_id, store_slug)
        if not ctx:
            return []
        return [m.to_dict() for m in ctx.messages]

    def clear_context(self, session_id: str) -> bool:
        """Removes the conversation context when a voice session cleanly terminates."""
        if session_id in self._contexts:
            del self._contexts[session_id]
            logger.info(f"[ConversationContext] Cleaned up context for session {session_id}")
            return True
        return False

    def cleanup_expired_sessions(self, max_age_seconds: int = 600) -> int:
        """Purges stale sessions exceeding max idle timeout."""
        now = time.time()
        to_purge = [
            sid for sid, ctx in self._contexts.items()
            if (now - ctx.last_activity) > max_age_seconds
        ]
        for sid in to_purge:
            del self._contexts[sid]
        if to_purge:
            logger.info(f"[ConversationContext] Purged {len(to_purge)} expired conversation contexts")
        return len(to_purge)


# Global singleton instance
conversation_context_service = ConversationContextService()

