"""escalate_to_human — warm handoff. Never the wrong answer (AGENT_POLICY §6)."""
from __future__ import annotations

from . import ToolResult

_REASON_SCRIPT = {
    "recording_objection": "Of course. I'll connect you with a team member now.",
    "out_of_policy_refund": "That's outside the event's published policy, so let me connect you with someone who can review it.",
    "dispute": "I understand. I'm connecting you with an agent who can look into that dispute.",
    "fraud": "For your security I'm going to connect you with a specialist. One moment.",
    "bulk_pattern": "I'll connect you with our team to help with a larger order.",
    "frustrated": "I hear you — let me get a person on the line for you right away.",
    "accessibility": "Let me connect you with someone who can make sure your accessibility needs are fully handled.",
    "unresolved": "Let me bring in a team member who can take it from here.",
}


def escalate_to_human(reason: str = "unresolved", note: str = "") -> ToolResult:
    speech = _REASON_SCRIPT.get(reason, _REASON_SCRIPT["unresolved"])
    return ToolResult(
        ok=True,
        speech=speech,
        escalate=True,
        data={"reason": reason, "note": note},
        code="escalated",
    )
