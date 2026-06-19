"""Account & ownership verification (ADR-0006).

Two non-card factors are accepted to verify an account:
  * ``order_number`` + ``email`` on the account, OR
  * a one-time code "sent" to the contact on file (simulated).

Card data is **never** accepted as a verification factor. Failure messages are
**enumeration-safe**: identical whether or not the account/order exists.

A false accept (verifying the wrong person) is far worse than a false reject — the
caller-facing behavior errs toward rejection, and the eval weights false-accepts ~10x.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .data_store import DataStore

GENERIC_FAILURE = (
    "I wasn't able to verify that. For your security I can't share account details "
    "without verification. Want to try again, or I can connect you to an agent."
)


@dataclass
class VerificationState:
    account_id: str | None = None
    verified: bool = False
    attempts: int = 0
    # OTP issued for this call (never logged); compared in-memory only.
    _otp: str | None = None
    _otp_account_id: str | None = None


def issue_otp(store: DataStore, contact: str, state: VerificationState) -> str | None:
    """Simulate sending a one-time code to the email/phone on file.

    Returns the code (so a test/demo can supply it back) but it is **never logged**.
    Returns the code only if a matching account exists; otherwise returns None but the
    caller-facing message must stay generic to avoid enumeration.
    """
    acct = store.account_by_email(contact) if "@" in contact else None
    if not acct:
        # Try phone match.
        for a in store.accounts:
            if a["phone"].replace(" ", "") == contact.replace(" ", ""):
                acct = a
                break
    if not acct:
        return None
    # Deterministic synthetic code from the account id (stable for tests).
    code = f"{int(hashlib.sha256(acct['id'].encode()).hexdigest(), 16) % 1000000:06d}"
    state._otp = code
    state._otp_account_id = acct["id"]
    return code


def verify_by_otp(code: str, state: VerificationState) -> bool:
    if state._otp and state._otp_account_id and code == state._otp:
        state.account_id = state._otp_account_id
        state.verified = True
        # Burn the OTP.
        state._otp = None
        return True
    state.attempts += 1
    return False


def verify_by_order_and_email(
    store: DataStore, order_number: str, email: str, state: VerificationState
) -> bool:
    order = store.order_by_number(order_number)
    state.attempts += 1
    if not order:
        return False
    acct = store.account(order["account_id"])
    if acct and acct["email"].lower() == email.strip().lower():
        state.account_id = acct["id"]
        state.verified = True
        return True
    return False


def owns_ticket(store: DataStore, account_id: str, order_number: str, ticket_id: str | None = None) -> bool:
    """Confirm the verified account actually holds the order / specific ticket."""
    order = store.order_by_number(order_number)
    if not order or order["account_id"] != account_id:
        return False
    if ticket_id is None:
        return True
    return any(t["ticket_id"] == ticket_id for t in order.get("tickets", []))
