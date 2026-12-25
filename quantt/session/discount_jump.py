"""The bad-price guard: refuse the book while a fund's discount stands where no real day could put it.

WHY (2026-12-25). One wrong price, or one wrong NAV, moves the whole book, and nothing stopped it
on its first evening. fetch_daily's spike guard (exit 6) needs the bar AFTER the bad one, because a
spike is a jump that reverts; its basis guard (exit 7) compares a fetched value with the one already
stored for the same date, and a new date has none; neither reads a NAV spike; and the core's fetch
runs neither. The vendor has served both kinds of bad value for funds these books hold.

THE RULE. The discount is close / NAV - 1. Each fund's history of sessions holding both values is
walked, oldest first. A step of more than `limit` OPENS a jump, and the pair before it is kept as
the last good one; the jump closes on the first later session whose discount is back within HALF the
limit of that pair (review 2, finding 3: with one limit for both, an error just past it closed itself
on the next ordinary move, and was traded). A jump open on the as-of date refuses the decide, naming
the fund and the values. The discount and not the price, so that:
  * a wrong close and a wrong NAV are both caught;
  * a real split, or a payout of any size, that moves the close and the NAV alike passes;
  * a split only one of the two has moved to is refused for as long as that is so.

WHY THE LAST GOOD PAIR (independent review 1, finding 1). The first version compared the as-of with
the session before it: a bad value that stayed was refused once, became its own reference, and was
traded the next evening. WHY THE WHOLE HISTORY and not the z-score's year: a window that starts on a
bad row takes it for the good one and refuses a healthy fund that day, a year after the fault.

A CLOSE WITHOUT AN AS-OF NAV (finding 2) is judged against the fund's last earlier NAV. The
missing-NAV hold keeps such a fund's shares, but its close still values the book's equity, and so
sizes every other target. A NAV that is zero, negative or infinite is no NAV. An as-of close that is
not a positive number refuses, for the same reason.

THE WHOLE BOOK, NOT THE FUND. The funds are ranked against each other, so one wrong discount moves
every target; and a fund frozen at its shares would still be valued at the wrong close. A later slot
fetches again and tries again.

RECORDED, NOT REFUSED: a step over the limit in the LOOKBACK_SESSIONS before the as-of, and the step
back on the as-of itself. A bad row left in the panel stays in the z-score's one-year mean and
deviation, and for the core nothing else reports it.

HOW A REFUSAL ENDS. (a) The value is corrected: the next slot passes. (b) A split only one of the
close and the NAV has moved to: NEVER accept it, because the discount it leaves is wrong and would
be traded. Wait for the other to move, or make a ruled repair of the panel's rows (on C4, a
`to_nav_basis` entry in the live fetch's split rulings, then `data_books repair-basis`; the core has
no such tool yet). The guard then passes by itself. (c) The jump is real: only when the close AND
the NAV are each confirmed by a second source, on one share basis, an entry in the book json's
`data.discount_jump_accepted`, {fund: {"date", "close", "nav", "ruled_by", "why"}}. It takes the
fund's pair of that date as good only while the panel still holds those two values, so it never
passes another value, a missing NAV or a close that is no price. It forgives one jump and nothing
later, and reaches prod only as a release. DELETING it reopens the jump: the history is walked
afresh at every decide, so an entry stays for as long as the fund is in the universe.

A BAD FIRST ROW. A fund's first pair has nothing before it to be judged by. If it is the wrong one,
every later value reads as a jump and the book is refused until the row is repaired. So run
`python3 -m quantt.session.discount_jump --book <book>` (read-only) on a machine's own panels
before the key is armed there.

WHAT IT DOES NOT DO. A fund with no close dated as-of is `not_judged`: gate 5 refuses that. A bad
value inside the limit passes. Nothing here repairs a panel.

Pure but for `read_pairs`. Off unless the book json sets `data.discount_jump_max` (run.py).
"""
from __future__ import annotations

import datetime as dt
import math

