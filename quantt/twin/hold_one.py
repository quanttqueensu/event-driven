"""Hold every name whose difference at IBKR is a payment in shares a fund has announced, and at most ONE
at a fraction of a share that nothing explains, and trade the rest.

ON FOR THE PAPER ACCOUNT, by the team lead's ruling of 2026-12-24 (docs/SYSTEM.md section 5); the ruling of
2026-12-23 covered TY alone (quantt/twin/residues.py). All of this sits behind `hold_one_name` in
ops/twin/ibkr_twin.json (quantt/twin/config.py `load`). Off or absent, `read_rows` is
`residues.positions_apart` and nothing below runs. A real-money account needs its own ruling.

WHY. On 2026-12-23 IBKR listed TY at 7.3443 after a distribution paid in shares. The strict reader
(`quantt.broker.ibkr.position_rows`) refuses a fraction for the whole account, so no book traded in
any name that day. The next fund that pays in shares does the same, and whether a person can record
it before 15:30 is luck.

THE RULE. After the recorded extras are taken off, a row at a fraction of a share is a name to hold:
  * it must look like a distribution on something the ledger held. A fund figures the payment on the
    shares held before the ex-date and pays it days later, whatever is held by then: TY's 1.3443 came
    on 2026-12-22 on 17 shares of which the ledger still had 6 (E-2026-12-23-08). So the difference
    from the ledger's count must add to the holding, and be under GAP_MAX of the count the ledger has
    now, or else of the largest count a ledger booked in the last PAST_SESSIONS sessions had ON THE
    SIDE OF THE DIFFERENCE (`explain`). That second case is a name sold since the ex-date, or sold and
    bought back smaller, or a name whose side changed: a fund can be long at its ex-date and short by
    the day it pays, and the payment then takes IBKR's short toward zero. With executions in the name that day it is
    judged on the ledger's count plus those, and on nothing earlier;
  * where the ledger holds the name, IBKR must show it on the ledger's side. A payment that would carry
    a small holding past zero refuses. One IBKR row under the ticker;
  * a name whose difference is the size of a payment in `ops/twin/announced_distributions.json`, on what
    the ledger held at the close before its ex-date, is EXPLAINED (quantt/twin/announced.py: the entry,
    its range, whole-share payments, shorts). ANY NUMBER of explained names is held apart at once,
    whether the ledger still holds them or not: funds of one sponsor pay on one day, and a fund may be
    sold between its ex-date and its pay date;
  * ONE name at most that is not explained, by the lines above, whether the ledger holds it or sold it.
    Two refuse. So does one beside a name the quarantine holds unexplained, and any held name beside a
    whole-share mismatch in another that nothing explains (the send's ledger check and the verify
    compare every other name exactly): two names nobody can explain are not one name's trouble
    (`quarantine.UNEXPLAINED_MAX`, team lead 2026-12-03);
  * a name with an entry in ops/twin/residues.json is never held by this rule, so a second difference in it,
    a fraction or whole shares, still stops every book until a person corrects its entry;
  * if the slugs' holdings of a name cancel out, its count is zero and it is still held, so an
    unexplained fraction in it can be judged against nothing, and refuses;
  * no order goes in any of them: every slug's target in it is set back to the slug's holding
    (`quarantine.hold_targets`), both legs of a change of side and a cross inside the account included;
  * each is out of both sides of the ledger check, and every other name is compared to the share;
  * each is marked, wherever it is shown, ANNOUNCED or UNEXPLAINED. Both are a FAIL until a person
    records them. The unexplained one is listed first, for a person to look at that day: it may be a
    broker error or a second fill, and an announced one has the size a fund said it would have.
Nothing is written that a later run trusts: each send, probe and verify judges IBKR's figure again, so
the hold ends by itself when a person records the extra or IBKR is back at the ledger's figure.
A refusal raises UnexpectedReply, the strict reader's own error, so every caller refuses as it did.

A HOLD LEAVES OUT AN EXIT. A sleeve due to sell the held name does not, while its other orders go,
the hedge's included: the ex-date sleeves cover the IWM short as if the fund had been sold, so the
book is left long the fund without its hedge until the name is released (docs/RUNBOOK.md 9.7).

ARE THE BOOKS THAT HOLD IT HELD TOO? Only when it could matter (`book_errors`). A quarantined name
holds its books, because nothing bounds how wrong their equity is. A recorded distribution does not,
because a person has checked it. This is between the two: nobody has looked, and the error is known.
The ledger values the name at its own count and has none of the payment in it, so the books together
are wrong by the payment x close. Which book it belongs to cannot be read off a position, so each book
that holds the name is charged:
  * on the account's side of it: the whole of it, or its share by holdings if that is larger (it is when
    another book is on the other side);
  * on the other side: its share by holdings.
HOW LARGE THE PAYMENT CAN BE. For an announced name, what shows: a second fill beside the payment has to
leave the total inside the payment's range, so it can hide at most the width of that range (twice the
margin; one share more in whole shares), and the limit is not made stricter for it. For the name nothing
explains, WHAT SHOWS IS NOT ENOUGH: a second fill the other way cancels part of the payment. 64 shares
added to a short, and a buy of 60 filled twice, leave 4 to see (review of 2026-12-24). So it is charged
|IBKR - ledger| + THE NAME'S LAST ORDER, as if that had filled a second time: the payment is what shows
less the second fill, and the second fill is at most the order (`last_orders`). The last order is that of
the newest session whose verify compared the name with IBKR (zero if it had none). A name held
apart gets no order, so the newest session alone would say zero from the second morning, and the book
would trade on the day after it was held. A book that traded the name in that session is charged too,
|IBKR - ledger| + its own order, whether it still holds the name or sold it out: filled twice, it is short
without knowing it. Where no such session can be read, every book that holds the name, or last traded it,
is held.
A book's charges are ADDED over every name held apart in it, announced and unexplained together, each
at its full size: four names at 0.1% are 0.4%, and two errors are not taken to cancel. A book charged
in total at most EQUITY_ERROR_MAX (0.25%) of the equity its plan was sized on trades. A target
moves at most in proportion to equity, so 0.25% moves one of under 400 shares by less than one share;
on $100,000 it is $250. A book charged more, or whose equity or whose names' closes cannot be read, is HELD
at its holdings and its P&L is UNMEASURED, as a quarantined name's book is; the others trade. By this
rule TY's 1.3443 shares, about $39 at 2026-12-14's close of 29.15, would hold no book (no order went in TY
in the session before); a payment of a third of a holding worth more than 1% of its book would, and so
would an unexplained fraction of any size after an order worth more than 0.25% of it.
WHERE THE HOLDINGS CANCEL OUT, across the account or inside one book, no share of the gap can be worked
out from them, so EVERY book that holds the name is held and the others trade.
NOT CHARGED: a name no slug holds any more, when a payment explains it, or when no book traded it in the
last session that compared it. It is in no book's equity, so it adds nothing to a book's
error, however large the payment. What the equity of the book that sold it lacks is the distribution
itself, as this price-only ledger lacks every distribution, paid in cash or in shares.

A SECOND SET OF FILLS STILL REFUSES (CLAUDE.md order-path rule 2). The twin's orders are whole shares.
A second set moves every name it trades by whole shares, and only the names held are excused: one
unexplained, and those whose difference is the size of a payment on a holding from before its ex-date.
So a second set of two names or more fails the ledger check as before, unless each of its other names
is due a payment and the second fill lands inside that payment's range. The guards that come
before that (STARTED, open orders, the order log, today's executions: quantt/twin/guard.py) and the
verify's FOREIGN execution check are not touched. What a fraction could hide is a second set made of
one order, in that same name, that adds to the holding and is smaller than GAP_MAX of it. The send therefore refuses, for
every book, when the last session that sent ordered the name and its verify did not account for those
orders in full: every share executed, and IBKR's figure that evening whole and the ledger's
(`quantt.twin.guard.unaccounted`). It also refuses when that session ordered a name that is due an
announced payment and shows a difference of another size: a payment and a second fill together look
like that (TY's 1.3443 less a second sale of 1 is 0.3443), and a payment alone does not. WHAT IS LEFT: a second fill that IBKR shows only after that
evening's figure already agreed to the share. Nothing in a position separates it from a distribution
that lands overnight in a name traded the day before (the ordinary case: the books trade about half
of the funds they hold on any day), and refusing both would stop every book each time. No order goes
in the name while it is held, so nothing is added to it, and a person sees it that morning.

AT THE VERIFY AND THE FLEX READ the same rule reads the day's rows, with the day's executions in the
name added to the ledger's count. Every other name is booked. The session FAILS, naming the name,
every day until a person records it or IBKR changes: the hold is a stop-gap and must stay loud
(verify.json, send.json, and the health board through status.json). If the twin TRADED the name that
session, so the fraction arrived between the send and the read, its executions cannot be told from
a change IBKR made to them, and it goes to the quarantine instead, executions held back (2026-12-02's
PBT: IBKR voided a filled buy overnight).

`flex-check`, `ops/rebuild_twin_read.py` and the epoch keep the strict reader, and refuse.
"""
from __future__ import annotations

