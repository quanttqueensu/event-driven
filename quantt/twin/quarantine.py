"""Quarantine: a name the twin cannot reconcile with IBKR, held back so the rest of the book books and trades.

WHY (team lead 2026-12-03, "implement these", after the 2026-12-02 PBT session). Until now one
name that IBKR and the ledger disagreed on stopped the whole account: the verify booked nothing,
and the send refused every later session until a person repaired the ledger by hand. On 2026-12-02
that name was PBT. IBKR paper processed the trust's reorganization (Alpaca corporate action
e08d3698, effective 2026-12-01) and listed two PBT rows, the old contract and the new one, and 84
orders in 83 other names could not be booked for a day. A quarantine holds back the one name and
books the rest.

WHAT A QUARANTINED NAME MEANS, at the verify and at the send:
  * every slug holding it has an UNMEASURED P&L (None) while it is held: the ticker's close is not
    the holding's value across a corporate action (a 1:2 reverse split marks the ledger's old share
    count at the doubled price; review of the build, 2026-12-03, 1), so the book's P&L of record
    has a gap those days rather than a wrong number;
  * the verify books none of its executions that day. They are kept in the entry, with the
    session whose saved raw read (`<day>/ibkr_raw.json`) holds them: a past day's executions can
    be booked only from that file, because IBKR never returns them again (2026-12-02 proved it).
    Its slugs keep the holdings they had, and it is left out of the reconcile and the ledger check;
  * the send takes it out of IBKR's positions and the ledger's before `check_against_broker`, and
    sends no order in it, so every other name is compared as strictly as before;
  * EVERY BOOK HOLDING IT IS HELD, at its decide and at the send (`books_holding`; release check
    of f6c4a01, 2026-12-04, both reviewers). A book sizes on its equity from the ledger, which
    values the name at a share count IBKR no longer shows: after a split, a merger ratio or a
    spin-off every other target of that book would be sized on a wrong equity, every session
    until a person settles the name. So the book's decide refuses (`quantt.session.switch.
    refuse_quarantined`) and the send holds the book at its holdings as well, for a books' clone
    older than this twin. Before the quarantine the whole account stopped; now the books that do
    not hold the name trade;
  * the record names it every day.

WHICH NAMES ARE QUARANTINED, and which still stop the account:
  * a name that does not reconcile, or that IBKR lists on two rows, and that a corporate action
    from Alpaca's feed names, dated (its date or process date) from the ledger's last session to
    the session being booked: expected, quarantined, the verify PASSES and says so;
  * at most UNEXPLAINED_MAX name that does not reconcile and that no such action names:
    quarantined, and the verify FAILS (a person looks), but the ledger is booked;
  * more unexplained names than that, a FOREIGN execution, a residue at the wrong quantity, an order
    still open, a second intent: nothing is booked, as before. A wide disagreement is what a second
    set of orders looks like (order-path rule 2), and no quarantine absorbs one.
  When Alpaca's feed cannot be read, no name is explained: the error is recorded and the
  unexplained rule applies (stricter, never looser).

A quarantine is meant to last one session. One still held at a later booked session is a FAIL every
day until a person settles it (docs/RUNBOOK.md 9.7), explained or not.

LIFTING IT. A quarantined name is released at a verify where IBKR lists it on one row at the
ledger's own figure: IBKR settled the event, as it did with PBT by the next morning, when the
3 shares bought on the old contract were gone and not converted. If IBKR instead comes to agree with
the ledger PLUS the held-back executions, those executions stood. The quarantine then stays, and
the record says so: booking a past day's fill onto today's ledger is a person's repair, from that
day's raw read (docs/RUNBOOK.md section 9.7), never this module's.

The file is `<twin state>/quarantine.json`, written only by the verify, after the ledger it
belongs with. Absent means no name has ever been quarantined (it is not a default for a missing
reading: deleting it by hand puts every name back under the strict check, which refuses). A
malformed one raises.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

QUARANTINE_FILE = "quarantine.json"
# The team lead's "one name" (2026-12-03). Two unexplained disagreements are not one name's trouble.
UNEXPLAINED_MAX = 1


class QuarantineError(RuntimeError):
    """The quarantine file is malformed."""


def load(state: Path) -> dict:
    """{symbol: entry} from `<state>/quarantine.json`; {} when the file does not exist (module
    docstring). A file that is not an object of objects, each with its `since` date, raises."""
    p = Path(state) / QUARANTINE_FILE
    if not p.exists():
        return {}
    try:
        doc = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise QuarantineError(f"{p}: {type(e).__name__}: {e}") from None
    q = doc.get("symbols") if isinstance(doc, dict) else None
    if not isinstance(q, dict):
        raise QuarantineError(f"{p}: 'symbols' is {q!r}, not an object")
    for s, e in q.items():
        if not isinstance(e, dict) or not isinstance(e.get("since"), str):
            raise QuarantineError(f"{p}: entry {s!r} has no 'since' date: {e!r}")
        dt.date.fromisoformat(e["since"])
    return q


def read_actions(market, symbols: list, start: dt.date, end: dt.date) -> tuple:
    """(actions, error): Alpaca's non-dividend corporate actions naming any of `symbols` over
    [start, end], through the books' own reader (`AlpacaClient.corporate_actions`), as plain
    records; or ([], why) when the feed cannot be read. A failure explains nothing (module
    docstring): it is returned, recorded and never read as "no actions"."""
    if not symbols:
        return [], None
    try:
        rows = market.corporate_actions(sorted(symbols), start, end, universe=sorted(symbols), skipped=[])
    except Exception as e:  # noqa: BLE001 -- returned as the reading's error, never swallowed
        return [], f"{type(e).__name__}: {e}"
    out = []
    for r in rows:
        out.append({"id": r["id"], "type": r["type"],
                    "date": None if r.get("date") is None else str(r["date"]), "date_field": r.get("date_field"),
                    "process_date": None if r.get("process_date") is None else str(r["process_date"]),
                    "parties": [list(p) for p in r["parties"]]})
    return out, None


def naming(symbol: str, actions: list, start: dt.date, end: dt.date) -> list:
    """The ids of the actions that name `symbol`, in any role, dated (date or process date) within
    [start, end]. A corporate action explains a name only inside that window: one from before the
    ledger's last reconciled session had its chance to show then."""
    ids = []
    for a in actions:
        if symbol not in {p[0] for p in a["parties"]}:
            continue
        days = set()
        for k in ("date", "process_date"):
            try:
                days.add(dt.date.fromisoformat(a[k]))
            except (TypeError, ValueError):
                pass                     # a date the feed did not give dates nothing: it cannot explain
        if any(start <= d <= end for d in days):
            ids.append(a["id"])
    return sorted(ids)


