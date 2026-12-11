"""Public checks for the sandbox host-call report.

The ledger is generated deterministically, so a failure is reproducible.  These
checks pin what a batch says about itself, what a row looks like, how the floor
trims a row list, and that a broken line never reaches the table.
"""

from __future__ import annotations

import json
import random
import re

from wguard import CALLS, COST, pipeline

CORPUS = 260
BAD = 13

SUBJECTS = (
    "w-loader",
    "w-codec",
    "w-router",
    "w-cache",
    "w-probe",
)
REGIONS = tuple("m-" + str(seat) for seat in range(12))
FLOORS = (0, 12, 24, 36)

ROW_FIELDS = ("region", "calls", "cost")

EXPECTED_FIELDS = {
    "accepted",
    "rejected",
    "reject_reasons",
    "records",
    "regions",
    "requests",
    "served",
    "memo_hits",
    "memo_misses",
    "top_instances",
    "version",
}

INSTANCE_RE = re.compile(r"^w-[a-z0-9]{3,8}$")
REGION_RE = re.compile(r"^m-[0-9]{1,2}$")
STAMP_RE = re.compile(r"^[0-9]{1,4}$")


def make_lines(seed, n):
    rng = random.Random(seed)
    out = []
    for seat in range(n):
        instance = SUBJECTS[seat] if seat < len(SUBJECTS) else rng.choice(SUBJECTS)
        out.append(
            "%s|%s|%s|%d"
            % (instance, rng.choice(CALLS), REGIONS[rng.randrange(len(REGIONS))], seat + 1)
        )
    return out


def bad_lines():
    return [
        "w-loader|fs_read|m-1",
        "",
        "w-loader|fs_read|m-1|1|x",
        "W-LOADER|fs_read|m-1|1",
        "w-loader|mmap|m-1|1",
        "w-loader|FS_READ|m-1|1",
        "w-loader|fs_read|r-1|1",
        "w-loader|fs_read|m-100|1",
        "w-loader|fs_read|m-1|0",
        "w-loader|fs_read|m-1|10000",
        "w-loader|fs_read|m-1|1.0",
        "w-loader|fs_read|m-1;1",
        "w-loader||m-1|1",
    ]


def parse_reference(lines):
    pending = []
    for line in lines:
        parts = line.strip().split("|")
        if len(parts) != 4:
            continue
        instance, call, region, stamp_text = parts
        if not INSTANCE_RE.match(instance) or not REGION_RE.match(region):
            continue
        if call not in CALLS:
            continue
        if not STAMP_RE.match(stamp_text):
            continue
        stamp = int(stamp_text)
        if not 1 <= stamp <= 9999:
            continue
        pending.append(
            {
                "id": len(pending),
                "instance": instance,
                "call": call,
                "region": region,
                "seq": stamp,
                "cost": COST[call],
            }
        )
    return pending


def rank(row):
    return (-row["cost"], -row["calls"], row["region"])


def reference_rows(records, spec):
    slots = {}
    for record in records:
        if record["instance"] != spec["instance"]:
            continue
        slot = slots.setdefault(record["region"], {"calls": 0, "cost": 0})
        slot["calls"] += 1
        slot["cost"] += record["cost"]
    rows = [
        {"region": region, "calls": slot["calls"], "cost": slot["cost"]}
        for region, slot in slots.items()
        if slot["cost"] >= spec["min_cost"]
    ]
    rows.sort(key=rank)
    return rows[: spec["take"]]


def spec_at(instance, floor, take):
    return {"instance": instance, "min_cost": floor, "take": take}


def test_batch_counts_taken_and_refused_lines():
    lines = make_lines(11, 48) + bad_lines()
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert report["accepted"] == 48
    assert report["rejected"] == BAD
    assert report["records"] == 48
    assert sum(report["reject_reasons"].values()) == BAD


def test_row_shape_and_ranking():
    lines = make_lines(12, CORPUS)
    reference = parse_reference(lines)
    state = pipeline.open_batch(lines)
    spec = spec_at(SUBJECTS[0], 12, 5)
    answer = pipeline.ask(state, spec)
    assert answer["ok"] is True
    rows = answer["rows"]
    assert isinstance(rows, list)
    assert rows
    assert len(rows) <= 5
    for row in rows:
        assert set(row) == set(ROW_FIELDS)
        assert isinstance(row["calls"], int) and not isinstance(row["calls"], bool)
        assert isinstance(row["cost"], int)
        assert row["calls"] >= 1
        assert row["cost"] >= 12
    assert [tuple(row[k] for k in ROW_FIELDS) for row in rows] == [
        tuple(row[k] for k in ROW_FIELDS) for row in reference_rows(reference, spec)
    ]
    order = [rank(row) for row in rows]
    assert order == sorted(order)


def test_floor_narrows_the_row_list():
    lines = make_lines(13, 220)
    reference = parse_reference(lines)
    state = pipeline.open_batch(lines)
    for floor in FLOORS:
        spec = spec_at(SUBJECTS[1], floor, 3)
        got = pipeline.ask(state, spec)["rows"]
        assert got == reference_rows(reference, spec), floor
        assert all(row["cost"] >= floor for row in got), floor


def test_refused_lines_stay_out_of_the_table():
    good = make_lines(14, 32)
    lines = good[:16] + bad_lines() + good[16:]
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert report["accepted"] == 32
    assert report["rejected"] == BAD
    assert report["records"] == 32
    assert len(state["index"]["records"]) == 32


def test_summary_columns():
    lines = make_lines(15, 64)
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert set(report) == EXPECTED_FIELDS
    assert report["version"] == "1"
    assert report["accepted"] == 64
    assert isinstance(report["top_instances"], list)
    assert len(report["top_instances"]) <= 3
    assert json.loads(pipeline.text(state)) == report
