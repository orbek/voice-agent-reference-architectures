"""Deterministic, extractive call summary (no LLM needed offline).

In production this is an LLM summarization step; the deterministic version keeps the
post-call pipeline runnable and testable. It summarizes from tool codes/intents, never
from raw card/PII content.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .handler import CallCompleted


def summarize(call: "CallCompleted") -> str:
    intents = [t.get("intent") for t in call.turns if t.get("speaker") == "caller" and t.get("intent")]
    codes = [t.get("code") for t in call.turns if t.get("code")]
    parts: list[str] = []
    if "card_read_refused" in codes:
        parts.append("caller read a card number aloud; agent refused and redirected to secure capture")
    if "payment_approved" in codes:
        parts.append("a purchase was completed via descoped capture")
    if "payment_declined" in codes:
        parts.append("a payment attempt was declined")
    if any(c and c.startswith("transfer_denied") for c in codes):
        parts.append("a ticket transfer was denied (ownership not verified)")
    if "transfer_completed" in codes:
        parts.append("a ticket transfer was completed after ownership verification")
    if "sub_cancelled" in codes:
        parts.append("a subscription was cancelled")
    if "wallet_reissued" in codes:
        parts.append("a wallet pass was re-issued")
    if call.escalated:
        parts.append("the call was escalated to a human")
    intent_set = ", ".join(sorted({i for i in intents if i})) or "general inquiry"
    summary = f"Call {call.call_id}: intents [{intent_set}]."
    if parts:
        summary += " Outcome: " + "; ".join(parts) + "."
    return summary
