"""Yahoo closes and adjusted closes for every fund the C4 feed has held, and SPY: the C4 books' beta inputs."""
from __future__ import annotations

import sys

import pandas as pd

from ..signals import c4_hedge as sig
from . import c4_plans, common, yf_px

PANEL = "c4_px_v1.parquet"
PX_DAYS = 420     # calendar days; a beta needs WINDOW + LAGS + 2 sessions (shadow/tests/test_c4_hedge.py checks)


def symbols_needed(plans: pd.DataFrame) -> list:
    """Every symbol any plan in the feed holds, and the hedge."""
    return sorted(set(plans.loc[plans["shares"] != 0, "symbol"]) | {sig.HEDGE})


def main(argv=None) -> int:
    plans = pd.read_parquet(common.panels_dir() / c4_plans.PANEL)
    syms = symbols_needed(plans)
    last = common.last_closed_date()
    df = yf_px.fetch(syms, PX_DAYS, last, adjusted=True)
    missing = sorted(set(syms) - set(df["symbol"]))
    path = common.write(df, PANEL)
    print(f"{path.name}: {len(df):,} rows, {df['date'].min().date()} .. {df['date'].max().date()}, "
          f"{df['symbol'].nunique()} of {len(syms)} symbols" + (f"; none for {missing}" if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
