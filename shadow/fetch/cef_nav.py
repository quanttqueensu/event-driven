"""Nightly net asset values for a closed-end-fund universe, from Yahoo Finance.

    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.cef_nav cef_v1 [--days 45]

Writes <state>/panels/<universe>_nav.parquet: [date, symbol, nav], symbol being the FUND's ticker. Yahoo
lists a fund's NAV as the close of its own symbol; shadow/universes/<universe>_nav.csv maps one to the other
and must cover the universe exactly. The whole window is refetched each night, so a corrected NAV arrives.

THE NEWEST DATE IS NOT RELIABLE. Yahoo can carry a fund's last NAV forward until the sponsor's figure
arrives (ten of 91 funds were later corrected for 2026-12-24, none for an earlier date). The panel keeps
the row; the signal that reads it never uses the decision date's own (shadow/signals/cef_exdate_dear.py).

A download past DEADLINE_S, no answer at all, or a value of zero or less writes nothing and exits non-zero: the
signal then finds no NAV for a session it needs and refuses. A fund with no value is left out and printed, and
the signal's own cover test decides whether the rest are enough.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
import time

import pandas as pd

from . import common

DAYS, BATCH = 45, 10
TIMEOUT_S, DEADLINE_S = 20, 240      # each Yahoo request; the start of the last batch


def nav_symbols(universe: str) -> dict:
    """{nav symbol: fund}, refusing a map that does not cover the universe one to one."""
    path = common.engine.REPO / "shadow" / "universes" / f"{universe}_nav.csv"
    rows = list(csv.DictReader(open(path)))
    out = {r["nav_symbol"]: r["symbol"] for r in rows}
    if len(out) != len(rows) or sorted(out.values()) != sorted(common.universe(universe)):
        raise ValueError(f"{path} does not map the {universe} universe one to one")
    return out


def fetch(symbols: dict, days: int, last: dt.date) -> pd.DataFrame:
    import yfinance as yf
    names, t0, parts = sorted(symbols), time.monotonic(), []
    for i in range(0, len(names), BATCH):
        if time.monotonic() - t0 > DEADLINE_S:
            raise RuntimeError(f"NAV download not finished within {DEADLINE_S} s")
        raw = yf.download(names[i:i + BATCH], start=(last - dt.timedelta(days=days)).isoformat(),
                          end=(last + dt.timedelta(days=1)).isoformat(), auto_adjust=False, progress=False,
                          group_by="column", threads=False, timeout=TIMEOUT_S)
        if raw is None or raw.empty:
            continue                         # the last batch holds one fund: nothing for it costs that fund only
        parts.append(raw["Close"].stack().rename("nav").reset_index().set_axis(["date", "symbol", "nav"], axis=1))
    if not parts:
        raise RuntimeError("Yahoo returned no NAV at all")
    out = pd.concat(parts, ignore_index=True).dropna(subset=["nav"])
    out["date"] = pd.to_datetime(out["date"]).dt.tz_localize(None)
    out["symbol"] = out["symbol"].map(symbols)
    if out["symbol"].isna().any() or (out["nav"] <= 0).any() or out.duplicated(["date", "symbol"]).any():
        raise RuntimeError("Yahoo returned a series not asked for, a NAV of zero or less, or two NAVs for one fund and day")
    return out[out["date"].dt.date <= last].sort_values(["date", "symbol"]).reset_index(drop=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("universe")
    ap.add_argument("--days", type=int, default=DAYS)
    a = ap.parse_args(argv)
    m = nav_symbols(a.universe)
    df = fetch(m, a.days, common.last_closed_date())
    if df.empty:
        raise RuntimeError("Yahoo returned no NAV in the window")
    path = common.write(df, f"{a.universe}_nav.parquet")
    newest = df["date"].max()
    missing = sorted(set(m.values()) - set(df["symbol"]))
    print(f"{path.name}: {len(df):,} rows, {df['date'].min().date()} .. {newest.date()} "
          f"({int((df['date'] == newest).sum())} funds that day), "
          f"{df['symbol'].nunique()} of {len(m)} funds" + (f"; none for {missing}" if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
