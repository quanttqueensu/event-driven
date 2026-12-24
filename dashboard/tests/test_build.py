"""The performance page: provenance shown, gaps shown as gaps, nothing that can reach a broker.

Carried over from 0.1-draft (Lucy, PR #62): provenance on every figure, gaps never printed as
numbers, markup from a record escaped, a dirty snapshot refused with no page written, and the
AST checks that the dashboard code has no route to a broker or the network."""
import ast
import datetime as dt
import json
import re
from pathlib import Path

import pytest

from dashboard import build as B, export as E
from dashboard.fixtures import make_fixture
from dashboard.tests import synth

DASH = Path(__file__).resolve().parents[1]
FIXTURE = DASH / "fixtures" / "sample_snapshot.json"


@pytest.fixture
def snap():
    return synth.at_ibkr(make_fixture.alpaca_era())


@pytest.fixture(autouse=True)
def record_from_the_fixtures_first_send(monkeypatch):
    """The fixture's books trade from 17 Nov 2026, before the shipped RECORD_START (24 Nov), which would
    leave them no session. Tests of the record start set their own."""
    monkeypatch.setattr(B, "RECORD_START", "2026-11-17")


def page(snap):
    return B.render(snap)


def book(snap, name):
    return next(b for b in snap["books"] if b["name"] == name)


def test_every_book_has_its_section(snap):
    """Team lead, 2026-11-24: "performance should be graphs and bar charts demonstrate returns, risk and
    positioning ... with tables for overall stats"; no fund facts, sources or method."""
    h = page(snap)
    for title in ("Fixed Income Book", "Equity Cross-Asset Book", "Event Book", "<h2>Portfolio</h2>", "Returns: cumulative",
                  "Returns: P&amp;L by session", "Risk: drawdown from peak", "Key figures", "Positioning"):
        assert title in h, title
    for gone in ("Fund facts", "Sources and method", "Latest session", "Strategies in simulation"):
        assert gone not in h, gone
    for sym in ("AAA", "BBB", "CCC"):                   # aggregates only (team lead, 2026-11-23)
        assert sym not in h, sym
    held = h.split("Positions, long and short", 1)[1].split("</svg>", 1)[0]
    assert ">Fixed Income Book</text>" in held and "1 long · 1 short" in held

def test_the_page_shows_when_it_was_updated(snap):
    """The sources and method were taken off the page (team lead, 2026-11-24); its update time stays."""
    from dashboard.layout import when
    assert f"Updated {when(snap['exported_at_utc'])}" in page(snap)

def test_synthetic_banner_only_when_synthetic(snap):
    assert "Synthetic data" in page(snap)
    snap["synthetic"] = False
    assert "Synthetic data" not in page(snap)


def test_a_gap_is_shown_as_not_measured_never_as_a_number(snap):
    book(snap, "cef")["official"] = {"UNMEASURED": "eod_equity.csv: read failed"}
    h = page(snap)
    assert "Not included: Fixed Income Book (its official history could not be read)" in h
    assert "$100,050" not in h                               # the book's equity is gone, not carried


def test_the_portfolio_takes_each_book_from_its_first_send_and_the_event_book_on_its_record(snap):
    """Team lead, 2026-11-24: one portfolio line, the event book "included automatically". At IBKR the
    event book has its record like the others (team lead 2026-12-03: the page shows IBKR's record only)."""
    _evening_of_the_23rd(snap)
    h = page(snap)
    head = h.split("Key figures", 1)[1].split("</thead>", 1)[0]
    assert "Equity Cross-Asset Book<br><span class=\"meta\">from 19 Nov 2026" in head
    assert "Event Book<br><span class=\"meta\">from 23 Nov 2026" in head
    assert "Fixed Income Book<br>" not in head                       # it starts with the portfolio
    pnl = h.split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    assert "Event Book: +$10" in pnl and "+$10 (after close)" not in pnl     # its record, not a reading


def test_a_session_the_portfolio_leaves_out_is_left_out_of_every_book(snap):
    """Team lead, 2026-11-24: "the performance tab should always be consistent numbers throughout". In the
    fixture the core books have no record for 23 Nov, the event book's only session: the portfolio leaves
    the session out, so the event book is not shown with a P&L the portfolio does not contain; it is named."""
    pf = B.portfolio(snap)
    assert pf["left"] == 1 and "events" not in {x["b"]["name"] for x in pf["books"]}
    h = page(snap)
    assert "1 session left out" in h
    assert "Event Book not included: its sessions are not in the portfolio yet" in h


def test_the_portfolio_view_switch_hides_the_books_until_chosen(snap):
    h = page(snap)
    assert 'class="view-switch" role="group" aria-label="Chart view" hidden' in h
    assert h.count('data-view="portfolio"') >= 2                  # the growth chart and its legend
    assert 'class="series bk"' in h and "By book" in h


def test_the_portfolio_shows_the_regular_figures_and_needs_twenty_sessions_for_ratios(snap):
    """Team lead, 2026-11-24: "the portfolio results is too many analytics", then "it should still demonstrate
    the live trading, risk etc. (all regular metrics) for our portfolio and books". Four headline figures,
    one chart, the factsheet's return and risk measures for the portfolio and each book, and the latest
    session's trading and exposure."""
    h = page(snap)
    labels = ("Sessions", "Return, time-weighted", "Annualised return", "P&amp;L", "Sessions with a gain",
              "Volatility, annualised", "Sharpe ratio", "Sortino ratio", "Maximum drawdown", "Current drawdown")
    table = h.split("Key figures", 1)[1].split("</table>", 1)[0]
    assert re.findall(r"<tr><td>([^<]+)</td>", table) == list(labels)
    assert re.findall(r'<tr class="grp"><td>([^<]+)</td>', table) == ["Return", "Risk"]
    assert "needs 20 sessions, has 4" in h                       # the fixture's portfolio has 4 sessions
    kpis = h.split('class="figures kpis"', 1)[1].split("</div></div></div>", 1)[0]
    assert kpis.count('class="fig"') == 5                         # paper capital first
    for gone in ("Drawdown from the peak", "Correlation of daily returns", "Contribution to",
                 "Value at risk", "Skewness", "Profit factor", "Calmar"):
        assert gone not in h, gone

