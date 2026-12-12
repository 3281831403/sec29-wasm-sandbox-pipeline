"""Region table over admitted host calls.

A question starts at one instance, so the table keeps that instance's regions
and, under each region, the call ids in arrival order.  The packed form keeps one
flat list per call: id, instance slot, region slot, call slot and stamp.  Region
lists are rebuilt from that list, so nothing is written twice; the cost of a call
follows from its name and is not written either.
"""

from __future__ import annotations

import json

from . import CALLS, COST, Tally

_MAGIC = "WG2"
CALLS_INDEX = tuple(CALLS)
COST_INDEX = {name: position for position, name in enumerate(CALLS_INDEX)}


def build(records, tally=None):
    """Group admitted calls by instance, then by region."""
    tally = Tally() if tally is None else tally
    groups = {}
    for record in records:
        tally.charge(1)
        groups.setdefault(record["instance"], {}).setdefault(record["region"], []).append(record["id"])
        tally.charge(1)
    return {
        "records": list(records),
        "by_id": {record["id"]: record for record in records},
        "groups": groups,
        "keys": sorted(groups),
        "agg": {},
    }


def serialize(index, tally=None):
    """Write the table out as compact bytes."""
    tally = Tally() if tally is None else tally
    name_place = {name: position for position, name in enumerate(index["keys"])}
    regions = sorted({region for regions in index["groups"].values() for region in regions})
    region_place = {name: position for position, name in enumerate(regions)}
    rows = []
    for record in index["records"]:
        tally.charge(1)
        rows.append(
            [
                record["id"],
                name_place[record["instance"]],
                region_place[record["region"]],
                COST_INDEX[record["call"]],
                record["seq"],
            ]
        )
    payload = {"m": _MAGIC, "w": index["keys"], "g": regions, "r": rows}
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild a table from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("m") != _MAGIC:
        raise ValueError("unknown table payload")
    names = list(payload["w"])
    regions = list(payload["g"])
    records = []
    groups = {}
    for packed in payload["r"]:
        rid, instance_slot, region_slot, call_slot, stamp = packed
        instance = names[instance_slot]
        region = regions[region_slot]
        call = CALLS_INDEX[call_slot]
        records.append(
            {
                "id": int(rid),
                "instance": instance,
                "call": call,
                "region": region,
                "seq": int(stamp),
                "cost": COST[call],
            }
        )
        groups.setdefault(instance, {}).setdefault(region, []).append(int(rid))
    return {
        "records": records,
        "by_id": {record["id"]: record for record in records},
        "groups": groups,
        "keys": sorted(groups),
        "agg": {},
    }
