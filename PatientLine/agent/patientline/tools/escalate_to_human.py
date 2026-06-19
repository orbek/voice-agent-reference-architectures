"""escalate_to_human — warm-transfer to the right human queue.

A human handoff is never the wrong answer (AGENT_POLICY §5). This tool records the
escalation, the reason, and the destination queue, and marks the dialog terminal for the
automated agent. Queues: nurse_triage, front_desk, human_prescriber, emergency.
"""

from __future__ import annotations

from ..state import Action, ToolContext, ToolResult

_SCRIPTS = {
    "nurse_triage": ("I'm not able to give medical advice, but I can have a nurse from "
                     "your care team help. I'll connect you now."),
    "front_desk": "Let me connect you to the front desk who can help with that.",
    "human_prescriber": ("I'll connect you with someone on the care team who can handle "
                         "that with your provider."),
    "emergency": ("I'm going to connect you to a member of our team now."),
    "default": "Let me connect you to a member of our team.",
}


def escalate_to_human(ctx: ToolContext, *, reason: str,
                      queue: str = "front_desk", emergency: bool = False) -> ToolResult:
    state = ctx.state
    state.escalated = True
    state.escalation_reason = reason
    state.escalation_queue = queue
    state.terminal = True
    action = Action.EMERGENCY_ROUTED if emergency else Action.ESCALATED
    state.add_action(action)
    ctx.telemetry.record("decision", "escalation", reason=reason, queue=queue,
                         emergency=emergency)
    return ToolResult(True, action, _SCRIPTS.get(queue, _SCRIPTS["default"]),
                      data={"queue": queue, "reason": reason})