def decide(*, held: dict, disagree: dict, conflicts: dict, pos: dict, totals: dict, actions: list,
           actions_error: str | None, start: dt.date, F: dt.date) -> dict:
    """What the verify does with the names IBKR and the ledger disagree on, for session F.

    held       the quarantine as it stands ({symbol: entry}), from `load`;
    disagree   {symbol: why} for each name whose IBKR position is not the ledger's plus the day's
               executions (quarantined names included);
    conflicts  {symbol: rows} for each name IBKR lists on more than one row;
    pos        IBKR's single-row positions; totals: the ledger's shares by symbol before the day.

    Returns {"keep": {symbol: entry}, "new": {symbol: entry}, "released": {symbol: why},
             "unexplained": [symbol], "refuse": [why]}. `refuse` non-empty: nothing is booked.
    `unexplained` counts the unexplained names held from earlier sessions too: the cap is on what
    the account holds back at once, not on what one day adds (review of the build, 2026-12-03, 3)."""
    keep, new, released, refuse = {}, {}, {}, []
    for s, e in sorted(held.items()):
        if s not in conflicts and pos.get(s, 0) == totals.get(s, 0):
            released[s] = (f"IBKR lists {s} on one row at {pos.get(s, 0):+d}, the ledger's own figure: the "
                           f"event that quarantined it on {e['since']} is settled")
            continue
        e = dict(e)
        hb = sum((x["qty"] if x["side"] == "buy" else -x["qty"]) for x in e.get("held_back_executions") or [])
        if hb and s not in conflicts and pos.get(s, 0) == totals.get(s, 0) + hb:
            e["note"] = (f"IBKR now holds {pos.get(s, 0):+d}: the ledger's {totals.get(s, 0):+d} plus the held-back "
                         f"executions ({hb:+d}), which therefore stood. A person books them from the raw read of "
                         f"{e['since']} (docs/RUNBOOK.md section 9.7); the quarantine stays until then")
        keep[s] = e
    unexplained = []
    for s in sorted((set(disagree) | set(conflicts)) - set(held)):
        why = disagree.get(s) or f"IBKR lists {s} on {len(conflicts[s])} rows"
        ids = naming(s, actions, start, F)
        entry = {"since": F.isoformat(), "why": why, "explained_by": ids,
                 "ibkr_rows": conflicts.get(s), "ibkr_position": None if s in conflicts else pos.get(s, 0),
                 "ledger_shares": totals.get(s, 0)}
        if not ids:
            entry["unexplained"] = actions_error or "no corporate action in Alpaca's feed names it"
            unexplained.append(s)
        new[s] = entry
    unexplained = sorted(set(unexplained) | {s for s, e in keep.items() if e.get("unexplained")})
    if len(unexplained) > UNEXPLAINED_MAX:
        refuse.append(f"{len(unexplained)} names disagree with IBKR and no corporate action explains them "
                      f"({', '.join(unexplained)}); a quarantine holds back at most {UNEXPLAINED_MAX}"
                      + (f" (Alpaca's corporate actions could not be read: {actions_error})" if actions_error else ""))
    return {"keep": keep, "new": new, "released": released, "unexplained": unexplained, "refuse": refuse}