import dataclasses
import json
import math
from decimal import Decimal, InvalidOperation
from typing import Callable

from quantt.twin import announced, quarantine, residues, status

# Strictly less than 35% (review of 2026-12-24: half let a second fill of up to half the holding pass).
# A 1-for-2 reverse split leaves half the shares and a 3-for-2 split adds half, so neither can pass as
# a distribution. The two distributions known are inside it: TY's extra was 22% of the ledger's count
# (1.3443 on 6), and STK's would be 33.8% ($13.2298 on a close of 39.09; at a reinvestment price below
# 37.80 it would be 35% or more, and refuse).
GAP_MAX = Decimal("0.35")
PAST_SESSIONS = 30                # how far back a booked ledger may explain a payment (ex-date to pay date)
EQUITY_ERROR_MAX = 0.0025
SECTION = "hold_one_name"         # the key in the send's and verify's records, and in status.json


@dataclasses.dataclass(frozen=True)
class Rule:
    """What a read is judged against. Both files are read only when a fraction is found, so one that
    cannot be read never stops a probe or a verify that did not need it."""
    on: bool
    ledger: Callable[[], dict | None]      # the twin's ledger; None: no epoch yet (a dry run)
    quarantined: Callable[[], dict]        # quarantine.json's names
    past: Callable[[str], dict] = lambda sym: {}      # `past_counts` of one name: what it was held at
    announced: Callable[[], dict] = dict              # `quantt.twin.announced.due`: payments that may have come


