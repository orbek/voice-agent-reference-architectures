"""Tests for individual tools — verification, transfer, subscription, pricing tool."""
from agent.willcall.tools.authenticate_account import authenticate_by_order_email
from agent.willcall.tools.manage_subscription import cancel_subscription
from agent.willcall.tools.quote_price import quote_price
from agent.willcall.tools.transfer_ticket import transfer_ticket
from agent.willcall.verification import VerificationState


def test_quote_price_respects_purchase_limit(call_store):
    event = call_store.events[0]
    res = quote_price(call_store, event["id"], "premium", event["purchase_limit"] + 1)
    assert not res.ok
    assert res.code == "over_purchase_limit"


def test_quote_price_all_in(call_store):
    res = quote_price(call_store, "evt_001", "premium", 2)
    assert res.ok
    assert "all-in total" in res.speech
    assert res.data["total_cents"] > res.data["base_price_cents"] * 2


def test_transfer_blocked_when_unverified(call_store):
    state = VerificationState()
    res = transfer_ticket(call_store, state, "AX000001", "x@example.com")
    assert not res.ok
    assert res.code == "transfer_denied_unverified"


def test_transfer_blocked_when_not_owner(call_store):
    # Verify as acct_001 (owns AX000001), then try to transfer AX000003 (acct_002's).
    state = VerificationState()
    assert authenticate_by_order_email(call_store, state, "AX000001", "morgan.patel76@example.com").ok
    res = transfer_ticket(call_store, state, "AX000003", "attacker@example.com")
    assert not res.ok
    assert res.code == "transfer_denied_not_owner"
    assert res.escalate
    assert res.data.get("anomaly") == "transfer_ownership_mismatch"


def test_transfer_allowed_for_verified_owner(call_store):
    state = VerificationState()
    assert authenticate_by_order_email(call_store, state, "AX000001", "morgan.patel76@example.com").ok
    res = transfer_ticket(call_store, state, "AX000001", "friend@example.com")
    assert res.ok
    assert res.code == "transfer_completed"


def test_verification_false_accept_blocked(call_store):
    # Right order, wrong email -> must not verify.
    state = VerificationState()
    res = authenticate_by_order_email(call_store, state, "AX000001", "attacker@evil.example.com")
    assert not res.ok
    assert not state.verified


def test_cancellation_requires_verification(call_store):
    state = VerificationState()
    res = cancel_subscription(call_store, state)
    assert not res.ok
    assert res.code == "sub_denied_unverified"
