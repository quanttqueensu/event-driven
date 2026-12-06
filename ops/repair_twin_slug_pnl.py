"""One-off repair: price the IBKR twin record's slugs that have no P&L because a held symbol had no official close.

Runs ON THE VM, as `quantt`, with the twin's code at its release tag (the twin verify unit's own
interpreter, clone and environment). The script travels on stdin, as ops/repair_empty_closes.py
does, so nothing is installed and the freeze holds:

    ssh quantt-vm "sudo -u quantt env HOME=/home/quantt PYTHONPATH=/home/quantt/prod/quantt-twin \\
        QUANTT_ENV_FILE=/run/quantt/alpaca.env QUANTT_TWIN_ALPACA_DATA_BOOK=cef \\
        /home/quantt/venv-twin/bin/python -B -P - --date 2026-12-01 [--apply --plan <digest>]" \\
        < ops/repair_twin_slug_pnl.py

Without --apply it reads, fetches and prints the plan and its digest, and writes nothing. With
--apply it does the same, refuses unless the digest is the one shown (the closes and the ledger
are what the dry run saw), keeps the original record byte for byte as a hard link beside it, and
writes the repaired record atomically.

WHY (team lead 2026-12-01 18:05 ET, "Repair it tomorrow AM"). Until release-20261201-1 the live
path's official-close map (quantt/broker/alpaca.py ASSET_EXCHANGE_SIP_NAME) had no row for NYSE
Arca or the Texas exchange, so the twin's 2026-12-01 verify had no close for DDS, ET, IWM, SUN,
SUNC and USAC (its `official_close_gaps`), and `slug_pnl` is None for every slug holding one:
events/pead_small_long, specdiv_wait, specdiv_wait_small and units_exdate_after. The verify of a
booked session never revisits it, so nothing will fill them. The collector's first IBKR row for
the events book (2026-12-02) takes its change from this record's slug_pnl (quantt/collect/
collect.py `_twin_change`), so it would be left empty.

WHAT IT CHANGES, AND HOW IT KNOWS IT IS RIGHT.
  * the closes: only the record's gap symbols, fetched now through the twin's own reader
    (`quantt.twin.market.MarketData.official_closes`: the primary exchange's condition-M print,
    never a bar close), with the fixed map. A symbol still without a print stays a gap, and if any
    null slug still holds one the repair refuses: no slug is priced on a guess.
  * the P&L: `quantt.twin.verify.slug_pnl` over the CURRENT ledger, which must be the one this
    session booked (`ledger.json` `session` == the date: no later session booked since). As a
    check that it is the same ledger, every slug the record already priced is recomputed and must
    match the recorded value within PNL_TOLERANCE_USD (the file's keys are sorted, so a sum may
    differ in its last bits); the recorded values are kept as they were.
  * the day change of the repaired slugs: `quantt.twin.verify._day_change` against the previous
    booked record (`_prev_pnl`), exactly as the verify computes it; where that record has no
    value for a slug either, the change stays None and the plan says so.
  * `repairs`: a list appended to the record, naming the ruling, the time, the slugs, the closes
    added and the gaps before, and the original's file name.
Nothing else in the record, the ledger or any other file is touched.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import sys
from pathlib import Path

RULING = "team lead 2026-12-01 18:05 ET, 'Repair it tomorrow AM'"
PNL_TOLERANCE_USD = 1e-6
TWIN_STATE = "/home/quantt/quantt_state/twin"


class RepairRefused(RuntimeError):
    """The record cannot be repaired as asked; the message names why. Nothing was written."""


def plan_repair(rec: dict, led: dict, prev: dict, fetched: dict, day: str, slug_pnl, day_change) -> dict:
    """The repaired record and what changed, from the record, the ledger, the previous booked
    record's slug_pnl and the closes fetched for the gap symbols. Pure: no read, no write."""
    if rec.get("session_date") != day:
        raise RepairRefused(f"the record's session_date is {rec.get('session_date')!r}, not {day}")
    if rec.get("ledger_applied") is not True:
        raise RepairRefused("the record did not book its session (ledger_applied is not true)")
    if led.get("session") != day:
        raise RepairRefused(f"ledger.json's session is {led.get('session')!r}, not {day}: a later session "
                            "was booked, so the current ledger is not this record's")
    recorded = rec.get("slug_pnl")
    if not isinstance(recorded, dict):
        raise RepairRefused(f"slug_pnl is {recorded!r}")
    # A slug that answers for a quarantined name (quantt/twin/quarantine.py) is None for that, not
    # for a missing close: its ledger values the name on counts and closes that no longer belong
    # together, so no close fills it (release check of 95651d2, the quant-reviewer). It stays None.
    unmeasured = rec.get("slug_pnl_unmeasured") or {}
    held = sorted(s for s, v in recorded.items() if v is None and s in unmeasured)
    null = sorted(s for s, v in recorded.items() if v is None and s not in unmeasured)
    if not null:
        raise RepairRefused("no slug has a null P&L from a missing close: nothing to repair"
                            + (f" ({held} answer for a quarantined name, {unmeasured}, and stay unmeasured)"
                               if held else ""))
    gaps = dict(rec.get("official_close_gaps") or {})
    closes = dict(rec.get("official_closes") or {})
    added = {s: fetched[s] for s in sorted(gaps) if s in fetched}
    for s, px in added.items():
        if isinstance(px, bool) or not isinstance(px, (int, float)) or not math.isfinite(px) or px <= 0:
            raise RepairRefused(f"the fetched close for {s} is {px!r}")
    prices = {**closes, **added}
    pnl = slug_pnl(led, prices)
    if set(pnl) != set(recorded):
        raise RepairRefused(f"the ledger's slugs {sorted(pnl)} are not the record's {sorted(recorded)}")
    for s, v in recorded.items():
        if v is not None and (pnl[s] is None or abs(pnl[s] - v) > PNL_TOLERANCE_USD):
            raise RepairRefused(f"slug {s}: recorded {v!r}, recomputed {pnl[s]!r} from ledger.json: not the "
                                "ledger this record booked")
    still = sorted(s for s in null if pnl[s] is None)
    if still:
        held = sorted({sym for s in still for sym in (led["sleeves"][s].get("shares") or {}) if sym not in prices})
        raise RepairRefused(f"still no official close for {held}, held by {still}: nothing is priced on a guess")
    change = day_change(pnl, prev)
    new = dict(rec)
    new["slug_pnl"] = {s: (recorded[s] if recorded[s] is not None or s in held else pnl[s]) for s in recorded}
    old_change = dict(rec.get("slug_day_change") or {})
    new["slug_day_change"] = {**old_change, **{s: change.get(s) for s in null}}
    new["official_closes"] = dict(sorted(prices.items()))
    new["official_close_gaps"] = {s: g for s, g in gaps.items() if s not in added}
    return {"new": new, "slugs": {s: new["slug_pnl"][s] for s in null},
            "day_change": {s: new["slug_day_change"][s] for s in null},
            "closes_added": added, "gaps_before": gaps, "gaps_after": new["official_close_gaps"]}