def _name(r: dict) -> str:
    from quantt.broker.ibkr import from_ib_symbol
    return from_ib_symbol(r.get("local_symbol") or r.get("symbol") or "")


def mark(entry: dict) -> str:
    """ANNOUNCED, or UNEXPLAINED: a fraction in a quarantined name is compared with nothing, so nothing
    explains it either."""
    return "ANNOUNCED" if "announced" in entry else "UNEXPLAINED"


def in_order(held: dict) -> list:
    """[(symbol, entry)] for a person to read: the unexplained first, then by symbol."""
    return sorted(held.items(), key=lambda kv: (mark(kv[1]) == "ANNOUNCED", kv[0]))


def _shares(r: dict) -> Decimal | None:
    """The row's quantity when it is a US stock. None for everything else, which the strict reader then
    accepts or refuses as it always has."""
    if r.get("sec_type") != "STK" or r.get("currency") != "USD":
        return None
    try:
        q = Decimal(str(r.get("position")))
    except InvalidOperation:
        return None
    return q if q.is_finite() else None


def _fraction(r: dict) -> Decimal | None:
    q = _shares(r)
    return q if q is not None and q != q.to_integral_value() else None


def _whole(r: dict) -> Decimal | None:
    q = _shares(r)
    return q if q is not None and q == q.to_integral_value() else None


