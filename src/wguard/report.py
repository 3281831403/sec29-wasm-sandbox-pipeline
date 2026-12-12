"""Batch summary.

Eleven fixed keys in the finished form: what was taken, what was refused and
why, how many regions the batch touched, how many questions were asked and
answered, the memo counters, the busiest instances and a version.  The text form
is the same document with sorted keys; nothing in it drifts with the clock.
"""

from __future__ import annotations

import json

from . import MAX_COST


def _busiest(index):
    counts = {}
    for record in index["records"]:
        if record["cost"] < 12:
            continue
        key = record["instance"]
        counts[key] = counts.get(key, 0) + 1
    return sorted(counts, key=lambda key: (-counts[key], key))[:3]


def _regions(index):
    seen = set()
    for record in index["records"]:
        seen.add((record["instance"], record["region"]))
    return len(seen)


def build(state):
    """Collect the counters for a batch."""
    stats = state["stats"]
    store = state["memo"].stats()
    index = state["index"]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(sorted(stats.get("reject_reasons", {}).items())),
        "records": int(stats.get("accepted", 0)),
        "regions": _regions(index),
        "requests": int(stats.get("requests", 0)),
        "served": int(stats.get("served", 0)),
        "memo_hits": int(store["hits"]),
        "memo_misses": int(store["misses"]),
        "top_instances": _busiest(index),
        "version": "1",
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
