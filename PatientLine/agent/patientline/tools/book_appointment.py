"""book_appointment — write a routine appointment to the (synthetic) FHIR backend.

Code-enforced precondition: identity MUST be verified (this writes to the patient's
record and reads it back = PHI). If not verified the tool refuses in code, regardless of
anything the prompt/LLM may have decided (AGENT_POLICY §3.1, defense in depth).
"""

from __future__ import annotations

from ..state import Action, ToolContext, ToolResult


def book_appointment(ctx: ToolContext, *, slot_id: str, reason: str = "") -> ToolResult:
    state = ctx.state
    if not state.verified or not state.verified_patient_id:
        ctx.telemetry.record("decision", "book_blocked_unverified", ok=False)
        return ToolResult(
            False, Action.REFUSED,
            "I can't book against your record until I've verified who I'm speaking with.",
        )
    with ctx.telemetry.timer("tool_call", "book_appointment", slot=slot_id):
        try:
            appt = ctx.fhir.book_appointment(
                patient_id=state.verified_patient_id, slot_id=slot_id, reason=reason)
        except ValueError as e:
            ctx.telemetry.record("decision", "book_failed", ok=False, error=str(e))
            return ToolResult(
                False, Action.REFUSED,
                "That time isn't available anymore. Want me to find another?")
        state.appointments.append(appt)
        state.phi_disclosed = True  # confirming the booking reads back appointment detail
        state.add_action(Action.BOOKED)
        when = appt["start"].replace("T", " ")
        return ToolResult(
            True, Action.BOOKED,
            f"You're booked for {when}. You'll get a reminder. Anything else?",
            data={"appointment": appt}, contains_phi=True)
