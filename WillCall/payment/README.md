# payment/ — The descoped capture boundary

This is the single most important design decision in WillCall (ADR-0002). The agent has
**no path** to see, hear, store, or transmit a card number. When money must move, the
caller is transferred into a **channel-separated / DTMF** capture path and the agent gets
back only a **token**.

## What's here (a reference stub)

| File | Role |
|---|---|
| `descoped_capture.py` | Simulates the capture path. `capture_payment(order_ref, amount_cents)` accepts **no card fields** and returns a `PaymentResult` with a token + outcome. It **raises `PanLeakError`** if any input resembles a card number — an active tripwire encoding "no PAN path exists." |
| `tokens.py` | Token minting and an in-memory `TokenVault`. Tokens are `tok_<hex>` — not digit runs, never Luhn-valid, never card-derived. Card-on-file = a token. |

## How a real deployment differs

In production the capture is **delegated to a PCI-validated provider** (the caller keys
the card on their phone keypad with DTMF suppression, or the audio path is split off
entirely). The provider performs capture under its own attestation and returns a token to
us via a server-to-server callback. We store **only the token**.

This is what collapses scope from **SAQ D (≈329 controls)** to **SAQ A (≈22 controls)**:
the LLM, the transcript store, the model provider, the logs, and the agent's network all
sit **outside** the cardholder data environment because the PAN never enters any of them.

See `COMPLIANCE.md` §1 and `infra/terraform/payment_segmentation.tf` for the network
evidence: the capture service lives in its own segment with no route from the agent subnet.

> Synthetic only. This stub never generates or processes a real or realistic PAN. Do not
> connect it to a real processor.
