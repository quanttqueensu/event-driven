"""IBKR daily bars for a shadow book, read from the trading user's feed directory. OPT-IN and READ ONLY.

    SHADOW_STATE_DIR=<dir> python3 -m shadow.ibkr_feed panel <name> --feed /srv/quantt-ibkr-feed [--universe U]
    python3 -m shadow.ibkr_feed request <slug> --feed /srv/quantt-ibkr-feed --universe U

WHY (team lead, 2026-11-25: "we can trade/interacti with ibrk quotes to run shadow books / test ideas";
B10 of results/ops/IBKR_PAPER_MOVE_2026-11-25.md). The desk's paper books are moving to one IBKR paper
account behind an IB Gateway on the VM. A shadow book may use IBKR's prices, but this user
(`quantt-shadow`) must never reach the Gateway's API port, because the Gateway can send orders. So the
TRADING user's read-only producer (`quantt/twin/feed.py`, on main's side) writes plain files into the feed
directory, and this module only reads them. It imports nothing from `quantt`, opens no socket and names no
order method (shadow/tests/test_boundary.py; shadow/tests/test_ibkr_feed.py). A firewall rule installed
with the Gateway refuses this user's connection to the API port in any case (main's
quantt/deploy/install_twin_vm.sh, THE GUARD).

OPT-IN. No book reads this unless its json names it: a `refresh` command that writes the panel, and a
`panels` entry that reads it (main's docs/RUNBOOK.md 9.7). The engine is unchanged, so every existing
book decides on exactly the data it did; a test fails if a book file names this module before a commit
that means to.

WHAT IS CHECKED before one row is used (a bad feed is a refusal, never a guess):
  * the manifest is the producer's: version 1, its label, `files.bars` named `bars-<run>.csv` (no path);
  * the bars file's sha256 and size are the manifest's (the producer writes the data files first and the
    manifest last, so a match also proves the file is complete);
  * the header is exactly BARS_COLUMNS (pinned on both sides by a test: change both together);
  * every row: a ticker (SYMBOL_RE), an ISO date no later than the manifest's `complete_through`, finite
    positive prices with high >= low, volume >= 0, and the producer's labels (`source` ibkr, `data_type`
    historical, TRADES, regular hours, 1 day); no symbol and date twice.
The newest session directory's newest manifest is read. If that run wrote no bars (it stopped at the
Gateway), the newest earlier run that did is read, and the panel and the printout name the run read
(`feed_run`) and the one skipped: never silent.

WHAT A PANEL HOLDS: [date, symbol, open, high, low, close, volume, source, data_type, feed_session,
feed_run]. `close` is IBKR's daily TRADES bar, NOT the official closing-auction print the engine marks on
(shadow/marks.py): a book that decides on it is still marked on the auction print, and every figure stays
SIMULATED. `volume` is IBKR's number in IBKR's units [U: not measured]. Whether this paper account gets
bars at all, and which market-data type, is measured by the feed's first run on the VM, not here.

THE REQUEST writes `<feed>/requests/<slug>.txt`, one ticker a line, mode 0640, by temporary file and
rename, for the producer's next run (its 19:05 run reads what the 18:50 shadow run asked for; moved from
20:20, quantt/twin/feed.py THE TIMES, at the twin's final review on 2026-11-25). The producer
reads it as hostile input; this writer refuses anything it would reject.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
import re
import stat
import sys
from pathlib import Path

import pandas as pd

LABEL_PREFIX = "IBKR paper-account market data, read through a read-only client."
BARS_COLUMNS = ("symbol", "date", "open", "high", "low", "close", "volume", "wap", "bar_count",
                "source", "data_type", "what_to_show", "use_rth", "bar_size", "fetched_utc")
PANEL_COLUMNS = ["date", "symbol", "open", "high", "low", "close", "volume", "source", "data_type",
                 "feed_session", "feed_run"]
SYMBOL_RE = re.compile(r"^[A-Z]{1,5}(?:\.[A-Z])?$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,63}$")
REQUESTS_DIR = "requests"
MAX_REQUEST_SYMBOLS = 200          # the producer's cap on requested symbols in all (ops/twin/ibkr_feed.json)
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MANIFEST = re.compile(r"^manifest-(\d{8}T\d{6}Z)\.json$")
_BARS = re.compile(r"^bars-\d{8}T\d{6}Z\.csv$")
EXPECT = {"source": "ibkr", "data_type": "historical", "what_to_show": "TRADES", "use_rth": "1", "bar_size": "1 day"}


class FeedError(RuntimeError):
    """The feed cannot be used as it stands; the message names the file and what is wrong."""


def _manifests(feed: Path) -> list:
    """[(session, run, path)] newest first, over every session directory."""
    out = []
    for d in Path(feed).iterdir():
        if not (_DAY.match(d.name) and d.is_dir() and not d.is_symlink()):
            continue
        for f in d.iterdir():
            m = _MANIFEST.match(f.name)
            if m and f.is_file() and not f.is_symlink():
                out.append((d.name, m.group(1), f))
    return sorted(out, reverse=True)


def _num(v: str, what: str) -> float:
    try:
        x = float(v)
    except ValueError:
        raise FeedError(f"{what} {v!r} is not a number") from None
    if not math.isfinite(x):
        raise FeedError(f"{what} {v!r} is not finite")
    return x


def _read_one(path: Path) -> tuple:
    """(manifest, bars frame or None) for one manifest, every check of the module docstring applied."""
    try:
        man = json.loads(path.read_text())
    except ValueError:
        raise FeedError(f"{path} is not JSON") from None
    if not isinstance(man, dict) or man.get("version") != 1 or not str(man.get("label", "")).startswith(LABEL_PREFIX):
        raise FeedError(f"{path} is not a version-1 manifest of the IBKR feed")
    files = man.get("files")
    if not isinstance(files, dict) or "bars" not in files:
        raise FeedError(f"{path} has no files.bars entry")
    b = files["bars"]
    if b is None:
        return man, None
    name = b.get("name") if isinstance(b, dict) else None
    if not (isinstance(name, str) and _BARS.match(name)):
        raise FeedError(f"{path}: bars file {name!r} is not named as the producer names it")
    data_path = path.parent / name
    if data_path.is_symlink() or not data_path.is_file():
        raise FeedError(f"{data_path} is missing or not a regular file")
    data = data_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != b.get("sha256") or len(data) != b.get("bytes"):
        raise FeedError(f"{data_path}: sha256 or size is not the manifest's; the file is not the one it names")
    try:
        through = dt.date.fromisoformat(man["complete_through"])
        session = dt.date.fromisoformat(man["session"])
    except (KeyError, TypeError, ValueError):
        raise FeedError(f"{path}: session or complete_through is not a date") from None
    rows = list(csv.reader(data.decode("ascii").splitlines()))
    if not rows or tuple(rows[0]) != BARS_COLUMNS:
        raise FeedError(f"{data_path}: header is not {BARS_COLUMNS}")
    out, seen = [], set()
    for i, r in enumerate(rows[1:], 2):
        if len(r) != len(BARS_COLUMNS):
            raise FeedError(f"{data_path} line {i}: {len(r)} fields, not {len(BARS_COLUMNS)}")
        rec = dict(zip(BARS_COLUMNS, r))
        if not SYMBOL_RE.match(rec["symbol"]):
            raise FeedError(f"{data_path} line {i}: not a ticker")
        try:
            d = dt.date.fromisoformat(rec["date"])
        except ValueError:
            raise FeedError(f"{data_path} line {i}: date is not ISO") from None
        if d > through:
            raise FeedError(f"{data_path} line {i}: a bar dated {d}, after complete_through {through}")
        for k, v in EXPECT.items():
            if rec[k] != v:
                raise FeedError(f"{data_path} line {i}: {k} is {rec[k]!r}, not {v!r}")
        o, h, lo, c = (_num(rec[k], f"line {i} {k}") for k in ("open", "high", "low", "close"))
        v = _num(rec["volume"], f"line {i} volume")
        if min(o, h, lo, c) <= 0 or h < max(o, c, lo) or lo > min(o, c) or v < 0:
            raise FeedError(f"{data_path} line {i}: not a bar")
        if (rec["symbol"], d) in seen:
            raise FeedError(f"{data_path} line {i}: {rec['symbol']} {d} twice")
        seen.add((rec["symbol"], d))
        out.append({"date": pd.Timestamp(d), "symbol": rec["symbol"], "open": o, "high": h, "low": lo, "close": c,
                    "volume": v, "source": rec["source"], "data_type": rec["data_type"],
                    "feed_session": session.isoformat(), "feed_run": man.get("run")})
    if len(out) != b.get("rows"):
        raise FeedError(f"{data_path}: {len(out)} rows, the manifest says {b.get('rows')}")
    return man, pd.DataFrame(out, columns=PANEL_COLUMNS)


def read_bars(feed: Path) -> tuple:
    """(bars, manifest, notes) from the newest run that wrote bars. Raises FeedError when none can be used."""
    feed = Path(feed)
    if not feed.is_dir():
        raise FeedError(f"{feed} is not a directory (is the feed installed? main's docs/RUNBOOK.md 9.7)")
    notes = []
    for session, run, path in _manifests(feed):
        man, df = _read_one(path)
        if df is None:
            notes.append(f"run {run} of {session} wrote no bars ({man.get('stopped')}); an earlier run is read")
            continue
        return df, man, notes
    raise FeedError(f"{feed} holds no manifest with bars")


def panel(feed: Path, name: str, universe: list | None, out=sys.stdout) -> Path:
    """Write <state>/panels/<name>.parquet from the newest bars; print what the universe lacks and why."""
    from .fetch import common
    if not re.fullmatch(r"[a-z0-9_]{1,64}", name):
        raise FeedError(f"panel name {name!r} must be lower-case letters, digits and underscores")
    df, man, notes = read_bars(feed)
    if universe is not None:
        df = df[df["symbol"].isin(set(universe))].reset_index(drop=True)
    for n in notes:
        print(f"NOTE {n}", file=out)
    path = common.write(df.sort_values(["date", "symbol"]).reset_index(drop=True), f"{name}.parquet")
    why = {u["symbol"]: u["reason"] for u in man.get("unmeasured") or [] if isinstance(u, dict) and "symbol" in u}
    missing = sorted(set(universe or []) - set(df["symbol"]))
    print(f"{path.name}: {len(df):,} rows from IBKR feed run {man.get('run')} (session {man.get('session')}, "
          f"complete through {man.get('complete_through')}), {df['symbol'].nunique()} symbol(s)"
          + (f"; {len(missing)} UNMEASURED" if missing else ""), file=out)
    for s in missing:
        print(f"  UNMEASURED {s}: {why.get(s, 'not in the feed (not requested, or over its cap)')}", file=out)
    return path


def write_request(feed: Path, slug: str, symbols: list) -> tuple:
    """(<feed>/requests/<slug>.txt, [symbols left out]). The symbols one a line, 0640, by temporary file
    and rename. A symbol the producer would reject is left out and RETURNED (the caller prints it); none
    valid, or more than the producer's cap, refuses and writes nothing."""
    if not SLUG_RE.match(slug or ""):
        raise FeedError(f"slug {slug!r} must be a book's slug (lower-case letters, digits, underscores)")
    allsyms = sorted({s for s in symbols if isinstance(s, str)})
    syms = [s for s in allsyms if SYMBOL_RE.match(s)]
    left_out = [s for s in allsyms if not SYMBOL_RE.match(s)]
    if not syms:
        raise FeedError("no symbol the producer would accept; nothing written")
    if len(syms) > MAX_REQUEST_SYMBOLS:
        raise FeedError(f"{len(syms)} symbols is over the producer's cap of {MAX_REQUEST_SYMBOLS}; nothing written")
    d = Path(feed) / REQUESTS_DIR
    st = os.lstat(d)
    if not stat.S_ISDIR(st.st_mode):
        raise FeedError(f"{d} is not a directory (a symlink is refused)")
    tmp = d / f".{slug}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
    try:
        os.fchmod(fd, 0o640)
        os.write(fd, ("".join(s + "\n" for s in syms)).encode("ascii"))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, d / f"{slug}.txt")
    return d / f"{slug}.txt", left_out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("panel")
    p.add_argument("name")
    p.add_argument("--feed", type=Path, required=True)
    p.add_argument("--universe", default=None)
    r = sub.add_parser("request")
    r.add_argument("slug")
    r.add_argument("--feed", type=Path, required=True)
    r.add_argument("--universe", required=True)
    a = ap.parse_args(argv)
    from .fetch import common
    try:
        if a.cmd == "panel":
            panel(a.feed, a.name, common.universe(a.universe) if a.universe else None)
        else:
            syms = common.universe(a.universe)
            path, left_out = write_request(a.feed, a.slug, syms)
            print(f"{path}: {len(syms) - len(left_out)} symbol(s) asked of the next feed run"
                  + (f"; {len(left_out)} left out, not tickers the feed takes: {left_out[:10]}" if left_out else ""))
    except FeedError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
