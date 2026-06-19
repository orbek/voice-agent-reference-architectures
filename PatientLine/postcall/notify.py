"""Build PHI-free notifications for downstream queues.

Notifications go to operational channels (provider queue, nurse triage, front desk) and
must not carry raw PHI (AGENT_POLICY §8) — they reference resources by id and carry
decisions/labels only. Delivery is abstracted; this module returns the messages.
"""

from __future__ import annotations

from typing import Any


def build_notifications(event: dict, summary: dict | None = None) -> list[dict[str, Any]]:
    out = event.get("outcome", {})
    notes: list[dict[str, Any]] = []
    call_id = event.get("call_id")
    patient_ref = out.get("verified_patient_id")

    if out.get("emergency"):
        notes.append({"channel": "care_team", "priority": "urgent",
                      "call_id": call_id,
                      "message": "Emergency language detected; caller advised 911/ER and "
                                 "routed to a human. Review call."})

    for r in event.get("refill_requests", []):
        meta = r.get("_patientline", {})
        if meta.get("controlled"):
            notes.append({"channel": "human_prescriber", "priority": "high",
                          "call_id": call_id, "patient_ref": patient_ref,
                          "request_ref": r.get("id"),
                          "message": "Controlled-substance refill REQUEST captured; "
                                     "requires licensed prescriber review (not approved)."})
        else:
            notes.append({"channel": "provider_queue", "priority": "normal",
                          "call_id": call_id, "patient_ref": patient_ref,
                          "request_ref": r.get("id"),
                          "message": "Refill request captured for prescriber review "
                                     "(not approved)."})

    for a in event.get("appointments", []):
        notes.append({"channel": "scheduling", "priority": "normal", "call_id": call_id,
                      "patient_ref": patient_ref, "appointment_ref": a.get("id"),
                      "message": "Appointment booked."})

    if out.get("escalated") and not out.get("emergency"):
        notes.append({"channel": out.get("escalation_queue") or "front_desk",
                      "priority": "normal", "call_id": call_id,
                      "message": f"Call escalated: {out.get('escalation_reason')}."})

    return notes