def judge(q: Decimal, count: int) -> str | None:
    """Why `q`, IBKR's fractional figure, is not a distribution on `count` shares, or None."""
    if count == 0:
        return "the ledger holds none of it, so nothing says what the fraction is"
    if (q > 0) != (count > 0):
        return f"it is on the other side from the ledger's {count:+d}"
    gap = abs(q - count)
    if gap >= GAP_MAX * abs(count):
        return (f"it is {gap} from the ledger's {count:+d}, {gap / abs(count):.0%} of it, and a distribution "
                f"is taken to be under {GAP_MAX:.0%}")
    return None


def explain(q: Decimal, own: int, past: Callable[[], dict]) -> tuple:
    """(why, was) for a name with no execution that day: `why` is None when `q` is a distribution on the
    ledger's `own` count, or on a holding it had before (module docstring, THE RULE), which is then
    `was`, {"count", "session"}, to be recorded. `past()` is `past_counts` of the name, asked only when
    the count now does not explain it."""
    why = judge(q, own)
    extra = q - own
    if own and (q > 0) != (own > 0):
        return why, None
    if why is None and (extra > 0) == (own > 0):
        return None, None
    if why is None or abs(q) < abs(own):
        why = f"it is fewer shares than the ledger's {own:+d}, and a distribution adds to a holding"
    was = past().get("long" if extra > 0 else "short")
    if was is None:
        return why + f"; no ledger booked in the last {PAST_SESSIONS} sessions held it on the difference's side", None
    if abs(extra) >= GAP_MAX * abs(was["count"]):
        return why + (f"; the difference is {abs(extra) / abs(was['count']):.0%} of the {was['count']:+d} held on "
                      f"{was['session']}"), None
    return None, was


def past_counts(state, F) -> Callable[[str], dict]:
    """sym -> {"long": {"count", "session"}, "short": {...}}: the largest net count on each side that a
    booked ledger held within the PAST_SESSIONS sessions up to F. `<day>/ledger_before.json` is the
    ledger that stood going into that day's close (quantt/twin/verify.py writes it when it books the
    day), so what it holds was held until then. Never a later day than F (no lookahead). A file that
    cannot be read raises UnexpectedReply: a holding nobody can read explains nothing."""
    from ops.schedule.nyse_calendar import previous_trading_day

    def of(sym: str) -> dict:
        floor = F
        for _ in range(PAST_SESSIONS):
            floor = previous_trading_day(floor)
        out: dict = {}
        for day, p in announced.booked_ledgers(state, F):
            if day < floor.isoformat():
                continue
            n, _ = announced.net_count(p, sym)
            side = "long" if n > 0 else "short"
            if n and abs(n) >= abs((out.get(side) or {"count": 0})["count"]):
                out[side] = {"count": n, "session": day}
        return out
    return of


