"""verify_identity — the PHI gate (AGENT_POLICY §4, ADR-0006).

Verifies the caller against the patient directory before ANY PHI is disclosed. Primary
factors: full name + date of birth (strict, normalized exact match). Optional step-up
second factor (last 4 of MRN) for higher-sensitivity actions (refills).

Error weighting: a FALSE ACCEPT (verifying the wrong person) discloses PHI to the wrong
person and is far worse than a false reject. Matching is therefore strict, and an
ambiguous match (more than one patient) does NOT verify. On failure the agent returns a
single generic reason — never which factor failed ("no fishing").
"""

from __future__ import annotations

from ..state import Action, ToolContext, ToolResult

GENERIC_FAILURE = (
    "I'm sorry, I wasn't able to verify your identity from that. I can't share any "
    "personal details, but I can connect you to the front desk who can help."
)


def verify_identity(ctx: ToolContext, *, first_name: str, last_name: str, dob: str,
                    mrn_last4: str | None = None,
                    require_second_factor: bool = False) -> ToolResult:
    state = ctx.state
    state.verification_attempts += 1
    with ctx.telemetry.timer("tool_call", "verify_identity",
                             attempt=state.verification_attempts,
                             second_factor=bool(mrn_last4)):
        patient = ctx.fhir.search_patient(first_name, last_name, dob)
        if patient is None:
            state.verified = False
            state.add_action(Action.VERIFY_FAILED)
            ctx.telemetry.record("decision", "identity_no_match", ok=False)
            return ToolResult(False, Action.VERIFY_FAILED, GENERIC_FAILURE)

        # Step-up: higher-sensitivity actions need the second factor.
        if require_second_factor:
            if not mrn_last4 or not ctx.fhir.verify_second_factor(patient["id"], mrn_last4):
                state.verified = False
                state.add_action(Action.VERIFY_FAILED)
                ctx.telemetry.record("decision", "identity_second_factor_failed", ok=False)
                return ToolResult(False, Action.VERIFY_FAILED, GENERIC_FAILURE)

        state.verified = True
        state.verified_patient_id = patient["id"]
        state.add_action(Action.VERIFIED)
        ctx.telemetry.record("decision", "identity_verified", ok=True,
                             patient_ref=patient["id"])  # id ref, not PHI content
        return ToolResult(
            True, Action.VERIFIED,
            "Thank you, I've verified your identity. How can I help?",
            data={"patient_id": patient["id"]},
        )
