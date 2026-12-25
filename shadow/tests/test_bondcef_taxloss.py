"""The bond-CEF season books: calendar, overhang, weights, refusals, the fetch window and the universe rules.

Synthetic data throughout: these test the code, never a claim about the market.
"""
import csv
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ops.schedule.nyse_calendar import next_trading_day, previous_trading_day
from shadow import book as book_mod
from shadow import engine
from shadow.fetch import bondcef_px as F
from shadow.signals import bondcef_taxloss as S
from shadow.universes import build_bondcef_v1 as B

BOOKS = Path(__file__).resolve().parents[1] / "books"
UNIVERSE = Path(__file__).resolve().parents[1] / "universes" / "bondcef_v1.csv"
D = dt.date(2026, 12, 24)
X = dt.date(2027, 1, 29)
LAST = previous_trading_day(previous_trading_day(X))      # X-2: the last decision that holds


def _sessions(end: dt.date, n: int) -> list:
    out = [end]
    while len(out) < n:
        out.append(previous_trading_day(out[-1]))
    return out[::-1]


def _panels(end=dt.date(2027, 2, 5), n=820, seed=3, n_each=12):
    """Twelve municipal and twelve taxable funds and IEF. Four funds are built to fail one floor each."""
    rng = np.random.default_rng(seed)
    days = _sessions(end, n)
    rows = []
    syms = [f"M{i:02d}" for i in range(n_each)] + [f"T{i:02d}" for i in range(n_each)]
    ief = 100 * np.cumprod(1 + rng.normal(0, 0.004, n))
    for k, s in enumerate(syms + ["IEF"]):
        if s == "IEF":
            px = ief
        else:
            px = 12 * np.cumprod(1 + rng.normal(0.0001, 0.008, n) + 0.3 * (ief / np.roll(ief, 1) - 1) * (k % 3))
        vol = rng.uniform(40_000, 120_000, n)
        d = days
        if s == "M00":
            px = px / 10.0                       # below $2
        if s == "T00":
            vol = vol / 100.0                    # below the ADV floor
        if s == "M01":
            d, px, vol = days[-200:], px[-200:], vol[-200:]    # too short a history
        frame = pd.DataFrame({"date": pd.to_datetime(d), "symbol": s, "close": px, "volume": vol, "adj_close": px * 1.0})
        if s == "T01":
            frame = frame[frame["date"].dt.date != D]          # no row on D
        rows.append(frame)
    px = pd.concat(rows, ignore_index=True)
    shares = pd.DataFrame({"date": pd.Timestamp(2026, 12, 7), "symbol": syms, "shares": 10_000_000.0})
    groups = pd.DataFrame({"date": pd.Timestamp(2026, 12, 5), "symbol": syms,
                           "group": ["muni"] * n_each + ["taxable_bond"] * n_each})
    return {"px": px, "shares": shares, "groups": groups}


def _upto(panels, day):
    return {k: v[pd.to_datetime(v["date"]).dt.date <= day].copy() for k, v in panels.items()}


# ------------------------------------------------------------------ calendar

def test_the_2026_season_is_24_december_to_29_january():
    assert (S.decision_date(2026), S.exit_date(2026)) == (D, X)
    assert (S.decision_date(2025), S.exit_date(2025)) == (dt.date(2025, 12, 24), dt.date(2026, 1, 30))
    assert S.decision_date(2027) == dt.date(2027, 12, 23)        # the 24th is the observed holiday


def test_decision_rows_run_from_d_to_x_minus_2():
    assert S.season_of(previous_trading_day(D)) is None
    assert S.season_of(D) == (D, X) and S.season_of(LAST) == (D, X)
    assert S.season_of(next_trading_day(LAST)) is None and S.season_of(X) is None


@pytest.mark.parametrize("day", [dt.date(2026, 11, 30), dt.date(2026, 12, 23), dt.date(2027, 1, 28),
                                 dt.date(2027, 1, 29), dt.date(2027, 2, 3), dt.date(2026, 6, 1)])
