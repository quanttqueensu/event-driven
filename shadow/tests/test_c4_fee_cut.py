"""c4_fee_cut: the fee known before the as-of date, the core study's proxy fit, the cut, no lookahead, and the
nightly run beside a scored c4_mirror. Synthetic data: these test the code, never a market claim."""
import dataclasses
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ops.schedule.nyse_calendar import next_trading_day
from shadow import book as book_mod
from shadow import engine, nightly
from shadow.fetch import c4_etf as fetch
from shadow.fetch import c4_plans
from shadow.fetch import ibkr_borrow as ib
from shadow.signals import c4_fee_cut as sig
from shadow.signals import c4_pcef_hedge as pcef
from shadow.signals.c4_hedge import LookaheadError, sessions_to
from shadow.tests.test_nightly import FakeSrc, _check

BOOKS = Path(__file__).resolve().parents[1] / "books"
CARD = "private: simonjarviss/quantt-research, desk/"
UTC = dt.timezone.utc
A = dt.date(2026, 6, 15)                 # a Monday session
FUNDS = ("AAA", "BBB", "CCC")


# ------------------------------------------------------------------ synthetic world

def world_px(asof=A, n=300, after=4, seed=3):
    """Adjusted closes for the 19 candidates, PCEF, XMPT and three funds on the exchange's sessions to a few after
    `asof`. AAA loads on XLU with one lag, BBB on PFF with one lag, CCC on SPY; CCC has a gap."""
    days = sessions_to(asof, n)
    for _ in range(after):
        days.append(next_trading_day(days[-1]))
    rng = np.random.default_rng(seed)
    F = rng.normal(0, 0.01, (len(days), 4))
    load = {e: rng.normal(0, 1, 4) for e in sig.CANDIDATES}
    R = {e: F @ load[e] * 0.5 + rng.normal(0, 0.004, len(days)) for e in sig.CANDIDATES}
    lag = lambda x: np.concatenate([[0.0], x[:-1]])                       # noqa: E731
    R["AAA"] = 0.9 * R["XLU"] + 0.3 * lag(R["XLU"]) + rng.normal(0, 0.006, len(days))
    R["BBB"] = 0.5 * R["PFF"] + 0.4 * lag(R["PFF"]) + rng.normal(0, 0.006, len(days))
    R["CCC"] = 1.1 * R["SPY"] + rng.normal(0, 0.008, len(days))
    # the CEF ETFs, drawn after everything above so the bond/equity golden values are unchanged
    R["PCEF"] = 0.6 * R["SPY"] + 0.3 * lag(R["PFF"]) + rng.normal(0, 0.005, len(days))
    R["XMPT"] = 0.7 * R["MUB"] + rng.normal(0, 0.004, len(days))
    rows = []
    for s, r in R.items():
        p = 50.0 * np.cumprod(1.0 + r)
        for k, d in enumerate(days):
            if s == "CCC" and 100 <= k < 130:
                continue                                                  # a 30-session gap
            rows.append({"date": pd.Timestamp(d), "symbol": s, "close": p[k], "adj_close": p[k], "volume": 1e5})
    return pd.DataFrame(rows), days


# The private study's own functions on the same panel, run 2026-12-05: `cef_proxy(sizing="beta")` with every fund
# mapped to PCEF, and part (c)'s PCEF overlay (the 2026-11-24 study's `dimson_betas`, window 252, lags 2, min_obs 126, then the lane's `overlay`) on
# the plan AAA -0.2, BBB +0.15, CCC -0.05 at A.
GOLDEN_CEF = {"AAA": ("PCEF", -0.6594436290489117), "BBB": ("PCEF", 0.1087174656178678),
              "CCC": ("PCEF", 0.9566364594237031)}
GOLDEN_PCEF_BETA = {"AAA": -0.6529353627656455, "BBB": 0.09221227584942124, "CCC": 1.1148389906582292}
GOLDEN_PCEF_LEG = -0.08867696439763083

# The private study's own fit on this panel, its `proxy_betas` (one Dimson lag, 252 rows strictly before t, 200 joint rows, best R^2), on the returns of
# `world_px()` with the candidates in sig.CANDIDATES order; run 2026-12-05 from the private research
# repository. Not copied from anywhere else.
GOLDEN = {
    "AAA": ("XLU", 1.3004821017752968),
    "BBB": ("PFF", 0.8688339086339764),
    "CCC": ("SPY", 1.1495825889293663),
}


def fees_frame(rows):
    """rows: (first_seen date, sym, feerate or None, listed). One stamp per first_seen date at 19:00 New York."""
    out = []
    for d, s, f, listed in rows:
        at = dt.datetime.combine(d, dt.time(19, 0), tzinfo=engine.NY)
        out.append({"first_seen": pd.Timestamp(d), "stamp": pd.Timestamp(dt.datetime.combine(d, dt.time(18, 45))),
                    "fetched_at": pd.Timestamp(at).tz_convert("UTC"), "sym": s, "listed": listed,
                    "feerate": np.nan if f is None else float(f), "feerate_raw": None if f is not None or not listed else "NA"})
    return pd.DataFrame(out, columns=fetch.FEE_COLS)


def plans_frame(asof, rows, *, equity=10_000.0, sha="abc"):
    return pd.DataFrame([{"asof": pd.Timestamp(asof), "session_date": pd.Timestamp(next_trading_day(asof)),
                          "plan_sha": sha, "equity": equity, "symbol": s, "shares": q, "close": c} for s, q, c in rows],
                        columns=c4_plans.COLUMNS)


def prev_sessions(asof, k):
    return sessions_to(asof, k + 1)[0]


# ------------------------------------------------------------------ the proxy fit

def test_proxy_fit_equals_the_core_studys_on_a_synthetic_panel():
    assert GOLDEN, "the golden values are missing"
    px, _ = world_px()
    proxy, beta = sig.proxy_fit(A, px[px["date"].dt.date <= A], list(GOLDEN))
    for f, (e, b) in GOLDEN.items():
        assert proxy[f] == e, f
        assert beta[f] == pytest.approx(b, abs=1e-9), f


