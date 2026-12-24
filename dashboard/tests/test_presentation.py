"""How the pages present the record (2026-12-24): what the figures leave out is said beside them, the page's
date is its data's, a phone can read every label and every column, months are marked when partial, gross and net
share a scale, the axis names more than one date, and the library is folded without losing a source.

Each behaviour here was absent before 2026-12-24; the figures themselves are pinned by test_build.py."""
import json
import re
from html import unescape
from pathlib import Path

import pytest

from dashboard import build as B, charts as C, metrics as M, site as SITE
from dashboard.fixtures import make_fixture

DASH = Path(__file__).resolve().parents[1]
CSS = (DASH / "public" / "static" / "site.css").read_text()
PHONE_CHART_PX = 350            # a 390 px screen less the page's two 20 px gutters
MIN_LABEL_PX = 11


@pytest.fixture(scope="module")
def snap():
    return json.loads(make_fixture.FIXTURE.read_text())


@pytest.fixture(scope="module")
def html(snap):
    return B.render(snap)


# ------------------------------------------------------------------ what it is --

def test_the_basis_of_the_figures_is_said_right_after_the_headline_figures(html):
    kpis = html.index('class="figures kpis"')
    basis = html.index('class="basis"')
    assert kpis < basis < html.index('class="chart-head"')            # beside the figures, not in the footer
    text = html[basis:].split("</p>", 1)[0]
    for word in ("price-only", "dividends and distributions", "owed on short positions", "borrow fees", "interest",
                 "commissions", "not included"):
        assert word in text, word


def test_the_basis_is_still_what_the_twins_ledger_does():
    """BASIS_NOTE states what the P&L of record leaves out. On the ledger's own code: a fill moves cash by
    shares times price and by nothing else, and a value is cash plus shares at the close."""
    from quantt.sleeves import ledger
    from quantt.twin import verify
    plan = type("P", (), {"slug": "s", "targets": {"AAA": -10}, "stale_sessions": 0})()
    led, _ = ledger.apply({"sleeves": {}, "session": None}, [plan], {"AAA": (-10, 50.0)}, {}, "2026-12-02")
    assert led["sleeves"]["s"]["cash"] == 500.0                                  # no commission taken off
    assert verify.slug_pnl(led, {"AAA": 40.0}) == {"s": 100.0}    # a $10 ex-date drop is a gain, whatever is owed


def test_the_page_is_titled_paper_trading_and_never_live(html, snap):
    assert "<title>Paper-trading results · " in html and "<h1>Paper-Trading Results</h1>" in html
    visible = re.sub(r"<[^>]+>", " ", html)
    assert not re.search(r"\blive (results|performance|paper)", visible, re.I)
    assert "Live performance" not in SITE.pages(snap)["index.html"]


def test_the_data_date_is_the_newest_counted_session_not_the_build_time(snap):
    s = json.loads(json.dumps(snap))
    s["exported_at_utc"] = "2026-12-28T14:50:00Z"
    h = B.render(s)
    assert "Data as of 23 Dec 2026<" in h and "Updated 28 December 2026" in h
    for b in s["books"]:                                         # one book's newest row not in yet
        if b["name"] == "c4":
            b["official"]["value"]["rows"].pop()
            b["session"] = {"UNMEASURED": "not read"}
    assert "Data as of 22 Dec 2026<" in B.render(s)
    for b in s["books"]:
        b["official"] = {"UNMEASURED": "unreadable"}
    h = B.render(s)
    assert "No session counted yet" in h and "Data as of" not in h and 'class="basis"' not in h


# ------------------------------------------------------------------ the sample --

def test_the_sample_previews_the_page_visitors_see(snap, html):
    """The old sample was the Alpaca era, whose books the page leaves out: a local build had no portfolio."""
    assert snap["synthetic"] is True and "Synthetic data: every number on this page is invented" in html
    pf = B.portfolio(snap)
    assert [x["b"]["name"] for x in pf["books"]] == ["cef", "c4", "events"] and pf["p"]["n"] == 16
    assert pf["excluded"] == pf["blocked"] == pf["unjoined"] == [] and B.positioning(snap, pf)["total"]["positions"]
    assert "Alpaca" not in html and "SYN" not in json.dumps(snap)


