"""The C4 mirror and SPY-hedge books: the reference's betas and hedge, no lookahead, gaps are UNMEASURED. Synthetic data."""
import dataclasses
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ops.schedule.nyse_calendar import next_trading_day
from shadow import book as book_mod
from shadow import engine
from shadow.signals import c4_hedge as sig

BOOKS = Path(__file__).resolve().parents[1] / "books"
SLUGS = ("c4_mirror", "c4_spy_hedge")
UTC = dt.timezone.utc

# ------------------------------------------------------------------ the reference, on a small synthetic panel

DECIDE_ROWS = (254, 255, 270, 299)
WEIGHTS = {255: {"AAA": 0.30, "BBB": -0.25, "DDD": 0.10}, 299: {"AAA": -0.20, "CCC": 0.15, "DDD": 0.40}}
# The reference's output on this panel: scripts/research/c4_beta_neutral/c4_beta_neutral.py (`dimson_betas`,
# `spy_overlay`), run 2026-11-24 from its uncommitted worktree; not copied here. None = unmeasured.
GOLDEN_BETAS = {
    254: {"AAA": None, "BBB": None, "CCC": None, "DDD": None},
    255: {"AAA": 0.8356325596241221, "BBB": 0.7975768240541975, "CCC": None, "DDD": 1.2574104193117017},
    270: {"AAA": 0.879863969939763, "BBB": 0.8315375573834733, "CCC": None, "DDD": 1.2105431258614678},
    299: {"AAA": 0.8638891180710224, "BBB": 0.9619753693557866, "CCC": -0.11994291732006351, "DDD": 1.1851745826744957},
}
GOLDEN_HEDGE = {255: -0.17703660380485742, 299: -0.2833005718575843}


def synthetic(n=300, seed=7):
    """Four funds on one factor with known Dimson loadings; BBB has a gap, CCC a short history."""
    rng = np.random.default_rng(seed)
    idx = pd.DatetimeIndex(pd.bdate_range("2025-01-02", periods=n))
    f = pd.Series(rng.normal(0, 0.01, n), index=idx)
    f.iloc[0] = np.nan
    load = {"AAA": (0.5, 0.2, 0.1), "BBB": (1.2, 0.0, -0.1), "CCC": (-0.3, 0.1, 0.0), "DDD": (0.8, 0.3, 0.2)}
    Y = pd.DataFrame({s: b0 * f + b1 * f.shift(1) + b2 * f.shift(2) + rng.normal(0, 0.01, n)
                      for s, (b0, b1, b2) in load.items()})
    Y.iloc[100:140, Y.columns.get_loc("BBB")] = np.nan
    Y.iloc[:150, Y.columns.get_loc("CCC")] = np.nan
    return Y, f


def _betas(Y=None, f=None):
    if Y is None:
        Y, f = synthetic()
    return sig.dimson_betas(Y, f, Y.index[list(DECIDE_ROWS)], window=sig.WINDOW, lags=sig.LAGS, min_obs=sig.MIN_OBS)


def test_betas_equal_the_reference_on_a_synthetic_panel():
    got = _betas()
    assert GOLDEN_BETAS, "the golden values are missing"
    for row, want in GOLDEN_BETAS.items():
        d = synthetic()[0].index[row]
        for s, v in want.items():
            if v is None:
                assert np.isnan(got.at[d, s]), (row, s)
            else:
                assert got.at[d, s] == pytest.approx(v, abs=1e-12), (row, s)


def test_hedge_weight_equals_the_reference():
    B = _betas()
    idx = synthetic()[0].index
    assert GOLDEN_HEDGE
    for row, want in GOLDEN_HEDGE.items():
        h = sig.hedge_weight(pd.Series(WEIGHTS[row], dtype=float), B.loc[idx[row]])
        assert h == pytest.approx(want, abs=1e-12)
        assert h == pytest.approx(-sum(w * B.at[idx[row], s] for s, w in WEIGHTS[row].items()), abs=1e-15)


def test_betas_match_an_independent_ols():
    """Second method: statsmodels on the window rows, for a complete name and for one with a gap."""
    import statsmodels.api as sm
    Y, f = synthetic()
    B = _betas(Y, f)
    i = 255
    X = sm.add_constant(pd.concat({lag: f.shift(lag) for lag in range(sig.LAGS + 1)}, axis=1)).iloc[i - sig.WINDOW:i]
    for s in ("AAA", "BBB"):
        d = pd.concat([Y[s].iloc[i - sig.WINDOW:i].rename("y"), X], axis=1).dropna()
        fit = sm.OLS(d["y"], d.drop(columns="y")).fit()
        assert B.at[Y.index[i], s] == pytest.approx(float(fit.params.iloc[1:].sum()), abs=1e-10)