def test_proxy_fit_matches_an_independent_ols():
    import statsmodels.api as sm
    px, _ = world_px()
    px = px[px["date"].dt.date <= A]
    proxy, beta = sig.proxy_fit(A, px, list(FUNDS))
    adj = px.pivot(index="date", columns="symbol", values="adj_close")
    r = adj.pct_change(fill_method=None)
    rows = r.index[r.index < pd.Timestamp(A)][-sig.WINDOW:]
    for f in FUNDS:
        best = None
        for e in sig.CANDIDATES:
            d = pd.concat({"y": r[f], "x0": r[e], "x1": r[e].shift(1)}, axis=1).loc[rows].dropna()
            fit = sm.OLS(d["y"], sm.add_constant(d[["x0", "x1"]])).fit()
            if best is None or fit.rsquared > best[0]:
                best = (fit.rsquared, e, fit.params["x0"] + fit.params["x1"])
        assert proxy[f] == best[1] and beta[f] == pytest.approx(best[2], abs=1e-10), f
    assert (proxy["AAA"], proxy["BBB"], proxy["CCC"]) == ("XLU", "PFF", "SPY")


def test_the_asof_rows_own_return_never_reaches_the_fit():
    px, _ = world_px()
    px = px[px["date"].dt.date <= A]
    base = sig.proxy_fit(A, px, list(FUNDS))
    moved = px.copy()
    moved.loc[moved["date"].dt.date == A, "adj_close"] *= 3.0
    got = sig.proxy_fit(A, moved, list(FUNDS))
    assert base[0].equals(got[0]) and base[1].equals(got[1])
    day_before = px.copy()
    day_before.loc[(day_before["date"].dt.date == prev_sessions(A, 1)) & (day_before["symbol"] == "AAA"), "adj_close"] *= 1.05
    assert sig.proxy_fit(A, day_before, ["AAA"])[1]["AAA"] != base[1]["AAA"]


def test_a_price_panel_past_the_asof_raises():
    px, _ = world_px()
    with pytest.raises(LookaheadError):
        sig.proxy_fit(A, px, ["AAA"])


def test_one_missing_etf_bar_is_masked_for_that_pair_and_never_makes_the_book_unmeasured():
    """Reviewer, 2026-12-06: one missing AMLP bar used to make every fit Unmeasured for a year."""
    px, _ = world_px()
    px = px[px["date"].dt.date <= A]
    base = sig.proxy_fit(A, px, list(FUNDS))
    gap = px[~((px["symbol"].isin(["AMLP", "MUB"])) & (px["date"].dt.date == prev_sessions(A, 40)))]
    got = sig.proxy_fit(A, gap, list(FUNDS))
    assert got[0].equals(base[0]) and got[1].equals(base[1])          # neither was chosen: nothing moves
    chosen = px[~((px["symbol"] == "XLU") & (px["date"].dt.date == prev_sessions(A, 40)))]
    p, b = sig.proxy_fit(A, chosen, ["AAA"])                          # the chosen ETF's gap: masked, still fitted
    assert p["AAA"] == "XLU" and np.isfinite(b["AAA"]) and b["AAA"] != base[1]["AAA"]
    no_amlp = px[px["symbol"] != "AMLP"]                              # a candidate with no rows: never chosen
    assert sig.proxy_fit(A, no_amlp, list(FUNDS))[0].equals(base[0])


def test_a_fund_without_a_fit_is_unmeasured():
    px, _ = world_px()
    px = px[px["date"].dt.date <= A]
    short = px[~((px["symbol"] == "AAA") & (px["date"].dt.date < prev_sessions(A, 150)))]
    with pytest.raises(engine.Unmeasured, match="AAA"):
        sig.proxy_fit(A, short, ["AAA"])
    with pytest.raises(engine.Unmeasured, match="ZZZ"):
        sig.proxy_fit(A, px, ["ZZZ"])


# ------------------------------------------------------------------ the fee known at the decision

D1, D5, D6 = prev_sessions(A, 1), prev_sessions(A, 5), prev_sessions(A, 6)


def test_a_stamp_first_seen_on_the_asof_date_is_not_read():
    f = fees_frame([(D1, "AAA", 2.0, True), (A, "AAA", 50.0, True)])
    assert sig.fee_known(A, f, ["AAA"])["AAA"] == 2.0


def test_the_fee_is_at_most_five_sessions_old_and_none_at_all_is_unmeasured():
    assert sig.fee_known(A, fees_frame([(D5, "AAA", 3.0, True)]), ["AAA"])["AAA"] == 3.0
    old = fees_frame([(D6, "AAA", 3.0, True), (D1, "BBB", 1.0, True)])
    assert np.isnan(sig.fee_known(A, old, ["AAA"])["AAA"])
    with pytest.raises(engine.Unmeasured, match="no IBKR borrow stamp"):
        sig.fee_known(A, fees_frame([(D6, "AAA", 3.0, True), (A, "AAA", 3.0, True)]), ["AAA"])


def test_the_latest_number_counts_and_a_later_na_does_not_erase_it():
    f = fees_frame([(D5, "AAA", 30.0, True), (D1, "AAA", 4.0, True), (D5, "BBB", 12.0, True), (D1, "BBB", None, True),
                    (D1, "CCC", None, False)])
    got = sig.fee_known(A, f, ["AAA", "BBB", "CCC", "DDD"])
    assert got["AAA"] == 4.0 and got["BBB"] == 12.0 and got.iloc[2:].isna().all()


