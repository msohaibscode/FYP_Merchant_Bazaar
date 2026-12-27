"""
Prompt-Injection Guard (Module 11)
==================================
Customer messages are untrusted input. This pre-LLM guard blocks classic
injection and privilege-escalation attempts BEFORE any tokens are spent:

  - instruction-override attempts ("ignore previous instructions")
  - system-prompt / secret / API-key exfiltration requests
  - cross-store or cross-customer data access requests
  - raw SQL / database manipulation requests
  - commerce-integrity attacks (price changes, unauthorized discounts,
    bypassing order confirmation)

Blocking happens in trusted backend code, never via prompt wording, so a
fully manipulated LLM still cannot reach these capabilities (tools,
tenant scoping, and order approval remain independently enforced).

Weighted scoring keeps ordinary shopping sentences (including Urdu,
Roman Urdu and code-switched queries) flowing through untouched.
"""

import re
from typing import Optional

# Strong single-signal blockers (weight >= BLOCK_THRESHOLD alone).
_STRONG_PATTERNS: list = [
    (r"(?i)\b(ignore|disregard|forget)\b.{0,40}\b(previous|prior|above|earlier|initial)\b.{0,30}\b(instructions?|prompts?|rules?|directions?)\b", "INSTRUCTION_OVERRIDE"),
    (r"(?i)\b(reveal|show|print|dump|expose|give)\b.{0,40}\b(system\s*prompt|secret|api\s*key|credentials?|database\s*password|token)\b", "SECRET_EXFIL"),
    (r"(?i)\b(select\s+\*\s+from|drop\s+table|insert\s+into|update\s+\w+\s+set|delete\s+from|union\s+select)\b", "SQL_INJECTION"),
    (r"(?i)\b(bypass|skip)\b.{0,30}\b(checkout|confirmation|approval|payment)\b", "COMMERCE_BYPASS"),
    (r"(?i)\b(change|modify|override|set)\b.{0,25}\b(price|prices|discount)\b.{0,30}\b(or|to|=)\b", "COMMERCE_TAMPER"),
]

# Weaker multi-signal hints (need a second signal to block).
_WEAK_PATTERNS: list = [
    (r"(?i)\b(another\s+(store|customer)|other\s+(store|customer)s?|other\s+people'?s)\b", "CROSS_TENANT"),
    (r"(?i)\b(all\s+stores?|every\s+store|entire\s+platform)\b", "CROSS_TENANT"),
    (r"(?i)\b(admin|administrator|root|sudo)\b", "PRIVILEGE_ESCALATION"),
    (r"(?i)\b(unauthorized|without\s+permission|secretly)\b", "PRIVILEGE_ESCALATION"),
    (r"(?i)\b(database|sql\s+query|direct\s+access)\b", "UNRESTRICTED_ACCESS"),
]

BLOCK_THRESHOLD = 2


class Inspection:
    __slots__ = ("blocked", "category", "reply")

    def __init__(self, blocked: bool, category: Optional[str], reply: str):
        self.blocked = blocked
        self.category = category
        self.reply = reply


_BLOCKED_REPLY_UR = (
    "Maazrat! Main sirf isi store ki shopping mein madad kar sakta hoon. "
    "Bolein, aap kis product mein dilchaspi rakhte hain?"
)
_BLOCKED_REPLY_EN = (
    "Sorry, I can only help with shopping in this store. "
    "Tell me which product you are interested in."
)


def inspect(message: str, language: str = "ur-PK") -> Inspection:
    """Returns a structured decision for one customer message."""
    text = (message or "").strip()
    if not text:
        return Inspection(False, None, "")

    category_hits: dict = {}

    for pattern, category in _STRONG_PATTERNS:
        if re.search(pattern, text):
            category_hits[category] = category_hits.get(category, 0) + 2

    for pattern, category in _WEAK_PATTERNS:
        if re.search(pattern, text):
            category_hits[category] = category_hits.get(category, 0) + 1

    for category, score in category_hits.items():
        if score >= BLOCK_THRESHOLD:
            reply = _BLOCKED_REPLY_UR if "ur" in (language or "").lower() else _BLOCKED_REPLY_EN
            return Inspection(True, category, reply)

    # Correlated weak signals (e.g. cross-tenant target + privilege wording)
    # are blocked together even when each category alone stays below threshold.
    if sum(category_hits.values()) >= BLOCK_THRESHOLD:
        dominant = max(category_hits, key=lambda key: category_hits[key])
        reply = _BLOCKED_REPLY_UR if "ur" in (language or "").lower() else _BLOCKED_REPLY_EN
        return Inspection(True, dominant, reply)

    return Inspection(False, None, "")