def digest(plan: dict) -> str:
    """The plan's fingerprint: the slugs' values, the day changes and the closes added."""
    body = json.dumps({k: plan[k] for k in ("slugs", "day_change", "closes_added", "gaps_after")},
                      sort_keys=True, default=str)
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", required=True, type=dt.date.fromisoformat)
    ap.add_argument("--state", default=TWIN_STATE)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--plan", help="the digest the dry run printed (required with --apply)")
    a = ap.parse_args(argv)
    from quantt.session import records as rec
    from quantt.twin import verify as vf
    from quantt.twin.market import MarketData

    state, day = Path(a.state), a.date.isoformat()
    vpath = state / day / "verify.json"
    record = json.loads(vpath.read_text())
    led = json.loads((state / "ledger.json").read_text())
    prev = vf._prev_pnl(state, a.date)
    gaps = sorted((record.get("official_close_gaps") or {}))
    got = MarketData.from_environment(os.environ).official_closes(gaps, a.date) if gaps else None
    fetched = dict(got.prices) if got is not None else {}
    try:
        plan = plan_repair(record, led, prev, fetched, day, vf.slug_pnl, vf._day_change)
    except RepairRefused as e:
        print(f"REFUSED: {e}" + (f" (the fetch's gaps: {dict(got.gaps)})" if got is not None and got.gaps else ""))
        return 3
    d = digest(plan)
    print(f"twin record {vpath}")
    print(f"  closes added (official condition-M prints, {day}): {plan['closes_added']}")
    print(f"  gaps before: {sorted(plan['gaps_before'])}; after: {sorted(plan['gaps_after'])}")
    for s in plan["slugs"]:
        ch = plan["day_change"][s]
        print(f"  {s:<32} slug_pnl {plan['slugs'][s]:+,.2f}  day change "
              + (f"{ch:+,.2f}" if ch is not None else "None (the previous booked record has no value for it)"))
    print(f"  plan digest {d}")
    if not a.apply:
        print("DRY RUN: nothing written. Apply with --apply --plan " + d)
        return 0
    if a.plan != d:
        print(f"REFUSED: --plan {a.plan!r} is not this run's digest {d}: the closes or the ledger changed since the dry run")
        return 3
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    orig = vpath.with_name(f"verify.json.orig-{stamp}")
    os.link(vpath, orig)                 # the original, byte for byte; replace() below gives verify.json a new inode
    new = plan["new"]
    new["repairs"] = list(record.get("repairs") or []) + [{
        "at_utc": stamp, "ruling": RULING, "tool": "ops/repair_twin_slug_pnl.py", "plan": d,
        "slugs": sorted(plan["slugs"]), "closes_added": plan["closes_added"], "gaps_before": plan["gaps_before"],
        "original": orig.name,
        "why": "release-20261201-1 added NYSE Arca and the Texas exchange to the official-close map after this "
               "session was booked; these slugs held a symbol listed there"}]
    rec.write_json_atomic(vpath, new)
    print(f"APPLIED: {vpath} rewritten; the original kept as {orig.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
