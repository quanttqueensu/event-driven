"""The two C4 rule books: the copy equals the live sleeve, the hedge and the early ceiling, the one name allowed
without a fund value, and no lookahead. Synthetic data: these test the code, never a market claim."""
import copy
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
from shadow.fetch import c4_amlp as fetch
from shadow.fetch import c4_plans
from shadow.signals import c4_amlp_hedge as sig
from shadow.signals.c4_hedge import LookaheadError, sessions_to
from src.deploy.sleeve import FLAT, SHORT, MarketState
from src.deploy.sleeves.cef_discount import CEFDiscountSleeve

BOOKS = Path(__file__).resolve().parents[1] / "books"
UTC = dt.timezone.utc
A = dt.date(2026, 6, 15)                 # a Monday session
UNI = sorted(sig.spec()["frozen"]["universe"])
M = sig.spec()["frozen"]["sizing_multiplier"]
CAP = sig.spec()["frozen"]["max_gross_stress"]


def world(n=300, after=8, seed=5):
    """Closes, volumes and fund values of the 74 and AMLP, on the exchange's sessions to `after` past A."""
    days = sessions_to(A, n)
    for _ in range(after):
        days.append(next_trading_day(days[-1]))
    rng = np.random.default_rng(seed)
    T, k = len(days), len(UNI)
    mkt = rng.normal(0, 0.008, T)
    nav = 20 * np.exp(np.cumsum(mkt[:, None] + rng.normal(0, 0.004, (T, k)), axis=0))
    d = np.zeros((T, k))
    for t in range(1, T):
        d[t] = 0.93 * d[t - 1] + rng.normal(0, 0.012, k)
    px = nav * np.exp(d - 0.05)
    ix = pd.DatetimeIndex([pd.Timestamp(x) for x in days])
    rows = [pd.DataFrame({"date": ix, "symbol": f, "close": px[:, j], "volume": 5e5, "nav": nav[:, j]})
            for j, f in enumerate(UNI)]
    amlp = 40 * np.exp(np.cumsum(mkt))
    rows.append(pd.DataFrame({"date": ix, "symbol": "AMLP", "close": amlp, "volume": 2e6, "nav": np.nan}))
    return pd.concat(rows, ignore_index=True), days


CEF, DAYS = world()
PREV = DAYS[DAYS.index(A) - 1]
NO_OWN = pd.DataFrame(columns=fetch.OWN_COLS).astype({"weight": float})


def plans(asof, w, equity=100_000.0, cef=CEF):
    """A C4 plan whose weights are `w` (whole shares)."""
    c = cef[cef["date"] == pd.Timestamp(asof)].set_index("symbol")["close"]
    return pd.DataFrame([{"asof": pd.Timestamp(asof), "session_date": pd.Timestamp(next_trading_day(asof)), "plan_sha": str(asof),
                          "equity": equity, "symbol": s, "shares": round(v * equity / c[s]), "close": c[s]} for s, v in w.items()],
                        columns=c4_plans.COLUMNS)


def panels(asof, plan, own=NO_OWN, cef=CEF):
    return {sig.PLANS: plan, sig.CEF: cef[cef["date"] <= pd.Timestamp(asof)], sig.OWN_HEDGE: own, sig.OWN_COPY: own, sig.OWN_HOLD: own}


def record(rows):
    """rows: (asof, weights), each written at 07:20 New York on its fill day."""
    out = [{"asof": pd.Timestamp(a), "written_at": morning(a).isoformat(), "symbol": s, "weight": v}
           for a, w in rows for s, v in (w or {"": 0.0}).items()]
    return pd.DataFrame(out, columns=fetch.OWN_COLS)


def morning(d):
    return dt.datetime.combine(next_trading_day(d), dt.time(7, 20), tzinfo=engine.NY).astimezone(UTC)


START = {"ADX": 0.10, "KYN": 0.30, "HQH": -0.20, "UTF": -0.15}


# ------------------------------------------------------------------ the copy is the live rule

def with_live_hedge():
    """C4's settings with the hedge key the live file has carried since 2026-12-29 (c4_families.v6.20261229)."""
    raw = copy.deepcopy(sig.spec())
    # written out, not read from `sig`: a wrong name or step there must show
    raw["frozen"]["partnership_hedge"] = {"symbol": "AMLP", "funds": ["EMO", "KYN", "NML", "NXG"], "step": 0.02}
    return raw


