"""The Monte Carlo step on synthetic data: these check the method, never a claim about the market."""
import numpy as np
import pytest

from scripts.research import montecarlo as mc

N = 1200


def noise(V, seed=0, common=0.5):
    g = np.random.default_rng(seed)
    return 0.01 * (common * g.standard_normal((N, 1)) + g.standard_normal((N, V)))


def test_counts_keep_every_history_the_same_length_and_redraw_whole_sessions():
    C = mc.draw_counts(N, 20, 50, seed=1)
    assert (C.sum(1) == N).all() and C.std() > 0


def test_one_real_edge_is_found_and_the_correction_is_stricter_than_reading_it_alone():
    X = noise(200)
    X[:, 7] += 0.002
    s = mc.step_down(X, mc.draw_counts(N, 20, 1000, seed=2))
    assert s["win"][7] and s["win"].sum() <= 2
    assert (s["p"] >= s["p_alone"] - 1e-12).all() and s["crit"] > 2.5


def test_near_copies_cost_little_and_unlike_versions_cost_more():
    base = noise(1)
    copies = base + 1e-5 * np.random.default_rng(3).standard_normal((N, 300))
    C = mc.draw_counts(N, 20, 1000, seed=4)
    assert mc.step_down(copies, C)["crit"] < 1.9 < 2.8 < mc.step_down(noise(300, common=0), C)["crit"]


def test_a_copy_of_the_parent_never_wins():
    X = noise(3)
    X[:, 1] = 0.0
    s = mc.step_down(X, mc.draw_counts(N, 20, 500, seed=5))
    assert s["t"][1] == 0 and not s["win"][1]


def test_false_winners_stay_near_the_promised_rate_and_planted_edges_are_found():
    X = noise(40, seed=6)
    r = mc.false_winner_rate(X, worlds=200, reps=300, mean_block=10, world_block=10, seed=7)
    assert r["false"] <= 0.10
    e = np.zeros(40)
    e[3] = 0.0025
    assert mc.false_winner_rate(X, worlds=40, reps=300, mean_block=10, world_block=10, edge=e, seed=8)["found"] > 0.8


def test_blocks_that_are_too_short_are_caught_by_longer_worlds_and_the_calibrated_bar_is_not_fooled():
    e = np.random.default_rng(1).standard_normal((N + 200, 20))
    X = np.zeros_like(e)
    for i in range(1, len(e)):
        X[i] = 0.9 * X[i - 1] + e[i]
    X = 0.01 * X[200:]
    k = dict(reps=200, mean_block=5, world_block=100)
    assert mc.false_winner_rate(X, worlds=150, seed=3, **k)["false"] > 0.4
    bar = np.quantile(mc.null_best_t(X, worlds=300, seed=4, min_effective=60, **k)[0], 0.95)
    assert mc.false_winner_rate(X, worlds=150, seed=500, bar=bar, **k)["false"] <= 0.12
    with pytest.raises(ValueError, match="cannot check"):
        mc.null_best_t(X, worlds=100, reps=100, mean_block=20, world_block=10, min_effective=0)


def test_a_version_that_rests_on_a_few_sessions_is_not_judged():
    X = noise(3, common=0)
    X[:, 1] = 0.0
    X[700, 1] = -0.05                                         # one bad day; a history without it would look free of risk
    n = mc.effective_sessions(X)
    assert n[1] < 1.1 and n[0] > 300
    k = dict(worlds=100, reps=100, mean_block=10, world_block=20, seed=1)
    assert mc.null_best_t(X[:, 1:2], min_effective=60, **k)[0].max() == 0


def test_calibrated_p_counts_worlds_at_least_as_good():
    assert mc.calibrated([0.0, 98.5, 200.0], np.arange(99.0)).tolist() == [1.0, 0.01, 0.01]


def test_streaks_widen_the_error():
    e = np.random.default_rng(9).standard_normal(N + 20)
    x = np.convolve(e, np.ones(10) / 10, "valid")[:N, None] * 0.01
    sharp = mc.step_down(x, mc.draw_counts(N, 1, 1000, seed=1))["se_annual"][0]
    assert mc.step_down(x, mc.draw_counts(N, 40, 1000, seed=1))["se_annual"][0] > 2 * sharp


def test_equal_risk_takes_the_gain_out_of_leverage():
    x = noise(1)[:, 0] + 0.001
    Y, k = mc.equal_risk(np.column_stack([x, 3 * x]), x)
    assert np.allclose(k, [1, 1 / 3]) and np.allclose(Y[:, 1], x)
    with pytest.raises(ValueError, match="never earn"):
        mc.equal_risk(np.column_stack([x, 0 * x]), x)


def test_missing_values_raise():
    X = noise(2)
    X[5, 0] = np.nan
    with pytest.raises(ValueError, match="gap is not a zero"):
        mc.step_down(X, mc.draw_counts(N, 20, 10, seed=0))


def test_shuffled_rows_never_sit_near_their_own_date():
    src = mc.shuffle_rows(1000, 200, seed=1, gap=63)
    d = (src - np.arange(1000)[:, None]) % 1000
    assert (d == d[0]).all() and d.min() >= 63 and d.max() <= 937


def test_neighbours_are_one_step_in_one_setting():
    rows = [dict(a=a, b=b) for a in (1, 2, 3) for b in ("x", "y")]
    assert mc.neighbours(rows, dict(a=[1.0, 2.0, 3.0])) == mc.neighbours(rows, dict(a=[1, 2, 3]))
    n = mc.neighbours(rows, dict(a=[1, 2, 3]))
    assert sorted(n[0]) == [1, 2] and sorted(n[2]) == [0, 3, 4]


def test_stress_run_is_laid_whole_and_deepens_the_fall():
    x, crash = np.full(600, 0.0005), np.full(5, -0.03)
    a, b = mc.with_stress(x, None, 50), mc.with_stress(x, crash, 50)
    assert np.allclose(a["fall"], 0) and np.allclose(b["fall"], -0.15) and np.allclose(b["worst5"], -0.15)


def test_pick_leaves_out_near_copies():
    X = noise(3, common=0)
    X = np.column_stack([X, X[:, 0] * 1.01])
    assert mc.pick([0, 3, 1, 2], X, most=3) == [0, 1, 2]


def test_long_streaks_are_flagged_and_independent_days_are_not():
    g = np.random.default_rng(3)
    a = g.standard_normal((2400, 40))
    slow = np.repeat(g.standard_normal((40, 40)), 60, axis=0)
    r, q = mc.streak_ratio(a), mc.streak_ratio(a + 0.25 * slow)
    assert 0.85 < np.median(r) < 1.15 and (r > 1.5).mean() <= 0.15 and np.median(q) > 2
