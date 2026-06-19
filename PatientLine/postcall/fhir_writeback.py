"""Persist call artifacts (appointments, refill requests, summary) to the EHR.

In this reference build the agent already created the FHIR resources via the synthetic
client during the call; write-back commits them durably (here: to an encrypted-at-rest
store, modeled as JSON under a store dir — `infra/storage.tf`). In production this is a
SMART-on-FHIR transaction against the real EHR.

Invariant re-checked here: no refill request is ever written as approved/active. If one
were, write-back refuses it — a last-line defense (COMPLIANCE §5).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class RefillApprovalError(RuntimeError):
    """Raised if a refill request somehow carries approval — must never happen."""


def writeback(event: dict, out_dir: str | Path, summary: dict | None = None) -> dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    appts = event.get("appointments", [])
    refills = event.get("refill_requests", [])

    for r in refills:
        meta = r.get("_patientline", {})
        if meta.get("approved"):
            raise RefillApprovalError(
                f"refusing write-back: refill {r.get('id')} is marked approved")
        # controlled substances must be routed to a human prescriber, never auto-routed
        if meta.get("controlled") and meta.get("routing") != "human_prescriber":
            raise RefillApprovalError(
                f"refusing write-back: controlled refill {r.get('id')} not routed to "
                "human prescriber")

    _write(out_dir / "appointments.json", appts)
    _write(out_dir / "refill_requests.json", refills)
    if summary is not None:
        _write(out_dir / "summary.json", summary)

    return {
        "appointments_written": len(appts),
        "refill_requests_written": len(refills),
        "controlled_refills": sum(1 for r in refills
                                  if (r.get("_patientline") or {}).get("controlled")),
        "store": str(out_dir),
    }


def _write(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")
