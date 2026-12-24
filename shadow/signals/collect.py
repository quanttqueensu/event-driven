"""A book that never holds anything: it exists so the nightly run executes a collector.

WHY A BOOK (team lead, 2026-12-02, CIO review: collect IBKR's borrow file nightly). The
nightly run (shadow/nightly.py) executes refresh commands only as part of a book, and its loop
is not to be changed for a collector: the same run writes the decision files the live events
book reads. Hanging the collector off an existing book's refresh would not change that book's
decision (a failed refresh only prints and sets the exit code, and the freshness gate reads
the book's own panels), but it would tie a data job's record to a strategy's. So the collector
is its own book, `borrow_collect`, private and always flat:

  * its decision is empty every day, so the engine scores every session FLAT, asks for no
    marks (shadow/nightly._needed skips a decision with no names) and never trades;
  * it requires the collector's heartbeat panel at the as-of date, so a night the file could
    not be kept is a night this book does not decide, and the private scoreboard's
    stale-decision column counts those nights.

Nothing reads this book's decisions. The fees it collects are reported beside gross and never
choose or reject a position (shadow/fetch/ibkr_borrow.py).
"""
from __future__ import annotations

import pandas as pd


def flat(asof, panels) -> pd.Series:
    """No position, whatever the panels hold."""
    return pd.Series(dtype=float)
