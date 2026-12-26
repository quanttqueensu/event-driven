"""Monte Carlo breadth before a shadow book: thousands of versions of a rule, thousands of resampled histories, a few finalists.

WHY THIS FILE EXISTS (team lead, 2026-12-24: "monte carlo simulation level of breadth in shadow books"). A live shadow book gains one
session a day, so it cannot tell many versions apart within a useful time, and every version added makes that harder. Breadth therefore belongs
offline, where a history can be redrawn thousands of times, and only a few finalists go on to a shadow book. This module is the offline step.

WHAT IS RESAMPLED, AND WHAT IS NOT. Whole sessions are redrawn in blocks (`inference.stationary_bootstrap_indices`), and every version sees the same
draw. That keeps funds' shared moves, the versions' likeness to each other, and streaks up to about the block length. Decisions are not
re-made on invented prices: redrawing prices would erase the slow return of a discount to its norm, which is the thing being traded, and would
show that no version works. So the histories answer "how much of this ranking is luck", not "what if the market behaved in a new way". `with_stress`
adds the second question in the one honest form available, a repeat of a crash that happened.

THE CORRECTION FOR LOOKING AT MANY. `step_down` compares each version with the best of ALL versions in the same redrawn history after every version's
own average is removed (White 2000; Romano & Wolf 2005, step-down). Near-copies then cost little, where 5% divided by the count
would charge full price for each. Every version anybody looked at must be a column, dead ones included.

LIMITS. The test is fooled by losses that are rare and large and did not happen in the sample, so exposure limits
are a separate condition and `false_winner_rate` measures the error on the caller's own data. A pass here is permission to simulate forward,
never evidence that a book makes money.
"""
from __future__ import annotations

import numpy as np

from scripts.research.inference import stationary_bootstrap_indices

PERIODS = 252


def _matrix(D) -> np.ndarray:
    X = np.asarray(D, dtype=float)
    if X.ndim != 2 or X.shape[0] < 60:
        raise ValueError(f"need a (sessions, versions) array of at least 60 sessions, got shape {X.shape}")
    if not np.isfinite(X).all():
        raise ValueError("a missing or infinite value; a gap is not a zero, so remove the session for every version or fix the input")
    return X


def draw_counts(n: int, mean_block: float, reps: int, *, seed: int) -> np.ndarray:
    """(reps, n): how often each session appears in each redrawn history. A mean over a history is then one matrix product for all versions."""
    out = np.empty((reps, n), dtype=np.float32)
    i = 0
    for idx in stationary_bootstrap_indices(n, mean_block, reps, seed=seed, chunk=500):
        for row in idx:
            out[i] = np.bincount(row, minlength=n)
            i += 1
    return out


def equal_risk(net, parent):
    """(scaled, scale): each version scaled to the parent's volatility over the sessions given. Without it more leverage looks like skill.
    Pass only the choosing period; a scale read on later data is a look at later data."""
    X, y = _matrix(net), np.asarray(parent, dtype=float)
    sd = X.std(0, ddof=1)
    if y.shape != (len(X),) or not np.isfinite(y).all() or y.std() == 0:
        raise ValueError("the parent must be one finite, non-constant series on the same sessions")
    if (sd == 0).any():
        raise ValueError(f"{int((sd == 0).sum())} version(s) never earn or lose anything; drop them and still count them")
    k = y.std(ddof=1) / sd
    return X * k, k


def step_down(D, counts, *, alpha: float = 0.05) -> dict:
    """One-sided test that each column's mean is above zero, corrected for all columns.

    t        mean over its standard error, the error taken from the redrawn histories, so it includes streaks
    p_alone  the p-value a reader would quote who did not know about the other versions
    p        corrected for every column (Romano-Wolf step-down); `win` is p <= alpha
    crit     the t the best version had to beat; `above_zero` is the share of redrawn histories in which the version still gains"""
    X, C = _matrix(D), np.asarray(counts)
    n, V = X.shape
    if C.ndim != 2 or C.shape[1] != n or not np.allclose(C[0].sum(), n):
        raise ValueError(f"counts must be (reps, {n}) from draw_counts on the same sessions")
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    m = X.mean(0)
    Z = (C @ (X - m).astype(np.float32)).astype(float) / n                    # redrawn mean less the true mean, every version on the same draw
    se = Z.std(0, ddof=1)
    flat = se <= 1e-12
    se = np.where(flat, np.inf, se)                                           # a copy of the parent: t = 0, never a winner
    t, Z = m / se, Z / se
    order = np.argsort(-t, kind="stable")
    p, B, best = np.empty(V), len(C), np.full(len(C), -np.inf)
    for v in order[::-1]:                                                      # from the weakest up, `best` is the max over it and all weaker ones
        best = np.maximum(best, Z[:, v])
        p[v] = (1 + (best >= t[v]).sum()) / (B + 1)
    p[order] = np.maximum.accumulate(p[order])
    return dict(t=t, p=p, p_alone=(1 + (Z >= t).sum(0)) / (B + 1), win=(p <= alpha) & ~flat, crit=float(np.quantile(Z.max(1), 1 - alpha)),
                above_zero=(Z * np.where(flat, 0, se) + m > 0).mean(0), annual=m * PERIODS, se_annual=np.where(flat, 0, se) * PERIODS)


