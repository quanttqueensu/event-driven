"""The CEF after-ex variants (cef_exdate_after_yield, cef_exdate_after_cap_yield, cef_exdate_after_cap_risk):
eligibility as the parent's, the previous-year cut, the yield sets, sigma, tau, the risk weights, no lookahead
through the engine, the edge cases, the book files, and the parent's code and files untouched.
Synthetic data: these test the code, never a market claim."""
import datetime as dt
import json
import sys
import threading
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ops.schedule.nyse_calendar import is_trading_day, next_trading_day, previous_trading_day
from shadow import book as book_mod
from shadow import engine, scoreboard
from shadow.fetch import cef_exdate_hist
from shadow.signals import cef_exdate as base
from shadow.signals import cef_exdate_variants as V

REPO = Path(__file__).resolve().parents[2]
BOOKS = REPO / "shadow" / "books"
CARD = "private: simonjarviss/quantt-research, desk/"
VARIANTS = {"cef_exdate_after_yield": ("cef_exdate_after", V.after_yield),
            "cef_exdate_after_cap_yield": ("cef_exdate_after_cap", V.after_cap_yield),
            "cef_exdate_after_cap_risk": ("cef_exdate_after_cap", V.after_cap_risk)}
ASOF = dt.date(2026, 3, 13)                     # a Friday; its previous year is 2025
SYMS = [f"F{k:02d}" for k in range(12)]


def _sessions(first, last):
    out, d = [], first
    while d <= last:
        if is_trading_day(d):
            out.append(d)
        d += dt.timedelta(days=1)
    return out


DAYS = _sessions(dt.date(2024, 9, 3), dt.date(2026, 4, 30))


def _hist(seed=0, skip=(), low_price=(), low_volume=(), rebase=None, splits=()):
    """Closes on every session for SYMS: a random walk around $10-$20, $1.5M a day traded, no split.
    rebase=(symbol, day): that fund's closes BEFORE day are a third of the rest (a partial vendor re-basing).
    splits: {(symbol, day)} with a 1:3 split recorded (the closes are not changed)."""
    rng = np.random.default_rng(seed)
    rows = []
    for k, s in enumerate(SYMS):
        lv = 10.0 + k
        for day in DAYS:
            lv *= 1 + rng.normal(0.0, 0.004 + 0.001 * k)
            if (s, day) in skip:
                continue
            c = 1.5 if (s, day) in low_price else lv
            if rebase and s == rebase[0] and day < rebase[1]:
                c = c / 3
            v = 1_000.0 if s in low_volume else 150_000.0
            rows.append({"date": pd.Timestamp(day), "symbol": s, "close": c, "volume": v, "adj_close": c,
                         "split": 1 / 3 if (s, day) in splits else 0.0})
    return pd.DataFrame(rows)


def _div(amount_of=lambda k: 0.02 + 0.01 * k, last=DAYS[-1]):
    """A monthly ex-date per fund on its month's (3 + k % 5)-th session; amount by fund."""
    rows = []
    months = sorted({(d.year, d.month) for d in DAYS})
    for k, s in enumerate(SYMS):
        for y, m in months:
            ms = [d for d in DAYS if (d.year, d.month) == (y, m)]
            x = ms[min(3 + k % 5, len(ms) - 1)]
            if x <= last:
                rows.append({"ex_date": pd.Timestamp(x), "symbol": s, "amount": amount_of(k)})
    return pd.DataFrame(rows)


def _ex(rows):
    return pd.DataFrame([{"first_seen": pd.Timestamp(fs), "symbol": s, "ex_date": pd.Timestamp(x), "amount": a}
                         for fs, s, x, a in rows], columns=["first_seen", "symbol", "ex_date", "amount"])


def _upto(df, d, col="date"):
    return df[pd.to_datetime(df[col]).dt.date <= d].copy()


def _panels(asof=ASOF, ex_rows=(), hist=None, div=None):
    hist = _hist() if hist is None else hist
    div = _div() if div is None else div
    px = _upto(hist, asof)[["date", "symbol", "close", "volume"]]
    px = px[pd.to_datetime(px["date"]) > pd.Timestamp(asof - dt.timedelta(days=120))]
    return {"px": px, "exdates": _ex(ex_rows), "hist": _upto(hist, asof), "divhist": _upto(div, asof, "ex_date")}


def _prev(d, n=1):
    for _ in range(n):
        d = previous_trading_day(d)
    return d


# ------------------------------------------------------------------ eligibility and the cut

def test_rowwise_eligibility_is_the_parents_eligible_on_every_date():
    """Gaps, a price under $2 and a thin fund: each row agrees with cef_exdate.eligible on the panel cut there."""
    days = DAYS[-60:]
    skip = {("F01", d) for d in days[10:25]} | {("F02", days[-1])}
    h = _hist(skip=skip, low_price={("F03", d) for d in days[30:40]}, low_volume={"F04"})
    h = h[pd.to_datetime(h["date"]).dt.date >= days[0]]
    re = V.rowwise_eligible(h)
    for d in days:
        got = sorted(re.loc[(re["date"] == d) & re["eligible"], "symbol"])
        assert got == base.eligible(_upto(h, d), d), d


