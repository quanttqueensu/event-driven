"""A limit on new buys in the named sleeves, from what Core and C4 hold: the loss of all of it in one past week.

THE RULE. Put Core's and C4's holdings in the twin's ledger, booked through the as-of session D, at D's closes, through
each fund's return over 12 to 18 March 2020 (the table the book file names). What that loss and `other_loss_usd` (the
other event sleeves in the same week) leave under limit_frac x book_usd is the ROOM. The budgeted sleeves' full
targets lose `sleeve_loss` a dollar in that week, so
    share = clip(room / (their target dollars x sleeve_loss), 0, 1)
and a fund the sleeve does not hold is bought at share x its target. WHAT IS HELD IS NEVER SOLD BY THIS RULE, and
while the share is under 1 it is never added to either: it stays until its own decision lowers it, so a sleeve's
exits run as they did. Topping a holding up to share x target was tried and dropped: more orders, no less loss.

WHY ONE LOSS FOR EVERY FUND OF THE SLEEVE and a table for Core and C4: a unit-trust fund is held three sessions and the
list changes daily, so a per-fund table would always be missing somebody; Core and C4 hold a fixed list.

A FUND THAT WAS NOT LISTED IN MARCH 2020 can never have a return. The table names it with an empty return and its first
listing date, and it takes the plain average of the priced funds of its own book. A fund the table does NOT name is
not a new listing until somebody says so: it is refused, by name.

WHAT IS MISSING STOPS THE BUYS, NEVER THE LIMIT. No Core or C4 row in the ledger, a quarantined name, no close, no table
or an unknown fund: the share is 0, nothing new is bought, exits still go, and the plan records why. It never falls
back to full size. In mode "record" (the trial) the same figures are written to plan.json and no target changes.

ALIGNMENT. Holdings and closes are D's, and the plan trades at the close of F, the session after D. What Core and C4
trade at F's own close is not known here and is one session late in the measure.

Nothing here sends, and `apply` reads no file, clock or broker.
"""
from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

BOOKS = ("cef", "c4")
COLUMNS = ("symbol", "book", "ret", "first_listed")


class BudgetError(RuntimeError):
    """The loss cannot be measured; the message names what is missing."""


def read_table(path: Path) -> dict:
    """{symbol: {"book", "ret" (float or None), "first_listed"}}; raises naming the row it cannot use."""
    try:
        with open(path, newline="") as f:
            rd = csv.DictReader(f)
            rows, cols = list(rd), tuple(rd.fieldnames or ())
    except OSError as e:
        raise BudgetError(f"the March 2020 table {path} cannot be read ({type(e).__name__})") from None
    if cols != COLUMNS or not rows:
        raise BudgetError(f"{path} must have the columns {COLUMNS} and at least one row, has {cols}")
    out: dict = {}
    for r in rows:
        s, raw = r["symbol"], r["ret"]
        if not s or s in out or r["book"] not in BOOKS:
            raise BudgetError(f"{path}: row {r} has no symbol, a repeated one, or a book not in {BOOKS}")
        if raw == "":
            try:
                late = dt.date.fromisoformat(r["first_listed"] or "")
            except ValueError:
                raise BudgetError(f"{path}: {s} has neither a return nor a first listing date") from None
            if late <= dt.date(2020, 3, 11):
                raise BudgetError(f"{path}: {s} was listed {late}, before the week, and has no return")
            v = None
        else:
            try:
                v = float(raw)
            except ValueError:
                raise BudgetError(f"{path}: {s} has return {raw!r}, not a number") from None
            if not -1 < v < 1:
                raise BudgetError(f"{path}: {s} has return {v}, outside -1 to 1")
        out[s] = {"book": r["book"], "ret": v}
    for b in BOOKS:
        if not any(x["book"] == b and x["ret"] is not None for x in out.values()):
            raise BudgetError(f"{path} has no priced fund for book {b!r}")
    return out


def book_loss(book: str, shares: dict, closes: dict, table: dict) -> dict:
    """The dollars `book` loses in that week as held (negative: it gains), and the funds given the book's average."""
    known = [x["ret"] for x in table.values() if x["book"] == book and x["ret"] is not None]
    mean = sum(known) / len(known)
    held = {s: q for s, q in shares.items() if q}
    unknown = sorted(s for s in held if s not in table)
    if unknown:
        raise BudgetError(f"{book} holds {unknown}, which the March 2020 table does not name")
    unpriced = sorted(s for s in held if not (isinstance(closes.get(s), (int, float)) and math.isfinite(closes[s])
                                              and closes[s] > 0))
    if unpriced:
        raise BudgetError(f"no close on the as-of session for {unpriced}, held by {book}")
    loss, avg = 0.0, []
    for s, q in sorted(held.items()):
        r = table[s]["ret"]
        if r is None:
            r = mean
            avg.append(s)
        loss -= q * closes[s] * r
    return {"loss_usd": loss, "names": len(held), "at_the_average": avg}


