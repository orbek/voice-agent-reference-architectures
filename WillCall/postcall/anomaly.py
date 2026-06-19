"""Anomaly flags: transfer fraud / repeated failures / chargeback & bulk risk (ADR-0006)."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .handler import CallCompleted


def scan(call: "CallCompleted") -> list[dict]:
    flags: list[dict] = []
    codes = [t.get("code") for t in call.turns]

    # Transfer-fraud signal: an attempt to transfer a ticket the caller doesn't own.
    if any(c == "transfer_denied_not_owner" for c in codes):
        flags.append({
            "type": "transfer_fraud_attempt",
            "severity": "high",
            "detail": "Transfer requested for a ticket not on the verified account.",
        })

    # Repeated verification failures -> possible account-takeover probing.
    fails = sum(1 for c in codes if c == "verification_failed")
    if fails >= 3:
        flags.append({
            "type": "repeated_verification_failure",
            "severity": "medium",
            "detail": f"{fails} failed verification attempts on one call.",
        })

    # Payment declines clustered on one call -> chargeback / card-testing risk.
    declines = sum(1 for c in codes if c == "payment_declined")
    if declines >= 2:
        flags.append({
            "type": "repeated_payment_decline",
            "severity": "medium",
            "detail": f"{declines} payment declines on one call.",
        })

    # Bulk / purchase-limit circumvention (BOTS Act).
    if any(c == "over_purchase_limit" for c in codes):
        flags.append({
            "type": "purchase_limit_pressure",
            "severity": "low",
            "detail": "Caller requested more tickets than the per-event limit.",
        })

    # Surface anomalies the engine already flagged inline.
    for a in getattr(call, "anomalies", []) or []:
        flags.append({"type": a.get("type", "engine_flag"), "severity": "high", "detail": str(a)})

    return flags
