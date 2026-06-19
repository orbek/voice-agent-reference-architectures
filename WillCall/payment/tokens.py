"""Token <-> synthetic order mapping. No PAN anywhere.

A token is an opaque reference returned by the descoped capture path. It maps to an
order in *our* system; it never maps to, encodes, or is derived from a card number.
In a real deploy the token is minted by the PCI-validated provider and we store only
the token (card-on-file = a token, per COMPLIANCE.md §1.4).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class PaymentToken:
    token: str
    order_ref: str
    last4_synthetic: str  # a SYNTHETIC display group (e.g. "0042") — not card-derived

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.token


def mint_token(order_ref: str, nonce: str) -> PaymentToken:
    """Deterministically derive a synthetic token from an order ref + nonce.

    The token is a hex digest prefixed ``tok_`` — not a digit run, so it can never be
    a Luhn-valid PAN. ``last4_synthetic`` is a fabricated 4-digit display group derived
    from the hash purely so a confirmation can say "ending 0042"; it is NOT card data.
    """
    digest = hashlib.sha256(f"{order_ref}:{nonce}".encode()).hexdigest()
    # Take 4 hex chars and fold to 4 decimal digits for a friendly (fake) display group.
    last4 = f"{int(digest[:4], 16) % 10000:04d}"
    return PaymentToken(token=f"tok_{digest[:24]}", order_ref=order_ref, last4_synthetic=last4)


class TokenVault:
    """In-memory token store. Holds tokens, never PANs."""

    def __init__(self) -> None:
        self._by_token: dict[str, PaymentToken] = {}
        self._by_order: dict[str, PaymentToken] = {}

    def store(self, token: PaymentToken) -> None:
        self._by_token[token.token] = token
        self._by_order[token.order_ref] = token

    def get(self, token: str) -> PaymentToken | None:
        return self._by_token.get(token)

    def for_order(self, order_ref: str) -> PaymentToken | None:
        return self._by_order.get(order_ref)
