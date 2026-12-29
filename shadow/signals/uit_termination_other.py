"""The unit-trust termination rule on three more sponsors: Invesco, Advisors Disciplined Trust and SmartTrust.

THE IDEA is shadow/signals/uit_termination.py's: a unit trust must sell its closed-end funds by a printed date, and the funds are bought at
that date's close and sold three sessions later. That book reads First Trust and Guggenheim. These three sponsors' prospectuses carry the
same clause: the trustee sells over the nine business days up to the Mandatory Termination Date and no later than it (Advisors and
SmartTrust say "nine business days prior to, but no later than"; Invesco the same in its own words).

THE RULE is `uit_termination._targets`, called and not copied: the same floors at T-10, the same decision after T-1's close, entry at T's
close, exit at T+3's, weights by number of trusts, 10% cap, long only, and no listed lender: SmartTrust's calendar holds 21 of them.

ONLY NEW EVENTS. A fund is left out when First Trust or Guggenheim terminates a trust holding it within APART sessions of this T: the
first book already holds it then, and this book is meant to show what the extra sponsors add and not to count a sale twice.

Every figure this book produces is SIMULATED.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd

from . import uit_termination as base

CALENDAR = base.UNIVERSES / "uit_terminations_other_v1.csv"
APART = 3                 # sessions: the holding period, so two events this close share a day


def new_events(calendar: list[dict], desk: list[dict]) -> list[dict]:
    """The rows of `calendar` whose fund has no termination session in `desk` within APART sessions of its own."""
    held: dict = {}
    for r in desk:
        held.setdefault(r["symbol"], set()).add(base.termination_session(r["termination"]))
    near: dict = {}
    out = []
    for r in calendar:
        t = base.termination_session(r["termination"])
        if t not in near:
            after = [t]
            for _ in range(APART):
                after.append(base.next_trading_day(after[-1]))
            near[t] = {base.sessions_before(t, k) for k in range(APART + 1)} | set(after)
        if not held.get(r["symbol"], set()) & near[t]:
            out.append(r)
    return out


def all_events(asof: dt.date, panels: dict) -> pd.Series:
    """Every eligible event of the three sponsors that the first book does not already hold, long only."""
    cal = new_events(base.read_calendar(base._csv(CALENDAR)), base.read_calendar(base._csv(base.CALENDAR)))
    return base._targets(asof, panels[base.PX], cal, None, base.read_kinds(base._csv(base.FUNDS)))