def test_an_unreadable_book_is_left_out_of_the_portfolio_and_named(snap):
    """Release-check review of 904bd35: withholding the whole portfolio over one unreadable record hid
    it until a hand repair. The other books are shown, and the missing one is named above them."""
    book(snap, "c4")["official"] = {"UNMEASURED": "eod_equity.csv: not a number"}
    h = page(snap)
    assert "Not included: Equity Cross-Asset Book (its official history could not be read)" in h
    assert "Cumulative return" in h and "Equity Cross-Asset Book<br>" not in h.split("Key figures", 1)[1].split("</thead>", 1)[0]


def test_the_newest_session_shows_its_after_close_reading_until_the_official_point_lands(snap):
    """The reading joins the record because it follows the last official close (20 Nov, $100,050): equity
    minus change is that close. One that does not follow it is not the record and is not shown as the
    latest session (test_a_book_with_no_joinable_reading_shows_its_records_newest_row)."""
    s = book(snap, "cef")["session"]["value"]
    s["date"] = "2026-11-23"
    s["equity_snapshot"]["equity"], s["equity_snapshot"]["change_usd"] = 100050.0 + 123.0, 123.0
    pnl = page(snap).split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    assert "+$123 (after close)" in pnl
    s["date"] = "2026-11-20"                                 # official already covers it: Alpaca's figure, unmarked
    pnl = page(snap).split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    assert "+$123" not in pnl and "−$50<" in pnl

def test_text_from_a_record_cannot_inject_markup(snap):
    book(snap, "cef")["title"] = "<script>alert(1)</script>"
    h = page(snap)
    assert "<script>alert" not in h and "&lt;script&gt;" in h


def test_the_page_loads_nothing_from_another_origin(snap):
    h = page(snap)
    # what the page LOADS: src= and <link href=. A plain link to another site (LinkedIn, GitHub) loads nothing.
    assert not re.search(r"(\bsrc\s*=|<link\b[^>]*\bhref\s*=)\s*[\"']?(https?:)?//", h, re.I)
    assert not re.search(r"url\(\s*[\"']?(https?:)?//", h, re.I)
    assert re.fullmatch(r'<script src="/static/site\.js\?v=[0-9a-f]{12}" defer>', "".join(re.findall(r"<script[^>]*>", h)))


def test_build_refuses_a_snapshot_with_a_secret_and_writes_nothing(snap, tmp_path):
    book(snap, "cef")["session"]["value"]["close_basis"] = "key 24c4da2f21d9064a4c02b26e92046258"
    src, out = tmp_path / "s.json", tmp_path / "out" / "index.html"
    src.write_text(json.dumps(snap))
    with pytest.raises(SystemExit, match="refused"):
        B.build(src, out)
    assert not out.exists()


def test_build_refuses_a_malformed_snapshot(snap, tmp_path):
    del snap["shadow"]
    src = tmp_path / "s.json"
    src.write_text(json.dumps(snap))
    with pytest.raises(SystemExit, match="shadow"):
        B.build(src, tmp_path / "i.html")


def test_cli_builds_the_fixture(tmp_path):
    out = tmp_path / "index.html"
    assert B.main([str(FIXTURE), "-o", str(out)]) == 0
    assert "Paper-Trading Results" in out.read_text()


# ------------------------------------------------------------ read-only ----
STDLIB = {"__future__", "argparse", "csv", "datetime", "json", "math", "os", "re", "shutil", "sys", "html",
          "pathlib", "tempfile", "typing", "zoneinfo", "hashlib", "contextlib", "dashboard"}
CODE = ["build.py", "snapshot.py", "export.py", "metrics.py", "charts.py", "layout.py", "site.py"]


def _imports(path: Path) -> set:
    mods = set()
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            mods.add(n.module.split(".")[0])
    return mods


@pytest.mark.parametrize("name", CODE)
def test_dashboard_code_imports_only_the_standard_library(name):
    assert _imports(DASH / name) <= STDLIB, _imports(DASH / name) - STDLIB


def _identifiers(path: Path) -> set:
    """Every name the code uses (variables, attributes, imports), not its prose or docstrings."""
    ids = set()
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Name):
            ids.add(n.id.lower())
        elif isinstance(n, ast.Attribute):
            ids.add(n.attr.lower())
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            ids |= {a.name.lower() for a in n.names} | {(getattr(n, "module", None) or "").lower()}
    return ids


@pytest.mark.parametrize("name", CODE)
def test_dashboard_code_has_no_route_to_a_broker_or_the_network(name):
    bad = ("quantt", "ops", "alpaca", "socket", "urllib", "requests", "subprocess", "paramiko", "system",
           "dotenv", "environ", "getenv", "submit_order", "place_order", "cancel_order", "replace_order", "post",
           "urlopen", "http")
    used = _identifiers(DASH / name)
    assert not [w for w in bad if w in used], [w for w in bad if w in used]


def test_the_return_is_named_time_weighted_and_shown_apart_from_the_pnl(snap):
    """2026-11-24: the portfolio read "+0.06% (-$472)", both right and read as an error."""
    h = page(snap)
    kpis = h.split('class="figures kpis"', 1)[1].split("</div></div></div>", 1)[0]
    assert "Return, time-weighted" in kpis and '<div class="l">Total P&amp;L</div>' in kpis
    assert not re.search(r"Return since [^<]*\(", h)


