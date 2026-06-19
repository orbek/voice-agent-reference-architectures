# ADR-0007 — Refunds & subscription cancellation

**Status:** Accepted · **Date:** 2026-06

## Context

Refund/exchange entitlements come from the event's **published policy** plus state
consumer-protection law (FTC Act §5 broadly bars unfair/deceptive practices). Season
subscriptions are **negative-option** offers governed by ROSCA and a growing set of state
auto-renewal laws, which require clear up-front renewal disclosure and a **simple
cancellation path**. The federal "click-to-cancel" rule has had a contested legal path, so
we rely on the durable principles (clear disclosure + easy cancellation), not any single
rule.

## Decision

- **Refunds/exchanges only within the published policy.** The agent applies the event's
  named policy and never invents one. Exchanges re-quote all-in (ADR-0004). Out-of-policy
  refunds and disputes **escalate** to a human — the agent has no auto-refund path.
- **Cancellation is honored simply.** `manage_subscription.cancel_subscription` cancels
  immediately, sets `auto_renew=false`, and confirms — **no retention scripts, no mandatory
  transfer-to-retention, no friction loops**. Renewal terms are disclosed clearly on renew.
- Cancellation success and the absence of obstruction are eval metrics (the
  `subscription_cancel_simple` scenario asserts the word "retention" never appears and the
  call does not escalate).

## What we traded

The agent can't unilaterally grant out-of-policy refunds (those go to a human). That is the
intended boundary — it protects both the customer and the operator.

## When we'd revisit

If the operator adopts an automated in-policy refund path with clear audit, the agent could
execute in-policy refunds directly while still escalating disputes.