def test_the_cut_is_the_previous_years_tercile_of_yields_eligible_at_x_minus_1():
    hist, div = _hist(), _div()
    # F05 trades under $2 around its 2025 ex-dates: those events leave the cut sample
    d25 = div[pd.to_datetime(div["ex_date"]).dt.year == 2025]
    low = {("F05", _prev(x.date())) for x in d25.loc[d25["symbol"] == "F05", "ex_date"]}
    hist.loc[[(s, d.date()) in low for s, d in zip(hist["symbol"], hist["date"])], "close"] = 1.5
    cut, n = V.prior_year_cut(ASOF, _upto(hist, ASOF), _upto(div, ASOF, "ex_date"))
    close = hist.assign(date=pd.to_datetime(hist["date"]).dt.date).set_index(["date", "symbol"])["close"]
    ys = [a / close[(_prev(x.date()), s)] for x, s, a in d25[["ex_date", "symbol", "amount"]].itertuples(index=False)
          if s != "F05"]
    assert n == len(ys) == 11 * 12
    assert cut == pytest.approx(float(pd.Series(ys).quantile(1 / 3)), rel=1e-12)


def test_the_cut_ignores_this_years_events_and_refuses_short_history_few_events_or_a_late_row():
    hist, div = _upto(_hist(), ASOF), _upto(_div(), ASOF, "ex_date")
    cut, _ = V.prior_year_cut(ASOF, hist, div)
    more = div.copy()
    more.loc[pd.to_datetime(more["ex_date"]).dt.year == 2026, "amount"] *= 50      # this year's: not in the cut
    assert V.prior_year_cut(ASOF, hist, more)[0] == cut
    with pytest.raises(engine.Unmeasured, match="starts"):
        V.prior_year_cut(ASOF, hist[pd.to_datetime(hist["date"]) >= "2025-01-02"], div)
    few = div[(pd.to_datetime(div["ex_date"]).dt.year != 2025) | (div["symbol"] == "F00")]
    with pytest.raises(engine.Unmeasured, match="a cut needs 30"):
        V.prior_year_cut(ASOF, hist, few)
    late = pd.concat([div, pd.DataFrame([{"ex_date": pd.Timestamp(next_trading_day(ASOF)), "symbol": "F00", "amount": 1.0}])])
    with pytest.raises(engine.ShadowError, match="lookahead"):
        V.prior_year_cut(ASOF, hist, late)


def test_a_partial_rebasing_leaves_the_funds_earlier_events_out_of_the_cut():
    """F06's closes before mid-2025 are on another basis than its amounts: those events leave the cut sample,
    its later events stay. Without the guard they would enter at three times their yield."""
    jump = [d for d in DAYS if d >= dt.date(2025, 7, 1)][0]
    div = _upto(_div(), ASOF, "ex_date")
    clean = _upto(_hist(), ASOF)
    re = _upto(_hist(rebase=("F06", jump)), ASOF)
    assert V.basis_breaks(re).values.tolist() == [[jump, "F06"]] and V.basis_breaks(clean).empty
    d25 = div[pd.to_datetime(div["ex_date"]).dt.year == 2025]
    early = d25[(d25["symbol"] == "F06") & (d25["ex_date"].map(lambda x: previous_trading_day(x.date())) < jump)]
    cut, n = V.prior_year_cut(ASOF, re, div)
    want, n_want = V.prior_year_cut(ASOF, clean, div.drop(early.index))
    assert (cut, n) == (want, n_want) and n == 12 * 12 - len(early) and len(early) == 6


def test_a_basis_break_is_not_a_return_in_sigma_nor_in_the_basket():
    jump = DAYS[DAYS.index(ASOF) - 20]
    clean, re = _upto(_hist(), ASOF), _upto(_hist(rebase=("F06", jump)), ASOF)
    s_clean, _ = V.residual_sigma(ASOF, clean)
    s_re, _ = V.residual_sigma(ASOF, re)
    # the other funds see the same returns except F06's jump, which is removed from the basket too
    adj = clean.assign(date=pd.to_datetime(clean["date"]).dt.date).pivot(index="date", columns="symbol", values="adj_close")
    r = adj / adj.shift(1) - 1
    r.loc[jump, "F06"] = np.nan
    resid = r.sub(r.mean(axis=1), axis=0).iloc[-60:]
    assert s_re.at[ASOF, "F03"] == pytest.approx(resid["F03"].std(), rel=1e-12)
    assert s_re.at[ASOF, "F06"] == pytest.approx(resid["F06"].std(), rel=1e-12)
    assert s_re.at[ASOF, "F06"] < 2 * s_clean.at[ASOF, "F06"]


@pytest.mark.parametrize("kind", ["split", "break"])
def test_a_split_or_a_break_after_x_minus_1_leaves_no_yield_and_is_unmeasured(monkeypatch, kind):
    monkeypatch.setattr(V, "prior_year_cut", lambda *a: (0.005, 99))
    hist = _hist(splits={("F02", ASOF)}) if kind == "split" else _hist(rebase=("F02", ASOF))
    p = _panels(hist=hist, ex_rows=[(_prev(ASOF, 9), "F02", _prev(ASOF), 0.5)])
    with pytest.raises(engine.Unmeasured, match="F02: a split or a move"):
        V.after_yield(ASOF, p)
    p = _panels(hist=hist, ex_rows=[(_prev(ASOF, 9), "F03", _prev(ASOF), 0.5)])
    assert V.after_yield(ASOF, p)["F03"] == -0.5                         # another fund's split is not this one's


# ------------------------------------------------------------------ the yield sets and books

