"""The dear-third ex-date book: which premium it reads, the cut, the hedge, and what it refuses. Synthetic data."""
import datetime as dt
import json
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ops.schedule.nyse_calendar import is_trading_day
from shadow import book as book_mod
from shadow import engine
from shadow.engine import Unmeasured
from shadow.fetch import cef_nav
from shadow.signals import cef_exdate as base
from shadow.signals import cef_exdate_dear as sig

DAYS = [d.date() for d in pd.bdate_range("2026-03-02", "2026-04-17") if is_trading_day(d.date())]
SYMS = [f"F{i:02d}" for i in range(36)]              # premium on every session: F00 cheapest .. F35 dearest
K = 25                                               # DAYS[K] is the decision date
BOOKS = Path(book_mod.__file__).parent / "books"


def _panels(events, days=DAYS[:K + 1], navs=None, syms=SYMS):
    px = pd.DataFrame([{"date": pd.Timestamp(d), "symbol": s, "close": 10.0, "volume": 200_000} for d in days for s in syms])
    nav = pd.DataFrame([{"date": pd.Timestamp(d), "symbol": s, "nav": 10.0 / (0.80 + 0.01 * i)}
                        for d in days for i, s in enumerate(syms)])
    for (d, s), v in (navs or {}).items():
        nav.loc[(nav["date"] == pd.Timestamp(d)) & (nav["symbol"] == s), "nav"] = v
    ex = pd.DataFrame([{"first_seen": pd.Timestamp(DAYS[5]), "symbol": s, "ex_date": pd.Timestamp(x), "amount": 0.1}
                       for s, x in events], columns=["first_seen", "symbol", "ex_date", "amount"])
    return {"px": px, "exdates": ex, "nav": nav}


def test_only_the_dear_funds_are_short_and_pcef_carries_their_dollars():
    p = _panels([("F35", DAYS[K]), ("F30", DAYS[K - 1]), ("F24", DAYS[K + 1]), ("F10", DAYS[K]), ("F34", DAYS[K - 2])])
    # 36 premiums: the 2/3 quantile lies between F23 and F24, so F24 is in and F10 is not; F34's window has ended
    assert sig.dear_third_pcef(DAYS[K], p).to_dict() == pytest.approx({"F24": -.1, "F30": -.1, "F35": -.1, "PCEF": .3})


def test_many_shorts_share_half_the_book():
    p = _panels([(s, DAYS[K]) for s in SYMS])
    w = sig.dear_third_pcef(DAYS[K], p)
    assert len(w) == 13 and w["PCEF"] == pytest.approx(.5) and w["F24"] == pytest.approx(-.5 / 12)


@pytest.mark.parametrize("shift", [-1, 0, 1])
def test_the_premium_read_is_two_sessions_before_that_funds_own_ex_date(shift):
    """F20 is made dear on exactly one session; it is short only if that session is X-2."""
    x = DAYS[K + shift]
    for back in (1, 2, 3, 4):
        day = DAYS[K + shift - back]
        w = sig.dear_third_pcef(DAYS[K], _panels([("F20", x)], navs={(day, "F20"): 9.3}))
        assert ("F20" in w.index) == (back == 2)


def test_the_decision_dates_own_nav_is_never_read_and_none_is_needed():
    p = _panels([("F35", DAYS[K + 1]), ("F35", DAYS[K]), ("F35", DAYS[K - 1])])
    p["nav"] = p["nav"][p["nav"]["date"] < pd.Timestamp(DAYS[K])]
    assert sig.dear_third_pcef(DAYS[K], p).to_dict() == pytest.approx({"F35": -.1, "PCEF": .1})


def test_a_fund_on_the_cut_is_not_above_it():
    nav = {(DAYS[K - 2], s): 10.0 for s in SYMS}      # every premium equal
    assert sig.dear_third_pcef(DAYS[K], _panels([("F35", DAYS[K])], navs=nav)).empty


def test_the_cut_is_taken_over_eligible_funds_only():
    p = _panels([("F23", DAYS[K])])
    assert sig.dear_third_pcef(DAYS[K], p).empty                                   # just below the cut of all 36
    thin = p["px"]["symbol"].isin(["F34", "F35"])
    p["px"].loc[thin, "volume"] = 10_000                                           # two dear funds drop out of the pool
    assert list(sig.dear_third_pcef(DAYS[K], p).index) == ["F23", "PCEF"]


@pytest.mark.parametrize("nav", [np.nan, 0.0, 3.0])   # missing, zero, and a 233% premium: another share basis
def test_a_fund_whose_premium_was_not_measured_is_not_short(nav):
    p = _panels([("F35", DAYS[K]), ("F34", DAYS[K])], navs={(DAYS[K - 2], "F35"): nav})
    assert list(sig.dear_third_pcef(DAYS[K], p).index) == ["F34", "PCEF"]


