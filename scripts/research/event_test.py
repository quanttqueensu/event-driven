"""One test for event trades: few events, many of them on the same dates.

WHY THIS FILE EXISTS (2026-12-26). Fifty trades on eight dates are closer to eight observations than to fifty, because whatever moved the market that week moved
them all. A t-value that treats them as fifty finds winners in noise. Here the unit is the CLUSTER: events whose holding windows touch are one draw. The
p-value comes from turning whole clusters round at random (wild cluster bootstrap with the null imposed), which needs no long daily
record and no bell curve, and the same turns are used for every version, so versions built from the same trades are not counted as strangers.

WHAT IT CANNOT DO. With few clusters no method finds a modest edge: `detectable` says how large it must be, and it should be read BEFORE any return is. A rare
large loss that the sample happens to miss fools the p-value badly: with a 20% loss on one date in twenty, worthless trades passed at 5% in 50% of samples of 15 dates
and 25% of 60 (2026-12-26). So `crash_loss` is asked for, argued from what the trade is, and `after_crash` is the number to believe.

READ `verdict`. The crash allowance, not the p-value, decides most small samples: with a possible 20% loss never seen, 30 dates need a mean of 2.2% an event and
150 need 0.41%. So a version that misses is "cannot tell" unless even its best case is not worth having. It is never "no edge" just because the sample was short: a trade that wins big once in twenty
looks worthless until the win comes, so "no edge" also needs `big_win`, the most one event could make (review of 2026-12-26: 47% of such samples of 15 dates were called "no edge").
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import chi2, norm

MIN_CLUSTERS = 12
ALPHA = 0.05


def _unseen(n_clusters, seen=0):
    """The largest share of clusters that could be crashes, at 95% confidence, when `seen` of them were."""
    return np.minimum(1.0, chi2.ppf(0.95, 2 * seen + 2) / 2 / n_clusters)


def clusters(dates, hold: int, calendar) -> np.ndarray:
    """Cluster number of each event. `hold` is the sessions from the decision to the exit; two events whose spans touch, directly or through others, share one."""
    cal = pd.DatetimeIndex(calendar)
    at = cal.get_indexer(pd.DatetimeIndex(dates))
    if (at < 0).any():
        raise ValueError(f"{int((at < 0).sum())} events are not on a session of the calendar")
    if hold < 1:
        raise ValueError("hold must be at least one session")
    order = np.argsort(at, kind="stable")
    new = np.r_[False, np.diff(at[order]) > hold]
    out = np.empty(len(at), int)
    out[order] = np.cumsum(new)
    return out


def _t(S, n):
    """Mean over its cluster-robust error. S (..., clusters) sums, n (clusters) event counts."""
    N, C = n.sum(), len(n)
    m = S.sum(-1) / N
    v = ((S - n * m[..., None]) ** 2).sum(-1) * C / (C - 1)
    return m, np.divide(m * N, np.sqrt(v), out=np.zeros_like(m), where=v > 0)


def _se(S, n):
    """Cluster-robust error of the mean of one version."""
    return np.sqrt(((S - n * S.sum() / n.sum()) ** 2).sum() * len(n) / (len(n) - 1)) / n.sum()


def _best_case(S, n, win) -> float:
    """The crash line turned round: the top of the mean's range, plus the wins that a sample this short could have missed."""
    k = int((S / n >= win / 2).sum())
    top = S.sum() / n.sum() + norm.isf(ALPHA) * _se(S, n)
    return float(top + max(0.0, _unseen(len(n), k) - k / len(n)) * max(0.0, win - top))


def _verdict(r, worth) -> str:
    if r.clusters < MIN_CLUSTERS:
        return "cannot tell: too few dates"
    if r.even_clusters < MIN_CLUSTERS:
        return "cannot tell: a few dates hold most of the events"
    if r.best_case <= worth:
        return "no edge"
    if r.p > ALPHA:
        return "cannot tell: could be luck"
    if r.after_crash <= 0:
        return "cannot tell: too few dates to rule out the crash"
    return "pass" if r.without_best5 > 0 else "cannot tell: five trades made it"


