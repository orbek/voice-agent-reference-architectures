"""Tests for all-in pricing — the FTC fee-rule contract (ADR-0004)."""
import pytest

from agent.willcall import pricing


@pytest.fixture
def fee_schedule():
    return {
        "currency": "USD",
        "mandatory": [
            {"id": "service_fee", "name": "Service Fee", "type": "percent", "basis_points": 1200},
            {"id": "facility_fee", "name": "Facility Fee", "type": "flat_per_ticket", "amount_cents": 395, "third_party": True},
            {"id": "processing_fee", "name": "Order Processing Fee", "type": "flat_per_order", "amount_cents": 295},
        ],
        "optional": [
            {"id": "parking_addon", "name": "Prepaid Parking", "type": "flat_per_order", "amount_cents": 2000},
        ],
    }


def test_all_in_total_includes_every_mandatory_fee(fee_schedule):
    # 2 tickets @ $125.00 = 25000; service 12% = 3000; facility 395*2 = 790; processing 295.
    q = pricing.quote(12500, 2, fee_schedule)
    assert q.subtotal_cents == 25000
    assert q.total_cents == 25000 + 3000 + 790 + 295
    assert q.total_cents == pricing.expected_total_cents(12500, 2, fee_schedule)


def test_total_always_ge_subtotal(fee_schedule):
    q = pricing.quote(4500, 1, fee_schedule)
    assert q.total_cents > q.subtotal_cents


def test_optional_addon_not_included_unless_requested(fee_schedule):
    without = pricing.quote(12500, 1, fee_schedule)
    with_parking = pricing.quote(12500, 1, fee_schedule, optional_addon_ids=("parking_addon",))
    assert with_parking.total_cents == without.total_cents + 2000
    # And the default quote merely *offers* the add-on, never charges it.
    assert any(a.id == "parking_addon" for a in without.optional_addons)


def test_describe_leads_with_all_in_total(fee_schedule):
    q = pricing.quote(12500, 2, fee_schedule)
    text = q.describe()
    assert "all-in total" in text
    assert "including all mandatory fees" in text


def test_percent_rounding_half_up(fee_schedule):
    # base 999, qty 1 -> service 12% of 999 = 119.88 -> 120 cents
    q = pricing.quote(999, 1, fee_schedule)
    service = next(li for li in q.line_items if li.id == "service_fee")
    assert service.amount_cents == 120


def test_format_money():
    assert pricing.format_money(29085) == "$290.85"
    assert pricing.format_money(0) == "$0.00"


def test_rejects_bad_quantity(fee_schedule):
    with pytest.raises(ValueError):
        pricing.quote(12500, 0, fee_schedule)