def test_a_name_absent_from_the_newest_stamp_is_cut_not_carried():
    """Reviewer, 2026-12-06: LDP listed Tuesday, absent Wednesday and Thursday; the Friday decision cuts it."""
    tue, wed, thu, fri = dt.date(2026, 6, 9), dt.date(2026, 6, 10), dt.date(2026, 6, 11), dt.date(2026, 6, 12)
    f = fees_frame([(tue, "LDP", 2.0, True), (wed, "LDP", None, False), (thu, "LDP", None, False),
                    (tue, "AAA", 1.0, True), (wed, "AAA", 1.0, True), (thu, "AAA", 1.0, True)])
    got = sig.fee_known(fri, f, ["LDP", "AAA"])
    assert np.isnan(got["LDP"]) and got["AAA"] == 1.0
    assert sig.fee_known(wed, f[f["first_seen"].dt.date <= wed], ["LDP"])["LDP"] == 2.0   # Wednesday reads Tuesday
    no_row = f[~((f["sym"] == "LDP") & (f["first_seen"].dt.date > tue))]   # absent with no row at all: the same
    assert np.isnan(sig.fee_known(fri, no_row, ["LDP"])["LDP"])
    # and through the rule: BBB listed three sessions back, absent since, is cut to its ETF
    plans = plans_frame(A, [("BBB", -50, 40.0), ("DDD", 30, 10.0)])
    fees = fees_frame([(prev_sessions(A, 3), "BBB", 1.0, True), (D1, "DDD", 1.0, True)])
    w = sig.fee_cut(A, _panels(plans, fees))
    assert "BBB" not in w.index and w["PFF"] == pytest.approx(-0.2 * GOLDEN["BBB"][1], abs=1e-9)


def test_a_fee_row_past_the_asof_or_fetched_on_it_raises():
    with pytest.raises(LookaheadError):
        sig.fee_known(A, fees_frame([(next_trading_day(A), "AAA", 1.0, True)]), ["AAA"])
    f = fees_frame([(D1, "AAA", 1.0, True)])
    f["fetched_at"] = pd.Timestamp(dt.datetime.combine(A, dt.time(9, 0), tzinfo=engine.NY)).tz_convert("UTC")
    with pytest.raises(LookaheadError):
        sig.fee_known(A, f, ["AAA"])


# ------------------------------------------------------------------ the rule

def _panels(plans, fees, px=None):
    if px is None:
        px, _ = world_px()
    return {sig.PLANS: plans, sig.FEES: fees, sig.PX: px[px["date"].dt.date <= A]}


def test_a_short_at_or_above_the_cutoff_or_of_unknown_fee_goes_to_its_proxy_and_the_rest_is_c4s_plan():
    plans = plans_frame(A, [("AAA", -100, 20.0), ("BBB", -50, 40.0), ("CCC", -10, 50.0), ("DDD", 30, 10.0),
                            ("EEE", -20, 10.0), ("FFF", 40, 5.0)])
    fees = fees_frame([(D1, "AAA", 10.0, True), (D1, "BBB", None, True), (D1, "DDD", 80.0, True),
                       (D1, "EEE", 9.99, True), (D1, "FFF", 3.0, True)])                  # CCC not listed
    w = sig.fee_cut(A, _panels(plans, fees))
    proxy, beta = sig.proxy_fit(A, _panels(plans, fees)[sig.PX], ["AAA", "BBB", "CCC"])
    want = {"DDD": 0.03, "EEE": -0.02, "FFF": 0.02}
    for f, wt in (("AAA", -0.2), ("BBB", -0.2), ("CCC", -0.05)):
        want[proxy[f]] = want.get(proxy[f], 0.0) + wt * beta[f]
    assert w.to_dict() == pytest.approx(want, abs=1e-15)
    assert not {"AAA", "BBB", "CCC"} & set(w.index)


def test_a_plan_with_no_cut_short_is_c4s_plan_unchanged():
    plans = plans_frame(A, [("AAA", -100, 20.0), ("DDD", 30, 10.0)])
    w = sig.fee_cut(A, _panels(plans, fees_frame([(D1, "AAA", 0.5, True)])))
    assert w.to_dict() == {"AAA": -0.2, "DDD": 0.03}
    longs = plans_frame(A, [("DDD", 30, 10.0)])
    assert sig.fee_cut(A, _panels(longs, fees_frame([]))).to_dict() == {"DDD": 0.03}


def test_a_plan_holding_a_candidate_etf_refuses():
    with pytest.raises(engine.ShadowError, match="SPY"):
        sig.fee_cut(A, _panels(plans_frame(A, [("SPY", 1, 500.0)]), fees_frame([])))


# ------------------------------------------------------------------ through the engine

def test_c4s_own_amlp_hedge_is_kept_never_cut_and_does_not_refuse():
    """From 2027-01-06 C4's plan holds AMLP, which is also a candidate: the book refused every such plan. The leg
    is C4's, so it is carried whole, with no fee asked about it, and a proxy leg in AMLP adds to it."""
    px, _ = world_px()
    px = px[px["date"] <= pd.Timestamp(A)]
    fees = fees_frame([(D1, "AAA", 25.0, True), (D1, "CCC", 1.0, True)])
    rows = [("AAA", -100, 20.0), ("CCC", -50, 20.0)]
    base = sig.fee_cut(A, _panels(plans_frame(A, rows), fees, px))
    got = sig.fee_cut(A, _panels(plans_frame(A, rows + [("AMLP", -30, 50.0)]), fees, px))
    pd.testing.assert_series_equal(got.drop("AMLP"), base, check_names=False)
    assert got["AMLP"] == pytest.approx(-0.15) and got.index.is_unique
    uncut = sig.fee_cut(A, _panels(plans_frame(A, rows[1:] + [("AMLP", -30, 50.0)]), fees, px))
    assert dict(uncut) == pytest.approx({"CCC": -0.1, "AMLP": -0.15})


def _state(tmp, plans, px, fees):
    st = tmp / "state"
    (st / "panels").mkdir(parents=True)
    plans.to_parquet(st / "panels" / c4_plans.PANEL, index=False)
    px.to_parquet(st / "panels" / fetch.PX_PANEL, index=False)
    fees.to_parquet(st / "panels" / fetch.FEE_PANEL, index=False)
    return st


def _book(**over):
    return dataclasses.replace(book_mod.load(BOOKS / "c4_fee_cut.json"), refresh=(), **over)


def _morning(d):
    return dt.datetime.combine(next_trading_day(d), dt.time(7, 20), tzinfo=engine.NY).astimezone(UTC)


