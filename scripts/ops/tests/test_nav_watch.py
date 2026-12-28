"""nav_watch: a gap stays a gap, the send window is never shared, the file is only ever appended to, and the
report counts a planted late value. No network: `fetch` is a dict lookup."""
import ast
import csv
import datetime as dt
from pathlib import Path

import pytest

from scripts.ops import nav_watch as nw

D = dt.date


def at(day, hh, mm=0):
    return dt.datetime(*day, hh, mm, tzinfo=nw.NY)


def look(book, names, fetch, now, clock=None):
    return nw.look(book, names, fetch, now, clock or (lambda: now))


def test_day_is_the_last_trading_day_across_a_holiday_weekend():
    # 2026-12-25 is a holiday (Friday): Monday 28 December asks about Thursday 24 December.
    assert nw.check_clock(at((2026, 12, 28), 6, 5)) == D(2026, 12, 24)


@pytest.mark.parametrize("now", [at((2026, 12, 26), 10), at((2026, 12, 25), 10), at((2026, 12, 28), 15, 15),
                                 at((2026, 12, 28), 15, 45), at((2026, 12, 24), 12, 20), at((2026, 12, 24), 13, 0), at((2026, 12, 28), 16, 4)])
def test_refuses_closed_days_and_the_send_window(now):
    with pytest.raises(nw.Refused):
        look("cef", {"PTY": "XPTYX"}, lambda s: {}, now)


def test_naive_clock_is_refused():
    with pytest.raises(nw.Refused):
        nw.check_clock(dt.datetime(2026, 12, 28, 10))


def test_a_gap_and_a_failed_read_are_recorded_and_never_filled():
    def fetch(sym):
        if sym == "XPDIX":
            raise TimeoutError
        return {D(2026, 12, 22): 10.0, D(2026, 12, 23): float("nan"), D(2026, 12, 21): 0.0}
    rows = look("cef", {"PTY": "XPTYX", "PDI": "XPDIX"}, fetch, at((2026, 12, 28), 10))
    by = {(r["ticker"], r["nav_date"]): r for r in rows}
    assert len(rows) == 2 * nw.KEEP
    assert by["PTY", "2026-12-22"]["status"] == "ok" and by["PTY", "2026-12-22"]["nav"] == "10.0"
    for d in ("2026-12-21", "2026-12-23", "2026-12-24"):
        assert (by["PTY", d]["status"], by["PTY", d]["nav"]) == ("absent", "")
    assert {r["status"] for r in rows if r["ticker"] == "PDI"} == {"error:TimeoutError"}


def test_a_look_that_reaches_a_send_window_stops_and_the_rest_are_not_counted():
    start = at((2026, 12, 28), 15, 14)
    asked = []

    def fetch(sym):
        asked.append(sym)
        return {D(2026, 12, 24): 10.0}
    names = {f"F{i:02d}": f"X{i:02d}" for i in range(74)}
    rows = look("c4", names, fetch, start, lambda: start + dt.timedelta(seconds=10 * len(asked)))
    assert len(asked) == 6                                       # 15:14:00 to 15:14:50; the next would be 15:15:00
    assert len(rows) == 74 * nw.KEEP and {r["status"] for r in rows if r["ticker"] >= "F06"} == {"not_asked"}
    assert all(r["nav"] == "" for r in rows if r["status"] == "not_asked")
    r = nw.report(rows)[0]
    assert (r["not_asked"], r["missing"], r["not_final_yet"]) == (68, 0, 6)


def test_it_writes_nothing_under_data(tmp_path, monkeypatch, capsys):
    data = tmp_path / "data"
    (data / "cef").mkdir(parents=True)
    link = tmp_path / "elsewhere"
    link.symlink_to(data / "cef")
    monkeypatch.setattr(nw, "DATA", data)
    monkeypatch.setattr(nw, "vendor", lambda s: pytest.fail("asked the vendor"))
    for out in (data / "new.csv", data / "cef" / "new.csv", link / "new.csv", data / "cef" / ".." / "x.csv"):
        with pytest.raises(nw.Refused, match="decide on"):
            nw.append(out, [])
        assert nw.main(["look", "--book", "cef", "--out", str(out)]) == 3
    assert [p.name for p in data.rglob("*")] == ["cef"]
    assert nw.check_out(tmp_path / "database.csv") == tmp_path / "database.csv"


def test_append_only_extends_its_own_file(tmp_path):
    f = tmp_path / "w.csv"
    rows = look("cef", {"PTY": "XPTYX"}, lambda s: {D(2026, 12, 24): 1.5}, at((2026, 12, 28), 10))
    nw.append(f, rows)
    first = f.read_bytes()
    nw.append(f, rows)
    assert f.read_bytes().startswith(first) and len(list(csv.DictReader(open(f)))) == 2 * len(rows)
    other = tmp_path / "panel.csv"
    other.write_text("date,nav\n")
    with pytest.raises(nw.Refused):
        nw.append(other, rows)
    assert other.read_text() == "date,nav\n"


def test_report_finds_a_planted_late_value_and_leaves_unknown_days_out():
    # NAV of 14 December: 06:05 on the 15th shows the old 10.00, 14:30 shows the final 10.20.
    final = {D(2026, 12, d): 10.0 + d / 100 for d in (14, 15, 16, 17, 18)}
    rows = []
    for day in (15, 16, 17, 18):
        for hh, mm in ((6, 5), (14, 30)):
            seen = {d: v for d, v in final.items() if d < D(2026, 12, day)}
            if day == 15 and hh == 6:
                seen[D(2026, 12, 14)] = 10.0
            rows += look("cef", {"PTY": "XPTYX"}, lambda s, seen=seen: seen, at((2026, 12, day), hh, mm))
    out = {r["slot"]: r for r in nw.report(rows)}
    # 14 and 15 December have a look three trading days later (the 17th and 18th); 16 and 17 do not.
    assert out["06:05"] == dict(book="cef", slot="06:05", right=1, wrong=1, missing=0, not_final_yet=2, not_asked=0)
    assert out["14:30"] == dict(book="cef", slot="14:30", right=2, wrong=0, missing=0, not_final_yet=2, not_asked=0)


def test_report_counts_an_absent_value_as_missing():
    def rows_for(day, seen):
        return look("cef", {"PTY": "XPTYX"}, lambda s: seen, at((2026, 12, day), 6, 5))
    rows = rows_for(15, {}) + rows_for(17, {D(2026, 12, 14): 9.0})
    assert nw.report(rows)[0]["missing"] == 1


def test_symbols_come_from_the_books_and_their_own_fetcher():
    core = nw.fund_symbols("cef")
    assert core["PTY"] == "XPTYX" and len(core) == 13
    assert len(nw.fund_symbols("c4")) > 13


def test_nothing_in_quantt_reads_it_and_it_reaches_no_broker_or_panel():
    src = Path(nw.__file__).read_text()
    mods = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names} | \
           {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom)}
    assert not any(m and ("quantt" in m or "broker" in m or "ib_async" in m) for m in mods)
    assert "read_parquet" not in src and "to_parquet" not in src
    for p in (nw.REPO / "quantt").rglob("*.py"):
        assert "nav_watch" not in p.read_text(), p
