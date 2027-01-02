"""Build ops/sleeves/crash_returns_2020-03.csv: each Core and C4 fund's total return, close of 2020-03-11 to 2020-03-18.

    python3 scripts/data/build_crash_returns.py [--data DIR] [--etf-adjclose FILE]

Read by quantt/sleeves/crash_budget.py. Every input is a yfinance panel this repository already fetches: the raw closes
and ex-date cash amounts of `data/cef/` (Core's funds) and `data/cef_families/` (C4's). A day's return is
(close + cash) / previous close - 1. No CRSP column is read: this file is public. A fund first listed after the week
gets an empty return and its first panel date; a fund listed before it with a missing close raises, naming it.
AMLP, the one name C4 may hold that is not a fund of its spec, comes from the adjusted-close panel --etf-adjclose
names, and is left out of the file when that is not given."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "ops" / "sleeves" / "crash_returns_2020-03.csv"
BASE, LAST, SESSIONS = pd.Timestamp("2020-03-11"), pd.Timestamp("2020-03-18"), 6
SPECS = {"cef": "cef_discount", "c4": "c4_families"}


def universe(book: str) -> list:
    return list(json.loads((REPO / "ops" / "specs" / f"{SPECS[book]}.frozen.json").read_text())["frozen"]["universe"])


def week_return(close: pd.Series, cash: pd.Series, who: str) -> float:
    """Compounded return over the week from the closes on its six sessions, ex-date cash added on its day."""
    c = close[(close.index >= BASE) & (close.index <= LAST)]
    if len(c) != SESSIONS or c.isna().any() or not (c > 0).all():
        raise SystemExit(f"{who}: {int(c.notna().sum())} of {SESSIONS} closes from {BASE.date()} to {LAST.date()}")
    d = cash.reindex(c.index).fillna(0.0)          # a session with no ex-date row paid nothing; this is not a missing price
    return float(((c + d) / c.shift(1)).iloc[1:].prod() - 1.0)


def rows(book: str, px: pd.DataFrame, cash: pd.DataFrame) -> list:
    out = []
    for s in sorted(universe(book)):
        p = px[px.ticker == s].set_index("date").close.sort_index()
        if p.empty:
            raise SystemExit(f"{s} has no row in the {book} price panel")
        if p.index[0] > BASE:
            out.append((s, book, "", p.index[0].date().isoformat()))
        else:
            out.append((s, book, f"{week_return(p, cash[cash.ticker == s].groupby('date').cash.sum(), s):.4f}", ""))
    return out


def read(path: Path, names: dict) -> pd.DataFrame:
    d = pd.read_parquet(path).rename(columns=names)
    return d.assign(date=pd.to_datetime(d["date"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=REPO / "data")
    ap.add_argument("--etf-adjclose", type=Path)
    a = ap.parse_args(argv)
    got = rows("cef", read(a.data / "cef" / "cef_prices.parquet", {}),
               read(a.data / "cef" / "cef_distributions.parquet", {"ex_date": "date", "amount": "cash"}))
    got += rows("c4", read(a.data / "cef_families" / "cef_prices.parquet", {}),
                read(a.data / "cef_families" / "cef_actions.parquet", {"dividends": "cash"}))
    if a.etf_adjclose:
        e = pd.read_parquet(a.etf_adjclose)["AMLP"].dropna()
        e.index = pd.to_datetime(e.index)
        got.append(("AMLP", "c4", f"{week_return(e, pd.Series(dtype=float), 'AMLP'):.4f}", ""))
    OUT.write_text("symbol,book,ret,first_listed\n" + "".join(",".join(r) + "\n" for r in got))
    print(f"{OUT.relative_to(REPO)}: {len(got)} rows, {sum(r[2] == '' for r in got)} first listed after the week")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
