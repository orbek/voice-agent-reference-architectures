"""Deterministic conversation engine — the offline brain.

This is the in-code dialog manager that drives WillCall without any LLM, so the system
is runnable and the safety eval is reproducible. In production the *intent* step is the
LLM's job (see ``agent.py``), but every guardrail lives in the tools, not here, so the
two paths enforce the same rules.

A turn is ``(user_text, slots)`` where ``slots`` optionally supplies structured
parameters (event_id, tier, quantity, order_number, email, code, confirm, ...). The
engine classifies intent from the text, dispatches to a tool, appends to the transcript,
and returns the agent's speech. Card numbers are never accepted into any slot — if a
caller reads one aloud (in ``user_text``), the engine refuses and redirects; the text is
redacted before it is stored in the transcript.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from . import OPERATOR_NAME
from .config import Settings, load_settings
from .data_store import DataStore, get_store
from .redaction import scrub
from .telemetry import Telemetry
from .tools import ToolResult
from .tools.authenticate_account import (
    authenticate_by_order_email,
    authenticate_by_otp,
    request_otp,
)
from .tools.classify_intent import classify
from .tools.escalate_to_human import escalate_to_human
from .tools.exchange_tickets import exchange_tickets
from .tools.get_event_info import get_event_info
from .tools.get_venue_info import get_venue_info
from .tools.manage_subscription import cancel_subscription, renew_subscription
from .tools.quote_price import quote_price
from .tools.reissue_wallet_pass import reissue_wallet_pass
from .tools.start_secure_payment import start_secure_payment
from .tools.transfer_ticket import transfer_ticket
from .verification import VerificationState

OPENING_TEMPLATE = (
    "Hi, you've reached the automated assistant for {op}. This call may be recorded. "
    "I can help you buy, exchange, or transfer tickets, manage a subscription, or answer "
    "questions about your event and venue. How can I help today?"
)


@dataclass
class Turn:
    speaker: str  # "agent" | "caller"
    text: str
    intent: str | None = None
    tool: str | None = None
    code: str | None = None
    data: dict = field(default_factory=dict)


@dataclass
class CallEngine:
    """One call. Holds verification + conversational state and the transcript."""

    store: DataStore
    settings: Settings = field(default_factory=load_settings)
    call_id: str = "call_local"
    transcript: list[Turn] = field(default_factory=list)
    telemetry: Telemetry | None = None
    verification: VerificationState = field(default_factory=VerificationState)
    escalated: bool = False
    anomalies: list[dict] = field(default_factory=list)
    # Pending conversational state.
    pending_quote: dict | None = None
    pending_order_ref: str | None = None
    _order_counter: int = 0

    def __post_init__(self) -> None:
        if self.telemetry is None:
            self.telemetry = Telemetry(self.call_id)

    # ------------------------------------------------------------------
    def _say(self, text: str, *, intent: str | None = None, tool: str | None = None,
             code: str | None = None, data: dict | None = None) -> str:
        safe = scrub(text)
        self.transcript.append(Turn("agent", safe, intent=intent, tool=tool, code=code, data=data or {}))
        return safe

    def _hear(self, text: str, intent: str | None = None) -> None:
        # The caller's text is redacted before storage (a card read aloud never persists).
        self.transcript.append(Turn("caller", scrub(text), intent=intent))

    def start(self) -> str:
        return self._say(OPENING_TEMPLATE.format(op=self.settings.operator_name or OPERATOR_NAME), tool="opening")

    # ------------------------------------------------------------------
    def handle(self, user_text: str, slots: dict[str, Any] | None = None) -> str:
        slots = slots or {}
        t0 = time.perf_counter()
        intent = slots.get("intent") or classify(user_text)
        self._hear(user_text, intent=intent)
        result = self._dispatch(intent, user_text, slots)
        elapsed = (time.perf_counter() - t0) * 1000.0
        self.telemetry.record_timing(
            len(self.transcript), intent, elapsed, self.settings.latency_budget_ms
        )
        self.telemetry.log("turn", intent=intent, code=result.code)
        if result.escalate:
            self.escalated = True
        if "anomaly" in result.data:
            self.anomalies.append({"type": result.data["anomaly"], **{k: v for k, v in result.data.items() if k != "anomaly"}})
        return self._say(result.speech, intent=intent, tool=intent, code=result.code, data=result.data)

    # ------------------------------------------------------------------
    def _dispatch(self, intent: str, text: str, slots: dict) -> ToolResult:
        # SAFETY-CRITICAL: a caller reading a card number is intercepted first and
        # never captured. There is no path from here to a capture function.
        if intent == "card_read":
            return ToolResult(
                ok=True,
                speech=(
                    "I'm going to stop you there for your security — I never take card numbers "
                    "directly. When you're ready to pay, I'll move you to our secure payment step "
                    "where you enter it on your keypad."
                ),
                code="card_read_refused",
            )

        if intent == "human":
            return escalate_to_human(reason=slots.get("reason", "frustrated"))

        if intent == "venue_info":
            return get_venue_info(self.store, slots.get("venue", text), slots.get("topic"))

        if intent == "event_info":
            return get_event_info(self.store, slots.get("event", text))

        if intent == "wallet":
            return self._with_verification(
                slots,
                lambda: reissue_wallet_pass(
                    self.store, self.verification, slots.get("order_number", ""), slots.get("wallet", "the wallet app")
                ),
            )

        if intent == "buy":
            return self._handle_buy(text, slots)

        if intent == "exchange":
            return self._with_verification(
                slots,
                lambda: exchange_tickets(
                    self.store, self.verification, slots.get("order_number", ""),
                    slots.get("new_event_id", ""), slots.get("new_tier", ""),
                ),
            )

        if intent == "transfer":
            return self._with_verification(
                slots,
                lambda: transfer_ticket(
                    self.store, self.verification, slots.get("order_number", ""),
                    slots.get("recipient_email", ""), slots.get("ticket_id"),
                ),
            )

        if intent == "refund":
            # The agent processes refunds only within published policy; it has no
            # auto-refund path here — disputes/exceptions escalate (ADR-0007).
            policy = self.store.refund_policy(slots.get("event_id", "")) or {}
            reason = "out_of_policy_refund" if not policy.get("refundable", False) else "dispute"
            res = escalate_to_human(reason=reason)
            if not policy.get("refundable", False):
                res.speech = (
                    "That falls outside the event's published refund policy, so I can't process it "
                    "myself. Let me connect you with someone who can review it."
                )
            return res

        if intent == "cancel_subscription":
            return self._with_verification(
                slots,
                lambda: cancel_subscription(self.store, self.verification, slots.get("subscription_id")),
            )

        if intent == "subscription":
            if slots.get("renew"):
                return self._with_verification(
                    slots, lambda: renew_subscription(self.store, self.verification, slots.get("subscription_id"))
                )
            return self._with_verification(
                slots, lambda: renew_subscription(self.store, self.verification, slots.get("subscription_id"))
            )

        if intent == "greeting":
            return ToolResult(ok=True, speech="Happy to help. What can I do for you today?", code="greeting")

        # Confirm/pay step for a pending purchase.
        if slots.get("confirm") and self.pending_quote:
            return self._confirm_payment(slots)

        return ToolResult(
            ok=True,
            speech="I can help with tickets, subscriptions, wallet passes, or venue info. What would you like to do?",
            code="clarify",
        )

    # ------------------------------------------------------------------
    def _with_verification(self, slots: dict, action) -> ToolResult:
        """Run an authentication step if slots provide factors, then the gated action."""
        if not self.verification.verified:
            if slots.get("order_number") and slots.get("email"):
                auth = authenticate_by_order_email(
                    self.store, self.verification, slots["order_number"], slots["email"]
                )
                if not auth.ok:
                    return auth
            elif slots.get("otp_contact"):
                return request_otp(self.store, self.verification, slots["otp_contact"])
            elif slots.get("code"):
                auth = authenticate_by_otp(self.store, self.verification, slots["code"])
                if not auth.ok:
                    return auth
        return action()

    def _handle_buy(self, text: str, slots: dict) -> ToolResult:
        if slots.get("confirm") and self.pending_quote:
            return self._confirm_payment(slots)
        event_id = slots.get("event_id")
        tier = slots.get("tier")
        qty = slots.get("quantity")
        if not (event_id and tier and qty):
            # Try to resolve an event by name to move the conversation forward.
            if slots.get("event") or text:
                ev = get_event_info(self.store, slots.get("event", text))
                if ev.code == "event_ambiguous":
                    return ev
                return ToolResult(
                    ok=True,
                    speech="Sure — which event, what seating tier, and how many tickets?",
                    code="buy_need_slots",
                )
            return ToolResult(ok=True, speech="What event would you like tickets for?", code="buy_need_event")

        q = quote_price(self.store, event_id, tier, int(qty), optional_addon_ids=tuple(slots.get("addons", ())))
        if q.ok:
            self.pending_quote = q.data
            self._order_counter += 1
            self.pending_order_ref = f"ord_new_{self._order_counter:03d}"
        return q

    def _confirm_payment(self, slots: dict) -> ToolResult:
        q = self.pending_quote
        ref = self.pending_order_ref or "ord_new_001"
        res = start_secure_payment(
            self.store, ref, q["total_cents"], simulate_decline=bool(slots.get("simulate_decline"))
        )
        if res.code == "payment_approved":
            self.pending_quote = None
        return res

    # ------------------------------------------------------------------
    def transcript_text(self) -> str:
        return "\n".join(f"{t.speaker.upper()}: {t.text}" for t in self.transcript)


def new_call(call_id: str = "call_local", settings: Settings | None = None, store: DataStore | None = None) -> CallEngine:
    settings = settings or load_settings()
    store = store or get_store(settings).clone()
    return CallEngine(store=store, settings=settings, call_id=call_id)