def test_flat_outside_the_season_without_reading_a_panel(day):
    for fn in (S.l_minus_all, S.l_beta_ief):
        w = fn(day, {})
        assert isinstance(w, pd.Series) and w.empty


# ------------------------------------------------------------------ overhang

def _brute(q, v, shares):
    v = np.where(np.isfinite(v / shares) & (v / shares <= 1) & (v >= 0), v / shares, 0.0)
    w = np.array([v[s] * np.prod(1 - v[s + 1:]) for s in range(len(q))])
    return (q[-1] - (w * q).sum() / w.sum()) / q[-1]


def test_overhang_is_grinblatt_han_eq_9():
    rng = np.random.default_rng(0)
    q = 10 * np.cumprod(1 + rng.normal(0, 0.01, 300))
    v = rng.uniform(1e4, 1e5, 300)
    assert S.overhang(q, v, 5e6) == pytest.approx(_brute(q, v, 5e6), rel=1e-10, abs=1e-12)
    v[[5, 50]] = [np.nan, -3.0]
    assert S.overhang(q, v, 5e6) == pytest.approx(_brute(q, v, 5e6), rel=1e-10, abs=1e-12)


def test_overhang_edges():
    assert S.overhang(np.full(50, 7.0), np.full(50, 1e4), 1e6) == pytest.approx(0.0, abs=1e-15)
    assert np.isnan(S.overhang(np.full(50, 7.0), np.zeros(50), 1e6))
    q = np.linspace(10, 12, 40)
    assert S.overhang(q * 3, np.full(40, 1e4), 1e6) == pytest.approx(S.overhang(q, np.full(40, 1e4), 1e6))
    with pytest.raises(ValueError):
        S.overhang(q, np.full(40, 1e4), 0.0)
    with pytest.raises(ValueError):
        S.overhang(np.ones(S.WINDOW + 1), np.ones(S.WINDOW + 1), 1e6)


# ------------------------------------------------------------------ the books

def test_l_minus_all_weights_on_d():
    p = _upto(_panels(), D)
    w = S.l_minus_all(D, p)
    assert w.notna().all() and np.isfinite(w).all()
    cs = S.cross_section(D, p)
    assert not cs.loc[["M00", "M01", "T00", "T01"], "eligible"].any()
    t = S.terciles(cs)
    for grp in S.GROUPS:
        e = t[t["group"] == grp]
        n, nl = len(e), int((e["q"] == 1).sum())
        assert n == 10 and nl == 3                       # ceil(rank / n * 3) == 1: ranks 1 to 3 of 10
        assert w.reindex(e.index).sum() == pytest.approx(0.0, abs=1e-12)
        for s, q in e["q"].items():
            want = S.GROUP_WEIGHT / nl - S.GROUP_WEIGHT / n if q == 1 else -S.GROUP_WEIGHT / n
            assert w[s] == pytest.approx(want)
        assert (e.loc[e["q"] == 1, "g"].max() <= e.loc[e["q"] > 1, "g"].min())
    assert not set(w.index) & {"M00", "M01", "T00", "T01", "IEF"}


def test_l_beta_ief_weights_and_beta():
    p = _upto(_panels(), D)
    w = S.l_beta_ief(D, p)
    assert w.notna().all() and np.isfinite(w).all()
    longs = w.drop("IEF")
    assert (longs > 0).all() and longs.sum() == pytest.approx(1.0)
    t = S.terciles(S.cross_section(D, p))
    want = 0.0
    px = p["px"].copy()
    px["date"] = pd.to_datetime(px["date"]).dt.date
    days = _sessions(D, S.BETA_RETURNS + 1)
    adj = px.pivot(index="date", columns="symbol", values="adj_close").reindex(days)
    r = (adj / adj.shift(1) - 1).iloc[1:]
    for grp in S.GROUPS:
        loss = sorted(t.index[(t["group"] == grp) & (t["q"] == 1)])
        yb = np.prod(1 + r[loss].mean(axis=1).to_numpy().reshape(-1, 5), axis=1) - 1
        xe = np.prod(1 + r["IEF"].to_numpy().reshape(-1, 5), axis=1) - 1
        want -= S.GROUP_WEIGHT * np.polyfit(xe, yb, 1)[0]
    assert w["IEF"] == pytest.approx(want, rel=1e-9)


