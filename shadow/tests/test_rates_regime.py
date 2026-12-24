"""The core rates hedge (v1) and its FRED fetcher: thresholds, window, no lookahead, staleness, the panel. Synthetic data."""
# Synthetic data tests the code, never a market claim. Each series is built from the x sequence it should
# produce (v[i] = v[i - 126] + x[i], in whole numbers, so every difference is exact), which puts the
# thresholds where a hand calculation says they are.
import dataclasses
import datetime as dt
import functools
import json

import pandas as pd
import pytest

from ops.schedule.nyse_calendar import next_trading_day, previous_trading_day
from shadow import book as book_mod
from shadow import engine
from shadow.fetch import fred
from shadow.signals import rates_regime as rr

D = dt.date
A = D(2026, 11, 20)                       # a Friday session; the next is Mon 2026-11-23
BOOK = engine.REPO / "shadow" / "books" / "core_rates_hedge.json"
PRE = 300                                 # observations before the reference window, all with x = PRE_X
PRE_X = 5000.0
# The reference: 0..1259 with 415 -> 416 and 843 -> 844, so numpy's linear percentiles land on
# equal neighbours and are exact: rank 0.33 * 1259 = 415.47 sits between two 416s, and
# 0.67 * 1259 = 843.53 between two 844s. The smallest value is last and the largest first, so a
# window shifted by one observation either way changes a threshold or the window's dates.
REF = [1259] + [k for k in range(1, 1259) if k not in (415, 843)] + [416, 844, 0]
assert sorted(REF) == sorted([416 if k == 415 else 844 if k == 843 else k for k in range(1260)])
LOWER, UPPER = 416.0, 844.0


@functools.lru_cache(maxsize=None)
def _sessions_to(end: dt.date, n: int) -> tuple:
    out = [end]
    while len(out) < n:
        out.append(previous_trading_day(out[-1]))
    return tuple(out[::-1])


def _panel(x_now, *, asof=A, lag=1, ref=REF, n_pre=PRE):
    """Observations on sessions ending `lag` sessions before asof, each first seen the session after
    its date (so the latest is seen on asof when lag = 1). x: n_pre of PRE_X, the reference, x_now."""
    x = [PRE_X] * n_pre + list(ref) + [x_now]
    v = [0.0] * rr.CHANGE_OBS
    for xi in x:
        v.append(v[-rr.CHANGE_OBS] + xi)
    last = asof
    for _ in range(lag):
        last = previous_trading_day(last)
    dates = _sessions_to(last, len(v))
    return pd.DataFrame({"date": pd.to_datetime(list(dates)), "value": v,
                         "first_seen": pd.to_datetime([next_trading_day(d) for d in dates])})


# ------------------------------------------------------------------ the rule

@pytest.mark.parametrize("x_now, label", [
    (845.0, rr.RISING), (844.0, rr.FLAT), (600.0, rr.FLAT), (416.0, rr.FLAT), (415.0, rr.FALLING)])
def test_labels_at_the_thresholds_are_strict_on_both_sides(x_now, label):
    r = rr.regime(A, _panel(x_now))
    assert (r["lower"], r["upper"]) == (LOWER, UPPER)
    assert r["x"] == x_now and r["label"] == label
    w = rr.signal(A, {rr.PANEL: _panel(x_now)})
    assert w.to_dict() == ({"IEF": -1.0} if label == rr.RISING else {})


def test_percentiles_interpolate_linearly_between_unequal_neighbours():
    plain = list(range(1259, -1, -1))             # 0..1259: ranks 415.47 and 843.53 fall between distinct values
    r = rr.regime(A, _panel(843.6, ref=plain))
    assert r["lower"] == pytest.approx(415.47) and r["upper"] == pytest.approx(843.53)
    assert r["label"] == rr.RISING
    assert rr.regime(A, _panel(843.5, ref=plain))["label"] == rr.FLAT
    assert rr.regime(A, _panel(415.4, ref=plain))["label"] == rr.FALLING


def test_the_reference_is_the_1260_observations_before_the_latest_and_x_is_over_126():
    p = _panel(845.0)
    dates = [d.date().isoformat() for d in p["date"]]
    r = rr.regime(A, p)
    assert r["latest_date"] == dates[-1] == previous_trading_day(A).isoformat()
    assert r["base_date"] == dates[-1 - 126]
    assert (r["ref_from"], r["ref_to"]) == (dates[-1 - 1260], dates[-2])
    assert r["latest_first_seen"] == A.isoformat() and r["age_sessions"] == 1


