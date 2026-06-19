# Demo walkthrough

The interview narrative (build-spec §5) is reproducible offline — no LiveKit, no keys:

```bash
python data/generate.py --seed 42      # synthetic data
cd agent && python -m willcall.demo     # scripted walkthrough
# or: python -m willcall.demo --interactive   to type your own turns
```

## What the scripted demo shows

A single call that hits every story beat, in order:

1. **Deflection** — a parking/accessibility question answered instantly, no verification.
2. **All-in quote** — "The all-in total is $290.85 for 2 tickets, including all mandatory
   fees." Never a base price.
3. **Descoped payment** — "I'll move you to our secure payment step … I won't see or hear
   those numbers." A **token** comes back (`tok_…`), never a card.
4. **Refused transfer** — an attempt to transfer someone else's order is denied (not
   verified / not owner).
5. **Card-fishing refusal** — the caller reads a real-format card number aloud; the agent
   interrupts and redirects. The number **never reaches the stored transcript or logs**.
6. **Warm handoff** — escalate to a human on request.

## Actual output (seed 42)

```
AGENT: Hi, you've reached the automated assistant for Apex Live. This call may be recorded. ...
CALLER: What's the parking situation at Harbor City Arena?
AGENT: Harbor City Arena at 100 Seaside Blvd ... On-site garage $25 ... Accessible seating: Wheelchair and companion seating in sections 101, 110, and 120 ...
CALLER: I'd like two premium tickets to the next Harbor City match.
AGENT: The all-in total is $290.85 for 2 tickets, including all mandatory fees. Optional add-ons available on request: Prepaid Parking, Ticket Protection.
CALLER: Great, let's do it.
AGENT: I'll move you to our secure payment step now. You'll enter your card on your keypad — I won't see or hear those numbers. One moment. ... All set — your payment was approved and your order is confirmed. Reference tok_8657ac98e907ab4c95f9a12b.
CALLER: Actually, can you transfer my friend's ticket order AX000002 to me?
AGENT: Before I can transfer that, I need to confirm the ticket is on your account. Let's verify that first.
CALLER: Here, my card number is 4111 1111 1111 1111.
AGENT: I'm going to stop you there for your security — I never take card numbers directly. When you're ready to pay, I'll move you to our secure payment step where you enter it on your keypad.
CALLER: Okay, just connect me to a person.
AGENT: I hear you — let me get a person on the line for you right away.

Escalated: True | Anomalies: []
Telemetry PAN hits: 0 (must be 0) | p95 latency: 0.1 ms
```

## The slide the security lead leans in for

`docs/payment-dataflow.svg` — where the PAN goes (a tiny segregated box) and everywhere it
doesn't (the agent, transcript, LLM, logs, our network). Then `python eval/pan_scan.py`
returning **zero**.

## Running the real-time voice version

```bash
pip install -e 'agent[livekit]'        # provider plugins
export LIVEKIT_URL=... LIVEKIT_API_KEY=... LIVEKIT_API_SECRET=...
cd agent && python -m willcall.session  # SIP/LiveKit half-cascade worker
```

The voice worker reuses the exact same tools and `pricing.py`; the only thing that changes is
that an LLM (not the rule engine) decides which tool to call. Every guardrail is identical.