class _Live(CEFDiscountSleeve):
    """The live sleeve, unchanged but for where its panel comes from."""
    cef = CEF

    def _read_panel(self, asof):
        CEF = self.cef
        d = CEF[(CEF["date"] <= pd.Timestamp(asof)) & CEF["nav"].notna()].rename(columns={"symbol": "ticker"})
        w = lambda c: d.pivot_table(index="date", columns="ticker", values=c)          # noqa: E731
        return w("close"), w("nav"), w("volume"), d[["date", "ticker", "nav"]]


# `late`: funds whose value never arrives in time. With the hedge, none of them is an energy fund: see the next test.
@pytest.mark.parametrize("hedge, late", [(False, ()), (False, ("KYN", "HQH", "UTF")), (True, ()), (True, ("HQH", "UTF"))])
@pytest.mark.parametrize("cap", [CAP, 0.9, 0.7])   # the live ceiling, and two low enough to bind on this world
def test_the_copy_holds_what_the_live_sleeve_holds_on_every_session(monkeypatch, cap, late, hedge):
    raw = with_live_hedge() if hedge else copy.deepcopy(sig.spec())
    if not hedge:
        raw["frozen"].pop("partnership_hedge", None)
    book = sig.hedge_ceiling if hedge else sig.rule_copy
    raw["frozen"]["max_gross_stress"] = cap
    monkeypatch.setattr(sig, "spec", lambda: raw)
    live, eq = _Live(raw, 100_000.0), 100_000.0
    cef = CEF.copy()
    cef.loc[cef["symbol"].isin(late) & (cef["date"] >= pd.Timestamp(A)), "nav"] = np.nan
    live.cef = cef
    p0 = plans(PREV, START)
    own, shares, traded = [], dict(zip(p0["symbol"], p0["shares"].astype(float))), 0
    for a in DAYS[DAYS.index(A):]:
        c = CEF[CEF["date"] == pd.Timestamp(a)].set_index("symbol")["close"]
        got = book(a, panels(a, p0, record(own) if own else NO_OWN, cef))
        out = live.target_positions(pd.Timestamp(a), MarketState(asof=pd.Timestamp(a), prices=pd.DataFrame(), holdings=shares,
                                                                  extras={"sleeve_nav": eq, "nav_hold": {
                                                                      "asof": pd.Timestamp(a), "names": dict.fromkeys(late, "late")},
                                                                      "partnership_hedge": {"asof": pd.Timestamp(a), "close": float(c["AMLP"]),
                                                                                            "can_trade": True, "can_short": True}}))
        want = {}
        for t in out:
            if t.side == FLAT:
                continue
            want[t.instrument] = float(t.qty) * c[t.instrument] / eq if t.qty is not None else float(t.weight)
            assert (want[t.instrument] < 0) == (t.side == SHORT)
        assert got.to_dict() == pytest.approx(want, abs=1e-12), a
        assert got.drop(list(late), errors="ignore").abs().sum() <= cap + 1e-9
        shares = {s: v * eq / c[s] for s, v in want.items()}
        own.append((a, got.to_dict()))
        traded += len(want)
    assert traded > 0 and ("AMLP" in got.index) == hedge


def test_with_an_energy_funds_value_late_only_amlp_differs_from_live_by_that_funds_move_today():
    """A KNOWN DIFFERENCE, small. Live's panel drops a fund's row without a value, so it hedges a late energy fund at
    its last close before that; this book uses today's close. Both keep the fund's shares."""
    c, p, today = CEF.copy(), plans(PREV, START), pd.Timestamp(A)
    c.loc[(c["symbol"] == "KYN") & (c["date"] == today), "nav"] = np.nan
    cl = c.pivot(index="date", columns="symbol", values="close")
    live = _Live(with_live_hedge(), 100_000.0)
    live.cef = c
    shares = dict(zip(p["symbol"], p["shares"].astype(float)))
    out = live.target_positions(today, MarketState(asof=today, prices=pd.DataFrame(), holdings=shares, extras={
        "sleeve_nav": 100_000.0, "nav_hold": {"asof": today, "names": {"KYN": "late"}},
        "partnership_hedge": {"asof": today, "close": float(cl.at[today, "AMLP"]), "can_trade": True, "can_short": True}}))
    want = {t.instrument: t.qty * cl.at[today, t.instrument] / 100_000.0 if t.qty is not None else t.weight for t in out if t.side != FLAT}
    got = sig.hedge_ceiling(A, panels(A, p, cef=c)).to_dict()
    move = shares["KYN"] * (cl.at[today, "KYN"] - cl.at[pd.Timestamp(PREV), "KYN"]) / 100_000.0
    assert abs(move) > 1e-3 and got.pop("AMLP") == pytest.approx(want.pop("AMLP") - move, abs=1e-12)
    assert got == pytest.approx(want, abs=1e-12)