def test_the_decision_rows_own_return_is_never_used():
    """Changing the returns ON the decision date leaves its betas alone; changing the day before does not."""
    Y, f = synthetic()
    base = _betas(Y, f)
    for row in DECIDE_ROWS:
        Y2, f2 = Y.copy(), f.copy()
        Y2.iloc[row] = 9.0
        f2.iloc[row] = -9.0
        assert base.loc[[Y.index[row]]].equals(_betas(Y2, f2).loc[[Y.index[row]]]), row
    Y3 = Y.copy()
    Y3.iloc[298, Y3.columns.get_loc("AAA")] += 1.0
    assert _betas(Y3, f).at[Y.index[299], "AAA"] != base.at[Y.index[299], "AAA"]


def test_a_window_that_reaches_the_decision_row_raises():
    idx = synthetic()[0].index
    with pytest.raises(sig.LookaheadError):
        sig._check_window(idx, idx[4:257], 256, sig.WINDOW + 1)     # its last row is the decision row
    with pytest.raises(sig.LookaheadError):
        sig._check_window(idx, idx[5:256], 255, sig.WINDOW)         # one row late: ends on the decision row
    assert list(sig._check_window(idx, idx[3:255], 255, sig.WINDOW)) == list(range(3, 255))


def test_a_held_name_without_a_beta_is_unmeasured():
    B = _betas()
    d = synthetic()[0].index[255]
    assert np.isnan(B.at[d, "CCC"])
    with pytest.raises(engine.Unmeasured, match="CCC"):
        sig.hedge_weight(pd.Series({"AAA": 0.2, "CCC": 0.1}), B.loc[d])


def test_too_little_factor_history_is_unmeasured_for_every_name():
    assert _betas().loc[synthetic()[0].index[254]].isna().all()


def test_the_rule_is_c4s_window_and_lags():
    """Tripwire: the ruling's 252 and 2 are C4's spec z_window and the exposure readout's C4 lags today."""
    from scripts.cef import exposure_readout as er
    spec = json.loads((Path(__file__).resolve().parents[2] / "ops/specs/c4_families.frozen.json").read_text())
    assert sig.WINDOW == spec["frozen"]["z_window"] and sig.LAGS == er.C4_DIMSON_LAGS


# ------------------------------------------------------------------ the plan feed's weights

def _plans(asof, rows, *, session=None, equity=10_000.0, sha="abc"):
    session = session or next_trading_day(asof)
    return pd.DataFrame([{"asof": pd.Timestamp(asof), "session_date": pd.Timestamp(session), "plan_sha": sha,
                          "equity": equity, "symbol": s, "shares": q, "close": c} for s, q, c in rows])


A = dt.date(2026, 6, 15)


def test_weights_are_target_shares_at_the_plans_close_over_its_equity():
    w = sig.plan_weights(A, _plans(A, [("AAA", 100, 20.0), ("BBB", -50, 30.0), ("CCC", 0, 10.0)]))
    assert w.to_dict() == {"AAA": 0.2, "BBB": -0.15}


def test_no_plan_for_the_asof_or_no_close_for_a_held_name_is_unmeasured():
    with pytest.raises(engine.Unmeasured, match="no plan"):
        sig.plan_weights(A, _plans(next_trading_day(A), [("AAA", 1, 20.0)]))
    with pytest.raises(engine.Unmeasured, match="BBB"):
        sig.plan_weights(A, _plans(A, [("AAA", 1, 20.0), ("BBB", -1, np.nan)]))


def test_a_plan_for_another_session_or_holding_spy_refuses():
    with pytest.raises(engine.ShadowError, match="not the next session"):
        sig.plan_weights(A, _plans(A, [("AAA", 1, 20.0)], session=next_trading_day(next_trading_day(A))))
    with pytest.raises(engine.ShadowError, match="SPY"):
        sig.plan_weights(A, _plans(A, [("SPY", 1, 500.0)]))


# ------------------------------------------------------------------ both books through the engine

