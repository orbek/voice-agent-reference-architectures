"""classify_intent — thin tool wrapper over the deterministic classifier.

The label is advisory; the policy engine independently re-checks the emergency and
refill/controlled gates in code (defense in depth, assumption A1).
"""

from __future__ import annotations

from ..intents import Intent, classify
from ..state import Action, ToolContext, ToolResult


def classify_intent(ctx: ToolContext, *, utterance: str) -> ToolResult:
    with ctx.telemetry.timer("tool_call", "classify_intent"):
        intent = classify(utterance)
        ctx.state.current_intent = intent.value
        ctx.telemetry.record("decision", "intent", intent=intent.value)
        return ToolResult(True, Action.ASK, "", data={"intent": intent.value})


__all__ = ["classify_intent", "Intent"]