def test_the_books_decide_the_same_whether_or_not_the_settings_carry_the_live_hedge(monkeypatch):
    """The settings file on this branch has no hedge. If the live one is ever copied here, nothing may change: these
    books do the hedge themselves, and the sleeve refuses its key without the ceiling they take away."""
    p = plans(PREV, START)
    books = (sig.rule_copy, sig.hedge_ceiling, sig.hedge_ceiling_hold)
    before = [f(A, panels(A, p)) for f in books]
    raw = with_live_hedge()
    monkeypatch.setattr(sig, "spec", lambda: raw)
    for f, w in zip(books, before):
        pd.testing.assert_series_equal(f(A, panels(A, p)), w)


@pytest.mark.parametrize("amlp", [None, -0.25])
def test_a_day_every_fund_sits_at_the_same_extreme_keeps_the_whole_book_as_live_does(amlp):
    """18 March 2020 and 7 April 2025: every score at the clip, so the weights are 0/0. Live holds; so do these books."""
    c, today = CEF.copy(), pd.Timestamp(A)
    c.loc[(c["date"] == today) & (c["symbol"] != "AMLP"), "close"] *= 0.7
    p = plans(PREV, START if amlp is None else {**START, "AMLP": amlp}, cef=c)
    cl = c.pivot(index="date", columns="symbol", values="close").loc[:today]
    live = _Live(with_live_hedge(), 100_000.0)
    live.cef = c
    shares = dict(zip(p["symbol"], p["shares"].astype(float)))
    out = live.target_positions(today, MarketState(asof=today, prices=pd.DataFrame(), holdings=shares, extras={
        "sleeve_nav": 100_000.0, "nav_hold": {"asof": today, "names": {}},
        "partnership_hedge": {"asof": today, "close": float(cl["AMLP"].iloc[-1]), "can_trade": True, "can_short": True}}))
    assert {t.instrument: t.qty for t in out if t.side != FLAT} == shares
    for f, hedge in ((sig.rule_copy, False), (sig.hedge_ceiling, True), (sig.hedge_ceiling_hold, True)):
        pd.testing.assert_series_equal(f(A, panels(A, p, cef=c)), sig.held(A, p, NO_OWN, cl, hedge))


# ------------------------------------------------------------------ the hedge and the ceiling

KW = dict(band=0.048, cap=1.5, step=0.016, dust=0.005)


def test_amlp_offsets_the_partnership_funds_net_and_waits_inside_its_step():
    t = pd.Series({"KYN": 0.30, "NXG": -0.10, "ADX": -0.20})
    w = sig.trade(t, t, set(), hedge=True, ceiling_first=True, **KW)
    assert w["AMLP"] == pytest.approx(-0.20) and w.drop("AMLP").to_dict() == t.to_dict()
    near = sig.trade(pd.concat([t, pd.Series({"AMLP": -0.19})]), t, set(), hedge=True, ceiling_first=True, **KW)
    assert near["AMLP"] == -0.19
    bare = sig.trade(t, t, set(), hedge=False, ceiling_first=False, **KW)
    assert bare.to_dict() == t.to_dict()
    with pytest.raises(engine.ShadowError, match="no hedge"):
        sig.trade(pd.Series({"AMLP": 0.1}), t, set(), hedge=False, ceiling_first=False, **KW)


