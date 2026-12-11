"""Region table over admitted host calls.

A question starts at one instance, so the table keeps that instance's regions
and, under each region, the call ids in arrival order.  The packed form keeps one
flat list per call: id, instance slot, call slot, region, stamp and cost.  Region
lists are rebuilt from that list, so nothing is written twice.
"""

from __future__ import annotations

import json

from . import CALLS, Tally

_MAGIC = "WG1"


def build(records, tally=None):
    """Group admitted calls by instance, then by region."""
    tally = Tally() if tally is None else tally
    groups = {}
    for record in records:
        tally.charge(1)
        groups.setdefault(record["instance"], {}).setdefault(record["region"], [record["id"]])
        tally.charge(1)
    return {
        "records": list(records),
        "by_id": {record["id"]: record for record in records},
        "groups": groups,
        "keys": sorted(groups),
    }


def serialize(index, tally=None):
    """Write the table out as bytes."""
    tally = Tally() if tally is None else tally
    names = index["keys"]
    place = {name: position for position, name in enumerate(names)}
    rows = []
    for record in index["records"]:
        tally.charge(1)
        rows.append(
            [
                record["id"],
                place[record["instance"]],
                CALLS.index(record["call"]),
                record["region"],
                record["seq"],
                record["cost"],
            ]
        )
    packed = [
        {"id": row[0], "instance": row[1], "call": row[2], "region": row[3], "seq": row[4], "cost": row[5]}
        for row in rows
    ]
    payload = {
        "m": _MAGIC,
        "w": names,
        "r": packed,
        "g": {
            name: {region: list(ids) for region, ids in sorted(regions.items())}
            for name, regions in sorted(index["groups"].items())
        },
    }
    return json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild a table from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("m") != _MAGIC:
        raise ValueError("unknown table payload")
    names = list(payload["w"])
    records = []
    groups = {}
    for packed in payload["r"]:
        rid, instance_slot, call_slot, region, stamp, cost = packed
        instance = names[instance_slot]
        records.append(
            {
                "id": int(rid),
                "instance": instance,
                "call": CALLS[call_slot],
                "region": region,
                "seq": int(stamp),
                "cost": int(cost),
            }
        )
        groups.setdefault(instance, {}).setdefault(region, []).append(int(rid))
    return {
        "records": records,
        "by_id": {record["id"]: record for record in records},
        "groups": groups,
        "keys": sorted(groups),
    }