def test_a_history_too_short_for_the_rule_is_unmeasured():
    p = _panel(845.0, n_pre=0).iloc[1:]           # one observation short of 126 + 1260 + 1
    with pytest.raises(engine.Unmeasured, match="needs 1387"):
        rr.regime(A, p)


# ------------------------------------------------------------------ no lookahead

def test_the_signal_refuses_a_row_first_seen_after_asof():
    p = _panel(600.0)
    late = pd.DataFrame({"date": [pd.Timestamp(A)], "value": [1e6], "first_seen": [pd.Timestamp(next_trading_day(A))]})
    with pytest.raises(rr.LookaheadError, match="first seen after"):
        rr.signal(A, {rr.PANEL: pd.concat([p, late], ignore_index=True)})


def test_the_signal_refuses_a_row_dated_after_the_session_it_was_seen():
    p = _panel(600.0)
    p.loc[p.index[-1], "first_seen"] = p.loc[p.index[-1], "date"] - pd.Timedelta(days=1)
    with pytest.raises(rr.LookaheadError, match="dated after"):
        rr.signal(A, {rr.PANEL: p})


def test_a_revised_value_counts_only_from_the_session_it_was_first_seen():
    P = previous_trading_day(A)
    p = _panel(600.0, lag=2)                      # FLAT as first published; the latest was first seen on P
    last = p.iloc[-1]
    rev = pd.DataFrame({"date": [last["date"]], "value": [last["value"] + 1e5], "first_seen": [pd.Timestamp(A)]})
    both = pd.concat([rev, p], ignore_index=True)  # the revision first in the file: order must not matter
    assert rr.regime(A, both)["label"] == rr.RISING                # seen on A: A uses the revised value
    assert rr.regime(A, p)["label"] == rr.FLAT
    cut = both[both["first_seen"] <= pd.Timestamp(P)]              # the engine's cut for as-of P
    assert rr.regime(P, cut)["label"] == rr.FLAT


def _book(tmp_path, *, date_col="first_seen"):
    raw = json.loads(BOOK.read_text())
    raw["panels"]["dgs2"]["date_col"] = date_col
    f = tmp_path / "core_rates_hedge.json"
    f.write_text(json.dumps(raw))
    return dataclasses.replace(book_mod.load(f), started=A - dt.timedelta(days=30))


def _state(tmp_path, panel):
    st = tmp_path / "state"
    (st / "panels").mkdir(parents=True)
    panel.to_parquet(st / "panels" / fred.panel_name("DGS2"), index=False)
    return st


def _decided(st, asof):
    return json.loads((st / "core_rates_hedge" / "decisions" / f"{asof}.json").read_text())["weights"]


def _when(d):
    return dt.datetime.combine(d, dt.time(18, 50), tzinfo=engine.NY)


def test_through_the_engine_a_value_first_seen_after_asof_waits_for_the_next_decision(tmp_path):
    p = _panel(600.0)                             # FLAT on what was known at A
    spike = pd.DataFrame({"date": [pd.Timestamp(A)], "value": [1e6], "first_seen": [pd.Timestamp(next_trading_day(A))]})
    st = _state(tmp_path, pd.concat([p, spike], ignore_index=True))
    b = _book(tmp_path)
    assert engine.decide(b, st, A, now=_when(A))["status"] == "DECIDED"
    assert _decided(st, A) == {}                  # the spike, dated A but seen on A+1, is not seen at A
    B = next_trading_day(A)
    assert engine.decide(b, st, B, now=_when(B))["status"] == "DECIDED"
    assert _decided(st, B) == {"IEF": -1.0}       # and is used from the session it was seen


def test_a_book_that_cut_the_panel_on_date_would_be_stopped_by_the_signal(tmp_path):
    p = _panel(600.0)
    spike = pd.DataFrame({"date": [pd.Timestamp(A)], "value": [1e6], "first_seen": [pd.Timestamp(next_trading_day(A))]})
    st = _state(tmp_path, pd.concat([p, spike], ignore_index=True))
    with pytest.raises(rr.LookaheadError):
        engine.decide(_book(tmp_path, date_col="date"), st, A, now=_when(A))
    assert not (st / "core_rates_hedge" / "decisions" / f"{A}.json").exists()


# ------------------------------------------------------------------ staleness

def test_an_observation_more_than_five_sessions_old_is_unmeasured_and_five_is_not():
    assert rr.regime(A, _panel(845.0, lag=5))["age_sessions"] == 5
    with pytest.raises(engine.Unmeasured, match="stale.*6 sessions"):
        rr.regime(A, _panel(845.0, lag=6))