# ------------------------------------------------------------------ months --

def _dated(*rows):
    return list(rows)


def test_the_months_compound_to_the_headline_and_partial_ones_say_so():
    dated = _dated(("2026-12-02", 0.01, 100.0), ("2026-12-31", -0.02, -200.0), ("2027-01-04", 0.03, 300.0),
                   ("2027-01-29", 0.01, 100.0), ("2027-02-01", -0.01, -100.0))
    ms = M.monthly_record(dated, "2026-12-01")
    assert [(m["month"], m["n"], m["pnl"], m["partial"]) for m in ms] == [
        ("2026-12", 2, -100.0, True), ("2027-01", 2, 400.0, False), ("2027-02", 1, -100.0, True)]
    total = 1.0
    for m in ms:
        total *= 1.0 + m["return"]
    assert total - 1.0 == pytest.approx(M.profile(dated)["cum_return"])
    assert ms[1]["return"] == pytest.approx(1.03 * 1.01 - 1.0)
    # a record whose base is the month before holds the first month whole
    assert M.monthly_record(dated, "2026-11-30")[0]["partial"] is False
    # a session counted across a month's end leaves both months without all their own P&L
    cut = M.monthly_record(dated, "2026-11-30", [("2026-12-30", "2026-12-31", ("events",)),
                                                 ("2027-01-29", "2027-02-01", ("events",))])
    assert [m["partial"] for m in cut] == [False, True, True]
    assert M.monthly_record([], "2026-12-01") == []


def test_the_monthly_table_ends_on_the_headline_figures(snap, html):
    t = html.split("Monthly returns", 1)[1].split("</table>", 1)[0]
    pf = B.portfolio(snap)
    total = t.split("Whole record", 1)[1]
    assert B.pct(pf["p"]["cum_return"], True) in total and B.usd(pf["p"]["pnl"], True) in total
    assert 'December 2026 <span class="meta part">partial: 2 to 23 Dec</span>' in t


# ------------------------------------------------------------------ the charts --

def _svgs(h, cls):
    return re.findall(rf'<div class="chart (?:hbar )?{cls}"[^>]*>(<svg.*?</svg>)', h, re.S)


def _font(selector):
    """The font size a rule outside every media query sets for a label, in the drawing's units."""
    base = CSS.split("@media", 1)[0]
    m = re.search(re.escape(selector) + r" \{[^}]*?(\d+(?:\.\d+)?)px", base)
    return float(m.group(1))


def test_every_chart_has_a_phone_drawing_whose_labels_print_at_eleven_pixels(html):
    wide, narrow = _svgs(html, "wide"), _svgs(html, "narrow")
    assert len(narrow) == len(wide) >= 8
    sizes = {"axis": _font(".chart .axis"), "cat": _font(".chart.hbar .cat"), "val": _font(".chart.hbar .val")}
    for svg in narrow:
        w = float(re.search(r'viewBox="0 0 (\d+)', svg).group(1))
        for cls in set(re.findall(r'<text class="(\w+)"', svg)):
            assert sizes[cls] * PHONE_CHART_PX / w >= MIN_LABEL_PX, (cls, w)
    phone = CSS.split("@media (max-width: 640px) {", 1)[1].split("\n}", 1)[0]
    assert ".chart.wide, .chart.hbar.wide { display: none; }" in phone and ".chart.narrow { display: block;" in phone


def test_both_drawings_carry_the_same_figures(html):
    def series(cls):
        return [json.loads(unescape(x))["series"] for x in
                re.findall(rf'<div class="chart {cls}"[^>]*data-series="([^"]+)"', html)]
    assert series("wide") == series("narrow") and len(series("wide")) == 3
    text = lambda cls: [re.findall(r'class="(?:cat|val)"[^>]*>([^<]+)', s) for s in _svgs(html, cls)]    # noqa: E731
    assert text("wide") == text("narrow")


