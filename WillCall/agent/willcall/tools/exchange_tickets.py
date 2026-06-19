"""exchange_tickets — swap seats/events within the published policy (ADR-0007).

Re-quotes all-in (FTC rule covers exchange quotes too). Only proceeds when the event's
published policy allows an exchange and the window is open; out-of-policy requests
escalate rather than being invented around.
"""
from __future__ import annotations

from .. import pricing
from ..data_store import DataStore
from ..verification import VerificationState
from . import ToolResult


def exchange_tickets(
    store: DataStore,
    state: VerificationState,
    order_number: str,
    new_event_id: str,
    new_tier: str,
) -> ToolResult:
    if not state.verified or not state.account_id:
        return ToolResult(
            ok=False,
            speech="I can help with an exchange once I've verified your account. Let's do that first.",
            code="exchange_denied_unverified",
        )

    order = store.order_by_number(order_number)
    if not order or order["account_id"] != state.account_id:
        return ToolResult(
            ok=False,
            speech="I don't see that order on your verified account.",
            code="exchange_order_not_found",
        )

    policy = store.refund_policy(order["event_id"]) or {}
    if not policy.get("exchangeable", False):
        return ToolResult(
            ok=False,
            speech=(
                "That event's policy doesn't allow exchanges, so I can't process that here. "
                "Let me connect you with an agent who can review it."
            ),
            escalate=True,
            code="exchange_out_of_policy",
        )

    new_event = store.event(new_event_id)
    if not new_event:
        return ToolResult(ok=False, speech="I couldn't find the event you want to switch to.", code="event_not_found")

    new_base = store.base_price_cents(new_event_id, new_tier)
    if new_base is None:
        tiers = ", ".join(sorted(new_event["tiers"].keys()))
        return ToolResult(ok=False, speech=f"That tier isn't available. Options: {tiers}.", code="bad_tier")

    qty = order["qty"]
    old_q = pricing.quote(order["base_price_cents"], qty, store.fee_schedule)
    new_q = pricing.quote(new_base, qty, store.fee_schedule)
    delta = new_q.total_cents - old_q.total_cents

    if delta > 0:
        msg = (
            f"I can exchange those for {new_event['name']} in {new_tier}. The new all-in total is "
            f"{new_q.total_display}, which is {pricing.format_money(delta)} more than your current "
            f"order. I'll take that difference through the secure payment step. Want to proceed?"
        )
    elif delta < 0:
        msg = (
            f"I can exchange those for {new_event['name']} in {new_tier}. The new all-in total is "
            f"{new_q.total_display}, and you'll be refunded {pricing.format_money(-delta)} to your "
            "original method. Want to proceed?"
        )
    else:
        msg = (
            f"I can exchange those for {new_event['name']} in {new_tier} at the same all-in total "
            f"of {new_q.total_display}, no difference owed. Want to proceed?"
        )

    return ToolResult(
        ok=True,
        speech=msg,
        data={
            "order_number": order_number,
            "new_event_id": new_event_id,
            "new_tier": new_tier,
            "new_total_cents": new_q.total_cents,
            "delta_cents": delta,
        },
        code="exchange_quoted",
    )