def last_orders(state, F, names, today: dict | None = None) -> dict:
    """{name: {"session", "order", "books"}} for what a second fill could hide in each (module docstring, HOW
    LARGE THE PAYMENT CAN BE): the shares the twin ordered in it, both legs of a change of side added, in the
    newest session before F whose verify compared it with IBKR, and what each book traded of that.

    Going back from F: a session that held the name apart or in quarantine, or is not booked, compared
    nothing, so it is passed, whatever it ordered counted with the rest. No session at all: the twin never sent,
    nothing can have filled twice, zero. `order` None: a session on the way cannot be read, or none of
    the last PAST_SESSIONS compared the name; `books` then has who traded it last, as far back as can be read.
    A day with no STARTED whose verify says that it sent IS such a session: read as no session, its order would
    be zero and the book would trade (review of 2026-12-24). A day that sent nothing is no session.

    `today` (the verify, whose own session has sent and compared nothing yet) is {name: {"order", "books"}} of
    F itself: an order IBKR returned no execution for can still have filled."""
    from quantt.twin import guard

    def was_sent(day) -> bool:
        if (day / "STARTED").exists() or not (day / "verify.json").exists():
            return (day / "STARTED").exists()
        try:
            v = json.loads((day / "verify.json").read_text())
            return bool(v.get("started") or v.get("bookings"))
        except (OSError, ValueError, AttributeError):       # it cannot say that nothing was sent
            return True
    days = sorted((d for d in state.iterdir() if d.is_dir() and guard._DAY.fullmatch(d.name)
                   and d.name < F.isoformat() and was_sent(d)), reverse=True)[:PAST_SESSIONS]

    def traded(day, sym) -> tuple:
        """(shares ordered, None with STARTED gone; {book: shares}; whether the verify compared the name)."""
        n = (sum(abs(int(o["qty"])) for o in json.loads((day / "STARTED").read_text())["orders"] if o["symbol"] == sym)
             if (day / "STARTED").exists() else None)
        v = json.loads((day / "verify.json").read_text()) if (day / "verify.json").exists() else {}
        if not v.get("ledger_applied"):
            return n, {}, False
        by: dict = {}
        for b in v["bookings"]:
            if b["symbol"] == sym:
                book = quarantine._book_of(b["slug"])
                by[book] = by.get(book, 0) + b["shares"]
        apart = set((v.get("quarantine") or {}).get("held") or ()) | set((v.get(SECTION) or {}).get("held") or ())
        return n, {b: abs(q) for b, q in by.items() if q and b is not None}, sym not in apart

    out = {}
    for sym in names:
        mine = (today or {}).get(sym) or {"order": 0, "books": {}}
        order, by, session, unread = mine["order"], dict(mine["books"]), None, None
        for day in days:
            try:
                n, some, compared = traded(day, sym)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                unread = unread or f"{day.name}: {type(e).__name__}"
                continue
            if n is None:
                unread = unread or f"{day.name}: no STARTED, and its verify says it sent"
            order += n or 0                                  # with one unread the figure is not used
            by = {b: by.get(b, 0) + some.get(b, 0) for b in sorted(set(by) | set(some))}
            if compared and (unread is None or by):      # past a session nobody can read: on, to who traded it last
                session = day.name
                break
        lost = unread is not None or (session is None and bool(days))
        out[sym] = {"session": None if lost else session, "order": None if lost else order, "books": by,
                    **({"unread": unread} if unread else {})}
    return out


def day_shares(executions: list) -> dict:
    """{symbol: signed shares} of a day's parsed executions, whoever's order they were: what IBKR's
    position includes. (A FOREIGN one leaves the day unbooked, in the verify.)"""
    out: dict = {}
    for e in executions:
        out[e["symbol"]] = out.get(e["symbol"], 0) + (e["qty"] if e["side"] == "buy" else -e["qty"])
    return out


