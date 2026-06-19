"""quote_price — the only way the agent states a price. All-in by construction.

Delegates to :mod:`agent.willcall.pricing`, which returns an ``AllInQuote`` whose
headline figure already includes every mandatory fee. The agent has no path to quote a
base price and add fees later (ADR-0004 / FTC fee rule). Respects purchase limits
(BOTS Act) and refuses quantities above the per-event cap.
"""
from __future__ import annotations

from .. import pricing
from ..data_store import DataStore
from . import ToolResult


def quote_price(
    store: DataStore,
    event_id: str,
    tier: str,
    quantity: int,
    *,
    optional_addon_ids: tuple[str, ...] = (),
) -> ToolResult:
    event = store.event(event_id)
    if not event:
        return ToolResult(ok=False, speech="I couldn't find that event.", code="event_not_found")

    if quantity < 1:
        return ToolResult(ok=False, speech="How many tickets would you like?", code="bad_quantity")

    limit = event.get("purchase_limit", 8)
    if quantity > limit:
        # BOTS Act: respect purchase limits; do not help circumvent them.
        return ToolResult(
            ok=False,
            speech=(
                f"There's a limit of {limit} tickets per account for this event, so I can't "
                f"quote {quantity}. I can do up to {limit}. Would you like that?"
            ),
            code="over_purchase_limit",
            data={"limit": limit},
        )

    base = store.base_price_cents(event_id, tier)
    if base is None:
        tiers = ", ".join(sorted(event["tiers"].keys()))
        return ToolResult(
            ok=False,
            speech=f"I don't see a '{tier}' section for that event. Available tiers: {tiers}.",
            code="bad_tier",
        )

    q = pricing.quote(base, quantity, store.fee_schedule, optional_addon_ids=optional_addon_ids)
    return ToolResult(
        ok=True,
        speech=q.describe(),
        data={
            "event_id": event_id,
            "tier": tier,
            "quantity": quantity,
            "total_cents": q.total_cents,
            "total_display": q.total_display,
            "breakdown": q.breakdown(),
            "base_price_cents": base,
        },
    )
