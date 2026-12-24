"""shadow/ibkr_feed.py on fixture feed directories: no network, no broker, no quantt import.

The fixtures are written here in the producer's shape (main's quantt/twin/feed.py): BARS_COLUMNS is pinned
to the same literal on both sides, so a change on one side fails a test until the other follows. Every
price below is made up for the test; none is a market figure."""
from __future__ import annotations

import ast
import datetime as dt
import hashlib
import io
import json
import stat
from pathlib import Path

import pandas as pd
import pytest

from shadow import engine
from shadow import ibkr_feed as K
from shadow.book import Book, Panel

REPO = Path(__file__).resolve().parents[2]
LABEL = ("IBKR paper-account market data, read through a read-only client. Bars are IBKR's daily TRADES "
         "bars, not the official closing-auction print; quotes are labelled by the tick type that carried "
         "them. Data for research and shadow books, never evidence toward any live statistic.")
HEADER = ",".join(K.BARS_COLUMNS)


def row(sym, d, c=10.0, **over):
    r = {"symbol": sym, "date": d, "open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1000.0,
         "wap": c, "bar_count": 7, "source": "ibkr", "data_type": "historical", "what_to_show": "TRADES",
         "use_rth": 1, "bar_size": "1 day", "fetched_utc": "2026-11-25T21:20:05+00:00"}
    r.update(over)
    return ",".join(str(r[k]) for k in K.BARS_COLUMNS)


def write_run(feed: Path, session: str, run: str, lines: list | None, *, through=None, unmeasured=(), tamper=None,
              name=None, stopped=None, header=HEADER):
    d = feed / session
    d.mkdir(parents=True, exist_ok=True)
    files = {"bars": None, "quotes": None}
    if lines is not None:
        data = ("\n".join([header] + lines) + "\n").encode()
        bname = name or f"bars-{run}.csv"
        if "/" not in bname:
            (d / bname).write_bytes(data if tamper is None else tamper(data))
        files["bars"] = {"name": bname, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                         "rows": len(lines), "symbols": len({ln.split(",")[0] for ln in lines})}
    man = {"version": 1, "label": LABEL, "session": session, "run": run, "complete_through": through or session,
           "files": files, "unmeasured": list(unmeasured), "stopped": stopped}
    (d / f"manifest-{run}.json").write_text(json.dumps(man))
    return d


@pytest.fixture
def feed(tmp_path):
    f = tmp_path / "srv" / "quantt-ibkr-feed"
    (f / "requests").mkdir(parents=True)
    return f


def test_the_columns_are_the_producers():
    assert K.BARS_COLUMNS == ("symbol", "date", "open", "high", "low", "close", "volume", "wap", "bar_count",
                              "source", "data_type", "what_to_show", "use_rth", "bar_size", "fetched_utc")
    assert K.SYMBOL_RE.pattern == r"^[A-Z]{1,5}(?:\.[A-Z])?$"


def test_it_reads_the_newest_run_with_its_labels(feed):
    write_run(feed, "2026-11-24", "20261124T212000Z", [row("PDI", "2026-11-24", 18.0)])
    write_run(feed, "2026-11-25", "20261125T212000Z", [row("PDI", "2026-11-24", 18.0), row("PDI", "2026-11-25", 18.2),
                                                        row("SPY", "2026-11-25", 600.0)])
    df, man, notes = K.read_bars(feed)
    assert man["run"] == "20261125T212000Z" and notes == []
    assert list(df.columns) == K.PANEL_COLUMNS and len(df) == 3
    assert set(df["source"]) == {"ibkr"} and set(df["data_type"]) == {"historical"}
    assert set(df["feed_run"]) == {"20261125T212000Z"}


def test_a_run_with_no_bars_is_skipped_and_said(feed):
    write_run(feed, "2026-11-25", "20261125T212000Z", [row("PDI", "2026-11-25")])
    write_run(feed, "2026-11-25", "20261126T012000Z", None, stopped="gateway: NotConnected")
    df, man, notes = K.read_bars(feed)
    assert man["run"] == "20261125T212000Z" and len(notes) == 1 and "NotConnected" in notes[0]


@pytest.mark.parametrize("how,match", [
    (lambda data: data + b"PTY,2026-11-25,1,1,1,1,1,1,1,ibkr,historical,TRADES,1,1 day,x\n", "sha256"),
    (lambda data: data.replace(b"18.0", b"18.5", 1), "sha256"),
])
def test_a_file_that_is_not_the_one_the_manifest_names_is_refused(feed, how, match):
    write_run(feed, "2026-11-25", "20261125T212000Z", [row("PDI", "2026-11-25", 18.0)], tamper=how)
    with pytest.raises(K.FeedError, match=match):
        K.read_bars(feed)


@pytest.mark.parametrize("name", ["../bars-20261125T212000Z.csv", "/etc/passwd", "bars.csv", "quotes-20261125T212000Z.csv"])
def test_a_manifest_naming_another_path_is_refused(feed, name):
    write_run(feed, "2026-11-25", "20261125T212000Z", [row("PDI", "2026-11-25")], name=name)
    with pytest.raises(K.FeedError, match="not named as the producer names it"):
        K.read_bars(feed)


