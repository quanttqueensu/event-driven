"""The C4 ETF books' own panels: adjusted closes of C4's held funds and every ETF they can hold, and IBKR fees.

    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.c4_etf px     # Yahoo, after shadow.fetch.c4_plans
    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.c4_etf fees   # from the stamps shadow.fetch.ibkr_borrow stored

Read by c4_fee_cut (which runs both commands: it sorts first of the C4 books), c4_fee_cut_cefetf and
c4_pcef_hedge (which sort after it and refresh nothing, as c4_spy_hedge reads what c4_mirror built).

WHY THEIR OWN PANELS. Each of these books is paired on the private scoreboard, which compares sessions only
where both decisions read the same bytes for every panel name they share. With c4_mirror they share `plans`
alone (the same file, rebuilt from the same feed); these prices and fees carry their own names, so a second
Yahoo fetch never makes a pair's sessions "different panels".

WHY A SMALL FEE PANEL, NOT THE COLLECTOR'S. The engine reads a whole panel into memory, and the collector keeps
one 20,000-row file per stamp under a unit capped for the whole run (shadow/fetch/ibkr_borrow.py). This reads
only the stamps of the last LOOKBACK_DAYS, only the rows of the symbols these books can hold, and writes one
row per (stamp, symbol): `listed` False where IBKR's file did not name the symbol, feerate NaN where it named
no number. Nothing is filled; the signal decides what an unknown fee means (an absence from the newest stamp: cut).

WHY A DEADLINE ON THE PRICES. A stalled Yahoo call would hold the nightly run. `px` asks Yahoo with an explicit
per-request timeout (REQUEST_S) and gives the whole fetch DEADLINE_S, as ibkr_borrow bounds its download; past
it, nothing is written and the command exits non-zero, so the books decide on yesterday's panel or not at all
(their freshness gate). The parsing is yf_px.fetch's (adjusted), repeated in `fetch_px` because yf_px.fetch
takes no timeout; a test holds the two equal on one Yahoo frame.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import threading
from pathlib import Path

import pandas as pd

from ..signals import c4_fee_cut, c4_pcef_hedge
from . import c4_plans, c4_px, common
from . import ibkr_borrow as ib

PX_PANEL = "c4_etf_px_v1.parquet"
FEE_PANEL = "c4_fee_v1.parquet"
LOOKBACK_DAYS = 30        # calendar days of stamps carried; the rule reads c4_fee_cut.FEE_MAX_AGE sessions of them
FEE_COLS = ["first_seen", "stamp", "fetched_at", "sym", "listed", "feerate", "feerate_raw"]
ETFS = tuple(sorted(set(c4_fee_cut.CANDIDATES) | set(c4_fee_cut.CEF_ETFS) | {c4_pcef_hedge.HEDGE}))
REQUEST_S = 30            # Yahoo, per request
DEADLINE_S = 120          # the whole price fetch


def fetch_px(symbols: list, days: int, last: dt.date) -> pd.DataFrame:
    """yf_px.fetch(..., adjusted=True), with an explicit per-request timeout."""
    import yfinance as yf
    raw = yf.download(symbols, start=(last - dt.timedelta(days=days)).isoformat(),
                      end=(last + dt.timedelta(days=1)).isoformat(),
                      auto_adjust=False, progress=False, group_by="column", threads=False, timeout=REQUEST_S)
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo returned no rows at all")
    if "Adj Close" not in raw.columns.get_level_values(0):
        raise RuntimeError("Yahoo returned no 'Adj Close'; total returns cannot be built")
    out = (raw["Close"].stack().rename("close").to_frame()
           .join(raw["Volume"].stack().rename("volume"))
           .join(raw["Adj Close"].stack().rename("adj_close"))).reset_index()
    out.columns = ["date", "symbol", *out.columns[2:]]
    out["date"] = pd.to_datetime(out["date"]).dt.tz_localize(None)
    out = out.dropna(subset=["close"])
    return out[out["date"].dt.date <= last].sort_values(["date", "symbol"]).reset_index(drop=True)


def within_deadline(fn, *args):
    """fn(*args) on a daemon thread; past DEADLINE_S, TimeoutError (the thread is abandoned, never waited for)."""
    box: dict = {}

    def run():
        try:
            box["out"] = fn(*args)
        except BaseException as e:          # noqa: BLE001 - re-raised below, in the caller's thread
            box["err"] = e
    t = threading.Thread(target=run, name="c4_etf_px", daemon=True)
    t.start()
    t.join(DEADLINE_S)
    if t.is_alive():
        raise TimeoutError(f"the Yahoo price fetch did not finish within {DEADLINE_S}s; nothing written")
    if "err" in box:
        raise box["err"]
    return box["out"]


def symbols(plans: pd.DataFrame) -> list:
    """Every fund any plan in the feed holds, and every ETF the C4 ETF books can hold."""
    return sorted(set(plans.loc[plans["shares"] != 0, "symbol"]) | set(ETFS))


def stamp_files(panels: Path, last: dt.date) -> list:
    """The collector's parsed stamps whose #BOF date is within LOOKBACK_DAYS of `last`."""
    d = panels / ib.PANEL_DIR
    out = []
    for p in (sorted(d.glob("usa_*.parquet")) if d.exists() else []):
        stamp = dt.datetime.strptime(p.stem.removeprefix("usa_"), "%Y%m%dT%H%M%S")
        if stamp.date() >= last - dt.timedelta(days=LOOKBACK_DAYS):
            out.append(p)
    return out


