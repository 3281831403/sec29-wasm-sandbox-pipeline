"""Intake for the sandbox host-call ledger.

Four pipe separated fields per line: instance, call, region and sequence stamp.
An instance is ``w-`` and three to eight lower case letters or digits, a call is
one of the documented six, a region is ``m-`` and one or two digits, and the
stamp is a decimal from one to nine thousand nine hundred and ninety nine.

A line is taken whole or refused under the first rule it broke; a refused line
never reaches the table.  Each line costs one unit, each admitted call two more.
"""

from __future__ import annotations

import re

from . import CALLS, COST, Tally

_INSTANCE = re.compile(r"^w-[a-z0-9]{3,8}$")
_REGION = re.compile(r"^m-[0-9]{1,2}$")
_STAMP = re.compile(r"^[0-9]{1,4}$")


def read(lines, tally=None):
    """Split raw lines into records; returns ``(records, refused)``."""
    tally = Tally() if tally is None else tally
    pending = []
    refused = {}

    def refuse(code):
        refused[code] = refused.get(code, 0) + 1

    for line in lines:
        tally.charge(1)
        parts = line.strip().split("|")
        if len(parts) != 4:
            refuse("bad_fields")
            continue
        instance, call, region, stamp_text = parts
        if not _INSTANCE.match(instance):
            refuse("bad_instance")
            continue
        if call not in CALLS:
            refuse("bad_call")
            continue
        if not _REGION.match(region):
            refuse("bad_region")
            continue
        if not _STAMP.match(stamp_text):
            refuse("bad_stamp")
            continue
        stamp = int(stamp_text)
        if stamp < 1 or stamp > 9999:
            refuse("bad_stamp")
            continue
        tally.charge(2)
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
    return pending, refused
