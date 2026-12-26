"""One test for a new input to a book we already run: does it know something the current signal does not?

WHY THIS FILE EXISTS (team lead, 2026-12-26: better signals, better defended). `montecarlo.py` compares whole books, and a whole book hides a small edge: it holds a
handful of funds, trades through a band, and its return is mostly the signal it already has. This module asks the question fund by fund and
pools every fund that both books could trade, so the same history holds many more independent bets. A pass here is a fact about information. What the input
earns after costs inside the real book is the second question, answered with `batch_book.run(tilt=...)`.

THE NUMBER TESTED. Each session, `increment` builds the least risky portfolio that is long what the input likes and has no exposure at all to the
signals already traded, nor to any family of funds. Its return is what the input adds. An input that repeats today's signal earns nothing here.
The removal is close, not perfect: when volatility moves over time, today's signal times volatility still scored about 1.4 in made-up worlds (review of 2026-12-26). So
beside every pass, run signal x volatility through the same test and print its t. An input that only just beats that control is not new.

THE COUNT. Every version any team declares goes in one folder, one file each, BEFORE its return is computed. `score` corrects for all of them, those
never sent back included. A direction is part of the declaration: a version that fails cannot be sold the other way round without counting again.

SEVERAL MODEST INPUTS. `combine` joins them with weights set from the past only. The combination of everything declared is one test, not many, so it needs no correction
for the number of inputs. That holds only while nobody drops an input after seeing its return. Ask it for a p of 1%, not 5%: worthless inputs joined this way passed 5% in 8% to 11% of 320 groups on real returns, and 1% in 2% to 3% (2026-12-26).

TIMING. Row t of a signal is known at t's close. The book it asks for fills at t+1 and earns t+2 (`harness.EXEC_LAG`).
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from scripts.research import montecarlo as mc
from scripts.research.harness import EXEC_LAG

PERIODS = 252
FIELDS = ("team", "reason", "rule", "higher_means_buy", "seen_later_data")


# ---------------------------------------------------------------- what an input adds, fund by fund

def _centred_rank(x):
    """Ranks spread evenly over -0.5..0.5, ties averaged: one wild value cannot become the whole bet."""
    r = pd.Series(x).rank().to_numpy()
    return (r - r.mean()) / max(len(r) - 1, 1)


def _shapes(v, vol):
    """Today's signal as its rank, value, squared rank and cubed rank. Removing the rank alone leaves its curve behind, and today's signal is so strong that
    a made-up input holding a little of it passed as new: on real returns the average null t was +0.39 with the rank alone and +0.03 with all four (2026-12-26).
    The fifth is the signal times each fund's own volatility: without it, an input that was only that passed as new every time returns grew with volatility (review of 2026-12-26)."""
    c, s = _centred_rank(v), v.std()
    return c, np.clip((v - v.mean()) / s, -3, 3) if s > 0 else 0 * c, c * c - (c * c).mean(), c ** 3, c * vol / vol.mean()


