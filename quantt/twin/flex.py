"""`python3 -m quantt.twin flex-check --date D` and `flex-read --date D`: IBKR's Flex statement as the
twin's second source for a lost session (quantt/broker/ibkr_flex.py says why, and what is unverified).

  flex-check  fetches the statement for a day whose API read is saved (`<D>/ibkr_read.json`) and
              compares every execution and end-of-day position. Equal: it writes VERIFIED_FILE in the
              twin's state, and from then on the verify may book a lost day from a saved statement.
              Any difference: it writes nothing but its record, and the verify never books from Flex.
              Run it once after the team lead has created the token and query (docs/RUNBOOK.md 9.9),
              and again after any change to the query.
  flex-read   fetches the statement for a STARTED session with no saved API read and saves what the
              twin needs from it (`<D>/ibkr_flex.json`, written once, no account id, no XML). The
              verify books from it on its next run, if VERIFIED_FILE exists.

Neither sends, cancels or changes anything at IBKR: the Flex Web Service is a reporting service.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

from quantt.broker import ibkr_flex as fx
from quantt.session import records as rec
from quantt.twin import hold_one, residues

FLEX_FILE = "ibkr_flex.json"
VERIFIED_FILE = "flex_verified.json"
CHECKS_DIR = "flex_checks"


def http_session():
    import requests
    s = requests.Session()
    s.max_redirects = 0          # as the Alpaca client (security review, 2026-11-10): no 3xx is followed
    return s


def check(env, state: Path, day: dt.date, *, out, http=None, sleep=time.sleep, now=None) -> int:
    from quantt.twin.verify import READ_FILE
    read_p = state / day.isoformat() / READ_FILE
    api = json.loads(read_p.read_text()) if read_p.exists() else None
    if api is None or api.get("source") == "flex":
        print(f"{day} FAIL flex-check: no read the twin took itself on {day} ({read_p}"
              f"{' was booked from Flex' if api else ' is missing'}); pick a day the twin verified from its own read",
              file=out)
        return 1
    cfg = fx.FlexConfig.from_env(env)
    parsed = fx.parse(fx.fetch(cfg, http=http or http_session(), day=day, sleep=sleep))
    diffs = fx.compare_with_read(parsed, api, day)
    at = (now or dt.datetime.now(dt.timezone.utc)).isoformat()
    body = {"date": day.isoformat(), "checked_at": at, "query_id": cfg.query_id,
            "commissions_compared": fx.commissions_compared(api), "executions": len(parsed["executions"]),
            "positions": len(parsed["positions"]), "sections": parsed["sections"], "differences": diffs[:200],
            "differences_n": len(diffs)}
    (state / CHECKS_DIR).mkdir(exist_ok=True)
    rec.write_json_atomic(state / CHECKS_DIR / f"{day.isoformat()}.json", body)
    if diffs:
        print(f"{day} FAIL flex-check: {len(diffs)} difference(s) between IBKR's Flex statement and the API read; "
              "the verify will not book from Flex. First: " + "; ".join(diffs[:5]), file=out)
        return 1
    rec.write_json_atomic(state / VERIFIED_FILE, body)
    print(f"{day} PASS flex-check: {body['executions']} execution(s) and {body['positions']} position(s) equal "
          f"to the API read; {VERIFIED_FILE} written", file=out)
    return 0


def read(env, state: Path, day: dt.date, *, out, http=None, sleep=time.sleep, now=None) -> int:
    from quantt.twin.verify import RAW_FILE, READ_FILE
    d = state / day.isoformat()
    if not (d / "STARTED").exists():
        print(f"{day} FAIL flex-read: no session STARTED on {day}; nothing to book", file=out)
        return 1
    for f in (READ_FILE, RAW_FILE):
        if (d / f).exists():
            print(f"{day} FAIL flex-read: {f} is saved; the day's own read stands and Flex is not needed", file=out)
            return 1
    cfg = fx.FlexConfig.from_env(env)
    parsed = fx.parse(fx.fetch(cfg, http=http or http_session(), day=day, sleep=sleep))
    fx.check_day(parsed, day)
    at = (now or dt.datetime.now(dt.timezone.utc)).isoformat()
    if not rec.create_exclusive(d / FLEX_FILE, {"fetched_at": at, "day": day.isoformat(), "query_id": cfg.query_id,
                                                "parsed": parsed}):
        print(f"{day} FAIL flex-read: {d / FLEX_FILE} already exists; it stands", file=out)
        return 1
    print(f"{day} PASS flex-read: {len(parsed['executions'])} execution(s), {len(parsed['positions'])} position(s) "
          f"saved to {d / FLEX_FILE}; the next verify books from it "
          f"{'(Flex is verified)' if (state / VERIFIED_FILE).exists() else 'ONLY after a passing flex-check'}", file=out)
    return 0


def read_for_verify(state: Path, day: Path, F: dt.date, rule: hold_one.Rule) -> tuple:
    """(read, source) for the verify from a saved statement, or (None, why). `rule` judges a position at
    a fraction of a share as the verify's own read does (quantt/twin/hold_one.py). The read has the API
    read's shape: open orders are none, because every twin order is MOC with time in force DAY and
    cannot rest past its session (quantt/broker/ibkr.py place_moc); the account summary is not in
    the statement this module reads, so the net-liquidation residual is UNMEASURED that day."""
    from quantt.broker.ibkr import IBKRError, executions_from_raw
    if not (state / VERIFIED_FILE).exists():
        return None, (f"a Flex statement is saved for {F} ({FLEX_FILE}), but no statement has yet matched a saved "
                      "API read (python3 -m quantt.twin flex-check): nothing is booked from Flex until one has")
    doc = json.loads((day / FLEX_FILE).read_text())
    ver = json.loads((state / VERIFIED_FILE).read_text())
    if ver.get("query_id") != doc.get("query_id"):
        return None, (f"the Flex statement for {F} came from query {doc.get('query_id')}, and the passing flex-check "
                      f"was of query {ver.get('query_id')}: check this query first")
    p = doc["parsed"]
    try:
        fx.check_day(p, F)
        since = dt.datetime.combine(F, dt.time(0), tzinfo=fx.STATEMENT_TZ)
        execs = [e for e in executions_from_raw(p["executions"], since)
                 if dt.datetime.fromisoformat(e["time"]).astimezone(fx.STATEMENT_TZ).date() == F]
        pos, conflicts, extra, held_one = hold_one.read_rows(p["positions"], rule, lambda: hold_one.day_shares(execs))
    except (IBKRError, fx.FlexError, residues.ResidueError) as e:
        return None, f"the Flex statement for {F} cannot be read ({type(e).__name__}: {e})"
    if not ver.get("commissions_compared"):
        # Flex's commission sign was never compared with an API report: UNMEASURED, never a guess.
        execs = [{**e, "commission": None, "commission_currency": None} for e in execs]
    return ({"read_at": doc["fetched_at"], "source": "flex", "executions": execs, "positions": pos,
             "position_conflicts": conflicts, "stock_distributions": extra,
             **({"held_back": held_one} if held_one else {}), "open_orders": [],
             "open_orders_why": "none can rest: every twin order is MOC, time in force DAY",
             "account": {"net_liquidation": None, "base_currency": None, "usd_per_base": None,
                         "fx": {"why": "a Flex statement read here carries no account summary"}}},
            f"from IBKR's Flex statement fetched {doc['fetched_at']} ({FLEX_FILE})")