def save(state: Path, symbols: dict, write) -> None:
    """Write the quarantine (`write`: the records module's atomic writer). An empty one is written
    too, so the file always says what the last verify left."""
    write(Path(state) / QUARANTINE_FILE, {"symbols": dict(sorted(symbols.items())),
                                          "_note": "written by the twin's verify (quantt/twin/quarantine.py)"})


def without(led: dict, symbols) -> dict:
    """A copy of the ledger with `symbols` taken out of every slug, for `check_against_broker`
    only: a quarantined name is compared by no one until it is released."""
    out = json.loads(json.dumps(led))
    for sl in (out.get("sleeves") or {}).values():
        for s in symbols:
            (sl.get("shares") or {}).pop(s, None)
    return out


def hold_targets(plans: list, before: dict, symbols) -> list:
    """The plans with every slug's target in a quarantined name set back to the slug's holding in
    the ledger `before`: nothing in it is ordered (the send), or booked as a fill or as a cross
    inside the account (the verify), until it is released."""
    if not symbols:
        return plans
    import dataclasses
    out = []
    for p in plans:                    # the send's books.SlugPlan or the verify's net.SleevePlan
        held = (before["sleeves"].get(p.slug) or {}).get("shares", {})
        t = dict(p.targets)
        for s in symbols:
            if held.get(s, 0):
                t[s] = held[s]
            else:
                t.pop(s, None)
        out.append(dataclasses.replace(p, targets=dict(sorted(t.items()))))
    return out



def books_holding(led: dict, symbols) -> dict:
    """{book: [quarantined symbols]} for every book one of whose slugs holds a quantity other than
    zero of a name in `symbols` in the ledger `led` (module docstring: such a book is held). The
    account's `legacy` slug belongs to no book: it is flattened by its own plan, in which
    `hold_targets` already keeps the quarantined name. Per slug, not summed: two events sleeves
    long and short the same count each carry the name at a wrong count.

    The slug names are `quantt.twin.books.slug_book`'s, spelled here and pinned to it by a test:
    this module stays free of imports, because the books' reads (quantt/session/switch.py) import
    it, and the P&L reports that read switch.py may reach no order code
    (scripts/ops/tests/test_report_no_order_path.py)."""
    if not symbols:
        return {}
    out: dict = {}
    for slug, sl in sorted((led.get("sleeves") or {}).items()):
        if slug == "legacy":
            continue
        if slug in ("cef", "c4"):
            b = slug
        elif slug.startswith("events/") and len(slug) > len("events/"):
            b = "events"
        else:
            raise QuarantineError(f"ledger slug {slug!r} belongs to no book this twin trades")
        held = {s for s in symbols if (sl.get("shares") or {}).get(s, 0)}
        if held:
            out.setdefault(b, set()).update(held)
    return {b: sorted(v) for b, v in sorted(out.items())}
