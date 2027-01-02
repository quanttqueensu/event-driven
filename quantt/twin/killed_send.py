"""A person's record that a send killed before it wrote `send.json` was looked at, so the daily check can ask again.

WHY (the team lead's terminal, 2027-01-02). The packet reads each past session's list from its `send.json`. A send killed
part-way leaves STARTED and no `send.json`, and the packet then raised for the next ten sent sessions, whatever anyone
did: the way out in docs/RUNBOOK.md 9.12 did not reach it.

IT NEVER CLEARS ITSELF, AND IT EXCUSES NOTHING. The packet goes on refusing until this file is there. The file only lets
the packet take that day's list from STARTED, which was written whole before the first order. The day still reads as one
that did not agree with IBKR (its verify says that the send did not finish), so the check still refuses until a later
session is booked and agrees. What a person adds is the one thing no record here holds: how many of that day's orders
IBKR itself shows. It has to be the number this machine knows it handed over; any other number is a case for the
team lead, and nothing is written.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from quantt.session import records as rec
from quantt.twin.books import TwinRefused

FILE = "killed_send_checked.json"


def handed_over(day: Path) -> set:
    """The refs IBKR was given and did not turn away, from the lines fsynced as each order went."""
    rows = rec.read_jsonl(day / "orders.jsonl")
    gone = {r["order_ref"] for r in rows if r.get("event") in ("submitted", "placed")}
    return gone - {r["order_ref"] for r in rows if r.get("event") == "placed" and r.get("accepted") is False}


def record(state: Path, session: dt.date, reached: int, at: dt.datetime) -> Path:
    day = state / session.isoformat()
    if not (day / "STARTED").exists():
        raise TwinRefused(f"no send started for {session}")
    if (day / "send.json").exists():
        raise TwinRefused(f"the send of {session} wrote its record; this is only for one that was killed before it did")
    v = day / "verify.json"
    if not v.exists() or json.loads(v.read_text()).get("ledger_applied") is not True:
        raise TwinRefused(f"{session} is not booked against IBKR yet: the verify comes first (docs/RUNBOOK.md 9.7)")
    known = len(handed_over(day))
    if type(reached) is not int or reached != known:
        raise TwinRefused(f"you saw {reached} order(s) at IBKR and this machine knows of {known}: tell the team lead, nothing is recorded")
    if not rec.create_exclusive(day / FILE, {"session_date": session, "reached": reached, "written_utc": at}):
        raise TwinRefused(f"{day / FILE} is there already")
    return day / FILE
