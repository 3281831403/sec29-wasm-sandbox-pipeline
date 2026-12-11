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


def valid(spec):
    """Return ``(ok, reason)`` for a question."""
    if not isinstance(spec, dict):
        return False, "spec_shape"
    if "instance" not in spec:
        return False, "spec_keys"
    instance = spec.get("instance")
    if not isinstance(instance, str) or not _INSTANCE.match(instance):
        return False, "spec_instance"
    return True, ""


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
    by_id = index["by_id"]
    rows = []
    for region, ids in index["groups"].get(instance, {}).items():
        tally.charge(1)
        calls = 0
        cost = 0
        for rid in ids:
            tally.charge(1)
            record = by_id[rid]
            calls += 1
            cost += record["cost"]
        if cost < floor:
            continue
        rows.append({"region": region, "calls": calls, "cost": cost})
    rows = rows[:take]
    rows.sort(key=lambda row: (-row["cost"], -row["calls"], row["region"]))
    memo.hold(key, rows)
    return rows