def test_a_decision_does_not_change_when_later_rows_are_removed(tmp_path):
    px, _ = world_px()
    later = next_trading_day(A)
    plans = pd.concat([plans_frame(A, [("AAA", -100, 20.0), ("BBB", -50, 40.0), ("DDD", 30, 10.0)]),
                       plans_frame(later, [("AAA", 10, 21.0)], sha="later")])
    fees = fees_frame([(D1, "AAA", 25.0, True), (D1, "BBB", 1.0, True), (A, "BBB", 99.0, True), (later, "BBB", 99.0, True)])
    b = _book(started=A - dt.timedelta(days=400))
    full = _state(tmp_path / "full", plans, px, fees)
    cut = _state(tmp_path / "cut", plans[plans["asof"].dt.date <= A], px[px["date"].dt.date <= A],
                 fees[fees["first_seen"].dt.date < A])
    for st in (full, cut):
        assert engine.decide(b, st, A, now=_morning(A))["status"] == "DECIDED"
    rd = lambda st: json.loads((st / b.slug / "decisions" / f"{A}.json").read_text())["weights"]   # noqa: E731
    assert rd(full) == rd(cut) and "AAA" not in rd(full) and rd(full)["BBB"] == -0.2


def test_with_no_stamp_before_the_asof_the_book_is_unmeasured_and_says_why(tmp_path):
    """The collector's first night (2026-12-02): its stamps are first seen on the as-of date, so not read."""
    px, _ = world_px()
    st = _state(tmp_path, plans_frame(A, [("AAA", -100, 20.0)]), px, fees_frame([(A, "AAA", 1.0, True)]))
    b = _book(started=A - dt.timedelta(days=400))
    res = engine.decide(b, st, A, now=_morning(A))
    assert res["status"] == "UNMEASURED" and "no IBKR borrow stamp" in res["reason"]
    assert "no IBKR borrow stamp" in (st / b.slug / "unmeasured.csv").read_text()


# ------------------------------------------------------------------ the book file

def test_the_book_file():
    b = book_mod.load(BOOKS / "c4_fee_cut.json")
    m = book_mod.load(BOOKS / "c4_mirror.json")
    raw = json.loads((BOOKS / "c4_fee_cut.json").read_text())
    assert raw["card"] == CARD
    assert (b.public, b.decides, b.compare_to, b.fill, b.notional_usd, b.enabled) == (
        False, "morning", "c4_mirror", "next_close", m.notional_usd, True)
    assert b.signal == "shadow.signals.c4_fee_cut:fee_cut"
    # the scoreboard pairs on the panels BOTH books name: only `plans`, the same file
    mine, theirs = {p.name: p for p in b.panels}, {p.name: p for p in m.panels}
    assert set(mine) & set(theirs) == {sig.PLANS} and mine[sig.PLANS] == theirs[sig.PLANS]
    assert set(mine) == {sig.PLANS, sig.PX, sig.FEES}
    assert (mine[sig.PX].path, mine[sig.FEES].path) == (fetch.PX_PANEL, fetch.FEE_PANEL)
    assert (mine[sig.FEES].date_col, mine[sig.FEES].required_asof) == ("first_seen", False)
    # it sorts before c4_mirror, so it rebuilds the plans panel itself, from the same feed, first
    order = [x.slug for x in book_mod.load_all(BOOKS)]
    assert order.index("borrow_collect") < order.index("c4_fee_cut") < order.index("c4_mirror")
    assert b.refresh[0] == m.refresh[0]
    assert b.refresh[1:] == (("python3", "-B", "-m", "shadow.fetch.c4_etf", "px"),
                             ("python3", "-B", "-m", "shadow.fetch.c4_etf", "fees"))


# ------------------------------------------------------------------ the fee panel's fetcher

HEAD = "#SYM|CUR|NAME|CON|ISIN|REBATERATE|FEERATE|AVAILABLE|FIGI|"


def _body(bof, rows):
    return "\n".join([bof, HEAD, *rows, f"#EOF|{len(rows)}"]).encode() + b"\n"


def test_fee_rows_are_one_per_stamp_and_symbol_and_fill_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(ib, "MIN_ROWS", 2)
    panels = tmp_path / "panels"
    r1 = ["AAA|USD|A|1|X|1.0|12.5|100|F|", "BBB|USD|B|2|X|NA|NA|0|F|", "ZZZ|USD|Z|3|X|1.0|0.3|5|F|"]
    r2 = ["AAA|USD|A|1|X|1.0|3.25|100|F|", "ZZZ|USD|Z|3|X|1.0|0.3|5|F|"]
    t1 = dt.datetime(2026, 12, 2, 23, 50, tzinfo=UTC)
    ib.store(_body("#BOF|2026.12.02|18:45:00", r1), panels, fetched_at=t1)
    ib.store(_body("#BOF|2026.12.03|18:45:00", r2), panels, fetched_at=t1 + dt.timedelta(days=1))
    ib.store(_body("#BOF|2026.10.01|18:45:00", r2), panels, fetched_at=t1 - dt.timedelta(days=62))
    files = fetch.stamp_files(panels, dt.date(2026, 12, 3))
    assert [f.name for f in files] == ["usa_20261202T184500.parquet", "usa_20261203T184500.parquet"]
    df = fetch.fee_rows(files, ["AAA", "BBB", "CCC"])
    assert list(df.columns) == fetch.FEE_COLS and len(df) == 6
    got = {(str(r.first_seen.date()), r.sym): (r.listed, None if np.isnan(r.feerate) else r.feerate) for r in df.itertuples()}
    assert got == {("2026-12-02", "AAA"): (True, 12.5), ("2026-12-02", "BBB"): (True, None), ("2026-12-02", "CCC"): (False, None),
                   ("2026-12-03", "AAA"): (True, 3.25), ("2026-12-03", "BBB"): (False, None), ("2026-12-03", "CCC"): (False, None)}
    # and the signal reads it as the rule says, for the next session's decision
    assert sig.fee_known(dt.date(2026, 12, 4), df, ["AAA", "BBB", "CCC"])["AAA"] == 3.25


def test_the_fee_fetch_refuses_with_no_stamp(tmp_path, monkeypatch):
    st = tmp_path / "state"
    (st / "panels").mkdir(parents=True)
    plans_frame(A, [("AAA", -1, 20.0)]).to_parquet(st / "panels" / c4_plans.PANEL, index=False)
    monkeypatch.setenv("SHADOW_STATE_DIR", str(st))
    with pytest.raises(ib.BorrowFileError, match="no IBKR borrow stamp"):
        fetch.main(["fees"])


