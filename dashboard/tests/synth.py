"""A synthetic VM state directory in the runners' real file formats, for the exporter's tests.

Every number is invented. The FILE SHAPES are copied from one real night (2026-11-20 core and
C4 records, the events book's verify.json fields from quantt/sleeves/run.py, the shadow
SCOREBOARD.md table), so a change in a runner's record format shows up here as a failing test,
not as a blank page.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

FILE_TIME = 1795473600          # 2026-11-23T22:40:00Z

EOD_HEAD = "date,equity,change_usd,read_at_utc\n"


def eod(rows):
    """rows: [(date, equity, change or None)]"""
    return EOD_HEAD + "".join(f"{d},{e},{'' if c is None else c},2026-11-21T08:40:04+00:00\n" for d, e, c in rows)


CEF_EOD = [("2026-11-16", 100000.0, None), ("2026-11-17", 100250.0, 250.0), ("2026-11-18", 99900.0, -350.0),
           ("2026-11-19", 100100.0, 200.0), ("2026-11-20", 100050.0, -50.0)]
C4_EOD = [("2026-11-17", 0.0, None), ("2026-11-18", 100000.0, 100000.0), ("2026-11-19", 100400.0, 400.0),
          ("2026-11-20", 100300.0, -100.0)]

RECONCILE = {
    "auction_condition": "M",
    "auction_prints_d": {"gaps": {}, "prices": {"AAA": 10.0, "BBB": 20.0}},
    "fills": [{"activity_type": "FILL", "id": "20261120155202983::2baa43f0-a428-40ab-83f6-73e3a3f40e19",
               "order_id": "b3a7e512-14a7-41cd-9dc8-1e3c40b85b9e", "price": "10.0", "qty": "5", "side": "buy",
               "symbol": "AAA"}],
    "official_eod": {"pending": "no point yet"},
    "orders": [{"client_order_id": "cef-20261120-AAA-1", "events": ["submit"], "filled_avg_price": "10.0",
                "filled_qty": "5", "order_id": "b3a7e512-14a7-41cd-9dc8-1e3c40b85b9e", "qty": 5, "side": "buy",
                "status": "filled", "symbol": "AAA"}],
    "positions_after": {"AAA": 100, "BBB": -50},
    "problems": [],
    "read_at": "2026-11-20T17:30:00.942422-05:00",
    "snapshot": {"change_usd": -40.0, "clock_read_at": "2026-11-20T17:30:00-05:00", "equity": 100060.0,
                 "last_equity": 100100.0},
    "verdict": "2026-11-20 PASS cef traded 1 order(s), 1 filled; official PENDING",
}

RISK = {"book": "cef", "asof": "2026-11-20", "generated_at": "2026-11-21T05:45:00-05:00",
        "plan": "/home/quantt/quantt_state/cef/2026-11-23/plan.json", "severity": "WATCH",
        "blocks": {"exposure": {"data": {"gross": 1.5, "net": 0.05, "cap": 1.8,
                                         "concentration": {"largest": {"symbol": "AAA", "share": 0.3, "side": "long"},
                                                           "top3_share": 0.7,
                                                           "group_share": {"muni": 0.4, "hy": 0.3}}}},
                   "drawdown": {"data": {"levels": {"halve": 0.12, "kill": 0.18}}}}}

TCA = ("date,book,n_orders,n_full,shares_ordered,shares_filled,fill_rate_shares,slip_bp_buy,slip_bp_sell,"
       "slip_bp_all,slip_unmeasured,residual_gross_usd,residual_net_usd,residual_names,basis\n"
       "2026-11-20,cef,1,1,5,5,1.0000,-1.00,,-1.00,,0.00,0.00,,x\n")

VERIFY = {"session_date": "2026-11-23", "book": "events", "ok": True, "reason": "1 symbol(s) filled; ledger booked",
          "read_at": "2026-11-23T17:35:04-05:00", "orders": [
              {"client_order_id": "events-20261123-CCC-1", "symbol": "CCC", "side": "sell", "qty": 7,
               "events": ["submit"], "status": "filled", "filled_qty": "7", "order_id": "u"}],
          "fills_by_symbol": {"CCC": {"shares": -7, "avg_price": 30.5}},
          "positions_after": {"CCC": -7, "DDD": 0}, "marks": {"CCC": 30.0},
          "equity": {"equity": 100010.0, "last_equity": 100000.0, "change_usd": 10.0, "kind": "snapshot at verify"},
          "problems": [], "fails": [], "notes": [], "ledger_applied": True}

SLEEVES = ("date,slug,shares_value,cash,pnl,day_change,n_names,equity_change,residual,capital_usd\n"
           "2026-11-23,cef_exdate_after,-210.0,213.5,3.5,3.5,1,,,33000.0000\n"
           "2026-11-23,uit_termination,0,0,0,0,0,,,34750.0000\n"
           "2026-11-23,_book,0,0,3.5,3.5,1,10.0,6.5,\n")

SCOREBOARD = """# Shadow scoreboard — 2026-11-20

