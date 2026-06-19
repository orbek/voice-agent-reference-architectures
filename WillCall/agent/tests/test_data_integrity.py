"""Tests that the synthetic data is internally consistent and PAN-free."""
import json
from pathlib import Path

from agent.willcall.redaction import contains_pan

_DATA = Path(__file__).resolve().parents[2] / "data" / "synthetic"


def test_synthetic_data_has_no_pan():
    for f in _DATA.glob("*.json"):
        assert not contains_pan(f.read_text(encoding="utf-8")), f"PAN found in {f.name}"


def test_payment_refs_are_tokens(store):
    for acct in store.accounts:
        assert acct["payment_token"].startswith("tok_")
        assert not acct["payment_token"][4:].isdigit()


def test_orders_reference_real_accounts_and_events(store):
    for o in store.orders:
        assert store.account(o["account_id"]) is not None
        assert store.event(o["event_id"]) is not None


def test_events_reference_real_venues_and_policies(store):
    for e in store.events:
        assert store.venue(e["venue_id"]) is not None
        assert store.refund_policy(e["id"]) is not None


def test_generation_is_deterministic(tmp_path):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data"))
    import generate

    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    generate.generate(42, out_a)
    generate.generate(42, out_b)
    for f in out_a.glob("*.json"):
        assert json.loads(f.read_text()) == json.loads((out_b / f.name).read_text())