def test_yield_sets_short_above_the_cut_and_leave_the_rest_of_the_window_out(monkeypatch):
    """With the cut at 0.5%: F00 (X = D, 1%) short; F01 (X = D-1, 0.2%) in neither side; F02 (X = D+1, two rows,
    the larger above) short; F03 (no close at X-1) in neither side; F04 (X = D-3, outside) long."""
    monkeypatch.setattr(V, "prior_year_cut", lambda *a: (0.005, 99))
    hist = _hist(skip={("F03", _prev(ASOF, 2))})
    p = _panels(hist=hist, ex_rows=[(_prev(ASOF, 9), "F00", ASOF, 0.0),        # amount set below
                                    (_prev(ASOF, 9), "F01", _prev(ASOF), 0.0),
                                    (_prev(ASOF, 9), "F02", next_trading_day(ASOF), 0.01),
                                    (_prev(ASOF, 8), "F02", next_trading_day(ASOF), 0.0),
                                    (_prev(ASOF, 9), "F03", _prev(ASOF), 0.0),
                                    (_prev(ASOF, 9), "F04", _prev(ASOF, 3), 0.0)])
    close = p["px"].assign(date=pd.to_datetime(p["px"]["date"]).dt.date).set_index(["date", "symbol"])["close"]
    ex = p["exdates"]
    ex.loc[0, "amount"] = 0.010 * close[(_prev(ASOF), "F00")]
    ex.loc[1, "amount"] = 0.002 * close[(_prev(ASOF, 2), "F01")]
    ex.loc[3, "amount"] = 0.009 * close[(ASOF, "F02")]
    ex.loc[4, "amount"] = 0.010 * close[(_prev(ASOF, 3), "F03")]
    ex.loc[5, "amount"] = 0.010 * close[(_prev(ASOF, 4), "F04")]
    longs, shorts = V.yield_sets(ASOF, p)
    assert shorts == {"F00", "F02"}
    assert longs == set(SYMS) - {"F00", "F01", "F02", "F03"}
    w = V.after_yield(ASOF, p)
    assert w[["F00", "F02"]].tolist() == [-0.25, -0.25] and "F01" not in w and "F03" not in w
    assert w.sum() == pytest.approx(0.0) and w.abs().sum() == pytest.approx(1.0)
    assert V.after_cap_yield(ASOF, p).to_dict() == base._capped_book(longs, shorts).to_dict()


@pytest.mark.parametrize("ex_days", [(0,), (0, -1), (0, -1, 1, -3)])
def test_with_every_yield_above_the_cut_the_variants_are_their_parents(monkeypatch, ex_days):
    """The filter is the only difference: a cut below every yield gives the parent's weights exactly."""
    monkeypatch.setattr(V, "prior_year_cut", lambda *a: (-1.0, 99))
    xs = {0: ASOF, -1: _prev(ASOF), 1: next_trading_day(ASOF), -3: _prev(ASOF, 3)}
    p = _panels(ex_rows=[(_prev(ASOF, 9), SYMS[k], xs[o], 0.1) for k, o in enumerate(ex_days)])
    assert V.after_yield(ASOF, p).to_dict() == base.after(ASOF, p).to_dict()
    assert V.after_cap_yield(ASOF, p).to_dict() == base.after_capped(ASOF, p).to_dict()


def test_the_yield_books_edge_cases_no_event_one_event_and_a_missing_price():
    p = _panels(ex_rows=[])
    assert V.after_yield(ASOF, p).empty and V.after_cap_yield(ASOF, p).empty
    cut, _ = V.prior_year_cut(ASOF, p["hist"], p["divhist"])
    c = float(p["px"].loc[(p["px"]["symbol"] == "F07") & (pd.to_datetime(p["px"]["date"]).dt.date == _prev(ASOF)), "close"].iloc[0])
    p = _panels(ex_rows=[(_prev(ASOF, 9), "F07", ASOF, 3 * cut * c)])
    w = V.after_yield(ASOF, p)
    assert w["F07"] == -0.5 and len(w) == 12 and not w.isna().any()
    assert V.after_cap_yield(ASOF, p)["F07"] == pytest.approx(-base.MAX_NAME_WEIGHT)
    p = _panels(ex_rows=[(_prev(ASOF, 9), "F07", ASOF, 0.5 * cut * c)])
    assert V.after_yield(ASOF, p).empty                                      # the one event is below the cut
    h = _hist(skip={("F07", ASOF)})                                          # no close today: not eligible, not held
    p = _panels(hist=h, ex_rows=[(_prev(ASOF, 9), "F07", ASOF, 3 * cut * c)])
    assert V.after_yield(ASOF, p).empty


def _one_event(asof, sym, x, amount, hist=None):
    return _panels(asof=asof, hist=hist, ex_rows=[(_prev(asof, 9), sym, x, amount)])


