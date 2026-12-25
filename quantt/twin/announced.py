"""Distributions a fund has announced and may pay in shares, and which difference each one explains.

WHY (2026-12-24). IBKR paid TY's capital gain in shares on 2026-12-22 and the twin refused every book
(E-2026-12-23-08). Several more are announced, two funds on one day and four on another. One
unexplained name is as much as the twin may hold back (`quantt/twin/hold_one.py`), so two on one day would
stop every book again, for a payment that was in print weeks before. `ops/twin/announced_distributions.json`
lists them, each from the fund's own notice; a difference that is the right size for one is explained by it,
and any number of explained names may be held apart at once.

WHAT AN ENTRY SAYS. `symbol`; `amount`, dollars a share; `ex_date` and `pay_date` as the notice gives them (a
pay date can come before the ex-date, when a fund trades with due bills until it pays); `price`, the close the
fund's issue price is judged from, `price_date`, the day of that close, `pricing_date`, the day the fund prices
the shares, and `margin`, how far from `price` the issue price may be, as a fraction of the shares expected (most
notices issue at the lower of net asset value and the market price, not under 95% of the market price); `source`,
where it was read, and `read`, when. Every key is required, and an entry without a source is refused with the
whole file, so nothing is explained by a figure nobody can check. An entry listed before its pricing date has
an older close in `price`, which must be replaced once that date is over: `old_price` names those entries, and
the morning health board shows a WATCH until it is done.

A payment whose notice gives no pricing date is NOT listed: its margin would have to be so wide that something
else could pass as it. A fraction it leaves is then the one unexplained name.

WHEN IT EXPLAINS A DIFFERENCE. All of: the pay date and the ex-date have come, and the pay date no more than
MAX_AGE_DAYS ago (a payment a person has not recorded by then is not this one any more); the name is not
recorded in residues.json already; the ledger held the name at the close before the ex-date (`held_at`: not
the count now, since a sale after the ex-date does not change the payment); the difference from the ledger's
count now has the sign of that holding; and its size is within `margin` of holding x amount / price.

WHOLE SHARES. BlackRock's notice of 2026-11-24 pays whole shares and cash for the fraction, so its payment may
leave no fraction for the strict reader to stop on: the name would be some whole shares over the ledger and
refuse at the ledger check instead. A whole-share difference in an announced name is explained too, down to the whole share
under the range (the fraction paid in cash). A fraction proves that something was paid; whole shares do not, so
the send refuses one that the last session's own order, filled a second time, could have made
(`quantt.twin.guard.unaccounted`).

A SHORT is paid the other way: more shares short, or cash and no change in the shares. How IBKR books a payment in
shares against a short is not known [U]. More shares short has the holding's sign and is explained like a long's; cash changes no position, so
there is nothing to hold; anything else (fewer shares short) is not explained.

This file proposes no figure to book. What the account holds is IBKR's own number, and a person records it
(docs/RUNBOOK.md 9.7). A difference is judged by it only with `hold_one_name` on. With the switch on or off it is also
read by the installer's check, the morning health board, and a probe that has already refused (to say which
payment a name may be)."""
from __future__ import annotations

import datetime as dt
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

from quantt.twin import config
from quantt.twin.residues import ResidueError

ANNOUNCED_FILE = config.REPO / "ops" / "twin" / "announced_distributions.json"
TEXT = ("symbol", "terms", "source")
DATES = ("ex_date", "pay_date", "pricing_date", "price_date", "read")
NUMBERS = ("amount", "price", "margin")
MARGIN_MAX = Decimal("0.35")      # hold_one.GAP_MAX: an entry may not explain more than the general rule could,
                                  # as a margin or as a part of the holding (amount x (1 + margin) / price)
MAX_AGE_DAYS = 45
NUMBER_MAX = 1_000_000            # dollars a share: a typing error above it is refused, not worked with


def load(path: Path | None = None) -> list:
    """The entries of the file, by `parse`."""
    p = Path(path or ANNOUNCED_FILE)
    try:
        text = p.read_text()
    except (OSError, ValueError) as e:
        raise ResidueError(f"{p}: {type(e).__name__}: {e}") from None
    return parse(text, p)