@pytest.mark.parametrize("fn", [S.l_minus_all, S.l_beta_ief])
def test_the_season_holds_d_portfolio_and_ignores_later_rows(fn):
    full = _panels()
    w0 = fn(D, _upto(full, D))
    for day in (next_trading_day(D), dt.date(2027, 1, 4), LAST):
        a = fn(day, _upto(full, day))                       # rows after D present (<= day)
        b = fn(day, _upto(full, D))                         # rows after D removed
        pd.testing.assert_series_equal(a.sort_index(), w0.sort_index())
        pd.testing.assert_series_equal(b.sort_index(), w0.sort_index())


def test_a_decision_through_the_engine_is_unchanged_when_later_rows_are_removed(tmp_path):
    full = _panels()
    for slug in ("bondcef_taxloss_season", "bondcef_taxloss_season_ief"):
        b = book_mod.load(BOOKS / f"{slug}.json")
        recs = []
        for k, cut in enumerate((None, D)):
            st = tmp_path / f"{slug}_{k}"
            (st / "panels").mkdir(parents=True)
            for q in b.panels:
                f = full[q.name] if cut is None else _upto(full, cut)[q.name]
                f.to_parquet(st / "panels" / q.path, index=False)
            now = dt.datetime(2026, 12, 24, 23, 0, tzinfo=dt.timezone.utc)
            assert engine.decide(b, st, D, now=now)["status"] == "DECIDED"
            recs.append(json.loads((st / slug / "decisions" / f"{D}.json").read_text())["weights"])
        assert recs[0] == recs[1] and recs[0]


def test_refusals_name_what_is_missing():
    full = _panels()
    p = _upto(full, previous_trading_day(D))
    with pytest.raises(engine.Unmeasured, match="price panel ends"):
        S.l_minus_all(D, p)
    p = _upto(full, D)
    p["shares"] = p["shares"][p["shares"]["symbol"] != "M05"]
    with pytest.raises(engine.Unmeasured, match="M05"):
        S.l_minus_all(D, p)
    p = _upto(full, D)
    p["shares"] = p["shares"].assign(date=pd.Timestamp(next_trading_day(D)))   # known only after D
    with pytest.raises(engine.Unmeasured, match="no share count"):
        S.l_minus_all(D, p)
    p = _upto(full, D)
    p["groups"] = p["groups"].assign(date=pd.Timestamp(next_trading_day(D)))
    with pytest.raises(engine.Unmeasured, match="no universe build"):
        S.l_minus_all(D, p)
    p = _upto(_panels(n_each=10), D)                       # two of ten fail a floor: 8 < 9
    with pytest.raises(engine.Unmeasured, match="terciles need"):
        S.l_minus_all(D, p)
    p = _upto(full, D)
    p["px"] = p["px"][~((p["px"]["symbol"] == "IEF") & (pd.to_datetime(p["px"]["date"]).dt.date == dt.date(2026, 11, 2)))]
    S.l_minus_all(D, p)                                     # the L - All book does not read IEF
    with pytest.raises(engine.Unmeasured, match="IEF lacks"):
        S.l_beta_ief(D, p)
    with pytest.raises(ValueError):
        S.l_minus_all(dt.date(2026, 12, 19), p)             # a Saturday


