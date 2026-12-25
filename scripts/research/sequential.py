"""Has a strategy stopped working, or is it unlucky? Sequential alarms on a daily record.

WHY THIS FILE EXISTS (2026-12-24). The desk's loss limits cap damage; they do not detect a dead
edge. Reading a P&L "when it looks bad" is worse: looked at every day, a t-test at 5% rejects a
healthy strategy far more often than 5% of the time. An alarm that is watched daily needs a level
set for daily watching.

THE METHOD, from quality control. Standardise the daily number x. Healthy, its mean is m > 0;
broken, from an unknown day on, it is 0. Page's CUSUM adds up the evidence for "broken" and never
lets good history bank credit against it:
    S_t = max(0, S_{t-1} + m^2/2 - m x_t),   alarm when S_t > level.
The increment is the log likelihood ratio of N(0,1) against N(m,1). Among rules with the same
average time to a false alarm, CUSUM has the smallest worst-case expected delay for independent
data with known m (Lorden 1971 asymptotically, Moustakides 1986 exactly [S: as credited in Banerjee and
Veeravalli, "Quickest Change Detection", arXiv 1210.5552; the two papers were not re-read]). Our data are
neither, which is why the level comes from resampled blocks of the record and not from theory.
Delay grows like 1/m^2: halving the noise in the monitored number quarters the wait. Choosing a
cleaner number is worth more than choosing a cleverer alarm.

WHAT THE CALLER OWNS. The levels are only as honest as the healthy record they are set on. If that
record is a backtest it flatters the strategy. Passing a smaller `mean` to `cusum` does NOT correct for
that, because the level still comes from the healthy paths: weaken the paths themselves with
`shrink_edge` before `level_for`, or the promised false-alarm share is too low. Nothing here is a
default the caller could miss: block, mean and false-alarm share must all be given.

LOOKAHEAD. `standardise` divides day t by a volatility that ends at t-1. Nothing else looks at
more than the rows it is given.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NEVER = np.iinfo(np.int64).max


def _paths(z) -> np.ndarray:
    a = np.atleast_2d(np.asarray(z, dtype=float))
    if a.ndim != 2 or a.shape[1] == 0:
        raise ValueError(f"need paths x sessions, got shape {a.shape}")
    if not np.isfinite(a).all():
        raise ValueError(f"{int((~np.isfinite(a)).sum())} values are missing; a gap is not a zero return")
    return a


def standardise(x: pd.Series, window: int, min_periods: int) -> pd.Series:
    """x_t over the volatility of the `window` rows ending at t-1. Leading rows without one are dropped."""
    x = x.astype(float)
    bad = ~np.isfinite(x)
    if bad.any():
        raise ValueError(f"{x.name}: {int(bad.sum())} missing or infinite values, first {x.index[bad][0]}")
    if not (x.index.is_monotonic_increasing and x.index.is_unique):
        raise ValueError(f"{x.name}: the index must be sorted with no date twice, or 'the day before' is not the day before")
    vol = x.rolling(window, min_periods=min_periods).std().shift(1)
    if (vol == 0).any():
        raise ValueError(f"{x.name}: zero volatility at {vol.index[vol == 0][0]}; drop the sessions with no position first")
    return (x / vol).dropna()


def block_paths(z, *, n_paths: int, length: int, block: int, seed: int) -> np.ndarray:
    """Circular block resamples of the ROWS of z (one column or several, kept together).
    Shape (n_paths, length) for one column, (n_paths, length, k) for k."""
    a = np.asarray(z, dtype=float)
    if not np.isfinite(a).all():
        raise ValueError("z holds missing values")
    if not 1 <= block <= len(a):
        raise ValueError(f"block must be between 1 and {len(a)}, got {block}")
    rng = np.random.default_rng(seed)
    start = rng.integers(0, len(a), (n_paths, -(-length // block)))
    return a[((start[:, :, None] + np.arange(block)) % len(a)).reshape(n_paths, -1)[:, :length]]


def shrink_edge(paths: np.ndarray, record, keep: float) -> np.ndarray:
    """The same paths with only the share `keep` of the record's mean left: 1 is the record, 0 is a dead edge.
    `record` is what the paths were drawn from; the noise is untouched."""
    if not 0 <= keep <= 1:
        raise ValueError(f"keep must be in [0, 1], got {keep}")
    return paths - (1 - keep) * np.asarray(record, dtype=float).mean(axis=0)


def cusum(z, mean: float) -> np.ndarray:
    """The statistic S on every session. `mean` is the healthy daily mean of z, in volatilities."""
    if not mean > 0:
        raise ValueError(f"the healthy mean must be positive, got {mean}: with no edge there is nothing to lose")
    a = _paths(z)
    s, out = np.zeros(len(a)), np.empty_like(a)
    for t in range(a.shape[1]):
        s = np.maximum(0.0, s + mean * mean / 2 - mean * a[:, t])
        out[:, t] = s
    return out


def loss_from_peak(z) -> np.ndarray:
    """The rule in use, on the same footing: the fall from the running peak, the start counting as a peak."""
    c = np.cumsum(_paths(z), axis=1)
    return np.maximum(np.maximum.accumulate(c, axis=1), 0.0) - c


def level_for(stat_healthy: np.ndarray, false_alarm: float) -> float:
    """The level a share `false_alarm` of healthy paths passes AT ANY TIME within the path length."""
    if not 0 < false_alarm < 1:
        raise ValueError(f"false_alarm must be in (0, 1), got {false_alarm}")
    return float(np.quantile(_paths(stat_healthy).max(axis=1), 1 - false_alarm))


def first_alarm(stat: np.ndarray, level: float) -> np.ndarray:
    """Sessions to the first alarm on each path, counted from 1; NEVER if none."""
    hit = _paths(stat) > level                       # raises on a missing value, which would compare False and read as healthy
    if not np.isfinite(level):
        raise ValueError(f"the level is {level}")
    return np.where(hit.any(axis=1), hit.argmax(axis=1) + 1, NEVER)