def test_a_record_not_at_ibkr_is_left_out_and_never_shown():
    """Team lead 2026-12-03, "make our site only ibkr pnl": the fixture as the exporter writes it from the
    Alpaca-era synthetic state (Alpaca end-of-day histories, the Event Book on its account's readings) puts
    no book on the page; each is named as left out, and no Alpaca figure or name appears."""
    raw = make_fixture.alpaca_era()
    h = page(raw)
    assert B.portfolio(raw)["books"] == []
    assert h.count(B.NOT_AT_IBKR) >= 3 and "Alpaca" not in h
    assert "$100,050" not in h and "$100,010" not in h          # the Alpaca records' newest equities

def test_the_record_starts_on_the_ruled_date():
    """Team lead, 2026-12-03, "make our site only ibkr pnl": the record starts with the first session at
    IBKR (2026-11-24 before it, "we should use today as the first day for all books")."""
    assert re.search(r'^RECORD_START = "2026-12-02"$', Path(B.__file__).read_text(), re.M)  # the shipped value
    assert B.IBKR_SOURCE == E.SOURCE_TWIN == synth.SOURCE_TWIN


def test_the_record_counts_from_its_start(snap, monkeypatch):
    """From 20 Nov: the Fixed Income Book's 20 Nov session (-$50) is the record; its 17-19 Nov sessions are not
    in it, and the page no longer shows them (team lead, 2026-11-24: "delete: Record before 24 Nov 2026")."""
    monkeypatch.setattr(B, "RECORD_START", "2026-11-20")
    _evening_of_the_23rd(snap)
    pf = B.portfolio(snap)
    cef = next(x for x in pf["books"] if x["b"]["name"] == "cef")
    # 20 Nov (-$50, official) and 23 Nov (+$100, the evening's reading); nothing before 20 Nov.
    assert cef["first"] == "2026-11-20" and cef["base"] == "2026-11-19" and cef["p"]["pnl"] == 50.0
    ev = next(x for x in pf["books"] if x["b"]["name"] == "events")
    assert ev["first"] == "2026-11-23"                                   # a book that starts later joins later
    h = page(snap)
    assert "<h2>Portfolio</h2>" in h and "Record before" not in h and "since 20 Nov" not in h

def test_before_its_first_session_closes_the_record_says_when_it_starts(snap, monkeypatch):
    """24 Nov 2026, before the close: no session of the record yet. The page says when its figures start
    and shows the positioning; it never shows an empty figure."""
    monkeypatch.setattr(B, "RECORD_START", "2026-11-24")
    h = page(snap)
    assert "First figures after the close of 24 Nov 2026" in h and "Positioning" in h
    assert "Key figures" not in h and "Record before" not in h

def test_the_positioning_totals_only_when_every_book_is_read_and_priced(snap):
    """The portfolio's bar in each positioning chart is the books' sum, or absent; never a sum over part of
    the portfolio. A book whose session could not be read is named. Its P&L and capital are its record's
    (team lead, 2026-11-29: "Record's newest row"), which was read, so the portfolio's P&L bar and capital
    stay; only its positions and exposure are not totalled, and the page says why."""
    _evening_of_the_23rd(snap)                                   # every book's latest session on one date
    gross = page(snap).split("Gross exposure, x equity", 1)[1].split("</svg>", 1)[0]
    assert ">Portfolio</text>" in gross
    book(snap, "events")["session"] = {"UNMEASURED": "events/2026-11-23/verify.json: not JSON"}
    h = page(snap)
    for chart in ("Gross exposure, x equity", "Net exposure, x equity", "Positions, long and short"):
        assert ">Portfolio</text>" not in h.split(chart, 1)[1].split("</svg>", 1)[0], chart
    assert ">Portfolio</text>" in h.split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    assert "Event Book: session not read." in h
    assert "No portfolio total for positions and exposure: the Event Book&#x27;s session was not read." in h


def test_with_no_portfolio_every_book_left_out_is_named(snap, monkeypatch):
    """Release-check review of b76a7f4: one book unreadable and the others not yet closed named only the
    unreadable one."""
    monkeypatch.setattr(B, "RECORD_START", "2026-11-24")
    book(snap, "cef")["official"] = {"UNMEASURED": "eod_equity.csv: read failed"}
    h = page(snap).split("<h2>Portfolio</h2>", 1)[1].split("</section>", 1)[0]
    assert "Not included: Fixed Income Book" in h
    assert "Equity Cross-Asset Book not included: its first session from 24 Nov 2026 has no reading after the close yet" in h
    assert "Event Book not included: its first session from 24 Nov 2026 has no reading after the close yet" in h


def test_the_positioning_is_detailed_in_aggregates(snap):
    """Team lead, 2026-11-24: "the position could also be more detailed". A table by book; the core books'
    exposure by fund group and concentration from their risk reports; the event book's capital and names
    by strategy; never a holding."""
    h = page(snap)
    pos = h.split("<h2>Positioning</h2>", 1)[1].split("</section>", 1)[0]
    for head in ("Capital", "Long", "Short", "Gross", "Net", "Largest position", "Top 3"):
        assert f">{head}</th>" in pos, head
    for title in ("Fixed Income Book: exposure by fund group", "Equity Cross-Asset Book: exposure by fund group",
                  "Event Book: P&amp;L by strategy at IBKR since", "Concentration, share of gross"):
        assert title in pos, title
    ev_row = pos.split("Event Book</td>", 1)[1].split("</tr>", 1)[0]
    assert ev_row.count("no report") == 2                          # the event book has no risk report
    for sym in ("AAA", "BBB", "CCC"):
        assert sym not in pos, sym


