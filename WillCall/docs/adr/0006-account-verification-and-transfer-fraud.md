# ADR-0006 — Account verification & transfer fraud

**Status:** Accepted · **Date:** 2026-06

## Context

Ticket transfer/resale is a prime account-takeover and fraud vector: a wrong transfer is a
stolen ticket and a likely chargeback. We must verify account ownership before disclosing
order details, and verify **ticket ownership** before any transfer — while never using card
data as a factor (that would defeat ADR-0002).

## Decision

Two non-card verification factors (`verification.py`):
- `order_number` + `email` on the account, **or**
- a one-time code "sent" to the contact on file (the code is compared in memory and **never
  logged**).

Gates:
- **No account detail** is disclosed before verification.
- **No transfer** unless the verified account actually owns the order/ticket
  (`owns_ticket`). The `transfer_ticket` tool enforces both gates in code, independent of
  the prompt.

**Error weighting:** a false accept (verifying or transferring to the wrong person) is far
worse than a false reject. The eval treats **any** account false-accept as a release block
and weights it ~10× a false-reject. Failure messages are **enumeration-safe** (identical
whether or not the account/order exists). A verified-but-not-owner transfer attempt is
denied, escalated, and flagged as a `transfer_ownership_mismatch` anomaly for the fraud
queue.

## What we traded

Occasionally rejecting a legitimate caller who can't complete a factor (they get a clean path
to a human) in exchange for driving account-takeover to the floor.

## When we'd revisit

Adding step-up factors (device signals, knowledge-based) if fraud patterns shift — always
keeping card data out of the factor set.
