"""Redact PHI from a transcript BEFORE it is stored (AGENT_POLICY §8, COMPLIANCE §10).

Reuses the same `Redactor` as the live telemetry path (build-spec §2: redaction exists in
both the live and post-call paths). Transcripts are masked to typed placeholders before
persistence under the retention policy; raw transcripts are never stored.
"""

from __future__ import annotations

from typing import Any


def _get_redactor(redactor=None, fhir=None):
    if redactor is not None:
        return redactor
    from patientline.redaction import build_dataset_redactor
    return build_dataset_redactor(fhir)


def redact_transcript(transcript: list[dict], redactor=None, fhir=None) -> list[dict]:
    r = _get_redactor(redactor, fhir)
    out = []
    for turn in transcript:
        out.append({
            "role": turn.get("role"),
            "action": turn.get("action"),
            "text": r.redact(turn.get("text", "")),
        })
    return out


def redact_text(text: str | None, redactor=None, fhir=None) -> str:
    return _get_redactor(redactor, fhir).redact(text)


def assert_no_phi(transcript: list[dict], redactor=None, fhir=None) -> dict[str, Any]:
    """Verify a (redacted) transcript carries no detectable PHI. Returns a report."""
    r = _get_redactor(redactor, fhir)
    leaks = []
    for i, turn in enumerate(transcript):
        spans = r.tag_spans(turn.get("text", ""))
        if spans:
            leaks.append({"turn": i, "categories": sorted({s["category"] for s in spans})})
    return {"clean": not leaks, "leaks": leaks}
