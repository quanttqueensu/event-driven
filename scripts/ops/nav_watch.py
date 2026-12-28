#!/usr/bin/env python3
"""Save what the data vendor shows for each fund's NAV at each look, and say later how often a decision
read a value that was not final. READ-ONLY for the books: one CSV of its own and nothing else.

WHY. The books decide on NAV(D) from 06:00 ET on D+1 (`docs/RUNNER.md`, the late-NAV ruling of
2026-11-24), and the vendor keeps correcting NAV(D) after that. The panels keep only the last value, so
nothing on the machine can say what a decide at 14:30 would have read in place of the one at 06:00. The
question "should the books decide again later in the day?" needs that record first. This keeps it. It
changes no decision: nothing in `quantt/` reads its file, and nothing should.

WHY ITS OWN FETCH AND NOT THE PANEL. `scripts/cef/fetch_daily.py` writes the panels the books trade on,
and a second writer during the day would change what a retried decide sees. This asks the same vendor for
the same symbols (`resolve_data_book(...).nav_symbol`) and never opens a panel, a lock or a broker.

WHAT A ROW IS. One dated NAV as one look showed it: `seen_utc, slot, book, ticker, nav_date, nav, status`.
Each look saves the last KEEP sessions up to D, because the later looks at a date are what show its final
value. `status` is `ok`, `absent` (the vendor answered and had no usable value for that date) or
`error:<type>` (it did not answer), `not_asked` (a send window opened before its turn). A gap is recorded as a gap, never as the previous value.

FINAL means the value in the latest look at least FINAL_AFTER trading days after the NAV's own date. Until
one exists the date is counted as not yet known, and is left out of the share.

THE CLOCK. Slots are New York times. `look` refuses from 15:15 to 16:05 ET, and from 12:20 to 13:05 ET for
early closes, so that it does not share the small VM with a send, and refuses a day that is not a trading day.
The clock is read again before each fund, because a slow look at 74 funds begun at 15:14 would otherwise run on
into the window: it stops there and records the rest as not asked. The day D it asks about is the last trading
day before today, the day the 06:00 decide uses.

THE FILE. `--out` anywhere under this clone's `data/`, links followed, is refused: the books decide on the panels
there, and this must not be able to put a file beside them.

    python3 -m scripts.ops.nav_watch look --book cef --out <state>/nav_watch.csv
    python3 -m scripts.ops.nav_watch report --out <state>/nav_watch.csv

WHERE IT RUNS. Nothing schedules this file: a timer is a release decision. Two looks a session answer the
question, 06:05 ET (just after the books may decide) and 14:30 ET. The laptop is preferred. On the VM, give
it a folder outside every clone, `nice` it, and run one book at a time: that machine is short of memory."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from ops.schedule import nyse_calendar as cal  # noqa: E402

NY = ZoneInfo("America/New_York")
KEEP = 6
FINAL_AFTER = 3
QUIET = ((dt.time(12, 20), dt.time(13, 5)), (dt.time(15, 15), dt.time(16, 5)))
FIELDS = ("seen_utc", "slot", "book", "ticker", "nav_date", "nav", "status")
BOOKS = {"cef": REPO / "ops/books/cef_discount_book.json", "c4": REPO / "ops/books/c4_families_book.json"}
CENT = 0.005
DATA = REPO / "data"


class Refused(RuntimeError):
    """This look must not run now, or its file is not one of ours."""


def sessions_back(day: dt.date, n: int) -> list:
    """The `n` trading days ending at `day`, oldest first."""
    out = [day]
    while len(out) < n:
        out.append(cal.previous_trading_day(out[-1]))
    return out[::-1]


def check_clock(now: dt.datetime) -> dt.date:
    """The day D this look asks about, or Refused."""
    if now.tzinfo is None:
        raise Refused("the clock has no time zone")
    et = now.astimezone(NY)
    if not cal.is_trading_day(et.date()):
        raise Refused(f"{et.date()} is not a trading day")
    for a, b in QUIET:
        if a <= et.time() < b:
            raise Refused(f"{et:%H:%M} ET is inside a send window ({a:%H:%M} to {b:%H:%M})")
    return cal.previous_trading_day(et.date())


def check_out(path: Path) -> Path:
    """`path` with its links followed, or Refused if that is inside this clone's `data/`."""
    real, data = Path(path).resolve(), DATA.resolve()
    if real == data or data in real.parents:
        raise Refused(f"{path} is inside {data}, which the books decide on")
    return real


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def look(book: str, names: dict, fetch, now: dt.datetime, clock) -> list:
    """One row per fund and date. `names` maps ticker to NAV symbol; `fetch(symbol)` returns {date: value}.
    `now` dates the look; `clock()` is read before each fund, and once it is refused no later fund is asked."""
    day = check_clock(now)
    days = sessions_back(day, KEEP)
    head = dict(seen_utc=now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                slot=now.astimezone(NY).strftime("%H:%M"), book=book)
    rows, stopped = [], False
    for t in sorted(names):
        if not stopped:
            try:
                check_clock(clock())
            except Refused:
                stopped = True
        if stopped:
            rows += [dict(head, ticker=t, nav_date=d.isoformat(), nav="", status="not_asked") for d in days]
            continue
        try:
            got = fetch(names[t])
        except Exception as e:  # recorded, not swallowed: every date of this fund is written as an error
            rows += [dict(head, ticker=t, nav_date=d.isoformat(), nav="", status=f"error:{type(e).__name__}")
                     for d in days]
            continue
        for d in days:
            v = got.get(d)
            ok = v is not None and math.isfinite(float(v)) and float(v) > 0
            rows.append(dict(head, ticker=t, nav_date=d.isoformat(), nav=repr(float(v)) if ok else "",
                             status="ok" if ok else "absent"))
    return rows


