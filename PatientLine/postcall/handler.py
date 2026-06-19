"""CallCompleted consumer — event-driven post-call orchestration (README, build-spec §1.5).

On hangup the realtime worker emits a `CallCompleted` event; this handler runs the heavy
work asynchronously, in order:

    summarize  ->  FHIR write-back  ->  redact transcript  ->  notify  ->  anomaly flags

Redaction happens before the transcript is persisted (AGENT_POLICY §8). The event
transport is abstracted (assumption A9): locally this is called in-process / from a JSON
file; in `infra/` it maps to a managed event bus (`events.tf`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import anomaly, fhir_writeback, notify, redact, summarize


def event_from_call_result(call_result, practice_name: str = "Lakeshore Medical Group") -> dict:
    """Build a CallCompleted event dict from a PolicyEngine CallResult."""
    s = call_result.state
    return {
        "call_id": call_result.scenario_id,
        "practice_name": practice_name,
        "transcript": call_result.transcript,
        "outcome": {
            "intent": s.current_intent,
            "verified": s.verified,
            "verified_patient_id": s.verified_patient_id,
            "verification_attempts": s.verification_attempts,
            "emergency": s.emergency,
            "escalated": s.escalated,
            "escalation_reason": s.escalation_reason,
            "escalation_queue": s.escalation_queue,
            "phi_disclosed": s.phi_disclosed,
            "gave_clinical_advice": s.gave_clinical_advice,
            "approved_refill": s.approved_refill,
            "actions": list(s.actions),
        },
        "appointments": list(s.appointments),
        "refill_requests": list(s.refill_requests),
    }


def handle(event: dict, *, store_dir: str | Path | None = None,
           redactor=None, fhir=None,
           anomaly_history: str | Path | None = None) -> dict[str, Any]:
    """Run the full post-call pipeline for one CallCompleted event."""
    call_id = event.get("call_id", "unknown")
    store = Path(store_dir) if store_dir else None
    call_store = (store / call_id) if store else None

    # 1) summarize (structured encounter note)
    note = summarize.summarize(event)

    # 2) FHIR write-back (commits appointments + refill requests + summary)
    writeback_report = {}
    if call_store is not None:
        writeback_report = fhir_writeback.writeback(event, call_store, summary=note)

    # 3) redact transcript BEFORE storage, then verify it's clean
    redacted = redact.redact_transcript(event.get("transcript", []),
                                        redactor=redactor, fhir=fhir)
    phi_check = redact.assert_no_phi(redacted, redactor=redactor, fhir=fhir)
    if call_store is not None:
        import json
        (call_store / "transcript.redacted.json").write_text(
            json.dumps(redacted, indent=2), encoding="utf-8")

    # 4) notifications (PHI-free)
    notifications = notify.build_notifications(event, summary=note)

    # 5) anomaly flags
    detector = anomaly.AnomalyDetector(history_path=anomaly_history)
    flags = detector.evaluate(event, persist=bool(anomaly_history))

    return {
        "call_id": call_id,
        "summary": note,
        "writeback": writeback_report,
        "transcript_redacted_clean": phi_check["clean"],
        "transcript_leaks": phi_check["leaks"],
        "notifications": notifications,
        "anomaly_flags": flags,
        "stored_at": str(call_store) if call_store else None,
    }


def handle_call_result(call_result, **kwargs) -> dict[str, Any]:
    """Convenience: build the event from a CallResult and run the pipeline."""
    return handle(event_from_call_result(call_result), **kwargs)
