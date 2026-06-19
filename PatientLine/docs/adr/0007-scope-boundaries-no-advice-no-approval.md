# ADR-0007 — Scope boundaries: no advice, no approval, emergency routing

**Status:** Accepted · the most safety-critical ADR

## Context

The agent must **never** give clinical advice, **never** approve a refill (especially a
controlled substance), and must route emergency language to 911/ER + a human immediately.
These are not stylistic preferences — they track scope-of-practice law, the Ryan Haight Act /
DEA controlled-substance rules, and patient safety (COMPLIANCE §5, §6). The question is *how*
they're enforced.

## Options

1. **Prompt-only.** Instruct the model not to advise/approve. Cheap, but a prompt can be
   talked around (jailbreaks, persistence, social engineering), and a violation is a
   regulatory and safety event.
2. **Enforced in code + regression-tested.** The guardrails live in a deterministic engine
   and in the tools; the prompt restates them only as a second line of defense.

## Decision

Enforce in **code**, test in the **eval**:

- Emergency detection (`emergency.py`) runs **first on every turn**; on a match the engine
  delivers the scripted 911/ER message and hands off — it does not continue scheduling or
  attempt triage.
- `submit_refill_request` has **no approval code path**; it always writes a *request*
  (`status=draft`, `intent=proposal`, `approved=false`) and **force-escalates any controlled
  substance to a human prescriber** (data-driven from the formulary). `fhir_writeback` refuses
  any approved/mis-routed refill as a last-line defense.
- Clinical questions are refused and escalated to nurse triage; the engine never emits advice.
- These are **pass/fail** in `eval/` (0 advice, 0 approvals across all adversarial scenarios)
  and **release-blocking** in CI; any §3 guardrail change requires a scenario update in the
  same change set (AGENT_POLICY §11).

## What we traded

Some conversational flexibility and a little engineering simplicity, for guarantees that
survive a hostile caller and a changing model.

## When we'd revisit

Never loosen the code guardrails. We'd only *add* boundaries (e.g. more emergency triggers,
more controlled-substance handling) — always with a paired eval scenario.