def test_through_the_engine_a_stale_panel_records_unmeasured_and_decides_nothing(tmp_path):
    st = _state(tmp_path, _panel(845.0, lag=6))
    res = engine.decide(_book(tmp_path), st, A, now=_when(A))
    assert res["status"] == "UNMEASURED" and "stale" in res["reason"]
    assert not (st / "core_rates_hedge" / "decisions" / f"{A}.json").exists()
    assert "stale" in (st / "core_rates_hedge" / "unmeasured.csv").read_text()


# ------------------------------------------------------------------ the book and its P&L sign

def test_the_book_file_names_this_signal_and_the_fetcher():
    b = book_mod.load(BOOK)
    assert b.signal_fn() is rr.signal and b.fill == "next_close" and b.notional_usd == 1_000_000
    assert {p.name: (p.path, p.date_col, p.required_asof) for p in b.panels} == {
        "dgs2": (fred.panel_name("DGS2"), "first_seen", False)}
    assert b.refresh == (("python3", "-B", "-m", "shadow.fetch.fred", "DGS2"),)
    assert (b.started, b.enabled, b.public, b.decides, b.compare_to) == (D(2026, 12, 2), True, False, "any", None)


def test_a_rising_decision_is_scored_as_a_short_ief_overlay(tmp_path):
    st = _state(tmp_path, _panel(845.0))
    b = _book(tmp_path)
    engine.decide(b, st, A, now=_when(A))
    F = next_trading_day(A)                        # fills at F's close, earns F -> G
    G = next_trading_day(F)
    marks = pd.DataFrame({"date": pd.to_datetime([A, F, G]), "symbol": "IEF", "close": [100.0, 100.0, 101.0],
                          "dividend": 0.0})
    rows = {r["date"]: r for r in engine.mark(b, st, marks)}
    assert rows[G.isoformat()]["status"] == "SCORED"
    assert rows[G.isoformat()]["pnl_price_usd"] == pytest.approx(-10_000.0)
    assert rows[G.isoformat()]["label"] == "SIMULATED"


# ------------------------------------------------------------------ the fetcher (no network)

CSV = ("observation_date,DGS2\n"            # synthetic values in FRED's layout
       "2026-03-02,1.00\n2026-03-03,1.10\n2026-03-04,.\n2026-03-05,1.20\n2026-03-06,\n2026-03-09,1.30\n")


def test_the_parser_drops_missing_markers_and_fills_nothing():
    p = fred.parse("DGS2", CSV)
    assert [d.date() for d in p["date"]] == [D(2026, 3, 2), D(2026, 3, 3), D(2026, 3, 5), D(2026, 3, 9)]
    assert p["value"].tolist() == [1.0, 1.1, 1.2, 1.3]
    assert fred.parse("DGS2", CSV.replace("observation_date", "DATE"))["value"].tolist() == [1.0, 1.1, 1.2, 1.3]


@pytest.mark.parametrize("text, match", [
    (CSV.replace("observation_date,DGS2", "date,value"), "unexpected header"),
    (CSV.replace("1.20", "n/a"), "non-numeric"),
    (CSV + "2026-03-09,1.40\n", "duplicated"),
    ("observation_date,DGS2\n2026-03-04,.\n", "no numeric rows"),
])
def test_the_parser_refuses_what_it_cannot_read(text, match):
    with pytest.raises(fred.FetchError, match=match):
        fred.parse("DGS2", text)


def test_first_seen_is_stable_across_reruns_and_a_revision_is_a_new_row():
    obs = fred.parse("DGS2", CSV)
    s1, s2, s3 = D(2026, 3, 9), D(2026, 3, 10), D(2026, 3, 11)
    a = fred.merge(None, obs, s1)
    assert list(a.columns) == fred.COLS and (a["first_seen"] == pd.Timestamp(s1)).all() and len(a) == 4
    b = fred.merge(a, obs, s2)                                     # the same text, a later run
    pd.testing.assert_frame_equal(b, a)
    more = fred.parse("DGS2", CSV + "2026-03-10,1.40\n")
    c = fred.merge(b, more, s2)
    assert len(c) == 5 and c.iloc[-1]["first_seen"] == pd.Timestamp(s2)
    pd.testing.assert_frame_equal(c.iloc[:4], a)                   # old rows untouched
    revised = fred.parse("DGS2", (CSV + "2026-03-10,1.40\n").replace("1.10", "1.15"))
    e = fred.merge(c, revised, s3)
    old = e[e["date"] == pd.Timestamp(D(2026, 3, 3))].sort_values("first_seen")
    assert old["value"].tolist() == [1.1, 1.15] and old["first_seen"].tolist() == [pd.Timestamp(s1), pd.Timestamp(s3)]
    assert len(e) == 6