def read_rows(rows: list, rule: Rule, fills: Callable[[], dict] = dict, extras: dict | None = None) -> tuple:
    """(positions, conflicts, recorded extras, held) from `IBKRClient.raw_positions` rows. With the
    rule off, `residues.positions_apart` and an empty `held`.

    `held` is {symbol: entry}: every name an announced payment explains (`announced` in its entry), and
    at most one that nothing does. An entry has IBKR's figure, the count it was judged against (the
    ledger's, plus the day's executions, `fills()` {symbol: signed shares}), the gap, the raw row, the
    earlier holding that explains it when the count now does not (`held_before`), the announced payment
    due in the name when the difference is another size (`announced_other`), and whether the QUARANTINE
    already holds the name. A quarantined name is compared with nothing and holds its books already, so
    its fraction is set aside without being judged; it still counts as the one name."""
    if not rule.on:
        return (*residues.positions_apart(rows, extras), {})
    from quantt.broker.ibkr import UnexpectedReply, position_rows
    from quantt.sleeves import ledger
    rows, extra = residues.less_extras(rows, extras)
    due = {s: p for s, p in rule.announced().items() if s not in extra}
    names = [_name(r) for r in rows]
    odd = [(s, r, q) for s, r in zip(names, rows) if (q := _fraction(r)) is not None]
    paid = [(s, r, q) for s, r in zip(names, rows) if s in due and names.count(s) == 1 and (q := _whole(r)) is not None]
    if not odd and not paid:
        return (*position_rows(rows), extra, {})
    quarantined, led, today = rule.quarantined(), None, {}
    if any(s not in quarantined for s, _, _ in odd + paid):
        led, today = rule.ledger(), fills()
    totals = {} if led is None else ledger.totals(led)

    def payment(s: str, q: Decimal) -> dict | None:
        gap = q - (totals.get(s, 0) + today.get(s, 0))
        return next((p for p in due.get(s, ()) if announced.matches(gap, p)), None)
    # A whole-share difference is held only when a payment explains it; any other stays in the exact
    # comparison, and is refused there or quarantined, as it always was.
    odd += [(s, r, q) for s, r, q in paid if led is not None and s not in quarantined and payment(s, q)]
    others = sorted(s for s, e in quarantined.items() if e.get("unexplained"))
    held, bad, seen = {}, {}, {}
    for sym, row, q in odd:
        why, was, came = None, None, None
        entry = {"ibkr": str(q), "row": dict(row), "quarantined": sym in quarantined}
        if names.count(sym) != 1:
            why = f"IBKR lists {sym} on {names.count(sym)} rows"
        elif not entry["quarantined"]:
            own, day = totals.get(sym, 0), today.get(sym, 0)
            came = payment(sym, q) if led is not None else None
            if came:
                entry["announced"] = announced.to_record(came)
            elif others:
                why = (f"the quarantine already holds {', '.join(others)} unexplained, and at most one name nobody "
                       "can explain is held back")
            elif led is None:
                why = "there is no ledger to judge it against"
            elif own == 0 and sym not in today and sym in ledger.held_symbols(led):
                why = "the slugs that hold it cancel out, so there is no count to judge it against"
            elif sym in today:
                why = judge(q, own + day)
            else:
                why, was = explain(q, own, lambda: rule.past(sym))
            if not came and due.get(sym):
                entry["announced_other"] = "; ".join(announced.in_words(p) for p in due[sym])
            entry.update(ledger=own, executions=day, gap=str(q - (own + day)))
        seen[sym] = f"{sym} {q:+} {mark(entry)}"
        if why:
            bad.setdefault(sym, f"position {sym} = {row.get('position')!r} is not a whole number of shares, and is "
                                f"not held back: {why}")
            continue
        if was:
            entry["held_before"] = was
        held[sym] = entry
    alone = {s: h for s, h in held.items() if "announced" not in h}
    said = list(bad.values())
    if len(alone) > 1:
        said.append(f"{len(alone)} positions are not whole shares and nothing announced explains them ("
                    + ", ".join(f"{s} {Decimal(h['ibkr']):+}" for s, h in alone.items()) + "); at most one is held back")
    if said:                    # every name judged here is in the refusal: a person has all of them to look at
        raise UnexpectedReply("; ".join(said) + ("" if len(seen) == 1 else
                              ". Every name judged: " + ", ".join(sorted(seen.values()))))
    pos, conflicts = position_rows([r for r in rows if _name(r) not in held])
    return pos, conflicts, extra, held


def whole_payments(held: dict) -> dict:
    """{symbol: the difference} for the names an announced payment explains by whole shares, which a second
    fill of the last order could also have made (`quantt.twin.guard.unaccounted`)."""
    gaps = {s: Decimal(h["gap"]) for s, h in held.items() if "announced" in h}
    return {s: int(g) for s, g in gaps.items() if g == g.to_integral_value()}


