"""Sandbox ledger of host calls made by WebAssembly guests.

Stages exchange plain dicts; these shapes are the frozen contract:

    Record = {"id": int, "instance": str, "call": str, "region": str,
              "seq": int, "cost": int}
    Row    = {"region": str, "calls": int, "cost": int}
    Spec   = {"instance": str, "min_cost": int, "take": int}

One line is one host call: the guest instance, the call, the linear memory
region it touched and the sequence stamp the runtime put on it.  The six calls
are ``clock_get``, ``fs_read``, ``fs_write``, ``net_open``, ``proc_spawn`` and
``random_fill``.

``COST`` prices a call by the authority it needs: spawning a process and opening
a socket are the expensive two, reading the clock is nearly free.  A row is one
memory region of one instance: how many calls landed there and what they cost in
total.

Every stage charges abstract work units for what it touches; a caller may hand
in a :class:`Tally`, otherwise the stage keeps a throw-away counter.
"""

from __future__ import annotations

__all__ = ["Tally", "CALLS", "COST", "MAX_COST", "__version__"]

__version__ = "1"

CALLS = ("clock_get", "fs_read", "fs_write", "net_open", "proc_spawn", "random_fill")
COST = {
    "clock_get": 1,
    "fs_read": 6,
    "fs_write": 12,
    "net_open": 25,
    "proc_spawn": 40,
    "random_fill": 2,
}
MAX_COST = 60


class Tally:
    """Counts abstract work units charged by the stages that touch a line."""

    __slots__ = ("units",)

    def __init__(self):
        self.units = 0

    def charge(self, amount=1):
        amount = int(amount)
        if amount > 0:
            self.units += amount

    def reset(self):
        self.units = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Tally(units=%d)" % self.units
