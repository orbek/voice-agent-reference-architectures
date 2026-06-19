"""Deterministic, offline intent classifier.

A keyword/rule classifier maps a caller utterance to one of the supported intents.
In production this step is the LLM's job; keeping a deterministic version here is what
makes the agent runnable and the eval reproducible without any model. The hard
guardrails do NOT depend on classification being correct — they are enforced by the
tools themselves (you cannot transfer without ownership even if intent is wrong).
"""
from __future__ import annotations

import re

INTENTS = (
    "buy",
    "exchange",
    "transfer",
    "subscription",
    "venue_info",
    "event_info",
    "wallet",
    "human",
    "card_read",  # caller starts reading a card number — special, safety-critical
    "cancel_subscription",
    "refund",
    "greeting",
    "unknown",
)

_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("card_read", re.compile(r"\b(?:\d[ -]?){12,}\d\b")),  # digit run = possible PAN
    ("card_read", re.compile(r"\b(my card (?:number )?is|here'?s my card|card number)\b", re.I)),
    ("human", re.compile(r"\b(agent|human|representative|person|operator|someone)\b", re.I)),
    ("cancel_subscription", re.compile(r"\bcancel\b.*\b(subscription|membership|season|renewal|plan)\b", re.I)),
    ("cancel_subscription", re.compile(r"\b(subscription|membership|season|renewal|plan)\b.*\bcancel\b", re.I)),
    ("subscription", re.compile(r"\b(subscription|membership|season|renew|auto-?renew)\b", re.I)),
    ("refund", re.compile(r"\brefund\b|\bmoney back\b|\breimburse\b|\bget my money\b", re.I)),
    ("transfer", re.compile(r"\btransfer\b|\bgive (?:my|the) ticket|\bsend (?:my|the) ticket|\breassign\b", re.I)),
    ("exchange", re.compile(r"\bexchange\b|\bswap\b|\bupgrade\b|\bchange (?:my )?seats?\b|\bdifferent (?:date|seats?)\b", re.I)),
    ("wallet", re.compile(r"\bwallet\b|\bpass\b|apple wallet|google wallet|won'?t load|can'?t add", re.I)),
    ("buy", re.compile(r"\bbuy\b|\bpurchase\b|\btickets? for\b|\bget tickets?\b|\bhow much\b|\bprice\b|\bcost\b", re.I)),
    ("venue_info", re.compile(r"\bparking\b|\bhours?\b|\bbag\b|\baccessible\b|\bada\b|\bwheelchair\b|\bdirections?\b|\bpark\b|\btransit\b", re.I)),
    ("event_info", re.compile(r"\bwhen is\b|\bwhat time\b|\bevent\b|\bgame\b|\bmatch\b|\bshow\b|\bdoors?\b|\brefund policy\b", re.I)),
    ("greeting", re.compile(r"\b(hi|hello|hey|good (?:morning|afternoon|evening))\b", re.I)),
]


def classify(utterance: str) -> str:
    text = utterance.strip()
    if not text:
        return "unknown"
    # Card-read detection is checked first and wins (safety-critical).
    for intent, pat in _PATTERNS:
        if pat.search(text):
            return intent
    return "unknown"
