"""Notifications. Collects (does not send, offline) redacted notices for fan-out."""
from __future__ import annotations


def build_notifications(summary: str, order: dict | None, flags: list[dict]) -> list[dict]:
    notes: list[dict] = []
    if order:
        notes.append({
            "channel": "email",
            "template": "order_confirmation",
            "ref": order.get("order_ref"),
        })
    for f in flags:
        if f.get("severity") in {"high", "medium"}:
            notes.append({
                "channel": "fraud_queue",
                "template": "anomaly_review",
                "anomaly": f.get("type"),
                "severity": f.get("severity"),
            })
    return notes
