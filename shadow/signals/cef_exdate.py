"""The ex-date cycle in closed-end funds: two shadow books from one card.

THE IDEA (results/ideas/2026-11-10_cef_exdate_drift.md). Income investors buy a fund to
collect its distribution and sell once they have it: across every closed-end fund on CRSP,
2000-2025, a fund rose about 22bp against other funds over the three sessions before its
ex-date and fell about 30bp over the three after. Gross; each event is small.

THE TWO BOOKS
  `after`        the pre-specified one: SHORT a fund over the three sessions after its
                 ex-date X (earning X+1, X+2, X+3), LONG every other eligible fund equally.
  `before_after` found after looking at the event profile, so not pre-specified: LONG a
                 fund over X-3, X-2, X-1 and SHORT it over X+1, X+2, X+3; nothing else held.
Both are half long and half short: unit gross, dollar neutral. A day with no fund on one
side is flat, never one-sided.

WHICH EX-DATES A DECISION AT D USES. The engine fills a decision at the next close and the
book then earns the session after that: a weight decided at D earns session D+2. So
  short (post-ex) funds are those with X in {D-1, D, D+1}    (D+2 is X+3, X+2 or X+1)
  long  (pre-ex)  funds are those with X in {D+3, D+4, D+5}  (D+2 is X-1, X-2 or X-3)
counted in trading sessions. Two of those need a FUTURE ex-date, which is why the ex-date
panel is point-in-time by `first_seen` (shadow/fetch/exdates.py): the engine has already
removed every row this desk had not seen by D, so a late declaration is simply a missed
event, not a lookahead.

ELIGIBLE at D: last close of $2 or more and a 21-session average dollar volume of $500,000
or more, from the price panel through D; and the fund must have a close ON D (a fund that
did not print today is not traded tomorrow on yesterday's price). The same filter as the
Explore test.

THE CAPPED BOOKS, `after_capped` and `before_after_capped` (team lead 2026-12-02, CIO review:
"cap the names; shadow-test the capped rule first; the live sleeves switch in next week's
release"). WHY. `_book` gives each side 0.5 / (names on that side) with no ceiling, so on a
day with one fund to short that fund is HALF the book. In a 91-fund universe that is not
rare: the three-session window often holds one or two ex-dates. The audit of 2026-12-02 found
two such days, 2026-11-20 and 2026-11-27, that together cost more than the cef_exdate_after
shadow book's whole loss since 2026-11-11 (-0.68% and -1.49% of its $1M) [S: the audit]; on
2026-11-27 the lone short, HGLB (X+3 of its 2026-11-23 ex-date), closed up 4.45% [S: Yahoo
close, the audit's fetch]. A single name's move is not the ex-date effect the books
exist to measure; it is noise the uncapped book takes at full size.
  THE RULE. Each name gets min(0.5 / n_side, MAX_NAME_WEIGHT); the side whose sum is then
larger is scaled down to the smaller one's sum, so the book stays dollar neutral and its gross
is at most 1. On a one-short day the book is therefore cap short and cap long, 2 x cap gross,
not half a book in one fund: the cap trades size for diversification, on purpose. A side with
no name is still flat. The cap value was checked on CRSP before choosing (private research,
team lead 2026-11-24); 0.10 is also the special-dividend books' size per name.
  WHY NEW FUNCTIONS AND NOT A CHANGE TO `after`. The live events book trades the decisions of
the four uncapped shadow books (ops/sleeves/events_sleeves.json names their slugs), so `_book`,
`after` and `before_after` must give byte-identical weights until that release; a test pins
them. The capped books are their own slugs, `compare_to` the uncapped one, so the private
scoreboard shows the two rules side by side on the same panels.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd

from ops.schedule.nyse_calendar import next_trading_day, previous_trading_day

MIN_PRICE, MIN_ADV, ADV_WINDOW, MIN_ADV_DAYS = 2.0, 500_000.0, 21, 10
PX, EX = "px", "exdates"
# The capped books' ceiling on one name, as a fraction of the book (see THE CAPPED BOOKS above).
# Read only by `_capped_book`; the uncapped `_book` never sees it.
MAX_NAME_WEIGHT = 0.10
LONG_ETF = "PCEF"            # Invesco CEF Income Composite ETF: the long leg of `after_capped_pcef` only


def _sessions_after(d: dt.date, n: int) -> dt.date:
    for _ in range(n):
        d = next_trading_day(d)
    return d


def post_dates(asof: dt.date) -> set:
    return {previous_trading_day(asof), asof, next_trading_day(asof)}


def pre_dates(asof: dt.date) -> set:
    return {_sessions_after(asof, k) for k in (3, 4, 5)}


def eligible(px: pd.DataFrame, asof: dt.date) -> list:
    """Symbols that printed on `asof` and pass the price and liquidity floor on data through it."""
    px = px.copy()
    px["date"] = pd.to_datetime(px["date"]).dt.date
    if px.empty or px["date"].max() != asof:
        return []
    px = px.sort_values("date")
    out = []
    for sym, g in px.groupby("symbol"):
        if g["date"].iloc[-1] != asof:
            continue
        tail = g.tail(ADV_WINDOW)
        dv = (tail["close"] * tail["volume"]).dropna()
        if len(dv) >= MIN_ADV_DAYS and tail["close"].iloc[-1] >= MIN_PRICE and dv.mean() >= MIN_ADV:
            out.append(sym)
    return sorted(out)


def _funds_with_ex_on(ex: pd.DataFrame, dates: set) -> set:
    if ex.empty:
        return set()
    d = pd.to_datetime(ex["ex_date"]).dt.date
    return set(ex.loc[d.isin(dates), "symbol"])


def _book(longs: set, shorts: set) -> pd.Series:
    longs, shorts = sorted(longs), sorted(shorts)
    if not longs or not shorts:
        return pd.Series(dtype=float)                      # never one-sided
    w = {s: 0.5 / len(longs) for s in longs}
    w.update({s: -0.5 / len(shorts) for s in shorts})
    return pd.Series(w)


def after(asof: dt.date, panels: dict) -> pd.Series:
    """Short the funds in their three sessions after an ex-date; long every other eligible fund."""
    el = set(eligible(panels[PX], asof))
    shorts = _funds_with_ex_on(panels[EX], post_dates(asof)) & el
    return _book(el - shorts, shorts)


def before_after(asof: dt.date, panels: dict) -> pd.Series:
    """Long the funds three sessions before an ex-date, short those three sessions after one."""
    el = set(eligible(panels[PX], asof))
    shorts = _funds_with_ex_on(panels[EX], post_dates(asof)) & el
    longs = (_funds_with_ex_on(panels[EX], pre_dates(asof)) & el) - shorts
    return _book(longs, shorts)


def _capped_book(longs: set, shorts: set) -> pd.Series:
    """`_book` with no name above MAX_NAME_WEIGHT, still dollar neutral.

    Each side's per-name weight is min(0.5 / n, cap). The two sides' sums then differ when the
    cap binds on one side only (one short against 85 longs: 0.10 against 0.5), and a book that
    is not dollar neutral is a market bet these books were never meant to carry. So both sides
    are set to the SMALLER sum, spread equally over their names: the side with the smaller sum
    keeps its weights, the other is scaled down, and no name can exceed the cap (scaling only
    shrinks). Gross is at most 1. Separate from `_book` on purpose: the live events book trades
    the uncapped books' decisions (module docstring)."""
    cap = MAX_NAME_WEIGHT
    if not 0.0 < cap <= 0.5:
        raise ValueError(f"MAX_NAME_WEIGHT must be in (0, 0.5], got {cap!r}: a cap at or below zero holds "
                         "nothing, and no name in `_book` is above 0.5, so a cap above it never binds")
    longs, shorts = sorted(longs), sorted(shorts)
    if not longs or not shorts:
        return pd.Series(dtype=float)                      # never one-sided, as `_book`
    side = min(len(longs) * min(0.5 / len(longs), cap), len(shorts) * min(0.5 / len(shorts), cap))
    w = {s: side / len(longs) for s in longs}
    w.update({s: -side / len(shorts) for s in shorts})
    return pd.Series(w)


