"""The day's order list and what explains it, as one small record a checker elsewhere can judge.

WHY (2026-12-29): `order-approver` had to log in to this machine to measure a session, so a session needed the
laptop that holds the login. This writes the same facts down once, for a checker that cannot log in. It reads the
record the last dry send left and the twin's own state; it talks to no broker and changes nothing.

ONLY WHAT IS LISTED HERE GOES IN. Every value is a whole number, a price, a date, a hash, a ticker or a word from a
fixed set. Free text (a refusal's detail, a book's `why`) is left out, for two reasons: it could hold an account
id, and whoever reads the packet is a language model, so a sentence from outside could pass for an instruction.
Anything that does not fit its form raises; nothing is repaired or left out in silence.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
from pathlib import Path

from quantt.session import records as rec
from quantt.session import switch
from quantt.sleeves import ledger
from quantt.twin import guard, killed_send, quarantine
from quantt.twin.books import BOOK_NAMES, EVENTS_PREFIX, LEGACY, TwinRefused, book_states, books_clone, read_books, slug_book
from quantt.twin.combine import ORDER_TYPE, TIF, TwinOrder, order_ref, plan_sha
from quantt.twin.hold_one import SECTION as HOLD_ONE
from quantt.twin.hold_one import mark

VERSION = 1
SESSIONS = 10                                   # the approver compares with the last ten (its check 6)
SYMBOL = re.compile(r"[A-Z][A-Z0-9.]{0,9}")                                 # as the client's own
SLUG = re.compile(re.escape(EVENTS_PREFIX) + r"[a-z][a-z0-9_]{0,63}|cef|c4|" + LEGACY)
GATE = re.compile(r"[a-z][a-z_]{0,39}")
SHA = re.compile(r"[0-9a-f]{64}")
ACTIONS = ("decided", "hold", "flatten")
STATUS = ("decided", "hold")
# Where a price comes from: today's close in the book's own plan; an older close that plan carries for a name with none
# today; or, for a name held back that the plan has no close for, the close the dry send read to judge it (run.py).
PLAN, EARLIER, DRY_SEND = "plan", "plan_earlier", "dry_send"


def _fit(form, value, what: str) -> str:
    if not isinstance(value, str) or not form.fullmatch(value):
        raise TwinRefused(f"packet: {what} is not in its form")       # the value is not shown: it is unknown text
    return value


def _whole(v, what: str) -> int:
    if type(v) is not int:
        raise TwinRefused(f"packet: {what} is not a whole number")
    return v


def _number(v, what: str) -> float:
    if type(v) not in (int, float) or not math.isfinite(v):
        raise TwinRefused(f"packet: {what} is not a number")
    return float(v)


def _price(v, what: str) -> float:
    if _number(v, what) <= 0:
        raise TwinRefused(f"packet: {what} is not above zero")
    return float(v)


def dry_record(state: Path, sha: str) -> dict:
    """The newest dry send's record. It must be the one that printed `sha`: an older record with the same list could
    carry another hour's halts."""
    runs = sorted(p for p in (state / "runs").glob("*-dry.json"))
    if not runs:
        raise TwinRefused(f"no dry send's record under {state / 'runs'}")
    r = json.loads(runs[-1].read_text())
    if r.get("plan_sha") != sha:
        raise TwinRefused("the newest dry send made another list than the one asked about")
    return r


def only_payments(v: dict) -> list:
    """The names a booked session held back for a payment in shares a fund had announced, when they are ALL that kept
    it from agreeing with IBKR; [] otherwise.

    WHY (the team lead's terminal, 2026-12-30). A verify that holds a name back is a FAIL until a person records it
    (hold_one.py), although every other name was compared to the share and booked. RVT and RMT paid in shares on
    2026-12-30, so the check would have refused every list after the next session. Counted, not searched: each failure
    has to be the line of one held name, so a stopped send, a quarantined name or a fraction nobody can explain beside
    them leaves this empty. So does a book the payment puts out by more than the hold rule's bound, or anything missing.
    The quarantine is read on its own as well: a name a corporate action explains goes into it as a note and not a
    failure, and it is still a difference that is no payment (review, 2026-12-30)."""
    held = (v.get(HOLD_ONE) or {}).get("held") or {}
    want = sorted(f"HELD BACK {mark(h)} {s}" for s, h in held.items())
    small = lambda h: isinstance(h.get("books"), dict) and all(b.get("within") is True for b in h["books"].values())  # noqa: E731
    if v.get("ledger_applied") is not True or (v.get("quarantine") or {}).get("held") != [] or not want or sorted(str(f).split(":")[0] for f in v.get("fails") or []) != want \
            or not all(mark(h) == "ANNOUNCED" and h.get("quarantined") is False and small(h) for h in held.values()):
        return []
    return [_fit(SYMBOL, s, "a name held back") for s in sorted(held)]


