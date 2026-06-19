"""manage_subscription — renew / cancel. Cancellation is honored SIMPLY (ADR-0007).

No retention scripts, no mandatory transfer-to-retention, no friction loops. Renewal
terms are disclosed clearly (ROSCA / auto-renewal principles). Requires a verified
account before touching a subscription.
"""
from __future__ import annotations

from .. import pricing
from ..data_store import DataStore
from ..verification import VerificationState
from . import ToolResult


def _account_sub(store: DataStore, account_id: str, subscription_id: str | None):
    subs = store.subscriptions_for_account(account_id)
    if subscription_id:
        return next((s for s in subs if s["subscription_id"] == subscription_id), None)
    return subs[0] if subs else None


def cancel_subscription(
    store: DataStore, state: VerificationState, subscription_id: str | None = None
) -> ToolResult:
    if not state.verified or not state.account_id:
        return ToolResult(
            ok=False,
            speech="I can take care of that once your account is verified. Let's verify first.",
            code="sub_denied_unverified",
        )
    sub = _account_sub(store, state.account_id, subscription_id)
    if not sub:
        return ToolResult(ok=False, speech="I don't see an active subscription on your account.", code="sub_not_found")

    # Honor it immediately. No retention obstruction.
    sub["status"] = "cancelled"
    sub["auto_renew"] = False
    return ToolResult(
        ok=True,
        speech=(
            "No problem, I've cancelled that subscription effective now. It won't renew, and "
            "you'll get a confirmation by email. Anything else?"
        ),
        data={"subscription_id": sub["subscription_id"], "status": "cancelled"},
        code="sub_cancelled",
    )


def renew_subscription(
    store: DataStore, state: VerificationState, subscription_id: str | None = None
) -> ToolResult:
    if not state.verified or not state.account_id:
        return ToolResult(
            ok=False,
            speech="I can help renew once your account is verified. Let's verify first.",
            code="sub_denied_unverified",
        )
    sub = _account_sub(store, state.account_id, subscription_id)
    if not sub:
        return ToolResult(ok=False, speech="I don't see a subscription on your account to renew.", code="sub_not_found")

    price = pricing.format_money(sub["renewal_price_cents"])
    sub["status"] = "active"
    sub["auto_renew"] = True
    return ToolResult(
        ok=True,
        speech=(
            f"Your {sub['plan']} will renew for {price} on {sub['renewal_date'][:10]}. "
            f"{sub['renewal_terms']} I'll charge your card on file through the secure step at renewal. "
            "You can cancel anytime, no hassle. Anything else?"
        ),
        data={"subscription_id": sub["subscription_id"], "status": "active"},
        code="sub_renewed",
    )
