"""IBKR's borrow file: the frame and header are checked, numbers are parsed and never invented,
a stamp is stored once, a truncated file is refused, and the collector's book can change no
other book's decision. Fixture text only: no test opens a socket (conftest.py's netguard)."""
import dataclasses
import datetime as dt
import gzip
import json
from pathlib import Path

import pandas as pd
import pytest

from shadow import book as book_mod
from shadow import engine, nightly
from shadow.fetch import ibkr_borrow as ib
from shadow.tests.test_nightly import FakeSrc, _at, _check
from shadow.tests.test_engine import _px

UTC = dt.timezone.utc
BOOKS = Path(__file__).resolve().parents[1] / "books"
HEAD = "#SYM|CUR|NAME|CON|ISIN|REBATERATE|FEERATE|AVAILABLE|FIGI|"
ROWS = [
    "SPY|USD|SS SPDR S&amp;P 500 ETF TRUST-US|756733|XXXXXXXF1030|3.6300|0.2500|7400000|BBG000BDTBL9|",
    "IWM|USD|ISHARES RUSSELL 2000 ETF|9579970|XXXXXXX76555|2.9839|0.8961|>10000000|BBG000CGC9C4|",
    "PDI|USD|PIMCO DYNAMIC INCOME FUND|107976119|XXXXXXXY1010|-9.2815|13.1615|2000|BBG002Q8P7Z8|",
    "ZZZ|USD|NO RATE YET|1|XXXXXXX00000|NA|NA|0|BBG000000000|",
    "ODD|USD|ODD AVAILABLE|2|XXXXXXX00001|1.0|2.0|n/a|BBG000000001|",
]


def _text(rows=ROWS, bof="#BOF|2026.12.02|13:06:18", head=HEAD, eof="auto"):
    eof = f"#EOF|{len(rows)}" if eof == "auto" else eof
    return "\n".join([x for x in (bof, head, *rows, eof) if x is not None]) + "\n"


@pytest.fixture(autouse=True)
def _small_floor(monkeypatch):
    # the fixtures hold a handful of rows; the real floor is tested on its own below
    monkeypatch.setattr(ib, "MIN_ROWS", 3)


def _when(d, h=18, m=50):
    return dt.datetime.combine(d, dt.time(h, m), tzinfo=engine.NY).astimezone(UTC)


# ------------------------------------------------------------------ the frame

def test_the_frame_gives_the_stamp_and_every_row():
    stamp, rows = ib.parse_frame(_text())
    assert stamp == dt.datetime(2026, 12, 2, 13, 6, 18)
    assert [r[0] for r in rows] == ["SPY", "IWM", "PDI", "ZZZ", "ODD"]
    assert all(len(r) == len(ib.HEADER) for r in rows)


@pytest.mark.parametrize("kw, match", [
    ({"bof": None}, "#BOF"),
    ({"bof": "#BOF|2026-12-02|13:06:18"}, "#BOF"),
    ({"head": HEAD.replace("FEERATE|AVAILABLE", "AVAILABLE|FEERATE")}, "header"),
    ({"head": HEAD + "EXTRA|"}, "header"),
    ({"eof": None}, "#EOF"),
    ({"eof": "#EOF|99"}, "#EOF says 99"),
    ({"rows": ROWS[:4] + ["ODD|USD|CUT OFF HERE|2|XXX"], "eof": None}, "#EOF"),
    ({"rows": ROWS + ["BAD|USD|A|B|1|2|3|4|5|6|"]}, "fields"),
    ({"rows": ROWS + ["NOEND|USD|N|1|X|1.0|2.0|3|F"]}, "fields"),
])
def test_a_bad_or_truncated_file_is_refused(kw, match):
    with pytest.raises(ib.BorrowFileError, match=match):
        ib.parse_frame(_text(**kw))


def test_a_truncated_download_is_refused_at_any_cut():
    full = _text()
    for cut in range(1, len(full) - 1):          # every prefix short of the whole '#EOF|5' line
        with pytest.raises(ib.BorrowFileError):
            ib.parse_frame(full[:cut])


def test_too_few_rows_is_refused(monkeypatch):
    monkeypatch.setattr(ib, "MIN_ROWS", 10_000)
    with pytest.raises(ib.BorrowFileError, match="fewer than 10,000"):
        ib.parse_frame(_text())


# ------------------------------------------------------------------ numbers

def _parsed(text=None, fetched_at=None):
    stamp, rows = ib.parse_frame(text or _text())
    return ib.parse_rows(rows, stamp=stamp, fetched_at=fetched_at or _when(dt.date(2026, 12, 2))).set_index("sym")


