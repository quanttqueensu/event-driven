"""Special dividends, hedged name by name: `specdiv_wait`'s longs, with IWM short at each long's own beta.

WHY THIS BOOK (team lead, 2026-12-02, after the CIO's review). An analyst's "dynamic ETF hedge"
put a rolling one-year beta of the WHOLE strategy's P&L on SPY over the book, applied only when
its t-statistic reached 2. The CIO asked how that isolates the event return. The desk's audit
found it does not: it removed about 3% of the variance, and its Sharpe gain was the overlay's own
return. The ruling was to shadow a better hedge now. This one is per position: a special-dividend
payer is usually not a beta-one small cap, so the base book's IWM short (one dollar per long
dollar) leaves each name's own market exposure in the event return. Hedging each long at its
own beta to IWM takes out the part of the return the market explains, name by name.

THE BOOK
  Longs: exactly `shadow.signals.specdiv:wait`'s, on every day. This module CALLS that function
  and changes nothing it returns except the IWM leg, so the two books hold the same names at the
  same weights; the live events book trades `specdiv_wait`'s decisions, and neither that function,
  its fetcher nor its book file is touched (shadow/tests/test_specdiv_beta.py checks all three).
  Hedge: IWM at  -sum_i w_i * beta_i  instead of  -sum_i w_i.

THE BETA, per held name i, on the as-of session D:
  beta_hat_i  OLS slope, with a constant, of the name's daily return on IWM's, over the return
              pairs among the WINDOW (252) close-to-close returns that end at D. A pair needs both
              closes for both the name and IWM on two consecutive exchange sessions; nothing is
              filled, so a missing close removes the two returns that touch it.
  n_i         the number of such pairs, 0 to 252.
  beta_i    = n/(n + PRIOR_N) * beta_hat_i  +  PRIOR_N/(n + PRIOR_N) * PRIOR_BETA,  PRIOR_N = 126.
  This is an explicit shrinkage estimator, chosen by the team lead, NOT a fallback: a short
  history is weighted toward the base book's hedge ratio of one by a rule written down in
  advance, and at n = 0 the formula itself gives exactly 1, which is exactly the base book's
  hedge. n = 1 is refused (Unmeasured): one pair gives no slope with a constant, and the formula
  needs a number there. Returns are from Yahoo's ADJUSTED close: a split or an ordinary
  distribution inside the year would otherwise enter the window as a large one-day "return" the
  market did not cause.

WHAT IS REFUSED, NEVER FILLED
  * IWM must have an adjusted close on every one of the WINDOW + 1 sessions ending at D. A gap
    there would shrink every name toward one at once and quietly turn this book into the base
    book; it is Unmeasured instead, naming the first missing session.
  * Every held name must have an adjusted close ON D in the history panel. A name the history
    fetch did not return would otherwise count as n = 0 and be hedged at one without anyone
    choosing that; it is Unmeasured, naming it.
  * A non-positive adjusted close in use, two rows for one (date, symbol): refused.

ALIGNMENT (no lookahead). Decided on as-of D from rows dated <= D (the engine removes later
rows; `betas` raises LookaheadError if one reaches it anyway). The engine fills the decision at
the close of the next session after D and the book earns from there: the harness's shift(2).
The window's last return is close(D-1) -> close(D), so every return the beta uses is complete
before the fill session starts; `betas` asserts window end == D < fill session.

RECORD. The engine's decision file holds the weights and the sha256 of every panel read; it has
no field for per-name n and beta (2026-12-02), so those are not written with the decision. The
history panel is refetched whole each night, so they cannot be recomputed later from the hash
alone either. `betas()` returns them for any caller that has the panel.
"""
from __future__ import annotations

import datetime as dt
import math

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day, next_trading_day, previous_trading_day
from shadow.engine import ShadowError, Unmeasured
from shadow.signals import specdiv

HEDGE = specdiv.HEDGE                 # IWM: the base book's hedge, and this book's factor
HIST = "hist"                         # the book file's name for the history panel
WINDOW, PRIOR_N, PRIOR_BETA = 252, 126, 1.0   # team lead, 2026-12-02


class LookaheadError(AssertionError):
    """A row dated after the as-of session reached the beta."""


def window_sessions(asof: dt.date, n_returns: int = WINDOW) -> list:
    """The n_returns + 1 exchange sessions ending at `asof`, oldest first: n_returns close-to-close returns."""
    out = [asof]
    while len(out) < n_returns + 1:
        out.append(previous_trading_day(out[-1]))
    return out[::-1]


def shrink(beta_hat: float, n: int) -> float:
    """n/(n+PRIOR_N) * beta_hat + PRIOR_N/(n+PRIOR_N) * PRIOR_BETA. At n = 0 that is PRIOR_BETA, and
    beta_hat is not read (it does not exist with no pairs; 0 * NaN would be NaN, not the formula's value)."""
    if not isinstance(n, (int, np.integer)) or n < 0:
        raise ValueError(f"n must be a non-negative integer, got {n!r}")
    if n == 0:
        return PRIOR_BETA
    if not math.isfinite(beta_hat):
        raise ValueError(f"beta_hat is {beta_hat} with n = {n}")
    k = n / (n + PRIOR_N)
    return k * beta_hat + (1.0 - k) * PRIOR_BETA