def test_the_symbols_are_every_held_fund_and_every_etf_the_three_books_can_hold():
    p = pd.concat([plans_frame(A, [("AAA", -1, 2.0), ("BBB", 0, 2.0)]), plans_frame(D1, [("CCC", 3, 2.0)])])
    assert fetch.symbols(p) == sorted({"AAA", "CCC", *sig.CANDIDATES, "PCEF"})


# ------------------------------------------------------------------ c4_fee_cut_cefetf: the same cut, to the fund's CEF ETF

FAMILIES = {"AAA": "preferred", "BBB": "equity_sector", "CCC": "multi_asset", "MMM": "muni_national"}


@pytest.fixture
def spec(tmp_path, monkeypatch):
    p = tmp_path / "c4_families.frozen.json"
    p.write_text(json.dumps({"frozen": {"level_signal": {"family_of": FAMILIES}}}))
    monkeypatch.setattr(sig, "C4_SPEC", p)
    return p


def test_every_c4_fund_maps_to_pcef_a_muni_family_is_unmeasured_and_an_unknown_fund_refuses(spec):
    """XMPT (the muni CEF ETF) lists on Cboe BZX, which the marks cannot price: a fund that would map to it is
    Unmeasured, named, and XMPT is never held (coordinator, 2026-12-06)."""
    real = json.loads((Path(__file__).resolve().parents[2] / "ops" / "specs" / "c4_families.frozen.json").read_text())
    fam = real["frozen"]["level_signal"]["family_of"]
    assert not any("muni" in v for v in fam.values())              # C4 has no muni family today: all go to PCEF
    assert sig.cef_etf_of(["AAA", "BBB"]) == {"AAA": "PCEF", "BBB": "PCEF"}
    with pytest.raises(engine.Unmeasured, match=r"\['MMM'\] would map to XMPT"):
        sig.cef_etf_of(["AAA", "BBB", "MMM"])
    with pytest.raises(engine.ShadowError, match="ZZZ"):
        sig.cef_etf_of(["AAA", "ZZZ"])
    assert "XMPT" not in sig.CEF_ETFS and "XMPT" not in fetch.ETFS


def test_the_real_c4_spec_sends_every_fund_to_pcef(monkeypatch):
    monkeypatch.setattr(sig, "C4_SPEC", Path(__file__).resolve().parents[2] / "ops" / "specs" / "c4_families.frozen.json")
    fam = json.loads(sig.C4_SPEC.read_text())["frozen"]["level_signal"]["family_of"]
    assert set(sig.cef_etf_of(list(fam)).values()) == {"PCEF"} and len(fam) == 74


def test_the_cef_fit_equals_the_cef_etf_lanes(spec):
    px, _ = world_px()
    proxy, beta = sig._cef_fit(A, px[px["date"].dt.date <= A], list(FUNDS))
    for f, (e, b) in GOLDEN_CEF.items():
        assert proxy[f] == e and beta[f] == pytest.approx(b, abs=1e-9), f


def test_cefetf_moves_each_cut_short_to_pcef_at_its_beta_and_keeps_the_rest(spec):
    plans = plans_frame(A, [("AAA", -100, 20.0), ("BBB", -50, 40.0), ("DDD", 30, 10.0), ("EEE", -20, 10.0)])
    fees = fees_frame([(D1, "AAA", 25.0, True), (D1, "BBB", None, True), (D1, "EEE", 1.0, True)])
    w = sig.fee_cut_cefetf(A, _panels(plans, fees))
    want = {"DDD": 0.03, "EEE": -0.02, "PCEF": -0.2 * GOLDEN_CEF["AAA"][1] - 0.2 * GOLDEN_CEF["BBB"][1]}
    assert w.to_dict() == pytest.approx(want, abs=1e-12)
    with pytest.raises(engine.ShadowError, match="PCEF"):
        sig.fee_cut_cefetf(A, _panels(plans_frame(A, [("PCEF", 1, 20.0)]), fees))


# ------------------------------------------------------------------ every holdable symbol on an exchange the marks can price

# The primary listing of every symbol a C4 shadow book can hold, in Alpaca's asset `exchange` terms. [S: Nasdaq Trader
# symbol directory, nasdaqlisted.txt and otherlisted.txt, "File Creation Time: 1204202621:32", fetched 2026-12-06
# 20:35 UTC by a private script; sha256 78f8fa72...
# and b76ca931...]. A new holdable symbol fails the test below until its listing is measured and added here.
LISTING = {
    "ADX": "NYSE", "AIO": "NYSE", "AMLP": "ARCA", "ASG": "NYSE", "BCX": "NYSE", "BDJ": "NYSE",
    "BGR": "NYSE", "BGY": "NYSE", "BKLN": "ARCA", "BME": "NYSE", "BMEZ": "NYSE", "BSTZ": "NYSE",
    "BTO": "NYSE", "BTX": "NYSE", "BUI": "NYSE", "CHW": "NASDAQ", "CSQ": "NASDAQ", "DFP": "NYSE",
    "DNP": "NYSE", "DPG": "NYSE", "EFA": "ARCA", "EMB": "NASDAQ", "EMO": "NYSE", "EOI": "NYSE",
    "ETB": "NYSE", "ETJ": "NYSE", "ETO": "NYSE", "ETV": "NYSE", "ETW": "NYSE", "ETY": "NYSE",
    "EVT": "NYSE", "EXG": "NYSE", "FFA": "NYSE", "FFC": "NYSE", "GAM": "NYSE", "GCV": "NYSE",
    "GGN": "AMEX", "GLO": "AMEX", "GLU": "AMEX", "GLV": "AMEX", "GRX": "NYSE", "GUG": "NYSE",
    "HGLB": "NYSE", "HPF": "NYSE", "HPS": "NYSE", "HQH": "NYSE", "HQL": "NYSE", "HTD": "NYSE",
    "HYG": "ARCA", "IEF": "NASDAQ", "IGA": "NYSE", "IGR": "NYSE", "JNK": "ARCA", "JPC": "NYSE",
    "JRS": "NYSE", "KYN": "NYSE", "LDP": "NYSE", "LQD": "ARCA", "MUB": "ARCA", "NBXG": "NYSE",
    "NFJ": "NYSE", "NIE": "NYSE", "NMAI": "NYSE", "NML": "AMEX", "NPFD": "NYSE", "NXG": "NYSE",
    "PCEF": "ARCA", "PDT": "NYSE", "PEO": "NYSE", "PFF": "NASDAQ", "PFO": "NYSE", "PGZ": "NYSE",
    "QQQ": "NASDAQ", "QQQX": "NASDAQ", "RFI": "NYSE", "RLTY": "NYSE", "RNP": "NYSE", "RQI": "NYSE",
    "SCD": "NYSE", "SPXX": "NYSE", "SPY": "ARCA", "STK": "NYSE", "TBLD": "NASDAQ", "THQ": "NYSE",
    "TLT": "NASDAQ", "TY": "NYSE", "USA": "NYSE", "UTF": "NYSE", "VNQ": "ARCA", "XLE": "ARCA",
    "XLF": "ARCA", "XLK": "ARCA", "XLU": "ARCA", "XLV": "ARCA",
}
# Must be refused: XMPT is on BATS (Cboe BZX) in Alpaca's asset table (read-only check, 2026-12-06, coordinator)
# and in the same Nasdaq Trader file (exchange code Z).
REFUSED = {"XMPT": "BATS"}


