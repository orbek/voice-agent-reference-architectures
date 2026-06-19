"""Event info — schedule, tiers (described, not priced), refund policy. Deflection."""
from __future__ import annotations

from ..data_store import DataStore
from . import ToolResult


def get_event_info(store: DataStore, event_query: str) -> ToolResult:
    matches = store.find_events(event_query)
    if not matches:
        return ToolResult(
            ok=False,
            speech="I couldn't find an event matching that. Can you give me the event or team name?",
            code="event_not_found",
        )
    if len(matches) > 1:
        names = "; ".join(f"{e['name']} on {e['starts_at'][:10]}" for e in matches[:4])
        return ToolResult(
            ok=True,
            speech=f"I found a few: {names}. Which one?",
            data={"candidates": [e["id"] for e in matches]},
            code="event_ambiguous",
        )
    e = matches[0]
    policy = store.refund_policy(e["id"]) or {}
    tiers = ", ".join(sorted(e["tiers"].keys()))
    speech = (
        f"{e['name']} at {e['venue_name']} starts {e['starts_at'][:16].replace('T', ' ')}, "
        f"doors {e['doors_at'][11:16]}. Seating tiers: {tiers}. "
        f"Refund policy: {policy.get('summary', 'see published policy')} "
        f"There's a limit of {e['purchase_limit']} tickets per account."
    )
    return ToolResult(ok=True, speech=speech, data={"event_id": e["id"]})
