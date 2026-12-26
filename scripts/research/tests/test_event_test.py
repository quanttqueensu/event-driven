"""The event test on synthetic trades: these check the method, never a claim about the market."""
import numpy as np
import pandas as pd
import pytest

from scripts.research import event_test as ev

CAL = pd.bdate_range("2013-01-01", periods=2500)


def trades(g, C=25, per=6, within=0.5, edge=0.0, sd=0.03, versions=1):
    """Heavy-tailed trades bunched on C dates; versions share most of what happens on a date."""
    d = CAL[np.linspace(10, 2400, C).astype(int)]
    common = g.standard_t(4, (C, 1, 1)) / np.sqrt(2)
    y = sd * (np.sqrt(within) * common + np.sqrt(1 - within) * g.standard_t(4, (C, per, versions)) / np.sqrt(2)) + edge
    c, k, v = np.meshgrid(np.arange(C), np.arange(per), np.arange(versions), indexing="ij")
    return pd.DataFrame(dict(version=v.ravel(), date=d[c.ravel()], cluster=c.ravel(), ret=y.ravel()))


def test_touching_windows_are_one_cluster():
    d = CAL[[100, 100, 102, 104, 110, 50]]
    assert ev.clusters(d, 3, CAL).tolist() == [1, 1, 1, 1, 2, 0]
    with pytest.raises(ValueError, match="not on a session"):
        ev.clusters(["2013-01-05"], 3, CAL)


def test_noise_passes_about_as_often_as_promised_where_the_usual_t_fails():
    g, hit, plain = np.random.default_rng(0), 0, 0
    for _ in range(300):
        E = trades(g)
        hit += ev.test_events(E, declared=1, crash_loss=0.2, reps=399).p.iloc[0] <= 0.05
        plain += E.ret.mean() / E.ret.std() * np.sqrt(len(E)) > 1.645
    assert hit / 300 <= 0.085 and plain / 300 > 0.12


def test_the_best_of_many_versions_is_corrected_and_a_real_edge_is_found():
    g, any_, found = np.random.default_rng(1), 0, 0
    for _ in range(100):
        any_ += (ev.test_events(trades(g, versions=10), declared=10, crash_loss=0.2, reps=399).p <= 0.05).any()
        found += ev.test_events(trades(g, edge=ev.detectable(25, 6, 0.03, 0.5, declared=1)), declared=1, crash_loss=0.2, reps=399).p.iloc[0] <= 0.05
    assert any_ <= 11 and found >= 65


def test_versions_not_sent_are_still_charged_and_five_lucky_trades_show():
    g = np.random.default_rng(2)
    E = trades(g, edge=0.02)
    a, b = ev.test_events(E, declared=1, crash_loss=0.2), ev.test_events(E, declared=30, crash_loss=0.2)
    assert b.p.iloc[0] == pytest.approx(min(1, a.p.iloc[0] + 29 * a.p_alone.iloc[0]))
    E = trades(g, C=60, per=1, sd=0.001)
    E.loc[:4, "ret"] = 0.5
    r = ev.test_events(E, declared=1, crash_loss=0.2).iloc[0]
    assert r["mean"] > 0.03 and abs(r.without_best5) < 0.001


def test_too_few_dates_cannot_be_judged_however_many_trades():
    r = ev.test_events(trades(np.random.default_rng(3), C=8, per=50, edge=0.05), declared=1, crash_loss=0.2).iloc[0]
    assert np.isnan(r.p) and r.events == 400 and ev.detectable(8, 50, 0.03, 0.5, declared=1) == float("inf")


def test_missing_returns_and_split_dates_raise():
    E = trades(np.random.default_rng(4))
    F = E.copy()
    F.loc[3, "ret"] = np.nan
    with pytest.raises(ValueError, match="no return"):
        ev.test_events(F, declared=1, crash_loss=0.2)
    E.loc[0, "cluster"] = 99
    with pytest.raises(ValueError, match="two clusters"):
        ev.test_events(E, declared=1, crash_loss=0.2)


def test_small_gains_that_hide_a_rare_crash_pass_on_p_and_are_stopped_by_the_crash_line():
    g, p, both = np.random.default_rng(5), 0, 0
    for _ in range(200):
        c = np.arange(30)
        y = np.where(g.random(30) < 0.05, -0.19, 0.01) + 0.01 * g.standard_normal(30)        # worth nothing on average
        r = ev.test_events(pd.DataFrame(dict(version=0, date=CAL[c * 20], cluster=c, ret=y)), declared=1, crash_loss=0.2, reps=199).iloc[0]
        p, both = p + (r.p <= 0.05), both + (r.p <= 0.05 and r.after_crash > 0)
    assert p > 40 and both <= 4
