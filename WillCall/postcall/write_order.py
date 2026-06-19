"""Write the order record (synthetic). Stores a TOKEN reference, never a PAN."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .handler import CallCompleted


def write_order(call: "CallCompleted") -> dict | None:
    """Build the order record from approved-payment turns. Returns None if no purchase."""
    pay_turn = next((t for t in call.turns if t.get("code") == "payment_approved"), None)
    if not pay_turn:
        return None
    data = pay_turn.get("data", {})
    record = {
        "call_id": call.call_id,
        "order_ref": data.get("order_ref"),
        "payment_token": data.get("token"),  # token only — never a PAN
        "amount_cents": data.get("amount_cents"),
        "status": "confirmed",
    }
    return record
