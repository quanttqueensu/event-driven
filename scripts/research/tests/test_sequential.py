"""Synthetic checks of scripts/research/sequential.py. They test the alarm, never the market."""
import numpy as np
import pandas as pd
import pytest

from scripts.research import sequential as sq

M = 0.10                                    # a daily mean of 0.10 volatilities: a Sharpe of 1.6


def _z(mean, n=1500, t=756, seed=0):
    return np.random.default_rng(seed).standard_normal((n, t)) + mean


def test_cusum_matches_the_recursion_by_hand():
    z = np.array([[1.0, -2.0, -1.0, 5.0]])
    s, want = 0.0, []
    for x in z[0]:
        s = max(0.0, s + 0.5**2 / 2 - 0.5 * x)
        want.append(s)
    assert np.allclose(sq.cusum(z, 0.5)[0], want)


def test_loss_from_peak_counts_the_start_as_a_peak():
    assert np.allclose(sq.loss_from_peak([[-1.0, 0.5, 2.0, -3.0]])[0], [1.0, 0.5, 0.0, 3.0])


@pytest.mark.parametrize("stat", [lambda z: sq.cusum(z, M), sq.loss_from_peak])
def test_level_holds_the_false_alarm_share_on_fresh_paths(stat):
    level = sq.level_for(stat(_z(M, seed=1)), 0.10)
    share = (sq.first_alarm(stat(_z(M, seed=2)), level) != sq.NEVER).mean()
    assert 0.07 < share < 0.13


def test_a_cleaner_number_is_caught_sooner():
    """The reason to monitor the cleaner of two numbers: twice the mean, far less than half the wait."""
    wait = []
    for m in (0.08, 0.16):
        level = sq.level_for(sq.cusum(_z(m, seed=3), m), 0.10)
        wait.append(np.median(sq.first_alarm(sq.cusum(_z(0.0, seed=4), m), level)))
    assert wait[1] < 0.5 * wait[0]


def test_cusum_banks_no_credit_from_a_good_run():
    """After a long good run the alarm is as quick as from a fresh start (up to where S sits, which is near 0)."""
    bad = np.full(200, -0.5)
    fresh = sq.first_alarm(sq.cusum(bad[None], M), 3.0)[0]
    after = sq.first_alarm(sq.cusum(np.r_[np.full(500, 1.0), bad][None], M), 3.0)[0] - 500
    assert after == fresh


def test_standardise_uses_volatility_through_the_day_before():
    x = pd.Series(np.random.default_rng(5).standard_normal(200), name="x")
    y = x.copy()
    y.iloc[150] = 50.0
    a, b = sq.standardise(x, 63, 40), sq.standardise(y, 63, 40)
    assert np.allclose(a.loc[:149], b.loc[:149])
    assert np.isclose(b.loc[150] / 50.0, a.loc[150] / x.loc[150])     # the shock does not scale itself
    assert not np.isclose(a.loc[151], b.loc[151])


def test_block_paths_keep_rows_together_and_days_in_order():
    z = np.column_stack([np.arange(100.0), np.arange(100.0) + 1000])
    p = sq.block_paths(z, n_paths=5, length=47, block=10, seed=0)
    assert p.shape == (5, 47, 2)
    assert np.allclose(p[:, :, 1] - p[:, :, 0], 1000)
    step = np.diff(p[:, :10, 0], axis=1) % 100
    assert np.allclose(step, 1)


def test_a_flattering_record_breaks_the_promise_unless_the_paths_are_shrunk():
    """The trap: a level set on the full backtest edge alarms far too often when the true edge is half of it."""
    record = np.random.default_rng(6).standard_normal(4000) + 2 * M
    paths = sq.block_paths(record, n_paths=1500, length=756, block=1, seed=7)
    truth = sq.cusum(sq.shrink_edge(sq.block_paths(record, n_paths=1500, length=756, block=1, seed=8), record, 0.5), M)
    naive = sq.level_for(sq.cusum(paths, M), 0.10)
    honest = sq.level_for(sq.cusum(sq.shrink_edge(paths, record, 0.5), M), 0.10)
    assert (sq.first_alarm(truth, naive) != sq.NEVER).mean() > 0.25
    assert 0.07 < (sq.first_alarm(truth, honest) != sq.NEVER).mean() < 0.13


@pytest.mark.parametrize("call", [
    lambda: sq.first_alarm(np.array([[0.1, np.nan]]), 1.0),
    lambda: sq.first_alarm(np.array([[0.1]]), np.nan),
    lambda: sq.level_for(np.array([[0.1, np.nan]]), 0.1),
    lambda: sq.shrink_edge(np.zeros((2, 2)), [1.0], 1.5),
    lambda: sq.standardise(pd.Series([1.0, np.inf, 2.0, 3.0], name="x"), 2, 2),
    lambda: sq.standardise(pd.Series([1.0, 2.0, 3.0], index=[2, 1, 3], name="x"), 2, 2),
    lambda: sq.cusum([[0.1, np.nan]], M),
    lambda: sq.cusum([[0.1]], 0.0),
    lambda: sq.level_for(np.zeros((2, 2)), 0.0),
    lambda: sq.block_paths(np.arange(5.0), n_paths=1, length=5, block=6, seed=0),
    lambda: sq.standardise(pd.Series([1.0, np.nan, 2.0], name="x"), 2, 2),
    lambda: sq.standardise(pd.Series([0.0] * 10, name="x"), 3, 3),
])
def test_bad_input_raises(call):
    with pytest.raises(ValueError):
        call()
