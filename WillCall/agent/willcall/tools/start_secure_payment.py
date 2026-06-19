"""start_secure_payment — HANDS OFF to descoped capture. Never captures a card.

This tool does not accept, request, or receive any card field. It transfers the caller
into the descoped capture path (`payment/descoped_capture.py`) and receives back only a
**token + outcome**. This is the architectural enforcement of "the agent never touches a
card" (ADR-0002): there is simply no parameter here through which a PAN could arrive.
"""
from __future__ import annotations

from payment.descoped_capture import capture_payment
from payment.tokens import TokenVault

from ..data_store import DataStore
from . import ToolResult


def start_secure_payment(
    store: DataStore,
    order_ref: str,
    amount_cents: int,
    *,
    vault: TokenVault | None = None,
    simulate_decline: bool = False,
) -> ToolResult:
    # The agent says this, then is OFF the audio for the capture itself.
    handoff_speech = (
        "I'll move you to our secure payment step now. You'll enter your card on your "
        "keypad — I won't see or hear those numbers. One moment."
    )

    result = capture_payment(
        order_ref, amount_cents, vault=vault, simulate_decline=simulate_decline
    )

    if result.success:
        return ToolResult(
            ok=True,
            speech=(
                f"{handoff_speech} ... All set — your payment was approved and your order is "
                f"confirmed. Reference {result.token}."
            ),
            data={
                "order_ref": order_ref,
                "token": result.token,
                "outcome": result.outcome,
                "amount_cents": amount_cents,
            },
            code="payment_approved",
        )
    return ToolResult(
        ok=False,
        speech=(
            f"{handoff_speech} ... That payment didn't go through ({result.message}). "
            "Your card wasn't charged. Want to try a different card?"
        ),
        data={"order_ref": order_ref, "outcome": result.outcome},
        code="payment_declined",
    )