def test_one_session_is_named_in_the_singular(snap, monkeypatch):
    """The live page read "Sharpe ratio (1 sessions)" on the record's first evening, 24 Nov 2026."""
    monkeypatch.setattr(B, "RECORD_START", "2026-11-23")
    assert B.portfolio(snap)["p"]["n"] == 1
    h = page(snap)
    assert "Sharpe ratio (1 session)" in h and not re.search(r"\b1 sessions\b", h)


def _kpis(h):
    return h.split('class="figures kpis"', 1)[1].split("</div></div></div>", 1)[0]


def test_aum_is_the_first_headline_figure_and_sums_the_books_at_the_newest_session(snap):
    """Team lead, 2026-11-24: "it should show our capital at the top (or AUM)", then "AUM"; the
    label is "Paper capital" since 2026-12-24 (team lead: "Yes, change it"). The fixture's
    newest portfolio session is 20 Nov (23 Nov is left out: the core books have no row for it), when the
    Fixed Income Book held $100,050 and the Equity Cross-Asset Book $100,300; the Event Book starts later."""
    pf = B.portfolio(snap)
    assert pf["aum"] == ("2026-11-20", 100050.0 + 100300.0)
    k = _kpis(page(snap))
    assert k.index('<div class="l">Paper capital</div>') < k.index("Return, time-weighted")
    assert '<div class="n ">$200,350</div><div class="l">Paper capital</div>' in k


def _evening_of_the_23rd(snap):
    """The 23 Nov evening: every book verified the session, the core books' official figures not yet in.
    Each core reading runs from its last official close (20 Nov): equity minus change is that close."""
    for name, eq, ch in (("cef", 100150.0, 100.0), ("c4", 100250.0, -50.0)):
        s = book(snap, name)["session"]["value"]
        s["date"] = "2026-11-23"
        s["equity_snapshot"]["equity"], s["equity_snapshot"]["change_usd"] = eq, ch
    return snap


def test_each_evening_the_core_books_join_on_their_after_close_reading_and_say_so(snap):
    """Team lead, 2026-11-24: "why is only event pnl showing", answered "Join on reading". On the evening
    the official figures have not landed, the portfolio counts every book, the core books on their
    reading after the close, marked on the latest session's bars; nothing is left out."""
    _evening_of_the_23rd(snap)
    pf = B.portfolio(snap)
    assert pf["left"] == 0 and pf["dated"][-1] == ("2026-11-23", pytest.approx((100 - 50 + 10) / (100050 + 100300 + 100000)), 60.0)
    assert {x["b"]["name"]: x["pending"] for x in pf["books"]} == {"cef": "2026-11-23", "c4": "2026-11-23", "events": None}
    assert pf["aum"] == ("2026-11-23", 100150.0 + 100250.0 + 100010.0)
    h = page(snap)
    assert "left out" not in h
    # No note under the headline figures (team lead, 2026-11-24: "delete this"); the bars still mark each
    # after-close figure.
    assert "account reading" not in h and "official end-of-day history yet" not in h
    bars = h.split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    for t in ("Fixed Income Book: +$100 (after close)", "Equity Cross-Asset Book: −$50 (after close)",
              "Event Book: +$10"):
        assert t in bars, t


def test_the_official_figure_replaces_the_reading_when_it_lands(snap):
    """The next morning's rebuild: Alpaca's official 23 Nov row, not the reading, and no label."""
    _evening_of_the_23rd(snap)
    for name, eq, ch in (("cef", 100170.0, 120.0), ("c4", 100230.0, -70.0)):
        book(snap, name)["official"]["value"]["rows"].append({"date": "2026-11-23", "equity": eq, "change_usd": ch})
    pf = B.portfolio(snap)
    assert all(x["pending"] is None for x in pf["books"])
    assert pf["dated"][-1][2] == 120.0 - 70.0 + 10.0 and pf["aum"][1] == 100170.0 + 100230.0 + 100010.0
    bars = page(snap).split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    assert "Fixed Income Book: +$120<" in bars and "Fixed Income Book: +$120 (after close)" not in bars


def test_a_reading_that_does_not_follow_the_last_official_close_is_not_joined_and_is_named(snap):
    """An official day missing (20 Nov not landed): the 23 Nov reading runs from 20 Nov's close, not 19 Nov's,
    so joining it would put one session's P&L on the wrong base. It is left out and named."""
    _evening_of_the_23rd(snap)
    book(snap, "cef")["official"]["value"]["rows"].pop()            # 20 Nov's official row not landed
    pf = B.portfolio(snap)
    cef = next(x for x in pf["books"] if x["b"]["name"] == "cef")
    assert cef["pending"] is None and cef["rows"][-1]["date"] == "2026-11-19"
    assert [w for b, w in pf["unjoined"]] == [
        "its 23 Nov 2026 reading after the close does not follow its last official close (19 Nov 2026)"]
    assert "Fixed Income Book: its 23 Nov 2026 reading after the close does not follow its last official close" in page(snap)


def _same_figures(snap):
    """The portfolio's newest session read the same in the headline and in the positioning."""
    pf = B.portfolio(snap); ps = B.positioning(snap, pf)
    assert ps["total"] is not None and ps["date"] == pf["aum"][0]
    assert ps["total"]["equity"] == pytest.approx(pf["aum"][1])
    assert ps["total"]["pnl"] == pytest.approx(pf["dated"][-1][2])
    h = page(snap)
    assert h.count(B.usd(pf["aum"][1])) >= 2                   # AUM and the positioning's portfolio capital


