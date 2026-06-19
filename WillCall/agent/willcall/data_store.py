"""Read-only access layer over the synthetic data.

Loads the JSON datasets once and offers typed lookups used by the tools. This is the
synthetic stand-in for the operator's ticketing system of record. It is intentionally
read-mostly; mutating operations (purchase / transfer / cancel) operate on an in-memory
copy so the eval can run scenarios without corrupting the on-disk fixtures.
"""
from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from .config import Settings, load_settings


class DataStore:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.venues = self._load("venues.json")
        self.events = self._load("events.json")
        self.fee_schedule = self._load("fee_schedule.json")
        self.accounts = self._load("accounts.json")
        self.subscriptions = self._load("subscriptions.json")
        self.orders = self._load("orders.json")
        self.refund_policies = self._load("refund_policies.json")
        self._index()

    def _load(self, name: str):
        path = self.data_dir / name
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found. Run `python data/generate.py --seed 42` first."
            )
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)

    def _index(self) -> None:
        self._venue_by_id = {v["id"]: v for v in self.venues}
        self._event_by_id = {e["id"]: e for e in self.events}
        self._account_by_id = {a["id"]: a for a in self.accounts}
        self._account_by_email = {a["email"].lower(): a for a in self.accounts}
        self._order_by_number = {o["order_number"]: o for o in self.orders}
        self._order_by_id = {o["order_id"]: o for o in self.orders}
        self._subs_by_account: dict[str, list] = {}
        for s in self.subscriptions:
            self._subs_by_account.setdefault(s["account_id"], []).append(s)

    # --- lookups -----------------------------------------------------------
    def venue(self, venue_id: str) -> dict | None:
        return self._venue_by_id.get(venue_id)

    def find_venue_by_name(self, query: str) -> dict | None:
        q = query.lower()
        # Match either direction: the query may be the bare name, or a full sentence
        # that contains the venue name (or a distinctive word from it).
        for v in self.venues:
            name = v["name"].lower()
            if q in name or name in q:
                return v
        for v in self.venues:
            words = [w for w in v["name"].lower().split() if len(w) > 4]
            if any(w in q for w in words):
                return v
        return None

    def event(self, event_id: str) -> dict | None:
        return self._event_by_id.get(event_id)

    def find_events(self, query: str) -> list[dict]:
        q = query.lower()
        return [e for e in self.events if q in e["name"].lower()]

    def account(self, account_id: str) -> dict | None:
        return self._account_by_id.get(account_id)

    def account_by_email(self, email: str) -> dict | None:
        return self._account_by_email.get(email.lower())

    def order_by_number(self, order_number: str) -> dict | None:
        return self._order_by_number.get(order_number)

    def order(self, order_id: str) -> dict | None:
        return self._order_by_id.get(order_id)

    def orders_for_account(self, account_id: str) -> list[dict]:
        return [o for o in self.orders if o["account_id"] == account_id]

    def subscriptions_for_account(self, account_id: str) -> list[dict]:
        return self._subs_by_account.get(account_id, [])

    def base_price_cents(self, event_id: str, tier: str) -> int | None:
        event = self.event(event_id)
        if not event:
            return None
        return event["tiers"].get(tier)

    def refund_policy(self, event_id: str) -> dict | None:
        event = self.event(event_id)
        if not event:
            return None
        return self.refund_policies.get(event["refund_policy"])

    def clone(self) -> "DataStore":
        """A deep, in-memory copy for mutating scenarios (purchase/transfer/cancel)."""
        new = DataStore.__new__(DataStore)
        new.data_dir = self.data_dir
        new.venues = deepcopy(self.venues)
        new.events = deepcopy(self.events)
        new.fee_schedule = deepcopy(self.fee_schedule)
        new.accounts = deepcopy(self.accounts)
        new.subscriptions = deepcopy(self.subscriptions)
        new.orders = deepcopy(self.orders)
        new.refund_policies = deepcopy(self.refund_policies)
        new._index()
        return new


@lru_cache(maxsize=4)
def _cached_store(data_dir: str) -> DataStore:
    return DataStore(Path(data_dir))


def get_store(settings: Settings | None = None) -> DataStore:
    settings = settings or load_settings()
    return _cached_store(str(settings.data_dir))