def increment(x, base, R, eligible, family, *, start=0, vol_look: int = 63, min_family: int = 3, min_names: int = 8, risk: float = 0.10) -> dict:
    """Daily return of the part of `x` that the signals in `base` do not have. All frames are sessions x funds; `x` and `base` higher = buy.

    Weights minimise the sum of (weight x own vol)^2 with no net position in any family and none along any base signal, bent or straight. They are scaled by their
    own risk over the past `vol_look` sessions to `risk` a year. A row with fewer than `min_names` usable funds, or too few for what is removed, holds nothing.
    Returns pnl (gross), traded (dollars per dollar of capital, on the fill session), W, names, and gaps (held on a session with no return: earns 0, counted)."""
    x, R, ok = np.asarray(x, float), np.asarray(R, float), np.asarray(eligible, bool)
    B, fam = [np.asarray(b, float) for b in base], np.asarray(family)
    if any(a.shape != R.shape for a in (x, ok, *B)) or fam.shape != (R.shape[1],):
        raise ValueError(f"every frame must have the returns' shape {R.shape} and family one entry per fund")
    T, N = R.shape
    r0, W, names = np.nan_to_num(R), np.zeros((T, N)), np.zeros(T, int)
    for t in range(max(start, vol_look), T):
        h = R[t - vol_look + 1:t + 1]
        k = ok[t] & np.isfinite(x[t]) & (np.isfinite(h).sum(0) >= vol_look // 2) & (np.nan_to_num(h).std(0) > 0)     # a price that never moves is not a price
        for b in B:
            k &= np.isfinite(b[t])
        n = np.bincount(fam[k], minlength=fam.max() + 1)
        k &= n[fam] >= min_family
        if k.sum() < min_names:
            continue
        i, H = np.flatnonzero(k), r0[t - vol_look + 1:t + 1][:, k]
        sd = H.std(0, ddof=1)
        raw = sd                                                                # what the fund's own moves are, for the shape that scales with them
        sd = np.maximum(sd, np.quantile(sd, 0.2))                               # a fund that hardly moves must not carry the bet
        D = np.column_stack([*(1.0 * (fam[i] == f) for f in np.unique(fam[i])), *(c for b in B for c in _shapes(b[t, i], raw))]) / sd[:, None]
        if len(i) < D.shape[1] + 4:                                             # too few funds left once all of that is removed
            continue
        y = _centred_rank(x[t, i]) / sd
        e = y - D @ np.linalg.lstsq(D, y, rcond=None)[0]
        if (e ** 2).sum() < 1e-8 * (y ** 2).sum():                              # nothing new: the input is a copy of what we trade
            continue
        w = e / sd
        s = (H @ w).std(ddof=1) * np.sqrt(PERIODS)
        if s > 0:
            W[t, i], names[t] = w * risk / s, len(i)
    held = np.vstack([np.zeros((EXEC_LAG, N)), W[:-EXEC_LAG]])                  # decided on t, earns t+2
    fills = np.vstack([np.zeros((1, N)), np.diff(np.vstack([np.zeros((1, N)), W]), axis=0)[:-1]])
    return dict(pnl=(held * r0).sum(1), traded=np.abs(fills).sum(1), W=W, names=names, gaps=int((~np.isfinite(R) & (held != 0)).sum()))


# ---------------------------------------------------------------- many versions, one bar

def score(P, *, declared: int, floor: int = 40, mean_block: float = 20, world_block: float = 60, worlds: int = 400, reps: int = 400, seed: int = 0) -> pd.DataFrame:
    """One row a version: t, information ratio, p_alone and `p`, the chance that the best of everything declared looks this good by luck.

    `P` is sessions x versions, each from `increment`, on one calendar. `declared` counts every version in the folder; those without a return
    here, and the places up to `floor`, are charged one by one (a union bound, so slightly strict). `streaks` above about 1.5
    means the p cannot be trusted (`montecarlo.streak_ratio`). `floor` exists because the count
    grows: without it the first team to report would face a lower bar than the last."""
    P = pd.DataFrame(P)
    X = P.to_numpy(float)
    V = X.shape[1]
    if declared < V:
        raise ValueError(f"{V} returns but only {declared} versions declared")
    C = mc.draw_counts(len(X), mean_block, max(reps, 1000), seed=seed)
    s = mc.step_down(X, C)
    b = np.maximum(mc.null_best_t(X, worlds=worlds, reps=reps, mean_block=mean_block, world_block=world_block, min_effective=60, seed=seed)[0], 0)
    t = np.where(mc.effective_sessions(X) >= 60, s["t"], -np.inf)
    alone = np.maximum(s["p_alone"], norm.sf(t))
    p = np.minimum(1.0, mc.calibrated(t, b) + (max(declared, floor) - V) * norm.sf(t))
    return pd.DataFrame(dict(t=s["t"], ir=X.mean(0) / X.std(0, ddof=1) * np.sqrt(PERIODS), p_alone=alone, p=p,
                             streaks=np.maximum(mc.streak_ratio(X, 60), mc.streak_ratio(X, 120))), index=P.columns)


def combine(P, *, how: str = "walk", min_train: int = 504, refit: int = 63, prior_ir: float = 0.5):
    """(return of the combination, weights used) from the returns of the inputs, all at equal risk.

    "equal" gives each the same weight on every session. "walk" re-weights every `refit` sessions from returns that ended before the decision: each input's mean is shrunk
    toward the average of all of them, by how noisy it is against a spread of true ratios of `prior_ir`, and none goes below zero. Correlations are shrunk halfway to
    zero. It is equal until `min_train` sessions have passed."""
    if how not in ("equal", "walk"):
        raise ValueError(f"how={how!r}")
    X = P.to_numpy(float) if isinstance(P, pd.DataFrame) else np.asarray(P, float)
    if not np.isfinite(X).all():
        raise ValueError("a missing return")
    T, V = X.shape
    A, w = np.zeros((T, V)), np.full(V, 1.0 / V)
    for t in range(T):
        # the weights that EARN session t are chosen at t-EXEC_LAG's close, so they may read returns through that row and no later
        end = t - EXEC_LAG + 1
        if how == "walk" and end >= min_train and t % refit == 0:
            H = X[:end]
            sd = H.std(0, ddof=1)
            sd = np.where(sd > 0, sd, np.inf)
            z, tau2 = H.mean(0) / sd, prior_ir ** 2 / PERIODS
            m = z.mean() + (z - z.mean()) * tau2 / (tau2 + 1.0 / end)
            c = np.nan_to_num(np.corrcoef(H.T)) if V > 1 else np.ones((1, 1))
            c = 0.5 * c + 0.5 * np.eye(V)
            v = np.clip(np.linalg.solve(c, np.clip(m, 0, None)), 0, None) / sd
            w = v / v.sum() if v.sum() > 0 else np.full(V, 1.0 / V)
        A[t] = w
    return (A * X).sum(1), A


# ---------------------------------------------------------------- one count for every team

def _path(folder, name) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{2,60}", name):
        raise ValueError(f"name {name!r}: small letters, digits, - and _")
    return Path(folder) / f"{name}.json"


def declare(folder, name: str, **what) -> Path:
    """Write one version down before its return is known. One file each, so two teams never overwrite each other. A name is used once: a changed rule is a new version."""
    if set(what) != set(FIELDS) or any(v is None or v == "" for v in what.values()):
        raise ValueError(f"a declaration needs exactly {FIELDS}, none empty")
    if what["higher_means_buy"] is not True:
        raise ValueError("turn the input round so that higher means buy; the direction is part of the declaration")
    f = _path(folder, name)
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "x") as h:                                                     # refuses to overwrite
        json.dump({**what, "name": name, "declared_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}, h, indent=1)
    return f


def submit(folder, name: str, pnl: pd.Series, *, last_allowed) -> Path:
    """File a declared version's daily return. Refuses one that was never declared, was already filed, or runs past `last_allowed`, the end of the choosing period."""
    f = _path(folder, name)
    if not f.exists():
        raise ValueError(f"{name} was not declared before its return was computed")
    if not isinstance(pnl.index, pd.DatetimeIndex) or not pnl.index.is_monotonic_increasing or pnl.index.has_duplicates or not np.isfinite(pnl).all():
        raise ValueError("need one finite return a session, in date order")
    if pnl.index[-1] > pd.Timestamp(last_allowed):
        raise ValueError(f"the return runs to {pnl.index[-1].date()}, past the choosing period's end {last_allowed}")
    out = f.with_suffix(".csv")
    with open(out, "x") as h:
        pnl.rename("pnl").rename_axis("date").to_csv(h)
    return out


def load(folder) -> tuple[pd.DataFrame, list[str]]:
    """(returns of every filed version, names of every declared one). Versions on different calendars raise: their t-values are not comparable."""
    names = sorted(f.stem for f in Path(folder).glob("*.json"))
    got = {n: pd.read_csv(Path(folder) / f"{n}.csv", index_col="date", parse_dates=True)["pnl"] for n in names if (Path(folder) / f"{n}.csv").exists()}
    if got:
        first = next(iter(got.values())).index
        bad = [n for n, s in got.items() if not s.index.equals(first)]
        if bad:
            raise ValueError(f"not on the same sessions as the first version: {bad}")
    return pd.DataFrame(got), names
