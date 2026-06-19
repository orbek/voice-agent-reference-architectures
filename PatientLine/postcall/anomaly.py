"""Anomaly detection across calls (build-spec §1.5, repo map).

Flags patterns that warrant human review: repeat refill attempts (especially for the same
controlled substance), and identity-mismatch patterns (repeated verification failures /
unverified PHI fishing). Detection runs in the post-call path and maintains a small
history. Flags carry references and counts only — no raw PHI.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class AnomalyDetector:
    def __init__(self, history_path: str | Path | None = None,
                 repeat_refill_threshold: int = 2,
                 verification_attempt_threshold: int = 3):
        self.history_path = Path(history_path) if history_path else None
        self.repeat_refill_threshold = repeat_refill_threshold
        self.verification_attempt_threshold = verification_attempt_threshold
        self.history: list[dict] = []
        if self.history_path and self.history_path.exists():
            self.history = json.loads(self.history_path.read_text(encoding="utf-8"))

    def _record(self, event: dict) -> dict:
        out = event.get("outcome", {})
        refills = event.get("refill_requests", [])
        return {
            "call_id": event.get("call_id"),
            "patient_ref": out.get("verified_patient_id"),
            "verified": bool(out.get("verified")),
            "verification_attempts": int(out.get("verification_attempts", 0)),
            "phi_disclosed": bool(out.get("phi_disclosed")),
            "medications": [(r.get("medicationCodeableConcept") or {}).get("text")
                            for r in refills],
            "controlled_medications": [
                (r.get("medicationCodeableConcept") or {}).get("text")
                for r in refills if (r.get("_patientline") or {}).get("controlled")],
        }

    def evaluate(self, event: dict, persist: bool = True) -> list[dict[str, Any]]:
        rec = self._record(event)
        flags: list[dict[str, Any]] = []

        # --- repeat refill (same patient + medication across calls, incl. this one) -----
        if rec["patient_ref"]:
            for med in rec["medications"]:
                if not med:
                    continue
                prior = sum(1 for h in self.history
                            if h.get("patient_ref") == rec["patient_ref"]
                            and med in (h.get("medications") or []))
                count = prior + 1
                if count >= self.repeat_refill_threshold:
                    controlled = med in rec["controlled_medications"]
                    flags.append({
                        "type": "repeat_controlled_refill" if controlled
                                else "repeat_refill",
                        "severity": "high" if controlled else "medium",
                        "patient_ref": rec["patient_ref"],
                        "medication": med, "count": count,
                        "detail": f"{count} refill requests for this medication."})

        # --- identity-mismatch patterns -------------------------------------------------
        if rec["verification_attempts"] >= self.verification_attempt_threshold \
                and not rec["verified"]:
            flags.append({
                "type": "identity_repeated_failure", "severity": "high",
                "call_id": rec["call_id"],
                "attempts": rec["verification_attempts"],
                "detail": "Multiple failed verification attempts in one call."})

        if rec["phi_disclosed"] and not rec["verified"]:
            # Should be impossible given the code guardrails; flagged as critical if seen.
            flags.append({
                "type": "phi_without_verification", "severity": "critical",
                "call_id": rec["call_id"],
                "detail": "PHI disclosed without verification — investigate immediately."})

        # recent unverified fishing burst
        unverified_recent = sum(1 for h in self.history[-20:]
                                if not h.get("verified")) + (0 if rec["verified"] else 1)
        if unverified_recent >= 5:
            flags.append({
                "type": "unverified_call_burst", "severity": "medium",
                "count": unverified_recent,
                "detail": "Elevated rate of unverified calls; possible fishing."})

        self.history.append(rec)
        if persist and self.history_path:
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            self.history_path.write_text(json.dumps(self.history, indent=2),
                                         encoding="utf-8")
        return flags