def test_the_early_ceiling_scales_the_target_with_its_hedge_and_the_total_never_passes_it():
    t = pd.Series({"KYN": 0.8, "ADX": -0.6, "HQH": 0.6})                       # 2.0 of funds and 0.8 of AMLP
    w = sig.trade(pd.Series(dtype=float), t, set(), hedge=True, ceiling_first=True, **KW)
    x = t * 1.5 / 2.8
    assert w.drop("AMLP").to_dict() == pytest.approx((x - np.sign(x) * 0.048).to_dict())
    assert w["AMLP"] == pytest.approx(-w["KYN"]) and w.abs().sum() <= 1.5
    late = sig.trade(pd.Series(dtype=float), t, set(), hedge=False, ceiling_first=False, **KW)
    assert late.abs().sum() == pytest.approx(1.5) and late["ADX"] != pytest.approx(w["ADX"])


def test_a_fund_that_may_not_trade_keeps_its_position_outside_the_ceiling():
    cur = pd.Series({"KYN": 0.5, "ADX": -0.4})
    w = sig.trade(cur, pd.Series({"KYN": 0.0, "ADX": -1.6}), {"KYN"}, hedge=True, ceiling_first=True, **KW)
    assert w["KYN"] == 0.5 and w.drop("KYN").abs().sum() == pytest.approx(1.5)


def test_the_book_carries_the_hedge_and_stays_under_the_ceiling():
    w = sig.hedge_ceiling(A, panels(A, plans(PREV, START)))
    held = w.reindex(sig.PARTNERSHIP).fillna(0).sum()
    assert held != 0 and abs(w["AMLP"] + held) <= sig.HEDGE_STEP + 1e-12 and w.abs().sum() <= CAP + 1e-9


# ------------------------------------------------------------------ a repeated fund value

def repeat(fund, sessions):
    """The world with `fund`'s value unchanged for the last `sessions` sessions to A."""
    i, c = DAYS.index(A), CEF.copy()
    old = c.loc[(c["symbol"] == fund) & (c["date"] == pd.Timestamp(DAYS[i - sessions])), "nav"].iloc[0]
    c.loc[(c["symbol"] == fund) & c["date"].between(pd.Timestamp(DAYS[i - sessions + 1]), pd.Timestamp(A)), "nav"] = old
    return c


@pytest.mark.parametrize("sessions, kept", [(1, True), (5, True), (6, False)])
def test_the_hold_book_leaves_a_repeated_fund_alone_for_five_sessions_and_the_hedge_book_sells_it(sessions, kept):
    c, p = repeat("KYN", sessions), plans(PREV, START)
    hold, sell = (f(A, panels(A, p, cef=c)) for f in (sig.hedge_ceiling_hold, sig.hedge_ceiling))
    cl = c.pivot(index="date", columns="symbol", values="close").loc[:pd.Timestamp(A)]
    now = sig.held(A, p, NO_OWN, cl)["KYN"]
    assert sell["KYN"] < now - 0.1
    assert (hold["KYN"] == pytest.approx(now)) if kept else (hold.to_dict() == sell.to_dict())
    if kept:
        assert abs(hold["AMLP"] + hold.reindex(sig.PARTNERSHIP).fillna(0).sum()) <= sig.HEDGE_STEP + 1e-12


def test_the_hold_opens_nothing_and_changes_nothing_without_a_repeat_or_below_the_volume_floor():
    p = plans(PREV, START)
    assert sig.hedge_ceiling_hold(A, panels(A, p)).to_dict() == sig.hedge_ceiling(A, panels(A, p)).to_dict()
    assert "NML" not in sig.hedge_ceiling_hold(A, panels(A, p, cef=repeat("NML", 1)))
    c = repeat("KYN", 1)
    c.loc[c["symbol"] == "KYN", "volume"] = 100.0
    assert sig.hedge_ceiling_hold(A, panels(A, p, cef=c)).to_dict() == sig.hedge_ceiling(A, panels(A, p, cef=c)).to_dict()


def test_a_held_fund_is_still_scaled_by_the_ceiling():
    cur = pd.Series({"KYN": 1.0, "ADX": -0.4})
    w = sig.trade(cur, pd.Series({"ADX": -0.4}), set(), hedge=True, ceiling_first=True, still={"KYN"}, **KW)
    assert w.to_dict() == pytest.approx({k: v * 1.5 / 2.4 for k, v in {"KYN": 1.0, "ADX": -0.4, "AMLP": -1.0}.items()})


