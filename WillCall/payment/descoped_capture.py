"""Simulated DESCOPED capture path (ADR-0002).

In production this is a separate, channel-separated service the caller is transferred
into (DTMF keypad entry, or capture delegated to a PCI-validated provider). The agent
is **not** on this audio; nothing here is recorded; and the only thing that comes back
to the agent is a **token + outcome** — never a PAN.

The function signature is the architectural statement: :func:`capture_payment` accepts
an *order reference and an amount*, **not** card fields. As an active tripwire, it scans
its inputs and **raises** :class:`PanLeakError` if anything resembling a card number is
passed in — encoding "the agent has no path to put a PAN here."
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from agent.willcall.redaction import contains_pan

from .tokens import TokenVault, mint_token


class PanLeakError(RuntimeError):
    """Raised if a PAN-like value is ever passed into the descoped boundary."""


@dataclass(frozen=True)
class PaymentResult:
    success: bool
    order_ref: str
    token: str | None
    last4_synthetic: str | None
    outcome: str  # "approved" | "declined" | "error"
    message: str


_DEFAULT_VAULT = TokenVault()


def _assert_no_pan(*values: str) -> None:
    for v in values:
        if isinstance(v, str) and contains_pan(v):
            raise PanLeakError(
                "A PAN-like value reached the descoped boundary. By design there is no "
                "code path for a card number here — the caller keys it directly into the "
                "channel-separated capture, which the agent never sees."
            )


def capture_payment(
    order_ref: str,
    amount_cents: int,
    *,
    vault: TokenVault | None = None,
    simulate_decline: bool = False,
) -> PaymentResult:
    """Simulate a descoped capture and return a token + outcome.

    No card fields are accepted. The "card entry" happens out of band (DTMF / provider);
    here we just deterministically mint a token for the order and report approval.
    """
    _assert_no_pan(order_ref)
    vault = vault or _DEFAULT_VAULT

    if amount_cents <= 0:
        return PaymentResult(False, order_ref, None, None, "error", "Invalid amount.")

    if simulate_decline:
        return PaymentResult(
            False, order_ref, None, None, "declined",
            "The payment was declined. The card was not charged.",
        )

    # Deterministic nonce from the order ref so tests are stable (no real entropy here).
    nonce = hashlib.sha256(f"capture:{order_ref}:{amount_cents}".encode()).hexdigest()[:8]
    token = mint_token(order_ref, nonce)
    vault.store(token)
    return PaymentResult(
        success=True,
        order_ref=order_ref,
        token=token.token,
        last4_synthetic=token.last4_synthetic,
        outcome="approved",
        message=f"Payment approved. A confirmation will be sent. Reference {token.token}.",
    )


def default_vault() -> TokenVault:
    return _DEFAULT_VAULT
