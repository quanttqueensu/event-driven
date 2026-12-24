"""C4's decided plan plus PCEF: at minus the plan's Dimson beta to PCEF (pcef_hedge), or at a fixed weight (pcef_const)."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day
from shadow.engine import ShadowError, Unmeasured
from shadow.signals.c4_hedge import LAGS, MIN_OBS, WINDOW, LookaheadError, dimson_betas, plan_weights, sessions_to

PLANS, PX = "plans", "etf_px"         # the book file's panel names; only `plans` is c4_mirror's too
HEDGE = "PCEF"
# ALIGNMENT: as c4_spy_hedge's SPY leg (shadow/signals/c4_hedge.py), with PCEF as the factor: each held fund's
# summed Dimson slope (lags 0..LAGS, OLS with a constant) of its adjusted-close return on PCEF's, on the WINDOW
# sessions strictly before the as-of date A (c4_hedge.dimson_betas asserts the window ends before A's row). The
# leg is decided with the plan and fills with it at the next session's close.
CONST_WEIGHT = -0.17762929929665036
# pcef_const's leg, a fraction of notional held every session; its source is a private note.
# ALIGNMENT: fixed before the book started; nothing at run time moves it.


def returns(asof: dt.date, px: pd.DataFrame, symbols: list) -> tuple[pd.DataFrame, pd.Series]:
    """Daily total returns from adjusted closes on the WINDOW + LAGS + 2 sessions to `asof`: the funds, and PCEF."""
    idx = pd.DatetimeIndex([pd.Timestamp(d) for d in sessions_to(asof, WINDOW + LAGS + 2)])
    d = px[["date", "symbol", "adj_close"]].copy()
    d["date"] = pd.to_datetime(d["date"])
    if (d["date"] > pd.Timestamp(asof)).any():
        raise LookaheadError(f"the price panel reaches past {asof}")
    if d.duplicated(["date", "symbol"]).any():
        raise ShadowError("the price panel holds two rows for one (date, symbol)")
    cols = sorted(set(symbols) | {HEDGE})
    adj = d.pivot(index="date", columns="symbol", values="adj_close").reindex(index=idx, columns=cols)
    if (adj <= 0).any().any():
        raise Unmeasured(f"non-positive adjusted close for {sorted(adj.columns[(adj <= 0).any()])}")
    gap = adj.index[:-1][~adj[HEDGE].iloc[:-1].notna()]
    if len(gap):
        raise Unmeasured(f"{HEDGE} has no adjusted close on {len(gap)} of the {len(idx) - 1} sessions before {asof}, "
                         f"first {gap[0].date()}")
    v = adj.to_numpy(float)
    r = np.full_like(v, np.nan)
    r[1:] = v[1:] / v[:-1] - 1.0          # a missing close leaves its two returns missing; nothing is filled
    R = pd.DataFrame(r, index=idx, columns=cols)
    return R[sorted(set(symbols))], R[HEDGE]


def pcef_hedge(asof: dt.date, panels: dict) -> pd.Series:
    """C4's plan weights, plus PCEF at -(sum_i w_i beta_i); a held fund without a beta is Unmeasured."""
    if not is_trading_day(asof):
        raise ValueError(f"{asof} is not a trading day; the engine decides on sessions only")
    w = plan_weights(asof, panels[PLANS])
    if HEDGE in w.index:
        raise ShadowError(f"C4's plan with as-of {asof} holds {HEDGE}; the hedge leg would net into it")
    if w.empty:
        return w
    Y, f = returns(asof, panels[PX], list(w.index))
    beta = dimson_betas(Y, f, pd.DatetimeIndex([pd.Timestamp(asof)]), window=WINDOW, lags=LAGS, min_obs=MIN_OBS).iloc[0]
    b = beta.reindex(w.index).astype(float)
    miss = sorted(b.index[~np.isfinite(b.to_numpy())])
    if miss:
        raise Unmeasured(f"no {HEDGE} beta for held {miss}: fewer than {MIN_OBS} returns in the {WINDOW}-session window")
    return pd.concat([w, pd.Series({HEDGE: -float((w * b).sum())}, dtype=float)])


def pcef_const(asof: dt.date, panels: dict) -> pd.Series:
    """C4's plan weights, plus PCEF at CONST_WEIGHT on every session, an empty plan included."""
    if not is_trading_day(asof):
        raise ValueError(f"{asof} is not a trading day; the engine decides on sessions only")
    w = plan_weights(asof, panels[PLANS])
    if HEDGE in w.index:
        raise ShadowError(f"C4's plan with as-of {asof} holds {HEDGE}; the fixed leg would net into it")
    return pd.concat([w, pd.Series({HEDGE: CONST_WEIGHT}, dtype=float)])
