"""find_availability — query open appointment slots.

Availability itself is generic (not patient-specific PHI), so it may be offered before
verification. But the slots are scoped to the verified patient's care context when we
have it (their PCP/site), per minimum-necessary. Booking (the write) still requires a
verified identity — see book_appointment.
"""

from __future__ import annotations

from ..state import Action, ToolContext, ToolResult


def find_availability(ctx: ToolContext, *, specialty: str | None = None,
                      provider_id: str | None = None, site_id: str | None = None,
                      appointment_type: str | None = None, after: str | None = None,
                      limit: int = 3) -> ToolResult:
    state = ctx.state
    # If we know the patient, default to their PCP's site for relevance (min. necessary).
    if state.verified and state.verified_patient_id and not (provider_id or site_id):
        patient = ctx.fhir.get_patient(state.verified_patient_id)
        if patient:
            site_id = patient.get("site_id")

    with ctx.telemetry.timer("tool_call", "find_availability",
                             specialty=specialty, site=site_id):
        slots = ctx.fhir.find_slots(specialty=specialty, provider_id=provider_id,
                                    site_id=site_id, appointment_type=appointment_type,
                                    after=after, limit=limit)
        if not slots:
            return ToolResult(
                False, Action.OFFERED_AVAILABILITY,
                "I'm not finding open times that match. I can connect you to the front "
                "desk to look further out.",
                data={"slots": []})
        # Human-readable offer (slot times are not PHI).
        opts = "; ".join(
            f"{s['start'].replace('T', ' ')} ({s['appointment_type']})" for s in slots)
        return ToolResult(
            True, Action.OFFERED_AVAILABILITY,
            f"I have these openings: {opts}. Which works for you?",
            data={"slots": slots})