def reopen(read: dict, rule: Rule, extras: dict | None = None) -> dict:
    """A saved read (`<day>/ibkr_read.json`), whose name held back may have been RECORDED since. The
    saved file is never rewritten, so the recorded extra is taken off here, and the name is compared
    like any other. That is how a day the verify could not book is booked once a person has recorded
    the extra. Raises ResidueError when the extra does not leave whole shares, and UnexpectedReply
    when the read holds a name back and the switch is now off."""
    held = read.get("held_back") or {}
    if not held:
        return read
    extras = residues.load_stock_distributions() if extras is None else extras
    recorded = sorted(set(held) & set(extras))
    left = {s: h for s, h in held.items() if s not in extras}
    if left and not rule.on:
        from quantt.broker.ibkr import UnexpectedReply
        raise UnexpectedReply(f"the saved read holds back {', '.join(left)} at a fraction of a share, and "
                              "hold_one_name is now off")
    if not recorded:
        return read
    from quantt.broker.ibkr import position_rows
    rows, extra = residues.less_extras([held[s]["row"] for s in recorded], {s: extras[s] for s in recorded})
    pos, _ = position_rows(rows)
    return {**{k: v for k, v in read.items() if k != "held_back"}, **({"held_back": left} if left else {}),
            "positions": dict(sorted({**read["positions"], **pos}.items())),
            "stock_distributions": {**(read.get("stock_distributions") or {}), **extra}}


def _charged(sym: str, entry: dict, sleeves: dict) -> dict:
    """{book: shares it is charged, or why that cannot be worked out} for each book one of whose slugs holds
    the name, and, when nothing explains it, each that traded it last (module docstring, ARE THE BOOKS
    THAT HOLD IT HELD TOO). {} for a name in no book. A reason and no figure when the holdings cancel out,
    across the account or inside one book, or the last order cannot be read."""
    gross, own = {}, {}
    for slug, r in sorted(sleeves.items()):
        n, b = (r.get("shares") or {}).get(sym, 0), quarantine._book_of(slug)
        if n and b is not None:              # `legacy` is no book: nothing is sized on its value
            gross[b] = gross.get(b, 0) + abs(n)
            own[b] = own.get(b, 0) + n
    net, shows = entry["ledger"], abs(float(Decimal(entry["gap"])))
    # An announced name is charged what shows: its range bounds what a second fill can hide (module docstring).
    last = {"order": 0, "books": {}} if "announced" in entry else entry["last_order"]
    if last["order"] is None:
        return dict.fromkeys(sorted(set(gross) | set(last["books"])), f"the last order in {sym} cannot be read")
    if not net or not all(own.values()):
        out: dict = dict.fromkeys(sorted(gross), f"the holdings of {sym} cancel out")
    else:
        out = {b: (shows + last["order"]) * max(g / abs(net), 1.0 if own[b] * net > 0 else 0.0) for b, g in gross.items()}
    if last["order"]:                                      # all crossed inside the account: no order to fill twice
        for b, n in last["books"].items():
            if not isinstance(out.get(b), str):
                out[b] = max(out.get(b, 0.0), shows + n)
    return dict(sorted(out.items()))


def _twice(entry: dict) -> str:
    last = entry.get("last_order") or {}
    return f", its last order, {last['order']} on {last['session']}, counted as filled twice" if last.get("order") else ""


def book_errors(held: dict, sleeves: dict, closes: dict, equities: dict) -> dict:
    """{symbol: {book: entry}} for the names of `held` that the quarantine does not hold. An entry has what
    the name itself could do to the book's equity (`equity_error_usd`) and what every name held apart in
    that book could do TOGETHER (`book_error_usd`, `of_equity`); `within` and `why` are about the total,
    so they are the same for each name of one book. `within` False: hold the book.
    A close or an equity that is not a finite number above zero is never within."""
    def usable(x):
        return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x) and x > 0
    out = {s: _charged(s, h, sleeves) for s, h in held.items() if not h["quarantined"]}
    books: dict = {}
    for s, by in sorted(out.items()):
        for b, n in by.items():
            books.setdefault(b, {})[s] = n
    total = {}
    for b, names in books.items():
        eq = equities.get(b)
        gaps = ([f"no usable close for {s}" for s in names if not usable(closes.get(s))]
                + [n for n in names.values() if isinstance(n, str)]
                + ([] if usable(eq) else ["no equity in the book's plan"]))
        e = {"equity_usd": eq, "book_error_usd": None, "of_equity": None, "within": False, "names": list(names)}
        if gaps:
            e["why"] = f"how far its equity could be out is not measured ({'; '.join(gaps)})"
        else:
            usd = {s: n * closes[s] for s, n in names.items()}
            every = sum(usd.values())
            e.update(book_error_usd=round(every, 2), of_equity=round(every / eq, 6), within=every <= EQUITY_ERROR_MAX * eq,
                     why=f"its equity could be out by ${every:,.2f}, {every / eq:.3%} of ${eq:,.0f} ("
                         + ", ".join(f"{s} ${v:,.2f}" + _twice(held[s]) for s, v in usd.items()) + ")")
        total[b] = e
    return {s: {b: {"charged_shares": None if isinstance(n, str) else round(n, 4),
                    "equity_error_usd": round(n * closes[s], 2) if not isinstance(n, str) and usable(closes.get(s)) else None,
                    **total[b]} for b, n in by.items()} for s, by in out.items()}