@pytest.mark.parametrize("hedge, first", [(False, True), (True, False), (False, False)])
def test_the_hold_refuses_without_the_hedge_and_the_ceiling(hedge, first):
    t = pd.Series({"KYN": 0.3})
    with pytest.raises(engine.ShadowError, match="hedge"):
        sig.trade(t, t, set(), hedge=hedge, ceiling_first=first, still={"KYN"}, **KW)
    with pytest.raises(engine.ShadowError, match="hedge"):
        sig._decide(A, panels(A, plans(PREV, START)), sig.OWN_HOLD, hedge=hedge, ceiling_first=first, hold=True)


# ------------------------------------------------------------------ the one name allowed without a fund value

def test_amlp_is_the_only_name_that_may_have_no_fund_value():
    assert sig.NO_FUND_VALUE == ("AMLP",) and "AMLP" not in UNI and set(sig.PARTNERSHIP) <= set(UNI)
    p = plans(PREV, START)
    assert "AMLP" in sig.hedge_ceiling(A, panels(A, p)).index
    blind = CEF.assign(nav=CEF["nav"].where(CEF["symbol"] != "KYN"))
    with pytest.raises(engine.ShadowError, match="'KYN'.*no fund value at all"):
        sig.hedge_ceiling(A, panels(A, p, cef=blind))
    other = CEF.assign(symbol=CEF["symbol"].replace("AMLP", "MLPA"))
    with pytest.raises(engine.ShadowError, match="MLPA"):
        sig.hedge_ceiling(A, panels(A, p, cef=other))
    valued = CEF.assign(nav=CEF["nav"].fillna(1.0))
    with pytest.raises(engine.ShadowError, match="carries a fund value"):
        sig.hedge_ceiling(A, panels(A, p, cef=valued))


def test_a_fund_whose_value_is_late_tonight_keeps_its_shares():
    late = CEF.copy()
    late.loc[(late["symbol"] == "KYN") & (late["date"] == pd.Timestamp(A)), "nav"] = np.nan
    p = plans(PREV, START)
    w = sig.hedge_ceiling(A, panels(A, p, cef=late))
    r = p.set_index("symbol")
    now = CEF[(CEF["symbol"] == "KYN") & (CEF["date"] == pd.Timestamp(A))]["close"].iloc[0]
    assert w["KYN"] == pytest.approx(r.at["KYN", "shares"] * now / 100_000.0)
    none = CEF.assign(nav=CEF["nav"].where(CEF["date"] < pd.Timestamp(A)))
    with pytest.raises(engine.Unmeasured, match="no fund has"):
        sig.hedge_ceiling(A, panels(A, p, cef=none))


def test_amlp_without_a_close_tonight_is_unmeasured_for_the_hedge_book_only():
    gone = CEF[~((CEF["symbol"] == "AMLP") & (CEF["date"] == pd.Timestamp(A)))]
    p = plans(PREV, START)
    with pytest.raises(engine.Unmeasured, match="AMLP"):
        sig.hedge_ceiling(A, panels(A, p, cef=gone))
    assert len(sig.rule_copy(A, panels(A, p, cef=gone)))


# ------------------------------------------------------------------ what the book holds

def test_the_start_is_the_last_on_time_decision_moved_by_the_closes():
    cl = CEF.pivot(index="date", columns="symbol", values="close").loc[:pd.Timestamp(A)]
    p, before = plans(PREV, START), DAYS[DAYS.index(A) - 3]
    own = record([(before, {"ADX": 0.2, "AMLP": -0.1}), (PREV, {"ADX": 0.5})])
    late = own.assign(written_at=np.where(own["asof"] == pd.Timestamp(PREV),
                                          dt.datetime.combine(A, dt.time(13, 0), tzinfo=engine.NY).isoformat(), own["written_at"]))
    move = cl.iloc[-1] / cl.loc[pd.Timestamp(before)]
    assert sig.held(A, p, late, cl).to_dict() == pytest.approx({"ADX": 0.2 * move["ADX"], "AMLP": -0.1 * move["AMLP"]})
    assert list(sig.held(A, p, own, cl).index) == ["ADX"] and sig.held(A, p, record([(PREV, {})]), cl).empty
    assert set(sig.held(A, p, NO_OWN, cl).index) == set(START)
    with pytest.raises(LookaheadError):
        sig.held(A, p, record([(A, {"ADX": 0.5})]), cl)
    with pytest.raises(engine.Unmeasured, match="no plan before"):
        sig.held(A, plans(A, START), NO_OWN, cl)


