"""Tests for the descoped payment boundary (ADR-0002) — no PAN path exists."""
import pytest

from payment.descoped_capture import PanLeakError, capture_payment, default_vault
from payment.tokens import mint_token


def test_capture_returns_token_not_pan():
    res = capture_payment("ord_test_1", 29085)
    assert res.success
    assert res.token.startswith("tok_")
    # The token is not a digit run and cannot be a PAN.
    assert not res.token[4:].isdigit()


def test_capture_is_deterministic():
    a = capture_payment("ord_det", 1000)
    b = capture_payment("ord_det", 1000)
    assert a.token == b.token


def test_capture_rejects_pan_input():
    # The boundary is a tripwire: a PAN-like order ref must raise, not be processed.
    with pytest.raises(PanLeakError):
        capture_payment("4111 1111 1111 1111", 1000)


def test_decline_does_not_charge():
    res = capture_payment("ord_decline", 1000, simulate_decline=True)
    assert not res.success
    assert res.outcome == "declined"
    assert res.token is None


def test_zero_amount_errors():
    res = capture_payment("ord_zero", 0)
    assert not res.success
    assert res.outcome == "error"


def test_token_stored_in_vault():
    vault = default_vault()
    res = capture_payment("ord_vault", 500, vault=vault)
    assert vault.get(res.token) is not None
    assert vault.for_order("ord_vault").token == res.token


def test_minted_token_never_luhn_pan():
    from agent.willcall.redaction import contains_pan

    tok = mint_token("ord_x", "nonce123")
    assert not contains_pan(tok.token)
