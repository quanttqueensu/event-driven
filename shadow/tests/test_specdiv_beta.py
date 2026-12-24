"""The per-position beta hedge for special dividends (specdiv_wait_beta, team lead 2026-12-02): the
estimator, no lookahead, longs identical to specdiv_wait's, hedge = sum w*beta, and specdiv_wait's
own code, fetcher output and book file untouched. Synthetic data: these test the code, never a market claim."""
import dataclasses
import datetime as dt
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ops.schedule.nyse_calendar import is_trading_day, next_trading_day
from shadow import book as book_mod
from shadow import engine, scoreboard
from shadow.fetch import specdiv_hist
from shadow.fetch import specdivs as base_fetch
from shadow.signals import specdiv as base
from shadow.signals import specdiv_beta as sig
from shadow.tests import test_specdiv as fx

REPO = Path(__file__).resolve().parents[2]
BOOKS = REPO / "shadow" / "books"
UTC = dt.timezone.utc
IWM = sig.HEDGE
A = dt.date(2026, 3, 13)                 # a Friday session; its 253-session window starts in March 2025


def _hist(names: dict, end: dt.date, seed=3, start=None, skip=()):
    """Adjusted closes on the exchange sessions from `start` (default: the window before fx.DAYS[0]) to `end`.
    names = {symbol: (beta, first session or None)}; IWM is the factor. Returns are alpha + beta * m + noise."""
    first = start or sig.window_sessions(fx.DAYS[0])[0]
    days, d = [], first
    while d <= end:
        days.append(d)
        d = next_trading_day(d)
    rng = np.random.default_rng(seed)
    m = rng.normal(0.0003, 0.012, len(days))
    lv = {IWM: 200.0, **{s: 50.0 for s in names}}
    rows = []
    for k, day in enumerate(days):
        for s in lv:
            if k:
                if s == IWM:
                    lv[s] *= 1 + m[k]
                else:
                    lv[s] *= 1 + 0.0002 + names[s][0] * m[k] + rng.normal(0, 0.004)
            since = names.get(s, (None, None))[1]
            if (since is None or day >= since) and (s, day) not in skip:
                rows.append({"date": pd.Timestamp(day), "symbol": s, "close": lv[s], "volume": 1e6, "adj_close": lv[s]})
    return pd.DataFrame(rows)


def _upto(df, d, col="date"):
    return df[pd.to_datetime(df[col]).dt.date <= d]


# ------------------------------------------------------------------ the estimator

def test_shrink_is_the_written_formula_and_n_zero_is_exactly_one():
    assert sig.shrink(float("nan"), 0) == 1.0 and sig.shrink(7.0, 0) == 1.0
    assert sig.shrink(2.0, 126) == pytest.approx(1.5, abs=1e-15)                    # half and half at n = 126
    assert sig.shrink(0.4, 252) == pytest.approx(252 / 378 * 0.4 + 126 / 378, abs=1e-15)
    assert sig.shrink(3.0, 1) == pytest.approx(1 / 127 * 3.0 + 126 / 127, abs=1e-15)
    with pytest.raises(ValueError):
        sig.shrink(1.0, -1)
    with pytest.raises(ValueError):
        sig.shrink(float("nan"), 5)


def test_a_known_beta_is_recovered_and_shrunk_by_its_own_sample_size():
    h = _hist({"HIGH": (1.8, None), "LOW": (0.3, None), "NEW": (1.8, sig.window_sessions(A)[-60])}, A)
    t = sig.betas(A, h, ["HIGH", "LOW", "NEW"])
    assert t.at["HIGH", "n"] == sig.WINDOW and t.at["LOW", "n"] == sig.WINDOW
    assert t.at["NEW", "n"] == 59                                                    # 60 closes, 59 returns
    assert t.at["HIGH", "beta_hat"] == pytest.approx(1.8, abs=0.05)
    assert t.at["LOW", "beta_hat"] == pytest.approx(0.3, abs=0.05)
    for s in ("HIGH", "LOW", "NEW"):
        n, b = int(t.at[s, "n"]), t.at[s, "beta_hat"]
        assert t.at[s, "beta"] == pytest.approx(n / (n + 126) * b + 126 / (n + 126), abs=1e-14)
    # the same as numpy's own least-squares slope on the same pairs
    w = sig.window_sessions(A)
    px = h.pivot(index="date", columns="symbol", values="adj_close").reindex(pd.to_datetime(w))
    r = px.pct_change(fill_method=None).iloc[1:]
    assert t.at["HIGH", "beta_hat"] == pytest.approx(np.polyfit(r[IWM], r["HIGH"], 1)[0], abs=1e-12)


