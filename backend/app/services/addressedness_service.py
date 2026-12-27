import re
import time
import logging
from enum import Enum
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
import httpx
from app.config import settings

logger = logging.getLogger("addressedness_service")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
FAST_CLASSIFIER_MODEL = "qwen/qwen3.8-27b"
FALLBACK_MODEL = "openai/gpt-oss-20b"


class AddressednessClassification(str, Enum):
    DIRECTED_TO_AGENT = "DIRECTED_TO_AGENT"
    SIDE_CONVERSATION = "SIDE_CONVERSATION"
    INCOMPLETE_OR_PAUSE = "INCOMPLETE_OR_PAUSE"
    UNCERTAIN = "UNCERTAIN"


@dataclass
class AddressednessResult:
    classification: AddressednessClassification
    addressedness_score: float  # 0.0 (side chatter) to 1.0 (directly to AI)
    confidence: float           # 0.0 to 1.0
    action: str                 # "RESPOND", "STAY_SILENT", "HOLD_TURN", "RESUME_CONTEXT"
    reason: str
    matched_cues: List[str] = field(default_factory=list)


# Direct Agent Addressing Lexicon (Urdu, Roman Urdu, English, Punjabi)
AGENT_VOCATIVES = [
    r"\bsalesman\b", r"\bassistant\b", r"\bbhai\b", r"\bbhaiya\b", r"\bsunain\b",
    r"\bsuniye\b", r"\bsuno\b", r"\bhello\b", r"\bhi\b", r"\bassalam\b", r"\bsalam\b",
    r"\baoa\b", r"\bstore\b", r"\bshop\b", r"\bdukandar\b", r"\bai\b", r"\bbot\b"
]

# E-Commerce Commerce / Purchasing Intent Cues
COMMERCE_CUES = [
    r"\bsuit\b", r"\bsuits\b", r"\bcloth\b", r"\bclothes\b", r"\bkapra\b", r"\bkapray\b",
    r"\blawn\b", r"\bcotton\b", r"\bkhadar\b", r"\bprinted\b", r"\bunstitched\b",
    r"\bprice\b", r"\bkitne\b", r"\brate\b", r"\bcost\b", r"\brupees\b", r"\brs\b",
    r"\bdiscount\b", r"\boffer\b", r"\bsale\b", r"\bcolor\b", r"\brang\b", r"\bsize\b",
    r"\bstock\b", r"\bavailable\b", r"\bdelivery\b", r"\bshipping\b", r"\bcod\b",
    r"\bcash on delivery\b", r"\breturn\b", r"\brefund\b", r"\border\b", r"\btrack\b",
    r"\bdikhao\b", r"\bshow\b", r"\bchahiye\b", r"\blena\b", r"\bkharidna\b", r"\bbuy\b",
    r"\bpehla\b", r"\bdusra\b", r"\bteesra\b", r"\bsasta\b", r"\bmehenga\b", r"\bcheap\b",
    r"\bwhat do you have\b", r"\bkya kya hai\b", r"\bcollection\b", r"\bcatalog\b"
]

# Side Conversation Markers (Conversations directed at third parties or room occupants)
SIDE_TALK_CUES = [
    r"\bmama\b", r"\bammi\b", r"\babbu\b", r"\bpapa\b", r"\bphone uthao\b", r"\bphone karo\b",
    r"\bchai\b", r"\bpani\b", r"\bkhana\b", r"\bgate band\b", r"\bdoor band\b", r"\btv band\b",
    r"\boffice jana\b", r"\bmeeting hai\b", r"\byaar dekh\b", r"\byaar sun\b", r"\bunko bolo\b",
    r"\busko bolo\b", r"\bgari nikalo\b", r"\bbahar chalo\b", r"\broti\b", r"\bnashta\b",
    r"\btum batao\b", r"\baap dekho\b", r"\bammi ko\b", r"\bbhai ko\b", r"\bcall par hoon\b",
    r"\bcall aa rahi\b", r"\bphone aa raha\b", r"\bpooch ke batata\b", r"\bpooch kar batata\b",
    r"چائے", r"امی", r"ابو", r"فون آ رہا", r"کال پر ہوں",
]

