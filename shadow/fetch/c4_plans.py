"""Read the C4 plan feed (written by the trading user's export) into the panel the C4 shadow books decide on."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

from . import common

PANEL = "c4_plans_v1.parquet"
COLUMNS = ["asof", "session_date", "plan_sha", "equity", "symbol", "shares", "close"]
_SYMBOL = re.compile(r"[A-Z]{1,5}(?:[./][A-Z])?")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class FeedError(ValueError):
    """A feed file the reader refuses, naming it."""


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def read_file(path: Path) -> list[dict]:
    """One feed file as panel rows; raises FeedError naming the file and the field."""
    try:
        rec = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise FeedError(f"{path}: not readable JSON ({type(e).__name__})") from None
    need = [k for k in ("book", "session_date", "asof", "plan_sha", "equity", "targets") if k not in rec]
    if need:
        raise FeedError(f"{path}: missing {need}")
    if rec["book"] != "c4":
        raise FeedError(f"{path}: book {rec['book']!r} is not c4")
    try:
        session, asof = dt.date.fromisoformat(rec["session_date"]), dt.date.fromisoformat(rec["asof"])
    except (TypeError, ValueError):
        raise FeedError(f"{path}: session_date or asof is not a date") from None
    if session.isoformat() != Path(path).stem or not asof < session:
        raise FeedError(f"{path}: session_date {session} / asof {asof} do not match the file name, or asof is not earlier")
    if not (isinstance(rec["plan_sha"], str) and rec["plan_sha"]):
        raise FeedError(f"{path}: plan_sha is not a non-empty string")
    if not (_num(rec["equity"]) and rec["equity"] > 0):
        raise FeedError(f"{path}: equity {rec['equity']!r} is not a positive number")
    t = rec["targets"]
    if not (isinstance(t, dict) and t):
        raise FeedError(f"{path}: targets is not a non-empty object")
    rows = []
    for sym, v in sorted(t.items()):
        if not (isinstance(sym, str) and _SYMBOL.fullmatch(sym)):
            raise FeedError(f"{path}: {sym!r} is not a ticker")
        if not (isinstance(v, dict) and isinstance(v.get("shares"), int) and not isinstance(v["shares"], bool)):
            raise FeedError(f"{path}: {sym}: shares is not a whole number")
        if "close" not in v:
            raise FeedError(f"{path}: {sym}: no close key (null is how the export says the plan had none)")
        c = v["close"]
        if c is not None and not (_num(c) and c > 0):
            raise FeedError(f"{path}: {sym}: close {c!r} is neither null nor a positive number")
        rows.append({"asof": pd.Timestamp(asof), "session_date": pd.Timestamp(session), "plan_sha": rec["plan_sha"],
                     "equity": float(rec["equity"]), "symbol": sym, "shares": v["shares"],
                     "close": float("nan") if c is None else float(c)})   # NaN: no close in the plan, never a price
    return rows


def read_feed(feed_dir: Path) -> pd.DataFrame:
    """Every `<session_date>.json` in the feed directory as one long frame."""
    feed_dir = Path(feed_dir)
    if not feed_dir.is_dir():
        raise FeedError(f"{feed_dir} is not a directory: the C4 feed export is not installed or cannot be read")
    rows, seen = [], {}
    for p in sorted(feed_dir.glob("*.json")):
        if not _DAY.fullmatch(p.stem):
            raise FeedError(f"{p}: not a <YYYY-MM-DD>.json feed file")
        got = read_file(p)
        a = got[0]["asof"]
        if a in seen:
            raise FeedError(f"{p} and {seen[a]} both carry as-of {a.date()}")
        seen[a] = p
        rows += got
    df = pd.DataFrame(rows, columns=COLUMNS)
    return df.astype({"shares": "int64", "equity": "float64", "close": "float64"})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed-dir", type=Path, required=True)
    a = ap.parse_args(argv)
    df = read_feed(a.feed_dir)
    path = common.write(df, PANEL)
    last = df["asof"].max().date() if len(df) else "none"
    print(f"{path.name}: {df['plan_sha'].nunique()} plan(s), last as-of {last}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
