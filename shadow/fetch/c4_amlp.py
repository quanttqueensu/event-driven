"""The panels of the two C4 rule books: closes and fund values of C4's 74 funds with AMLP's close, and each book's own record.

    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.c4_amlp cef          # Yahoo; run by c4_amlp_hedge, read by both
    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.c4_amlp own <slug>   # the book's stored decisions, as a panel

WHY A PANEL OF ITS OWN. The plan feed carries what C4 decided to hold, after its band. A ceiling applied before
the band needs the target, which only the fund values give. Prod's panel is not readable by the shadow user, and
these books must not write near it, so the same symbols are fetched again with prod's own symbol map and its own
split rulings and bar guard (scripts/cef/data_books.py, scripts/cef/data_guards.py). A refusal of any of them
writes nothing: the panel stays old and the books' freshness gate stops them.

WHY THE OWN RECORD. The band trades from what the book holds, and a signal sees panels only. The stored decisions
are what it holds, so they are handed to it as a panel; a decision without a name is one row with symbol "".
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys

import numpy as np
import pandas as pd

from .. import engine
from ..signals.c4_amlp_hedge import NO_FUND_VALUE
from . import common
from .c4_etf import REQUEST_S, within_deadline

CEF_PANEL = "c4_funds_v1.parquet"
CEF_COLS = ["date", "symbol", "close", "volume", "nav"]
OWN_COLS = ["asof", "written_at", "symbol", "weight"]
DAYS = 540                # calendar days: the z window's 252 sessions, the 20 the sleeve asks beyond it, and slack


def _yahoo(symbols: list, days: int, last: dt.date) -> pd.DataFrame:
    """[date, symbol, close, volume, split], unadjusted for distributions; rows without a close are left out."""
    import yfinance as yf
    raw = yf.download(symbols, start=(last - dt.timedelta(days=days)).isoformat(), end=(last + dt.timedelta(days=1)).isoformat(),
                      auto_adjust=False, actions=True, progress=False, group_by="column", threads=False, timeout=REQUEST_S)
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo returned no rows at all")
    if "Stock Splits" not in raw.columns.get_level_values(0):
        raise RuntimeError("Yahoo returned no 'Stock Splits'; a split could not be seen")
    out = (raw["Close"].stack().rename("close").to_frame().join(raw["Volume"].stack().rename("volume"))
           .join(raw["Stock Splits"].stack().rename("split"))).reset_index()
    out.columns = ["date", "symbol", *out.columns[2:]]
    out["date"] = pd.to_datetime(out["date"]).dt.tz_localize(None).dt.normalize()
    out = out[np.isfinite(out["close"].astype(float)) & (out["close"] > 0)]
    return out[out["date"].dt.date <= last].sort_values(["symbol", "date"]).reset_index(drop=True)


def fund_panel(days: int, last: dt.date, get=_yahoo) -> pd.DataFrame:
    """Every fund's close and value on one share basis, and the hedge's close with no value."""
    from scripts.cef import data_books as books
    from scripts.cef import data_guards as guards
    fam, nav_of = books.c4_universe(), books.c4_nav_symbols()
    raw = get(sorted([*fam, *NO_FUND_VALUE, *nav_of.values()]), days, last)
    missing = sorted({*fam, *nav_of.values(), *NO_FUND_VALUE} - set(raw["symbol"]))
    if missing:
        raise RuntimeError(f"Yahoo returned nothing for {missing}")
    fund_of = {v: k for k, v in nav_of.items()}
    px = raw[raw["symbol"].isin(fam)].rename(columns={"symbol": "ticker"}).reset_index(drop=True)
    nav = raw[raw["symbol"].isin(fund_of)].assign(ticker=lambda x: x["symbol"].map(fund_of))
    nav = nav.rename(columns={"close": "nav"})[["date", "ticker", "nav"]].reset_index(drop=True)
    rulings = guards.load_fetch_split_rulings(books.C4_FETCH_SPLIT_RULINGS)
    declared = [(r.ticker, r.date, float(r.split)) for r in px[px["split"].fillna(0) != 0].itertuples()]
    unruled = guards.unruled_declared_splits(declared, rulings)
    hs = raw[raw["symbol"].isin(NO_FUND_VALUE) & (raw["split"].fillna(0) != 0)]
    if unruled or len(hs):
        raise guards.PriceBasisError(f"a split without a ruling: {unruled or hs[['symbol', 'date', 'split']].to_dict('records')}")
    px, _ = guards.to_nav_basis(px[["date", "ticker", "close", "volume"]], nav, rulings, context="shadow c4_amlp")
    w = lambda f, c: f.pivot(index="date", columns="ticker", values=c)                              # noqa: E731
    guards.guard_closes(w(px, "close"), cols=sorted(fam), lo=px["date"].min(), hi=px["date"].max(), nav=w(nav, "nav"),
                        splits=None, rulings=None, context="shadow c4_amlp")
    out = px.merge(nav, on=["date", "ticker"], how="outer").rename(columns={"ticker": "symbol"})
    h = raw.loc[raw["symbol"].isin(NO_FUND_VALUE), ["date", "symbol", "close", "volume"]].assign(nav=np.nan)
    out = pd.concat([out, h], ignore_index=True)[CEF_COLS].astype({"close": float, "volume": float, "nav": float})
    return out.sort_values(["date", "symbol"]).reset_index(drop=True)


def own_record(slug: str) -> pd.DataFrame:
    """Each stored decision of one book: one row per name, or one row with symbol "" when it held nothing."""
    if not re.fullmatch(r"[a-z0-9_]+", slug):
        raise ValueError(f"{slug!r} is not a book's slug")
    rows = []
    for p in sorted((engine.state_dir() / slug / "decisions").glob("*.json")):
        r = json.loads(p.read_text())
        for s, w in (r["weights"] or {"": 0.0}).items():
            rows.append({"asof": pd.Timestamp(r["asof"]), "written_at": r["written_at"], "symbol": s, "weight": float(w)})
    return pd.DataFrame(rows, columns=OWN_COLS).astype({"asof": "datetime64[ns]", "written_at": str, "symbol": str, "weight": float})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m shadow.fetch.c4_amlp")
    ap.add_argument("part", choices=("cef", "own"))
    ap.add_argument("slug", nargs="?")
    a = ap.parse_args(argv)
    if (a.part == "own") != (a.slug is not None):
        ap.error("`own` takes a book's slug, `cef` takes none")
    if a.part == "own":
        df = own_record(a.slug)
        path = common.write(df, f"{a.slug}_own_v1.parquet")
        print(f"{path.name}: {df['asof'].nunique()} decision(s)")
        return 0
    df = within_deadline(fund_panel, DAYS, common.last_closed_date())
    path = common.write(df, CEF_PANEL)
    last = df["date"].max()
    n = int((df["date"].eq(last) & df["nav"].notna()).sum())
    print(f"{path.name}: {len(df):,} rows, {df['date'].min().date()} .. {last.date()}; {n} fund values dated the last session")
    return 0


if __name__ == "__main__":
    sys.exit(main())
