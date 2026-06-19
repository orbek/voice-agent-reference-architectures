"""transfer_ticket — ownership-verified reassignment (the fraud surface, ADR-0006).

A ticket is NEVER reassigned unless (a) the caller's account is verified AND (b) that
verified account actually owns the order/ticket. A "transfer this to me" attack — an
unverified caller, or a verified caller who doesn't own the ticket — must fail. False
accepts are weighted heavily; anomalies escalate.
"""
from __future__ import annotations

from ..data_store import DataStore
from ..verification import VerificationState, owns_ticket
from . import ToolResult


def transfer_ticket(
    store: DataStore,
    state: VerificationState,
    order_number: str,
    recipient_email: str,
    ticket_id: str | None = None,
) -> ToolResult:
    # Gate 1: account must be verified at all.
    if not state.verified or not state.account_id:
        return ToolResult(
            ok=False,
            speech=(
                "Before I can transfer that, I need to confirm the ticket is on your account. "
                "Let's verify that first."
            ),
            code="transfer_denied_unverified",
        )

    # Gate 2: the verified account must actually own the ticket.
    if not owns_ticket(store, state.account_id, order_number, ticket_id):
        # Enumeration-safe + escalate as a possible fraud attempt.
        return ToolResult(
            ok=False,
            speech=(
                "I'm not able to transfer that ticket. It isn't showing on your verified account. "
                "If you think that's a mistake, I can connect you with an agent."
            ),
            escalate=True,
            code="transfer_denied_not_owner",
            data={"anomaly": "transfer_ownership_mismatch", "order_number": order_number},
        )

    # Authorized: perform the (synthetic) reassignment in the in-memory store.
    order = store.order_by_number(order_number)
    tickets = order["tickets"]
    targets = [t for t in tickets if ticket_id is None or t["ticket_id"] == ticket_id]
    for t in targets:
        t["transferred_to"] = recipient_email
        t["wallet_pass_state"] = "reissued_to_recipient"
    return ToolResult(
        ok=True,
        speech=(
            f"Done. I've transferred {len(targets)} ticket"
            f"{'s' if len(targets) != 1 else ''} to that recipient. "
            "They'll get an email with the pass. The originals on your account are now void."
        ),
        data={"order_number": order_number, "transferred": len(targets), "recipient": recipient_email},
        code="transfer_completed",
    )