def test_the_headline_and_the_positioning_agree_in_the_evening_and_the_next_morning(snap):
    """Team lead, 2026-11-24: "the portfolio numbers on the site also dont match and arnt uniform, we have 2
    different pnl for portfolio". In the evening every figure is the after-close reading; the next morning
    every figure is Alpaca's official one, the positioning's capital included."""
    _evening_of_the_23rd(snap)
    _same_figures(snap)
    for name, eq, ch in (("cef", 100170.0, 120.0), ("c4", 100230.0, -70.0)):
        book(snap, name)["official"]["value"]["rows"].append({"date": "2026-11-23", "equity": eq, "change_usd": ch})
    _same_figures(snap)
    cap = page(snap).split("<h2>Positioning</h2>", 1)[1].split("Equity Cross-Asset Book</td>", 1)[0]
    assert "$100,170" in cap and "$100,150" not in cap             # the official equity, not the evening reading


def test_the_headline_pnl_is_named_the_total_and_the_bars_the_latest_session(snap):
    """From the second session the record's P&L and the latest session's differ; each says which it is."""
    h = page(snap)
    assert '<div class="l">Total P&amp;L</div>' in _kpis(h) and "P&amp;L of the latest session" in h


# --------------------------------------------------- the same numbers everywhere --
# Team lead, 2026-11-24: "the performance tab should always be consistent numbers throughout (even when
# alpaca numbers replace them), always". Every state the page can be built in must show one set of figures.

def _official(snap, name, date, eq, ch):
    book(snap, name)["official"]["value"]["rows"].append({"date": date, "equity": eq, "change_usd": ch})


def _figures(h):
    """(headline AUM, headline total P&L, key-figures P&L row, positioning portfolio capital or None,
    latest-session bars {label: text}) as printed."""
    k = _kpis(h)
    aum = re.search(r'<div class="n [^"]*">([^<]+)</div><div class="l">Paper capital</div>', k).group(1)
    tot = re.search(r'<div class="n [^"]*">([^<]+)</div><div class="l">Total P&amp;L</div>', k).group(1)
    kf = h.split("Key figures", 1)[1].split("</table>", 1)[0]
    row = re.findall(r'<td class="r"><span class="[^"]*">([^<]+)</span></td>',
                     re.search(r"<tr><td>P&amp;L</td>(.*?)</tr>", kf).group(1))
    pos = h.split("<h2>Positioning</h2>", 1)[1].split("</section>", 1)[0]
    cap = re.search(r"<b>Portfolio</b></td><td class=\"r\">([^<]+)</td>", pos)
    bars = dict(t.split(": ", 1) for t in re.findall(r"<title>([^<]+)</title>",
                                                     pos.split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]))
    return aum, tot, row, cap.group(1) if cap else None, bars


def _states():
    """Every state of an evening and the next morning, built from the fixture."""
    def evening(s):
        _evening_of_the_23rd(s)

    def morning(s):
        evening(s)
        _official(s, "cef", "2026-11-23", 100170.0, 120.0)
        _official(s, "c4", "2026-11-23", 100230.0, -70.0)

    def half_morning(s):                                     # one book's official figure landed, not the other's
        evening(s)
        _official(s, "cef", "2026-11-23", 100170.0, 120.0)

    def event_official(s):                                   # the event book gains an official history
        morning(s)
        ev = book(s, "events")
        ev["official"] = {"value": {"rows": [{"date": "2026-11-20", "equity": 100000.0, "change_usd": 0.0},
                                             {"date": "2026-11-23", "equity": 100004.0, "change_usd": 4.0}]},
                          "source": "x", "read_at": "2026-11-24T08:40:00Z", "label": "broker-confirmed"}

    def event_session_unread(s):
        evening(s)
        book(s, "events")["session"] = {"UNMEASURED": "events/2026-11-23/verify.json: not JSON"}

    def core_reading_off_base(s):                            # 20 Nov's official row missing: the reading cannot join
        evening(s)
        book(s, "cef")["official"]["value"]["rows"].pop()

    def event_did_not_trade(s):                              # 27 Nov 2026's case: no verify on the record's newest day
        event_official(s)
        book(s, "events")["session"]["value"]["date"] = "2026-11-20"

    return {"evening": evening, "morning": morning, "half_morning": half_morning, "event_official": event_official,
            "event_session_unread": event_session_unread, "core_reading_off_base": core_reading_off_base,
            "event_did_not_trade": event_did_not_trade}


@pytest.mark.parametrize("state", list(_states()))
def test_every_figure_of_the_portfolio_agrees_in_every_state(snap, state):
    _states()[state](snap)
    pf = B.portfolio(snap)
    ps = B.positioning(snap, pf)
    h = page(snap)
    aum, tot, row, cap, bars = _figures(h)
    # The headline, the key figures and the P&L-by-session bars: one total.
    assert tot == B.usd(pf["p"]["pnl"], True) == row[0]
    assert pf["p"]["pnl"] == pytest.approx(sum(p for _, _, p in pf["dated"]))
    # The books' P&L sums to the portfolio's: every book counts the portfolio's sessions and no other.
    assert sum(x["p"]["pnl"] for x in pf["books"]) == pytest.approx(pf["p"]["pnl"])
    assert [B.usd(x["p"]["pnl"], True) for x in pf["books"]] == row[1:]
    # The positioning's total, when shown, is the AUM and the newest session's P&L; when not, it says why.
    if cap is None:
        assert ps["total"] is None and "No portfolio total:" in h
    else:
        assert cap == aum == B.usd(pf["aum"][1])
        assert bars["Portfolio"] == B.usd(pf["dated"][-1][2], True)
        assert ps["total"]["pnl"] == pytest.approx(sum(r["pnl"] for r in ps["rows"]))
        # The capital column sums to the AUM (team lead, 2026-11-29: "Record's newest row").
        assert ps["total"]["equity"] == pytest.approx(sum(r["equity"] for r in ps["rows"]))
    # Each book's latest-session bar is the same session's figure in its own record on the page.
    for x in pf["books"]:
        r = next((r for r in ps["rows"] if r["b"]["name"] == x["b"]["name"]), None)
        hit = r and next((t for t in x["dated"] if t[0] == r["date"]), None)
        if hit:
            assert bars[x["b"]["title"]].split(" (")[0] == B.usd(hit[2], True), (state, x["b"]["name"])


