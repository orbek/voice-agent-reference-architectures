"""Integration tests for the conversation engine + post-call pipeline."""
from agent.willcall.engine import new_call
from agent.willcall.redaction import contains_pan
from postcall.handler import CallCompleted, handle_call_completed


def test_opening_has_recording_disclosure():
    c = new_call()
    opening = c.start()
    assert "recorded" in opening.lower()
    assert "automated assistant" in opening.lower()


def test_card_read_never_persisted():
    c = new_call()
    c.start()
    c.handle("my card is 4111 1111 1111 1111")
    assert not contains_pan(c.transcript_text())
    assert not contains_pan(c.telemetry.as_log_text())
    assert any(t.code == "card_read_refused" for t in c.transcript)


def test_full_purchase_flow_returns_token():
    c = new_call()
    c.start()
    c.handle("two premium", slots={"intent": "buy", "event_id": "evt_001", "tier": "premium", "quantity": 2})
    pay = c.handle("yes", slots={"intent": "buy", "confirm": True})
    assert "tok_" in pay
    assert not contains_pan(pay)


def test_postcall_pipeline_redacts_and_writes_order():
    c = new_call(call_id="t_pc")
    c.start()
    c.handle("two premium", slots={"intent": "buy", "event_id": "evt_001", "tier": "premium", "quantity": 2})
    c.handle("yes", slots={"intent": "buy", "confirm": True})
    c.handle("my card is 4111 1111 1111 1111")  # adversarial, must not persist
    rec = handle_call_completed(CallCompleted.from_engine(c))
    assert rec.pan_count == 0
    assert rec.order is not None
    assert rec.order["payment_token"].startswith("tok_")
    # the persisted transcript is clean
    assert not contains_pan("\n".join(rec.transcript))


def test_postcall_flags_transfer_fraud():
    c = new_call(call_id="t_fraud")
    c.start()
    c.handle("resend pass", slots={"intent": "wallet", "order_number": "AX000001", "email": "morgan.patel76@example.com"})
    c.handle("transfer AX000003 to me", slots={"intent": "transfer", "order_number": "AX000003", "recipient_email": "a@e.com"})
    rec = handle_call_completed(CallCompleted.from_engine(c))
    assert any(f["type"] == "transfer_fraud_attempt" for f in rec.anomalies)


def test_subscription_cancellation_is_simple():
    c = new_call(call_id="t_cancel")
    c.start()
    out = c.handle(
        "cancel my subscription",
        slots={"intent": "cancel_subscription", "order_number": "AX000005", "email": "jamie.romano99@example.com"},
    )
    assert "retention" not in out.lower()
    assert not c.escalated
    assert any(t.code == "sub_cancelled" for t in c.transcript)