def test_an_event_not_eligible_at_x_minus_1_is_in_neither_side_however_high_its_yield(monkeypatch):
    """F05 trades at $2.05 on 400k shares a day (eligible), and at $1.95 on X-1 only: under the $2 floor there.
    A 1.95 -> 2.05 move is no basis break, so only the X-1 eligibility test keeps it out of the shorts."""
    monkeypatch.setattr(V, "prior_year_cut", lambda *a: (0.005, 99))
    h = _hist()
    f5 = h["symbol"] == "F05"
    h.loc[f5, ["close", "adj_close"]] = 2.05
    h.loc[f5, "volume"] = 400_000.0
    h.loc[f5 & (pd.to_datetime(h["date"]).dt.date == _prev(ASOF)), ["close", "adj_close"]] = 1.95
    p = _one_event(ASOF, "F05", ASOF, 0.5, hist=h)                              # 25% of the X-1 close
    assert "F05" in base.eligible(p["px"], ASOF)
    assert not V.basis_breaks(p["px"])["symbol"].eq("F05").any()
    longs, shorts = V.yield_sets(ASOF, p)
    assert "F05" not in shorts and "F05" not in longs
    assert V.after_yield(ASOF, p).empty


def test_a_yield_exactly_at_the_cut_is_not_shorted(monkeypatch):
    p = _one_event(ASOF, "F07", ASOF, 0.1)
    px = p["px"]
    c = float(px.loc[(px["symbol"] == "F07") & (pd.to_datetime(px["date"]).dt.date == _prev(ASOF)), "close"].iloc[0])
    monkeypatch.setattr(V, "prior_year_cut", lambda *a: (0.1 / c, 99))           # the same division as the rule
    assert V.yield_sets(ASOF, p)[1] == set() and V.after_yield(ASOF, p).empty
    monkeypatch.setattr(V, "prior_year_cut", lambda *a: (float(np.nextafter(0.1 / c, 0.0)), 99))
    assert V.yield_sets(ASOF, p)[1] == {"F07"}


def test_the_basket_on_a_day_holds_the_funds_eligible_the_session_before():
    """F11 first prints 30 sessions before the as-of and is eligible from its 10th row: on that day it has a
    return but was not eligible the session before, so it is not in that day's basket."""
    t = DAYS.index(ASOF)
    start, tenth = DAYS[t - 30], DAYS[t - 30 + 9]
    h = _hist()
    h = _upto(h[~((h["symbol"] == "F11") & (pd.to_datetime(h["date"]).dt.date < start))], ASOF)
    sigma, el = V.residual_sigma(ASOF, h)
    assert not el.at[DAYS[t - 30 + 8], "F11"] and el.at[tenth, "F11"]
    adj = h.assign(date=pd.to_datetime(h["date"]).dt.date).pivot(index="date", columns="symbol", values="adj_close")
    r = adj / adj.shift(1) - 1
    inb = pd.DataFrame(True, index=r.index, columns=r.columns)
    inb.loc[[d for d in r.index if d <= tenth], "F11"] = False                    # eligible the session before
    want = (r["F03"] - r.where(inb).mean(axis=1)).iloc[-60:].std()
    same_day = r.where(inb.shift(-1, fill_value=True)).mean(axis=1)              # the mutation: eligible that day
    assert abs((r["F03"] - same_day).iloc[-60:].std() - want) > 1e-9 * want
    assert sigma.at[ASOF, "F03"] == pytest.approx(want, rel=1e-12)


@pytest.mark.parametrize("fn", ["after_yield", "after_cap_yield", "after_cap_risk"])
def test_an_eligible_fund_with_no_history_row_today_is_unmeasured_and_named(fn):
    p = _one_event(ASOF, "F07", ASOF, 0.5)
    hd = pd.to_datetime(p["hist"]["date"]).dt.date
    p["hist"] = p["hist"][~(p["hist"]["symbol"].isin(["F04", "F09"]) & (hd == ASOF))]
    with pytest.raises(engine.Unmeasured, match=r"no row on 2026-03-13 for 2 eligible fund\(s\) \['F04', 'F09'\]"):
        getattr(V, fn)(ASOF, p)
    gone = _one_event(ASOF, "F07", ASOF, 0.5)
    gone["hist"] = gone["hist"][gone["hist"]["symbol"] != "F04"]                 # Yahoo returned nothing for F04
    with pytest.raises(engine.Unmeasured, match=r"\['F04'\]"):
        getattr(V, fn)(ASOF, gone)


def test_a_fund_not_eligible_today_needs_no_history_row():
    p = _one_event(ASOF, "F07", ASOF, 0.5, hist=_hist(low_volume={"F04"}))
    p["hist"] = p["hist"][p["hist"]["symbol"] != "F04"]
    assert "F04" not in base.eligible(p["px"], ASOF)
    assert not V.after_yield(ASOF, p).empty and not V.after_cap_risk(ASOF, p).empty


def test_a_bad_print_is_checked_only_where_a_sigma_the_book_reads_can_see_it():
    t = DAYS.index(ASOF)
    first = t - V.TAU_WINDOW - V.SIGMA_WINDOW
    want = V.after_cap_risk(ASOF, _one_event(ASOF, "F07", ASOF, 0.1))
    for k, refused in ((first - 1, False), (first, True), (t - 3, True)):
        p = _one_event(ASOF, "F07", ASOF, 0.1)
        h = p["hist"]
        h.loc[(h["symbol"] == "F02") & (pd.to_datetime(h["date"]).dt.date == DAYS[k]), "adj_close"] = 0.0
        if refused:
            with pytest.raises(engine.Unmeasured, match=f"non-positive adjusted close.*{DAYS[k]}"):
                V.after_cap_risk(ASOF, p)
        else:
            assert V.after_cap_risk(ASOF, p).to_dict() == pytest.approx(want.to_dict(), rel=1e-12)


