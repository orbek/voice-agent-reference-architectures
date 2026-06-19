# ADR-0004 — All-in pricing by construction

**Status:** Accepted · **Date:** 2026-06

## Context

The FTC's Rule on Unfair or Deceptive Fees (16 C.F.R. Part 464, effective 2025-05-12)
prohibits bait-and-switch / "drip" pricing. A covered business must disclose the **total
price** — the maximum total of all mandatory fees — clearly, conspicuously, and most
prominently, and must distinguish mandatory from optional charges. It applies to **all**
live-event ticket sellers including the secondary/resale market, with no size exemptions.
Civil penalties exceed $50,000 per violation; a major resale platform paid $10M over exactly
this kind of fee-hiding.

A prompt that says "always quote the total" is not enough — prompts drift, and a single
"the base price is $X, plus fees" sentence is a violation.

## Options

1. **Prompt the model to always quote all-in.** Non-deterministic; one slip is a violation.
   Rejected as the primary control.
2. **Compute fees in the tool but let the model assemble the sentence.** The model could
   still surface a base price. Rejected.
3. **A single pricing calculator whose only public output is an all-in total.** The agent
   has no path to obtain a bare base price to speak. **Chosen.**

## Decision

All pricing flows through `agent/willcall/pricing.py`. Its public return type, `AllInQuote`,
leads with `total_cents` (every mandatory fee included) and `describe()` always says "the
all-in total … including all mandatory fees." Optional add-ons are surfaced but never folded
into the total unless the caller explicitly opts in. Exchange re-quotes use the same
calculator (the rule covers secondary/exchange quotes too). The eval recomputes the expected
total independently (`expected_total_cents`) and asserts equality across every scenario,
including a fee-drip trap where the caller asks for the base price before fees.

## What we traded

Nothing real — it is strictly safer and simpler than letting the model do arithmetic. The
only cost is that "just the base price" is intentionally not answerable, which is the point.

## When we'd revisit

If the fee schedule grows compounding or jurisdiction-specific rules, the calculator gains
rules — but the single-source-of-truth, all-in-only contract does not change.
