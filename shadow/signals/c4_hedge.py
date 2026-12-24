"""C4's decided plan as shadow weights: alone (`mirror`) and with SPY at minus its Dimson beta (`spy_hedge`)."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day, next_trading_day, previous_trading_day
from shadow.engine import ShadowError, Unmeasured

PLANS, PX = "plans", "px"                 # the book files' panel names
HEDGE = "SPY"
WINDOW, LAGS, MIN_OBS = 252, 2, 126       # team lead, 2026-11-24: 252 sessions, lags 0..2; MIN_OBS as the reference
# ALIGNMENT: C4's plan for session T is decided on as-of T-1's data (its runner, ~22:00 on T-1). The engine
# fills the decision for as-of A at the next session's close (T) and earns T+1: the research's shift(2).
# The hedge is decided with the plan and rides the same fill. Betas use returns dated strictly before A.


class LookaheadError(AssertionError):
    """A beta window that reaches the decision row."""


def plan_weights(asof: dt.date, plans: pd.DataFrame) -> pd.Series:
    """C4's targets for the session after `asof`, as signed fractions of the plan's equity."""
    p = plans[pd.to_datetime(plans["asof"]).dt.date == asof]
    if p.empty:
        raise Unmeasured(f"the C4 feed holds no plan with as-of {asof}")
    for col in ("session_date", "plan_sha", "equity"):
        if p[col].nunique(dropna=False) != 1:
            raise ShadowError(f"the C4 feed holds {p[col].nunique(dropna=False)} values of {col} for as-of {asof}")
    if p["symbol"].duplicated().any():
        raise ShadowError(f"the C4 feed names a symbol twice for as-of {asof}")
    session = pd.Timestamp(p["session_date"].iloc[0]).date()
    if session != next_trading_day(asof):
        raise ShadowError(f"C4's plan with as-of {asof} is for {session}, not the next session {next_trading_day(asof)}")
    equity = float(p["equity"].iloc[0])
    if not (np.isfinite(equity) and equity > 0):
        raise ShadowError(f"C4's plan with as-of {asof} has equity {equity}")
    held = p[p["shares"] != 0]
    no_close = sorted(held.loc[~(held["close"].astype(float) > 0), "symbol"])
    if no_close:
        raise Unmeasured(f"C4's plan with as-of {asof} has no close for held {no_close}")
    w = held["shares"].astype(float).to_numpy() * held["close"].astype(float).to_numpy() / equity
    out = pd.Series(w, index=held["symbol"].astype(str).to_numpy(), dtype=float).sort_index()
    if HEDGE in out.index:
        raise ShadowError(f"C4's plan with as-of {asof} holds {HEDGE}; the hedge leg would net into it")
    return out


def sessions_to(asof: dt.date, n: int) -> list:
    """The n exchange sessions ending at `asof`, oldest first."""
    out = [asof]
    while len(out) < n:
        out.append(previous_trading_day(out[-1]))
    return out[::-1]


def returns(asof: dt.date, px: pd.DataFrame, symbols: list) -> tuple[pd.DataFrame, pd.Series]:
    """Daily total returns from adjusted closes on the WINDOW + LAGS + 2 sessions to `asof`: the funds, and SPY."""
    idx = pd.DatetimeIndex([pd.Timestamp(d) for d in sessions_to(asof, WINDOW + LAGS + 2)])
    d = px[["date", "symbol", "adj_close"]].copy()
    d["date"] = pd.to_datetime(d["date"])
    if (d["date"] > pd.Timestamp(asof)).any():
        raise LookaheadError(f"the price panel reaches past {asof}")
    if d.duplicated(["date", "symbol"]).any():
        raise ShadowError("the price panel holds two rows for one (date, symbol)")
    cols = sorted(set(symbols) | {HEDGE})
    adj = d.pivot(index="date", columns="symbol", values="adj_close").reindex(index=idx, columns=cols)
    bad = sorted(adj.columns[(adj <= 0).any()])
    if bad:
        raise Unmeasured(f"non-positive adjusted close for {bad}")
    gap = adj.index[:-1][~adj[HEDGE].iloc[:-1].notna()]      # the window and its lags; asof's own close is not used
    if len(gap):
        raise Unmeasured(f"{HEDGE} has no adjusted close on {len(gap)} of the {len(idx) - 1} sessions before {asof}, "
                         f"first {gap[0].date()}")
    v = adj.to_numpy(float)
    r = np.full_like(v, np.nan)
    r[1:] = v[1:] / v[:-1] - 1.0          # a missing close leaves its two returns missing; nothing is filled
    R = pd.DataFrame(r, index=idx, columns=cols)
    return R[sorted(set(symbols))], R[HEDGE]


def _check_window(idx: pd.DatetimeIndex, rows: pd.DatetimeIndex, i: int, window: int) -> np.ndarray:
    """The window's row positions, after asserting it has `window` rows that all end strictly before row i."""
    if len(rows) and not rows.max() < idx[i]:
        raise LookaheadError(f"the beta window for {idx[i].date()} reaches {rows.max().date()}")
    rp = idx.get_indexer(rows)
    if len(rp) != window or (rp < 0).any() or rp.max() >= i:
        raise LookaheadError(f"the beta window for {idx[i].date()} reaches row {rp.max()} of {i}: "
                             "it must end strictly before the decision row")
    return rp