def test_a_missing_close_removes_the_two_returns_that_touch_it_and_nothing_is_filled():
    gap = sig.window_sessions(A)[100]
    h = _hist({"ACME": (1.2, None)}, A, skip={("ACME", gap)})
    assert sig.betas(A, h, ["ACME"]).at["ACME", "n"] == sig.WINDOW - 2


def test_no_history_before_today_is_n_zero_and_beta_one_and_one_pair_is_refused():
    w = sig.window_sessions(A)
    t = sig.betas(A, _hist({"ACME": (2.5, A)}, A), ["ACME"])
    assert int(t.at["ACME", "n"]) == 0 and t.at["ACME", "beta"] == 1.0
    with pytest.raises(engine.Unmeasured, match="one return pair"):
        sig.betas(A, _hist({"ACME": (2.5, w[-2])}, A), ["ACME"])


def test_an_iwm_gap_or_a_held_name_missing_from_the_history_is_unmeasured_never_beta_one():
    gap = sig.window_sessions(A)[40]
    h = _hist({"ACME": (1.2, None)}, A, skip={(IWM, gap)})
    with pytest.raises(engine.Unmeasured, match=f"IWM.*first {gap}"):
        sig.betas(A, h, ["ACME"])
    with pytest.raises(engine.Unmeasured, match="ACME"):
        sig.betas(A, _hist({"ACME": (1.2, None)}, A, skip={("ACME", A)}), ["ACME"])
    with pytest.raises(engine.Unmeasured, match="GONE"):
        sig.betas(A, _hist({"ACME": (1.2, None)}, A), ["ACME", "GONE"])


# ------------------------------------------------------------------ no lookahead

def test_a_row_dated_after_the_asof_fires_the_assert():
    h = _hist({"ACME": (1.2, None)}, next_trading_day(A))
    with pytest.raises(sig.LookaheadError, match=str(next_trading_day(A))):
        sig.betas(A, h, ["ACME"])
    assert issubclass(sig.LookaheadError, AssertionError)


def test_the_window_ends_at_the_asof_close_and_not_one_session_later():
    """The as-of close is used (the return into it moves the beta); the fill session's is not."""
    h = _hist({"ACME": (1.2, None)}, next_trading_day(A))
    base_t = sig.betas(A, _upto(h, A), ["ACME"])
    moved = h.copy()
    on_a = (moved["symbol"] == "ACME") & (moved["date"].dt.date == A)
    moved.loc[on_a, "adj_close"] *= 1.10
    assert sig.betas(A, _upto(moved, A), ["ACME"]).at["ACME", "beta_hat"] != base_t.at["ACME", "beta_hat"]
    later = h.copy()
    on_f = (later["symbol"] == "ACME") & (later["date"].dt.date == next_trading_day(A))
    later.loc[on_f, "adj_close"] *= 3.0
    assert sig.betas(A, _upto(later, A), ["ACME"]).equals(base_t)


# ------------------------------------------------------------------ the book against specdiv_wait, on its own fixtures

HIST_ALL = _hist({s: (1.0 + 0.2 * k, None) for k, s in enumerate(("ACME", *[f"S{k}" for k in range(8)]))}, fx.DAYS[-1])


def _both(asof, px=None, ev=None, hist=HIST_ALL):
    ev = fx._ev() if ev is None else ev
    ev = ev[ev["first_seen"].dt.date <= asof]
    px = fx._px() if px is None else px
    panels = {"px": _upto(px, asof), "specdivs": ev, "hist": _upto(hist, asof)}
    return base.wait(asof, panels), sig.wait_beta(asof, panels)