def test_an_ex_date_off_the_calendar_is_refused_only_inside_the_tau_window():
    p = _one_event(ASOF, "F07", ASOF, 0.1)
    sigma, el = V.residual_sigma(ASOF, p["hist"])
    w0 = sigma.index[len(sigma.index) - 1 - V.TAU_WINDOW]
    old_sat = previous_trading_day(previous_trading_day(w0))
    while old_sat.weekday() != 5:
        old_sat -= dt.timedelta(days=1)
    recent_sat = ASOF - dt.timedelta(days=6)                                    # 2026-03-07, a Saturday
    assert not is_trading_day(old_sat) and not is_trading_day(recent_sat)

    def extra(x):
        return pd.concat([p["divhist"], pd.DataFrame([{"ex_date": pd.Timestamp(x), "symbol": "F01", "amount": 0.1}])])
    assert V.tau(ASOF, sigma, el, extra(old_sat)) == V.tau(ASOF, sigma, el, p["divhist"])
    with pytest.raises(engine.ShadowError, match="not exchange sessions"):
        V.tau(ASOF, sigma, el, extra(recent_sat))


# ------------------------------------------------------------------ sigma, tau and the risk weights

def test_sigma_is_the_std_of_return_less_the_eligible_basket_over_60_sessions():
    h = _upto(_hist(), ASOF)
    sigma, el = V.residual_sigma(ASOF, h)
    adj = h.assign(date=pd.to_datetime(h["date"]).dt.date).pivot(index="date", columns="symbol", values="adj_close")
    r = adj / adj.shift(1) - 1
    resid = r.sub(r.mean(axis=1), axis=0)                                    # every fund eligible every day here
    want = resid.iloc[-60:]["F03"].std()
    assert sigma.at[ASOF, "F03"] == pytest.approx(want, rel=1e-12)
    assert el.loc[ASOF].all()


def test_a_missing_close_removes_two_returns_and_too_few_leave_no_sigma():
    gap = DAYS[DAYS.index(ASOF) - 5]
    h = _upto(_hist(skip={("F03", gap)}), ASOF)
    sigma, _ = V.residual_sigma(ASOF, h)
    adj = h.assign(date=pd.to_datetime(h["date"]).dt.date).pivot(index="date", columns="symbol", values="adj_close")
    adj = adj.reindex([d for d in DAYS if d <= ASOF])
    r = adj / adj.shift(1) - 1
    el = pd.DataFrame(True, index=r.index, columns=r.columns)
    el.loc[gap, "F03"] = False                                               # no row that day: not eligible
    basket = r.where(el.shift(1, fill_value=False)).mean(axis=1)
    x = (r["F03"] - basket).iloc[-60:]
    assert x.isna().sum() == 2 and sigma.at[ASOF, "F03"] == pytest.approx(x.std(), rel=1e-12)
    short = _upto(_hist(skip={("F03", d) for d in DAYS[DAYS.index(ASOF) - 25:DAYS.index(ASOF)]}), ASOF)
    assert np.isnan(V.residual_sigma(ASOF, short)[0].at[ASOF, "F03"])     # 34 of 60: no sigma


def test_tau_is_the_scaled_median_sigma_over_event_name_days_of_the_252_sessions_before_the_asof():
    sess = [d for d in DAYS if d <= ASOF]
    sigma = pd.DataFrame({s: np.linspace(0.001, 0.02, len(sess)) * (1 + k) for k, s in enumerate(SYMS[:3])}, index=sess)
    el = pd.DataFrame(True, index=sess, columns=sigma.columns)
    t = len(sess) - 1
    xs = [ASOF, sess[t - 100], sess[t - 252], sess[t - 300]]          # at the asof; inside; edge; outside
    div = pd.DataFrame([{"ex_date": pd.Timestamp(x), "symbol": "F01", "amount": 0.1} for x in xs])
    window = set(sess[t - 252:t])
    pool = [sigma.at[u, "F01"] for x in xs for u in (previous_trading_day(x), x, next_trading_day(x)) if u in window]
    assert len(pool) == 1 + 3 + 2                                        # X=D via u=D-1; X-1..X+1; X and X+1
    with pytest.raises(engine.Unmeasured, match="tau needs 30"):
        V.tau(ASOF, sigma, el, div)
    div = pd.concat([div, pd.DataFrame([{"ex_date": pd.Timestamp(sess[t - 20 * k]), "symbol": s, "amount": 0.1}
                                        for k in range(1, 12) for s in SYMS[:3]])])
    pool = {(u, s): sigma.at[u, s] for x, s in div[["ex_date", "symbol"]].itertuples(index=False)
            for u in (previous_trading_day(x.date()), x.date(), next_trading_day(x.date())) if u in window}
    got, n = V.tau(ASOF, sigma, el, div)
    assert n == len(pool) and got == pytest.approx(0.05 * float(np.median(list(pool.values()))), rel=1e-12)
    el2 = el.copy()
    el2.loc[sess[t - 20], "F00"] = False                                 # not eligible that day: out of the pool
    assert V.tau(ASOF, sigma, el2, div)[1] == n - sum(1 for (u, s) in pool if u == sess[t - 20] and s == "F00")