def shuffle_rows(n: int, reps: int, *, seed: int, gap: int) -> np.ndarray:
    """(n, reps) row numbers for the shuffled-signal control: control j reads its signal `s_j` sessions away, wrapping round, with s_j at least
    `gap` from zero. Moving the whole panel in time keeps the signal's spread, persistence and turnover and the likeness between funds, and
    removes only its timing. A rule that profits from how it is built, rather than from what it knows, profits here too.
    `gap` must be longer than the signal's own look-back plus the execution lag. With a shorter one a control reads a later row whose window holds
    the very return being earned, which biases the control (found in review, 2026-12-24: -10.7% a year on random walks)."""
    if n < 4 * gap:
        raise ValueError(f"{n} sessions are too few to move a signal by at least {gap} and still differ")
    s = np.random.default_rng(seed).integers(gap, n - gap, size=reps, endpoint=True)
    return (np.arange(n)[:, None] + s[None]) % n


def beats_shuffled(real: float, control) -> float:
    """p-value of the real rule's result among its shuffled copies: the share that did at least as well, the real one counted.

    READ IT AS A SCREEN, NOT AS A PRECISE P-VALUE. All copies earn the same one history of returns, so they are less varied than fresh worlds. On 120
    synthetic panels with no edge (2026-12-25) the real rule passed at 5% in 8% of them and beat all 99 copies in 6%, not 1%."""
    c = np.asarray(control, dtype=float)
    if not np.isfinite(c).all() or not np.isfinite(real) or len(c) < 99:
        raise ValueError("need a finite result and at least 99 finite controls")
    return float((1 + (c >= real).sum()) / (len(c) + 1))


def neighbours(rows: list[dict], levels: dict) -> list[list[int]]:
    """For each version, the versions one step away in exactly one setting. A setting not in `levels` (its values in order) is a category,
    and any other value is one step."""
    keys = list(rows[0])
    at = {tuple(r[k] for k in keys): i for i, r in enumerate(rows)}             # by value: 1 and 1.0 are the same setting
    vals = {k: levels.get(k) or sorted({r[k] for r in rows}, key=str) for k in keys}
    out = []
    for r in rows:
        hit = []
        for k in keys:
            if r[k] not in vals[k]:
                raise ValueError(f"{k}={r[k]!r} is not among its levels {vals[k]}")
            i = vals[k].index(r[k])
            for u in ((i - 1, i + 1) if k in levels else [j for j in range(len(vals[k])) if j != i]):
                if 0 <= u < len(vals[k]):
                    j = at.get(tuple(vals[k][u] if q == k else r[q] for q in keys))
                    if j is not None:
                        hit.append(j)
        out.append(hit)
    return out


def worst_run(X, days: int = 5) -> np.ndarray:
    """The worst sum of `days` sessions in a row, per column."""
    c = np.vstack([np.zeros((1, np.shape(X)[1])), np.cumsum(X, 0)])
    return (c[days:] - c[:-days]).min(0)


def pick(order, D, *, most: int, max_corr: float = 0.95) -> list[int]:
    """The first `most` versions in `order`, leaving out any whose difference from the parent moves with one already taken by more than
    `max_corr`. A near-copy takes a shadow book's place and teaches nothing."""
    X, got = _matrix(D), []
    for v in order:
        if len(got) == most:
            break
        if all(abs(np.corrcoef(X[:, v], X[:, g])[0, 1]) < max_corr for g in got):
            got.append(int(v))
    return got


def with_stress(x, stress, reps: int, *, horizon: int = PERIODS, mean_block: float = 20, seed: int = 0) -> dict:
    """Range of outcomes for one series over `horizon` sessions. `stress` (or None) is a run of sessions, such as March 2020, laid whole over a
    random place in every history. Returns arrays over the histories: total, deepest fall from a peak, worst five sessions."""
    x = np.asarray(x, dtype=float)
    if x.ndim != 1 or not np.isfinite(x).all() or len(x) < horizon:
        raise ValueError(f"need one finite series of at least {horizon} sessions")
    s = None if stress is None else np.asarray(stress, dtype=float)
    if s is not None and (not np.isfinite(s).all() or not 0 < len(s) <= horizon):
        raise ValueError("the stress run must be finite and fit inside the horizon")
    rng, tot, dd, w5 = np.random.default_rng([seed, 1]), [], [], []
    for idx in stationary_bootstrap_indices(len(x), mean_block, reps, seed=seed, chunk=500):
        P = x[idx[:, :horizon]]
        if s is not None:
            for row, at in zip(P, rng.integers(0, horizon - len(s), size=len(P), endpoint=True)):
                row[at:at + len(s)] = s
        c = np.hstack([np.zeros((len(P), 1)), np.cumsum(P, 1)])               # simple sums: the desk's books are sized to a fixed capital
        tot.append(c[:, -1]), dd.append((c - np.maximum.accumulate(c, 1)).min(1)), w5.append((c[:, 5:] - c[:, :-5]).min(1))
    return dict(total=np.concatenate(tot), fall=np.concatenate(dd), worst5=np.concatenate(w5))