@pytest.mark.parametrize("line,match", [
    (row("pdi", "2026-11-25"), "not a ticker"),
    (row("PDI", "2026-11-26"), "after complete_through"),
    (row("PDI", "2026-11-25", source="yahoo"), "source"),
    (row("PDI", "2026-11-25", data_type="live"), "data_type"),
    (row("PDI", "2026-11-25", use_rth=0), "use_rth"),
    (row("PDI", "2026-11-25", close=0.0, low=0.0), "not a bar"),
    (row("PDI", "2026-11-25", high=1.0), "not a bar"),
    (row("PDI", "2026-11-25", close="nan"), "not finite"),
    (row("PDI", "25/11/2026"), "not ISO"),
])
def test_a_bad_row_refuses_the_whole_file_naming_its_line(feed, line, match):
    write_run(feed, "2026-11-25", "20261125T212000Z", [row("SPY", "2026-11-25"), line])
    with pytest.raises(K.FeedError, match=match) as e:
        K.read_bars(feed)
    assert "line 3" in str(e.value)


def test_a_duplicate_bar_and_a_wrong_header_are_refused(feed):
    write_run(feed, "2026-11-25", "20261125T212000Z", [row("PDI", "2026-11-25"), row("PDI", "2026-11-25")])
    with pytest.raises(K.FeedError, match="twice"):
        K.read_bars(feed)
    write_run(feed, "2026-11-26", "20261126T212000Z", [row("PDI", "2026-11-25")], header=HEADER.replace("close", "last"))
    with pytest.raises(K.FeedError, match="header"):
        K.read_bars(feed)


def test_no_feed_or_no_manifest_is_a_refusal_not_an_empty_panel(tmp_path, feed):
    with pytest.raises(K.FeedError, match="not a directory"):
        K.read_bars(tmp_path / "nowhere")
    with pytest.raises(K.FeedError, match="no manifest with bars"):
        K.read_bars(feed)


def test_the_panel_command_writes_a_panel_the_engine_reads_and_names_what_is_missing(tmp_path, feed, monkeypatch):
    state = tmp_path / "shadow_state"
    state.mkdir()
    monkeypatch.setenv("SHADOW_STATE_DIR", str(state))
    write_run(feed, "2026-11-25", "20261125T212000Z",
              [row("PDI", "2026-11-24", 18.0), row("PDI", "2026-11-25", 18.2), row("SPY", "2026-11-25", 600.0)],
              unmeasured=[{"symbol": "PTY", "what": "bars", "reason": "IBKR returned no bars", "codes": [162]}])
    out = io.StringIO()
    path = K.panel(feed, "ibkr_test_px", ["PDI", "PTY"], out=out)
    assert path == state / "panels" / "ibkr_test_px.parquet"
    assert "UNMEASURED PTY: IBKR returned no bars" in out.getvalue()
    book = Book("x", "card", "m:f", (Panel("px", "ibkr_test_px.parquet", "date", True),), (), "next_close", 1.0,
                dt.date(2026, 11, 1), True)
    frames, hashes = engine.load_panels(book, state, dt.date(2026, 11, 24))
    px = frames["px"]
    assert set(px["symbol"]) == {"PDI"} and pd.to_datetime(px["date"]).dt.date.max() == dt.date(2026, 11, 24)


def test_the_request_is_written_0640_one_ticker_a_line_and_leaves_out_what_the_producer_rejects(feed):
    path, left = K.write_request(feed, "pead_small_long", ["MSFT", "AAPL", "BRK.B", "aapl", "AAPL", "X-1"])
    assert path == feed / "requests" / "pead_small_long.txt"
    assert path.read_text() == "AAPL\nBRK.B\nMSFT\n" and left == ["X-1", "aapl"]
    assert stat.S_IMODE(path.stat().st_mode) == 0o640 and path.stat().st_nlink == 1
    assert not [p for p in (feed / "requests").iterdir() if p.name.startswith(".")]


def test_the_request_refuses_a_bad_slug_no_valid_symbol_a_cap_and_a_symlinked_directory(tmp_path, feed):
    for slug in ("../x", "Evil", "", "a/b"):
        with pytest.raises(K.FeedError, match="slug"):
            K.write_request(feed, slug, ["AAPL"])
    with pytest.raises(K.FeedError, match="no symbol"):
        K.write_request(feed, "x", ["aapl"])
    many = [a + b + c for a in "ABCDEFG" for b in "ABCDEFG" for c in "ABCDEFG"][:K.MAX_REQUEST_SYMBOLS + 1]
    with pytest.raises(K.FeedError, match="cap"):
        K.write_request(feed, "x", many)
    other = tmp_path / "f2"
    other.mkdir()
    (other / "requests").symlink_to(tmp_path)
    with pytest.raises(K.FeedError, match="symlink"):
        K.write_request(other, "x", ["AAPL"])


def test_no_existing_book_reads_the_ibkr_feed():
    """Opt-in only (B10): every book decides on exactly the data it did before this module."""
    for p in sorted((REPO / "shadow" / "books").glob("*.json")):
        assert "ibkr_feed" not in p.read_text(), p.name


def test_the_reader_imports_nothing_of_quantt_and_no_socket_or_broker_library():
    tree = ast.parse((REPO / "shadow" / "ibkr_feed.py").read_text())
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add(n.module or "")
    assert not any(m.split(".")[0] in ("quantt", "socket", "ib_async", "ib_insync", "requests", "urllib", "http")
                   for m in mods), mods