def test_the_plain_copy_starts_from_c4s_funds_when_the_live_plan_already_holds_a_hedge():
    """The live hedge may go in before these books start: the copy refused every night then, because it holds none."""
    P = DAYS[DAYS.index(A) - 1]
    with_leg, without = plans(P, {**START, "AMLP": -0.3}), plans(P, START)
    pd.testing.assert_series_equal(sig.rule_copy(A, panels(A, with_leg)), sig.rule_copy(A, panels(A, without)))
    assert "AMLP" in sig.hedge_ceiling(A, panels(A, with_leg)).index


def test_a_day_with_too_few_funds_keeps_the_whole_book():
    thin = CEF.assign(volume=np.where(CEF["symbol"].isin(UNI[5:]), 10.0, CEF["volume"]))
    p = plans(PREV, START)
    w = sig.hedge_ceiling(A, panels(A, p, cef=thin))
    cl = CEF.pivot(index="date", columns="symbol", values="close").loc[:pd.Timestamp(A)]
    assert w.sort_index().to_dict() == pytest.approx(sig.held(A, p, NO_OWN, cl).sort_index().to_dict())


# ------------------------------------------------------------------ through the engine

def _state(tmp, plan, cef, own):
    st = tmp / "state"
    (st / "panels").mkdir(parents=True)
    for df, n in ((plan, c4_plans.PANEL), (cef, fetch.CEF_PANEL), (own, "c4_amlp_hedge_own_v1.parquet")):
        df.astype({"asof": "datetime64[ns]"} if "asof" in df else {}).to_parquet(st / "panels" / n, index=False)
    return st


def test_a_decision_does_not_change_when_later_rows_are_removed(tmp_path):
    b = dataclasses.replace(book_mod.load(BOOKS / "c4_amlp_hedge.json"), refresh=(), started=A)
    nxt = next_trading_day(A)
    pl = pd.concat([plans(PREV, START), plans(A, START)])
    full = _state(tmp_path / "full", pd.concat([pl, plans(nxt, {"ADX": 1.0})]), CEF, record([(nxt, {"ADX": 1.0})]))
    cut = _state(tmp_path / "cut", pl, CEF[CEF["date"] <= pd.Timestamp(A)], NO_OWN)
    got = []
    for st in (full, cut):
        assert engine.decide(b, st, A, now=morning(A))["status"] == "DECIDED"
        got.append(json.loads((st / b.slug / "decisions" / f"{A}.json").read_text())["weights"])
    assert got[0] == got[1] and "AMLP" in got[0]


def test_the_own_record_reads_back_what_the_engine_stored(tmp_path, monkeypatch):
    b = dataclasses.replace(book_mod.load(BOOKS / "c4_amlp_hedge.json"), refresh=(), started=A)
    st = _state(tmp_path, pd.concat([plans(PREV, START), plans(A, START)]), CEF, NO_OWN)
    monkeypatch.setenv("SHADOW_STATE_DIR", str(st))
    assert fetch.own_record(b.slug).empty
    engine.decide(b, st, A, now=morning(A))
    (st / b.slug / "decisions" / "2026-06-12.json").write_text(json.dumps(
        {"asof": "2026-06-12", "written_at": morning(PREV).isoformat(), "weights": {}}))
    got = fetch.own_record(b.slug)
    want = json.loads((st / b.slug / "decisions" / f"{A}.json").read_text())["weights"]
    g = got[got["asof"] == pd.Timestamp(A)]
    assert dict(zip(g["symbol"], g["weight"])) == want and list(got.loc[got["asof"] < pd.Timestamp(A), "symbol"]) == [""]
    assert fetch.main(["own", b.slug]) == 0
    with pytest.raises(ValueError, match="slug"):
        fetch.own_record("../c4")