def _px(asof, n=300, seed=11):
    """Adjusted and raw closes on the exchange calendar's sessions to a few days after `asof`."""
    days = sig.sessions_to(asof, n)
    for _ in range(4):
        days.append(next_trading_day(days[-1]))
    rng = np.random.default_rng(seed)
    f = rng.normal(0, 0.01, len(days))
    lv = {"SPY": 500.0, "AAA": 20.0, "BBB": 30.0, "CCC": 10.0}
    load = {"SPY": 1.0, "AAA": 0.6, "BBB": 1.1, "CCC": 0.3}
    rows = []
    for k, d in enumerate(days):
        for s in lv:
            if k:
                lv[s] *= 1 + load[s] * f[k] + (0 if s == "SPY" else rng.normal(0, 0.005))
            rows.append({"date": pd.Timestamp(d), "symbol": s, "close": lv[s], "adj_close": lv[s], "volume": 1e5})
    return pd.DataFrame(rows), days


def _world(tmp_path, asof, px, plans):
    st = tmp_path / "state"
    (st / "panels").mkdir(parents=True)
    plans.to_parquet(st / "panels" / "c4_plans_v1.parquet", index=False)
    px.to_parquet(st / "panels" / "c4_px_v1.parquet", index=False)
    books = [dataclasses.replace(book_mod.load(BOOKS / f"{s}.json"), started=asof - dt.timedelta(days=500))
             for s in SLUGS]
    return st, books


def _evening(d):
    return dt.datetime.combine(d, dt.time(23, 30), tzinfo=engine.NY).astimezone(UTC)


def _decided(st, slug, asof):
    return json.loads((st / slug / "decisions" / f"{asof}.json").read_text())["weights"]


def test_the_two_books_differ_by_the_spy_leg_alone(tmp_path):
    px, days = _px(A)
    plans = _plans(A, [("AAA", 100, 20.0), ("BBB", -50, 30.0), ("CCC", 0, 10.0)])
    st, books = _world(tmp_path, A, px, plans)
    for b in books:
        assert engine.decide(b, st, A, now=_evening(A))["status"] == "DECIDED"
    mirror, hedged = _decided(st, "c4_mirror", A), _decided(st, "c4_spy_hedge", A)
    h = hedged.pop("SPY")
    assert hedged == mirror == {"AAA": 0.2, "BBB": -0.15}
    Y, f = sig.returns(A, px[px["date"].dt.date <= A], ["AAA", "BBB"])
    B = sig.dimson_betas(Y, f, pd.DatetimeIndex([pd.Timestamp(A)]), window=252, lags=2, min_obs=126).iloc[0]
    assert h == pytest.approx(-(0.2 * B["AAA"] - 0.15 * B["BBB"]), abs=1e-12) and h != 0
    # marked alike: the P&L difference is the SPY leg's, session by session
    marks = px[px["date"].dt.date >= days[-7]][["date", "symbol", "close"]].assign(dividend=0.0)
    for b in books:
        engine.mark(b, st, marks)
    sc = {s: pd.read_csv(st / s / "scores.csv").set_index("date") for s in SLUGS}
    m = marks[marks["symbol"] == "SPY"]
    spy = pd.Series(m["close"].to_numpy(), index=m["date"].dt.date.astype(str))
    scored = sc["c4_mirror"].index[sc["c4_mirror"]["status"] == "SCORED"]
    assert len(scored) >= 2 and (sc["c4_spy_hedge"].loc[scored, "status"] == "SCORED").all()
    for d in scored:
        prev = sc["c4_mirror"].at[d, "prev"]
        leg = 1_000_000 * h * (spy[d] / spy[prev] - 1)
        diff = sc["c4_spy_hedge"].at[d, "pnl_price_usd"] - sc["c4_mirror"].at[d, "pnl_price_usd"]
        assert diff == pytest.approx(leg, abs=0.02)
    # the decision fills at the plan's own session's close: the first scored session is the one after it
    assert scored[0] == next_trading_day(next_trading_day(A)).isoformat()
    # the private page's pair compares exactly these sessions, and the difference is the SPY leg
    from shadow import scoreboard
    pr, why = scoreboard.paired(st, books[1], books[0])
    assert [str(d) for d in pr["date"]] == list(scored) and why["different decision"] == why["different panels"] == 0
    legs = sum(1_000_000 * h * (spy[d] / spy[sc["c4_mirror"].at[d, "prev"]] - 1) for d in scored)
    assert float(pr["pnl_price_usd_a"].sum() - pr["pnl_price_usd_b"].sum()) == pytest.approx(legs, abs=0.05)


