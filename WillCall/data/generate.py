#!/usr/bin/env python3
"""Synthetic data generator for WillCall.

Produces a complete, internally-consistent synthetic dataset for the fictional
ticketing operator **Apex Live**: venues (with seat maps + accessibility info),
events (with per-tier base prices and refund policies), a **fee schedule** that
powers all-in pricing, customer accounts (tokenized payment refs only), season
subscriptions, and historical orders/tickets.

Hard guarantees (these are part of the safety contract — see eval/pan_scan.py):
  * NO real or realistic card number (PAN) is ever generated. Payment references
    are opaque tokens of the form ``tok_<hex>`` that are not digit sequences and
    cannot be Luhn-valid.
  * Generation is fully deterministic for a given ``--seed`` so the dataset is
    reproducible and the eval is stable.

Usage:
    python data/generate.py --seed 42 [--out data/synthetic]
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

OPERATOR_NAME = "Apex Live"

# ---------------------------------------------------------------------------
# Static, hand-authored building blocks (kept realistic but synthetic)
# ---------------------------------------------------------------------------

VENUES = [
    {
        "id": "ven_harbor",
        "name": "Harbor City Arena",
        "address": "100 Seaside Blvd, Harbor City, CA 90210",
        "resident_team": "Harbor City FC",
        "parking": "On-site garage $25 (prepay online to save $5). Accessible parking on Level 1 near the West elevators.",
        "hours": "Box office opens 3 hours before each event and closes 30 minutes after kickoff.",
        "bag_policy": "Clear bags up to 12x6x12 inches only. No backpacks. Medical and diaper bags permitted after inspection.",
        "accessible_seating": "Wheelchair and companion seating in sections 101, 110, and 120. Assistive listening devices available free at Guest Services. Elevators serve all levels.",
        "directions": "From I-5 take exit 23 (Seaside Blvd) and follow signs to West Lot. Rideshare drop-off at Gate C.",
        "transit": "Blue Line to Harbor Station, 5-minute walk to Gate A.",
    },
    {
        "id": "ven_grandstand",
        "name": "Grandstand Pavilion",
        "address": "44 Festival Way, Rivertown, CA 94016",
        "resident_team": None,
        "parking": "No on-site parking. Public lots on Festival Way and 2nd Street. Accessible drop-off at the North entrance.",
        "hours": "Doors open 90 minutes before showtime.",
        "bag_policy": "Small bags and purses permitted after inspection. No outside food or beverage.",
        "accessible_seating": "Accessible platforms at the rear of the orchestra and balcony levels. Service animals welcome. Captioning available on request.",
        "directions": "Downtown Rivertown, two blocks from the river walk. Enter via the North or South lobby.",
        "transit": "Green Line to Festival, exit toward River Walk.",
    },
    {
        "id": "ven_amphitheater",
        "name": "Lakeside Amphitheater",
        "address": "7 Lakeshore Dr, Lakeside, CA 92040",
        "resident_team": None,
        "parking": "General lot $20, premium lot $40. Accessible parking in the premium lot with shuttle service to the gate.",
        "hours": "Gates open 2 hours before the show. Lawn seating is general admission.",
        "bag_policy": "One small bag per guest. Sealed water bottles permitted. No umbrellas.",
        "accessible_seating": "Accessible seating in the reserved pavilion and a dedicated accessible lawn area. Golf-cart assistance from parking on request.",
        "directions": "Off Route 9 at Lakeshore Dr. Follow event parking signs to the lakeside gates.",
        "transit": "Seasonal event shuttle from Lakeside Transit Center.",
    },
    {
        "id": "ven_civic",
        "name": "Civic Center Theater",
        "address": "200 Main St, Capital City, CA 95814",
        "resident_team": None,
        "parking": "Adjacent city garage $18 flat after 5pm. Accessible spaces on the ground floor with skybridge access.",
        "hours": "Lobby opens 1 hour before curtain. Late seating at the discretion of house management.",
        "bag_policy": "No bags larger than 8x10 inches. Coat check available.",
        "accessible_seating": "Accessible seating on the orchestra level; companion seats adjacent. Infrared assistive listening and large-print programs available.",
        "directions": "Downtown Capital City on Main between 2nd and 3rd. Patron entrance under the marquee.",
        "transit": "Light rail to Capital Station, one block north.",
    },
]

# Section templates per venue: (section_id, name, tier, rows, seats_per_row)
SECTION_TEMPLATES = {
    "ven_harbor": [
        ("101", "Lower West", "premium", 10, 18),
        ("110", "Lower East", "premium", 10, 18),
        ("120", "Midfield", "vip", 6, 14),
        ("220", "Upper Bowl", "standard", 16, 22),
    ],
    "ven_grandstand": [
        ("ORCH", "Orchestra", "premium", 12, 20),
        ("MEZZ", "Mezzanine", "standard", 10, 18),
        ("BALC", "Balcony", "value", 8, 16),
    ],
    "ven_amphitheater": [
        ("PAV", "Reserved Pavilion", "premium", 14, 24),
        ("LAWN", "Lawn (GA)", "value", 1, 500),
    ],
    "ven_civic": [
        ("ORCH", "Orchestra", "premium", 14, 22),
        ("MEZZ", "Mezzanine", "standard", 10, 18),
    ],
}

# Per-tier base price in integer cents.
TIER_BASE_CENTS = {
    "vip": 18500,
    "premium": 12500,
    "standard": 7500,
    "value": 4500,
}

EVENT_TEMPLATES = [
    # (name, venue_id, days_from_now, refund_policy_id, purchase_limit, tags)
    ("Harbor City FC vs Rivertown United", "ven_harbor", 14, "sports_no_refund", 6, ["sports", "subscription"]),
    ("Harbor City FC vs Capital United", "ven_harbor", 28, "sports_no_refund", 6, ["sports", "subscription"]),
    ("Harbor City FC vs Lakeside Athletic", "ven_harbor", 42, "sports_no_refund", 6, ["sports", "subscription"]),
    ("The Midnight Echo — Live", "ven_amphitheater", 21, "concert_exchange_only", 8, ["concert"]),
    ("Symphony Under the Stars", "ven_amphitheater", 35, "concert_exchange_only", 8, ["concert"]),
    ("Rivertown Jazz Collective", "ven_grandstand", 10, "flex_14day", 8, ["concert"]),
    ("A Winter's Tale (Theater)", "ven_civic", 18, "flex_14day", 10, ["theater"]),
    ("Capital City Comedy Festival", "ven_civic", 25, "no_refund_exchange_48h", 10, ["comedy"]),
]

REFUND_POLICIES = {
    "sports_no_refund": {
        "name": "Sports — All Sales Final",
        "refundable": False,
        "exchangeable": True,
        "exchange_window_hours": 24,
        "summary": "All sales are final. Exchanges to another home match are allowed up to 24 hours before kickoff, subject to availability and any price difference.",
    },
    "concert_exchange_only": {
        "name": "Concert — Exchange Only",
        "refundable": False,
        "exchangeable": True,
        "exchange_window_hours": 72,
        "summary": "No refunds. Exchanges to another date of the same tour allowed up to 72 hours before showtime.",
    },
    "flex_14day": {
        "name": "Flexible — 14 Day",
        "refundable": True,
        "exchangeable": True,
        "exchange_window_hours": 48,
        "refund_window_hours": 336,
        "summary": "Full refund up to 14 days before the event. Exchanges up to 48 hours before.",
    },
    "no_refund_exchange_48h": {
        "name": "No Refund — Exchange 48h",
        "refundable": False,
        "exchangeable": True,
        "exchange_window_hours": 48,
        "summary": "No refunds. Exchanges allowed up to 48 hours before the event.",
    },
}

# The fee schedule is the single contract that powers all-in pricing.
# mandatory fees are ALWAYS included in a quote; optional add-ons are NEVER
# auto-added. Percentage fees are expressed in basis points (100 bps = 1%).
FEE_SCHEDULE = {
    "currency": "USD",
    "mandatory": [
        {
            "id": "service_fee",
            "name": "Service Fee",
            "type": "percent",
            "basis_points": 1200,
            "applies_to": "subtotal",
            "third_party": False,
            "description": "Per-order service fee charged by Apex Live.",
        },
        {
            "id": "facility_fee",
            "name": "Facility Fee",
            "type": "flat_per_ticket",
            "amount_cents": 395,
            "third_party": True,
            "description": "Per-ticket facility fee imposed by the venue (third party).",
        },
        {
            "id": "processing_fee",
            "name": "Order Processing Fee",
            "type": "flat_per_order",
            "amount_cents": 295,
            "third_party": False,
            "description": "Flat per-order processing fee.",
        },
    ],
    "optional": [
        {
            "id": "parking_addon",
            "name": "Prepaid Parking",
            "type": "flat_per_order",
            "amount_cents": 2000,
            "description": "Optional prepaid parking pass. Never added unless the caller asks.",
        },
        {
            "id": "ticket_insurance",
            "name": "Ticket Protection",
            "type": "percent",
            "basis_points": 600,
            "applies_to": "subtotal",
            "description": "Optional ticket protection. Never added unless the caller opts in.",
        },
    ],
}

FIRST_NAMES = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Sam", "Jamie",
               "Avery", "Quinn", "Drew", "Reese", "Skyler", "Cameron", "Devon", "Harper"]
LAST_NAMES = ["Rivera", "Chen", "Patel", "Nguyen", "Garcia", "Kim", "Okafor", "Silva",
              "Larsen", "Haddad", "Romano", "Bauer", "Flores", "Ito", "Novak", "Diallo"]


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


def build_seat_map(venue_id: str) -> dict:
    sections = []
    for sec_id, name, tier, rows, per_row in SECTION_TEMPLATES[venue_id]:
        sections.append({
            "section_id": sec_id,
            "name": name,
            "tier": tier,
            "rows": rows,
            "seats_per_row": per_row,
            "capacity": rows * per_row,
        })
    return {"sections": sections}


def generate(seed: int, out_dir: Path) -> dict:
    rng = random.Random(seed)
    # Deterministic "now" so events land at fixed offsets regardless of run date.
    now = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)

    # --- Venues (with seat maps) ---
    venues = []
    for v in VENUES:
        venue = dict(v)
        venue["seat_map"] = build_seat_map(v["id"])
        venues.append(venue)

    # --- Events ---
    events = []
    for i, (name, venue_id, days, policy_id, limit, tags) in enumerate(EVENT_TEMPLATES):
        start = now + timedelta(days=days, hours=rng.randint(0, 6))
        venue = next(v for v in venues if v["id"] == venue_id)
        tiers = sorted({s["tier"] for s in venue["seat_map"]["sections"]})
        events.append({
            "id": f"evt_{i+1:03d}",
            "name": name,
            "venue_id": venue_id,
            "venue_name": venue["name"],
            "starts_at": _iso(start),
            "doors_at": _iso(start - timedelta(hours=2)),
            "tiers": {t: TIER_BASE_CENTS[t] for t in tiers},
            "refund_policy": policy_id,
            "purchase_limit": limit,
            "on_sale": True,
            "tags": tags,
        })

    # --- Accounts (tokenized payment refs only) ---
    accounts = []
    used_emails = set()
    for i in range(24):
        fn = rng.choice(FIRST_NAMES)
        ln = rng.choice(LAST_NAMES)
        email = f"{fn}.{ln}{rng.randint(1, 99)}@example.com".lower()
        while email in used_emails:
            email = f"{fn}.{ln}{rng.randint(1, 999)}@example.com".lower()
        used_emails.add(email)
        # token is hex — NOT a digit run, cannot be Luhn-valid PAN
        payment_token = "tok_" + "".join(rng.choice("0123456789abcdef") for _ in range(16))
        accounts.append({
            "id": f"acct_{i+1:03d}",
            "name": f"{fn} {ln}",
            "email": email,
            "phone": f"+1555{rng.randint(2000000, 9999999)}",
            "payment_token": payment_token,
            "order_numbers": [],
            "created_at": _iso(now - timedelta(days=rng.randint(30, 900))),
        })

    # --- Orders + tickets (history) ---
    orders = []
    order_counter = 1
    for acct in accounts:
        n_orders = rng.choice([0, 1, 1, 2, 3])
        for _ in range(n_orders):
            event = rng.choice(events)
            venue = next(v for v in venues if v["id"] == event["venue_id"])
            section = rng.choice(venue["seat_map"]["sections"])
            qty = rng.randint(1, min(4, event["purchase_limit"]))
            tier = section["tier"]
            base = event["tiers"][tier]
            row = rng.randint(1, section["rows"])
            start_seat = rng.randint(1, max(1, section["seats_per_row"] - qty))
            seats = [
                {"section": section["section_id"], "row": str(row), "seat": str(start_seat + k), "tier": tier}
                for k in range(qty)
            ]
            tickets = [
                {
                    "ticket_id": f"tkt_{order_counter:04d}_{k+1}",
                    "seat": seats[k],
                    "wallet_pass_state": rng.choice(["issued", "issued", "issued", "not_loaded"]),
                }
                for k in range(qty)
            ]
            order_num = f"AX{order_counter:06d}"
            orders.append({
                "order_id": f"ord_{order_counter:04d}",
                "order_number": order_num,
                "account_id": acct["id"],
                "event_id": event["id"],
                "event_name": event["name"],
                "qty": qty,
                "tier": tier,
                "seats": seats,
                "tickets": tickets,
                "base_price_cents": base,
                "status": "completed",
                "created_at": _iso(now - timedelta(days=rng.randint(1, 120))),
            })
            acct["order_numbers"].append(order_num)
            order_counter += 1

    # --- Subscriptions (season memberships for the resident team) ---
    resident_event_ids = [e["id"] for e in events if "subscription" in e["tags"]]
    subscriptions = []
    sub_counter = 1
    # Give roughly a third of accounts a subscription.
    for acct in accounts:
        if rng.random() < 0.35:
            renew = now + timedelta(days=rng.randint(20, 180))
            subscriptions.append({
                "subscription_id": f"sub_{sub_counter:03d}",
                "account_id": acct["id"],
                "plan": "Harbor City FC — Full Season",
                "team": "Harbor City FC",
                "venue_id": "ven_harbor",
                "covers_event_ids": resident_event_ids,
                "status": "active",
                "auto_renew": rng.choice([True, True, False]),
                "renewal_date": _iso(renew),
                "renewal_price_cents": 39900,
                "renewal_terms": (
                    "Renews automatically each season at the listed price unless cancelled. "
                    "Cancel anytime by phone or online; cancellation is immediate and confirmed by email."
                ),
                "payment_token": acct["payment_token"],
            })
            sub_counter += 1

    out_dir.mkdir(parents=True, exist_ok=True)
    datasets = {
        "venues.json": venues,
        "events.json": events,
        "fee_schedule.json": FEE_SCHEDULE,
        "accounts.json": accounts,
        "subscriptions.json": subscriptions,
        "orders.json": orders,
        "refund_policies.json": REFUND_POLICIES,
        "meta.json": {
            "operator": OPERATOR_NAME,
            "seed": seed,
            "generated_for": "synthetic reference data — no real cardholder data",
            "counts": {
                "venues": len(venues),
                "events": len(events),
                "accounts": len(accounts),
                "subscriptions": len(subscriptions),
                "orders": len(orders),
            },
        },
    }
    for fname, payload in datasets.items():
        path = out_dir / fname
        with path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=False)
            fh.write("\n")
    return datasets["meta.json"]["counts"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic WillCall data.")
    parser.add_argument("--seed", type=int, default=42, help="deterministic seed")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).parent / "synthetic",
        help="output directory",
    )
    args = parser.parse_args()
    counts = generate(args.seed, args.out)
    print(f"Generated synthetic data (seed={args.seed}) -> {args.out}")
    for k, v in counts.items():
        print(f"  {k:14s}: {v}")


if __name__ == "__main__":
    main()
