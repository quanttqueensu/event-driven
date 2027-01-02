"""`after_capped_pcef` with fewer shorts: only the funds that were dear against their assets before the ex-date.

WHY. The after-ex book shorts every fund that has just paid. A broker's minimum commission is charged per
order, so a small sleeve pays it many times over for shorts that add little. This book keeps the same dates,
eligibility, cap and one-ETF hedge, and shorts only the third of the universe that is dearest by premium.

THE RULE, frozen on 2026-12-28 before the book's first decision. X is a fund's ex-date, D the decision date:
  1. premium = close / NAV - 1, both dated X-2;
  2. the cut is the 2/3 quantile (linear) of that session's premiums over ALL funds that were eligible
     (`cef_exdate.eligible`) on it and have a reading, not only the funds with an ex-date;
  3. an ex-date counts if its fund was eligible on X-1 and its own premium is above the cut (by more than TIE);
  4. a fund with a counted ex-date in the after window and eligible on D is short min(0.5 / n, MAX_NAME_WEIGHT);
     PCEF is long the shorts' total. One dear fund alone is short at the cap. No counted ex-date: flat.

NO READING, NO SHORT. A fund's reading is absent, and the run prints its name, when it has no close or no NAV
on X-2, or when the two may be on different share bases. Yahoo re-bases old closes after a split and not old
NAVs, so a 1-for-3 reverse split reads as a premium of 200%. The signs of that are a premium beyond
MAX_ABS_PREMIUM, a one-session move in the closes after X-2 beyond engine.SPLIT_GUARD, or one in the NAVs
beyond NAV_JUMP that is not on the fund's own ex-date (a large special distribution also leaves the NAV).

A PARTIAL CROSS-SECTION IS REFUSED, because the cut moves when part of the universe is missing. On each X-2 that
is needed, MIN_COVER of the funds eligible on it, and of those eligible on D (a hole in the prices shrinks the
first count and not the second), must have a reading; else Unmeasured: no decision, and the next run tries
again, as for every book. A night with no ex-date in the window needs no NAV.

ALIGNMENT. X is D-1, D or D+1 (cef_exdate: WHICH EX-DATES A DECISION AT D USES), so X-2 is D-3, D-2 or D-1:
always before D, asserted below. That matters because Yahoo can carry a fund's last NAV forward on the newest
date until the sponsor's figure arrives; that date is never the one ranked. The panel is refetched whole each
night, so a corrected NAV can change a fund's status between two evenings of the same ex-date.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import previous_trading_day
from shadow.engine import SPLIT_GUARD, ShadowError, Unmeasured
from shadow.signals import cef_exdate as base

NAV = "nav"                          # shadow/fetch/cef_nav.py: [date, symbol, nav]
QUANTILE = 2 / 3
TIE = 1e-12                          # equal to the cut is not above it, whatever the rounding
MIN_COVER = 0.80
MAX_ABS_PREMIUM, NAV_JUMP = 0.60, 0.25


def _wide(df: pd.DataFrame, value: str, asof: dt.date) -> pd.DataFrame:
    """date x symbol of a panel's `value`, refusing a row after `asof` or two rows for one fund and day."""
    d = pd.to_datetime(df["date"]).dt.date
    if len(d) and d.max() > asof:
        raise ShadowError(f"a {value} row is dated {d.max()}, after the as-of {asof}: lookahead")
    if pd.DataFrame({"d": d, "s": df["symbol"]}).duplicated().any():
        raise ShadowError(f"two {value} rows for one fund and day")
    return df.assign(date=d).pivot(index="date", columns="symbol", values=value).astype(float).sort_index()


def _broken(wide: pd.DataFrame, day: dt.date, limit: float, paid: set) -> set:
    """Funds with a one-session move beyond `limit` after `day`, other than on a (fund, date) in `paid`."""
    later = wide.loc[wide.index >= day]
    out = set()
    for s in later.columns:
        v = later[s].dropna()
        move = (v / v.shift(1) - 1.0).abs()
        out |= {s for d in v.index[move > limit] if (s, d) not in paid}
    return out


def premiums(day: dt.date, close: pd.DataFrame, nav: pd.DataFrame, paid: set) -> pd.Series:
    """Premium by symbol on `day`, only where there is a reading (module docstring)."""
    if day not in close.index or day not in nav.index:
        return pd.Series(dtype=float)
    n = nav.loc[day]
    p = (close.loc[day] / n.where(n > 0) - 1.0).dropna()
    p = p[np.isfinite(p) & (p.abs() <= MAX_ABS_PREMIUM)]
    return p.drop(index=[s for s in _broken(close, day, SPLIT_GUARD, set()) | _broken(nav, day, NAV_JUMP, paid)
                         if s in p.index])


def dear_shorts(asof: dt.date, panels: dict) -> list:
    """The funds rule 4 shorts at `asof`, sorted."""
    px, ex = panels[base.PX], panels[base.EX]
    close, nav = _wide(px, "close", asof), _wide(panels[NAV], "nav", asof)
    today = set(base.eligible(px, asof))
    paid = set(zip(ex["symbol"], pd.to_datetime(ex["ex_date"]).dt.date)) if len(ex) else set()
    eligible_on = lambda d: set(base.eligible(px[pd.to_datetime(px["date"]).dt.date <= d], d))      # noqa: E731
    shorts, unread = set(), []
    for x in sorted(base.post_dates(asof)):
        funds = {s for s, d in paid if d == x} & today
        if not funds:
            continue
        before = previous_trading_day(x)
        day = previous_trading_day(before)
        assert day < asof, (day, asof)              # ALIGNMENT: the premium is dated before the decision's session
        p, then = premiums(day, close, nav, paid), eligible_on(day)
        pool, need = p[p.index.isin(then)], max(len(then), len(today))
        if len(pool) < MIN_COVER * need:
            raise Unmeasured(f"{len(pool)} of {need} eligible funds have a premium on {day}; the cut needs {MIN_COVER:.0%}")
        cut = float(np.quantile(pool.to_numpy(), QUANTILE))
        funds &= eligible_on(before)
        unread += [f"{s} {x}" for s in sorted(funds - set(p.index))]
        shorts |= {s for s in funds & set(p.index) if p[s] > cut + TIE}
    if unread:
        print(f"cef_exdate_dear {asof}: no premium reading, not shorted: {unread}")
    return sorted(shorts)


def dear_third_pcef(asof: dt.date, panels: dict) -> pd.Series:
    """Short the dear funds in their three sessions after an ex-date; long PCEF for the same dollars."""
    if base.LONG_ETF in set(panels[base.PX]["symbol"]):
        raise ValueError(f"{base.LONG_ETF} is in the fund universe: the ETF leg would net into a fund weight")
    shorts = dear_shorts(asof, panels)
    if not shorts:
        return pd.Series(dtype=float)
    w = min(0.5 / len(shorts), base.MAX_NAME_WEIGHT)
    return pd.Series({**{s: -w for s in shorts}, base.LONG_ETF: w * len(shorts)})