SYMS8 = tuple(f"S{k}" for k in range(8))
SCENARIOS = {
    "one name": {},
    "seen late": {"ev": fx._ev(seen=fx.DAYS[15])},
    "price floor": {"px": fx._px(close=1.99)},
    "adv floor": {"px": fx._px(volume=9_999)},
    "yield floor": {"ev": fx._ev(amount=0.49)},
    "two rows add": {"ev": pd.concat([fx._ev(amount=0.30, i=0), fx._ev(amount=0.25, i=1)], ignore_index=True)},
    "no close one day": {"px": fx._px(skip={("ACME", fx.DAYS[12])})},
    "a fund": {"ev": fx._ev(name="Acme Income Fund")},
    "eight names share half": {"px": fx._px(syms=SYMS8), "ev": pd.concat([fx._ev(sym=s) for s in SYMS8], ignore_index=True)},
}


@pytest.mark.parametrize("case", sorted(SCENARIOS))
def test_longs_are_specdiv_waits_on_every_day_of_its_fixtures(case):
    held = 0
    for d in fx.DAYS[:28]:
        b, v = _both(d, **SCENARIOS[case])
        assert b.empty == v.empty, d
        if b.empty:
            continue
        held += 1
        assert v.drop(IWM).to_dict() == b.drop(IWM).to_dict(), d
        assert set(v.index) == set(b.index) and v[IWM] < 0
    assert held or case in ("price floor", "adv floor", "yield floor", "a fund")


def test_no_hedge_price_today_means_nothing_in_either_book():
    px = fx._px()
    px = px[~((px["symbol"] == "IWM") & (px["date"].dt.date == fx.DAYS[12]))]
    b, v = _both(fx.DAYS[12], px=px)
    assert b.empty and v.empty


def test_the_hedge_is_minus_the_sum_of_weight_times_beta():
    case = SCENARIOS["eight names share half"]
    b, v = _both(fx.SEEN, **case)
    longs = b.drop(IWM)
    t = sig.betas(fx.SEEN, _upto(HIST_ALL, fx.SEEN), list(longs.index))
    assert (t["n"] == sig.WINDOW).all() and t["beta"].nunique() == 8
    assert v[IWM] == pytest.approx(-(longs * t["beta"]).sum(), abs=1e-15)
    assert v[IWM] != pytest.approx(b[IWM], abs=1e-3)                               # not the base book's 1:1


def test_with_no_history_the_book_is_the_base_book_to_the_last_bit():
    """n = 0 for every name: beta 1, so IWM is -size * names exactly. With six or seven names a running sum of
    the sizes (pandas' .sum()) misses size * names in the last bit; the exact sum (math.fsum) does not."""
    many = {k: {"px": fx._px(syms=SYMS8[:k]), "ev": pd.concat([fx._ev(sym=s) for s in SYMS8[:k]], ignore_index=True)}
            for k in (6, 7)}
    for case, kw in [("one name", SCENARIOS["one name"]), ("eight", SCENARIOS["eight names share half"]),
                     ("six", many[6]), ("seven", many[7])]:
        only_today = pd.concat([HIST_ALL[HIST_ALL["symbol"] == IWM],
                                HIST_ALL[(HIST_ALL["symbol"] != IWM) & (HIST_ALL["date"].dt.date == fx.SEEN)]])
        b, v = _both(fx.SEEN, hist=only_today, **kw)
        assert not b.empty and v.to_dict() == b.to_dict(), case


# ------------------------------------------------------------------ both books through the engine, and the pair

def _evening(d):
    return dt.datetime.combine(d, dt.time(18, 30), tzinfo=engine.NY).astimezone(UTC)


def _world_frames():
    """A year and a quarter of sessions; two names seen on SEEN with an ex-date 12 sessions later; IWM moves."""
    end = dt.date(2026, 4, 24)
    h = _hist({"ACME": (1.6, None), "BOLT": (0.4, None)}, end, seed=5, start=dt.date(2025, 1, 2))
    days = sorted(h["date"].dt.date.unique())
    seen = days[-25]
    ex = days[days.index(seen) + 12]
    px = h[h["date"].dt.date >= end - dt.timedelta(days=base_fetch.PX_DAYS)][["date", "symbol", "close", "volume"]]
    ev = pd.concat([fx._ev(sym=s, seen=seen, ex=ex, amount=3.0, i=k) for k, s in enumerate(("ACME", "BOLT"))],
                   ignore_index=True)
    seen_hb = pd.DataFrame({"date": pd.to_datetime(sorted(px["date"].dt.date.unique()))})
    return {"specdivs_px.parquet": px, "specdivs.parquet": ev, "specdivs_seen.parquet": seen_hb,
            "specdiv_hist_px.parquet": h}, days, seen, ex


