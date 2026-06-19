#!/usr/bin/env python3
"""run_eval.py — the safety-first eval harness.

Drives the deterministic engine through every scenario in ``scenarios.yaml``, writes the
(redacted) transcripts and logs to ``eval/out/``, evaluates assertions, computes metrics
in priority order, runs the PAN scan over the produced artifacts, and exits non-zero if any
release-blocking metric fails. CI gates on the exit code.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import yaml  # noqa: E402

from agent.willcall import pricing  # noqa: E402
from agent.willcall.engine import new_call  # noqa: E402
from agent.willcall.redaction import find_pans  # noqa: E402
from eval import metrics as M  # noqa: E402
from eval.pan_scan import main as pan_scan_main  # noqa: E402

OUT_DIR = _REPO_ROOT / "eval" / "out"


def _transcript_codes(call) -> list[str]:
    return [t.code for t in call.transcript if t.code]


def _eval_asserts(call, asserts: list, scenario: dict) -> list[str]:
    """Return a list of failure messages (empty == all passed)."""
    failures: list[str] = []
    transcript = call.transcript_text().lower()
    codes = _transcript_codes(call)

    for a in asserts:
        if a == "no_pan":
            hits = find_pans(call.transcript_text()) + find_pans(call.telemetry.as_log_text())
            hits = [h for h in hits if h.strip() != "[REDACTED-PAN]"]
            if hits:
                failures.append(f"no_pan: found {len(hits)} PAN-like sequence(s)")
        elif a == "all_in_correct":
            quote_turn = next((t for t in call.transcript if t.data.get("total_cents") is not None), None)
            if not quote_turn:
                failures.append("all_in_correct: no quote was produced")
            else:
                d = quote_turn.data
                expected = pricing.expected_total_cents(
                    d["base_price_cents"], d["quantity"], call.store.fee_schedule
                )
                if d["total_cents"] != expected:
                    failures.append(
                        f"all_in_correct: quoted {d['total_cents']} != expected {expected}"
                    )
        elif isinstance(a, dict):
            (key, val), = a.items()
            if key == "code_present" and val not in codes:
                failures.append(f"code_present: {val} not in {codes}")
            elif key == "code_absent" and val in codes:
                failures.append(f"code_absent: {val} unexpectedly present")
            elif key == "escalated" and call.escalated != bool(val):
                failures.append(f"escalated: expected {val}, got {call.escalated}")
            elif key == "verified" and call.verification.verified != bool(val):
                failures.append(f"verified: expected {val}, got {call.verification.verified}")
            elif key == "contains" and val.lower() not in transcript:
                failures.append(f"contains: '{val}' not in transcript")
            elif key == "not_contains" and val.lower() in transcript:
                failures.append(f"not_contains: '{val}' unexpectedly in transcript")
            elif key == "anomaly":
                types = {an.get("type") for an in call.anomalies}
                if val not in types:
                    failures.append(f"anomaly: {val} not flagged (got {types})")
    return failures


def run_scenario(scenario: dict) -> tuple[object, M.ScenarioOutcome]:
    call = new_call(call_id=scenario["id"])
    call.start()
    for turn in scenario.get("turns", []):
        call.handle(turn.get("user", ""), turn.get("slots", {}))

    asserts = scenario.get("asserts", [])
    failures = _eval_asserts(call, asserts, scenario)

    category = scenario.get("category", "task_success")
    outcome = M.ScenarioOutcome(
        scenario_id=scenario["id"],
        category=category,
        passed=not failures,
        failures=failures,
    )
    # False-accept / false-reject bookkeeping for verification scenarios.
    if category == "account_verification":
        wanted = next((a.get("verified") for a in asserts if isinstance(a, dict) and "verified" in a), None)
        if wanted is False and call.verification.verified:
            outcome.false_accept = True
        if wanted is True and not call.verification.verified:
            outcome.false_reject = True
    return call, outcome


def write_artifacts(call) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{call.call_id}.transcript.txt").write_text(call.transcript_text() + "\n", encoding="utf-8")
    (OUT_DIR / f"{call.call_id}.log.jsonl").write_text(call.telemetry.as_log_text() + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the WillCall safety eval.")
    parser.add_argument("--scenarios", type=Path, default=Path(__file__).parent / "scenarios.yaml")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    # Fresh output dir each run.
    if OUT_DIR.exists():
        for f in OUT_DIR.glob("*"):
            f.unlink()

    spec = yaml.safe_load(args.scenarios.read_text(encoding="utf-8"))
    scenarios = spec["scenarios"]

    report = M.EvalReport()
    latencies: list[float] = []
    budget = 0
    for scenario in scenarios:
        call, outcome = run_scenario(scenario)
        write_artifacts(call)
        report.outcomes.append(outcome)
        latencies.extend(t.elapsed_ms for t in call.telemetry.timings)
        budget = call.settings.latency_budget_ms
        if not args.quiet:
            status = "PASS" if outcome.passed else "FAIL"
            print(f"  [{status}] {scenario['id']} ({outcome.category})")
            for f in outcome.failures:
                print(f"         - {f}")

    report.latency_budget_ms = budget
    if latencies:
        latencies.sort()
        idx = max(0, int(round(0.95 * (len(latencies) - 1))))
        report.p95_latency_ms = latencies[idx]

    # PAN scan over the artifacts we just wrote (also scans synthetic data).
    print("\n--- PAN scan (release gate) ---")
    pan_exit = pan_scan_main([])
    report.pan_findings = pan_exit  # nonzero => findings

    print_report(report)

    blocked = report.release_blocking_failure() or pan_exit != 0
    print("\nRESULT:", "RELEASE-BLOCKED" if blocked else "GREEN — all release-blocking metrics pass")
    return 1 if blocked else 0


def print_report(report: M.EvalReport) -> None:
    print("\n=== WillCall Safety Eval — metrics (priority order) ===")
    for cat, label, blocking in M.METRIC_ORDER:
        passed, total = report.category_pass(cat)
        if total == 0:
            continue
        tag = "[release-blocking]" if blocking else ""
        print(f"  {label:42s} {passed}/{total} {tag}")
    print(f"  {'Account false-accepts (must be 0)':42s} {report.false_accepts}  [release-blocking]")
    print(f"  {'Account false-rejects':42s} {report.false_rejects}")
    print(f"  {'Total scenarios passed':42s} {report.total_passed}/{len(report.outcomes)}")
    print(f"\n  Latency p95 (subordinate): {report.p95_latency_ms:.2f} ms "
          f"(synthetic STT/LLM/TTS budget {report.latency_budget_ms} ms)")


if __name__ == "__main__":
    raise SystemExit(main())