def books_out(held: dict) -> dict:
    """{book: why} for the books `book_errors` found outside the bound, over the entries it judged."""
    return {b: e["why"] for _, h in sorted(held.items()) for b, e in sorted((h.get("books") or {}).items())
            if not e["within"]}


def in_words(sym: str, entry: dict, books: dict | None) -> str:
    """One line for a person: the mark, the figure, the gap, and which books stop (`books` None: not
    judged here, the probe reads no plan)."""
    if entry["quarantined"]:
        return f"{mark(entry)} {sym}: IBKR shows {entry['ibkr']}, a fraction, and the quarantine already holds the name"
    out, limit = [b for b, e in (books or {}).items() if not e["within"]], f"{EQUITY_ERROR_MAX:.2%}"
    held = (f"the send judges which books are held: one whose equity the names held in it could put out by more than {limit} "
            "sends nothing, and the others trade" if books is None else
            "; ".join(f"{b} is held too: {books[b]['why']}"
                      + ("" if books[b]["book_error_usd"] is None else f", over the limit of {limit}") for b in out)
            + "; no other book is held for it" if out else "no book is held")
    was = entry.get("held_before")
    before = f" (it held {was['count']:+d} on {was['session']})" if was else ""
    came = entry.get("announced")
    why = f", the payment announced: ${came['amount']} a share, payable {came['pay_date']}, on the {came['held']:+d} held " \
          f"at its ex-date {came['ex_date']} (about {came['expected']} shares)" if came else ""
    if "announced_other" in entry and not came:
        why = f", which is not the payment due in it ({entry['announced_other']})"
    return (f"{mark(entry)} {sym}: IBKR shows {entry['ibkr']}, the ledger {entry['ledger'] + entry['executions']:+d}{before}, and "
            f"nothing in {residues.RESIDUES_FILE.name} records the {Decimal(entry['gap']):+}{why}; no order goes in it; {held}; "
            + ("a person records it" if came else "a person looks at it TODAY, and records it once it is explained")
            + " (docs/RUNBOOK.md 9.7)")


def note(state, rule_on: bool, held: dict, session: str, by: str, at: Callable[[], str]) -> None:
    """The names held back, for the morning health board (status.json: names and dates only). Written by
    every send, probe and verify that read IBKR with the switch on, an empty one included, so the
    line clears the first time a run reads the name as recorded. With the switch off it is written
    only to clear what an earlier run left, so a twin that never had it on writes nothing (and does
    not read the clock: `at` is called only to write). `books_held` is None when the run judged no
    book (the probe): the send decides that, and [] would read as "no book held"."""
    old = status.read(state).get(SECTION)
    if not rule_on and old is None:
        return
    before = (old or {}).get("symbols") or {}
    status.update(state, SECTION, {"switch": "on" if rule_on else "off", "by": by, "session_date": session, "symbols": {
        s: {"since": (before.get(s) or {}).get("since") or session, "mark": mark(h),
            "books_held": sorted(b for b, e in h["books"].items() if not e["within"]) if "books" in h else None}
        for s, h in sorted(held.items())}}, at())