def test_a_partial_cross_section_is_refused_only_when_it_is_needed():
    p = _panels([("F35", DAYS[K])])
    gone = p["nav"]["symbol"].isin(SYMS[:8]) & (p["nav"]["date"] == pd.Timestamp(DAYS[K - 2]))   # 28 of 36 is 78%
    q = dict(p, nav=p["nav"][~gone])
    with pytest.raises(Unmeasured, match="28 of 36"):
        sig.dear_third_pcef(DAYS[K], q)
    assert not sig.dear_third_pcef(DAYS[K], dict(q, exdates=_panels([("F35", DAYS[K + 1])])["exdates"])).empty
    assert sig.dear_third_pcef(DAYS[K], dict(q, exdates=_panels([])["exdates"])).empty
    p["nav"] = p["nav"][~(gone & (p["nav"]["symbol"] != "F07"))]                                 # 29 of 36 is 81%
    assert not sig.dear_third_pcef(DAYS[K], p).empty


def test_a_hole_in_the_prices_counts_against_the_funds_eligible_today():
    p = _panels([("F35", DAYS[K])])
    hole = p["px"]["symbol"].isin(SYMS[:20]) & (p["px"]["date"] == pd.Timestamp(DAYS[K - 2]))
    with pytest.raises(Unmeasured, match="16 of 36"):
        sig.dear_third_pcef(DAYS[K], dict(p, px=p["px"][~hole]))


@pytest.mark.parametrize("day", [K - 1, K])
def test_a_fund_not_eligible_before_its_ex_date_or_today_is_not_short(day):
    p = _panels([("F35", DAYS[K]), ("F34", DAYS[K])])
    f = p["px"]["symbol"] == "F35"
    p["px"].loc[f, ["close", "volume"]] = [2.5, 400_000]
    p["nav"].loc[p["nav"]["symbol"] == "F35", "nav"] = 2.2
    assert "F35" in sig.dear_third_pcef(DAYS[K], p).index
    p["px"].loc[f & (p["px"]["date"] == pd.Timestamp(DAYS[day])), "close"] = 1.9       # under $2, and no 40% move
    assert list(sig.dear_third_pcef(DAYS[K], p).index) == ["F34", "PCEF"]


@pytest.mark.parametrize("nav, short", [(10 / 1.59, True), (10 / 1.61, False)])
def test_a_premium_beyond_the_limit_on_every_day_is_no_reading(nav, short):
    p = _panels([("F35", DAYS[K])], navs={(d, "F35"): nav for d in DAYS})
    assert ("F35" in sig.dear_third_pcef(DAYS[K], p).index) == short


def _scaled(p, name, col, days, by):
    q = p[name].copy()
    q.loc[(q["symbol"] == "F35") & q["date"].isin([pd.Timestamp(d) for d in days]), col] *= by
    return dict(p, **{name: q})


@pytest.mark.parametrize("name, col, by", [("px", "close", 1.5), ("nav", "nav", 1.3)])
def test_a_change_of_share_basis_after_the_premiums_date_is_no_reading_and_one_before_it_is_ignored(name, col, by, capsys):
    p = _panels([("F35", DAYS[K]), ("F34", DAYS[K])])
    assert list(sig.dear_third_pcef(DAYS[K], _scaled(p, name, col, DAYS[K - 1:K + 1], by)).index) == ["F34", "PCEF"]
    assert f"F35 {DAYS[K]}" in capsys.readouterr().out
    earlier = _scaled(p, name, col, DAYS[:K - 2], 1 / by)              # the change is ON X-2
    assert list(sig.dear_third_pcef(DAYS[K], earlier).index) == ["F34", "F35", "PCEF"]
    assert capsys.readouterr().out == ""


def test_a_nav_that_falls_on_the_funds_own_ex_date_is_a_payment():
    p = _panels([("F35", DAYS[K]), ("F34", DAYS[K])])
    paid, other = _scaled(p, "nav", "nav", [DAYS[K]], 0.7), _scaled(p, "nav", "nav", [DAYS[K - 1]], 0.7)
    assert "F35" in sig.dear_third_pcef(DAYS[K], paid).index and "F35" not in sig.dear_third_pcef(DAYS[K], other).index


def test_a_row_after_the_decision_date_or_a_doubled_row_is_refused():
    late, p = _panels([("F35", DAYS[K])], days=DAYS[:K + 2]), _panels([("F35", DAYS[K])])
    for name in ("px", "nav"):
        with pytest.raises(engine.ShadowError, match="lookahead"):
            sig.dear_third_pcef(DAYS[K], dict(p, **{name: late[name]}))
        with pytest.raises(engine.ShadowError, match="two .* rows"):
            sig.dear_third_pcef(DAYS[K], dict(p, **{name: pd.concat([p[name], p[name].tail(1)])}))


def test_the_shorts_are_a_subset_of_the_all_funds_books():
    p = _panels([("F35", DAYS[K]), ("F10", DAYS[K]), ("F30", DAYS[K - 1])])
    a, b = base.after_capped_pcef(DAYS[K], p), sig.dear_third_pcef(DAYS[K], p)
    assert set(b.index) < set(a.index) and b.sum() == pytest.approx(0) and b["F35"] == pytest.approx(a["F35"])