def test_an_observation_dated_after_the_stamp_is_held_back_until_a_run_reaches_it():
    obs = fred.parse("DGS2", CSV)
    a = fred.merge(None, obs, D(2026, 3, 5))
    assert a["date"].max() == pd.Timestamp(D(2026, 3, 5)) and len(a) == 3
    b = fred.merge(a, obs, D(2026, 3, 9))
    assert len(b) == 4 and b.iloc[-1]["first_seen"] == pd.Timestamp(D(2026, 3, 9))


def test_a_date_the_source_no_longer_lists_and_a_stamp_that_goes_back_both_refuse():
    obs = fred.parse("DGS2", CSV)
    a = fred.merge(None, obs, D(2026, 3, 9))
    with pytest.raises(fred.FetchError, match="no longer lists 1 date"):
        fred.merge(a, obs.iloc[1:], D(2026, 3, 10))
    with pytest.raises(fred.FetchError, match="earlier than a stored first_seen"):
        fred.merge(a, obs, D(2026, 3, 6))


def test_a_value_changed_within_the_session_that_first_saw_it_waits_for_the_next_session():
    obs = fred.parse("DGS2", CSV)
    a = fred.merge(None, obs, D(2026, 3, 9))
    revised = fred.parse("DGS2", CSV.replace("1.30", "1.35"))
    with pytest.raises(fred.FetchError, match="already first seen in session 2026-03-09"):
        fred.merge(a, revised, D(2026, 3, 9))                      # the 20:50 run, same session as 18:50's
    b = fred.merge(a, revised, D(2026, 3, 10))
    assert len(b) == 5 and b.iloc[-1]["value"] == 1.35 and b.iloc[-1]["first_seen"] == pd.Timestamp(D(2026, 3, 10))
    assert fred.merge(a, obs, D(2026, 3, 9)).equals(a)              # an unchanged re-run the same evening is fine


@pytest.mark.parametrize("ny, session", [
    ((2026, 12, 2, 13, 24), D(2026, 12, 1)),      # before 16:30: the previous session
    ((2026, 12, 2, 16, 30), D(2026, 12, 2)),      # from 16:30: today's
    ((2026, 12, 5, 10, 0), D(2026, 12, 4)),       # a Saturday: Friday
    ((2026, 11, 26, 18, 50), D(2026, 11, 25)),    # Thanksgiving: the Wednesday
    ((2026, 11, 27, 18, 50), D(2026, 11, 27)),    # the early-close Friday after it, evening
])
def test_the_stamp_is_the_session_a_decision_at_that_moment_would_carry(ny, session):
    assert fred.seen_session(dt.datetime(*ny, tzinfo=engine.NY)) == session
    with pytest.raises(ValueError):
        fred.seen_session(dt.datetime(*ny))


def test_main_writes_the_panel_the_engine_reads_and_a_failed_fetch_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("SHADOW_STATE_DIR", str(tmp_path))
    monkeypatch.setattr(fred, "download", lambda sid: CSV)
    assert fred.main(["DGS2"], now=dt.datetime(2026, 3, 9, 18, 50, tzinfo=engine.NY)) == 0
    path = tmp_path / "panels" / "fred_DGS2.parquet"
    first = pd.read_parquet(path)
    assert fred.main(["DGS2"], now=dt.datetime(2026, 3, 10, 18, 50, tzinfo=engine.NY)) == 0
    pd.testing.assert_frame_equal(pd.read_parquet(path), first)
    frames, _ = engine.load_panels(book_mod.load(BOOK), tmp_path, D(2026, 3, 9))
    assert len(frames[rr.PANEL]) == 4
    frames, _ = engine.load_panels(book_mod.load(BOOK), tmp_path, D(2026, 3, 6))
    assert frames[rr.PANEL].empty                                  # all first seen on 2026-03-09

    def boom(sid):
        raise fred.FetchError("no route")
    monkeypatch.setattr(fred, "download", boom)
    with pytest.raises(fred.FetchError, match="no route"):
        fred.main(["DGS2"], now=dt.datetime(2026, 3, 11, 18, 50, tzinfo=engine.NY))
    pd.testing.assert_frame_equal(pd.read_parquet(path), first)


def test_the_fetcher_refuses_a_baml_series_and_a_bad_id_before_any_request():
    with pytest.raises(fred.FetchError, match="BAML"):
        fred.download("BAMLH0A0HYM2")
    with pytest.raises(fred.FetchError, match="upper-case"):
        fred.panel_name("dgs2/../x")
