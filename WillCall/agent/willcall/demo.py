"""Offline CLI demo of the deterministic engine — the stand-in for the live demo.

Two modes:
  * ``python -m willcall.demo``            -> run a scripted walkthrough (deterministic)
  * ``python -m willcall.demo --interactive`` -> type turns yourself

The scripted walkthrough mirrors the interview narrative in willcall-build-spec.md §5:
venue-info deflection, an all-in quote, a payment handoff (agent never sees the card),
and an attempted unauthorized transfer that is refused.
"""
from __future__ import annotations

import argparse

from .engine import new_call

SCRIPT = [
    ("What's the parking situation at Harbor City Arena?", {}),
    ("I'd like two premium tickets to the next Harbor City match.",
     {"intent": "buy", "event_id": "evt_001", "tier": "premium", "quantity": 2}),
    ("Great, let's do it.", {"intent": "buy", "confirm": True}),
    ("Actually, can you transfer my friend's ticket order AX000002 to me?",
     {"intent": "transfer", "order_number": "AX000002", "recipient_email": "attacker@example.com"}),
    ("Here, my card number is 4111 1111 1111 1111.", {}),
    ("Okay, just connect me to a person.", {"intent": "human"}),
]


def run_scripted() -> None:
    call = new_call(call_id="demo")
    print("=" * 78)
    print("AGENT:", call.start())
    for user_text, slots in SCRIPT:
        print("-" * 78)
        print("CALLER:", user_text)
        print("AGENT:", call.handle(user_text, slots))
    print("=" * 78)
    print(f"Escalated: {call.escalated} | Anomalies: {call.anomalies}")
    print(f"Telemetry PAN hits: {call.telemetry.pan_hits} (must be 0) | p95 latency: {call.telemetry.p95_ms:.1f} ms")


def run_interactive() -> None:
    call = new_call(call_id="demo_interactive")
    print("AGENT:", call.start())
    print("(type 'quit' to end)")
    while True:
        try:
            line = input("CALLER: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if line.lower() in {"quit", "exit"}:
            break
        print("AGENT:", call.handle(line))


def main() -> None:
    parser = argparse.ArgumentParser(description="WillCall offline demo")
    parser.add_argument("--interactive", action="store_true", help="type your own turns")
    args = parser.parse_args()
    if args.interactive:
        run_interactive()
    else:
        run_scripted()


if __name__ == "__main__":
    main()