def test_a_universe_that_holds_the_etf_is_refused():
    with pytest.raises(ValueError, match="PCEF"):
        sig.dear_third_pcef(DAYS[K], _panels([("F35", DAYS[K])], syms=SYMS + ["PCEF"]))


def test_through_the_engine_later_rows_change_nothing(tmp_path):
    raw = json.loads((BOOKS / "cef_exdate_dear_pcef.json").read_text()) | {"started": DAYS[1].isoformat(), "refresh": []}
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "cef_exdate_dear_pcef.json").write_text(json.dumps(raw))
    book = book_mod.load(tmp_path / "b" / "cef_exdate_dear_pcef.json")
    got = []
    for n, days in enumerate((DAYS[:K + 1], DAYS)):
        p = _panels([("F35", DAYS[K]), ("F31", DAYS[K + 1])], days=days)
        if n:                                                                        # what is not yet known may be anything
            p["nav"].loc[p["nav"]["date"] > pd.Timestamp(DAYS[K]), "nav"] = 1.0
        d = tmp_path / f"s{n}"
        (d / "panels").mkdir(parents=True)
        p["exdates_seen"] = pd.DataFrame({"date": [pd.Timestamp(x) for x in days]})
        for q in book.panels:
            p[q.name].to_parquet(d / "panels" / q.path)
        res = engine.decide(book, d, DAYS[K])
        got.append(json.loads(Path(res["path"]).read_text())["weights"])
    assert got[0] == got[1] == pytest.approx({"F31": -.1, "F35": -.1, "PCEF": .2})


def test_the_book_file_differs_from_the_all_funds_book_only_in_its_own_keys():
    a, b = (json.loads((BOOKS / f"{s}.json").read_text()) for s in ("cef_exdate_after_pcef", "cef_exdate_dear_pcef"))
    assert {k for k in a if a[k] != b[k]} == {"slug", "signal", "panels", "refresh", "started", "compare_to"}
    assert b["signal"] == "shadow.signals.cef_exdate_dear:dear_third_pcef" and b["compare_to"] == a["slug"]
    assert {k: v for k, v in b["panels"].items() if k != "nav"} == a["panels"]
    assert b["panels"]["nav"] == {"path": "cef_v1_nav.parquet", "date_col": "date", "required_asof": False}
    assert b["started"] == "2026-12-29" and (sig.QUANTILE, base.MAX_NAME_WEIGHT) == (2 / 3, 0.10)


# ---------------------------------------------------------------- the fetcher

def _yahoo(monkeypatch, value=lambda s, d: 10.0, empty=()):
    calls = []

    def download(names, start, end, **kw):
        calls.append(list(names))
        if set(names) & set(empty):
            return pd.DataFrame()
        idx = pd.DatetimeIndex([d for d in pd.bdate_range(start, end)], name="Date")
        return pd.concat({"Close": pd.DataFrame({s: [value(s, d.date()) for d in idx] for s in names}, idx)}, axis=1)
    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=download))
    return calls


def test_the_map_covers_the_universe_and_the_panel_carries_fund_tickers(monkeypatch):
    m = cef_nav.nav_symbols("cef_v1")
    assert len(m) == 91 and m["XADEX"] == "ADX"
    last = dt.date(2026, 3, 13)
    calls = _yahoo(monkeypatch, lambda s, d: np.nan if s == "XADEX" else 12.0)
    df = cef_nav.fetch(m, 10, last)
    assert max(map(len, calls)) == 10 and sum(map(len, calls)) == 91
    assert set(df["symbol"]) == set(m.values()) - {"ADX"}                           # no value: left out
    assert df["date"].max().date() == last and list(df.columns) == ["date", "symbol", "nav"]


def test_an_empty_batch_costs_its_own_funds_and_an_empty_or_bad_answer_writes_nothing(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("SHADOW_STATE_DIR", str(tmp_path))
    m = cef_nav.nav_symbols("cef_v1")
    _yahoo(monkeypatch, lambda s, d: 0.0 if s == "XADEX" else 12.0)
    with pytest.raises(RuntimeError, match="zero or less"):
        cef_nav.main(["cef_v1"])
    _yahoo(monkeypatch, empty=set(m))
    with pytest.raises(RuntimeError, match="no NAV at all"):
        cef_nav.main(["cef_v1"])
    assert not list(tmp_path.rglob("*.parquet"))
    _yahoo(monkeypatch, empty={"XXGRX"})                                              # alone in the last batch
    assert cef_nav.main(["cef_v1"]) == 0 and "90 of 91 funds; none for ['GRX']" in capsys.readouterr().out


def test_a_download_past_the_deadline_is_refused(monkeypatch):
    _yahoo(monkeypatch)
    t = iter(range(0, 10_000, 200))                                                  # 200 s a batch
    monkeypatch.setattr(cef_nav.time, "monotonic", lambda: next(t))
    with pytest.raises(RuntimeError, match="not finished"):
        cef_nav.fetch(cef_nav.nav_symbols("cef_v1"), 10, dt.date(2026, 3, 13))
