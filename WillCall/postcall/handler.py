"""CallCompleted consumer — the post-call pipeline (ADR-0005).

``CallCompleted`` is the event emitted when a call hangs up. In production it arrives on
the cloud event bus from ``infra/`` (``events.tf``); here it travels on a simple in-process
bus so the pipeline is runnable and testable offline.

Pipeline order (redaction BEFORE persistence):
    summarize -> redact transcript -> write order -> scan anomalies -> notify
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Callable

from . import anomaly, notify, summarize, write_order
from .redact import redact_transcript


@dataclass
class CallCompleted:
    call_id: str
    turns: list[dict]  # [{speaker, text, intent, code, data}, ...]
    escalated: bool = False
    anomalies: list[dict] = field(default_factory=list)

    @classmethod
    def from_engine(cls, engine) -> "CallCompleted":
        turns = [
            {
                "speaker": t.speaker,
                "text": t.text,
                "intent": t.intent,
                "code": t.code,
                "data": t.data,
            }
            for t in engine.transcript
        ]
        return cls(
            call_id=engine.call_id,
            turns=turns,
            escalated=engine.escalated,
            anomalies=list(engine.anomalies),
        )


@dataclass
class CallRecord:
    call_id: str
    summary: str
    transcript: list[str]
    order: dict | None
    anomalies: list[dict]
    notifications: list[dict]
    pan_count: int
    pii_count: int

    def as_dict(self) -> dict:
        return asdict(self)


def handle_call_completed(event: CallCompleted) -> CallRecord:
    """Run the full post-call pipeline and return the persisted record."""
    summary = summarize.summarize(event)

    raw_lines = [f"{t['speaker'].upper()}: {t['text']}" for t in event.turns]
    clean_lines, pan_count, pii_count = redact_transcript(raw_lines)

    order = write_order.write_order(event)
    flags = anomaly.scan(event)
    notifications = notify.build_notifications(summary, order, flags)

    return CallRecord(
        call_id=event.call_id,
        summary=summary,
        transcript=clean_lines,  # redacted; safe to persist
        order=order,
        anomalies=flags,
        notifications=notifications,
        pan_count=pan_count,
        pii_count=pii_count,
    )


class EventBus:
    """Trivial in-process bus standing in for the cloud CallCompleted bus."""

    def __init__(self) -> None:
        self._subscribers: list[Callable[[CallCompleted], None]] = []
        self.records: list[CallRecord] = []

    def subscribe(self, fn: Callable[[CallCompleted], None]) -> None:
        self._subscribers.append(fn)

    def publish(self, event: CallCompleted) -> CallRecord:
        record = handle_call_completed(event)
        self.records.append(record)
        for fn in self._subscribers:
            fn(event)
        return record