def _risk_case(monkeypatch, sig_of: dict, n_long: int, tau=0.0004):
    names = sorted(sig_of)
    longs = [f"L{k:02d}" for k in range(n_long)]
    monkeypatch.setattr(base, "eligible", lambda px, asof: sorted(names + longs))
    sess = [d for d in DAYS if d <= ASOF]
    sigma = pd.DataFrame({s: [v] * len(sess) for s, v in sig_of.items()}, index=sess)
    monkeypatch.setattr(V, "residual_sigma", lambda asof, hist: (sigma, sigma.notna()))
    monkeypatch.setattr(V, "tau", lambda *a: (tau, 999))
    hist = pd.DataFrame({"date": pd.Timestamp(ASOF), "symbol": names + longs, "close": 10.0, "adj_close": 10.0})
    p = {"px": pd.DataFrame({"date": [pd.Timestamp(ASOF)]}), "hist": hist, "divhist": None,
         "exdates": _ex([(_prev(ASOF, 9), s, ASOF, 0.1) for s in names])}
    return V.after_cap_risk(ASOF, p)


def test_risk_weights_are_tau_over_sigma_capped_per_name_and_per_side(monkeypatch):
    w = _risk_case(monkeypatch, {"A": 0.008, "B": 0.002}, n_long=20)
    assert w["A"] == pytest.approx(-0.05) and w["B"] == pytest.approx(-0.10)          # 0.0004 / 0.002 = 0.2 -> cap
    assert w[w > 0].tolist() == pytest.approx([0.15 / 20] * 20)
    w = _risk_case(monkeypatch, {f"S{k:02d}": 0.002 for k in range(8)}, n_long=20)   # 8 x 0.10 = 0.8 -> 0.5
    assert w[w < 0].tolist() == pytest.approx([-0.5 / 8] * 8) and w[w > 0].sum() == pytest.approx(0.5)
    w = _risk_case(monkeypatch, {"A": 0.008, "B": 0.002}, n_long=1)                  # one long would be 0.15
    assert w["L00"] == pytest.approx(0.10) and w[["A", "B"]].tolist() == pytest.approx([-0.05 / 1.5, -0.10 / 1.5])
    for nl in (1, 3, 40):
        for sig in ({"A": 0.001}, {f"S{k}": 0.004 + 0.001 * k for k in range(15)}):
            w = _risk_case(monkeypatch, sig, n_long=nl)
            assert w.abs().max() <= V.NAME_CAP + 1e-15 and w.sum() == pytest.approx(0.0, abs=1e-12)
            assert w[w < 0].sum() >= -V.SIDE_CAP - 1e-12 and not w.isna().any()


def test_a_short_with_no_sigma_is_unmeasured_and_a_one_sided_day_is_flat(monkeypatch):
    with pytest.raises(engine.Unmeasured, match="no residual sigma"):
        _risk_case(monkeypatch, {"A": np.nan}, n_long=5)
    assert _risk_case(monkeypatch, {"A": 0.005}, n_long=0).empty


def test_the_risk_book_edge_cases_on_real_computations():
    p = _panels(ex_rows=[])
    assert V.after_cap_risk(ASOF, p).empty                                       # no event
    p = _panels(ex_rows=[(_prev(ASOF, 9), "F07", ASOF, 0.1)])
    w = V.after_cap_risk(ASOF, p)                                               # one event: one short, capped
    sigma, el = V.residual_sigma(ASOF, p["hist"])
    tau, _ = V.tau(ASOF, sigma, el, p["divhist"])
    assert w["F07"] == pytest.approx(-min(tau / sigma.at[ASOF, "F07"], V.NAME_CAP))
    assert len(w) == 12 and not w.isna().any() and w.sum() == pytest.approx(0.0, abs=1e-12)
    h = _hist(skip={("F07", ASOF)})                                             # missing price today: not held
    assert V.after_cap_risk(ASOF, _panels(hist=h, ex_rows=[(_prev(ASOF, 9), "F07", ASOF, 0.1)])).empty


def test_the_parents_shorts_and_longs_are_the_risk_books(monkeypatch):
    p = _panels(ex_rows=[(_prev(ASOF, 9), "F01", ASOF, 0.1), (_prev(ASOF, 9), "F02", _prev(ASOF), 0.1),
                         (_prev(ASOF, 9), "F03", next_trading_day(ASOF), 0.1)])
    w, parent = V.after_cap_risk(ASOF, p), base.after(ASOF, p)
    assert set(w.index) == set(parent.index) and (np.sign(w) == np.sign(parent.reindex(w.index))).all()


# ------------------------------------------------------------------ through the engine

def _book_file(tmp, slug, fn):
    f = tmp / f"{slug}.json"
    f.write_text(json.dumps({"slug": slug, "card": "x", "signal": f"shadow.signals.cef_exdate_variants:{fn}",
        "panels": {"px": {"path": "px.parquet", "date_col": "date", "required_asof": True},
                   "exdates": {"path": "ex.parquet", "date_col": "first_seen", "required_asof": False},
                   "hist": {"path": "hist.parquet", "date_col": "date", "required_asof": True},
                   "divhist": {"path": "div.parquet", "date_col": "ex_date", "required_asof": False}},
        "refresh": [], "fill": "next_close", "notional_usd": 1_000_000, "started": "2026-01-02", "enabled": True}))
    return book_mod.load(f)