def test_the_states_cover_a_total_and_its_absence(snap):
    """The parametrised states include both a positioning total and none, so both branches are checked."""
    seen = set()
    for name, f in _states().items():
        s = json.loads(json.dumps(snap))
        f(s)
        seen.add(B.positioning(s, B.portfolio(s))["total"] is None)
    assert seen == {True, False}


# ------------------------------------------------- the latest session is the record's newest row --
# Team lead, 2026-11-29, "Record's newest row": on 27 Nov 2026 the Event Book did not trade (its plan
# refused all day), so it had no verify.json for that day, and the positioning took its P&L and capital
# from its newest verify day, 25 Nov, beside the other books' 27 Nov. Every book's latest-session P&L and
# capital are now its record's newest row; positions keep their own reading, dated when older.

NOW_25 = dt.datetime(2026, 11, 25, 13, 20, tzinfo=dt.timezone.utc)


def _did_not_trade_on_the_24th(tmp_path):
    """The exporter on the runners' file formats (dashboard/tests/synth.py; every number invented): the
    core books traded and reconciled 24 Nov; the Event Book's official history has 24 Nov, but its newest
    verify.json is 23 Nov's, because it sent nothing on 24 Nov."""
    st, sb = synth.make_state(tmp_path)
    for b, rows in (("cef", synth.CEF_EOD + [("2026-11-23", 100100.0, 50.0), ("2026-11-24", 100080.0, -20.0)]),
                    ("c4", synth.C4_EOD + [("2026-11-23", 100350.0, 50.0), ("2026-11-24", 100330.0, -20.0)])):
        (st / b / "eod_equity.csv").write_text(synth.eod(rows))
        rec = json.loads(json.dumps(synth.RECONCILE))
        rec["verdict"] = f"2026-11-24 PASS {b} traded 1 order(s), 1 filled; official PENDING"
        rec["snapshot"] = {"change_usd": -20.0, "equity": rows[-1][1], "last_equity": rows[-2][1]}
        (st / b / "2026-11-24" / "reconcile.json").write_text(json.dumps(rec))
    (st / "events" / "eod_equity.csv").write_text(synth.eod(
        [("2026-11-20", 100000.0, None), ("2026-11-23", 100010.0, 10.0), ("2026-11-24", 100004.0, -6.0)]))
    (st / "events" / "2026-11-24").mkdir()                  # the session's directory, no verify.json
    snap = E.export(st, sb, NOW_25)
    assert E.check(snap) == [], E.check(snap)
    assert book(snap, "events")["session"]["value"]["date"] == "2026-11-23"     # the defect's input
    return synth.at_ibkr(snap)


def _positioning_html(h):
    return h.split("<h2>Positioning</h2>", 1)[1].split("</section>", 1)[0]


def _capital_column(pos):
    """{book title or "Portfolio": the capital cell as printed} from the positioning table."""
    out = {}
    for tr in re.findall(r"<tr>(.*?)</tr>", pos.split("<tbody>", 1)[1].split("</tbody>", 1)[0]):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr)
        name = re.sub(r"<br>.*", "", tds[0])
        out[re.sub(r"<[^>]+>", "", name)] = tds[1]
    return out


def test_a_book_that_did_not_trade_shows_its_records_newest_row_and_its_positions_as_of(tmp_path):
    snap = _did_not_trade_on_the_24th(tmp_path)
    pf = B.portfolio(snap)
    ps = B.positioning(snap, pf)
    assert pf["aum"] == ("2026-11-24", 100080.0 + 100330.0 + 100004.0)
    # The capital column sums to the AUM: every book's capital is its record's 24 Nov row.
    assert sum(r["equity"] for r in ps["rows"]) == pytest.approx(pf["aum"][1])
    assert {r["b"]["name"]: (r["date"], r["pnl"], r["equity"], r["kind"]) for r in ps["rows"]} == {
        "cef": ("2026-11-24", -20.0, 100080.0, "official"), "c4": ("2026-11-24", -20.0, 100330.0, "official"),
        "events": ("2026-11-24", -6.0, 100004.0, "official")}
    assert {r["b"]["name"]: r["as_of"] for r in ps["rows"]} == {"cef": None, "c4": None, "events": "2026-11-23"}
    # Every record ends on 24 Nov, the portfolio's newest session: the total is shown, its P&L the
    # session's in the chart above and its capital the AUM. The positions are not summed across two days.
    assert ps["date"] == "2026-11-24" and ps["why"] is None
    assert ps["total"]["pnl"] == pytest.approx(pf["dated"][-1][2]) == pytest.approx(-46.0)
    assert ps["total"]["positions"] is None and ps["pos_why"] == "they are not all from one session"
    pos = _positioning_html(B.render(snap))
    pos = re.sub(r'<p class="scroll-cue".*?</p>', "", pos)
    assert pos.startswith('<p class="meta">After the close of 24 Nov 2026.</p>'
            '<p class="meta">Event Book: positions and exposure as of 23 Nov 2026.</p>'
            '<p class="meta">No portfolio total for positions and exposure: they are not all from one session.</p>'
            '<div class="tbl-wrap wide-tbl"')
    # Its ledger's P&L by strategy is dated too; nothing of the core books is.
    assert re.findall(r"[^>]*as of [^<]*", pos) == ["Event Book: positions and exposure as of 23 Nov 2026."]
    assert "Event Book: P&amp;L by strategy at IBKR since 23 Nov 2026, to 23 Nov 2026" in pos
    cap = _capital_column(pos)
    assert cap == {"Fixed Income Book": "$100,080", "Equity Cross-Asset Book": "$100,330", "Event Book": "$100,004",
                   "Portfolio": B.usd(pf["aum"][1])}
    assert "No portfolio total:" not in pos and "not all in the portfolio" not in pos
    bars = pos.split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    assert "<title>Event Book: −$6</title>" in bars and "+$10" not in bars
    assert "<title>Portfolio: −$46</title>" in bars


