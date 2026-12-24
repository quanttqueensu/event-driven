"""The C4 feed reader refuses a malformed file by name, and the Yahoo reader's default output is unchanged."""
import datetime as dt
import json
import sys
import types

import numpy as np
import pandas as pd
import pytest

from shadow.fetch import c4_plans, c4_px, yf_px


def _feed(d, session="2026-12-01", asof="2026-11-30", **over):
    rec = {"book": "c4", "spec_id": "x", "session_date": session, "asof": asof, "plan_sha": "abc",
           "equity": 100_000.0, "plan_json_sha256": "0" * 64,
           "targets": {"AAA": {"shares": 100, "close": 20.5}, "BBB": {"shares": -40, "close": None},
                       "CCC": {"shares": 0, "close": 9.0}}}
    rec.update(over)
    (d / f"{session}.json").write_text(json.dumps(rec))
    return rec


def test_a_feed_file_becomes_one_row_per_symbol(tmp_path):
    _feed(tmp_path)
    _feed(tmp_path, session="2026-12-02", asof="2026-12-01", plan_sha="def")
    df = c4_plans.read_feed(tmp_path)
    assert list(df.columns) == c4_plans.COLUMNS and len(df) == 6
    one = df[df["asof"] == pd.Timestamp("2026-11-30")].set_index("symbol")
    assert one.at["AAA", "shares"] == 100 and one.at["AAA", "close"] == 20.5
    assert np.isnan(one.at["BBB", "close"])                 # null in the plan: missing, never a price
    assert set(df["plan_sha"]) == {"abc", "def"}


@pytest.mark.parametrize("over, match", [
    ({"book": "cef"}, "not c4"),
    ({"equity": 0}, "equity"),
    ({"equity": True}, "equity"),
    ({"plan_sha": ""}, "plan_sha"),
    ({"targets": {}}, "targets"),
    ({"targets": {"AAA": {"shares": 1.5, "close": 2.0}}}, "whole number"),
    ({"targets": {"AAA": {"shares": 1}}}, "no close key"),
    ({"targets": {"AAA": {"shares": 1, "close": -1.0}}}, "positive"),
    ({"targets": {"aaa": {"shares": 1, "close": 1.0}}}, "ticker"),
    ({"asof": "2026-12-01"}, "asof is not earlier"),
])
def test_a_malformed_feed_file_is_refused_by_name(tmp_path, over, match):
    _feed(tmp_path, **over)
    with pytest.raises(c4_plans.FeedError, match=match):
        c4_plans.read_feed(tmp_path)


def test_a_file_named_for_another_session_or_two_plans_for_one_asof_refuse(tmp_path):
    rec = _feed(tmp_path)
    (tmp_path / "2026-12-03.json").write_text(json.dumps(rec))
    with pytest.raises(c4_plans.FeedError, match="file name"):
        c4_plans.read_feed(tmp_path)
    (tmp_path / "2026-12-03.json").unlink()
    _feed(tmp_path, session="2026-12-02")                   # same as-of, another session
    with pytest.raises(c4_plans.FeedError, match="both carry as-of"):
        c4_plans.read_feed(tmp_path)


def test_the_symbol_pattern_is_the_exporters():
    """The same literal is pinned on main against scripts/ops/c4_shadow_feed.py's _SYMBOL."""
    assert c4_plans._SYMBOL.pattern == r"[A-Z]{1,5}(?:[./][A-Z])?"


def test_no_feed_directory_refuses(tmp_path):
    with pytest.raises(c4_plans.FeedError, match="not a directory"):
        c4_plans.read_feed(tmp_path / "absent")


def test_the_price_fetch_asks_for_every_held_fund_and_spy(tmp_path):
    _feed(tmp_path)
    assert c4_px.symbols_needed(c4_plans.read_feed(tmp_path)) == ["AAA", "BBB", "SPY"]


def _fake_yfinance(monkeypatch, *, adj=True):
    idx = pd.DatetimeIndex(["2026-11-27", "2026-11-30"], name="Date")
    fields = ["Close", "High", "Volume"] + (["Adj Close"] if adj else [])
    cols = pd.MultiIndex.from_product([fields, ["AAA", "SPY"]], names=["Price", "Ticker"])
    raw = pd.DataFrame(np.arange(len(idx) * len(cols), dtype=float).reshape(len(idx), -1) + 1.0,
                       index=idx, columns=cols)
    mod = types.ModuleType("yfinance")
    mod.download = lambda *a, **k: raw
    monkeypatch.setitem(sys.modules, "yfinance", mod)


def test_the_yahoo_reader_adds_the_adjusted_close_only_when_asked(monkeypatch):
    _fake_yfinance(monkeypatch)
    plain = yf_px.fetch(["AAA", "SPY"], 10, dt.date(2026, 11, 30))
    assert list(plain.columns) == ["date", "symbol", "close", "volume"]
    adj = yf_px.fetch(["AAA", "SPY"], 10, dt.date(2026, 11, 30), adjusted=True)
    assert list(adj.columns) == ["date", "symbol", "close", "volume", "adj_close"]
    pd.testing.assert_frame_equal(adj.drop(columns="adj_close"), plain)
    assert (adj["adj_close"] != adj["close"]).all()


def test_no_adjusted_close_from_yahoo_raises(monkeypatch):
    _fake_yfinance(monkeypatch, adj=False)
    with pytest.raises(RuntimeError, match="Adj Close"):
        yf_px.fetch(["AAA", "SPY"], 10, dt.date(2026, 11, 30), adjusted=True)