def dimson_betas(Y: pd.DataFrame, f: pd.Series, decide: pd.DatetimeIndex, *, window: int, lags: int,
                 min_obs: int) -> pd.DataFrame:
    """Summed slopes on f lags 0..lags, OLS with a constant, on the `window` rows strictly before each date."""
    if not f.index.equals(Y.index):
        raise ValueError("the factor and the returns must share one index")
    idx = Y.index
    F = np.column_stack([np.ones(len(idx))] + [f.shift(lag).to_numpy(float) for lag in range(lags + 1)])
    Yv = Y.to_numpy(float)
    pos = idx.get_indexer(decide)
    if (pos < 0).any():
        raise ValueError("a decision date is not a row of the returns' index")
    fin = np.isfinite(F).all(axis=1)
    if not fin.any():
        raise Unmeasured("the factor has no finite return at all")
    first = int(np.argmax(fin))
    out = np.full((len(decide), Y.shape[1]), np.nan)
    for k, i in enumerate(pos):
        lo = i - window
        if lo < first:
            continue                     # too little factor history: unmeasured for every name
        rp = _check_window(idx, idx[lo:i], i, window)
        X = F[rp]
        if not np.isfinite(X).all():
            raise Unmeasured(f"the factor return is missing inside the beta window for {idx[i].date()}")
        y = Yv[rp]
        okc = np.isfinite(y)
        full = okc.all(axis=0)
        if full.any():
            B = np.linalg.lstsq(X, y[:, full], rcond=None)[0]
            out[k, full] = B[1:].sum(axis=0)
        for j in np.flatnonzero(~full & (okc.sum(axis=0) >= min_obs)):
            mm = okc[:, j]
            b = np.linalg.lstsq(X[mm], y[mm, j], rcond=None)[0]
            out[k, j] = b[1:].sum()
    return pd.DataFrame(out, index=decide, columns=Y.columns)


def hedge_weight(w: pd.Series, beta: pd.Series) -> float:
    """The full hedge, -(sum_i w_i * beta_i); a held name without a measured beta is Unmeasured."""
    b = beta.reindex(w.index).astype(float)
    miss = sorted(b.index[~np.isfinite(b.to_numpy())])
    if miss:
        raise Unmeasured(f"no {HEDGE} beta for held {miss}: fewer than {MIN_OBS} returns in the {WINDOW}-session window")
    return -float((w * b).sum())


def book(asof: dt.date, panels: dict) -> tuple[pd.Series, float]:
    """C4's weights for `asof` and their hedge; both books call it, so both decide on the same days."""
    if not is_trading_day(asof):
        raise ValueError(f"{asof} is not a trading day; the engine decides on sessions only")
    w = plan_weights(asof, panels[PLANS])
    if w.empty:
        return w, 0.0
    Y, f = returns(asof, panels[PX], list(w.index))
    beta = dimson_betas(Y, f, pd.DatetimeIndex([pd.Timestamp(asof)]), window=WINDOW, lags=LAGS,
                        min_obs=MIN_OBS).iloc[0]
    return w, hedge_weight(w, beta)


def mirror(asof: dt.date, panels: dict) -> pd.Series:
    """C4's decided plan as weights."""
    return book(asof, panels)[0]


def spy_hedge(asof: dt.date, panels: dict) -> pd.Series:
    """C4's decided plan as weights, plus SPY at minus the plan's Dimson beta."""
    w, h = book(asof, panels)
    return pd.concat([w, pd.Series({HEDGE: h}, dtype=float)]) if len(w) else w