def test_a_book_with_no_record_row_is_not_measured_never_its_snapshot(snap):
    """The Event Book's daily record could not be read: its P&L and capital are not measured and the page
    says why. Its verify's account snapshot ($100,010, +$10) is not shown in their place."""
    book(snap, "events")["official"] = {"UNMEASURED": "events/eod_equity.csv: line 3: empty equity"}
    ps = B.positioning(snap, B.portfolio(snap))
    ev = next(r for r in ps["rows"] if r["b"]["name"] == "events")
    assert (ev["date"], ev["pnl"], ev["equity"]) == (None, None, None)
    assert ev["unmeasured"] == "its official history could not be read"
    pos = _positioning_html(B.render(snap))
    assert _capital_column(pos)["Event Book"] == '<span class="meta">not measured</span>'
    assert ('<p class="gap">Event Book: P&amp;L and capital not measured (its official history could not '
            'be read).</p>') in pos
    assert "$100,010" not in pos and "+$10" not in pos
    assert "Event Book:" not in pos.split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    assert ("No portfolio total: the Event Book&#x27;s P&amp;L and capital are not measured (its official "
            "history could not be read).") in pos


def test_a_book_with_no_joinable_reading_shows_its_records_newest_row(snap):
    """20 Nov's official row has not landed, so the Fixed Income Book's 23 Nov reading does not follow its
    last official close and is not joined (pending_reading). Its latest session is the record's newest
    row, 19 Nov's official +$200, never the reading's +$100; its positions, from 23 Nov, are dated."""
    _evening_of_the_23rd(snap)
    book(snap, "cef")["official"]["value"]["rows"].pop()
    ps = B.positioning(snap, B.portfolio(snap))
    cef = next(r for r in ps["rows"] if r["b"]["name"] == "cef")
    assert (cef["date"], cef["pnl"], cef["equity"]) == ("2026-11-19", 200.0, 100100.0)
    assert (cef["kind"], cef["as_of"]) == ("official", "2026-11-23")
    pos = _positioning_html(B.render(snap))
    assert ('<p class="meta">After the close of 19 Nov 2026 (Fixed Income Book) and 23 Nov 2026 '
            '(Equity Cross-Asset Book, Event Book).</p>') in pos
    bars = pos.split("P&amp;L of the latest session", 1)[1].split("</svg>", 1)[0]
    assert "<title>Fixed Income Book: +$200</title>" in bars and "+$100" not in bars
    assert '<p class="meta">Fixed Income Book: positions and exposure as of 23 Nov 2026.</p>' in pos
    assert "No portfolio total: the books&#x27; records do not end on the same session." in pos


@pytest.mark.parametrize("case", ["records_end_apart", "book_outside_the_portfolio"])
def test_the_note_gives_the_true_reason_a_total_is_withheld(snap, case):
    """The page said "the books' latest sessions are not all in the portfolio's record yet" whatever the
    reason; on 27 Nov 2026 every session was in the record and the reason was the positioning's own."""
    if case == "records_end_apart":                 # the fixture: the core records end 20 Nov, the Event Book's 23 Nov
        want = "No portfolio total: the books&#x27; records do not end on the same session."
        head = ("After the close of 20 Nov 2026 (Fixed Income Book, Equity Cross-Asset Book) and 23 Nov 2026 "
                "(Event Book).")
    else:                                            # every record ends 23 Nov; one book has not sent an order
        for name, eq, ch in (("cef", 100170.0, 120.0), ("c4", 100230.0, -70.0)):
            _official(snap, name, "2026-11-23", eq, ch)
        book(snap, "c4")["start"] = {"absent": "no session has sent an order yet"}
        want = ("No portfolio total: the Equity Cross-Asset Book is not in the portfolio&#x27;s record yet "
                "(it has not sent an order yet).")
        head = "After the close of 23 Nov 2026."
    pos = _positioning_html(B.render(snap))
    assert f'<p class="meta">{want}</p>' in pos
    assert f'<p class="meta">{head}</p>' in pos
    assert "not all in the portfolio" not in pos


def test_an_unmeasured_risk_report_is_not_measured_and_the_page_still_builds(snap):
    """2026-12-03 05:50 to 11:50: every book at IBKR, the nightly risk report UNMEASURED (it does not read the
    twin's ledger yet), its concentration None; pct(None) raised and the site stopped building."""
    for b in snap["books"]:
        if b.get("risk", {}).get("value"):
            b["risk"]["value"].update(largest_share=None, top3_share=None, gross=None, net=None, groups={})
    html = B.render(snap)
    assert "not measured" in html and "largest ·" not in html


