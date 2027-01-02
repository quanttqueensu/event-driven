"""The capped ex-date books (`shadow/signals/cef_exdate.py`) held in fewer, larger positions.

WHY. A broker's minimum commission is charged per order, whatever the order's size. The capped
books spread each side over every eligible name, so on a small sleeve most orders are too small
to be worth that minimum. The fix has to be in the TARGETS. Raising the runner's `min_order_usd`
instead is unsafe twice over: `quantt/session/decide.py` applies it to closing orders too, so a
small position could never be sold; and a refused small order leaves the other side of the book
unhedged. Here the two sides are chosen together and stay equal, so the order path, the twin and
the settings file need no change.

THE RULE, applied to the capped book's weights at the same as-of date:
  1. each side keeps floor(side / MIN_WEIGHT) names at most, the most traded first (21-session
     average dollar volume, the eligibility filter's own measure; a tie goes to the symbol);
  2. the side's dollars are spread equally over the names kept, none above `MAX_NAME_WEIGHT`;
  3. the larger side is scaled down to the smaller, so the book is dollar neutral;
  4. a side that cannot hold one name at MIN_WEIGHT makes the book flat, never one-sided.
No memory of what is held: a decision is a function of the as-of date and the panels alone, as
every shadow book's is, so a missed night cannot change what the next one decides.

MIN_WEIGHT IS A FRACTION of the sleeve, because a shadow book's weights are: the smallest
position in dollars is MIN_WEIGHT x the sleeve's capital. It is per universe, since it comes from
the commission minimum set against what an order in that universe is expected to earn. The
derivation is in the private research (team lead 2026-11-24).

THREE SIGNALS. `funds_after` keeps the pre-specified book's shape (short after the ex-date, long
the rest). `funds_before_after` and `units_before_after` hold only names near their own ex-date.
The live sleeves read none of these; a book is moved here by a release, never by this file.
"""
from __future__ import annotations

import datetime as dt
import math

import pandas as pd

from . import cef_exdate as base

MIN_WEIGHT_FUNDS = 0.0262
MIN_WEIGHT_UNITS = 0.0341


def _adv(px: pd.DataFrame, symbols: set, asof: dt.date) -> dict:
    """Average dollar volume over the last ADV_WINDOW rows through `asof`, as `base.eligible` measures it."""
    px = px[px["symbol"].isin(symbols)].copy()
    px["date"] = pd.to_datetime(px["date"]).dt.date
    # ALIGNMENT: nothing after the as-of date may rank a name (the engine has already cut it).
    assert px.empty or px["date"].max() <= asof, (px["date"].max(), asof)
    tail = px.sort_values("date").groupby("symbol").tail(base.ADV_WINDOW)
    adv = (tail["close"] * tail["volume"]).groupby(tail["symbol"]).mean().to_dict()
    missing = sorted(s for s in symbols if not math.isfinite(adv.get(s, float("nan"))))
    if missing:
        raise ValueError(f"no average dollar volume through {asof} for {missing}; they cannot be ranked")
    return adv


def few(capped: pd.Series, adv: dict, min_weight: float) -> pd.Series:
    """The module docstring's rule on one day's capped, dollar-neutral weights."""
    cap = base.MAX_NAME_WEIGHT
    if not 0.0 < min_weight <= cap:
        raise ValueError(f"min_weight must be in (0, {cap}], got {min_weight!r}: above the cap no name could be held")
    kept, size = {}, {}
    for sign in (1, -1):
        side = capped[capped * sign > 0].abs()
        # 1e-9: 0.10 / 0.05 must count as two names, whatever the last bit of the division says
        k = min(len(side), int(side.sum() / min_weight + 1e-9))
        if k == 0:
            return pd.Series(dtype=float)                  # never one-sided
        kept[sign] = sorted(side.index, key=lambda s: (-adv[s], s))[:k]
        size[sign] = min(float(side.sum()), k * cap)
    g = min(size.values())
    return pd.Series({s: sign * g / len(names) for sign, names in kept.items() for s in names})


def _decide(rule, asof: dt.date, panels: dict, min_weight: float) -> pd.Series:
    w = rule(asof, panels)
    return w if w.empty else few(w, _adv(panels[base.PX], set(w.index), asof), min_weight)


def funds_after(asof: dt.date, panels: dict) -> pd.Series:
    """`after_capped`, in few names a side."""
    return _decide(base.after_capped, asof, panels, MIN_WEIGHT_FUNDS)


def funds_before_after(asof: dt.date, panels: dict) -> pd.Series:
    """`before_after_capped`, in few names a side."""
    return _decide(base.before_after_capped, asof, panels, MIN_WEIGHT_FUNDS)


def units_before_after(asof: dt.date, panels: dict) -> pd.Series:
    """`before_after_capped` on the listed units, in few names a side."""
    return _decide(base.before_after_capped, asof, panels, MIN_WEIGHT_UNITS)
