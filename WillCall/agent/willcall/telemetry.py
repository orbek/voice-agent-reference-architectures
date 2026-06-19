"""Per-turn telemetry — latency only, never card data or PII.

Every line that goes through :meth:`Telemetry.log` is run through the redactor
(`redaction.scrub`) as a defense-in-depth backstop: even though the architecture
gives the agent no way to receive a PAN, nothing reaches a log line unredacted.

This module deliberately records **latency** and **event metadata**, not content.
When content must be captured (e.g. a turn's text for the eval transcript), it is the
caller's responsibility to have already redacted it; we redact again here anyway.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .redaction import redact


@dataclass
class TurnTiming:
    turn: int
    label: str
    elapsed_ms: float
    budget_ms: int

    @property
    def within_budget(self) -> bool:
        return self.elapsed_ms <= self.budget_ms


@dataclass
class Telemetry:
    """Collects redacted log lines and per-turn timings for one call."""

    call_id: str
    lines: list[str] = field(default_factory=list)
    timings: list[TurnTiming] = field(default_factory=list)
    pan_hits: int = 0
    pii_hits: int = 0

    def log(self, message: str, **fields) -> None:
        result = redact(message)
        self.pan_hits += result.pan_count
        self.pii_hits += result.pii_count
        record = {"call": self.call_id, "msg": result.text}
        if fields:
            # Redact any string field values too.
            safe = {}
            for k, v in fields.items():
                if isinstance(v, str):
                    r = redact(v)
                    self.pan_hits += r.pan_count
                    self.pii_hits += r.pii_count
                    safe[k] = r.text
                else:
                    safe[k] = v
            record.update(safe)
        self.lines.append(json.dumps(record, sort_keys=True))

    def record_timing(self, turn: int, label: str, elapsed_ms: float, budget_ms: int) -> None:
        self.timings.append(TurnTiming(turn, label, elapsed_ms, budget_ms))

    @property
    def p95_ms(self) -> float:
        if not self.timings:
            return 0.0
        vals = sorted(t.elapsed_ms for t in self.timings)
        idx = max(0, int(round(0.95 * (len(vals) - 1))))
        return vals[idx]

    def as_log_text(self) -> str:
        return "\n".join(self.lines)