def parse(text: str, p) -> list:
    """The entries, dates as dates and numbers as Decimals. Raises ResidueError, naming `p` and the entry, on
    anything missing or malformed: a refusal the callers already know. Apart from `load` because the health
    board has the VM's text and no file."""
    def once(pairs: list) -> dict:
        keys = [k for k, _ in pairs]
        twice = sorted({k for k in keys if keys.count(k) > 1})
        if twice:                       # json keeps the last one silently: which was meant cannot be told
            raise ResidueError(f"{p}: {', '.join(twice)} is given twice in one entry")
        return dict(pairs)
    try:
        doc = json.loads(text, parse_float=Decimal, object_pairs_hook=once)
    except ValueError as e:
        raise ResidueError(f"{p}: {type(e).__name__}: {e}") from None
    rows = doc.get("announced") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        raise ResidueError(f"{p}: 'announced' is {rows!r}, not a list")
    out, seen = [], set()
    for i, r in enumerate(rows):
        what = f"{p}: announced distribution {i + 1} ({r.get('symbol') if isinstance(r, dict) else r!r})"
        if not isinstance(r, dict):
            raise ResidueError(f"{what} is not an object")
        for k in TEXT:
            if not isinstance(r.get(k), str) or not r[k].strip():
                raise ResidueError(f"{what} has no {k}")
        e = dict(r)
        for k in DATES:
            try:
                e[k] = dt.date.fromisoformat(r[k])
            except (KeyError, TypeError, ValueError):
                raise ResidueError(f"{what}: {k} is {r.get(k)!r}, not a date") from None
        for k in NUMBERS:
            v = r.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, Decimal)) or not 0 < v < NUMBER_MAX:
                raise ResidueError(f"{what}: {k} is {v!r}, not a number above zero and under {NUMBER_MAX:,}")
            e[k] = Decimal(v)
        if e["margin"] > MARGIN_MAX:
            raise ResidueError(f"{what}: margin {e['margin']} is above {MARGIN_MAX}")
        # A decimal point in the wrong place (12.54 for 1.254) made fifty stray shares look like the payment.
        most = e["amount"] * (1 + e["margin"]) / e["price"]
        if most > MARGIN_MAX:
            raise ResidueError(f"{what}: {e['amount']} a share at {e['price']} could add {most:.0%} to a holding, and at "
                               f"most {MARGIN_MAX:.0%} is taken as a payment: check the amount and the price")
        if (e["symbol"], e["ex_date"]) in seen:
            raise ResidueError(f"{what}: its ex-date {e['ex_date']} is listed twice")
        seen.add((e["symbol"], e["ex_date"]))
        out.append(e)
    return out


def old_price(entries: list, today: dt.date) -> list:
    """The entries whose pricing date is over and whose `price` is a close from before it. The day itself is
    not over until the next morning: its close is not known while it trades."""
    return [e for e in entries if e["pricing_date"] < today and e["price_date"] < e["pricing_date"]]


def net_count(path: Path, sym: str) -> tuple:
    """(the net shares of `sym` in a ledger file, the session it is booked to). A file that cannot be read
    raises UnexpectedReply: a holding nobody can read explains nothing."""
    from quantt.broker.ibkr import UnexpectedReply
    from quantt.sleeves import ledger
    try:
        led = json.loads(Path(path).read_text())
        if led["session"] is not None:
            dt.date.fromisoformat(led["session"])
        return ledger.totals(led).get(sym, 0), led["session"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ledger.LedgerError) as e:
        raise UnexpectedReply(f"{path} cannot be read ({type(e).__name__}), so whether {sym} was held then "
                              "is not known") from None


def booked_ledgers(state: Path, last: dt.date) -> list:
    """[(day, `<day>/ledger_before.json`)] up to `last`, oldest first: each is the ledger that stood going
    into that day's close (quantt/twin/verify.py writes it when it books the day)."""
    from quantt.twin import guard
    return [(p.name, p / "ledger_before.json") for p in sorted(Path(state).iterdir())
            if p.is_dir() and guard._DAY.fullmatch(p.name) and p.name <= last.isoformat()
            and (p / "ledger_before.json").exists()]


def held_at(state: Path, sym: str, ex: dt.date, F: dt.date) -> int:
    """The net shares the ledger had at the close before `ex`: the ledger going into the first session booked
    on or after it, or the ledger now when none is (nothing has been booked since). 0 when the twin's record
    does not reach back to it: the first ledger is the epoch's, and says nothing about the days before."""
    after = [p for d, p in booked_ledgers(state, F) if d >= ex.isoformat()]
    path = after[0] if after else Path(state) / "ledger.json"
    if not path.exists():
        return 0
    n, session = net_count(path, sym)
    return n if session is not None and session < ex.isoformat() else 0


def due(state: Path, F: dt.date, path: Path | None = None) -> Callable[[], dict]:
    """() -> {symbol: [payment]}: the announced payments that may stand in the account on F, each on a
    holding the twin had. A payment is the entry's figures with `held` and `expected` (signed shares)."""
    def read() -> dict:
        out: dict = {}
        for e in load(path):
            if not (e["ex_date"] <= F and e["pay_date"] <= F <= e["pay_date"] + dt.timedelta(days=MAX_AGE_DAYS)):
                continue
            held = held_at(state, e["symbol"], e["ex_date"], F)
            if held:
                out.setdefault(e["symbol"], []).append({**e, "held": held, "expected": held * e["amount"] / e["price"]})
        return out
    return read


def matches(extra: Decimal, p: dict) -> bool:
    """Whether `extra`, IBKR's figure less the ledger's, is the payment `p` (module docstring)."""
    want = p["expected"]
    if not extra or (extra > 0) != (want > 0):
        return False
    low, high = abs(want) * (1 - p["margin"]), abs(want) * (1 + p["margin"])
    if extra == extra.to_integral_value():
        low = Decimal(math.floor(low))
    return low <= abs(extra) <= high


def in_words(p: dict) -> str:
    return (f"${p['amount']} a share, ex {p['ex_date']}, payable {p['pay_date']}, on the {p['held']:+d} held at the "
            f"close before: about {p['expected']:+.4f} shares at {p['price']}")


def to_record(p: dict) -> dict:
    return {"amount": str(p["amount"]), "ex_date": p["ex_date"].isoformat(), "pay_date": p["pay_date"].isoformat(),
            "price": str(p["price"]), "margin": str(p["margin"]), "held": p["held"],
            "expected": f"{p['expected']:.4f}", "source": p["source"]}
