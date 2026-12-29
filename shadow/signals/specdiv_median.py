"""Special dividends, tradable on an ordinary day: `specdiv_wait` with a median test added.

WHY. The volume and price floors of `shadow.signals.specdiv:wait` exist so that the book can get in
and out on an ordinary day. They are judged on a 21-session MEAN and on the LAST close, and one
session of heavy trading on the news itself can lift both. This book also asks the ordinary
session: over the same window the MEDIAN dollar volume must be $500,000 and the MEDIAN close $2,
so at least half the sessions meet each floor. The window and both floors are the live rule's own;
no number is new. It is a safety check, not a claim to earn more.

HOW. Names that fail are taken out of the event panel and `specdiv.wait` decides on the rest, so
every other rule, and the share-out when there are more than five names, is that function's own.
Judged ONCE, at first sight, on prices through first sight, as the live rule judges the rest.
`specdiv.py` itself is untouched: the live book and `specdiv_wait_beta` both decide on it.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd

from . import specdiv


def ordinary_day(px: pd.DataFrame, sym: str, seen: dt.date) -> bool:
    """`px` holds rows through the as-of date, sorted by date, with no missing close. True when
    there is no session on or after `seen` yet: `specdiv.wait` does not hold such a name either."""
    g = px[px["symbol"] == sym]
    upto = g[g["date"] >= seen]
    if upto.empty:
        return True
    tail = g[g["date"] <= upto["date"].iloc[0]].tail(specdiv.ADV_WINDOW)      # the live rule's own window
    dv = (tail["close"] * tail["volume"]).dropna()
    return bool(len(dv) and dv.median() >= specdiv.MIN_ADV and tail["close"].median() >= specdiv.MIN_PRICE)


def wait_median(asof: dt.date, panels: dict) -> pd.Series:
    px = panels[specdiv.PX].copy()
    px["date"] = pd.to_datetime(px["date"]).dt.date
    px = px[px["date"] <= asof].dropna(subset=["close"]).sort_values("date")
    ev = panels[specdiv.EVENTS]
    fail = {s for s, (seen, _x, _a) in specdiv.candidates(ev, asof).items() if not ordinary_day(px, s, seen)}
    return specdiv.wait(asof, {**panels, specdiv.EVENTS: ev[~ev["symbol"].isin(fail)]})