def _primary_code(symbol, exchange):
    """shadow/sources.py's own `_primary_code`, with a stub client whose asset record names `exchange`, and one
    SIP code for every exchange name either map uses, plus Cboe BZX (synthetic codes: this tests the map)."""
    from quantt.broker.alpaca import ASSET_EXCHANGE_SIP_NAME
    from shadow import sources
    names = sorted(set(ASSET_EXCHANGE_SIP_NAME.values()) | set(sources.EXTRA_EXCHANGE_SIP_NAME.values()) | {"Cboe BZX"})

    class Stub:
        def asset(self, s):
            return {"symbol": s, "exchange": exchange}
    d = sources.ReadOnlyData.__new__(sources.ReadOnlyData)
    d._ReadOnlyData__client, d._ReadOnlyData__exchanges = Stub(), {f"C{i}": n for i, n in enumerate(names)}
    return d._primary_code(symbol)


def test_every_symbol_a_c4_book_can_hold_is_on_an_exchange_the_marks_can_price():
    """A held symbol on an unmapped exchange raises UnmappedExchange in the marks step, which stops every book's
    marks and scoreboard (coordinator, 2026-12-06)."""
    from quantt.broker.alpaca import ASSET_EXCHANGE_SIP_NAME, UnmappedExchange
    from shadow import sources
    fam = json.loads(sig.C4_SPEC.read_text())["frozen"]["level_signal"]["family_of"]
    holdable = set(fam) | set(fetch.ETFS)                 # C4's funds, and every ETF the four books can hold
    assert set(LISTING) == holdable
    mapped = set(ASSET_EXCHANGE_SIP_NAME) | set(sources.EXTRA_EXCHANGE_SIP_NAME)
    assert {s: e for s, e in LISTING.items() if e not in mapped} == {}
    for s, e in LISTING.items():
        assert _primary_code(s, e).startswith("C"), s
    assert not set(REFUSED) & holdable
    for s, e in REFUSED.items():
        assert e not in mapped
        with pytest.raises(UnmappedExchange, match="BATS"):
            _primary_code(s, e)


# ------------------------------------------------------------------ c4_pcef_hedge: C4's plan plus PCEF at minus its beta

def _plan3(asof=A):
    return plans_frame(asof, [("AAA", -100, 20.0), ("BBB", 50, 30.0), ("CCC", -10, 50.0)])   # -0.2, +0.15, -0.05


def test_the_pcef_leg_equals_the_cef_etf_lanes_part_c():
    px, _ = world_px()
    w = pcef.pcef_hedge(A, {pcef.PLANS: _plan3(), pcef.PX: px[px["date"].dt.date <= A]})
    assert w.drop("PCEF").to_dict() == pytest.approx({"AAA": -0.2, "BBB": 0.15, "CCC": -0.05}, abs=1e-15)
    assert w["PCEF"] == pytest.approx(GOLDEN_PCEF_LEG, abs=1e-12)
    assert w["PCEF"] == pytest.approx(-sum(v * GOLDEN_PCEF_BETA[k] for k, v in {"AAA": -0.2, "BBB": 0.15, "CCC": -0.05}.items()))


def test_the_pcef_leg_never_reads_the_asof_return_or_a_later_row():
    px, _ = world_px()
    now = px[px["date"].dt.date <= A]
    base = pcef.pcef_hedge(A, {pcef.PLANS: _plan3(), pcef.PX: now})
    moved = now.copy()
    moved.loc[moved["date"].dt.date == A, "adj_close"] *= 2.0
    assert pcef.pcef_hedge(A, {pcef.PLANS: _plan3(), pcef.PX: moved}).equals(base)
    with pytest.raises(LookaheadError):
        pcef.pcef_hedge(A, {pcef.PLANS: _plan3(), pcef.PX: px})


def test_the_pcef_leg_refuses_a_gap_a_fund_without_a_beta_and_a_plan_holding_pcef():
    px, _ = world_px()
    px = px[px["date"].dt.date <= A]
    gap = px[~((px["symbol"] == "PCEF") & (px["date"].dt.date == prev_sessions(A, 10)))]
    with pytest.raises(engine.Unmeasured, match="PCEF"):
        pcef.pcef_hedge(A, {pcef.PLANS: _plan3(), pcef.PX: gap})
    young = px[~((px["symbol"] == "AAA") & (px["date"].dt.date < prev_sessions(A, 100)))]
    with pytest.raises(engine.Unmeasured, match="AAA"):
        pcef.pcef_hedge(A, {pcef.PLANS: _plan3(), pcef.PX: young})
    with pytest.raises(engine.ShadowError, match="PCEF"):
        pcef.pcef_hedge(A, {pcef.PLANS: plans_frame(A, [("PCEF", 1, 20.0)]), pcef.PX: px})