def betas(asof: dt.date, hist: pd.DataFrame, symbols: list) -> pd.DataFrame:
    """[n, beta_hat, beta] for each symbol, indexed by symbol, on the WINDOW returns ending at `asof`."""
    if not is_trading_day(asof):
        raise ValueError(f"{asof} is not a trading day; the engine decides on sessions only")
    need = {"date", "symbol", "adj_close"}
    if not need <= set(hist.columns):
        raise ShadowError(f"the history panel needs columns {sorted(need)}; it has {sorted(hist.columns)}")
    d = hist[["date", "symbol", "adj_close"]].copy()
    d["date"] = pd.to_datetime(d["date"]).dt.date
    late = d.loc[d["date"] > asof, "date"]
    if len(late):
        raise LookaheadError(f"the history panel reaches {late.max()}, after the as-of {asof}")
    if d.duplicated(["date", "symbol"]).any():
        raise ShadowError("the history panel holds two rows for one (date, symbol)")
    sessions = window_sessions(asof)
    fill = next_trading_day(asof)
    # ALIGNMENT: the last return in the window is close(previous session) -> close(asof); the decision
    # fills at `fill`'s close, strictly after it (engine.py, next_close).
    assert sessions[-1] == asof < fill and len(sessions) == WINDOW + 1
    syms = sorted(set(symbols))
    if HEDGE in syms:
        raise ShadowError(f"{HEDGE} is the factor; it cannot be a held name here")
    adj = (d.pivot(index="date", columns="symbol", values="adj_close")
           .reindex(index=sessions, columns=[HEDGE, *syms]).astype(float))
    gap = [s for s in sessions if not np.isfinite(adj.at[s, HEDGE])]
    if gap:
        raise Unmeasured(f"{HEDGE} has no adjusted close on {len(gap)} of the {len(sessions)} sessions to {asof}, "
                         f"first {gap[0]}: every beta would be shrunk toward one by a gap, not by a short history")
    no_today = [s for s in syms if not np.isfinite(adj.at[asof, s])]
    if no_today:
        raise Unmeasured(f"the history panel has no adjusted close on {asof} for held {no_today}")
    v = adj.to_numpy(float)
    bad = [c for c, col in zip(adj.columns, v.T) if (col[np.isfinite(col)] <= 0).any()]
    if bad:
        raise Unmeasured(f"non-positive adjusted close in the window for {bad}")
    r = v[1:] / v[:-1] - 1.0               # consecutive sessions only; a missing close leaves NaN, never filled
    m = r[:, 0]
    rows = {}
    for j, s in enumerate(syms, start=1):
        ok = np.isfinite(r[:, j]) & np.isfinite(m)
        n = int(ok.sum())
        if n == 0:
            rows[s] = (0, float("nan"), shrink(float("nan"), 0))
            continue
        if n == 1:
            raise Unmeasured(f"{s} has one return pair in the {WINDOW}-session window to {asof}: no slope with a constant")
        x, y = m[ok], r[ok, j]
        vx = float(((x - x.mean()) ** 2).sum())
        if vx <= 0:
            raise Unmeasured(f"{HEDGE}'s returns do not vary over {s}'s {n} pairs to {asof}")
        b_hat = float(((x - x.mean()) * (y - y.mean())).sum()) / vx
        rows[s] = (n, b_hat, shrink(b_hat, n))
    return pd.DataFrame.from_dict(rows, orient="index", columns=["n", "beta_hat", "beta"]).astype(
        {"n": int, "beta_hat": float, "beta": float})


def hedge_weight(longs: pd.Series, beta: pd.Series) -> float:
    """-sum_i w_i * beta_i, summed exactly (math.fsum): with every beta 1 this equals the base book's
    -size * len(longs) to the last bit, since both are the correctly rounded value of the same sum."""
    b = beta.reindex(longs.index)
    if b.isna().any():
        raise ShadowError(f"no beta for held {sorted(b.index[b.isna()])}")
    return -math.fsum(float(w) * float(x) for w, x in zip(longs.to_numpy(), b.to_numpy()))


def wait_beta(asof: dt.date, panels: dict) -> pd.Series:
    """`specdiv.wait`'s longs, and IWM short at -sum_i w_i * beta_i (module docstring)."""
    base = specdiv.wait(asof, panels)
    if base.empty:
        return base                                   # the base book holds nothing: neither does this one
    if HEDGE not in base.index:
        raise ShadowError(f"specdiv.wait returned longs without its {HEDGE} leg on {asof}")
    longs = base.drop(HEDGE)
    tab = betas(asof, panels[HIST], list(longs.index))
    out = longs.copy()
    out[HEDGE] = hedge_weight(longs, tab["beta"])
    return out
