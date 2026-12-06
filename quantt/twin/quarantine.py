"""Quarantine: a name the twin cannot reconcile with IBKR, held back so the rest of the book books and trades.

WHY (team lead 2026-12-03, "implement these", after the 2026-12-02 PBT session). Until now one
name that IBKR and the ledger disagreed on stopped the whole account: the verify booked nothing,
and the send refused every later session until a person repaired the ledger by hand. On 2026-12-02
that name was PBT. IBKR paper processed the trust's reorganization (Alpaca corporate action
e08d3698, effective 2026-12-01) and listed two PBT rows, the old contract and the new one, and 84
orders in 83 other names could not be booked for a day. A quarantine holds back the one name and
books the rest.

WHAT A QUARANTINED NAME MEANS, at the verify and at the send:
  * every slug that answers for it (below) has an UNMEASURED P&L (None) while it is held: the ticker's close is not
    the holding's value across a corporate action (a 1:2 reverse split marks the ledger's old share
    count at the doubled price; review of the build, 2026-12-03, 1), so the book's P&L of record
    has a gap those days rather than a wrong number;
  * the verify books none of its executions that day. They are kept in the entry, with the
    session whose saved raw read (`<day>/ibkr_raw.json`) holds them: a past day's executions can
    be booked only from that file, because IBKR never returns them again (2026-12-02 proved it).
    Its slugs keep the holdings they had, and it is left out of the reconcile and the ledger check;
  * the send takes it out of IBKR's positions and the ledger's before `check_against_broker`, and
    sends no order in it, so every other name is compared as strictly as before;
  * EVERY BOOK THAT ANSWERS FOR IT IS HELD, at its decide and at the send (`held_books`; release
    checks of f6c4a01 and bdf576c, 2026-12-04). A book answers for it when one of its slugs holds
    the name or another party of the action that explains it (a spin-off's parent: the
    quarantined name is then the child, which no slug holds); a name no slug answers for holds
    every book. A book sizes on its equity from the ledger, which values those names at counts
    and closes that no longer belong together: after a split, a merger ratio or a spin-off every
    other target of that book would be sized on a wrong equity, every session until a person
    settles the name. So the book's decide refuses (`quantt.session.switch.refuse_quarantined`)
    and the send holds the book at its holdings as well, for a books' clone older than this
    twin. Before the quarantine the whole account stopped; now the books that do not answer for
    the name trade;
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

WHERE IT CAN START AND END: only at the verify of a session whose set went (STARTED). The verify of
a session with nothing sent reads no IBKR position, so it neither starts nor releases one (the
execution-engineer, release check of bdf576c). Two consequences, both failing closed:
  * a change IBKR shows first at a SEND, before any verify has seen it (an overnight split, say),
    makes that send refuse on the ledger check for every book, as before this build, and every
    send after it, until a person repairs the ledger (docs/RUNBOOK.md 9.7);
  * on a day with nothing to send (every book that would trade is held, say) a quarantined name is
    not released, and the books that answer for it stay held.

LIFTING IT. A quarantined name is released by itself only at a verify where IBKR lists it on one
row at the ledger's own figure AND no execution in it was held back: then IBKR settled the event
and nothing went unbooked. A name with held-back executions is never released by this module
(release check of 95651d2, the quant-reviewer): IBKR back at the ledger's figure may mean the
executions were undone, or that they stood and a corporate action folded them into IBKR's count
(bought, then reverse-split), and only the second spent cash the ledger never booked. Whether
IBKR comes to agree with the ledger, or with the ledger PLUS the held-back executions, the
quarantine stays and the record says which: booking a past day's fill onto today's ledger, or
writing it off, is a person's repair, from that day's raw read (docs/RUNBOOK.md section 9.7). On
2026-12-02 the PBT buy-back landed on the old contract's row, which was gone the next morning,
not converted: a person's case.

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
        try:
            dt.date.fromisoformat(e["since"])
        except ValueError as x:
            raise QuarantineError(f"{p}: entry {s!r} has a 'since' that is not a date: {x}") from None
        if not isinstance(e.get("parties"), list) or not all(isinstance(x, str) for x in e["parties"]):
            raise QuarantineError(f"{p}: entry {s!r} has no 'parties' list (the other names of the actions "
                                  f"that explain it; [] for none): {e!r}")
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
        held_back = e.get("held_back_executions") or []
        if s not in conflicts and pos.get(s, 0) == totals.get(s, 0) and not held_back:
            released[s] = (f"IBKR lists {s} on one row at {pos.get(s, 0):+d}, the ledger's own figure, and no "
                           f"execution was held back: the event that quarantined it on {e['since']} is settled")
            continue
        e = dict(e)
        hb = sum((x["qty"] if x["side"] == "buy" else -x["qty"]) for x in held_back)
        if held_back and s not in conflicts and pos.get(s, 0) == totals.get(s, 0):
            # Release check of 95651d2 (the quant-reviewer): IBKR back at the ledger's figure says nothing
            # about the held-back executions. Bought, then folded into a reverse split, they show as no
            # change in shares while their cost was paid; released, they would be dropped unbooked and
            # the book sized on equity that never paid for them. A person settles them.
            e["note"] = (f"IBKR lists {s} at {pos.get(s, 0):+d}, the ledger's own figure, but {len(held_back)} "
                         f"execution(s) ({hb:+d} shares) were held back on {e['since']} and never booked: whether "
                         "they stood (folded into IBKR's count by the corporate action) or were undone, a person "
                         f"books them or writes them off from the raw read of {e['since']} (docs/RUNBOOK.md "
                         "section 9.7); the quarantine stays until then")
        elif hb and s not in conflicts and pos.get(s, 0) == totals.get(s, 0) + hb:
            e["note"] = (f"IBKR now holds {pos.get(s, 0):+d}: the ledger's {totals.get(s, 0):+d} plus the held-back "
                         f"executions ({hb:+d}), which therefore stood. A person books them from the raw read of "
                         f"{e['since']} (docs/RUNBOOK.md section 9.7); the quarantine stays until then")
        keep[s] = e
    unexplained = []
    for s in sorted((set(disagree) | set(conflicts)) - set(held)):
        why = disagree.get(s) or f"IBKR lists {s} on {len(conflicts[s])} rows"
        ids = naming(s, actions, start, F)
        parties = sorted({x[0] for a in actions if a["id"] in ids for x in a["parties"]} - {s})
        entry = {"since": F.isoformat(), "why": why, "explained_by": ids, "parties": parties,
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


BOOKS = ("cef", "c4", "events")


def _book_of(slug: str) -> str | None:
    """`quantt.twin.books.slug_book`'s map, spelled here and pinned to it by a test: this module
    stays free of imports, because the books' reads (quantt/session/switch.py) import it, and the
    P&L reports that read switch.py may reach no order code
    (scripts/ops/tests/test_report_no_order_path.py). None for `legacy`, which belongs to no book."""
    if slug == "legacy":
        return None
    if slug in ("cef", "c4"):
        return slug
    if slug.startswith("events/") and len(slug) > len("events/"):
        return "events"
    raise QuarantineError(f"ledger slug {slug!r} belongs to no book this twin trades")


def affected(sleeves: dict, entries: dict) -> tuple:
    """({slug: [quarantined names]}, [names no slug answers for]) for the ledger's `sleeves` (the
    ledger's table, or `quantt.twin.ledger_view`'s: each row has `shares`) and the quarantine
    `entries` ({name: entry}, from `load`).

    A slug answers for a quarantined name when it holds a quantity other than zero of the name, or
    of a PARTY of a corporate action that explains it (`entry["parties"]`): in a spin-off the name
    is the new child, which no slug holds, and the slug holding the parent is the one whose value
    is wrong (the parent's close drops by the child's value; release check of bdf576c, 2026-12-04,
    the quant-reviewer's probe). Per slug, not summed: two events sleeves long and short the same
    count each carry the name at a wrong count. A name no slug answers for (unexplained, or
    explained by an action whose parties no slug holds) cannot be placed in a book, so every book
    answers for it (`held_books`)."""
    by_slug: dict = {}
    orphans = []
    for name, e in sorted(entries.items()):
        syms = {name} | set(e["parties"])
        hit = [slug for slug, r in sorted(sleeves.items()) if any((r.get("shares") or {}).get(x, 0) for x in syms)]
        for slug in hit:
            by_slug.setdefault(slug, []).append(name)
        if not hit:
            orphans.append(name)
    return by_slug, orphans


def held_books(led: dict, entries: dict) -> tuple:
    """({book: [quarantined names]}, orphans): every book one of whose slugs answers for a
    quarantined name (`affected`), and every book for a name no slug answers for. Such a book is
    held (module docstring, WHAT A QUARANTINED NAME MEANS). `legacy` answers for its own names and
    holds no book: it is flattened by its own plan, in which `hold_targets` keeps the name."""
    if not entries:
        return {}, []
    by_slug, orphans = affected(led.get("sleeves") or {}, entries)
    out: dict = {}
    for slug, names in by_slug.items():
        b = _book_of(slug)
        if b is not None:
            out.setdefault(b, set()).update(names)
    for b in (BOOKS if orphans else ()):
        out.setdefault(b, set()).update(orphans)
    return {b: sorted(v) for b, v in sorted(out.items())}, orphans
