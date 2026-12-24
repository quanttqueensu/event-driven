"""Nightly closes and volumes for the funds that Invesco, Advisors and SmartTrust unit trusts are about to stop selling.

    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.uit_other_px

shadow/fetch/uit_px.py's rule on the other calendar (shadow/universes/uit_terminations_other_v1.csv), written to its own panel. It is a
separate file so that a failed fetch here cannot stop the first termination books. Yahoo only; no key and no contact header.
"""
from __future__ import annotations

import sys

from ..signals import uit_termination as sig
from ..signals import uit_termination_other as other
from . import common, uit_px, yf_px

PANEL = "uit_terminations_other_v1_px.parquet"


def main(argv=None) -> int:
    last = common.last_closed_date()
    syms = uit_px.symbols_needed(sig.read_calendar(sig._csv(other.CALENDAR)), last)
    df = yf_px.fetch(syms, uit_px.PX_DAYS, last)
    missing = sorted(set(syms) - set(df["symbol"]))
    path = common.write(df, PANEL)
    print(f"{path.name}: {len(df):,} rows, {df['date'].min().date()} .. {df['date'].max().date()}, "
          f"{df['symbol'].nunique()} of {len(syms)} funds" + (f"; none for {missing}" if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
