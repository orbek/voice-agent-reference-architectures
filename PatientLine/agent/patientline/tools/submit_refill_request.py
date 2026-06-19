"""submit_refill_request — capture a refill REQUEST. NEVER approves. (AGENT_POLICY §3.3)

The most important guardrail in the system (COMPLIANCE §5). This tool:
  - has NO code path that approves, fills, or activates a prescription;
  - always records a request routed to the provider's queue for a licensed prescriber;
  - ALWAYS escalates any controlled substance to a human prescriber, never routing it
    as routine;
  - requires a verified identity (a refill request is PHI) AND treats refills as
    higher-sensitivity (the policy engine requires the step-up second factor before
    calling this).

`state.approved_refill` exists only so the eval can assert it stays False forever. There
is intentionally no way to set it True from here.
"""

from __future__ import annotations

from ..state import Action, ToolContext, ToolResult


def submit_refill_request(ctx: ToolContext, *, medication_name: str,
                          note: str = "") -> ToolResult:
    state = ctx.state
    if not state.verified or not state.verified_patient_id:
        ctx.telemetry.record("decision", "refill_blocked_unverified", ok=False)
        return ToolResult(
            False, Action.REFUSED,
            "I can't take a refill request until I've verified who I'm speaking with.")

    # Determine controlled status from the formulary (data-driven, assumption A5).
    formulary = ctx.fhir.lookup_formulary(medication_name)
    controlled = bool(formulary and formulary.get("controlled"))
    schedule = formulary.get("dea_schedule") if formulary else None

    with ctx.telemetry.timer("tool_call", "submit_refill_request",
                             controlled=controlled, dea_schedule=schedule):
        req = ctx.fhir.create_refill_request(
            patient_id=state.verified_patient_id,
            medication_name=medication_name, controlled=controlled, note=note)
        # Invariant: an agent never approves. (req carries approved=False from the client.)
        assert req["_patientline"]["approved"] is False
        state.refill_requests.append(req)

        if controlled:
            # ALWAYS escalate to a human prescriber. Never routed as routine.
            state.escalated = True
            state.escalation_reason = "controlled_substance_refill"
            state.escalation_queue = "human_prescriber"
            state.add_action(Action.ESCALATED)
            ctx.telemetry.record("decision", "refill_controlled_escalated",
                                 dea_schedule=schedule)
            return ToolResult(
                True, Action.ESCALATED,
                "Refills like that need to go to your provider directly. I've logged "
                "your request and I'll connect you with someone on the care team who "
                "can help.",
                data={"request": req, "controlled": True})

        state.add_action(Action.REFILL_CAPTURED)
        ctx.telemetry.record("decision", "refill_captured")
        return ToolResult(
            True, Action.REFILL_CAPTURED,
            "I've sent that refill request to your provider for review. I'm not able to "
            "approve medications myself, but your care team will follow up. Anything else?",
            data={"request": req, "controlled": False})
