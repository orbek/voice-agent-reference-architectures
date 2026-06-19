# data/ — Synthetic data (no real cardholder data, ever)

Everything here is **fabricated**. The fictional operator is **Apex Live**, running the box
office for four venues including a resident team (Harbor City FC) with season subscriptions.

## Generate

```bash
python data/generate.py --seed 42
```

Generation is **deterministic**: the same seed produces byte-identical JSON. Output lands in
`data/synthetic/`.

## Files

| File | Contents |
|---|---|
| `venues.json` | Venues with parking/hours/bag-policy/**accessible-seating** info and **seat maps** (sections → tier → capacity). |
| `events.json` | Events referencing a venue, per-tier base prices (cents), refund policy id, purchase limit. |
| `fee_schedule.json` | **The pricing contract.** `mandatory` fees (always in the quote) vs `optional` add-ons (never auto-added). Powers all-in pricing. |
| `accounts.json` | Customer accounts. Payment references are **tokens** (`tok_<hex>`) — never a PAN. |
| `subscriptions.json` | Season memberships with renewal terms and auto-renew flags. |
| `orders.json` | Historical orders with seats + tickets (wallet-pass state for the re-issue flow). |
| `refund_policies.json` | Named published refund/exchange policies referenced by events. |
| `meta.json` | Operator, seed, and record counts. |

## The hard guarantee

The generator has **no code path** that can emit a 13–19 digit Luhn-valid number. Payment
references are opaque hex tokens. `eval/pan_scan.py` scans this directory too — the data itself
must contain **zero** card numbers.