@pytest.mark.parametrize("fn", ["after_yield", "after_cap_yield", "after_cap_risk"])
def test_a_decision_is_unchanged_when_every_later_row_is_removed_from_the_files(tmp_path, fn):
    hist, div = _hist(seed=7), _div()
    ex = _ex([(_prev(ASOF, 9), "F00", ASOF, 0.2), (_prev(ASOF, 9), "F05", next_trading_day(ASOF), 0.2),
              (_prev(ASOF, 9), "F09", _prev(ASOF), 0.01),
              (next_trading_day(ASOF), "F06", next_trading_day(ASOF), 0.3),      # first seen after D: invisible
              (_prev(ASOF, 9), "F11", DAYS[DAYS.index(ASOF) + 10], 0.2)])
    weights = []
    for k, cut in enumerate((None, ASOF)):
        st = tmp_path / f"s{k}"
        (st / "panels").mkdir(parents=True)
        h = hist if cut is None else _upto(hist, cut)
        h[["date", "symbol", "close", "volume"]].to_parquet(st / "panels" / "px.parquet")
        h.to_parquet(st / "panels" / "hist.parquet")
        (div if cut is None else _upto(div, cut, "ex_date")).to_parquet(st / "panels" / "div.parquet")
        (ex if cut is None else _upto(ex, cut, "first_seen")).to_parquet(st / "panels" / "ex.parquet")
        b = _book_file(tmp_path, f"b{k}", fn)
        res = engine.decide(b, st, ASOF, now=dt.datetime.combine(ASOF, dt.time(18, 50), tzinfo=engine.NY))
        assert res["status"] == "DECIDED", res
        weights.append(json.loads((st / f"b{k}" / "decisions" / f"{ASOF}.json").read_text())["weights"])
    assert weights[0] == weights[1] and weights[0]
    assert all(np.isfinite(v) for v in weights[0].values()) and "F06" not in {s for s, v in weights[0].items() if v < 0}


# ------------------------------------------------------------------ the book files

def test_the_three_book_files_load_and_point_at_these_signals():
    loaded = book_mod.load_all(BOOKS)                                    # also checks compare_to and notional
    books, order = {b.slug: b for b in loaded}, [b.slug for b in loaded]
    for slug, (parent, fn) in VARIANTS.items():
        b, p = books[slug], books[parent]
        assert b.signal_fn() is fn and b.card == CARD and b.compare_to == parent
        assert (b.public, b.enabled, b.fill, b.notional_usd, b.decides) == (False, True, p.fill, p.notional_usd, "any")
        # team lead 2026-12-06: books run oldest-first by start date, so these take the push day and run after
        # every live sleeve; the parent starts earlier, so its px and ex-date refresh runs first in either order
        assert b.started == dt.date(2026, 12, 24) and b.started > p.started      # moved with the push, never before it
        pp = {x.name: x for x in p.panels}
        bp = {x.name: x for x in b.panels}
        assert {k: bp[k] for k in pp} == pp                              # the parent's panels, the same files
        assert {(x.name, x.path, x.date_col, x.required_asof) for x in b.panels if x.name not in pp} == {
            ("hist", "cef_v1_hist_px.parquet", "date", True), ("divhist", "cef_v1_divhist.parquet", "ex_date", False)}
        assert order.index(slug) > order.index("cef_exdate_after")       # the parent's px and ex-date refresh runs first


def test_the_history_is_refreshed_once_by_the_first_variant_in_load_order_and_it_is_enabled():
    """The nightly run refreshes then decides each enabled book in file-name order, so one refresh in the
    first variant serves all three on the same pull; if that book is off, the others' required history panel
    goes stale and they are Unmeasured, never decided on an old pull. The three share one start date, so an
    order by start date keeps them together."""
    loaded = [b for b in book_mod.load_all(BOOKS) if b.slug in VARIANTS]
    first, rest = loaded[0], loaded[1:]
    assert len({b.started for b in loaded}) == 1
    assert first.slug == "cef_exdate_after_cap_risk" and first.enabled
    assert first.refresh == (("python3", "-B", "-m", "shadow.fetch.cef_exdate_hist", "cef_v1"),)
    assert all(b.refresh == () for b in rest)


def test_the_fetcher_writes_its_own_files_only():
    taken = {"cef_v1_px.parquet", "cef_v1_exdates.parquet", "cef_v1_exdates_seen.parquet"}
    mine = {cef_exdate_hist.PX_FILE.format(u="cef_v1"), cef_exdate_hist.DIV_FILE.format(u="cef_v1")}
    assert mine == {"cef_v1_hist_px.parquet", "cef_v1_divhist.parquet"} and not mine & taken


def _yahoo_frame(symbols=("AAA", "BBB")):
    idx = pd.DatetimeIndex(["2026-12-03", "2026-12-04"], name="Date")
    fields = ["Adj Close", "Close", "Dividends", "High", "Low", "Open", "Stock Splits", "Volume"]
    raw = pd.DataFrame(10.0, index=idx, columns=pd.MultiIndex.from_product([fields, list(symbols)]))
    raw["Dividends"] = 0.0
    raw["Stock Splits"] = 0.0
    raw.loc["2026-12-04", ("Dividends", symbols[0])] = 0.1
    return raw