def fee_rows(files: list, syms: list) -> pd.DataFrame:
    """One row per (stamp, symbol), read with the symbol filter pushed into the parquet read."""
    import pyarrow.parquet as pq
    frames = []
    for f in files:
        head = pq.read_table(f, columns=["stamp", "first_seen", "fetched_at"]).slice(0, 1).to_pandas()
        if head.empty:
            raise ib.BorrowFileError(f"{f.name} holds no rows")
        got = pq.read_table(f, columns=["stamp", "sym", "feerate", "feerate_raw"],
                            filters=[("sym", "in", list(syms))]).to_pandas()
        if (got["stamp"] != head["stamp"].iloc[0]).any() or got["sym"].duplicated().any():
            raise ib.BorrowFileError(f"{f.name} is not one stamp with one row per symbol")
        m = pd.DataFrame({"sym": list(syms)}).merge(got[["sym", "feerate", "feerate_raw"]], on="sym", how="left",
                                                    indicator=True)
        m["listed"] = m.pop("_merge").eq("both")
        for c in ("first_seen", "stamp", "fetched_at"):
            m[c] = head[c].iloc[0]
        frames.append(m)
    out = pd.concat(frames, ignore_index=True)[FEE_COLS]
    return out.astype({"feerate": "float64", "listed": "bool"}).sort_values(["first_seen", "stamp", "sym"]).reset_index(drop=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m shadow.fetch.c4_etf")
    ap.add_argument("part", choices=("px", "fees"))
    a = ap.parse_args(argv)
    panels = common.panels_dir()
    syms = symbols(pd.read_parquet(panels / c4_plans.PANEL))
    last = common.last_closed_date()
    if a.part == "px":
        df = within_deadline(fetch_px, syms, c4_px.PX_DAYS, last)
        missing = sorted(set(syms) - set(df["symbol"]))
        path = common.write(df, PX_PANEL)
        print(f"{path.name}: {len(df):,} rows, {df['date'].min().date()} .. {df['date'].max().date()}, "
              f"{df['symbol'].nunique()} of {len(syms)} symbols" + (f"; none for {missing}" if missing else ""))
        return 0
    files = stamp_files(panels, last)
    if not files:
        raise ib.BorrowFileError(f"no IBKR borrow stamp under {panels / ib.PANEL_DIR} in the {LOOKBACK_DAYS} days to {last}")
    df = fee_rows(files, syms)
    path = common.write(df, FEE_PANEL)
    newest = df[df["stamp"] == df["stamp"].max()]
    print(f"{path.name}: {len(files)} stamp(s), first seen {df['first_seen'].min().date()} .. "
          f"{df['first_seen'].max().date()}; newest {newest['stamp'].iloc[0]}: {int(newest['listed'].sum())} of "
          f"{len(syms)} symbols listed, {int(newest['feerate'].notna().sum())} with a fee")
    return 0


if __name__ == "__main__":
    sys.exit(main())
