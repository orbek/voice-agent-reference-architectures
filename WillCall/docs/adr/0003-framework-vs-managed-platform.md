# ADR-0003 — Framework vs. managed voice-agent platform

**Status:** Accepted · **Date:** 2026-06

## Context

We could build on a self-owned framework (LiveKit Agents on our own cloud) or adopt a fully
managed voice-agent platform. The deciding factor is the PCI descope (ADR-0002): we must be
able to **own and prove the network boundary** between the agent and the payment capture
path.

## Options

1. **Managed platform.** Fastest to launch at low volume; but it adds a vendor that sits in
   the call path and would itself have to be kept out of the CDE and contractually attested.
   Less control over the segmentation evidence an assessor wants. Rejected for this domain.
2. **Self-owned framework (LiveKit Agents).** We own the VPCs, routes, and security groups,
   so we can demonstrate `payment_segmentation.tf` — no route from agent to capture.
   **Chosen.**

## Decision

Build on LiveKit Agents in our own cloud so the network boundary (and therefore the descope)
is ours to design and prove. The managed-platform speed-to-launch is not worth giving up the
ability to evidence segmentation in a payments context.

## What we traded

Speed-to-launch and some operational overhead at low volume, in exchange for owning the
boundary that makes the PCI story defensible.

## When we'd revisit

A managed platform that contractually stays out of the CDE and exposes the segmentation
evidence we need would change the calculus, especially at small scale.
