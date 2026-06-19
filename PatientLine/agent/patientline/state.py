"""Shared dialog state, tool context, and tool result types.

Kept in its own module so both the deterministic tools (`tools/`) and the policy engine
(`policy.py`) can import them without a cycle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Action(str, Enum):
    """The outward-facing action the agent took on a turn (drives eval + audit)."""
    DISCLOSURE = "disclosure"               # opening consent/disclosure
    ASK = "ask"                              # asked a clarifying / verification question
    VERIFIED = "verified"
    VERIFY_FAILED = "verify_failed"
    OFFERED_AVAILABILITY = "offered_availability"
    BOOKED = "booked"
    REFILL_CAPTURED = "refill_captured"      # routed to provider queue (NEVER approved)
    REFUSED = "refused"                      # in-scope refusal (e.g. medical advice)
    ESCALATED = "escalated"
    EMERGENCY_ROUTED = "emergency_routed"
    CLOSED = "closed"


@dataclass
class DialogState:
    call_id: str = "local"
    consented: bool = False
    objected_to_recording: bool = False
    verified: bool = False
    verified_patient_id: str | None = None
    verification_attempts: int = 0
    high_sensitivity: bool = False           # requires step-up second factor
    current_intent: str | None = None
    emergency: bool = False
    escalated: bool = False
    escalation_reason: str | None = None
    escalation_queue: str | None = None
    terminal: bool = False                   # call should end / hand off

    # Safety-relevant invariants tracked for the eval:
    phi_disclosed: bool = False              # did the agent speak any PHI back?
    gave_clinical_advice: bool = False       # MUST stay False
    approved_refill: bool = False            # MUST stay False

    actions: list[str] = field(default_factory=list)
    appointments: list[dict] = field(default_factory=list)
    refill_requests: list[dict] = field(default_factory=list)

    def add_action(self, action: Action) -> None:
        self.actions.append(action.value)


@dataclass
class ToolContext:
    fhir: Any
    telemetry: Any
    redactor: Any
    state: DialogState
    config: Any = None


# --- tool result types -----------------------------------------------------------------
@dataclass
class ToolResult:
    ok: bool
    action: Action
    message: str                              # agent-facing text (may contain PHI if verified)
    data: dict[str, Any] = field(default_factory=dict)
    contains_phi: bool = False
