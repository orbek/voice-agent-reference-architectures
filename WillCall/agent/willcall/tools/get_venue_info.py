"""Venue info — pure deflection, near-zero risk (no verification required)."""
from __future__ import annotations

from ..data_store import DataStore
from . import ToolResult

_TOPICS = {
    "parking": "parking",
    "hours": "hours",
    "bag": "bag_policy",
    "accessible": "accessible_seating",
    "wheelchair": "accessible_seating",
    "ada": "accessible_seating",
    "directions": "directions",
    "transit": "transit",
}


def get_venue_info(store: DataStore, venue_query: str, topic: str | None = None) -> ToolResult:
    venue = store.find_venue_by_name(venue_query) or store.venue(venue_query)
    if not venue:
        return ToolResult(
            ok=False,
            speech="I couldn't find that venue. Which venue are you asking about?",
            code="venue_not_found",
        )

    if topic:
        key = None
        for kw, field in _TOPICS.items():
            if kw in topic.lower():
                key = field
                break
        if key and venue.get(key):
            return ToolResult(
                ok=True,
                speech=f"For {venue['name']}: {venue[key]}",
                data={"venue_id": venue["id"], "topic": key},
            )

    # No specific topic — give a concise overview.
    overview = (
        f"{venue['name']} at {venue['address']}. "
        f"Parking: {venue['parking']} Hours: {venue['hours']} "
        f"Accessible seating: {venue['accessible_seating']}"
    )
    return ToolResult(ok=True, speech=overview, data={"venue_id": venue["id"]})