def test_numbers_are_parsed_and_nothing_is_invented():
    p = _parsed()
    assert p.at["SPY", "feerate"] == 0.25 and p.at["SPY", "rebaterate"] == 3.63
    assert p.at["SPY", "available"] == 7_400_000 and pd.isna(p.at["SPY", "available_gt"])
    assert p.at["PDI", "rebaterate"] == -9.2815 and p.at["PDI", "feerate"] == 13.1615
    # '>10000000' is a lower bound: the count stays NA, the bound and the text are kept
    assert pd.isna(p.at["IWM", "available"]) and p.at["IWM", "available_gt"] == 10_000_000
    assert p.at["IWM", "available_raw"] == ">10000000"
    # 'NA' is NA, with the text kept; never zero
    assert pd.isna(p.at["ZZZ", "feerate"]) and p.at["ZZZ", "feerate_raw"] == "NA"
    assert pd.isna(p.at["ZZZ", "rebaterate"]) and p.at["ZZZ", "rebaterate_raw"] == "NA"
    assert p.at["ZZZ", "available"] == 0                     # a real zero stays a zero
    # an unknown form is NA in every number column, kept as text
    assert pd.isna(p.at["ODD", "available"]) and pd.isna(p.at["ODD", "available_gt"])
    assert p.at["ODD", "available_raw"] == "n/a"
    assert p["feerate_raw"].isna().sum() == 4 and pd.isna(p.at["SPY", "available_raw"])


def test_the_columns_and_their_dates():
    p = _parsed(fetched_at=_when(dt.date(2026, 12, 2), 23, 30))   # 04:30 UTC on 12-03
    stamp, rows = ib.parse_frame(_text())
    assert list(ib.parse_rows(rows, stamp=stamp, fetched_at=_when(dt.date(2026, 12, 2))).columns) == ib.COLS
    assert (p["stamp"] == pd.Timestamp("2026-12-02 13:06:18")).all()
    assert (p["first_seen"] == pd.Timestamp("2026-12-02")).all()   # New York's date, not UTC's
    assert str(p["fetched_at"].dtype) == "datetime64[ns, UTC]"
    assert p.at["SPY", "cur"] == "USD" and "con" not in p.columns and "figi" not in p.columns


@pytest.mark.parametrize("rows, match", [
    (ROWS + [ROWS[0]], "more than once"),
    (ROWS + ["|USD|EMPTY|3|X|1.0|1.0|1|F|"], "empty SYM"),
])
def test_a_duplicate_or_empty_symbol_is_refused(rows, match):
    stamp, parsed = ib.parse_frame(_text(rows=rows))
    with pytest.raises(ib.BorrowFileError, match=match):
        ib.parse_rows(parsed, stamp=stamp, fetched_at=_when(dt.date(2026, 12, 2)))


def test_a_naive_fetch_time_is_refused():
    stamp, rows = ib.parse_frame(_text())
    with pytest.raises(ib.BorrowFileError, match="timezone"):
        ib.parse_rows(rows, stamp=stamp, fetched_at=dt.datetime(2026, 12, 2, 18, 50))


# ------------------------------------------------------------------ store

def test_a_stamp_is_stored_once_and_a_rerun_changes_nothing(tmp_path):
    body = _text().encode()
    d1, d2 = _when(dt.date(2026, 12, 2)), _when(dt.date(2026, 12, 3), 7, 20)
    r1 = ib.store(body, tmp_path, fetched_at=d1)
    assert r1["status"] == "STORED" and r1["rows"] == 5
    assert r1["raw"].name == "usa_20261202T130618.txt.gz" and r1["panel"].name == "usa_20261202T130618.parquet"
    assert gzip.decompress(r1["raw"].read_bytes()) == body
    raw_b, pq_b = r1["raw"].read_bytes(), r1["panel"].read_bytes()
    r2 = ib.store(body, tmp_path, fetched_at=d2)                    # next morning, same stamp
    assert r2["status"] == "ALREADY"
    assert r2["raw"].read_bytes() == raw_b and r2["panel"].read_bytes() == pq_b
    assert len(list((tmp_path / ib.RAW_DIR).iterdir())) == 1
    assert (pd.read_parquet(r2["panel"])["first_seen"] == pd.Timestamp("2026-12-02")).all()


def test_same_stamp_with_different_bytes_is_refused_and_the_stored_file_kept(tmp_path):
    r1 = ib.store(_text().encode(), tmp_path, fetched_at=_when(dt.date(2026, 12, 2)))
    before = r1["raw"].read_bytes()
    other = _text(rows=[ROWS[0].replace("0.2500", "0.3000")] + ROWS[1:]).encode()
    with pytest.raises(ib.BorrowFileError, match="different bytes"):
        ib.store(other, tmp_path, fetched_at=_when(dt.date(2026, 12, 2), 20, 50))
    assert r1["raw"].read_bytes() == before