def test_gross_and_net_exposure_share_a_scale(snap, html):
    """Net 0.02x filled the axis beside gross 1.70x."""
    def widths(title):
        svg = html.split(title, 1)[1].split("</svg>", 1)[0]
        return [float(x) for x in re.findall(r'<rect [^>]*width="([\d.]+)"', svg)]
    rows = B.positioning(snap, B.portfolio(snap))["rows"]
    gross, net = widths("Gross exposure, x equity"), widths("Net exposure, x equity")
    for r, g, n in zip(rows, gross[1:], net[1:]):                 # the first bar is the portfolio's
        want = abs(r["pos"]["net_x"]) / r["pos"]["gross_x"]
        assert n / g == pytest.approx(want, abs=0.01), r["b"]["name"]


def _axis_dates(h):
    return re.findall(r'<text class="axis"[^>]*>(\d* ?[A-Z][a-z]{2}(?: \d{4})?)</text>', h)


def test_a_short_record_names_sessions_and_a_long_one_months():
    short = C.bar_chart([(f"2026-12-{d:02d}", 1.0) for d in range(2, 24)], "x")
    wide, phone = short.split('class="chart narrow"')
    assert _axis_dates(wide)[0] == "2 Dec 2026" and 4 <= len(_axis_dates(wide)) <= 8
    assert 3 <= len(_axis_dates(phone)) <= 4
    turn = C.bar_chart([("2026-12-30", 1.0), ("2026-12-31", 1.0), ("2027-01-04", 1.0), ("2027-01-05", 1.0)], "x")
    assert _axis_dates(turn)[:4] == ["30 Dec 2026", "31 Dec", "4 Jan 2027", "5 Jan"]
    year = [(f"2027-{m:02d}-{d:02d}", 1.0) for m in range(1, 13) for d in range(1, 22)]
    assert _axis_dates(C.bar_chart(year, "x").split('class="chart narrow"')[0]) == \
        [f"{m} 2027" for m in C.MONTHS]
    assert _axis_dates(C.bar_chart([("2026-12-02", 1.0)], "x"))[0] == "2 Dec 2026"


@pytest.mark.parametrize("hi", [1170.0, 1490.0, 999.0, 2000.0, 0.0])
def test_no_bar_is_drawn_above_the_top_gridline(hi):
    """A $1,170 bar ran above the top gridline, $1k, toward the chart's title."""
    ticks = C.nice_ticks(-1650.0, hi, 4)
    assert ticks[0] <= -1650.0 and ticks[-1] >= hi


# ------------------------------------------------------------------ tables on a phone --

def test_wide_tables_keep_their_first_column_and_say_they_scroll(html):
    for label in ("Key figures by book", "Positioning by book"):
        before, after = html.split(f'<div class="tbl-wrap wide-tbl" role="region" aria-label="{label}" tabindex="0">', 1)
        assert before.endswith("for more columns</p>") and 'class="scroll-cue"' in before[-140:], label
        assert after.startswith("<table")
    assert re.search(r"\.wide-tbl td:first-child \{ position: sticky; left: 0;", CSS)
    assert re.search(r"max-width: 1060px\) \{\s*\.scroll-cue \{ display: block;", CSS)


# ------------------------------------------------------------------ the library --

def test_the_library_is_folded_with_every_source_and_link_kept():
    lib = json.loads((DASH / "content" / "library.json").read_text())
    h = SITE.library(lib)
    folds = re.findall(r'<details class="lib-group"( open)?><summary><h2>.*?</h2></summary>(.*?)</details>', h, re.S)
    assert len(folds) == len({e["topic"] for e in lib["entries"]}) and not any(o for o, _ in folds)
    inside = "".join(b for _, b in folds)
    assert inside.count('class="lib-row"') == h.count('class="lib-row"') == len(lib["entries"])
    text = unescape(inside)
    for e in lib["entries"]:
        assert e["title"] in text
        assert not e.get("url") or f'href="{e["url"]}"' in text, e["title"]
    # each topic link lands inside its fold: a browser opens a closed <details> for a target within it
    side = re.findall(r'<a href="#([^"]+)"><span>', h)
    assert len(side) == len(folds)
    for slug, (_, body) in zip(side, folds):
        assert f'id="{slug}"' in body, slug