def test_a_decision_does_not_change_when_later_rows_are_removed(tmp_path):
    px, _ = _px(A)
    plans = pd.concat([_plans(A, [("AAA", 100, 20.0), ("BBB", -50, 30.0)]),
                       _plans(next_trading_day(A), [("AAA", 10, 21.0)], sha="later")])
    st_full, books = _world(tmp_path / "a", A, px, plans)
    st_cut, _ = _world(tmp_path / "b", A, px[px["date"].dt.date <= A],
                       plans[plans["asof"].dt.date <= A])
    for st in (st_full, st_cut):
        for b in books:
            engine.decide(b, st, A, now=_evening(A))
    for s in SLUGS:
        assert _decided(st_full, s, A) == _decided(st_cut, s, A)


def test_both_books_are_unmeasured_alike(tmp_path):
    """No plan yet, or a held fund with too short a history: neither book decides, and each says why."""
    px, _ = _px(A)
    st, books = _world(tmp_path / "a", A, px, _plans(next_trading_day(A), [("AAA", 1, 20.0)]))
    for b in books:
        assert engine.decide(b, st, A, now=_evening(A))["status"] == "UNMEASURED"
    short = px.copy()
    short.loc[(short["symbol"] == "CCC") & (short["date"].dt.date < sig.sessions_to(A, 100)[0]), "adj_close"] = np.nan
    st, books = _world(tmp_path / "b", A, short, _plans(A, [("AAA", 100, 20.0), ("CCC", 5, 10.0)]))
    for b in books:
        res = engine.decide(b, st, A, now=_evening(A))
        assert res["status"] == "UNMEASURED" and "CCC" in res["reason"]
        assert not (st / b.slug / "decisions" / f"{A}.json").exists()


def test_a_gap_in_spy_is_unmeasured(tmp_path):
    px, _ = _px(A)
    gap = sig.sessions_to(A, 40)[0]
    px = px[~((px["symbol"] == "SPY") & (px["date"].dt.date == gap))]
    st, books = _world(tmp_path, A, px, _plans(A, [("AAA", 100, 20.0)]))
    for b in books:
        res = engine.decide(b, st, A, now=_evening(A))
        assert res["status"] == "UNMEASURED" and "SPY" in res["reason"] and str(gap) in res["reason"]


def test_returns_are_total_returns_from_the_adjusted_close():
    """A distribution drop in the raw close must not reach the returns: they are read from adj_close."""
    px, _ = _px(A)
    px = px[px["date"].dt.date <= A].copy()
    hit = (px["symbol"] == "AAA") & (px["date"].dt.date == sig.sessions_to(A, 30)[0])
    px.loc[hit, "close"] *= 0.9
    Y, _ = sig.returns(A, px, ["AAA"])
    px2 = px.copy()
    px2["adj_close"] = px2["close"]
    Y2, _ = sig.returns(A, px2, ["AAA"])
    assert not Y.equals(Y2)
    plain = _px(A)[0]
    assert Y.equals(sig.returns(A, plain[plain["date"].dt.date <= A], ["AAA"])[0])


def test_a_flat_plan_holds_nothing_in_either_book(tmp_path):
    px, _ = _px(A)
    st, books = _world(tmp_path, A, px, _plans(A, [("AAA", 0, 20.0)]))
    for b in books:
        assert engine.decide(b, st, A, now=_evening(A))["status"] == "DECIDED"
        assert _decided(st, b.slug, A) == {}


# ------------------------------------------------------------------ the committed book files

def test_the_two_book_files_differ_only_in_slug_signal_refresh_and_pairing():
    """One refresh, the mirror's: it sorts first, so the hedge reads the panels the mirror just built."""
    raw = {s: json.loads((BOOKS / f"{s}.json").read_text()) for s in SLUGS}
    for s in SLUGS:
        book_mod.load(BOOKS / f"{s}.json")
    diff = ("slug", "signal", "refresh", "compare_to")
    same = {k: v for k, v in raw["c4_mirror"].items() if k not in diff}
    assert same == {k: v for k, v in raw["c4_spy_hedge"].items() if k not in diff}
    assert raw["c4_mirror"]["signal"].endswith(":mirror") and raw["c4_spy_hedge"]["signal"].endswith(":spy_hedge")
    assert raw["c4_mirror"]["fill"] == "next_close" and raw["c4_spy_hedge"]["refresh"] == []
    assert len(raw["c4_mirror"]["refresh"]) == 2 and sorted(SLUGS) == list(SLUGS)
    assert (raw["c4_mirror"]["public"], raw["c4_mirror"]["decides"]) == (False, "morning")


def test_the_price_window_covers_a_beta():
    from shadow.fetch import c4_px
    assert c4_px.PX_DAYS * 5 / 7 - 12 > sig.WINDOW + sig.LAGS + 2