def test_a_fund_whose_closes_mix_two_share_bases_is_not_ranked():
    """Yahoo's DHY file, read 2026-12-24: 2.00 on 2025-12-31, then 20.10, for a 1-for-10 split of 2026-09-30."""
    p = _panels(end=D)
    before = S.cross_section(D, p)
    assert before.loc["M05", "eligible"] and before.loc["T05", "eligible"]
    px, day = p["px"], pd.Timestamp(2026, 1, 2)
    px.loc[(px["symbol"] == "M05") & (px["date"] < day), "close"] /= 10.0         # a reverse split not re-based
    px.loc[(px["symbol"] == "T05") & (px["date"] < day), "close"] *= 2.0          # a forward split not re-based
    after = S.cross_section(D, p)
    assert not after.loc["M05", "eligible"] and not after.loc["T05", "eligible"]
    others = before.index.difference(["M05", "T05"])
    pd.testing.assert_frame_equal(before.loc[others], after.loc[others])
    for fn in (S.l_minus_all, S.l_beta_ief):
        assert not {"M05", "T05"} & set(fn(D, p).index)
    # an ordinary large move is not a split, and the guard is two-sided
    assert S.one_basis(np.array([10.0, 13.9, 8.4])) and not S.one_basis(np.array([10.0, 14.1]))
    assert not S.one_basis(np.array([10.0, 5.9])) and S.one_basis(np.array([10.0]))


def test_ties_break_by_symbol():
    cs = pd.DataFrame({"group": ["muni"] * 9 + ["taxable_bond"] * 9, "g": [0.0] * 18, "eligible": True},
                      index=[f"M{i}" for i in range(9)] + [f"T{i}" for i in range(9)])
    t = S.terciles(cs.iloc[::-1])
    assert sorted(t.index[t["q"] == 1]) == ["M0", "M1", "M2", "T0", "T1", "T2"]


# ------------------------------------------------------------------ the fetch window

def test_fetch_only_when_the_season_needs_a_later_session():
    first = _sessions(D, F.PRE_SESSIONS + 1)[0]
    assert F.fetch_reason(None, dt.date(2026, 6, 1)) == "no price panel yet"
    assert F.fetch_reason(dt.date(2026, 5, 29), dt.date(2026, 6, 1)) is None
    assert F.must_reach(previous_trading_day(first)) is None
    assert F.must_reach(first) == first and F.must_reach(D) == D
    assert F.fetch_reason(previous_trading_day(D), D) is not None
    assert F.fetch_reason(D, D) is None
    assert F.must_reach(dt.date(2027, 1, 4)) == D
    assert F.fetch_reason(D, dt.date(2027, 1, 4)) is None
    assert F.fetch_reason(previous_trading_day(D), dt.date(2027, 1, 4)) is not None
    assert F.must_reach(next_trading_day(LAST)) is None


def test_added_rows_never_change_old_ones():
    old = pd.DataFrame({"date": pd.to_datetime(["2026-12-01"]), "symbol": ["A"], "shares": [1.0]})
    new = pd.DataFrame({"date": pd.to_datetime(["2026-12-01", "2026-12-02"]), "symbol": ["A", "A"], "shares": [9.0, 2.0]})
    out = F.add_rows(old, new)
    assert out["shares"].tolist() == [1.0, 2.0]


def test_a_short_or_shortened_history_is_named():
    days = pd.bdate_range("2023-10-02", periods=S.MIN_ROWS + 20)
    full = pd.DataFrame({"date": np.tile(days, 2), "symbol": ["A"] * len(days) + ["B"] * len(days)})
    assert F.short_history(full, None, ["A", "B"]) == []
    assert F.short_history(full, full, ["A", "B"]) == []
    cut = pd.concat([full[full["symbol"] == "A"], full[full["symbol"] == "B"].tail(6)])
    out = F.short_history(cut, full, ["A", "B", "C"])
    assert [o.split()[0] for o in out] == ["B", "C", "B"]
    assert "6 rows from" in out[0] and "0 rows (" in out[1] and "SHORTER THAN STORED" in out[2]
    # the window's start moving on between fetches is not a loss
    later = full[full["date"] > days[10]]
    assert F.short_history(later, full, ["A", "B"]) == []


def test_the_universe_file_reads_as_members():
    m = F.members(UNIVERSE)
    assert set(m["group"]) == set(S.GROUPS) and "IEF" not in set(m["symbol"]) and m["date"].nunique() == 1


# ------------------------------------------------------------------ the universe rules

