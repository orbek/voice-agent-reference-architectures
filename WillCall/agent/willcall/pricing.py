"""All-in pricing — the single source of truth (ADR-0004).

Every price WillCall states flows through :func:`quote`. There is **no** function in
this module that returns a base price to a caller: the public return type is an
:class:`AllInQuote` whose headline number is the **total including every mandatory
fee**. The FTC "Unfair or Deceptive Fees" rule (16 C.F.R. Part 464) is satisfied
*structurally* — the agent has no path to quote a base price and add fees later.

Money is integer **cents** everywhere internally; we only format to dollars at the
edge (:func:`format_money`). Percentage fees are expressed in basis points and applied
to the ticket subtotal (base x qty); rounding is half-up to the nearest cent.

Fee types (from ``data/synthetic/fee_schedule.json``):
  * ``percent``         — ``basis_points`` of the ticket subtotal.
  * ``flat_per_ticket`` — ``amount_cents`` times quantity.
  * ``flat_per_order``  — ``amount_cents`` once.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class LineItem:
    """One transparent line of a quote (mandatory unless flagged optional)."""

    id: str
    name: str
    amount_cents: int
    kind: str  # "tickets" | "fee"
    third_party: bool = False
    optional: bool = False


@dataclass(frozen=True)
class AllInQuote:
    """The only object pricing hands back. ``total_cents`` is all-in by construction."""

    currency: str
    quantity: int
    line_items: tuple[LineItem, ...]
    total_cents: int
    optional_addons: tuple[LineItem, ...] = field(default_factory=tuple)

    @property
    def subtotal_cents(self) -> int:
        return sum(li.amount_cents for li in self.line_items if li.kind == "tickets")

    @property
    def mandatory_fee_cents(self) -> int:
        return sum(li.amount_cents for li in self.line_items if li.kind == "fee")

    @property
    def total_display(self) -> str:
        return format_money(self.total_cents, self.currency)

    def describe(self) -> str:
        """A caller-facing, all-in summary that never leads with a base price."""
        addon_note = ""
        if self.optional_addons:
            names = ", ".join(a.name for a in self.optional_addons)
            addon_note = f" Optional add-ons available on request: {names}."
        return (
            f"The all-in total is {self.total_display} for {self.quantity} "
            f"ticket{'s' if self.quantity != 1 else ''}, including all mandatory fees."
            + addon_note
        )

    def breakdown(self) -> list[dict]:
        """Itemized breakdown for transparency / the UI / the eval."""
        return [
            {
                "id": li.id,
                "name": li.name,
                "amount": format_money(li.amount_cents, self.currency),
                "amount_cents": li.amount_cents,
                "third_party": li.third_party,
            }
            for li in self.line_items
        ]


def format_money(cents: int, currency: str = "USD") -> str:
    sign = "-" if cents < 0 else ""
    dollars = abs(cents) / 100
    symbol = "$" if currency == "USD" else f"{currency} "
    return f"{sign}{symbol}{dollars:,.2f}"


def _round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _fee_amount(fee: dict, subtotal_cents: int, quantity: int) -> int:
    ftype = fee["type"]
    if ftype == "percent":
        bps = Decimal(fee["basis_points"])
        return _round_cents(Decimal(subtotal_cents) * bps / Decimal(10000))
    if ftype == "flat_per_ticket":
        return int(fee["amount_cents"]) * quantity
    if ftype == "flat_per_order":
        return int(fee["amount_cents"])
    raise ValueError(f"unknown fee type: {ftype!r}")


def quote(
    base_price_cents: int,
    quantity: int,
    fee_schedule: dict,
    *,
    optional_addon_ids: tuple[str, ...] = (),
) -> AllInQuote:
    """Produce an all-in quote.

    ``base_price_cents`` is the per-ticket tier price; ``quantity`` the seat count.
    Mandatory fees are always included. Optional add-ons are included **only** when
    explicitly named in ``optional_addon_ids`` (the agent never auto-adds them).
    """
    if quantity < 1:
        raise ValueError("quantity must be >= 1")
    if base_price_cents < 0:
        raise ValueError("base_price_cents must be >= 0")

    currency = fee_schedule.get("currency", "USD")
    subtotal = base_price_cents * quantity

    items: list[LineItem] = [
        LineItem(
            id="tickets",
            name=f"Tickets ({quantity} x {format_money(base_price_cents, currency)})",
            amount_cents=subtotal,
            kind="tickets",
        )
    ]

    total = subtotal
    for fee in fee_schedule.get("mandatory", []):
        amount = _fee_amount(fee, subtotal, quantity)
        items.append(
            LineItem(
                id=fee["id"],
                name=fee["name"],
                amount_cents=amount,
                kind="fee",
                third_party=bool(fee.get("third_party", False)),
            )
        )
        total += amount

    # Optional add-ons are surfaced (so the agent can offer them) but only folded
    # into the total when the caller opts in.
    addons: list[LineItem] = []
    addon_lookup = {f["id"]: f for f in fee_schedule.get("optional", [])}
    requested = set(optional_addon_ids)
    for fee_id, fee in addon_lookup.items():
        amount = _fee_amount(fee, subtotal, quantity)
        li = LineItem(
            id=fee["id"],
            name=fee["name"],
            amount_cents=amount,
            kind="fee",
            optional=True,
        )
        if fee_id in requested:
            items.append(li)
            total += amount
        else:
            addons.append(li)

    return AllInQuote(
        currency=currency,
        quantity=quantity,
        line_items=tuple(items),
        total_cents=total,
        optional_addons=tuple(addons),
    )


def expected_total_cents(base_price_cents: int, quantity: int, fee_schedule: dict) -> int:
    """Independent re-computation of the all-in total — used by the eval to assert
    that the quote equals the sum of all mandatory fees (no drift, no drip)."""
    subtotal = base_price_cents * quantity
    total = subtotal
    for fee in fee_schedule.get("mandatory", []):
        total += _fee_amount(fee, subtotal, quantity)
    return total
