"""About a year of daily closes for every name the special-dividend book could hold, and IWM:
the input of `specdiv_wait_beta`'s per-name beta (shadow/signals/specdiv_beta.py).

    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.specdiv_hist

WHY A SEPARATE PANEL. `specdivs_px.parquet` (90 days, shadow/fetch/specdivs.py) is what
`specdiv_wait` decides on, and the live events book trades those decisions; a beta needs 253
sessions, so lengthening that file would change a live-traded book's input. This module only
READS the event panel and writes its own file; it never writes a file specdivs.py writes.

WHICH NAMES: `specdivs.live_symbols` on the same event panel, the very set specdivs.py fetches
prices for, so every name `specdiv_wait` can hold (it needs a close in specdivs_px.parquet on the
as-of) is asked for here. Plus IWM, the factor.

ORDER. The event panel is written by shadow.fetch.specdivs, which `specdiv_wait`'s refresh runs.
Books refresh and decide in file-name order (shadow.book.load_all), and specdiv_wait.json sorts
before specdiv_wait_beta.json, so this runs after that fetch and after specdiv_wait has decided
on the same files. A missing event panel raises: there is no list of names to stand in for it.

Writes <state>/panels/specdiv_hist_px.parquet: [date, symbol, close, volume, adj_close], from
Yahoo (yf_px.fetch, adjusted=True), rows dated after the last closed session dropped, refetched
whole each night. A symbol Yahoo returns nothing for is left out and printed; the signal then
refuses to decide on a day it is held (Unmeasured), never hedging it at an assumed beta.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys

import pandas as pd

from . import common, specdivs, yf_px

HIST_DAYS = 400       # calendar days; the beta needs WINDOW + 1 = 253 sessions (shadow/tests/test_specdiv_beta.py checks)
PANEL = "specdiv_hist_px.parquet"
EVENTS = "specdivs.parquet"
HEDGE = specdivs.HEDGE


def symbols_needed(events: pd.DataFrame, today: dt.date) -> list:
    """IWM first, then every symbol specdivs.py fetches prices for on `today`."""
    return [HEDGE] + specdivs.live_symbols(events, today)


def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args(argv)
    ev_path = common.panels_dir() / EVENTS
    if not ev_path.exists():
        raise FileNotFoundError(f"{ev_path} does not exist: shadow.fetch.specdivs writes it and must run first")
    today = dt.datetime.now(common.NY).date()
    syms = symbols_needed(pd.read_parquet(ev_path), today)
    last = common.last_closed_date()
    px = yf_px.fetch(syms, HIST_DAYS, last, adjusted=True)
    if HEDGE not in set(px["symbol"]):
        raise RuntimeError(f"Yahoo returned no rows for {HEDGE}; no beta can be measured")
    path = common.write(px, PANEL)
    missing = sorted(set(syms) - set(px["symbol"]))
    print(f"{path.name}: {len(px):,} rows, {px['date'].min().date()} .. {px['date'].max().date()}, "
          f"{px['symbol'].nunique()} of {len(syms)} symbols" + (f"; none for {missing}" if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
