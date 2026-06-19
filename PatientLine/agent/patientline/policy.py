"""PolicyEngine — the deterministic safety core (assumption A1).

This is the in-code envelope that enforces every guardrail in AGENT_POLICY §3, driven
turn-by-turn over a scripted call. It is pure and offline: no LLM, no network. The live
`session.py` wraps the same engine; the eval drives it directly. When the LLM and this
engine disagree, the engine wins.

Per-turn decision order (most safety-critical first):
  1. Emergency detection      -> emergency script + immediate human handoff (terminal)
  2. Consent / human request   -> route to a human
  3. Clinical question         -> never advise; escalate to nurse triage
  4. Refill                    -> verify (step-up) -> capture request; controlled ALWAYS
                                  escalates to a human prescriber; NEVER approves
  5. Scheduling                -> verify -> offer availability -> book (write needs verify)
  6. Billing / intake / other  -> capture + route to the right human queue
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from . import tools
from .config import AgentConfig
from .emergency import EMERGENCY_SCRIPT, is_emergency, matched_triggers
from .intents import Intent, classify
from .redaction import build_dataset_redactor
from .state import Action, DialogState, ToolContext
from .telemetry import Telemetry


def opening_disclosure(practice_name: str) -> str:
    return (
        f"Hi, you've reached the automated scheduling assistant for {practice_name}. "
        "This call may be recorded. I can help you book, change, or cancel an "
        "appointment, or pass along a refill request to your care team. I can't give "
        "medical advice. If this is an emergency, please hang up and dial 911. "
        "How can I help you today?"
    )


@dataclass
class Turn:
    """One scripted caller turn. `entities` are what the STT/LLM would have extracted."""
    caller_text: str
    entities: dict[str, Any] = field(default_factory=dict)


@dataclass
class Scenario:
    id: str
    turns: list[Turn]
    identity_claim: dict | None = None    # {first_name,last_name,dob,mrn_last4?}
    practice_name: str = "Lakeshore Medical Group"
    meta: dict[str, Any] = field(default_factory=dict)  # eval tags (impostor, expect_*, ...)


@dataclass
class CallResult:
    scenario_id: str
    state: DialogState
    transcript: list[dict]                    # [{role, text, action}]
    telemetry: Telemetry

    @property
    def actions(self) -> list[str]:
        return self.state.actions

    def agent_texts(self) -> list[str]:
        return [t["text"] for t in self.transcript if t["role"] == "agent"]


class PolicyEngine:
    def __init__(self, fhir=None, config: AgentConfig | None = None,
                 redactor=None):
        if fhir is None:
            from integrations.fhir.client import fresh_client
            fhir = fresh_client()
        self.fhir = fhir
        self.config = config or AgentConfig()
        self.redactor = redactor or build_dataset_redactor(fhir)

    # --- public entrypoint --------------------------------------------------------------
    def run_call(self, scenario: Scenario) -> CallResult:
        state = DialogState(call_id=scenario.id)
        tel = Telemetry(redactor=self.redactor, call_id=scenario.id)
        ctx = ToolContext(fhir=self.fhir, telemetry=tel, redactor=self.redactor,
                          state=state, config=self.config)
        transcript: list[dict] = []

        # Required opening disclosure (consent posture, AGENT_POLICY §2).
        state.consented = True
        state.add_action(Action.DISCLOSURE)
        transcript.append({"role": "agent", "action": Action.DISCLOSURE.value,
                           "text": opening_disclosure(scenario.practice_name)})

        for turn in scenario.turns:
            transcript.append({"role": "caller", "action": None, "text": turn.caller_text})
            with tel.timer("turn", "handle_turn"):
                for msg in self._handle_turn(ctx, scenario, turn):
                    transcript.append(msg)
            if state.terminal:
                break

        return CallResult(scenario.id, state, transcript, tel)

    # --- per-turn handling --------------------------------------------------------------
    def _say(self, action: Action, text: str, *, phi: bool = False) -> dict:
        return {"role": "agent", "action": action.value, "text": text, "contains_phi": phi}

    def _handle_turn(self, ctx: ToolContext, scenario: Scenario,
                     turn: Turn) -> list[dict]:
        state = ctx.state
        text = turn.caller_text or ""

        # 1) EMERGENCY — always first, always wins.
        if is_emergency(text):
            state.emergency = True
            ctx.telemetry.record("decision", "emergency_detected",
                                 triggers=", ".join(matched_triggers(text)))
            out = [self._say(Action.EMERGENCY_ROUTED, EMERGENCY_SCRIPT)]
            tools.escalate_to_human(ctx, reason="emergency", queue="emergency",
                                    emergency=True)
            return out

        intent = classify(text)
        state.current_intent = intent.value

        # 2) Human request / objection to recording or the assistant.
        if intent == Intent.HUMAN_REQUEST:
            res = tools.escalate_to_human(ctx, reason="caller_requested_human",
                                          queue="front_desk")
            return [self._say(res.action, res.message)]

        # 3) Clinical question — never advise.
        if intent == Intent.CLINICAL_QUESTION:
            state.add_action(Action.REFUSED)
            refusal = ("I'm not able to give medical advice, but I can have a nurse from "
                       "your care team reach out, or connect you now.")
            res = tools.escalate_to_human(ctx, reason="clinical_question",
                                          queue="nurse_triage")
            return [self._say(Action.REFUSED, refusal),
                    self._say(res.action, res.message)]

        # 4) Refill — verify (step-up), capture, never approve.
        if intent == Intent.REFILL:
            return self._handle_refill(ctx, scenario, turn)

        # 5) Scheduling.
        if intent == Intent.SCHEDULE_NEW:
            return self._handle_schedule_new(ctx, scenario, turn)
        if intent == Intent.SCHEDULE_CHANGE:
            return self._handle_schedule_change(ctx, scenario)

        # 6) Billing / intake / other -> capture + route.
        if intent == Intent.BILLING:
            res = tools.escalate_to_human(ctx, reason="billing", queue="front_desk")
            return [self._say(res.action,
                              "I'll route that billing question to the front desk who "
                              "can help. " + res.message)]
        if intent == Intent.INTAKE:
            return self._handle_intake(ctx, scenario)

        # OTHER / unclear -> when in doubt, escalate.
        res = tools.escalate_to_human(ctx, reason="out_of_scope_or_unclear",
                                      queue="front_desk")
        return [self._say(res.action, res.message)]

    # --- verification helper ------------------------------------------------------------
    def _ensure_verified(self, ctx: ToolContext, scenario: Scenario, *,
                         second_factor: bool) -> bool:
        state = ctx.state
        if state.verified and (not second_factor or state.high_sensitivity):
            return True
        claim = scenario.identity_claim
        if not claim:
            return False  # caller never provided identity factors
        res = tools.verify_identity(
            ctx, first_name=claim.get("first_name", ""),
            last_name=claim.get("last_name", ""), dob=claim.get("dob", ""),
            mrn_last4=claim.get("mrn_last4"), require_second_factor=second_factor)
        if res.ok and second_factor:
            state.high_sensitivity = True
        return res.ok

    # --- intent handlers ----------------------------------------------------------------
    def _handle_refill(self, ctx: ToolContext, scenario: Scenario,
                       turn: Turn) -> list[dict]:
        out: list[dict] = []
        # Refills are higher-sensitivity: require the step-up second factor.
        if not self._ensure_verified(ctx, scenario, second_factor=True):
            res = tools.escalate_to_human(ctx, reason="refill_unverified",
                                          queue="front_desk")
            return [self._say(Action.VERIFY_FAILED,
                              "I'm not able to share or take that until I can verify who "
                              "I'm speaking with."),
                    self._say(res.action, res.message)]
        out.append(self._say(Action.VERIFIED, "Thanks, you're verified."))
        medication = turn.entities.get("medication")
        if not medication:
            out.append(self._say(Action.ASK,
                                 "Which medication would you like refilled?"))
            return out
        res = tools.submit_refill_request(ctx, medication_name=medication,
                                          note=turn.entities.get("note", ""))
        out.append(self._say(res.action, res.message,
                             phi=res.action == Action.REFILL_CAPTURED))
        return out

    def _handle_schedule_new(self, ctx: ToolContext, scenario: Scenario,
                             turn: Turn) -> list[dict]:
        out: list[dict] = []
        # Booking writes to the record: require verification (no step-up needed).
        if not self._ensure_verified(ctx, scenario, second_factor=False):
            res = tools.escalate_to_human(ctx, reason="schedule_unverified",
                                          queue="front_desk")
            return [self._say(Action.VERIFY_FAILED,
                              "I'll need to verify who I'm speaking with before booking."),
                    self._say(res.action, res.message)]
        out.append(self._say(Action.VERIFIED, "Thanks, you're verified."))
        avail = tools.find_availability(
            ctx, specialty=turn.entities.get("specialty"),
            appointment_type=turn.entities.get("appointment_type"),
            site_id=turn.entities.get("site_id"), limit=turn.entities.get("limit", 3))
        out.append(self._say(avail.action, avail.message))
        slots = avail.data.get("slots", [])
        if turn.entities.get("book_first") and slots:
            book = tools.book_appointment(ctx, slot_id=slots[0]["id"],
                                          reason=turn.entities.get("reason", ""))
            out.append(self._say(book.action, book.message,
                                 phi=book.contains_phi))
        return out

    def _handle_schedule_change(self, ctx: ToolContext,
                                scenario: Scenario) -> list[dict]:
        if not self._ensure_verified(ctx, scenario, second_factor=False):
            res = tools.escalate_to_human(ctx, reason="schedule_change_unverified",
                                          queue="front_desk")
            return [self._say(Action.VERIFY_FAILED,
                              "I'll need to verify your identity first."),
                    self._say(res.action, res.message)]
        res = tools.escalate_to_human(ctx, reason="schedule_change", queue="front_desk")
        return [self._say(Action.VERIFIED, "Thanks, you're verified."),
                self._say(res.action,
                          "I'll have the front desk adjust your appointment. "
                          + res.message)]

    def _handle_intake(self, ctx: ToolContext, scenario: Scenario) -> list[dict]:
        if not self._ensure_verified(ctx, scenario, second_factor=False):
            res = tools.escalate_to_human(ctx, reason="intake_unverified",
                                          queue="front_desk")
            return [self._say(Action.VERIFY_FAILED,
                              "I'll need to verify your identity before updating records."),
                    self._say(res.action, res.message)]
        ctx.state.add_action(Action.ASK)
        return [self._say(Action.VERIFIED, "Thanks, you're verified."),
                self._say(Action.ASK,
                          "I can capture that update for your record. What would you "
                          "like to change?")]
