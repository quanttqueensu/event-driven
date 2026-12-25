"""The termination rule on three more sponsors: it is the first book's rule and no copy, a fund the first book already holds is left
out, and the committed calendar is whole. Synthetic prices."""
import csv
import datetime as dt
from pathlib import Path

import pandas as pd
import pytest

from ops.schedule.nyse_calendar import next_trading_day, previous_trading_day
from shadow import book as book_mod
from shadow.fetch import uit_other_px, uit_px
from shadow.signals import uit_termination as base
from shadow.signals import uit_termination_other as sig
from shadow.universes import build_uit_terminations_other_v1 as b

ROOT = Path(__file__).resolve().parents[1]
T = dt.date(2027, 1, 5)


def _cal(sym, t, acc="0001528621-25-000001"):
    return {"trust_key": (acc, "A"), "cik": "1", "filed": dt.date(2025, 10, 3), "termination": t, "symbol": sym, "pct": 4.0,
            "trusts_in_filing": 1, "who": "A"}


def _step(d, n):
    for _ in range(abs(n)):
        d = next_trading_day(d) if n > 0 else previous_trading_day(d)
    return d


@pytest.mark.parametrize("gap, kept", [(-4, True), (-3, False), (0, False), (3, False), (4, True)])
def test_a_fund_the_first_book_holds_within_three_sessions_is_left_out(gap, kept):
    rows = [_cal("AAA", T), _cal("BBB", T)]
    got = [r["symbol"] for r in sig.new_events(rows, [_cal("AAA", _step(T, gap), "0001445546-25-000001")])]
    assert got == (["AAA", "BBB"] if kept else ["BBB"])


def test_the_book_decides_as_the_first_book_would_on_the_new_events_only(monkeypatch):
    rows, desk = [_cal("AAA", T), _cal("BBB", T)], [_cal("AAA", T, "0001445546-25-000001")]
    monkeypatch.setattr(base, "_csv", lambda p: p)
    monkeypatch.setattr(base, "read_calendar", lambda p: rows if p == sig.CALENDAR else desk)
    kinds = {"AAA": base.FUND, "BBB": base.FUND}
    monkeypatch.setattr(base, "read_kinds", lambda p: kinds)
    days = [T]
    while len(days) < 40:
        days.insert(0, previous_trading_day(days[0]))
    px = pd.DataFrame([{"date": pd.Timestamp(d), "symbol": s, "close": 10.0, "volume": 20_000} for d in days for s in ("AAA", "BBB")])
    early, eve = days[-3], days[-2]
    assert sig.all_events(early, {"px": px[px["date"] <= pd.Timestamp(early)]}).empty
    assert sig.all_events(eve, {"px": px[px["date"] <= pd.Timestamp(eve)]}).to_dict() == {"BBB": base.CAP}
    kinds["BBB"] = base.LENDER                                             # a listed lender is never held
    assert sig.all_events(eve, {"px": px[px["date"] <= pd.Timestamp(eve)]}).empty


def test_every_fund_of_the_committed_calendar_is_classified_and_its_lenders_are_marked():
    kinds = base.read_kinds(base._csv(base.FUNDS))
    lenders = {r["symbol"] for r in base.read_calendar(base._csv(sig.CALENDAR)) if base.is_lender(r["symbol"], kinds, r["who"])}
    assert {"ARCC", "KBDC", "MSDL", "NCDL", "PSBD"} <= lenders and len(lenders) == 21


def test_the_committed_calendar_is_whole_and_apart_from_the_first():
    with open(sig.CALENDAR, newline="") as f:
        rows = list(csv.DictReader(f))
    cal = base.read_calendar(rows)                                         # raises on any unreadable row
    assert {r["sponsor"] for r in rows} == set(b.SPONSOR.values())
    assert len({(r["accession"], r["trust"], r["symbol"]) for r in rows}) == len(rows)
    first = {r["accession"] for r in base._csv(base.CALENDAR)}
    share: dict = {}
    for r in rows:
        assert r["url"].endswith(f"/{r['cik']}/{r['accession']}.txt") and r["accession"] not in first
        assert r["termination_date"] >= b.FIRST_TERMINATION and r["deposit_date"] < r["termination_date"]
        share[(r["accession"], r["trust"])] = share.get((r["accession"], r["trust"]), 0.0) + float(r["pct"])
    assert all(50.0 < s < 100.5 for s in share.values())
    n = {}
    for r in cal:
        t = base.termination_session(r["termination"])
        n[t] = n.get(t, 0) + 1
    assert (n[dt.date(2027, 1, 4)], n[dt.date(2027, 1, 5)], n[dt.date(2027, 1, 11)]) == (17, 95, 20)


def test_a_schedule_whose_rows_miss_the_printed_total_stops_the_build(tmp_path):
    import gzip
    row = "<tr><td>{}</td><td>Fund {}</td><td>AA{}</td><td>10.00</td><td>1,000</td></tr>"
    head = "<p>Inception date February 6, 2025</p><p>Termination date February 4, 2027</p><p>Alpha Closed-End Portfolio, Series 1</p><p>Closed-End Funds - 100.00%</p>"
    index = tmp_path / "index.csv"
    index.write_text("form,sponsor,name,cik,filed,path\n487,ADT,Advisors 1,1,2025-02-06,edgar/data/1/0000000001-25-000001.txt\n")
    desk = tmp_path / "desk.csv"
    desk.write_text("fund,symbol\n")
    docs = tmp_path / "docs"
    docs.mkdir()

    def build(total):
        body = head + "<table>" + "".join(row.format(100, i, c) for i, c in enumerate("BCDEFG")) + f"<tr><td>{total}</td></tr></table><p>Notes to Portfolio</p>"
        with gzip.open(docs / "0000000001-25-000001.gz", "wt") as f:
            f.write(body)
        b.build(str(docs), str(index), str(desk), str(tmp_path / "out.csv"), "2026-12-24")
        return len((tmp_path / "out.csv").read_text().splitlines()) - 1

    assert build("6,000") == 6
    with pytest.raises(SystemExit, match="do not add"):
        build("7,000")
    row = "<tr><td>Fund {1}</td></tr>"                                  # a layout the parser cannot read is not "no closed-end trust"
    with pytest.raises(SystemExit, match="no holding row"):
        build("6,000")


def test_the_book_file_loads_and_has_its_own_panel():
    bk = book_mod.load(ROOT / "books" / "uit_termination_other.json")
    assert bk.signal_fn() is sig.all_events and bk.fill == "next_close" and not bk.public and bk.compare_to == "uit_termination"
    assert bk.panels[0].path == uit_other_px.PANEL != uit_px.PANEL and bk.panels[0].required_asof