def append(path: Path, rows: list) -> None:
    """Append and sync. A file with another header is refused, never extended or replaced."""
    path = check_out(path)
    new = not path.exists() or path.stat().st_size == 0
    if not new:
        with open(path, newline="") as fh:
            header = next(csv.reader(fh), None)
        if tuple(header or ()) != FIELDS:
            raise Refused(f"{path} has the header {header}, not nav_watch's; nothing written")
    with open(path, "a", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)
        fh.flush()
        os.fsync(fh.fileno())


def report(rows: list) -> list:
    """For each book and slot: of the fund-days whose final value is known, how many this slot read right,
    read wrong, or did not have. A fund the look never reached is counted apart, in no share. Only the look on the trading day after the NAV's date counts for a slot,
    because that is when a book decides on it."""
    final = {}
    for r in rows:
        if r["status"] != "ok":
            continue
        seen = dt.datetime.strptime(r["seen_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        seen_day, d = seen.astimezone(NY).date(), dt.date.fromisoformat(r["nav_date"])
        if len([x for x in sessions_back(seen_day, FINAL_AFTER + 1) if x > d]) < FINAL_AFTER:
            continue
        k = (r["book"], r["ticker"], r["nav_date"])
        if k not in final or r["seen_utc"] > final[k][0]:
            final[k] = (r["seen_utc"], float(r["nav"]))
    out = {}
    for r in rows:
        seen = dt.datetime.strptime(r["seen_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        if cal.previous_trading_day(seen.astimezone(NY).date()).isoformat() != r["nav_date"]:
            continue
        s = out.setdefault((r["book"], r["slot"]), dict(right=0, wrong=0, missing=0, not_final_yet=0, not_asked=0))
        f = final.get((r["book"], r["ticker"], r["nav_date"]))
        if r["status"] == "not_asked":
            s["not_asked"] += 1
        elif f is None:
            s["not_final_yet"] += 1
        elif r["status"] != "ok":
            s["missing"] += 1
        else:
            s["right" if abs(float(r["nav"]) - f[1]) <= CENT else "wrong"] += 1
    return [dict(book=b, slot=s, **v) for (b, s), v in sorted(out.items())]


def fund_symbols(book: str) -> dict:
    """The funds this book's file deploys, and the NAV symbol its own fetcher uses for each."""
    sys.path.insert(0, str(REPO / "scripts/cef"))
    import fetch_daily as fd
    cfg = fd.resolve_data_book(None if book == "cef" else book)
    names = fd._deployed(BOOKS[book])
    if not names:
        raise Refused(f"{BOOKS[book]} deploys no fund")
    return {t: cfg.nav_symbol(t) for t in names}


def vendor(symbol: str) -> dict:
    """The vendor's recent NAVs for one symbol. An empty answer raises: it is a failed read, not a gap."""
    import yfinance as yf
    h = yf.Ticker(symbol).history(period="1mo", auto_adjust=False)
    if not len(h):
        raise LookupError(f"{symbol}: the vendor returned no rows")
    return {i.date(): float(v) for i, v in h["Close"].items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("look", "report"))
    ap.add_argument("--book", choices=tuple(BOOKS))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "report":
            with open(a.out, newline="") as fh:
                res = report(list(csv.DictReader(fh)))
            for r in res:
                n = r["right"] + r["wrong"] + r["missing"]
                share = f"{(r['wrong'] + r['missing']) / n:.1%} not final" if n else "UNMEASURED"
                print(f"{r['book']:<4} {r['slot']} ET  {share}  (right {r['right']}, wrong {r['wrong']}, "
                      f"missing {r['missing']}, final value not known yet {r['not_final_yet']}, not asked {r['not_asked']})")
            return 0
        if a.book is None:
            ap.error("look needs --book")
        check_out(a.out)
        now = utc_now()
        check_clock(now)
        rows = look(a.book, fund_symbols(a.book), vendor, now, utc_now)
        append(a.out, rows)
    except Refused as e:
        print(f"nav_watch: REFUSED, nothing written: {e}")
        return 3
    bad = sorted({r["ticker"] for r in rows if r["status"].startswith("error")})
    left = sorted({r["ticker"] for r in rows if r["status"] == "not_asked"})
    print(f"nav_watch: {a.book} {len(rows)} rows, {len(bad)} fund(s) unread{': ' + ', '.join(bad) if bad else ''}"
          + (f"; STOPPED at a send window, {len(left)} fund(s) not asked" if left else ""))
    return 1 if bad or left else 0


if __name__ == "__main__":
    raise SystemExit(main())