def past_sessions(state: Path, before: dt.date) -> list:
    """The last SESSIONS sent sessions, oldest first: orders and dollars from each send's own record, and whether the
    session was booked against the broker's fills. A sent session with no send record raises, until a person has recorded
    what reached IBKR (killed_send.py); its list then comes from STARTED, and it still reads as not agreed."""
    days = [d for d in sorted(state.iterdir()) if d.is_dir() and guard._DAY.fullmatch(d.name)
            and d.name < before.isoformat() and (d / "STARTED").exists()][-SESSIONS:]
    out = []
    for d in days:
        p, v = d / "send.json", d / "verify.json"
        if not p.exists() and not (d / killed_send.FILE).exists():
            raise TwinRefused(f"packet: {d.name} was sent and has no send.json (docs/RUNBOOK.md 9.12, a send that was killed)")
        sent = json.loads((p if p.exists() else d / "STARTED").read_text())
        orders = sent["orders"]
        booked = json.loads(v.read_text()) if v.exists() else {}
        out.append({"session": d.name, "plan_sha": _fit(SHA, sent["plan_sha"], "a past plan_sha"), "orders": len(orders),
                    "usd": round(sum(_whole(o["qty"], "a past order") * _price(o["est_price"], "a past price")
                                     for o in orders)),
                    "booked": booked.get("ledger_applied") is True, "agreed": booked.get("ok") is True,
                    "only_payments": only_payments(booked), "no_send_record": not p.exists()})
    return out


def stands_down(name: str, clone: Path, state: Path, session: dt.date, decided: bool) -> bool:
    """Whether book `name`'s own send refuses at Alpaca today because the book trades at IBKR. An armed book has
    DRY_RUN=0 on its own units, which is also what lets the twin trade it, so DRY_RUN alone would read as a second
    sender every day (review of 64b74df5). Two proofs: the setting its send reads, in the clone it runs from, and,
    for a decided book, the mark that its decide put in today's plan."""
    path = Path(clone) / switch.BOOK_FILES[name].relative_to(switch.REPO)
    if not switch.active(switch.setting_for(name, path), session):
        return False
    if not decided:
        return True
    b = json.loads((Path(state) / session.isoformat() / "plan.json").read_text()).get(switch.KEY)
    return isinstance(b, dict) and (b.get("name"), b.get("session_date")) == (switch.IBKR, session.isoformat())


def _books(r: dict, states: dict, clone: Path, session: dt.date, asof: dt.date) -> dict:
    """Each book as the dry send judged it. A decided one adds the equity and the closes of its own plan, for the
    checker's look at the limits; the plan on disk must still be the one the dry send read.

    A PRICE FOR EVERY NAME THE BOOK ENDS AT, not only for those its plan wants. The twin keeps a name at its holding
    after the plan asked for none of it: a recorded payment in shares, a name held back, an exit under the minimum
    order. Prices of the wanted names alone left those without one, and the check, which counts them in the limits,
    would have refused every list (the team lead's terminal, 2027-01-02: TY and STK in the events book). Each price
    says where it comes from (PLAN, EARLIER, DRY_SEND). A name with no close in any of them stays without a price here,
    and the check still refuses on it."""
    if set(r["books"]) != set(BOOK_NAMES):
        raise TwinRefused("packet: the books are not this twin's")
    now, out, kept, apart = read_books(states, session, asof), {}, {}, (r.get(HOLD_ONE) or {}).get("held") or {}
    for s in r["slugs"]:
        if s["slug"] != LEGACY:
            kept.setdefault(slug_book(s["slug"]), set()).update(y for y, q in s["targets"].items() if q)
    for n, b in sorted(r["books"].items()):
        if b["status"] not in STATUS:
            raise TwinRefused(f"packet: the status of {n} is not one a book has")
        out[n] = {"status": b["status"],
                  "stands_down": stands_down(n, clone, states[n], session, b["status"] == "decided")}
        if b["status"] == "decided":
            if now[n].status != "decided" or now[n].plan_sha != b["plan_sha"]:
                raise TwinRefused(f"packet: the plan of {n} changed after the dry send")
            prices, sources = {}, {}
            today = json.loads((Path(states[n]) / session.isoformat() / "plan.json").read_text()).get("closes") or {}
            for s in sorted({s for s, q in now[n].book_targets.items() if q} | kept.get(n, set())):
                if s in now[n].closes:
                    p, src = now[n].closes[s], PLAN if s in today else EARLIER
                elif (apart.get(s) or {}).get("close") is not None:
                    p, src = apart[s]["close"], DRY_SEND
                else:
                    continue
                prices[_fit(SYMBOL, s, "a priced ticker")], sources[s] = _price(p, s), src
            out[n].update(plan_sha=_fit(SHA, b["plan_sha"], "a book's plan_sha"), equity=_price(now[n].equity, f"the equity of {n}"),
                          prices=prices, sources=sources)
    return out