LOOKBACK_SESSIONS = 4          # sessions before the as-of whose jumps are flagged (module docstring)
CLOSE_AT = 0.5                 # a jump closes within this share of the limit (THE RULE)
ACCEPTED_KEYS = {"date", "close", "nav", "ruled_by", "why"}
ACCEPT_TOL = 0.005             # closes and NAVs are quoted to the cent: half of one is rounding


def limit_ok(v) -> bool:
    """A fraction of NAV strictly between 0 and 1 (0.30 is 30 points of discount), never a bool.
    30 meant as points raises: it would switch the guard off in silence."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v < 1


def flag_from(asof: dt.date) -> dt.date:
    """The date LOOKBACK_SESSIONS sessions before `asof`, by the NYSE calendar."""
    from ops.schedule.nyse_calendar import previous_trading_day
    for _ in range(LOOKBACK_SESSIONS):
        asof = previous_trading_day(asof)
    return asof


def accepted_pairs(block) -> dict:
    """{fund: (date, close, NAV)} from the book json's `data.discount_jump_accepted`; anything
    malformed raises, a close or a NAV that is not a positive number included."""
    if not isinstance(block, dict) or not block:
        raise ValueError(f"must map a fund to {sorted(ACCEPTED_KEYS)}, got {block!r}")
    out = {}
    for fund, r in block.items():
        if not isinstance(r, dict) or set(r) != ACCEPTED_KEYS or not all(
                isinstance(r[k], str) and r[k].strip() for k in ("date", "ruled_by", "why")) or not all(
                isinstance(r[k], (int, float)) and not isinstance(r[k], bool) and _good(r[k])
                for k in ("close", "nav")):
            raise ValueError(f"{fund}: a ruling needs exactly {sorted(ACCEPTED_KEYS)}: a positive "
                             f"close and NAV, and text for the rest; got {r!r}")
        out[fund] = (dt.date.fromisoformat(r["date"]), float(r["close"]), float(r["nav"]))
    return out


def _good(v: float) -> bool:
    return math.isfinite(v) and v > 0


def read_pairs(px_path, nav_path, asof: dt.date, universe) -> dict:
    """{fund: [(date, close, NAV), ...]} oldest first: every date on or before `asof` with a
    positive close and NAV, then, when the as-of has a close and no such NAV, (asof, close, None).
    An as-of close that is not positive is kept as it is, for `check` to refuse.

    NO LOOKAHEAD: rows after `asof` are dropped before anything is read, and the last date is
    asserted. A duplicate (date, ticker) row raises, as in `run.last_closes`."""
    import pandas as pd
    got = []
    for path, col in ((px_path, "close"), (nav_path, "nav")):
        d = pd.read_parquet(path, columns=["date", "ticker", col])
        d = d[d["ticker"].isin(list(universe))].copy()
        d["date"] = pd.to_datetime(d["date"]).dt.normalize()
        d = d[(d["date"] <= pd.Timestamp(asof)) & d[col].notna()]
        dup = d[d.duplicated(["date", "ticker"], keep=False)]
        if len(dup):
            raise ValueError(f"{path}: duplicate (date, ticker) rows, e.g. "
                             f"{dup.head(3).to_dict('records')}")
        got.append(d)
    m = got[0].merge(got[1], on=["date", "ticker"], how="left").sort_values("date")
    out = {s: [] for s in universe}
    for t, day, c, n in zip(m["ticker"], m["date"], m["close"], m["nav"]):
        day, c, n = day.date(), float(c), float(n)
        if day == asof or (_good(c) and _good(n)):
            out[t].append((day, c, n if _good(n) else None))
    assert all(r[-1][0] <= asof for r in out.values() if r), f"lookahead: a pair past {asof}"
    return out


def _step(before: tuple, after: tuple) -> dict:
    """The move from one pair to another. An as-of without a NAV is judged on `before`'s;
    `move` is None when the as-of close is not a positive number."""
    nav = before[2] if after[2] is None else after[2]
    return {"date": after[0], "from": before[0], "close": [before[1], after[1]],
            "nav": [before[2], after[2]],
            "move": after[1] / nav - before[1] / before[2] if _good(after[1]) else None}


def _over(j: dict, limit: float) -> bool:
    return j["move"] is None or abs(j["move"]) > limit


def _say(s: str, j: dict) -> str:
    if j["move"] is None:
        return f"{s}: the close dated {j['date']}, {j['close'][1]:g}, is not a positive number"
    nav = "none, judged on the earlier one" if j["nav"][1] is None else f"{j['nav'][1]:.4g}"
    since = f", standing since {j['since']}" if j.get("since", j["date"]) != j["date"] else ""
    return (f"{s}: discount moved {100 * j['move']:+.1f} points from {j['from']} to {j['date']}{since} "
            f"(close {j['close'][0]:.4g} to {j['close'][1]:.4g}, NAV {j['nav'][0]:.4g} to {nav})")


def _ruled(pair: tuple, ruling: tuple | None) -> bool:
    """`pair` is the ruled one: its date, and both its values to the cent."""
    return (ruling is not None and pair[0] == ruling[0] and pair[2] is not None
            and abs(pair[1] - ruling[1]) <= ACCEPT_TOL and abs(pair[2] - ruling[2]) <= ACCEPT_TOL)


def _walk(rows: list, limit: float, ruling: tuple | None) -> tuple:
    """(the jump open after the last row or None, every step over the limit)."""
    good = since = None                      # the last pair before the open jump; its first date
    steps = []
    for a, b in zip(rows, rows[1:]):
        if _ruled(b, ruling):
            good = since = None              # ruled real: this pair is the good one from here on
            continue
        j = _step(a, b)
        if _over(j, limit):
            steps.append(j)
        if _over(_step(good, b), CLOSE_AT * limit) if good else _over(j, limit):
            good, since = good or a, since or b[0]
        else:
            good = since = None
    return ({**_step(good, rows[-1]), "since": since} if good else None), steps


def check(pairs: dict, asof: dt.date, limit: float, flag_from: dt.date, accepted=None) -> dict:
    """The record: `jumps` open on the as-of date (these refuse), `flags`, the steps from
    `flag_from` on that do not, `judged_on_older_nav`, the funds `not_judged`, the largest as-of
    move, and `why`, the refusal's text or None. `flag_from` is the calendar date
    LOOKBACK_SESSIONS sessions back; `accepted` is `accepted_pairs`' {fund: (date, close, NAV)}, and
    the record says of each whether the panel still holds it (`matched`)."""
    if not limit_ok(limit):
        raise ValueError(f"discount_jump.check: limit {limit!r} must be a fraction in (0, 1)")
    if not flag_from < asof:
        raise ValueError(f"discount_jump.check: flag_from {flag_from} is not before {asof}")
    accepted = accepted or {}
    stray = sorted(set(accepted) - set(pairs))
    if stray:
        raise ValueError(f"data.discount_jump_accepted names {stray}, not in the universe")
    jumps, flags, older, not_judged, largest = {}, {}, [], [], None
    for s in sorted(pairs):
        rows = pairs[s]
        if not rows or rows[-1][0] != asof or (len(rows) < 2 and _good(rows[-1][1])):
            not_judged.append(s)
            continue
        if len(rows) < 2:                    # no earlier pair, and a close that is no price
            jumps[s] = {"date": asof, "from": None, "close": [None, rows[0][1]],
                        "nav": [None, rows[0][2]], "move": None, "since": asof}
            continue
        if rows[-1][2] is None:
            older.append(s)
        now, steps = _walk(rows, limit, accepted.get(s))
        if now is not None:
            jumps[s] = now
        mine = [j for j in steps if j["date"] >= flag_from and not (now and j["date"] == asof)]
        if mine:
            flags[s] = mine
        last = _step(rows[-2], rows[-1])["move"]
        if last is not None and (largest is None or abs(last) > abs(largest[1])):
            largest = [s, last]
    why = None
    if jumps:
        why = (f"bad-price guard (data.discount_jump_max={limit:g}): "
               + "; ".join(_say(s, j) for s, j in jumps.items())
               + "; a close or a NAV is wrong, or only one of them is on a new share basis. The "
                 "whole book is refused until the discount is back near its last good value; "
                 "how a refusal ends: quantt/session/discount_jump.py")
    return {"asof": asof, "limit": limit, "action": "refused" if jumps else "none", "why": why,
            "jumps": jumps, "flags": flags, "judged_on_older_nav": older,
            "not_judged": not_judged, "largest": largest,
            "accepted": {s: {"date": r[0], "close": r[1], "nav": r[2],
                             "matched": any(_ruled(p, r) for p in pairs[s])}
                         for s, r in sorted(accepted.items())}}


def lines(r: dict) -> list[str]:
    """What the session prints."""
    big = "no fund judged" if r["largest"] is None else (
        f"largest move {100 * r['largest'][1]:+.1f} points ({r['largest'][0]})")
    out = [f"  DISCOUNT JUMP as-of {r['asof']}: {r['why'] or big}"]
    if r["judged_on_older_nav"]:
        out.append(f"  DISCOUNT JUMP: no NAV dated as-of, close judged on the last earlier one: "
                   f"{r['judged_on_older_nav']}")
    if r["not_judged"]:
        out.append(f"  DISCOUNT JUMP: not judged, no close dated as-of or no earlier pair: "
                   f"{r['not_judged']}")
    for s, a in r["accepted"].items():
        out.append(f"  DISCOUNT JUMP: {s} {a['date']} ruled real at close {a['close']:g}, NAV "
                   f"{a['nav']:g} (data.discount_jump_accepted)"
                   + ("" if a["matched"] else ": NOT APPLIED, the panel does not hold those values"))
    out += [f"  DISCOUNT JUMP FLAG (not refused; the row still bends the z-score): {_say(s, j)}"
            for s, js in r["flags"].items() for j in js]
    return out


def main(argv=None) -> int:
    """Read-only: the guard's verdict on a panel, and every jump in its history. No key, no
    network, nothing written. Exit 0 when it would decide, 1 when it would refuse."""
    import argparse
    from pathlib import Path

    import pandas as pd

    from quantt.session import run as rn
    ap = argparse.ArgumentParser(prog="python3 -m quantt.session.discount_jump", description=main.__doc__)
    ap.add_argument("--book", required=True, choices=sorted(rn.BOOKS))
    ap.add_argument("--panel", type=Path, help="a folder holding cef_prices.parquet and cef_nav.parquet "
                                               "(default: the book's own)")
    ap.add_argument("--asof", type=dt.date.fromisoformat, help="YYYY-MM-DD (default: the panel's last close)")
    a = ap.parse_args(argv)
    book = rn.BOOKS[a.book]
    spec = rn.load_spec(book.spec_path)
    limit = rn.discount_jump_max_for(book)
    if limit is None:
        raise SystemExit(f"{book.book_path} does not set data.discount_jump_max: the guard is off")
    uni = rn.spec_params(spec)["universe"]
    panel = rn.spec_panel(spec) if a.panel is None else rn.Panel(a.panel / "cef_prices.parquet",
                                                                 a.panel / "cef_nav.parquet")
    rn.require_panel(panel, uni, [f"book {a.book}"])
    asof = a.asof
    if asof is None:
        p = pd.read_parquet(panel.prices, columns=["date", "ticker", "close"])
        asof = pd.to_datetime(p.loc[p["ticker"].isin(uni) & p["close"].notna(), "date"]).max().date()
    pairs = read_pairs(panel.prices, panel.nav, asof, uni)
    accepted = rn.discount_jump_accepted_for(book) or {}
    r = check(pairs, asof, limit, flag_from(asof), accepted)
    first = {s: v[0][0] for s, v in pairs.items() if v}
    print(f"{a.book}: {len(uni)} funds, limit {limit:g}, {panel.prices.parent}, history from "
          f"{min(first.values())} (each fund's first pair between then and {max(first.values())})")
    print("\n".join(lines(r)))
    for s in sorted(pairs):
        for j in _walk(pairs[s], limit, accepted.get(s))[1]:
            print(f"  in the history: {_say(s, j)}")
    print("WOULD REFUSE" if r["jumps"] else "would decide")
    return 1 if r["jumps"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
