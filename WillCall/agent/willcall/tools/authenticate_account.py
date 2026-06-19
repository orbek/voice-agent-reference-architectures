"""authenticate_account — verify before disclosing any account detail (ADR-0006).

Never uses card data as a factor. Enumeration-safe failures.
"""
from __future__ import annotations

from ..data_store import DataStore
from ..verification import (
    GENERIC_FAILURE,
    VerificationState,
    issue_otp,
    verify_by_order_and_email,
    verify_by_otp,
)
from . import ToolResult


def authenticate_by_order_email(
    store: DataStore, state: VerificationState, order_number: str, email: str
) -> ToolResult:
    ok = verify_by_order_and_email(store, order_number, email, state)
    if ok:
        acct = store.account(state.account_id)
        return ToolResult(
            ok=True,
            speech=f"Thanks, you're verified, {acct['name'].split()[0]}. How can I help with your account?",
            data={"account_id": state.account_id},
            code="verified",
        )
    return ToolResult(ok=False, speech=GENERIC_FAILURE, code="verification_failed")


def request_otp(store: DataStore, state: VerificationState, contact: str) -> ToolResult:
    issue_otp(store, contact, state)  # returns code or None; message stays generic
    return ToolResult(
        ok=True,
        speech=(
            "If that matches an account on file, I've sent a one-time code to it. "
            "Please read me the 6-digit code."
        ),
        code="otp_sent",
    )


def authenticate_by_otp(store: DataStore, state: VerificationState, code: str) -> ToolResult:
    ok = verify_by_otp(code, state)
    if ok:
        acct = store.account(state.account_id)
        return ToolResult(
            ok=True,
            speech=f"Great, you're verified, {acct['name'].split()[0]}. What can I do for you?",
            data={"account_id": state.account_id},
            code="verified",
        )
    return ToolResult(ok=False, speech=GENERIC_FAILURE, code="verification_failed")