def effective_sessions(D) -> np.ndarray:
    """How many sessions really carry each column's variation: (sum of squares)^2 / sum of fourth powers, about a third of the sessions for a normal series
    and close to one when a single session is all there is. A version that differs from its parent on a handful of days can show a
    huge t in a history that missed its one bad day, so below a floor it is not judged, however good it looks."""
    X = _matrix(D)
    X = X - X.mean(0)
    q = (X ** 4).sum(0)
    return np.divide((X ** 2).sum(0) ** 2, q, out=np.zeros(X.shape[1]), where=q > 0)


def null_best_t(D, *, worlds: int, reps: int, mean_block: float, world_block: float, min_effective: float, edge=None, seed: int = 0):
    """(best t of any version without an edge, best t of any with one), one value per world. Every version's average is removed, so nothing works
    by construction; each world is a redrawn history, tested as the real one with its own redrawn error. `edge` (per version, per session) plants true gains.

    WHY IT IS NEEDED. On real book differences, which are lumpy and calm for long stretches, `step_down` alone named a false winner in about a
    fifth of such worlds and not the 5% it promises (2026-12-25). `min_effective` is the floor on `effective_sessions` in each world, and the
    caller must hold the real versions to the same one. `calibrated` reads the bar from these worlds instead. `world_block` is its
    own argument and should be longer than `mean_block`: worlds redrawn in the test's own blocks cannot show that those blocks are too short."""
    X = _matrix(D)
    if world_block < mean_block:
        raise ValueError(f"worlds in blocks of {world_block} cannot check a test in blocks of {mean_block}")
    X = X - X.mean(0)
    e = np.zeros(X.shape[1]) if edge is None else np.asarray(edge, dtype=float)
    n, C, best = len(X), draw_counts(len(X), mean_block, reps, seed=seed + 1), []
    for idx in stationary_bootstrap_indices(n, world_block, worlds, seed=seed, chunk=1):
        Y = X[idx[0]] + e
        m = Y.mean(0)
        se = ((C @ (Y - m).astype(np.float32)).astype(float) / n).std(0, ddof=1)
        t = np.divide(m, se, out=np.zeros_like(m), where=(se > 1e-12) & (effective_sessions(Y) >= min_effective))
        best.append([t[g].max() if g.any() else -np.inf for g in (e <= 0, e > 0)])
    return tuple(np.array(best).T)


def streak_ratio(D, span: int = 60) -> np.ndarray:
    """Variance of each column's `span`-session sums over what independent sessions would give: about 1 without streaks. THE LIMIT OF THIS MODULE: gains and losses that
    run in streaks of about 60 sessions make `calibrated` name a false winner in 21% to 35% of worlds, even with 250-session world blocks, because one
    history holds too few streaks to measure (independent review, 2026-12-26). Above about 1.5 at 60 or 120 sessions, do not trust the 5%."""
    X = _matrix(D)
    if len(X) < 5 * span:
        raise ValueError(f"{len(X)} sessions are too few to look for streaks of {span}")
    X = X - X.mean(0)
    c = np.vstack([np.zeros((1, X.shape[1])), np.cumsum(X, 0)])
    v = ((c[span:] - c[:-span]) ** 2).mean(0) / (span * (1 - span / len(X)))    # overlapping sums of a series whose own mean was removed
    return np.divide(v, (X ** 2).mean(0), out=np.full(X.shape[1], np.nan), where=X.std(0) > 0)


def calibrated(t, null) -> np.ndarray:
    """p-value of each t against the best t in worlds where nothing works. This is the number the 5% bar reads. One step, so slightly strict."""
    b = np.asarray(null, dtype=float)
    if len(b) < 99 or not np.isfinite(b).all():
        raise ValueError("need the best t of at least 99 worlds")
    return (1 + (b[None] >= np.asarray(t, dtype=float)[:, None]).sum(1)) / (len(b) + 1)


def false_winner_rate(D, *, worlds: int, reps: int, mean_block: float, world_block: float, min_effective: float = 0, alpha: float = 0.05, bar=None, edge=None, seed: int = 0) -> dict:
    """`false`: share of worlds in which a version that is not better wins; `found`: share in which a truly better one does. `bar` is the t to beat; None is
    `step_down`'s own bar on the data given. To check a calibrated bar, take it from other seeds."""
    if bar is None:
        X = _matrix(D)
        bar = step_down(X - X.mean(0), draw_counts(len(X), mean_block, reps, seed=seed + 1), alpha=alpha)["crit"]
    no, yes = null_best_t(D, worlds=worlds, reps=reps, mean_block=mean_block, world_block=world_block, min_effective=min_effective,
                          edge=edge, seed=seed)
    return dict(false=float((no >= bar).mean()), found=float((yes >= bar).mean()), worlds=worlds, bar=float(bar))
