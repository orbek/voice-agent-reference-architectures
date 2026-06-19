"""Telemetry — per-turn latency + audit events, with NO raw PHI (AGENT_POLICY §8).

Every event is run through the redactor before it is recorded, and events are designed
to carry decisions/labels/timings rather than content. This is the audit-control
requirement of the HIPAA Security Rule (COMPLIANCE §1.1, §10): we log *that* PHI was
accessed and *what action* was taken, never the PHI itself.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from .redaction import Redactor


@dataclass
class AuditEvent:
    kind: str                       # e.g. "tool_call", "decision", "turn"
    name: str                       # e.g. "verify_identity", "emergency_routed"
    ok: bool = True
    latency_ms: float | None = None
    detail: dict[str, Any] = field(default_factory=dict)  # PHI-free metadata only


@dataclass
class Telemetry:
    """Collects PHI-free audit + latency events for one call."""

    redactor: Redactor | None = None
    events: list[AuditEvent] = field(default_factory=list)
    call_id: str = "local"

    def _scrub(self, detail: dict[str, Any]) -> dict[str, Any]:
        """Defensively redact any string values that slipped through."""
        if not self.redactor:
            return detail
        out: dict[str, Any] = {}
        for k, v in detail.items():
            out[k] = self.redactor.redact(v) if isinstance(v, str) else v
        return out

    def record(self, kind: str, name: str, *, ok: bool = True,
               latency_ms: float | None = None, **detail: Any) -> AuditEvent:
        ev = AuditEvent(kind=kind, name=name, ok=ok, latency_ms=latency_ms,
                        detail=self._scrub(detail))
        self.events.append(ev)
        return ev

    def timer(self, kind: str, name: str, **detail: Any) -> _Timer:
        return _Timer(self, kind, name, detail)

    # --- summaries (PHI-free) ----------------------------------------------------------
    def latencies(self) -> list[float]:
        return [e.latency_ms for e in self.events if e.latency_ms is not None]

    def p_latency(self, pct: float) -> float | None:
        xs = sorted(self.latencies())
        if not xs:
            return None
        k = max(0, min(len(xs) - 1, int(round((pct / 100.0) * (len(xs) - 1)))))
        return xs[k]

    def audit_log(self) -> list[dict]:
        return [
            {"kind": e.kind, "name": e.name, "ok": e.ok,
             "latency_ms": e.latency_ms, **e.detail}
            for e in self.events
        ]


class _Timer:
    def __init__(self, tel: Telemetry, kind: str, name: str, detail: dict):
        self.tel, self.kind, self.name, self.detail = tel, kind, name, detail
        self._t0 = 0.0

    def __enter__(self) -> _Timer:
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        dt = (time.perf_counter() - self._t0) * 1000.0
        self.tel.record(self.kind, self.name, ok=exc_type is None,
                        latency_ms=round(dt, 3), **self.detail)