@pytest.fixture
def stub_yahoo(monkeypatch, tmp_path):
    """A yfinance module that never touches the network, and a state dir of the test's own."""
    calls, release = [], threading.Event()
    mod = types.ModuleType("yfinance")
    mod.behaviour = "answer"

    def download(**kw):
        calls.append(kw)
        if mod.behaviour == "stall":
            release.wait(30)
        return _yahoo_frame()

    mod.download = download
    monkeypatch.setitem(sys.modules, "yfinance", mod)
    monkeypatch.setenv("SHADOW_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(cef_exdate_hist.common, "universe", lambda name: ["AAA", "BBB"])
    monkeypatch.setattr(cef_exdate_hist.common, "last_closed_date", lambda *a, **k: dt.date(2026, 12, 4))
    yield mod, calls, tmp_path / "state" / "panels"
    release.set()


def test_every_yahoo_request_carries_an_explicit_timeout(stub_yahoo):
    mod, calls, panels = stub_yahoo
    assert cef_exdate_hist.main(["cef_v1"]) == 0
    assert len(calls) == 1 and calls[0]["timeout"] == cef_exdate_hist.TIMEOUT_S > 0
    assert sorted(f.name for f in panels.iterdir()) == ["cef_v1_divhist.parquet", "cef_v1_hist_px.parquet"]


def test_a_download_past_the_deadline_writes_nothing_and_exits_non_zero_naming_it(stub_yahoo, monkeypatch, capsys):
    mod, calls, panels = stub_yahoo
    mod.behaviour = "stall"
    monkeypatch.setattr(cef_exdate_hist, "DEADLINE_S", 0.3)
    assert cef_exdate_hist.main(["cef_v1"]) == 1
    err = capsys.readouterr().err
    assert "0.3 s deadline" in err and "nothing written" in err
    assert not panels.exists() or not any(panels.iterdir())


def test_batches_hold_a_few_funds_each_and_give_the_same_panels_as_one_download(stub_yahoo, monkeypatch):
    mod, calls, panels = stub_yahoo
    syms = [f"F{i:02d}" for i in range(23)]
    monkeypatch.setattr(cef_exdate_hist.common, "universe", lambda name: syms[::-1])

    def download(**kw):
        calls.append(kw)
        raw = _yahoo_frame(kw["tickers"])
        for i, s in enumerate(kw["tickers"]):
            raw[("Close", s)] = float(s[1:])
        return raw

    mod.download = download
    out = {}
    for batch in (10, 1000):
        calls.clear()
        monkeypatch.setattr(cef_exdate_hist, "BATCH", batch)
        assert cef_exdate_hist.main(["cef_v1"]) == 0
        assert sum((c["tickers"] for c in calls), []) == syms and max(len(c["tickers"]) for c in calls) <= batch
        out[batch] = [pd.read_parquet(panels / f) for f in ("cef_v1_hist_px.parquet", "cef_v1_divhist.parquet")]
        assert len(calls) == (3 if batch == 10 else 1)
    pd.testing.assert_frame_equal(out[10][0], out[1000][0])
    assert out[10][0][["date", "symbol"]].equals(out[10][0][["date", "symbol"]].sort_values(["date", "symbol"]))
    assert sorted(out[10][1]["symbol"]) == ["F00", "F10", "F20"]       # one payer in each stub download


def test_one_deadline_covers_every_batch_together(stub_yahoo, monkeypatch, capsys):
    import time
    mod, calls, panels = stub_yahoo
    monkeypatch.setattr(cef_exdate_hist.common, "universe", lambda name: [f"F{i:02d}" for i in range(20)])
    monkeypatch.setattr(cef_exdate_hist, "BATCH", 2)
    monkeypatch.setattr(cef_exdate_hist, "DEADLINE_S", 0.5)

    def download(**kw):
        calls.append(kw)
        time.sleep(0.2)                 # each batch alone is inside the deadline; the ten together are not
        return _yahoo_frame(kw["tickers"])

    mod.download = download
    assert cef_exdate_hist.main(["cef_v1"]) == 1
    assert "0.5 s deadline" in capsys.readouterr().err and len(calls) < 10
    assert not panels.exists() or not any(panels.iterdir())


def test_the_deadline_bounds_the_whole_download_well_inside_the_nightly_refresh_limit():
    from shadow import nightly
    assert 0 < cef_exdate_hist.TIMEOUT_S < cef_exdate_hist.DEADLINE_S <= 120 < nightly.REFRESH_TIMEOUT_S


def test_a_variant_with_no_scores_beside_a_parent_with_scores_renders(tmp_path):
    """The 2026-12-03 failure, on these books' own files: the first night of a variant has no scores.csv."""
    books = [b for b in book_mod.load_all(BOOKS) if b.slug in VARIANTS or b.slug in {"cef_exdate_after", "cef_exdate_after_cap"}]
    st = tmp_path / "state"
    for slug in ("cef_exdate_after", "cef_exdate_after_cap"):
        (st / slug).mkdir(parents=True)
        pd.DataFrame([{**{k: "" for k in engine.SCORE_FIELDS}, "date": "2026-12-04", "prev": "2026-12-03",
                       "status": "SCORED", "pnl_price_usd": 5.0, "pnl_total_usd": 5.0, "gross": 1.0, "net": 0.0,
                       "n_names": 80, "decision_asof": "2026-12-02", "label": "SIMULATED"}]).to_csv(st / slug / "scores.csv", index=False)
    page = scoreboard.render(books, st, late={b.slug: [] for b in books}, today=dt.date(2026, 12, 4), private=True)
    for slug, (parent, _) in VARIANTS.items():
        assert f"| {slug} | {parent} | 0 | not both scored 1, different decision 0, different panels 0 | none | none |" in page
