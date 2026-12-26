"""Check what the fund-watch readers wrote down, and list the dated events that need a person before they arrive.

    python3 -m ops.fund_watch --tickers funds.txt --out calendar.csv answers_*.json

WHY. On 2026-12-22 IBKR paid Tri-Continental's capital gain in shares, the account held a fraction of a share, and
every book's send was refused the next day; STK went ex a $13.2298 special while a book was short it. Both terms
were in press releases a month earlier (docs/SYSTEM.md section 5, 2026-12-23; EVIDENCE_LOG E-2026-12-23-08, -12).
AI readers now read those releases (.claude/workflows/fund-watch.js). This file is the part that is not AI: it
refuses an answer that is malformed or covers only some of the funds, and applies fixed rules to the dates.

READ-ONLY. It writes one CSV and prints. It holds no broker client and changes no order, target or residue file:
what to do about an event is a person's decision.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

KINDS = {"special_distribution", "stock_distribution", "distribution_cut", "distribution_raise", "tender_offer",
         "rights_offering", "merger_or_liquidation", "nothing_found"}
PAID_IN = {"cash", "stock", "choice", None}
DATES = ("announced", "ex_date", "record_date", "pay_date")
FIELDS = ("ticker", "kind", "announced", "ex_date", "record_date", "pay_date", "amount_per_share", "paid_in",
          "confirmed", "alerts", "terms", "url")


class FundWatchError(ValueError):
    """An answer cannot be used, or a fund has none."""


def _row(x: dict, asof: dt.date) -> dict:
    where = f"{x.get('ticker')!r} {x.get('kind')!r}"
    if not x.get("ticker") or x.get("kind") not in KINDS:
        raise FundWatchError(f"{where}: no ticker, or an unknown kind")
    r = {"ticker": x["ticker"], "kind": x["kind"]}
    if r["kind"] == "nothing_found":
        return r
    for k in DATES:
        v = x.get(k)
        try:
            r[k] = dt.date.fromisoformat(v) if v else None
        except (TypeError, ValueError):
            raise FundWatchError(f"{where}: {k} is {v!r}, not a date") from None
    if r["announced"] and r["announced"] > asof:
        raise FundWatchError(f"{where}: announced {r['announced']}, after {asof}")
    a = x.get("amount_per_share")
    if a is not None and (isinstance(a, bool) or not isinstance(a, (int, float)) or a <= 0):
        raise FundWatchError(f"{where}: amount_per_share is {a!r}")
    if x.get("paid_in") not in PAID_IN:
        raise FundWatchError(f"{where}: paid_in is {x.get('paid_in')!r}")
    if not str(x.get("url", "")).startswith("https://"):
        raise FundWatchError(f"{where}: no source page")
    r |= {"amount_per_share": a, "paid_in": x.get("paid_in"), "url": x["url"], "terms": x.get("terms") or ""}
    # Confirmed = a second reader opened the page and agreed. One reader's word is shown, and labelled.
    r["confirmed"] = x.get("confirmed") is True
    return r


def alerts(r: dict, asof: dt.date) -> list[str]:
    """Fixed rules on the dates. Only events still ahead of `asof` alert."""
    out = []
    ahead = lambda k: r.get(k) is not None and r[k] >= asof
    if r["kind"] in ("special_distribution", "stock_distribution"):
        if r["paid_in"] in ("stock", "choice") and ahead("pay_date"):
            out.append(f"PAID IN SHARES on {r['pay_date']}: a long held into the ex-date can become a fraction at IBKR, which refuses every send")
        if ahead("ex_date"):
            out.append(f"SPECIAL EX-DATE {r['ex_date']}: the price-only record books the drop, not the payment")
        elif r["ex_date"] is None and ahead("record_date"):
            out.append(f"EX-DATE NOT STATED, record date {r['record_date']}: look it up")
    if r["ex_date"] and r["record_date"] and r["ex_date"] > r["record_date"] and ahead("ex_date"):
        out.append(f"DUE BILLS: ex-date {r['ex_date']} is after the record date {r['record_date']}")
    if r["kind"] == "rights_offering" and (ahead("ex_date") or ahead("record_date")):
        out.append("RIGHTS OFFERING ahead")
    if r["kind"] == "merger_or_liquidation":
        out.append("MERGER, LIQUIDATION OR TERM CHANGE: check the book's holding")
    return out


def build(answers: list[dict], tickers: set[str], asof: dt.date) -> list[dict]:
    """One row per event, soonest first. Raises unless every fund has an answer and every answer is usable."""
    rows = [_row(x, asof) for x in answers]
    got = {r["ticker"] for r in rows}
    if tickers - got:
        raise FundWatchError(f"no answer for {sorted(tickers - got)}: a fund nobody read is not a fund with nothing announced")
    if got - tickers:
        raise FundWatchError(f"answers for funds that were not asked about: {sorted(got - tickers)}")
    seen: dict[tuple, dict] = {}
    for r in rows:
        if r["kind"] == "nothing_found":
            continue
        # One payment is often filed twice, as a special and as a stock distribution.
        pay = r["kind"] in ("special_distribution", "stock_distribution")
        k = (r["ticker"], "payment" if pay else r["kind"], r["pay_date"], r["amount_per_share"], r["announced"])
        if k in seen:
            seen[k]["confirmed"] |= r["confirmed"]
            continue
        seen[k] = r | {"alerts": "; ".join(alerts(r, asof))}
    far = dt.date.max
    nxt = lambda r: min((r[k] for k in ("ex_date", "record_date", "pay_date") if r[k] and r[k] >= asof), default=far)
    return sorted(seen.values(), key=lambda r: (not r["alerts"], nxt(r), r["ticker"]))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("answers", nargs="+", type=Path)
    p.add_argument("--tickers", type=Path, required=True, help="one ticker a line: every fund that must have an answer")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--asof", type=dt.date.fromisoformat, default=dt.date.today())
    a = p.parse_args(argv)
    try:
        rows = build([x for f in a.answers for x in json.loads(f.read_text())], set(a.tickers.read_text().split()), a.asof)
    except (FundWatchError, json.JSONDecodeError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS); w.writeheader(); w.writerows(rows)
    hot = [r for r in rows if r["alerts"]]
    print(f"{len(rows)} events, {len(hot)} need a look, as of {a.asof}")
    for r in hot:
        print(f"  {r['ticker']:5} {r['amount_per_share'] or ''}  {'confirmed' if r['confirmed'] else 'ONE READER ONLY'}  {r['alerts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
