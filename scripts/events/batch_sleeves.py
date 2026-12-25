"""Hundreds of versions of a dated-event sleeve in one pass, for `scripts/research/montecarlo.py`.

WHY THIS FILE EXISTS (2026-12-24). The event sleeves (closed-end funds around an ex-date, and funds sold when a unit trust terminates) share one shape: hold a
fund over a few sessions around a date known in advance, at equal or given weights, under a cap. `replay` runs that shape for many versions at once with orders,
a minimum order and commission; `exdate_targets` and `trust_targets` are the two sleeves' rules. The authority on each live rule stays `shadow/signals/`;
a caller compares the deployed row with that sleeve's stored series before it believes any other.

TIMING. Row s of a target is the book that EARNS session s: decided at s-2, filled at s-1's close (`harness.EXEC_LAG`). Every filter is therefore read on
row s-2 or earlier, by the caller's `lag` of the eligibility frames here, never on row s. The dates themselves (an ex-date, a termination) are public before
s-2 for the windows used; the caller owns that claim, because it is about the source.

A SMALL ORDER IS NOT SENT, exits included, as in the live code (`quantt/session/decide.py`), so a floor can strand a position. That is why the book has a state.
"""
from __future__ import annotations

import numpy as np

from scripts.cef.batch_book import commission
from scripts.research.harness import BORROW_COLLATERAL_MARKUP, BORROW_DAY_COUNT, EXEC_LAG


def lag(x, k: int = EXEC_LAG):
    """The frame as it was known `k` rows earlier; the first rows are False or zero."""
    if k < EXEC_LAG:
        raise ValueError(f"a filter read {k} rows back is read after the decision, which is {EXEC_LAG} rows back")
    out = np.zeros_like(x)
    out[k:] = x[:-k]
    return out


def near(dates, lo: int, hi: int):
    """True on row s where the event sits `lo` to `hi` sessions BEFORE s: 1..3 earns the three sessions after it, -3..-1 the three before."""
    out, n = np.zeros(dates.shape, float), len(dates)
    for k in range(lo, hi + 1):
        if k >= 0:
            out[k:] += dates[:n - k]
        else:
            out[:k] += dates[-k:]
    return out


def exdate_targets(ex, ok, r: dict, pay=None):
    """(fund weights, weight in one ETF). Short a fund over sessions `lo`..`hi` after its ex-date; long the rest of the eligible funds, the funds in the
    three sessions before theirs, or one ETF. Each side at most half, each name at most `cap`, the larger side cut to the smaller.
    `ok` is eligibility already lagged. `pay` is needed only with `min_yield` above zero: on the EX-DATE's own row, the distribution over a price
    known when the position is decided. It is not lagged again here."""
    after = near(ex, r["lo"], r["hi"]) > 0
    S = after & ok
    if r["min_yield"] > 0:
        if pay is None:
            raise ValueError("min_yield needs the distribution yields")
        if np.isnan(pay[ex]).any():
            raise ValueError(f"{int(np.isnan(pay[ex]).sum())} ex-dates have no distribution yield; drop them by name or find them")
        S &= near(ex & (np.nan_to_num(pay) >= r["min_yield"]), r["lo"], r["hi"]) > 0
    L = {"rest": ok & ~after, "pre": (near(ex, -3, -1) > 0) & ok & ~after, "etf": np.zeros_like(S)}[r["long"]]
    nS, nL = S.sum(1), L.sum(1)
    cap = 0.5 if r["cap"] is None else r["cap"]
    gS = nS * np.minimum(cap, 0.5 / np.maximum(nS, 1))
    g = gS if r["long"] == "etf" else np.minimum(gS, nL * np.minimum(cap, 0.5 / np.maximum(nL, 1)))
    W = L * (g / np.maximum(nL, 1))[:, None] - S * (g / np.maximum(nS, 1))[:, None]
    return W, (g if r["long"] == "etf" else np.zeros(len(g)))


def trust_targets(events, ok, r: dict, live=None):
    """(fund weights, hedge weight). `events` is sessions x funds, the number of trusts that must sell a fund on that date. Long over `lo`..`hi` after
    it, by trusts (`by` = "count"), their square root or equally, each name at most `cap` of capital and the rest in cash. `ok` is the filter on the EVENT
    row, already read ten sessions before it; `live`, lagged, drops a fund with no price at the decision before weights are set. `hedge` is the part of the net long sold in one ETF."""
    E = events * (events >= r["min_trusts"]) * ok
    if r["by"] == "equal":
        E = (E > 0).astype(float)
    elif r["by"] == "root":
        E = np.sqrt(E)
    elif r["by"] != "count":
        raise ValueError(f"by={r['by']!r}")
    M = near(E, r["lo"], r["hi"]) * (1.0 if live is None else live)
    t = M.sum(1, keepdims=True)
    W = np.minimum(np.divide(M, t, out=np.zeros_like(M), where=t > 0), 1.0 if r["cap"] is None else r["cap"])
    return W, -r["hedge"] * W.sum(1)


def replay(W, w1, ret, ret1, px, px1, days, *, capital: float, floor: float, fee, fee1, flip: str = "two") -> dict:
    """One version's daily lines from its targets (funds W, one ETF w1), as fractions of capital; costs positive.

    A fund with no return on a session it is held STAYS held, because nobody knew at the decision that it would stop: the session earns zero, is counted in
    `gaps`, and a caller must read that count. `floor` is the smallest order sent, in dollars; 0 sends everything of a share or more. `flip` = "two" sells a
    long flat first and opens the short a session later, as `quantt/session/decide.py` does; "one" crosses in one order. `fee` (a value per fund) and
    `fee1` are annual percent, NaN where none was measured: that short weight is returned as `uncovered`, never charged as zero silently."""
    if flip not in ("one", "two"):
        raise ValueError(f"flip={flip!r}")
    X, R, P = np.column_stack([W, w1]), np.column_stack([ret, ret1]), np.column_stack([px, px1])
    if not np.isfinite(X).all():
        raise ValueError("a target weight is missing")
    H, cur = np.empty_like(X), np.zeros(X.shape[1])
    for s in range(len(X)):
        want = np.where(X[s] * cur < 0, 0.0, X[s]) if flip == "two" else X[s]
        cur = np.where(np.abs(want - cur) * capital >= floor, want, cur)
        H[s] = cur
    dH = np.diff(H, axis=0, prepend=0.0)
    pr = np.vstack([np.full((1, P.shape[1]), np.nan), P[:-1]])                   # row s was bought at s-1's close, at s-1's price
    fx, ti = np.array([[c[0] for c in commission(dH[s][None], pr[s], capital)] for s in range(len(H))]).T
    sh, f = np.clip(-H, 0, None), np.append(np.broadcast_to(np.asarray(fee, float), W.shape[1:]), fee1) / 100.0
    return dict(gross=(H * np.nan_to_num(R)).sum(1), fixed=fx, tiered=ti, traded=np.abs(dH).sum(1),
                borrow=(sh @ np.nan_to_num(f)) * BORROW_COLLATERAL_MARKUP * days / BORROW_DAY_COUNT, uncovered=sh[:, np.isnan(f)].sum(1),
                net_long=H.sum(1), largest=np.abs(H[:, :-1]).max(1), gaps=int((np.isnan(R) & (H != 0)).sum()),
                unpriced=float((np.abs(dH) * ~(pr > 0)).sum()))
