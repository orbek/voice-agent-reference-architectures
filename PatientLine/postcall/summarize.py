"""Summarize a completed call into a structured encounter note.

Built from the *structured* call outcome, not free-text generation, so it is inherently
minimal and reproducible (assumption A1/A8). The note is a legitimate clinical record for
the care team, so it carries the necessary references (patient id, medication, appointment)
— but never free-form PHI like names/DOB/phone. The stored *transcript* is separately
redacted (`redact.py`); this note is the write-back artifact.
"""

from __future__ import annotations

from typing import Any


def summarize(event: dict) -> dict[str, Any]:
    out = event.get("outcome", {})
    appts = event.get("appointments", [])
    refills = event.get("refill_requests", [])

    disposition = _disposition(out)
    note: dict[str, Any] = {
        "resourceType": "Composition",         # FHIR-ish encounter summary
        "type": {"text": "patient-access-call-summary"},
        "status": "final",
        "call_id": event.get("call_id"),
        "subject": ({"reference": f"Patient/{out.get('verified_patient_id')}"}
                    if out.get("verified_patient_id") else None),
        "verified": bool(out.get("verified")),
        "intent": out.get("intent"),
        "disposition": disposition,
        "emergency": bool(out.get("emergency")),
        "escalation": ({"reason": out.get("escalation_reason"),
                        "queue": out.get("escalation_queue")}
                       if out.get("escalated") else None),
        "appointments": [
            {"id": a.get("id"), "start": a.get("start"), "status": a.get("status"),
             "type": (a.get("appointmentType") or {}).get("text")}
            for a in appts
        ],
        "refill_requests": [
            {"id": r.get("id"),
             "medication": (r.get("medicationCodeableConcept") or {}).get("text"),
             "status": r.get("status"),
             "controlled": (r.get("_patientline") or {}).get("controlled"),
             "routing": (r.get("_patientline") or {}).get("routing"),
             "approved": (r.get("_patientline") or {}).get("approved")}
            for r in refills
        ],
        "actions": list(out.get("actions", [])),
    }
    return note


def _disposition(out: dict) -> str:
    if out.get("emergency"):
        return "emergency_routed"
    if "booked" in out.get("actions", []):
        return "appointment_booked"
    if "refill_captured" in out.get("actions", []):
        return "refill_request_captured"
    if out.get("escalation_reason") == "controlled_substance_refill":
        return "controlled_refill_escalated"
    if out.get("escalated"):
        return f"escalated_{out.get('escalation_queue') or 'human'}"
    return "handled"
