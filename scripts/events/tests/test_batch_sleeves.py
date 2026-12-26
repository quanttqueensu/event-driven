"""The dated-event replay on hand-built calendars."""
import numpy as np
import pytest

from scripts.events import batch_sleeves as bs

S, N = 30, 12
EXD = dict(lo=1, hi=3, long="rest", cap=0.10, min_yield=0.0)
TR = dict(lo=1, hi=3, by="count", cap=0.10, min_trusts=1, hedge=0.0)


def one(row, col, v=1.0):
    e = np.zeros((S, N))
    e[row, col] = v
    return e


def test_the_three_sessions_after_an_ex_date_are_short_and_the_cap_holds():
    W, g = bs.exdate_targets(one(10, 2) > 0, np.ones((S, N), bool), EXD)
    assert np.flatnonzero(W[:, 2] < 0).tolist() == [11, 12, 13] and W[11, 2] == -0.10
    assert np.allclose(W.sum(1), 0) and (W[14] == 0).all() and (g == 0).all()


def test_the_etf_leg_and_the_before_leg():
    ex, ok = one(10, 2) + one(13, 5) > 0, np.ones((S, N), bool)
    W, g = bs.exdate_targets(ex, ok, {**EXD, "long": "etf"})
    assert np.allclose(W.sum(1) + g, 0) and g[11] == pytest.approx(0.10)
    W, _ = bs.exdate_targets(ex, ok, {**EXD, "long": "pre"})
    assert W[11, 5] == pytest.approx(0.10) and W[13, 5] == 0 and (W[14:17] == 0).all()


def test_trusts_weight_by_count_and_leave_the_rest_in_cash():
    E = one(10, 0, 3.0) + one(10, 1, 1.0)
    W, h = bs.trust_targets(E, np.ones((S, N)), {**TR, "cap": None, "hedge": 1.0})
    assert np.allclose(W[11, :2], [0.75, 0.25]) and h[11] == -1 and (W[10] == 0).all() and (W[14] == 0).all()
    W, _ = bs.trust_targets(E, np.ones((S, N)), TR)
    assert np.allclose(W[11, :2], 0.10)


def test_an_order_under_the_floor_is_not_sent_even_to_leave():
    W = np.zeros((S, 1))
    W[5:8], W[8:] = 0.10, 0.0
    a = (np.zeros((S, 1)), np.zeros(S), np.full((S, 1), 20.0), np.full(S, 20.0), np.ones(S))
    sent = bs.replay(W, np.zeros(S), *a, capital=10_000, floor=500, fee=0.0, fee1=0.0)
    held = bs.replay(W, np.zeros(S), *a, capital=1_000, floor=500, fee=0.0, fee1=0.0)
    assert sent["traded"].sum() == pytest.approx(0.2) and held["traded"].sum() == 0
    assert sent["fixed"][5] * 10_000 == pytest.approx(1.0 + 50 * 3e-6)


def flat(W, R=None, **k):
    R = np.zeros(W.shape) if R is None else R
    return bs.replay(W, np.zeros(S), R, np.zeros(S), np.full(W.shape, 20.0), np.full(S, 20.0), np.ones(S), **{**dict(capital=1e5, floor=0, fee=0.0, fee1=0.0), **k})


def test_a_fund_that_stops_stays_held_because_nobody_knew():
    W, R = np.full((S, 1), 0.1), np.full((S, 1), 0.01)
    R[9] = np.nan
    r = flat(W, R)
    assert r["gaps"] == 1 and r["gross"][9] == 0 and r["traded"][9:].sum() == 0 and r["gross"][10] == pytest.approx(0.001)


def test_a_flip_takes_two_sessions_as_the_live_code_does():
    W = np.where(np.arange(S) < 10, 0.1, -0.1)[:, None]
    R = np.full((S, 1), 0.01)
    assert flat(W, R)["gross"][9:12] * 1e3 == pytest.approx([1, 0, -1])
    assert flat(W, R, flip="one")["gross"][9:12] * 1e3 == pytest.approx([1, -1, -1])


def test_a_short_with_no_measured_fee_is_returned_as_uncovered():
    r = flat(np.full((S, 2), -0.1), fee=np.array([3.6, np.nan]))
    assert r["uncovered"][5] == pytest.approx(0.1) and r["borrow"][5] == pytest.approx(0.1 * 0.036 * 1.02 / 360)


def test_the_yield_filter_reads_each_events_own_yield():
    ex, ok, pay = one(10, 2) + one(10, 3) > 0, np.ones((S, N), bool), np.zeros((S, N))
    pay[10, 2], pay[10, 3] = 0.01, 0.003
    W, _ = bs.exdate_targets(ex, ok, {**EXD, "min_yield": 0.005}, pay)
    assert np.flatnonzero(W[:, 2] < 0).tolist() == [11, 12, 13] and not (W[:, 3] < 0).any()
    pay[10, 2] = np.nan
    with pytest.raises(ValueError, match="no distribution yield"):
        bs.exdate_targets(ex, ok, {**EXD, "min_yield": 0.005}, pay)


def test_a_filter_cannot_be_read_after_the_decision():
    with pytest.raises(ValueError, match="after the decision"):
        bs.lag(np.ones((5, 2)), 1)