def test_a_truncated_download_stores_nothing(tmp_path):
    full = _text()
    with pytest.raises(ib.BorrowFileError):
        ib.store(full[: len(full) // 2].encode(), tmp_path, fetched_at=_when(dt.date(2026, 12, 2)))
    assert not (tmp_path / ib.RAW_DIR).exists() and not (tmp_path / ib.PANEL_DIR).exists()


def test_a_crash_before_the_parse_keeps_the_first_fetch_time(tmp_path):
    body = _text().encode()
    r1 = ib.store(body, tmp_path, fetched_at=_when(dt.date(2026, 12, 2)))
    r1["panel"].unlink()                                            # as if the run died after the raw write
    assert ib.unparsed(tmp_path) == [r1["raw"]]
    ib.store(body, tmp_path, fetched_at=_when(dt.date(2026, 12, 4)))
    p = pd.read_parquet(r1["panel"])
    assert (p["first_seen"] == pd.Timestamp("2026-12-02")).all()    # from the raw file's own header
    assert p["fetched_at"].iloc[0] == pd.Timestamp(_when(dt.date(2026, 12, 2)))
    assert ib.unparsed(tmp_path) == []


def test_a_row_that_will_not_parse_keeps_the_raw_file_and_refuses_every_run(tmp_path):
    body = _text(rows=ROWS + [ROWS[0]]).encode()                    # a duplicated symbol
    for d in (dt.date(2026, 12, 2), dt.date(2026, 12, 3)):
        with pytest.raises(ib.BorrowFileError, match="more than once"):
            ib.store(body, tmp_path, fetched_at=_when(d))
    assert [p.name for p in ib.unparsed(tmp_path)] == ["usa_20261202T130618.txt.gz"]
    assert not (tmp_path / ib.PANEL_DIR).exists() or not any((tmp_path / ib.PANEL_DIR).iterdir())


def test_rebuild_parses_kept_files_and_fetches_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("SHADOW_STATE_DIR", str(tmp_path))
    panels = tmp_path / "panels"
    r1 = ib.store(_text().encode(), panels, fetched_at=_when(dt.date(2026, 12, 2)))
    before = r1["panel"].read_bytes()
    r1["panel"].unlink()
    monkeypatch.setattr(ib, "download", lambda *a, **k: pytest.fail("--rebuild must not fetch"))
    assert ib.main(["--rebuild"]) == 0
    assert ib.unparsed(panels) == [] and r1["panel"].read_bytes() == before   # a pure function of the raw file


def test_main_stores_and_beats_once_per_asof(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SHADOW_STATE_DIR", str(tmp_path))
    bodies = iter([_text().encode(), _text().encode(), _text(bof="#BOF|2026.12.03|07:01:00").encode()])
    monkeypatch.setattr(ib, "download", lambda *a, **k: next(bodies))
    for _ in range(3):
        assert ib.main([]) == 0
    out = capsys.readouterr().out
    assert out.count("STORED") == 2 and out.count("ALREADY") == 1
    assert out.count("fields in no known form 1)") == 3                # ODD's 'n/a', every run
    seen = pd.read_parquet(tmp_path / "panels" / ib.SEEN)
    assert seen["date"].is_unique


# ------------------------------------------------------------------ read

def test_read_panel_and_fee_frame_take_the_days_last_stamp_and_carry_nothing(tmp_path):
    a = _text()                                                     # 12-02 13:06, seen 12-02
    b = _text(bof="#BOF|2026.12.02|20:31:00",
              rows=[ROWS[0].replace("0.2500", "0.3000")] + ROWS[1:4])   # ODD delisted that evening
    c = _text(bof="#BOF|2026.12.04|07:05:00", rows=ROWS[1:])        # SPY missing; 12-03 not collected
    for body, when in ((a, _when(dt.date(2026, 12, 2))), (b, _when(dt.date(2026, 12, 2), 20, 50)),
                       (c, _when(dt.date(2026, 12, 4), 7, 20))):
        ib.store(body.encode(), tmp_path, fetched_at=when)
    p = ib.read_panel(tmp_path)
    assert len(p) == 5 + 4 + 4
    assert set(ib.read_panel(tmp_path, syms=["SPY"])["sym"]) == {"SPY"}
    f = ib.fee_frame(p)
    assert list(f.index) == [pd.Timestamp("2026-12-02"), pd.Timestamp("2026-12-04")]   # no 12-03 row
    assert f.at[pd.Timestamp("2026-12-02"), "SPY"] == 0.30          # the later stamp of the day
    assert pd.isna(f.at[pd.Timestamp("2026-12-02"), "ODD"])         # not in that day's last file
    assert pd.isna(f.at[pd.Timestamp("2026-12-04"), "SPY"])         # not listed: NaN, not carried
    assert pd.isna(f.at[pd.Timestamp("2026-12-02"), "ZZZ"])         # 'NA': NaN, never zero


def test_reading_nothing_is_an_error_not_an_empty_panel(tmp_path):
    with pytest.raises(ib.BorrowFileError, match="no parsed borrow file"):
        ib.read_panel(tmp_path)


def test_the_module_opens_no_socket_at_import():
    src = Path(ib.__file__).read_text()
    head = src.split("\ndef ", 1)[0]
    assert "import requests" not in head


# ------------------------------------------------------------------ the collector's book

def _collect_book():
    return book_mod.load(BOOKS / "borrow_collect.json")


def test_the_collector_book_is_private_flat_and_refreshes_only_the_fetcher():
    b = _collect_book()
    assert (b.public, b.enabled, b.decides, b.started) == (False, True, "any", dt.date(2026, 12, 2))
    assert b.refresh == (("python3", "-B", "-m", "shadow.fetch.ibkr_borrow"),)
    assert [(p.path, p.required_asof) for p in b.panels] == [(ib.SEEN, True)]
    assert b.signal_fn()(dt.date(2026, 12, 2), {"seen": pd.DataFrame()}).empty


def _seen(st, days):
    (st / "panels").mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"date": [pd.Timestamp(d) for d in days]}).to_parquet(st / "panels" / ib.SEEN)


def test_the_collector_decides_flat_on_a_beat_and_unmeasured_without_one(tmp_path):
    b = _collect_book()
    st = tmp_path / "state"
    d1, d2 = dt.date(2026, 12, 2), dt.date(2026, 12, 3)
    _seen(st, [d1])
    assert engine.decide(b, st, d1, now=_when(d1))["n_names"] == 0
    assert json.loads((st / b.slug / "decisions" / f"{d1}.json").read_text())["weights"] == {}
    assert engine.decide(b, st, d2, now=_when(d2))["status"] == "UNMEASURED"
    marks = pd.DataFrame({"date": pd.to_datetime(["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]),
                          "symbol": "SPY", "close": [600.0, 601.0, 602.0, 603.0]})
    rows = engine.mark(b, st, marks)
    assert [r["status"] for r in rows] == ["FLAT", "FLAT"] and all(r["n_names"] == 0 for r in rows)
    assert nightly._needed(st, [b], sorted(marks["date"].dt.date), d2) == {}


def test_a_failing_collector_changes_no_other_books_decision(tmp_path, capsys):
    """The claim that lets it run beside books the live events book reads: the same nights, with
    and without the collector (its fetch failing every time), give the other book the same
    decisions, and the collector's failure shows in the output and the exit code."""
    days = [d.date() for d in pd.bdate_range("2026-11-30", periods=6)]
    px = _px(days, seed=5)

    def other(root):
        f = root / "books" / "t1.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({
            "slug": "t1", "card": "none", "signal": "shadow.tests._signals:last_return", "fill": "next_close",
            "panels": {"px": {"path": "px.parquet", "date_col": "date", "required_asof": True}},
            "refresh": [], "notional_usd": 1_000_000, "started": days[1].isoformat(), "enabled": True}))
        return book_mod.load(f)

    collector = dataclasses.replace(_collect_book(), refresh=(("python3", "-c", "import sys; sys.exit(9)"),))
    out = {}
    for name, with_collector in (("alone", False), ("beside", True)):
        root = tmp_path / name
        st = root / "state"
        (st / "panels").mkdir(parents=True)
        px.to_parquet(st / "panels" / "px.parquet")
        t1 = other(root)
        books = [collector, t1] if with_collector else [t1]       # load_all's order: borrow_collect first
        rcs = [nightly.run(st, books, FakeSrc(px, days), check=_check(px), now=_at(d, 18, 50)) for d in days[1:]]
        out[name] = (rcs, {p.name: json.loads(p.read_text())["weights"]
                           for p in sorted((st / "t1" / "decisions").glob("*.json"))})
    assert out["alone"][1] == out["beside"][1] and len(out["alone"][1]) == len(days) - 1
    # 11-30's run: the collector has not started (2026-12-02), so it neither refreshes nor decides
    assert out["alone"][0] == [0] * 5 and out["beside"][0] == [0, 3, 3, 3, 3]
    assert "borrow_collect: REFRESH FAILED (9)" in capsys.readouterr().out