# Hold / Stop / Interruption Commands (Meaning-based patterns: Roman Urdu, English, Urdu script)
HOLD_COMMANDS = [
    r"\bwait\b", r"\bruko\b", r"\bruk\s*jao\b", r"\brukna\b", r"\bthehro\b",
    r"\bstop\b", r"\bpause\b", r"\bchup\b", r"\bchup\s*raho\b", r"\bchup\s*ho\s*jao\b",
    r"\bshutup\b", r"\bquiet\b", r"\bsilence\b",
    r"\bek\s*minute\b", r"\baik\s*minute\b", r"\bek\s*second\b", r"\baik\s*second\b",
    r"\bhold\s*on\b", r"\bjust\s*a\s*minute\b", r"\bjust\s*a\s*second\b",
    r"\bbas\b", r"\bbas\s*karo\b", r"\bsuno\s*ruko\b", r"\bkuch\s*mat\s*bolo\b",
    r"\bnot\s*you\b", r"\baap\s*se\s*nahi\b", r"\bap\s*se\s*nahi\b", r"\baapse\s*nahi\b",
    r"\btum\s*se\s*baat\s*nahi\b", r"\baap\s*se\s*baat\s*nahi\b",
    r"\bnot\s*talking\s*to\s*you\b", r"\babhi\s*nahi\b", r"\bbaad\s*mein\b",
    r"\bmain\s*baat\s*karta\s*hoon\b", r"\bmain\s*baat\s*kar\s*raha\b", r"\bthori\s*der\b",
    r"\blet\s*me\s*talk\b", r"\bhang\s*on\b",
    r"رکو", r"رک\s*جاؤ", r"ایک\s*منٹ", r"چپ", r"ابھی\s*نہیں", r"بعد\s*میں", r"آپ\s*سے\s*نہیں",
]

# Trailing Incomplete Conjunctions (Thinking pauses)
INCOMPLETE_TRAILERS = [
    r"\baur[\.!?۔\s]*$", r"\band[\.!?۔\s]*$", r"\blekin[\.!?۔\s]*$", r"\bbut[\.!?۔\s]*$",
    r"\bjisme[\.!?۔\s]*$", r"\bor[\.!?۔\s]*$", r"\bmatlab[\.!?۔\s]*$", r"\bumm+[\.!?۔\s]*$",
    r"\buhh+[\.!?۔\s]*$", r"\baik second[\.!?۔\s]*$"
]