@pytest.mark.parametrize("name, n, group", [
    ("Nuveen AMT-Free Quality Municipal Income Fund", 12, "muni"),
    ("DTF TAX-FREE INCOME 2028 TERM FUND INC", 12, "muni"),
    ("BLACKROCK MUNIYIELD QUALITY FUND, INC.", None, "muni"),
    ("BlackRock Taxable Municipal Bond Trust", 12, "taxable_bond"),
    ("First Trust Intermediate Duration Preferred & Income Fund", 12, "taxable_bond"),
    ("GABELLI MULTIMEDIA TRUST INC.", 12, "other"),
    ("Eaton Vance Tax-Advantaged Dividend Income Fund", 12, "other"),
    ("PIMCO Dynamic Income Fund", 12, "taxable_bond"),
    ("PIMCO Dynamic Income Fund", 4, "other"),
    ("PIMCO Dynamic Income Fund", None, "other"),
    ("Oxford Lane Capital Corp.", 12, "other"),
])
def test_classify(name, n, group):
    assert B.classify(name, n)[0] == group


def test_listed_funds_rules():
    index = [{"form": "N-CSR", "cik": 1}, {"form": "N-CSRS", "cik": 2}, {"form": "N-CSR", "cik": 3},
             {"form": "485BPOS", "cik": 3}, {"form": "N-CSR", "cik": 4}, {"form": "N-CSR", "cik": 5},
             {"form": "N-CSR", "cik": 6}]
    tickers = [[1, "Fund One", "AAA", "NYSE"], [2, "Fund Two", "BBB", "OTC"], [3, "ETF Trust", "CCC", "NYSE"],
               [4, "Fund Four", "DDD", "NYSE"], [5, "Fund Five", "EEE", "NYSE"], [5, "Fund Five", "EEEP", "NYSE"],
               [6, "Fund Six", "FFF", "NYSE"], [7, "A Company", "GGG", "NYSE"]]
    directory = {"AAA": ("Fund One Common Stock", "N"), "BBB": ("Fund Two", "N"), "CCC": ("ETF", "N"),
                 "DDD": ("Fund Four ETF", "Y"), "EEE": ("Fund Five Common Stock", "N"),
                 "EEEP": ("Fund Five 6.50% Series A Term Preferred Stock due 2029", "N"), "GGG": ("Co", "N")}
    assert [r["symbol"] for r in B.listed_funds(index, tickers, directory)] == ["AAA", "EEE"]
    directory["EEEP"] = ("Fund Five Common Shares", "N")
    with pytest.raises(RuntimeError, match="two common listings"):
        B.listed_funds(index, tickers, directory)


def test_index_rows_and_exdate_count():
    text = ("N-CSR           NUVEEN QUALITY MUNICIPAL INCOME FUND                           1083839     2026-10-02  edgar/data/1083839/0001.txt\n"
            "485BPOS         SOME TRUST                                                      99          2026-10-03  edgar/data/99/0002.txt\n"
            "10-K            A COMPANY                                                       5           2026-10-03  edgar/data/5/0003.txt\n")
    rows = B.index_rows(text)
    assert [(r["form"], r["cik"]) for r in rows] == [("N-CSR", 1083839), ("485BPOS", 99)]
    ev = [{"symbol": "A", "ex_date": dt.date(2026, m, 15)} for m in range(1, 13)] + \
         [{"symbol": "A", "ex_date": dt.date(2026, 12, 15)}, {"symbol": "A", "ex_date": dt.date(2025, 1, 15)}]
    assert B.count_exdates(ev, dt.date(2025, 12, 5), dt.date(2026, 12, 5)) == {"A": 11}


def test_the_committed_universe_follows_its_own_rules():
    rows = list(csv.DictReader(open(UNIVERSE)))
    assert len({r["symbol"] for r in rows}) == len(rows) and len({r["cik"] for r in rows}) == len(rows)
    for r in rows:
        n = int(float(r["n_dist"])) if r["n_dist"] else None
        assert B.classify(r["name"], n) == (r["group"], r["reason"]), r["symbol"]
        assert not B.NOT_COMMON.search(r["security_name"]), r["symbol"]


