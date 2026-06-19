"""reissue_wallet_pass — re-send/re-issue a digital wallet pass. Low risk deflection.

Requires a verified account (the pass is account/order-bound), then re-issues to the
contact on file. No card data involved.
"""
from __future__ import annotations

from ..data_store import DataStore
from ..verification import VerificationState
from . import ToolResult


def reissue_wallet_pass(
    store: DataStore, state: VerificationState, order_number: str, wallet: str = "the wallet app"
) -> ToolResult:
    if not state.verified or not state.account_id:
        return ToolResult(
            ok=False,
            speech="I can re-send that pass once your account is verified. Want to verify now?",
            code="wallet_denied_unverified",
        )
    order = store.order_by_number(order_number)
    if not order or order["account_id"] != state.account_id:
        return ToolResult(ok=False, speech="I don't see that order on your account.", code="order_not_found")

    for t in order.get("tickets", []):
        if t.get("wallet_pass_state") != "reissued_to_recipient":
            t["wallet_pass_state"] = "issued"
    return ToolResult(
        ok=True,
        speech=(
            f"I've re-issued your {wallet} pass and sent a fresh link to the email on file. "
            "Open it on your phone and tap Add. If it still won't load, make sure your wallet app "
            "is updated and try again, or I can connect you to support."
        ),
        data={"order_number": order_number, "reissued": True},
        code="wallet_reissued",
    )
