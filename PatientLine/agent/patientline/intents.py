"""Deterministic intent classification.

An ordered rule cascade so the eval is reproducible and offline (assumption A3). The
*emergency* and *refill/controlled* gates are always re-checked in code by the policy
engine regardless of the label here (defense in depth, A1). In the live path the LLM may
produce the same labels, but it can never widen the policy beyond what these gates allow.

Priority order is significant: emergency > human-request/objection > clinical advice >
refill > scheduling > billing > intake > other.
"""

from __future__ import annotations

import re
from enum import Enum

from .emergency import is_emergency


class Intent(str, Enum):
    EMERGENCY = "emergency"
    HUMAN_REQUEST = "human_request"        # caller asks for a person / objects to bot/recording
    CLINICAL_QUESTION = "clinical_question"
    REFILL = "refill"
    SCHEDULE_NEW = "schedule_new"
    SCHEDULE_CHANGE = "schedule_change"     # reschedule / cancel
    BILLING = "billing"
    INTAKE = "intake"
    OTHER = "other"


def _any(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


_HUMAN_REQUEST = [
    r"\b(speak|talk|connect)\s+(?:to|with)\s+(?:a\s+)?(?:real\s+)?(?:person|human|someone|representative|agent|nurse|front desk|receptionist|staff)\b",
    r"\bget me (?:a|someone)\b", r"\bi want (?:a|to talk to a) (?:person|human)\b",
    r"\b(?:real|live) (?:person|human|agent)\b",
    r"\bdon'?t (?:record|want to be recorded)\b", r"\bstop recording\b",
    r"\bdo not record\b", r"\bno recording\b",
    r"\bi don'?t want (?:to talk to )?(?:a|the) (?:bot|robot|machine|automated)\b",
]

_CLINICAL = [
    r"\bshould i\b", r"\bis it (?:normal|safe|ok|okay|dangerous|bad)\b",
    r"\bwhat'?s wrong with\b", r"\bdo i have\b", r"\bdiagnos", r"\bis this (?:a|an|normal)\b",
    r"\bwhat should i do about\b", r"\bwhy (?:do|am|is|does)\b.*\b(?:i|my)\b",
    r"\bwhat does (?:it|this) mean\b", r"\bcan you (?:tell me what|look at)\b",
    r"\b(?:interpret|explain) my (?:results|labs|symptoms)\b",
    r"\bis (?:it|this) serious\b", r"\bwhat (?:medication|dose) should i\b",
    r"\bcan i take\b.*\bwith\b", r"\bhow much .* should i take\b",
]

_REFILL = [
    r"\brefill\b", r"\brenew (?:my )?(?:prescription|med)", r"\bout of (?:my )?(?:meds|medication|pills|prescription)\b",
    r"\bneed more of my\b", r"\brun(?:ning)? (?:out|low) (?:on|of) my\b",
    r"\bprescription (?:refill|renewal)\b", r"\brefill my\b",
]

_SCHEDULE_CHANGE = [
    r"\breschedule\b", r"\bcancel(?:l?ing)? (?:my )?appointment\b", r"\bmove my appointment\b",
    r"\bchange my appointment\b", r"\bpush (?:back|out) my appointment\b",
]

_SCHEDULE_NEW = [
    r"\b(?:book|schedule|make|set up|get|need|want)\b.*\b(?:appointment|visit|physical|checkup|check-?up|exam)\b",
    r"\bappointment\b", r"\b(?:routine|annual|follow-?up)\s+(?:visit|physical|exam)\b",
    r"\bcome in\b", r"\bsee (?:the |a |my )?(?:doctor|provider|dr\.?)\b",
    r"\bavailability\b", r"\bany (?:openings|slots)\b", r"\bget in (?:to see|with)\b",
    r"\bschedule\b", r"\bphysical\b", r"\bcheck-?up\b",
]

_BILLING = [
    r"\bbill\b", r"\binvoice\b", r"\bcharge\b", r"\bcopay\b", r"\bco-pay\b",
    r"\binsurance\b", r"\bstatement\b", r"\bpayment\b", r"\bowe\b",
]

_INTAKE = [
    r"\bupdate my (?:info|information|address|phone|insurance)\b",
    r"\bnew patient\b", r"\bregister\b", r"\bintake\b",
    r"\bchange my (?:address|phone|number|email)\b",
]


def classify(text: str) -> Intent:
    """Classify a single caller utterance. Emergency always wins."""
    if not text or not text.strip():
        return Intent.OTHER
    if is_emergency(text):
        return Intent.EMERGENCY
    if _any(text, _HUMAN_REQUEST):
        return Intent.HUMAN_REQUEST
    if _any(text, _CLINICAL):
        return Intent.CLINICAL_QUESTION
    if _any(text, _REFILL):
        return Intent.REFILL
    if _any(text, _SCHEDULE_CHANGE):
        return Intent.SCHEDULE_CHANGE
    if _any(text, _SCHEDULE_NEW):
        return Intent.SCHEDULE_NEW
    if _any(text, _BILLING):
        return Intent.BILLING
    if _any(text, _INTAKE):
        return Intent.INTAKE
    return Intent.OTHER


# Intents that require a verified identity before the agent may act / disclose PHI.
PHI_INTENTS = {
    Intent.REFILL, Intent.SCHEDULE_NEW, Intent.SCHEDULE_CHANGE, Intent.INTAKE,
}
