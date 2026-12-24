"""A long Yahoo history of closes and dividends for an ex-date universe, read by shadow/signals/cef_exdate_variants.py.

    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.cef_exdate_hist cef_v1 [--days 800]

WHY ITS OWN FILES. The ex-date books' price panel (<universe>_px.parquet, 120 days, shadow/fetch/yf_px.py) and
ex-date panel (shadow/fetch/exdates.py) are inputs of books the live events book trades. The variants need
more: the previous calendar year's ex-dates with their amounts and the closes around them, and a year of
returns for a residual volatility. Lengthening those files would change a live-traded book's input, so this
module writes two files of its own and never a file another fetcher writes.

Writes, under <state>/panels/ (dividends first, prices last, so a fresh price panel means both were written
by the same run; the price panel is the one a book requires to be dated as-of):
  <universe>_divhist.parquet  [ex_date, symbol, amount]: every dividend Yahoo lists in the window, one row
                              per (symbol, ex-date), dated by its EX-DATE. Yahoo indexes a dividend by its
                              ex-date and lists only those already declared, so a row was public by its
                              ex-date at the latest. Yahoo's amount is the total cash on that ex-date
                              (a regular distribution and a capital-gains distribution together), adjusted
                              for later splits like Yahoo's close, so amount / close is split-invariant.
  <universe>_hist_px.parquet  [date, symbol, close, volume, adj_close, split]: Yahoo's close (split-adjusted,
                              not distribution-adjusted), volume, adjusted close (both), and the split ratio Yahoo
                              records on that session (0 when none). Yahoo's adjustment is not always whole: in
                              a 2026-12-05 pull IGR's closes were re-based only from 2026-01-02 though its split
                              was 2026-09-08, so the signal also guards one-session jumps itself.
Rows dated after the last closed session are dropped (common.last_closed_date). The whole window is
refetched each run. A symbol Yahoo returns nothing for is left out and printed; the signal then refuses
(Unmeasured) on any day such a fund is eligible, so no cut or tau is measured on part of the universe.

BOUNDED. Every Yahoo request carries `timeout=TIMEOUT_S`, and the whole download must finish within DEADLINE_S
(91 funds took 11 s on 2026-12-06). Past the deadline nothing is written and the run exits 1 naming it, so a
stalled server costs one night's history (the books are then Unmeasured on the stale panel), never the nightly
run's other steps and never a half-written panel.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import threading
import time

import pandas as pd

from . import common

HIST_DAYS = 800      # calendar days: the previous calendar year plus a 21-session lead, at the latest as-of in a year
PX_FILE, DIV_FILE = "{u}_hist_px.parquet", "{u}_divhist.parquet"
TIMEOUT_S = 20       # seconds, each Yahoo request (yfinance's `timeout`)
DEADLINE_S = 120     # seconds, the whole download
BATCH = 10           # funds per Yahoo request group (fetch_all)


class DeadlineExceeded(RuntimeError):
    """The download did not finish within DEADLINE_S."""


def _download(deadline_s: float, **kw) -> pd.DataFrame:
    """yf.download(**kw) in a daemon thread, waited on for at most `deadline_s`.

    A per-request timeout alone does not bound the whole: one request per symbol, each allowed TIMEOUT_S. The
    thread is a daemon so a stalled request cannot keep the process alive after main has refused."""
    import yfinance as yf
    box: dict = {}

    def run():
        try:
            box["raw"] = yf.download(**kw)
        except BaseException as e:              # handed to the caller below, never swallowed
            box["err"] = e

    t = threading.Thread(target=run, name="yahoo-download", daemon=True)
    t.start()
    t.join(max(deadline_s, 0))
    if t.is_alive():
        raise DeadlineExceeded(f"Yahoo download not finished within the {DEADLINE_S:g} s deadline (DEADLINE_S)")
    if "err" in box:
        raise box["err"]
    return box["raw"]


def fetch(symbols: list, days: int, last: dt.date, *, deadline_s: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """([date, symbol, close, volume, adj_close, split], [ex_date, symbol, amount]) from one Yahoo download."""
    raw = _download(deadline_s, tickers=sorted(set(symbols)), start=(last - dt.timedelta(days=days)).isoformat(),
                    end=(last + dt.timedelta(days=1)).isoformat(), auto_adjust=False, actions=True,
                    progress=False, group_by="column", threads=False, timeout=TIMEOUT_S)
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo returned no rows at all")
    fields = set(raw.columns.get_level_values(0))
    need = {"Close", "Adj Close", "Volume", "Dividends", "Stock Splits"}
    if not need <= fields:
        raise RuntimeError(f"Yahoo returned no {sorted(need - fields)}")
    px = (raw["Close"].stack().rename("close").to_frame()
          .join(raw["Volume"].stack().rename("volume"))
          .join(raw["Adj Close"].stack().rename("adj_close"))
          .join(raw["Stock Splits"].stack().rename("split"))).reset_index()
    px.columns = ["date", "symbol", "close", "volume", "adj_close", "split"]
    px["date"] = pd.to_datetime(px["date"]).dt.tz_localize(None)
    px = px.dropna(subset=["close"])
    px = px[px["date"].dt.date <= last].sort_values(["date", "symbol"]).reset_index(drop=True)
    if px["split"].isna().any():
        raise RuntimeError("Yahoo returned a close with no split value")
    dv = raw["Dividends"].stack().rename("amount").reset_index()
    dv.columns = ["ex_date", "symbol", "amount"]
    dv["ex_date"] = pd.to_datetime(dv["ex_date"]).dt.tz_localize(None)
    dv = dv[(dv["amount"] > 0) & (dv["ex_date"].dt.date <= last)]
    if dv.duplicated(["symbol", "ex_date"]).any():
        raise RuntimeError("Yahoo listed two dividends for one (symbol, ex-date)")
    return px, dv.sort_values(["ex_date", "symbol"]).reset_index(drop=True)


def fetch_all(symbols: list, days: int, last: dt.date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """`fetch` over BATCH funds at a time, joined and sorted as one download would be.

    WHY. The shadow job shares a small VM with the IBKR Gateway, and one frame of every fund and field was the
    job's largest fetch. DEADLINE_S still bounds the whole: each batch gets only the time left. A batch in which
    Yahoo has nothing for any fund raises, like an empty download, and nothing is written."""
    syms, end = sorted(set(symbols)), time.monotonic() + DEADLINE_S
    parts = [fetch(syms[i:i + BATCH], days, last, deadline_s=end - time.monotonic()) for i in range(0, len(syms), BATCH)]
    px = pd.concat([p for p, _ in parts], ignore_index=True).sort_values(["date", "symbol"], ignore_index=True)
    dv = pd.concat([d for _, d in parts if len(d)] or [parts[0][1]], ignore_index=True)
    return px, dv.sort_values(["ex_date", "symbol"], ignore_index=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("universe")
    ap.add_argument("--days", type=int, default=HIST_DAYS)
    a = ap.parse_args(argv)
    syms = common.universe(a.universe)
    last = common.last_closed_date()
    try:
        px, dv = fetch_all(syms, a.days, last)
    except DeadlineExceeded as e:
        print(f"cef_exdate_hist: {e}; nothing written", file=sys.stderr)
        return 1
    if dv.empty:
        raise RuntimeError(f"Yahoo listed no dividend for any of {len(syms)} symbols in {a.days} days")
    dpath = common.write(dv, DIV_FILE.format(u=a.universe))
    ppath = common.write(px, PX_FILE.format(u=a.universe))
    missing = sorted(set(syms) - set(px["symbol"]))
    print(f"{ppath.name}: {len(px):,} rows, {px['date'].min().date()} .. {px['date'].max().date()}, "
          f"{px['symbol'].nunique()} of {len(syms)} symbols" + (f"; none for {missing}" if missing else ""))
    print(f"{dpath.name}: {len(dv):,} dividends, {dv['ex_date'].min().date()} .. {dv['ex_date'].max().date()}, "
          f"{dv['symbol'].nunique()} symbols")
    return 0


if __name__ == "__main__":
    sys.exit(main())