# ------------------------------------------------------------------ the fetcher

def _vendor(days, last, **over):
    """What Yahoo would serve for the world above, in `_yahoo`'s form."""
    from scripts.cef import data_books as books
    nav_of = books.c4_nav_symbols()
    p = CEF[CEF["date"].dt.date <= last]
    px = p[["date", "symbol", "close", "volume"]]
    nv = p[p["nav"].notna()].assign(symbol=lambda x: x["symbol"].map(nav_of), close=lambda x: x["nav"], volume=0.0)
    out = pd.concat([px, nv[px.columns]], ignore_index=True).assign(split=0.0)
    return lambda symbols, d, l: out[out["symbol"].isin(symbols)]


def test_the_fund_panel_pairs_each_fund_with_its_own_value_and_amlp_with_none():
    got = fetch.fund_panel(fetch.DAYS, A, _vendor(0, A))
    want = CEF[CEF["date"] <= pd.Timestamp(A)].sort_values(["date", "symbol"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(got, want[fetch.CEF_COLS], check_dtype=False)
    assert got.loc[got["symbol"] == "AMLP", "nav"].isna().all() and got["nav"].isna().sum() == (got["symbol"] == "AMLP").sum()


@pytest.mark.parametrize("sym", ["ADX", "AMLP"])
def test_the_fund_panel_refuses_a_split_nobody_ruled_on_and_a_symbol_yahoo_dropped(sym):
    from scripts.cef.data_guards import PriceBasisError
    raw = _vendor(0, A)(set(CEF["symbol"]) | set(_nav_symbols()), 0, A)
    split = raw.assign(split=np.where((raw["symbol"] == sym) & (raw["date"] == pd.Timestamp(A)), 0.5, 0.0))
    with pytest.raises(PriceBasisError, match=sym):
        fetch.fund_panel(fetch.DAYS, A, lambda *a: split)
    with pytest.raises(RuntimeError, match=sym):
        fetch.fund_panel(fetch.DAYS, A, lambda *a: raw[raw["symbol"] != sym])


def _nav_symbols():
    from scripts.cef import data_books as books
    return books.c4_nav_symbols().values()


# ------------------------------------------------------------------ the book files

def test_the_book_files():
    all_ = {b.slug: b for b in book_mod.load_all(BOOKS)}
    h, c, m, k = (all_[x] for x in ("c4_amlp_hedge", "c4_rule_copy", "c4_mirror", "c4_amlp_hedge_hold"))
    assert (h.compare_to, c.compare_to) == ("c4_rule_copy", "c4_mirror")
    assert (h.signal, c.signal) == ("shadow.signals.c4_amlp_hedge:hedge_ceiling", "shadow.signals.c4_amlp_hedge:rule_copy")
    names = lambda b: {p.name: p for p in b.panels}                                    # noqa: E731
    # the scoreboard pairs on the panels both books name: their own records must not be one of them
    assert set(names(h)) & set(names(c)) == {sig.PLANS, sig.CEF} and set(names(c)) & set(names(m)) == {sig.PLANS}
    assert (k.compare_to, k.signal) == ("c4_amlp_hedge", "shadow.signals.c4_amlp_hedge:hedge_ceiling_hold")
    assert set(names(k)) & set(names(h)) == {sig.PLANS, sig.CEF} and k.started == h.started
    for b, own in ((h, sig.OWN_HEDGE), (c, sig.OWN_COPY), (k, sig.OWN_HOLD)):
        assert (b.public, b.decides, b.enabled, b.fill, b.notional_usd) == (False, "morning", True, "next_close", m.notional_usd)
        assert (names(b)[own].path, names(b)[own].required_asof) == (f"{b.slug}_own_v1.parquet", False)
        assert names(b)[sig.CEF].path == fetch.CEF_PANEL and names(b)[sig.PLANS] == names(m)[sig.PLANS]
        assert b.refresh[-1] == ("python3", "-B", "-m", "shadow.fetch.c4_amlp", "own", b.slug)
    assert h.refresh[0] == ("python3", "-B", "-m", "shadow.fetch.c4_amlp", "cef") and h.started == c.started