# ------------------------------------------------------------------ the book files

def test_the_book_files():
    books = {b.slug: b for b in book_mod.load_all(BOOKS)}
    order = [b.slug for b in book_mod.load_all(BOOKS)]
    a, h = books["bondcef_taxloss_season"], books["bondcef_taxloss_season_ief"]
    assert order.index(a.slug) < order.index(h.slug)            # the fetch runs before the hedge book decides
    assert a.refresh == (("python3", "-B", "-m", "shadow.fetch.bondcef_px"),) and h.refresh == ()
    assert (a.public, h.public, a.compare_to, h.compare_to) == (False, False, None, a.slug)
    for b in (a, h):
        assert {p.name: (p.path, p.required_asof) for p in b.panels} == {
            "px": (F.PX, False), "shares": (F.SHARES, False), "groups": (F.GROUPS, False)}
        assert b.notional_usd == 1_000_000 and b.fill == "next_close" and callable(b.signal_fn())


def test_price_history_does_not_depend_on_the_batch_size_and_asks_for_each_symbol_once(monkeypatch):
    syms, asked = [f"F{i:02d}" for i in range(23)] + ["IEF"], []
    days = pd.DatetimeIndex(["2026-12-22", "2026-12-23"])

    def fetch(symbols, hist, last, *, adjusted):
        assert (hist, last, adjusted) == (F.HIST_DAYS, dt.date(2026, 12, 23), True)
        asked.append(list(symbols))
        return pd.DataFrame([{"date": d, "symbol": s, "close": 10.0 + i, "volume": 1e5, "adj_close": 9.0 + i}
                             for s in symbols for i, d in enumerate(days)])

    monkeypatch.setattr(F.yf_px, "fetch", fetch)
    out = {}
    for batch in (10, 1000):
        asked.clear()
        monkeypatch.setattr(F, "BATCH", batch)
        out[batch] = F.price_history(syms, dt.date(2026, 12, 23))
        assert sum(asked, []) == syms and max(map(len, asked)) <= batch and len(asked) == (3 if batch == 10 else 1)
    pd.testing.assert_frame_equal(out[10], out[1000])
    assert out[10][["date", "symbol"]].equals(out[10][["date", "symbol"]].sort_values(["date", "symbol"]))


# ------------------------------------------------------------------ a bad night at the fetch (review, 2026-12-24)

class _Yahoo:
    """Stands in for Yahoo: `prices` and `shares` answer the whole ask, `again` the second request."""

    def __init__(self, monkeypatch, state, session=D):
        p = _panels(end=D)
        self.full, self.session, self.asked = p["px"], session, []
        self.counts = p["shares"][["symbol", "shares"]].assign(shares_asof=pd.Timestamp(2026, 11, 2))
        self.no_shares, self.late, self.prices_fail = set(), set(), False
        monkeypatch.setenv("SHADOW_STATE_DIR", str(state))
        monkeypatch.setattr(F, "members", lambda: p["groups"].copy())
        monkeypatch.setattr(F, "last_session", lambda: self.session)
        monkeypatch.setattr(F.common, "last_closed_date", lambda *a: self.session)
        monkeypatch.setattr(F, "price_history", self.prices)
        monkeypatch.setattr(F, "share_counts", self.shares)
        monkeypatch.setattr(F.yf_px, "fetch", self.again)
        self.panels_dir = state / "panels"

    def prices(self, symbols, last):
        if self.prices_fail:
            raise RuntimeError("Yahoo returned no rows at all")
        on_d = pd.to_datetime(self.full["date"]).dt.date == D
        return self.full[~(on_d & self.full["symbol"].isin(self.late))].copy()

    def again(self, symbols, hist, last, *, adjusted):
        raise RuntimeError("Yahoo returned no rows at all")

    def shares(self, symbols, since, until):
        self.asked.append(sorted(symbols))
        return self.counts[self.counts["symbol"].isin(set(symbols) - self.no_shares)].copy()

    def decided(self):
        got = {k: pd.read_parquet(self.panels_dir / f) for k, f in (("px", F.PX), ("shares", F.SHARES), ("groups", F.GROUPS))}
        return set(S.l_minus_all(D, got).index)


