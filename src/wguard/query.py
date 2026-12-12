"""Question screening and row assembly.

A question names an instance, a floor on the total cost of a region and a cap on
rows.  Screening is strict: exactly those three keys, an id shaped like an
instance, a floor inside the documented span and a cap inside its own.  A
refused question moves nothing.

A row is one region of the named instance: how many calls landed there and what
they cost in total.  Regions below the floor are dropped, the rest come out by
total cost, then by call count, then by region name, and only then is the list
cut.
"""

from __future__ import annotations

import re

from . import MAX_COST, Tally

_INSTANCE = re.compile(r"^w-[a-z0-9]{3,8}$")
_SPEC_KEYS = frozenset(("instance", "min_cost", "take"))


def valid(spec):
    """Return ``(ok, reason)`` for a question."""
    if not isinstance(spec, dict):
        return False, "spec_shape"
    if set(spec) != _SPEC_KEYS:
        return False, "spec_keys"
    instance = spec.get("instance")
    if not isinstance(instance, str) or not _INSTANCE.match(instance):
        return False, "spec_instance"
    floor = spec.get("min_cost")
    if not isinstance(floor, int) or isinstance(floor, bool):
        return False, "spec_floor"
    if not 0 <= floor <= MAX_COST:
        return False, "spec_floor"
    take = spec.get("take")
    if not isinstance(take, int) or isinstance(take, bool):
        return False, "spec_take"
    if not 1 <= take <= 12:
        return False, "spec_take"
    return True, ""


def _aggregate(index, instance):
    """Cached region totals for one instance."""
    store = index.get("agg")
    if store is None:
        store = index["agg"] = {}
    cached = store.get(instance)
    if cached is not None:
        return cached
    by_id = index["by_id"]
    slots = {}
    for region, ids in index["groups"].get(instance, {}).items():
        calls = 0
        cost = 0
        for rid in ids:
            record = by_id[rid]
            calls += 1
            cost += record["cost"]
        slots[region] = (calls, cost)
    store[instance] = slots
    return slots


def run(index, memo, spec, tally=None):
    """Assemble the rows for an already screened question."""
    tally = Tally() if tally is None else tally
    instance = spec["instance"]
    floor = spec["min_cost"]
    take = spec["take"]
    key = (instance, floor, take)
    ready = memo.take(key)
    if ready is not None:
        return ready
    slots = _aggregate(index, instance)
    tally.charge(1 + len(slots))
    rows = [
        {"region": region, "calls": calls, "cost": cost}
        for region, (calls, cost) in slots.items()
        if cost >= floor
    ]
    rows.sort(key=lambda row: (-row["cost"], -row["calls"], row["region"]))
    rows = rows[:take]
    memo.hold(key, rows)
    return [dict(row) for row in rows]