def test_pcef_const_is_c4s_plan_plus_the_fixed_short_and_reads_no_price():
    assert pcef.CONST_WEIGHT < 0                                  # a short, the research control's sign
    w = pcef.pcef_const(A, {pcef.PLANS: _plan3()})                # no price panel: the leg moves with nothing
    assert w.to_dict() == pytest.approx({"AAA": -0.2, "BBB": 0.15, "CCC": -0.05, "PCEF": pcef.CONST_WEIGHT}, abs=1e-15)
    later = next_trading_day(A)
    assert pcef.pcef_const(later, {pcef.PLANS: _plan3(later)})["PCEF"] == pcef.CONST_WEIGHT
    flat = plans_frame(A, [("AAA", 0, 20.0)])
    assert pcef.pcef_const(A, {pcef.PLANS: flat}).to_dict() == {"PCEF": pcef.CONST_WEIGHT}
    with pytest.raises(engine.ShadowError, match="PCEF"):
        pcef.pcef_const(A, {pcef.PLANS: plans_frame(A, [("PCEF", 1, 20.0)])})
    with pytest.raises(engine.Unmeasured, match="no plan"):
        pcef.pcef_const(A, {pcef.PLANS: _plan3(later)})


def test_the_c4_pcef_const_book_file():
    k, h, m = (book_mod.load(BOOKS / f"{x}.json") for x in ("c4_pcef_const", "c4_pcef_hedge", "c4_mirror"))
    raw = json.loads((BOOKS / "c4_pcef_const.json").read_text())
    assert raw["card"] == CARD
    assert (k.public, k.decides, k.compare_to, k.signal, k.refresh, k.notional_usd) == (
        False, "morning", "c4_pcef_hedge", "shadow.signals.c4_pcef_hedge:pcef_const", (), h.notional_usd)
    # it reads only `plans`, the file c4_mirror rebuilds and c4_pcef_hedge reads: the pair compares like for like
    assert {x.name: x for x in k.panels} == {pcef.PLANS: {x.name: x for x in m.panels}[pcef.PLANS]}
    order = [x.slug for x in book_mod.load_all(BOOKS)]
    assert order.index("c4_mirror") < order.index("c4_pcef_const") < order.index("c4_pcef_hedge")


def test_the_two_cef_etf_book_files():
    c, p = book_mod.load(BOOKS / "c4_fee_cut_cefetf.json"), book_mod.load(BOOKS / "c4_pcef_hedge.json")
    f, m = book_mod.load(BOOKS / "c4_fee_cut.json"), book_mod.load(BOOKS / "c4_mirror.json")
    raw = {x: json.loads((BOOKS / f"{x}.json").read_text()) for x in ("c4_fee_cut_cefetf", "c4_pcef_hedge")}
    assert raw["c4_fee_cut_cefetf"]["card"] == CARD
    assert raw["c4_pcef_hedge"]["card"] == CARD
    assert (c.public, c.decides, c.compare_to, c.signal, c.refresh) == (
        False, "morning", "c4_fee_cut", "shadow.signals.c4_fee_cut:fee_cut_cefetf", ())
    assert (p.public, p.decides, p.compare_to, p.signal, p.refresh) == (
        False, "morning", "c4_mirror", "shadow.signals.c4_pcef_hedge:pcef_hedge", ())
    assert c.panels == f.panels                                  # its pair reads every panel from the same file
    mine, theirs = {x.name: x for x in p.panels}, {x.name: x for x in m.panels}
    assert set(mine) & set(theirs) == {pcef.PLANS} and mine[pcef.PLANS] == theirs[pcef.PLANS]
    assert mine[pcef.PX] == {x.name: x for x in f.panels}[sig.PX]
    # neither refreshes: c4_fee_cut, which sorts before both, builds every panel they read
    order = [x.slug for x in book_mod.load_all(BOOKS)]
    assert order.index("c4_fee_cut") < order.index("c4_fee_cut_cefetf") < order.index("c4_mirror") < order.index("c4_pcef_hedge")


# ------------------------------------------------------------------ the price fetch's deadline

def _yahoo_frame():
    idx = pd.DatetimeIndex(pd.to_datetime(["2026-06-11", "2026-06-12"]), name="Date")
    cols = pd.MultiIndex.from_product([["Adj Close", "Close", "Volume"], ["AAA", "BBB"]], names=["Price", "Ticker"])
    return pd.DataFrame([[1.0, 2.0, 1.1, 2.2, 10.0, 20.0], [1.5, np.nan, 1.6, np.nan, 11.0, np.nan]], index=idx, columns=cols)


def test_fetch_px_is_yf_pxs_adjusted_fetch_with_an_explicit_timeout(monkeypatch):
    import yfinance
    from shadow.fetch import yf_px
    seen = []

    def fake(symbols, **kw):
        seen.append(kw)
        return _yahoo_frame()
    monkeypatch.setattr(yfinance, "download", fake)
    last = dt.date(2026, 6, 12)
    mine = fetch.fetch_px(["AAA", "BBB"], 30, last)
    theirs = yf_px.fetch(["AAA", "BBB"], 30, last, adjusted=True)
    pd.testing.assert_frame_equal(mine, theirs)
    assert seen[0]["timeout"] == fetch.REQUEST_S


def _px_state(tmp_path, monkeypatch):
    st = tmp_path / "state"
    (st / "panels").mkdir(parents=True)
    plans_frame(A, [("AAA", -1, 20.0)]).to_parquet(st / "panels" / c4_plans.PANEL, index=False)
    monkeypatch.setenv("SHADOW_STATE_DIR", str(st))
    return st / "panels" / fetch.PX_PANEL


def test_a_price_fetch_past_its_deadline_writes_nothing_and_fails(tmp_path, monkeypatch):
    import time
    out = _px_state(tmp_path, monkeypatch)
    monkeypatch.setattr(fetch, "DEADLINE_S", 0.2)
    monkeypatch.setattr(fetch, "fetch_px", lambda *a: time.sleep(3.0))
    t0 = time.monotonic()
    with pytest.raises(TimeoutError, match="nothing written"):
        fetch.main(["px"])
    assert time.monotonic() - t0 < 2.0 and not out.exists()