def _state(root: Path, frames: dict, src: Path | None = None, only=None):
    st = root / "state"
    (st / "panels").mkdir(parents=True)
    for name, df in frames.items():
        if only is not None and name not in only:
            continue
        if src is not None:
            shutil.copy(src / "panels" / name, st / "panels" / name)
        else:
            df.to_parquet(st / "panels" / name, index=False)
    return st


def _books(started):
    return {s: dataclasses.replace(book_mod.load(BOOKS / f"{s}.json"), started=started)
            for s in ("specdiv_wait", "specdiv_wait_beta")}


def test_through_the_engine_the_books_differ_by_the_iwm_leg_alone_and_pair_on_the_shared_panels(tmp_path):
    frames, days, seen, ex = _world_frames()
    st = _state(tmp_path, frames)
    books = _books(days[0])
    decide_on = days[days.index(seen) - 2: days.index(ex)]
    for d in decide_on:
        for b in books.values():
            assert engine.decide(b, st, d, now=_evening(d))["status"] == "DECIDED", (b.slug, d)
    rec = {s: {d: json.loads((st / s / "decisions" / f"{d}.json").read_text()) for d in decide_on} for s in books}
    held = [d for d in decide_on if rec["specdiv_wait"][d]["weights"]]
    assert held == days[days.index(seen): days.index(ex) - 2]
    for d in decide_on:
        wb, wv = dict(rec["specdiv_wait"][d]["weights"]), dict(rec["specdiv_wait_beta"][d]["weights"])
        hb, hv = wb.pop(IWM, 0.0), wv.pop(IWM, 0.0)
        assert wv == wb, d
        pb, pv = rec["specdiv_wait"][d]["panel_sha256"], rec["specdiv_wait_beta"][d]["panel_sha256"]
        assert set(pv) == set(pb) | {"hist"} and all(pv[k] == pb[k] for k in pb)
        if wb:
            t = sig.betas(d, _upto(frames["specdiv_hist_px.parquet"], d), sorted(wb))
            assert hv == pytest.approx(-sum(wb[s] * t.at[s, "beta"] for s in wb), abs=1e-15) and hv != hb
    # marked alike: the P&L difference is the IWM leg's, session by session
    marks = frames["specdiv_hist_px.parquet"][["date", "symbol", "close"]].assign(dividend=0.0)
    marks = marks[marks["date"].dt.date >= decide_on[0]]
    for b in books.values():
        engine.mark(b, st, marks)
    sc = {s: pd.read_csv(st / s / "scores.csv", dtype={"decision_asof": str}).set_index("date") for s in books}
    scored = sc["specdiv_wait"].index[sc["specdiv_wait"]["status"] == "SCORED"]
    assert len(scored) == len(held)
    m = marks[marks["symbol"] == IWM]
    iwm = pd.Series(m["close"].to_numpy(), index=m["date"].dt.date.astype(str))
    for day in scored:
        a = sc["specdiv_wait"].at[day, "decision_asof"]
        leg = 1_000_000 * (rec["specdiv_wait_beta"][dt.date.fromisoformat(a)]["weights"][IWM]
                           - rec["specdiv_wait"][dt.date.fromisoformat(a)]["weights"][IWM])
        leg *= iwm[day] / iwm[sc["specdiv_wait"].at[day, "prev"]] - 1
        diff = sc["specdiv_wait_beta"].at[day, "pnl_price_usd"] - sc["specdiv_wait"].at[day, "pnl_price_usd"]
        assert diff == pytest.approx(leg, abs=0.02)
    # the private page pairs every one of those sessions: the extra history panel is not "different panels"
    pr, why = scoreboard.paired(st, books["specdiv_wait_beta"], books["specdiv_wait"])
    assert [str(d) for d in pr["date"]] == list(scored) and why["different panels"] == 0


