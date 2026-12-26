"""The shared referee for new inputs, on synthetic funds: these check the method, never a claim about the market."""
import numpy as np
import pandas as pd
import pytest

from scripts.research import signal_test as st

T, N = 1500, 24
FAM = np.arange(N) % 4
OK = np.ones((T, N), bool)


def made_up(seed=0, edge=0.0, phi=0.95):
    """(input, today's signal, returns): the input's fund-by-fund edge is paid two sessions after it is known."""
    g = np.random.default_rng(seed)
    f = lambda: np.stack([v := np.zeros(N)] + [v := phi * v + g.standard_normal(N) * np.sqrt(1 - phi ** 2) for _ in range(T - 1)])
    x, z = f(), f()
    R = 0.01 * (g.standard_t(4, (T, N)) / np.sqrt(2) + g.standard_normal((T, 1)) + g.standard_normal((T, 4))[:, FAM])
    R[2:] += 0.01 * (edge * x + 0.05 * z)[:-2]
    return x, z, R


def t_of(q):
    s = q["pnl"][100:]
    return s.mean() / s.std() * np.sqrt(len(s))


def test_the_book_has_no_family_and_no_old_signal_in_it():
    x, z, R = made_up()
    q = st.increment(x, [z], R, OK, FAM)
    for t in (200, 900):
        w = q["W"][t]
        assert np.abs(np.bincount(FAM, w)).max() < 1e-9 and abs(w @ st._centred_rank(z[t])) < 1e-9 and np.abs(w).sum() > 0.1


def test_a_new_edge_is_seen_and_a_copy_of_todays_signal_is_not():
    x, z, R = made_up(1, edge=0.05)
    assert t_of(st.increment(x, [z], R, OK, FAM)) > 4
    assert t_of(st.increment(z, [], R, OK, FAM)) > 4                      # today's signal works, but only once
    assert not st.increment(np.exp(z), [z], R, OK, FAM)["W"].any()


@pytest.mark.parametrize("power", [1, -1])
def test_todays_signal_scaled_by_each_funds_volatility_is_not_new(power):
    """Returns that grow with volatility pay signal x volatility; it knows nothing the signal does not."""
    ts = []
    for seed in range(6):
        _, z, R = made_up(seed)
        vol = np.exp(0.6 * np.random.default_rng(100 + seed).standard_normal(N))
        R[2:] += 0.001 * z[:-2]
        ts.append(t_of(st.increment(z * vol ** power, [z], R * vol, OK, FAM)))
    assert abs(np.mean(ts)) < 1.2


def test_nothing_after_the_decision_is_read_and_it_earns_two_sessions_later():
    x, z, R = made_up(2)
    a = st.increment(x, [z], R, OK, FAM)
    x2, z2, R2 = x.copy(), z.copy(), R.copy()
    x2[800], z2[801:], R2[801:] = -x2[800], z2[801:] ** 2, R2[801:] * 0.5
    b = st.increment(x2, [z2], R2, OK, FAM)
    assert np.array_equal(a["W"][:800], b["W"][:800]) and np.array_equal(a["pnl"][:801], b["pnl"][:801]) and not np.allclose(a["W"][800], b["W"][800])
    assert a["pnl"][802] == pytest.approx(a["W"][800] @ R[802]) and a["traded"][801] == pytest.approx(np.abs(a["W"][800] - a["W"][799]).sum())


def test_a_fund_that_cannot_be_judged_is_left_out_and_a_missing_return_is_counted():
    x, z, R = made_up(3)
    ok = OK.copy()
    ok[:, 5], x[:, 6] = False, np.nan
    q = st.increment(x, [z], R, ok, FAM)
    assert not q["W"][:, [5, 6]].any() and q["names"].max() == N - 2 and q["gaps"] == 0
    R[700, 0] = np.nan
    assert st.increment(x, [z], R, ok, FAM)["gaps"] == 1


def test_the_bar_rises_with_everything_declared_and_noise_rarely_passes():
    g = np.random.default_rng(4)
    P = pd.DataFrame(0.01 * g.standard_normal((T, 10)))
    P[3] += 0.0013
    k = dict(worlds=150, reps=150)
    few, many = st.score(P, declared=10, floor=10, **k), st.score(P, declared=400, **k)
    assert few.p[3] < 0.01 and (few.p.drop(3) > 0.05).all() and (many.p >= few.p).all() and many.p[3] > few.p[3]
    assert st.score(P, declared=10, **k).equals(st.score(P, declared=40, **k))            # the first team faces the same bar as the last
    with pytest.raises(ValueError, match="only 5"):
        st.score(P, declared=5, **k)


def test_weights_are_set_from_the_past_only_and_drop_an_input_that_fails():
    g = np.random.default_rng(5)
    X = 0.01 * g.standard_normal((T, 3)) + [0.0012, 0.0012, -0.0015]
    p, A = st.combine(X)
    assert np.allclose(A.sum(1), 1) and np.allclose(A[:504], 1 / 3) and A[-1, 2] < 0.05 and A[-1, :2].min() > 0.2
    Y = X.copy()
    Y[1000:] = -5 * Y[1000:]
    B = st.combine(Y)[1]
    assert np.array_equal(A[:1002], B[:1002]) and not np.array_equal(A[1002:], B[1002:])
    assert np.allclose(st.combine(X, how="equal")[0], X.mean(1)) and np.allclose(p, (A * X).sum(1))


def test_the_folder_counts_every_declared_version_and_refuses_shortcuts(tmp_path):
    w = dict(team="core", reason="who pays and why", rule="exact rule", higher_means_buy=True, seen_later_data="no")
    s = pd.Series(0.001, pd.bdate_range("2013-01-01", periods=50))
    with pytest.raises(ValueError, match="not declared"):
        st.submit(tmp_path, "one", s, last_allowed="2022-12-31")
    st.declare(tmp_path, "one", **w), st.declare(tmp_path, "two", **w)
    with pytest.raises(FileExistsError):
        st.declare(tmp_path, "one", **w)
    with pytest.raises(ValueError, match="exactly"):
        st.declare(tmp_path, "three", team="core")
    with pytest.raises(ValueError, match="direction"):
        st.declare(tmp_path, "three", **{**w, "higher_means_buy": False})
    with pytest.raises(ValueError, match="past the choosing"):
        st.submit(tmp_path, "one", s, last_allowed="2013-02-01")
    st.submit(tmp_path, "one", s, last_allowed="2022-12-31")
    P, names = st.load(tmp_path)
    assert list(P) == ["one"] and names == ["one", "two"] and np.allclose(P["one"], s)
    st.submit(tmp_path, "two", s.iloc[1:], last_allowed="2022-12-31")
    with pytest.raises(ValueError, match="same sessions"):
        st.load(tmp_path)