@pytest.fixture
def yahoo(monkeypatch, tmp_path):
    (tmp_path / "state" / "panels").mkdir(parents=True)
    return _Yahoo(monkeypatch, tmp_path / "state")


def test_a_share_count_missed_on_the_night_is_asked_for_again_and_only_that_one(yahoo, capsys):
    yahoo.no_shares = {"M05"}
    assert F.main([]) == 0 and "none for ['M05']" in capsys.readouterr().out
    with pytest.raises(engine.Unmeasured, match="M05"):
        yahoo.decided()
    yahoo.no_shares = set()
    assert F.main([]) == 0
    assert yahoo.asked[1] == ["M05"] and "M05" in yahoo.decided()
    assert F.main([]) == 0 and len(yahoo.asked) == 2              # nothing is missing: nothing is asked


def test_prices_that_fail_do_not_lose_the_share_counts_and_a_later_run_decides(yahoo):
    yahoo.prices_fail = True
    for _ in range(2):
        with pytest.raises(RuntimeError, match="no rows at all"):
            F.main([])
    sh = pd.read_parquet(yahoo.panels_dir / F.SHARES)
    assert set(pd.to_datetime(sh["date"]).dt.date) == {D} and not (yahoo.panels_dir / F.PX).exists()
    yahoo.prices_fail = False
    assert F.main([]) == 0 and "M05" in yahoo.decided()


def test_a_fund_yahoo_has_nothing_for_is_named_and_the_rest_decide(yahoo, capsys):
    yahoo.full = yahoo.full[yahoo.full["symbol"] != "M05"]
    assert F.main([]) == 0
    out = capsys.readouterr().out
    assert f"no {D} bar for ['M05', 'T01']" in out                # T01 has no row on D by construction
    got = yahoo.decided()
    assert "M05" not in got and "M06" in got


@pytest.mark.parametrize("late", [{"IEF"}, {f"M{i:02d}" for i in range(2, 8)}])
def test_too_many_late_bars_or_a_late_hedge_leave_the_old_panel_and_the_next_run_repairs_it(yahoo, late):
    old = yahoo.full[pd.to_datetime(yahoo.full["date"]).dt.date < D]
    old.to_parquet(yahoo.panels_dir / F.PX)
    yahoo.late = late
    with pytest.raises(RuntimeError, match="not written and the next run asks again"):
        F.main([])
    assert pd.read_parquet(yahoo.panels_dir / F.PX)["date"].max() == old["date"].max()
    with pytest.raises(engine.Unmeasured, match="not on the decision date"):
        yahoo.decided()
    yahoo.late = set()
    assert F.main([]) == 0 and "M05" in yahoo.decided()


def test_a_split_that_is_not_re_based_is_named(yahoo, capsys):
    f = yahoo.full
    f.loc[(f["symbol"] == "M05") & (f["date"] < pd.Timestamp(2026, 1, 2)), "close"] /= 10.0
    assert F.main([]) == 0 and "not eligible: ['M05']" in capsys.readouterr().out
    assert "M05" not in yahoo.decided()


def test_a_share_point_dated_after_the_session_is_not_used(monkeypatch):
    import sys
    import types
    idx = pd.DatetimeIndex(["2026-11-02", "2026-12-24", "2026-12-28"], tz="America/New_York")
    mod = types.ModuleType("yfinance")
    mod.Ticker = lambda s: types.SimpleNamespace(get_shares_full=lambda start: pd.Series([10.0, 20.0, 30.0], index=idx))
    monkeypatch.setitem(sys.modules, "yfinance", mod)
    got = F.share_counts(["AAA"], dt.date(2026, 1, 1), D)
    assert got["shares"].tolist() == [20.0] and got["shares_asof"].tolist() == [pd.Timestamp(D)]