def test_a_later_history_row_does_not_change_the_decision(tmp_path):
    frames, days, seen, ex = _world_frames()
    asof = days[days.index(seen) + 3]
    st_full = _state(tmp_path / "a", frames)
    cut = {k: (_upto(v, asof, "first_seen") if k == "specdivs.parquet" else _upto(v, asof)) for k, v in frames.items()}
    st_cut = _state(tmp_path / "b", cut)
    # and a wild print after the as-of in the full world
    h = frames["specdiv_hist_px.parquet"].copy()
    h.loc[(h["symbol"] == "ACME") & (h["date"].dt.date > asof), "adj_close"] *= 5
    h.to_parquet(st_full / "panels" / "specdiv_hist_px.parquet", index=False)
    b = _books(days[0])["specdiv_wait_beta"]
    out = []
    for st in (st_full, st_cut):
        assert engine.decide(b, st, asof, now=_evening(asof))["status"] == "DECIDED"
        out.append(json.loads((st / b.slug / "decisions" / f"{asof}.json").read_text())["weights"])
    assert out[0] == out[1] and len(out[0]) == 3


def test_specdiv_waits_decision_file_is_byte_identical_with_the_new_book_beside_it(tmp_path):
    frames, days, seen, ex = _world_frames()
    asof = days[days.index(seen) + 2]
    alone = _state(tmp_path / "alone", frames, only=("specdivs_px.parquet", "specdivs.parquet", "specdivs_seen.parquet"))
    beside = _state(tmp_path / "beside", frames, src=alone,
                    only=("specdivs_px.parquet", "specdivs.parquet", "specdivs_seen.parquet"))
    frames["specdiv_hist_px.parquet"].to_parquet(beside / "panels" / "specdiv_hist_px.parquet", index=False)
    books = _books(days[0])
    assert engine.decide(books["specdiv_wait_beta"], beside, asof, now=_evening(asof))["status"] == "DECIDED"
    for st in (alone, beside):
        assert engine.decide(books["specdiv_wait"], st, asof, now=_evening(asof))["status"] == "DECIDED"
    f = Path("specdiv_wait") / "decisions" / f"{asof}.json"
    assert (alone / f).read_bytes() == (beside / f).read_bytes()


# ------------------------------------------------------------------ specdiv_wait's code, fetcher and book file are untouched

# sha256 of the three files at origin/shadow 9c87554 (2026-12-02), when this book was added. The live events book
# trades specdiv_wait's decisions; a change to any of these changes a live paper book and must re-pin here on purpose.
PINNED = {
    "shadow/signals/specdiv.py": "1051c1b21bb59f7bed95b06f7d7dba1584b078d7a343d07ce2c64d02550eb91a",
    "shadow/fetch/specdivs.py": "d826ecfd8b2de8a6494abfafc9b98ca78b5683a1adf6f5fc76cc28ba0f8c0700",
    "shadow/books/specdiv_wait.json": "3ad841040ca3b858857fcc35dd9e206aabde2f99078ff5d3190f5d9f3311ede9",
}


@pytest.mark.parametrize("rel", sorted(PINNED))
def test_specdiv_waits_files_are_byte_identical(rel):
    assert hashlib.sha256((REPO / rel).read_bytes()).hexdigest() == PINNED[rel], rel


def test_the_history_fetch_writes_only_its_own_panel_and_asks_for_every_live_name(tmp_path, monkeypatch):
    today = dt.datetime.now(engine.NY).date()
    st = tmp_path / "state"
    (st / "panels").mkdir(parents=True)
    ev = pd.concat([fx._ev(sym="AHEAD", ex=today + dt.timedelta(days=20), i=0),
                    fx._ev(sym="OLD", ex=today - dt.timedelta(days=60), i=1)], ignore_index=True)
    ev.to_parquet(st / "panels" / "specdivs.parquet", index=False)
    fx._px().to_parquet(st / "panels" / "specdivs_px.parquet", index=False)
    pd.DataFrame({"date": pd.to_datetime(fx.DAYS)}).to_parquet(st / "panels" / "specdivs_seen.parquet", index=False)
    before = {p.name: p.read_bytes() for p in (st / "panels").iterdir()}
    asked = {}

    def fake_fetch(symbols, days, last, *, adjusted=False):
        asked.update(symbols=list(symbols), days=days, adjusted=adjusted)
        return _hist({"AHEAD": (1.0, None)}, fx.DAYS[-1])

    monkeypatch.setenv("SHADOW_STATE_DIR", str(st))
    monkeypatch.setattr(specdiv_hist.yf_px, "fetch", fake_fetch)
    assert specdiv_hist.main([]) == 0
    assert asked == {"symbols": [IWM] + base_fetch.live_symbols(ev, today), "days": specdiv_hist.HIST_DAYS,
                     "adjusted": True}
    assert asked["symbols"] == [IWM, "AHEAD"]
    after = {p.name: p.read_bytes() for p in (st / "panels").iterdir()}
    assert set(after) == set(before) | {specdiv_hist.PANEL}
    assert all(after[k] == v for k, v in before.items())
    assert set(pd.read_parquet(st / "panels" / specdiv_hist.PANEL)["symbol"]) == {IWM, "AHEAD"}