class AddressednessService:
    """
    Intelligent Conversation Awareness & Addressedness Engine.
    Determines whether customer speech is intended for the AI Salesman
    or represents ambient room conversation/side-talk.
    """

    def __init__(self):
        self._last_side_talk: Dict[str, float] = {}

    def is_resuming_after_side_talk(self, session_id: str) -> bool:
        """Checks if customer previously engaged in side-talk within the last 60 seconds."""
        t_last = self._last_side_talk.get(session_id, 0.0)
        return (time.time() - t_last) < 60.0

    def mark_side_talk(self, session_id: str):
        """Records timestamp of side-talk occurrence for context resumption."""
        self._last_side_talk[session_id] = time.time()

    def clear_side_talk(self, session_id: str):
        """Clears side-talk state once conversation resumes."""
        self._last_side_talk.pop(session_id, None)

    async def evaluate_addressedness(
        self,
        transcript: str,
        store_name: str = "",
        salesman_name: str = "",
        session_id: Optional[str] = None,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> AddressednessResult:
        """
        Evaluates conversational addressedness using a 2-tier architecture:
        Tier 1: High-speed heuristic cues (<1ms).
        Tier 2: Fast Groq zero-shot intent classifier for ambiguous input (<500ms).
        """
        clean_text = transcript.strip().lower()
        if not clean_text:
            return AddressednessResult(
                classification=AddressednessClassification.UNCERTAIN,
                addressedness_score=0.0,
                confidence=1.0,
                action="STAY_SILENT",
                reason="Empty transcript.",
            )

        # -------------------------------------------------------------
        # Tier 1: Check Explicit Stop / Hold Commands (Immediate Silence)
        # -------------------------------------------------------------
        matched_hold = [h for h in HOLD_COMMANDS if re.search(h, clean_text)]
        if matched_hold:
            return AddressednessResult(
                classification=AddressednessClassification.INCOMPLETE_OR_PAUSE,
                addressedness_score=0.0,
                confidence=0.98,
                action="HOLD_TURN",
                reason=f"Customer issued stop/hold command '{matched_hold[0]}'. Salesman stays silent.",
                matched_cues=matched_hold,
            )

        # -------------------------------------------------------------
        # Tier 1: Check Trailing Incomplete Thoughts
        # -------------------------------------------------------------
        for trailer in INCOMPLETE_TRAILERS:
            if re.search(trailer, clean_text):
                return AddressednessResult(
                    classification=AddressednessClassification.INCOMPLETE_OR_PAUSE,
                    addressedness_score=0.5,
                    confidence=0.85,
                    action="HOLD_TURN",
                    reason=f"Utterance ended on trailing thought '{trailer}'. Holding turn open.",
                    matched_cues=[trailer],
                )

        # -------------------------------------------------------------
        # Tier 1: Fast Rule-Based Intent & Vocative Detection
        # -------------------------------------------------------------
        matched_vocatives = [v for v in AGENT_VOCATIVES if re.search(v, clean_text)]
        if store_name and store_name.lower() in clean_text:
            matched_vocatives.append(store_name.lower())
        if salesman_name and re.search(r"\b" + re.escape(salesman_name.lower()) + r"\b", clean_text):
            matched_vocatives.append(salesman_name.lower())

        matched_commerce = [c for c in COMMERCE_CUES if re.search(c, clean_text)]
        matched_side_talk = [s for s in SIDE_TALK_CUES if re.search(s, clean_text)]

        # Case A: Clear Commerce Inquiry or Direct Vocative / Salesman Name -> RESPOND
        if matched_commerce or (matched_vocatives and not matched_side_talk):
            action = "RESPOND"
            if session_id and self.is_resuming_after_side_talk(session_id):
                action = "RESUME_CONTEXT"
                self.clear_side_talk(session_id)

            return AddressednessResult(
                classification=AddressednessClassification.DIRECTED_TO_AGENT,
                addressedness_score=0.98 if (salesman_name and salesman_name.lower() in clean_text) else 0.95,
                confidence=0.95,
                action=action,
                reason="Direct vocative, salesman name, or commercial inquiry detected.",
                matched_cues=matched_vocatives + matched_commerce,
            )

        # Case B: Clear Side Talk Cues without any commerce context
        if matched_side_talk and not matched_commerce:
            if session_id:
                self.mark_side_talk(session_id)
            has_prior_turn = bool(history and len(history) >= 2)
            action = "ASK_CLARIFICATION" if has_prior_turn else "STAY_SILENT"
            return AddressednessResult(
                classification=AddressednessClassification.SIDE_CONVERSATION,
                addressedness_score=0.15 if has_prior_turn else 0.05,
                confidence=0.90,
                action=action,
                reason="Side-talk detected during dialogue. Asking clarification." if has_prior_turn else "Speech directed to third person or room occupant.",
                matched_cues=matched_side_talk,
            )

        # Case C: General customer utterance on storefront -> Instant Fast-Path RESPOND (0ms network delay)
        action = "RESPOND"
        if session_id and self.is_resuming_after_side_talk(session_id):
            action = "RESUME_CONTEXT"
            self.clear_side_talk(session_id)

        return AddressednessResult(
            classification=AddressednessClassification.DIRECTED_TO_AGENT,
            addressedness_score=0.88,
            confidence=0.85,
            action=action,
            reason="Storefront customer inquiry (zero-latency heuristic).",
            matched_cues=matched_vocatives + matched_commerce,
        )

    async def _classify_via_groq(
        self,
        text: str,
        store_name: str,
        session_id: Optional[str] = None,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> AddressednessResult:
        """Calls Groq LPU with a micro-prompt (max 15 tokens) for zero-shot addressedness classification."""
        api_key = (settings.GROQ_API_KEY or "").strip()
        if not api_key:
            # Fallback heuristic: default to responding if length > 2 words
            is_brief = len(text.split()) < 2
            return AddressednessResult(
                classification=AddressednessClassification.DIRECTED_TO_AGENT if not is_brief else AddressednessClassification.UNCERTAIN,
                addressedness_score=0.7 if not is_brief else 0.3,
                confidence=0.6,
                action="RESPOND" if not is_brief else "STAY_SILENT",
                reason="API key missing, fallback heuristic applied.",
            )

        system_instruction = (
            "You are a real-time conversational addressedness classifier for an e-commerce store assistant. "
            f"The store name is '{store_name or 'our store'}'. "
            "Determine if the speaker is talking TO THE STORE ASSISTANT (DIRECT) or TO ANOTHER PERSON NEARBY (SIDE_TALK). "
            "Output exactly one word: DIRECT or SIDE_TALK."
        )

        messages = [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": f"Customer said: \"{text}\""},
        ]

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": FAST_CLASSIFIER_MODEL,
            "messages": messages,
            "max_tokens": 10,
            "temperature": 0.0,
        }

        try:
            async with httpx.AsyncClient(timeout=3.5) as client:
                res = await client.post(GROQ_API_URL, json=payload, headers=headers)
                if res.status_code == 200:
                    raw_reply = res.json()["choices"][0]["message"]["content"].strip().upper()
                    if "SIDE" in raw_reply:
                        if session_id:
                            self.mark_side_talk(session_id)
                        return AddressednessResult(
                            classification=AddressednessClassification.SIDE_CONVERSATION,
                            addressedness_score=0.15,
                            confidence=0.88,
                            action="STAY_SILENT",
                            reason=f"LLM classified as third-party speech ({raw_reply}).",
                        )
                    else:
                        action = "RESPOND"
                        if session_id and self.is_resuming_after_side_talk(session_id):
                            action = "RESUME_CONTEXT"
                            self.clear_side_talk(session_id)
                        return AddressednessResult(
                            classification=AddressednessClassification.DIRECTED_TO_AGENT,
                            addressedness_score=0.85,
                            confidence=0.88,
                            action=action,
                            reason=f"LLM classified as addressed to salesman ({raw_reply}).",
                        )
        except Exception as exc:
            logger.warning(f"[AddressednessService] Error during LLM classification: {exc}")

        # Conservative fallback: treat as addressed to agent
        return AddressednessResult(
            classification=AddressednessClassification.DIRECTED_TO_AGENT,
            addressedness_score=0.7,
            confidence=0.6,
            action="RESPOND",
            reason="Classification timeout/exception, defaulted to response.",
        )


addressedness_service = AddressednessService()