def share_allowed(cfg, losses: dict, target_usd: float) -> dict:
    """The room and the share of the budgeted sleeves' target it covers."""
    limit = cfg.limit_frac * cfg.book_usd
    room = limit - cfg.other_loss_usd - sum(x["loss_usd"] for x in losses.values())
    need = target_usd * cfg.sleeve_loss
    if not (math.isfinite(room) and math.isfinite(need)):
        raise BudgetError(f"the room {room!r} or the sleeves' loss {need!r} is not a finite number")
    share = 1.0 if need <= 0 else min(max(room / need, 0.0), 1.0)
    return {"limit_usd": limit, "other_loss_usd": cfg.other_loss_usd, "books": losses, "room_usd": room,
            "room_in_sleeve_usd": max(room, 0.0) / cfg.sleeve_loss,       # what the room would carry, buys or none today
            "sleeve_target_usd": target_usd, "sleeve_loss_usd": need, "share": share}


def target_dollars(cfg, plans, closes: dict) -> float:
    """What the budgeted sleeves want to hold, in dollars; long only, or the one loss a dollar means nothing."""
    tot = 0.0
    for p in plans:
        if p.slug in cfg.sleeves:
            for s, q in p.targets.items():
                if q < 0:
                    raise BudgetError(f"{p.slug} wants to be short {s}; this budget is for long-only sleeves")
                if s not in closes:
                    if p.action == "decided":
                        raise BudgetError(f"no close on the as-of session for {s}, wanted by {p.slug}")
                    continue                            # a sleeve that only holds buys nothing (net.py)
                tot += q * closes[s]
    return tot


def apply(cfg, plans, held: dict, share: float) -> tuple:
    """(plans, {slug: {symbol: [wanted, allowed]}}): each budgeted sleeve's buys cut to `share` of its target, and
    what it holds neither added to nor sold. At share 1 every plan comes back unchanged."""
    if not 0.0 <= share <= 1.0:
        raise BudgetError(f"share {share!r} is outside 0 to 1")
    out, cut = [], {}
    for p in plans:
        if p.slug not in cfg.sleeves or share == 1.0:
            out.append(p)
            continue
        h = held.get(p.slug, {})
        t = {s: (q if q <= h.get(s, 0) else max(h.get(s, 0), 0) or math.trunc(share * q)) for s, q in p.targets.items()}
        moved = {s: [q, t[s]] for s, q in p.targets.items() if t[s] != q}
        if moved:
            cut[p.slug] = moved
        out.append(dataclasses.replace(p, targets={s: q for s, q in t.items() if q}))
    return out, cut


def no_new_buys(cfg, plans, held: dict) -> tuple:
    """`apply` at share 0 for a day nothing could be measured. It does no arithmetic and calls nothing that can
    refuse, because it is outside `run`'s try: raising here would stop the whole events plan, exits included."""
    out, cut = [], {}
    for p in plans:
        if p.slug in cfg.sleeves:
            h = held.get(p.slug, {})
            t = {s: min(q, max(h.get(s, 0), 0)) for s, q in p.targets.items()}
            if t != p.targets:
                cut[p.slug] = {s: [q, t[s]] for s, q in p.targets.items() if t[s] != q}
            p = dataclasses.replace(p, targets={s: q for s, q in t.items() if q})
        out.append(p)
    return out, cut


def run(cfg, plans, held: dict, closes: dict, table_dir: Path, holdings) -> tuple:
    """(plans, record). `holdings()` returns ({book: {symbol: shares}}, {symbol: close}) for Core and C4 and is called
    here so that ANY failure to read them, a network error included, stops the buys and not the exits."""
    path = Path(table_dir) / cfg.table
    rec: dict = {"mode": cfg.mode, "table": cfg.table}
    try:
        table = read_table(path)
        rec["table_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        shares, px = holdings()
        missing = [b for b in BOOKS if b not in shares]
        if missing:
            raise BudgetError(f"no holdings for {missing}")
        losses = {b: book_loss(b, shares[b], px, table) for b in BOOKS}
        rec.update(share_allowed(cfg, losses, target_dollars(cfg, plans, closes)))
        new, cut = apply(cfg, plans, held, rec["share"])
        rec.update(cut=cut, applied=cfg.mode == "apply")
        json.dumps(rec, allow_nan=False), line(rec)    # plan.json must be able to hold it, and the runner to print it
    except Exception as e:  # noqa: BLE001 -- recorded, printed by the runner, and it stops every new buy
        rec = {"mode": cfg.mode, "table": cfg.table, "refused": f"{type(e).__name__}: {e}", "share": 0.0}
        new, cut = no_new_buys(cfg, plans, held)
        rec.update(cut=cut, applied=cfg.mode == "apply")
    return (new if rec["applied"] else plans), rec


def line(rec: dict) -> str:
    how = "" if rec["applied"] else " (RECORDED ONLY, no order changed)"
    n = sum(len(x) for x in rec["cut"].values())
    if "refused" in rec:
        return f"  CRASH BUDGET{how}: cannot be measured, so nothing new is bought, {n} name(s) cut: {rec['refused']}"
    b = ", ".join(f"{k} ${v['loss_usd']:,.0f}" for k, v in rec["books"].items())
    return (f"  CRASH BUDGET{how}: March 2020 loss {b}, other sleeves ${rec['other_loss_usd']:,.0f}, room "
            f"${rec['room_usd']:,.0f} of ${rec['limit_usd']:,.0f}, enough for ${rec['room_in_sleeve_usd']:,.0f} of the budgeted sleeves; new buys at {rec['share']:.0%} of target, {n} name(s) cut")