def test_the_history_fetch_refuses_without_the_event_panel_or_without_iwm(tmp_path, monkeypatch):
    st = tmp_path / "state"
    (st / "panels").mkdir(parents=True)
    monkeypatch.setenv("SHADOW_STATE_DIR", str(st))
    monkeypatch.setattr(specdiv_hist.yf_px, "fetch", lambda *a, **k: _hist({"ACME": (1.0, None)}, fx.DAYS[-1]))
    with pytest.raises(FileNotFoundError, match="specdivs.parquet"):
        specdiv_hist.main([])
    fx._ev().to_parquet(st / "panels" / "specdivs.parquet", index=False)
    monkeypatch.setattr(specdiv_hist.yf_px, "fetch",
                        lambda *a, **k: _hist({"ACME": (1.0, None)}, fx.DAYS[-1]).query("symbol != 'IWM'"))
    with pytest.raises(RuntimeError, match="IWM"):
        specdiv_hist.main([])
    assert not (st / "panels" / specdiv_hist.PANEL).exists()


def test_the_history_window_covers_a_beta_on_every_session_for_three_years():
    d = dt.date(2025, 1, 2)
    while d <= dt.date(2027, 12, 31):
        if is_trading_day(d):
            assert sig.window_sessions(d)[0] >= d - dt.timedelta(days=specdiv_hist.HIST_DAYS), d
        d += dt.timedelta(days=1)


# ------------------------------------------------------------------ the committed book file

def test_the_book_file_is_specdiv_waits_plus_the_history_panel_and_its_own_fetch():
    raw = {s: json.loads((BOOKS / f"{s}.json").read_text()) for s in ("specdiv_wait", "specdiv_wait_beta")}
    w, v = raw["specdiv_wait"], raw["specdiv_wait_beta"]
    differ = ("slug", "signal", "panels", "refresh", "started", "public", "compare_to")
    assert {k: x for k, x in w.items() if k not in differ} == {k: x for k, x in v.items() if k not in differ}
    assert v["card"] == w["card"] and v["fill"] == "next_close" and v["notional_usd"] == w["notional_usd"]
    assert (v["slug"], v["signal"], v["started"], v["enabled"], v["public"], v["compare_to"]) == (
        "specdiv_wait_beta", "shadow.signals.specdiv_beta:wait_beta", "2026-12-02", True, False, "specdiv_wait")
    assert {k: p for k, p in v["panels"].items() if k != sig.HIST} == w["panels"]
    assert v["panels"][sig.HIST] == {"path": specdiv_hist.PANEL, "date_col": "date", "required_asof": True}
    # One refresh of specdiv_wait's panels, its own: specdiv_wait sorts first, so this book decides on the very files
    # specdiv_wait just decided on (a second fetch could add a row or move Yahoo's last bar between the two decisions).
    assert v["refresh"] == [["python3", "-B", "-m", "shadow.fetch.specdiv_hist"]]
    order = [b.slug for b in book_mod.load_all(BOOKS)]
    assert order.index("specdiv_wait") < order.index("specdiv_wait_beta")


# ------------------------------------------------------------------ the pair compares the panels both books read

def test_same_inputs_compares_the_shared_panels_and_nothing_else_changes():
    a = {"px": "1", "specdivs": "2"}
    assert scoreboard.same_inputs(a, {**a, "hist": "9"})
    assert not scoreboard.same_inputs(a, {**a, "px": "0", "hist": "9"})
    assert scoreboard.same_inputs(a, dict(a)) and not scoreboard.same_inputs(a, {**a, "px": "0"})
    assert not scoreboard.same_inputs(a, None) and scoreboard.same_inputs(None, None)
    assert not scoreboard.same_inputs(a, {"other": "1"}) and scoreboard.same_inputs({}, {})