**Every figure is SIMULATED**.

| book | started | last | scored | flat | unmeasured | late decisions | P&L price | P&L total return | Sharpe | max drawdown | mean gross | turnover / yr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| month_end_ief | 2026-11-10 | 2026-11-20 | 0 | 8 | 0 | 0 | none | none | needs 20 (has 0) | none | none | none |
| units_exdate_after | 2026-11-11 | 2026-11-20 | 5 | 2 | 0 | 0 | +17,393 | +20,674 | needs 20 (has 5) | -1.97% | 1.00 | 156.67 |

## Correlation of daily P&L (price line)

| a | b |
|---|---|
| x | y |
"""


def make_state(root: Path) -> tuple:
    """(state root, scoreboard path) holding all three books and the shadow scoreboard."""
    st = root / "quantt_state"
    for b, rows in (("cef", CEF_EOD), ("c4", C4_EOD)):
        d = st / b
        (d / "2026-11-20").mkdir(parents=True)
        (d / "2026-11-24").mkdir()                       # tomorrow's plan directory: no reconcile yet
        first = "2026-11-17" if b == "cef" else "2026-11-19"   # each book's first send (C4 is funded 2026-11-18)
        (d / first).mkdir()
        (d / first / "STARTED").write_text("{}")
        (d / "2026-11-24" / "plan.json").write_text("{}")
        (d / "eod_equity.csv").write_text(eod(rows))
        rec = json.loads(json.dumps(RECONCILE))
        rec["verdict"] = rec["verdict"].replace(" cef ", f" {b} ")
        (d / "2026-11-20" / "reconcile.json").write_text(json.dumps(rec))
        (d / "reports" / "risk").mkdir(parents=True)
        (d / "reports" / "risk" / "2026-11-19.json").write_text(json.dumps({**RISK, "severity": "OK"}))
        (d / "reports" / "risk" / "2026-11-20.json").write_text(json.dumps(RISK))
        (d / "tca.csv").write_text(TCA)
    ev = st / "events"
    # 2026-11-20 is a dry run (a verify.json, no STARTED), 2026-11-23 the first send, as on the VM.
    (ev / "2026-11-20").mkdir(parents=True)
    (ev / "2026-11-20" / "verify.json").write_text(json.dumps(
        {**VERIFY, "session_date": "2026-11-20", "reason": "no trade: send ended DRY", "orders": [],
         "equity": {"equity": 100000.0, "last_equity": 100000.0, "change_usd": 0.0, "kind": "snapshot at verify"},
         "fills_by_symbol": {}, "positions_after": {}, "marks": {}}))
    (ev / "2026-11-20" / "plan.json").write_text(json.dumps({"session_date": "2026-11-20", "asof": "2026-11-19"}))
    (ev / "2026-11-23").mkdir(parents=True)
    (ev / "2026-11-23" / "verify.json").write_text(json.dumps(VERIFY))
    (ev / "2026-11-23" / "plan.json").write_text(json.dumps({"session_date": "2026-11-23", "asof": "2026-11-20"}))
    (ev / "2026-11-23" / "STARTED").write_text("{}")
    (ev / "sleeve_scores.csv").write_text(SLEEVES)
    sb = root / "SCOREBOARD.md"
    sb.write_text(SCOREBOARD)
    for p in [sb, *st.rglob("*")]:            # fixed file times, so a file-time read_at is reproducible
        os.utime(p, (FILE_TIME, FILE_TIME))
    return st, sb


SOURCE_TWIN = "ibkr_twin_ledger"          # export.SOURCE_TWIN (pinned in test_build)


# ------------------------------------------------------------------ the record at IBKR --
# The state directory as it is since every book moved to the IBKR twin (2 Dec 2026), for the committed
# sample snapshot (dashboard/fixtures/make_fixture.py), so a local build shows the page visitors see. The
# file shapes are those test_export_ibkr.py documents: the collector's eod_equity.csv and
# eod_equity_sources.json, and the twin's day directory. Every number is invented: the P&L comes from a
# seeded generator, the names are SYN00, SYN01, ... and every capital is a round figure that no book has.
IBKR_BASE_DAY = "2026-12-01"
IBKR_DAYS = tuple(f"2026-12-{d:02d}" for d in (2, 3, 4, 7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 21, 22, 23))
IBKR_FILE_TIME = 1798066800         # 2026-12-23T23:00:00Z
IBKR_CAPITAL = {"cef": 200000.0, "c4": 200000.0, "events": 300000.0}
# slug: (names long, names short, shares each, daily P&L scale); every name closes at $20
IBKR_SLUGS = {"cef": (12, 11, 700, 600.0), "c4": (15, 14, 400, 600.0),
              "events/cef_exdate_after": (0, 12, 500, 250.0), "events/pead_small_long": (13, 0, 450, 350.0),
              "events/specdiv_wait": (4, 5, 300, 200.0), "events/uit_termination": (2, 1, 400, 100.0)}


def make_ibkr_state(root: Path) -> tuple:
    """(state root, scoreboard path): the three books, traded at IBKR from 2 to 23 Dec 2026."""
    import random
    rng = random.Random(20261202)
    st = root / "quantt_state"

    def write(p: Path, obj) -> None:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(obj if isinstance(obj, str) else json.dumps(obj))

    of = lambda slug: slug.split("/")[0]                                       # noqa: E731
    ledger, targets, k = {}, {}, 0
    for slug, (n_long, n_short, sh, _) in IBKR_SLUGS.items():
        names = {f"SYN{k + i:02d}": (sh if i < n_long else -sh) for i in range(n_long + n_short)}
        k += len(names)
        ledger[slug] = {"shares": names, "cash": 0.0, "stale_sessions": 0}
        targets[slug] = names
    closes = {s: 20.0 for r in ledger.values() for s in r["shares"]}
    levels = {IBKR_BASE_DAY: {s: 0.0 for s in IBKR_SLUGS}}
    prev = IBKR_BASE_DAY
    for d in IBKR_DAYS:
        levels[d] = {s: round(levels[prev][s] + rng.gauss(0.05 * v[3], v[3]), 2) for s, v in IBKR_SLUGS.items()}
        prev = d
    for d, lv in levels.items():
        t = st / "twin" / d
        write(t / "verify.json", {"session_date": d, "ok": True, "reason": "x", "started": True, "ledger_applied": True,
                                  "read_at": f"{d}T17:45:10-05:00", "slug_pnl": lv, "bookings": [], "fails": [],
                                  "notes": [], "official_closes": closes, "official_close_gaps": {}})
        write(t / "ledger_before.json", {"version": 1, "session": d, "sleeves": ledger})
        write(t / "STARTED", {"session_date": d, "orders": [], "slugs": [
            {"slug": s, "action": "decided", "why": "", "targets": tg, "dropped": []} for s, tg in targets.items()]})
    last = IBKR_DAYS[-1]
    for book, cap in IBKR_CAPITAL.items():
        d = st / book
        eq = {day: cap + sum(v for s, v in lv.items() if of(s) == book) for day, lv in levels.items()}
        rows, p = [("2026-11-30", cap, None), (IBKR_BASE_DAY, cap, 0.0)], IBKR_BASE_DAY
        for day in IBKR_DAYS:
            rows.append((day, round(eq[day], 2), round(eq[day] - eq[p], 2)))
            p = day
        write(d / "eod_equity.csv", eod(rows))
        write(d / "eod_equity_sources.json", {"file": "eod_equity.csv", "segments": [
            {"source": "alpaca_eod_history", "label": "Alpaca end-of-day history", "first": "2026-11-30",
             "last": IBKR_BASE_DAY, "opened_utc": None},
            {"source": SOURCE_TWIN, "label": "capital plus the IBKR twin ledger P&L", "first": IBKR_DAYS[0],
             "last": None, "opened_utc": "2026-12-02T23:10:00+00:00", "book": book, "capital_usd": cap}]})
        write(d / "2026-11-30" / "STARTED", "{}")
        br = {"name": "ibkr", "from": IBKR_DAYS[0], "session_date": last, "capital_usd": cap}
        write(d / last / "plan.json", {"book": book, "session_date": last, "asof": IBKR_DAYS[-2], "broker": br})
        own = f"AT IBKR: this book trades at IBKR from {IBKR_DAYS[0]}; nothing was sent from Alpaca"
        if book == "events":
            write(d / last / "verify.json", {"session_date": last, "book": book, "ok": True, "reason": own, "orders": [],
                                             "fills": [], "problems": [], "fails": [], "notes": [], "broker": br,
                                             "ledger_applied": False, "read_at": f"{last}T17:35:01-05:00"})
        else:
            write(d / last / "reconcile.json", {"verdict": f"{last} PASS {book} {own}", "started": False, "broker": br,
                                                "read_at": f"{last}T17:30:01-05:00"})
            write(d / "reports" / "risk" / f"{last}.json", {**RISK, "book": book, "asof": last})
    sb = root / "SCOREBOARD.md"
    sb.write_text(SCOREBOARD)
    for p in [sb, *st.rglob("*")]:
        os.utime(p, (IBKR_FILE_TIME, IBKR_FILE_TIME))
    return st, sb


def at_ibkr(snap: dict) -> dict:
    """`make_fixture.alpaca_era()` is the exporter run on the synthetic, Alpaca-era state (make_state), and
    the page shows the record at IBKR only (team lead 2026-12-03, "make our site only ibkr pnl"). So these
    tests read each book's record as the exporter writes a switched book's (test_export_ibkr.py pins that
    shape): the twin's record_source, `since` the first row after the base row, the Event Book on that
    record and not on its account's after-close readings, and its strategies with no capital."""
    for b in snap["books"]:
        if b["name"] == "events" and "value" not in b["official"] and "value" in b["after_close"]:
            ac = b["after_close"]
            b["official"] = {**ac, "value": {"rows": ac["value"]["rows"]}}
            b["after_close"] = {"absent": "the official end-of-day history is this book's daily record"}
        v = b["official"].get("value")
        if v:
            v.update(record_source=SOURCE_TWIN, since=v["rows"][1]["date"], earlier=[])
        if "value" in b["session"]:
            b["session"]["value"]["record_source"] = SOURCE_TWIN
        if b["name"] == "events":
            b["sleeves"] = {"value": {"rows": [STRAT("cef_exdate_after", 3.5, 1), STRAT("uit_termination", 0.0, 0)],
                                      "since": v["since"], "basis": "the IBKR twin's ledger (synthetic)"},
                            "source": "twin/<day>/verify.json (synthetic)", "read_at": b["official"]["read_at"],
                            "label": "broker-confirmed"}
    return snap


def STRAT(slug, pnl, n, date="2026-11-23"):
    return {"slug": slug, "date": date, "pnl": pnl, "day_change": pnl, "n_names": n, "capital_usd": None}