def test_a_price_fetch_within_its_deadline_writes_the_panel(tmp_path, monkeypatch):
    out = _px_state(tmp_path, monkeypatch)
    px, _ = world_px()
    monkeypatch.setattr(fetch, "fetch_px", lambda syms, days, last: px[px["symbol"].isin(syms)].reset_index(drop=True))
    assert fetch.main(["px"]) == 0 and out.exists()
    boom = RuntimeError("Yahoo returned no rows at all")
    monkeypatch.setattr(fetch, "fetch_px", lambda *a: (_ for _ in ()).throw(boom))
    with pytest.raises(RuntimeError, match="no rows"):                # an error inside the thread reaches the caller
        fetch.main(["px"])


# ------------------------------------------------------------------ the coupling: two books read c4_fee_cut's refresh

def test_cefetf_and_pcef_hedge_read_only_what_c4_fee_cuts_refresh_builds_and_run_after_it():
    """c4_fee_cut_cefetf and c4_pcef_hedge refresh nothing: c4_fee_cut builds their etf_px and fees panels (and
    plans). That holds only while c4_fee_cut runs first among them, in today's order (book file name) and in the
    oldest-first-by-start-date order (coordinator, 2026-12-06: the team lead approved it): all four start on one
    date, so that order falls back to the name order. Disable or re-date c4_fee_cut and these two go stale,
    which their freshness gate reports; this test fails first."""
    books = book_mod.load_all(BOOKS)
    by = {b.slug: b for b in books}
    f = by["c4_fee_cut"]
    built = {"shadow.fetch.c4_plans": {c4_plans.PANEL}, "shadow.fetch.c4_etf px": {fetch.PX_PANEL},
             "shadow.fetch.c4_etf fees": {fetch.FEE_PANEL}}
    made = set().union(*(built[" ".join(c[3:5]) if c[3] == "shadow.fetch.c4_etf" else c[3]] for c in f.refresh))
    for s in ("c4_fee_cut_cefetf", "c4_pcef_hedge"):
        b = by[s]
        assert b.refresh == () and {p.path for p in b.panels} <= made, s
    assert len({by[s].started for s in ("c4_fee_cut", "c4_fee_cut_cefetf", "c4_pcef_const", "c4_pcef_hedge")}) == 1
    for order in ([b.slug for b in books], [b.slug for b in sorted(books, key=lambda b: b.started)]):
        assert order.index("c4_fee_cut") < order.index("c4_fee_cut_cefetf")
        assert order.index("c4_fee_cut") < order.index("c4_pcef_hedge")
        assert min(order.index("c4_fee_cut"), order.index("c4_mirror")) < order.index("c4_pcef_const")


# ------------------------------------------------------------------ the nightly run, first night beside a scored c4_mirror

def test_the_first_night_beside_a_scored_c4_mirror_exits_0_and_writes_the_pair(tmp_path, spec):
    """The 2026-12-02/03 failure (a new book with no scores, paired with one that has some) must not recur."""
    px, days = world_px()
    px = pd.concat([px, px[px["symbol"] == "AAA"].assign(symbol="DDD")], ignore_index=True)   # a long, priced for c4_mirror's beta
    i = days.index(A)
    d0, d1, d2 = days[i - 2], days[i - 1], A
    plans = pd.concat([plans_frame(d, [("AAA", -100, 20.0), ("BBB", -50, 40.0), ("DDD", 30, 10.0)], sha=str(d))
                       for d in (d0, d1, d2)])
    fees = fees_frame([(d, s, f, True) for d in days[i - 4:i + 1] for s, f in (("AAA", 25.0), ("BBB", 1.0))])
    st = _state(tmp_path, plans, px[px["date"].dt.date <= A], fees)
    px[px["date"].dt.date <= A].to_parquet(st / "panels" / "c4_px_v1.parquet", index=False)
    marks_px = px[px["symbol"].isin(["AAA", "BBB", "DDD", *fetch.ETFS])].copy()
    mirror = dataclasses.replace(book_mod.load(BOOKS / "c4_mirror.json"), refresh=(), started=d0 - dt.timedelta(days=3))
    mine = _book(started=d2)
    cefetf, const, hedge = (dataclasses.replace(book_mod.load(BOOKS / f"{x}.json"), started=d2)
                            for x in ("c4_fee_cut_cefetf", "c4_pcef_const", "c4_pcef_hedge"))
    new = (mine, cefetf, const, hedge)
    src = FakeSrc(marks_px, [d for d in days if d <= A])
    for d in (d0, d1):                       # the mirror's earlier mornings: it decides and is scored
        assert nightly.run(st, [mirror], src, check=_check(marks_px), now=_morning(d)) == 0
    rc = nightly.run(st, [mine, cefetf, mirror, const, hedge], src, check=_check(marks_px), now=_morning(d2))
    assert rc == 0
    for b in new:
        dec = json.loads((st / b.slug / "decisions" / f"{d2}.json").read_text())
        assert (dec["slug"], dec["asof"]) == (b.slug, d2.isoformat()) and dec["weights"]   # written only when DECIDED
        assert not (st / b.slug / "scores.csv").exists() or "SCORED" not in (st / b.slug / "scores.csv").read_text()
    w = {b.slug: json.loads((st / b.slug / "decisions" / f"{d2}.json").read_text())["weights"] for b in new}
    assert "AAA" not in w["c4_fee_cut"] and "AAA" not in w["c4_fee_cut_cefetf"] and "PCEF" in w["c4_fee_cut_cefetf"]
    assert {"AAA", "BBB", "DDD", "PCEF"} == set(w["c4_pcef_hedge"]) == set(w["c4_pcef_const"])
    assert w["c4_pcef_const"]["PCEF"] == pcef.CONST_WEIGHT
    assert "SCORED" in (st / mirror.slug / "scores.csv").read_text()
    page = (st / "SCOREBOARD_ALL.md").read_text()
    for pair in ("| c4_fee_cut | c4_mirror | 0 |", "| c4_fee_cut_cefetf | c4_fee_cut | 0 |", "| c4_pcef_hedge | c4_mirror | 0 |",
                 "| c4_pcef_const | c4_pcef_hedge | 0 |"):
        assert pair in page, pair