def test_events(E: pd.DataFrame, *, declared: int, crash_loss: float, worth: float = 0.0, big_win: float | None = None, reps: int = 4999, seed: int = 0) -> pd.DataFrame:
    """One row a version. `E` has version, date, cluster, ret: one row an event, `ret` its return after costs and less its matched benchmark, higher = we made money.

    p_alone  chance of a mean this good if the event did nothing, for this version read by itself
    p        corrected for everything declared; versions declared but not sent here are charged one by one
    without_best5  the mean without the five best events: an edge that lives in five trades is a story about five trades
    after_crash  the mean if a loss of `crash_loss` an event (a positive fraction, the worst this trade can plausibly do) struck as often as 95% confidence allows,
                 given how often half of it or more was seen: 3 more clusters if never, 3.7 more if once. At or below zero, the sample is too short to call the trade profitable, whatever p says
    dates_needed  clusters at which this same mean would clear the crash line, had no crash been seen; infinite when the mean is not positive
    even_clusters  how many equal clusters the sample is worth. One date holding a third of all events makes 60 clusters worth about 9, and then the p-value is too kind
    best_case  the highest mean the sample still allows, at 95% confidence, if wins of `big_win` struck as often as `after_crash` lets losses strike. NaN without `big_win`
    verdict  "pass" needs p, after_crash and without_best5 together, on at least 12 even clusters. "no edge" needs best_case at or below `worth`, the smallest mean an event
             you would trade for (0 unless you say). Without `big_win` it is never said. Everything else is "cannot tell", with the reason
    A version with fewer than 12 clusters gets p = NaN: not a fail, it cannot be judged."""
    if not np.isfinite(worth) or worth < 0:
        raise ValueError("worth is the smallest mean return an event you would trade for, 0 or more")
    if big_win is not None and not (np.isfinite(big_win) and big_win > 0):
        raise ValueError("big_win is the most one event could make, a positive fraction of the position")
    if not 0 < crash_loss <= 10:
        raise ValueError("crash_loss is a positive fraction of the position, such as 0.2 for a 20% loss")
    need = {"version", "date", "cluster", "ret"}
    if need - set(E):
        raise ValueError(f"missing columns {sorted(need - set(E))}")
    if E[list(need)].isna().any().any() or not np.isfinite(E.ret).all():
        raise ValueError("an event has no return; count it by name and say why it is missing, never drop it here")
    if (E.groupby("date")["cluster"].nunique() > 1).any():
        raise ValueError("one date sits in two clusters; number clusters once, over every version's events together")
    V = list(E.version.unique())
    if declared < len(V):
        raise ValueError(f"{len(V)} versions here but only {declared} declared")
    ids = np.sort(E.cluster.unique())
    flip = np.random.default_rng(seed).choice([-1.0, 1.0], size=(reps, len(ids)))
    rows, best = [], np.full(reps, -np.inf)
    for v in V:
        g = E[E.version == v]
        s = g.groupby("cluster")["ret"].agg(["sum", "size"])
        S, n = s["sum"].to_numpy(), s["size"].to_numpy(float)
        judged = len(n) >= MIN_CLUSTERS
        k = int((S / n <= -crash_loss / 2).sum())                               # crashes already in the sample
        m, t = _t(S[None], n) if len(n) > 1 else (np.array([S.sum() / n.sum()]), np.array([np.nan]))
        star = _t(flip[:, np.searchsorted(ids, s.index.to_numpy())] * S, n)[1] if judged else None
        if judged:
            best = np.maximum(best, star)
        o = np.sort(g.ret.to_numpy())
        rows.append(dict(version=v, events=len(g), clusters=len(n), mean=m[0], t=t[0], without_best5=o[:-5].mean() if len(o) > 5 else np.nan, worst=o[0],
                         after_crash=m[0] - max(0.0, _unseen(len(n), k) - k / len(n)) * (crash_loss + m[0]),
                         dates_needed=np.ceil(_unseen(1e9) * 1e9 * (crash_loss + m[0]) / m[0]) if m[0] > 0 else np.inf,
                         even_clusters=n.sum() ** 2 / (n ** 2).sum(), best_case=_best_case(S, n, big_win) if judged and big_win is not None else np.nan,
                         p_alone=(1 + (star >= t[0]).sum()) / (reps + 1) if judged else np.nan))
    R = pd.DataFrame(rows).set_index("version")
    joint = np.array([(1 + (best >= t).sum()) / (reps + 1) for t in R.t])
    R["p"] = np.where(R.p_alone.isna(), np.nan, np.minimum(1.0, np.maximum(joint, R.p_alone) + (declared - len(V)) * R.p_alone))
    R["verdict"] = [_verdict(r, worth) for r in R.itertuples()]
    return R


test_events.__test__ = False                    # a function under test, not a test


def detectable(n_clusters: int, per_cluster: float, sd: float, within: float, *, declared: int, crash_loss: float, power: float = 0.8, alpha: float = ALPHA) -> float:
    """The mean return per event that would be found with chance `power`. `sd` is one event's standard deviation, `within` the correlation between two events
    of one cluster. It must clear both the p-value and the crash line of `test_events`, with no crash seen; the crash line is usually the higher. Uses the normal curve, so it is a little hopeful below about 30 clusters."""
    if n_clusters < MIN_CLUSTERS:
        return float("inf")
    if not 0 <= within <= 1 or sd <= 0 or per_cluster < 1 or declared < 1 or not 0 < crash_loss <= 10:
        raise ValueError("within in 0..1, sd above 0, crash_loss a positive fraction, at least one event a cluster and one version")
    se = sd * np.sqrt((1 + (per_cluster - 1) * within) / (per_cluster * n_clusters))
    q = _unseen(n_clusters)
    return float(max(norm.isf(alpha / declared) * se, q * crash_loss / (1 - q)) + norm.isf(1 - power) * se)


def against_placebo(real: float, placebo) -> float:
    """Share of placebo runs (the same rule on the same names at dates with no event) that did at least as well, the real one counted."""
    x = np.asarray(placebo, float)
    if len(x) < 99 or not np.isfinite(x).all() or not np.isfinite(real):
        raise ValueError("need at least 99 finite placebo means")
    return float((1 + (x >= real).sum()) / (len(x) + 1))