def announced_of(r: dict, q: dict) -> list:
    """The names set aside for a payment in shares a fund announced (hold_one.py), and that the quarantine does not hold
    too. Without this an unexplained difference looked the same to the check as an announced payment, and passed (the
    team lead's terminal, 2027-01-02)."""
    held = (r.get(HOLD_ONE) or {}).get("held") or {}
    return [_fit(SYMBOL, s, "an announced name") for s, h in sorted(held.items())
            if s not in q and h.get("quarantined") is False and mark(h) == "ANNOUNCED"]


def build(state: Path, states: dict, clone: Path, sha: str) -> dict:
    r = dry_record(state, _fit(SHA, sha, "the plan_sha asked about"))
    session, asof = (dt.date.fromisoformat(str(r[k])) for k in ("session_date", "asof"))
    orders = []
    for o in r["orders"]:
        sym, leg = _fit(SYMBOL, o["symbol"], "a ticker"), _whole(o["leg"], "a leg")
        if o["side"] not in ("buy", "sell") or o["order_ref"] != order_ref(session, sym, leg):
            raise TwinRefused(f"packet: the order in {sym} is not in its form")
        orders.append(TwinOrder(sym, o["side"], _whole(o["qty"], sym), o["order_ref"], _whole(o["current"], sym),
                                _whole(o["target"], sym), _price(o["est_price"], sym), leg))
    if plan_sha(orders) != sha:
        raise TwinRefused("packet: the orders do not hash to the list's own plan_sha")
    held: dict = {}
    from quantt.twin.run import read_ledger
    by_slug = ledger.shares_of(read_ledger(state)[0])
    for shares in by_slug.values():
        for sym, q in shares.items():
            held[_fit(SYMBOL, sym, "a held ticker")] = held.get(sym, 0) + _whole(q, sym)
    slugs, q = {}, quarantine.load(state)
    for s in r["slugs"]:
        if s["action"] not in ACTIONS:
            raise TwinRefused("packet: a strategy's action is not one this twin has")
        slugs[_fit(SLUG, s["slug"], "a strategy's name")] = {
            "action": s["action"], "targets": {_fit(SYMBOL, y, "a target's ticker"): _whole(q, y)
                                               for y, q in sorted(s["targets"].items())},
            "held": {y: q for y, q in sorted(by_slug.get(s["slug"], {}).items()) if q}}
    if len(slugs) != len(r["slugs"]):
        raise TwinRefused("packet: a strategy is there twice")
    return {
        "v": VERSION, "session": str(session), "asof": str(asof),
        "clock": dt.datetime.fromisoformat(str(r["clock"])).isoformat(timespec="seconds"), "plan_sha": sha,
        "order_type": ORDER_TYPE, "tif": TIF,
        "columns": ["symbol", "side", "qty", "holding_before", "holding_after", "price", "leg"],
        "orders": [[o.symbol, o.side, o.qty, o.current, o.target, o.est_price, o.leg] for o in orders],
        "holdings": {s: q for s, q in sorted(held.items()) if q}, "strategies": slugs,
        "books": _books(r, states, clone, session, asof),
        "set_aside": [_fit(SYMBOL, s, "a name set aside") for s in sorted({*q, *((r.get(HOLD_ONE) or {}).get("held") or {})})],
        "announced": announced_of(r, q),
        "would_refuse": sorted({_fit(GATE, x["gate"], "a gate") for x in r["refusals"]}),
        "need_usd": round(_number(r["buying_power"]["need_usd"], "the buying power needed")), "past": past_sessions(state, session)}


def show(env, *, sha: str, out) -> int:
    """`packet --sha <plan_sha>`: one line, `packet {...}`."""
    got = build(rec.state_dir_from_env(env), book_states(env), books_clone(env), sha)
    print("packet " + json.dumps(got, separators=(",", ":"), sort_keys=True), file=out)
    return 0