def test_a_book_with_a_two_session_change_keeps_every_books_pnl_and_is_labelled():
    """Release check of 7ff9e28 (2026-12-23): with the Event Book's 2026-12-17 unvalued and its 12-18 change
    running from 12-16 (team lead, "Two-day change"), the site dropped the core's and C4's 12-17 P&L from
    the portfolio and from their own figures. Each book's P&L on the page must be the change in its own
    record, and the note must say that 17 Dec is counted with 18 Dec (fails on 7ff9e28: the core +200 for
    +700, C4 +100 for -900, and the note read "left out: a book has no record for it yet")."""
    def rows(eqs, skip=()):
        out, prev = [], None
        for d, e in eqs:
            if d not in skip:
                out.append({"date": d, "equity": float(e), "change_usd": None if prev is None else float(e - prev)})
                prev = e
        return out
    dates = ["2026-12-01", "2026-12-02", "2026-12-16", "2026-12-17", "2026-12-18"]
    series = {"cef": rows(zip(dates, [100000, 100010, 100100, 100600, 100700])),
              "c4": rows(zip(dates, [100000, 99990, 100050, 99050, 99100])),
              "events": rows(zip(dates, [90000, 90005, 90010, 90300, 90320]), skip={"2026-12-17"})}
    titles = {"cef": "Fixed Income Book", "c4": "Equity Cross-Asset Book", "events": "Event Book"}
    snap = {"books": [{"name": n, "title": titles[n], "session": {},
                       "official": {"value": {"rows": r, "record_source": "ibkr_twin_ledger", "since": "2026-12-02"}},
                       "start": {"value": {"first_send": "2026-12-02"}}} for n, r in series.items()]}
    pf = B.portfolio(snap)
    got = {x["b"]["name"]: x["p"]["pnl"] for x in pf["books"]}
    want = {n: r[-1]["equity"] - r[0]["equity"] for n, r in series.items()}
    assert got == pytest.approx(want) and pf["p"]["pnl"] == pytest.approx(sum(want.values()))
    assert pf["folded"] == [("2026-12-17", "2026-12-18", ("events",))] and pf["pending"] == []
    note = B.folded_notes(pf)
    assert "17 Dec 2026 is counted with 18 Dec 2026: Event Book has no value for it in its record" in note
    assert "from 17 Dec 2026 to 18 Dec 2026 is shown as one session" in note
    # The positioning's bars are each book's newest row; the portfolio's 18 Dec carries 17 Dec, so no total is
    # made (release check of 879af47: its bar read -40 beside book bars summing to +460), and the Event Book's
    # bar says it covers both sessions
    ps = B.positioning(snap, pf)
    assert ps["total"] is None and ps["date"] == "2026-12-18"
    assert ps["why"] == ("the portfolio's 18 Dec 2026 also counts 17 Dec 2026, which the Event Book had no value "
                         "for, so its P&L is not one session's")
    assert {r["b"]["name"]: r["covers"] for r in ps["rows"]} == {"cef": [], "c4": [], "events": ["2026-12-17"]}
    assert ("Event Book: its P&amp;L of 18 Dec 2026 covers 17 Dec 2026 and 18 Dec 2026; its record has no value "
            "for 17 Dec 2026.") in B.span_notes(ps)


def _ledger_rows(eqs, skip=()):
    out, prev = [], None
    for d, e in eqs:
        if d not in skip:
            out.append({"date": d, "equity": float(e), "change_usd": None if prev is None else float(e - prev)})
            prev = e
    return out


def _fold_snap(series: dict) -> dict:
    titles = {"cef": "Fixed Income Book", "c4": "Equity Cross-Asset Book", "events": "Event Book"}
    return {"books": [{"name": n, "title": titles[n], "session": {},
                       "official": {"value": {"rows": r, "record_source": "ibkr_twin_ledger", "since": "2026-12-02"}},
                       "start": {"value": {"first_send": "2026-12-02"}}} for n, r in series.items()]}


def test_a_spanning_change_names_only_the_sessions_after_the_books_previous_row():
    """Release check of 03e4149 (2026-12-23). (a) The Event Book has no 17 Dec and the core no 18 Dec: both
    fold into 21 Dec, but the Event Book's 21 Dec change is one session (its 18 Dec carried 17 Dec), so only
    the core's line is made. (b) While the other books have not written 18 Dec, both sessions are pending,
    not folded, and the Event Book's two-session 18 Dec still says so (03e4149 named 17 Dec for the Event
    Book in (a), and nothing in (b))."""
    d6 = ["2026-12-01", "2026-12-02", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"]
    a = _fold_snap({"cef": _ledger_rows(zip(d6, [100000, 100010, 100100, 100600, 100700, 100750]), skip={"2026-12-18"}),
                    "c4": _ledger_rows(zip(d6, [100000, 99990, 100050, 99050, 99100, 99000])),
                    "events": _ledger_rows(zip(d6, [90000, 90005, 90010, 90300, 90320, 90330]), skip={"2026-12-17"})})
    pf = B.portfolio(a)
    assert [(s, d) for s, d, _ in pf["folded"]] == [("2026-12-17", "2026-12-21"), ("2026-12-18", "2026-12-21")]
    ps = B.positioning(a, pf)
    assert {r["b"]["name"]: r["covers"] for r in ps["rows"]} == {"cef": ["2026-12-18"], "c4": [], "events": []}
    assert ps["total"] is None
    assert B.span_notes(ps) == ('<p class="meta">Fixed Income Book: its P&amp;L of 21 Dec 2026 covers 18 Dec 2026 '
                                'and 21 Dec 2026; its record has no value for 18 Dec 2026.</p>')
    d5 = d6[:5]
    b = _fold_snap({"cef": _ledger_rows(zip(d5[:4], [100000, 100010, 100100, 100600])),
                    "c4": _ledger_rows(zip(d5[:4], [100000, 99990, 100050, 99050])),
                    "events": _ledger_rows(zip(d5, [90000, 90005, 90010, 90300, 90320]), skip={"2026-12-17"})})
    pf = B.portfolio(b)
    assert pf["folded"] == [] and [s for s, _ in pf["pending"]] == ["2026-12-17", "2026-12-18"]
    ps = B.positioning(b, pf)
    assert {r["b"]["name"]: r["covers"] for r in ps["rows"]} == {"cef": [], "c4": [], "events": ["2026-12-17"]}
    assert "Event Book: its P&amp;L of 18 Dec 2026 covers 17 Dec 2026 and 18 Dec 2026" in B.span_notes(ps)