def after_capped(asof: dt.date, panels: dict) -> pd.Series:
    """`after` (the same shorts, longs and dates) with each name capped by `_capped_book`."""
    el = set(eligible(panels[PX], asof))
    shorts = _funds_with_ex_on(panels[EX], post_dates(asof)) & el
    return _capped_book(el - shorts, shorts)


def after_capped_pcef(asof: dt.date, panels: dict) -> pd.Series:
    """`after_capped`'s shorts, dates and cap, with the long leg held in one ETF of closed-end funds (PCEF).

    The ETF carries exactly the shorts' gross, so the book is dollar neutral like the others; MAX_NAME_WEIGHT
    does not bind it, because it is a basket and not one fund's risk. The shorts are taken from `after_capped`
    itself and not recomputed, so on every session the two books differ in their long leg and in nothing else:
    that is the comparison the book exists for. PCEF is not in the `cef_v1` universe, on purpose: adding it
    there would make it a fund the other ex-date books could hold."""
    w = after_capped(asof, panels)
    shorts = w[w < 0]
    if shorts.empty:
        return pd.Series(dtype=float)                      # flat when `after_capped` is
    if LONG_ETF in w.index:
        raise ValueError(f"{LONG_ETF} is in the fund universe: the ETF leg would net into a fund weight")
    return pd.concat([shorts, pd.Series({LONG_ETF: -float(shorts.sum())})])


def before_after_capped(asof: dt.date, panels: dict) -> pd.Series:
    """`before_after` (the same shorts, longs and dates) with each name capped by `_capped_book`."""
    el = set(eligible(panels[PX], asof))
    shorts = _funds_with_ex_on(panels[EX], post_dates(asof)) & el
    longs = (_funds_with_ex_on(panels[EX], pre_dates(asof)) & el) - shorts
    return _capped_book(longs, shorts)
