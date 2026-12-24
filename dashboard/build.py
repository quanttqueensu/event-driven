"""The performance page (paper-trading results): every book, from one snapshot (dashboard/snapshot.py 0.2).

    python3 -m dashboard.build dashboard/fixtures/sample_snapshot.json -o /tmp/perf.html

Lucy's first draft (PR #62) set the rules this page keeps: every figure prints with its
source, read time and label; a gap prints as a gap, never as zero or blank; a snapshot
that fails validation or carries anything the README forbids is refused and no page is
written. 0.2 (team lead, 2026-11-23) widens it from one book to every active book, adds
the statistics an allocator reads (dashboard/metrics.py, the same definitions as
ops/orient.py) and puts it inside the public site's shell (dashboard/layout.py).

READ-ONLY BY CONSTRUCTION. It reads one JSON object and returns HTML. It imports only the
standard library and the dashboard package: no network, no subprocess, nothing from
quantt/ or ops/ (dashboard/tests pin that by AST).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from html import escape
from pathlib import Path

from dashboard import charts, metrics as M, snapshot as S
from dashboard.layout import (BOOK_COLOURS, COMBINED_COLOUR, fmt_short, page, page_head, pct, tone,
                              usd, when)

def fig(n: str, label: str, cls: str = "") -> str:
    return f'<div class="fig"><div class="n {cls}">{n}</div><div class="l">{label}</div></div>'


def wrap_table(table: str, label: str = "") -> str:
    """A table in its scroll box. One given a `label` is wider than a phone: its first column stays in place
    while the rest scrolls, it takes keyboard focus, and a line above it says that it scrolls (site.css shows
    that line only where the table does not fit). WHY (2026-12-24): on a phone the books' columns were cut
    off with nothing to say they were there."""
    if not label:
        return f'<div class="tbl-wrap">{table}</div>'
    return (f'<p class="scroll-cue" aria-hidden="true">Swipe the table sideways for more columns</p>'
            f'<div class="tbl-wrap wide-tbl" role="region" aria-label="{escape(label)}" tabindex="0">{table}</div>')


def tbl(head: list, rows: list, right: tuple = (), label: str = "") -> str:
    th = "".join(f'<th class="{"r" if i in right else ""}">{escape(h)}</th>' for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(f'<td class="{"r" if i in right else ""}">{c}</td>' for i, c in enumerate(row))
                   + "</tr>" for row in rows)
    return wrap_table(f'<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>', label)


PORTFOLIO_COLOUR = COMBINED_COLOUR

# THE SITE SHOWS THE RECORD AT IBKR ONLY (team lead, 2026-12-03: "make our site only ibkr pnl"). Every
# book has traded at Interactive Brokers (IBKR) paper from this session (docs/SYSTEM.md §5, 2026-11-30);
# a book's daily record is shown only when it is the IBKR twin's (`IBKR_SOURCE`), from its own first
# session there (`since`), and a book whose record there has not begun is left out and named. The
# Alpaca record before it (24 Nov to 1 Dec 2026; the portfolio's start from 2026-11-24, team lead "we
# should use today as the first day for all books") stays in each book's records and the evidence log,
# never on the page.
RECORD_START = "2026-12-02"
IBKR_SOURCE = "ibkr_twin_ledger"          # export.SOURCE_TWIN, the collector's name (pinned by a test)
NOT_AT_IBKR = "its record at Interactive Brokers (IBKR) has not begun"


def record_note(snap: dict) -> str:
    """One line under the Portfolio heading saying where the figures come from: the record at IBKR, from
    each book's first session there (export.newest_source's `since`, never a date written here). Books
    that moved on the same session share one sentence. No other source is named (team lead 2026-12-03)."""
    groups: dict = {}
    for b in snap["books"]:
        v = b["official"].get("value") or {}
        if v.get("record_source") == IBKR_SOURCE and v.get("since"):
            groups.setdefault(v["since"], []).append(b["title"])
    out = []
    for since, titles in sorted(groups.items()):
        who = "every book" if len(titles) == len(snap["books"]) else "the " + _and(titles)
        out.append(f'<p class="meta">From {fmt_short(since)} the figures for {escape(who)} are the record at '
                   f'Interactive Brokers (IBKR) paper trading: each book\'s capital plus its ledger P&amp;L at the '
                   f'official close.</p>')
    for b in snap["books"]:
        v = b["official"].get("value") or {}
        if v.get("next_from"):
            out.append(f'<p class="meta">{escape(b["title"])}: its record at Interactive Brokers (IBKR) begins '
                       f'{fmt_short(v["next_from"])}; it is shown from its first row.</p>')
    return "".join(out)


# Alpaca's equity minus its change is its close before the session (`last_equity`). On the VM's records
# that base equals the official history's last close to the cent on every session read (cef and c4,
# 19-24 Nov 2026), so anything beyond rounding means the reading does not follow that close.
BASE_TOLERANCE_USD = 0.005


def pending_reading(b: dict, rows: list) -> tuple:
    """(row, reason): the newest session's after-close account reading for a book whose official
    history has not reached it yet, as a daily row; or (None, why it cannot be used); or (None, None)
    when the official history already covers the newest session.

    WHY (team lead, 2026-11-24: "why is only event pnl showing", answered "Join on reading"): Alpaca's
    official end-of-day figures for the Fixed Income and Equity Cross-Asset books land at about 05:20
    New York time, so every evening the portfolio held only the Event Book, which has no official
    history and counts on its after-close readings. Each evening now uses every book's after-close
    reading for that session, marked "(after close)" on the latest session's bars; the morning rebuild
    replaces it with the official
    figure. The two differ: by $164 (cef) and $619 (c4) on 20 Nov 2026.

    The reading is used only when it continues the official record: its base (equity minus change)
    must be the last official close. A reading after a missing official day fails that and is named,
    never joined onto the wrong base."""
    sess = b["session"]
    if "value" not in sess:
        return None, None
    v, last = sess["value"], rows[-1]
    if v["date"] <= last["date"]:
        return None, None
    # NEVER ACROSS A CHANGE OF SOURCE (team lead 2026-12-01, "the site shows IBKR's numbers, not Alpaca's"):
    # a session read from the IBKR twin's ledger is not joined to an Alpaca record, nor the reverse. On
    # the first IBKR session the official history is still Alpaca's until the collector writes the IBKR
    # row and the sources file; the base check below would refuse it too, but by accident of the numbers.
    src, rec_src = v.get("record_source"), b["official"]["value"].get("record_source")
    if src != rec_src:
        return None, (f"its {fmt_short(v['date'])} session is read from another source than its record; it is "
                      f"shown once the record from that source is written, never joined to it")
    e = v.get("equity_snapshot") or {}
    if e.get("equity") is None or e.get("change_usd") is None:
        return None, f"its {fmt_short(v['date'])} session has no account reading after the close"
    if abs(e["equity"] - e["change_usd"] - last["equity"]) > BASE_TOLERANCE_USD:
        return None, (f"its {fmt_short(v['date'])} reading after the close does not follow its last official "
                      f"close ({fmt_short(last['date'])})")
    return {"date": v["date"], "equity": e["equity"], "change_usd": e["change_usd"]}, None


def daily_record(b: dict) -> dict:
    """A book's daily record, the one series every figure of the book is read from:
    {"rows", "kind" ("official" or "after-close"), "pending" (the joined reading or None), "unjoined" (why a
    reading could not join, or None)}; or {"blocked": why} when the record could not be read; or
    {"absent": why} when it has none yet.

    The record is the official end-of-day history (eod_equity.csv, the P&L of record) plus its newest
    session's after-close reading until the official figure lands (pending_reading), and only when it is
    the record at IBKR (team lead 2026-12-03: a book with no IBKR record is absent). WHY ONE FUNCTION (team lead, 2026-11-29, "Record's newest
    row"): the portfolio and the positioning chose a book's record apart, and the positioning took the
    Event Book's P&L and capital from its newest verify day (25 Nov 2026) while the headline took the
    record (27 Nov), so its capital column did not sum to the AUM. Both read this now. A book whose record
    cannot be read is blocked, never replaced by another reading."""
    o = b["official"]
    if "value" in o:
        # IBKR ONLY (team lead 2026-12-03): an Alpaca record, or a book whose IBKR segment has no row yet
        # (`next_from`), is not shown; the Event Book's after-close readings are its Alpaca account's.
        if o["value"].get("record_source") != IBKR_SOURCE:
            return {"absent": NOT_AT_IBKR}
        rows = o["value"]["rows"]
        pending, why = pending_reading(b, rows)
        return {"rows": rows + [pending] if pending else rows, "kind": "official", "pending": pending,
                "unjoined": why}
    if S.UNMEASURED in o:
        return {"blocked": "its official history could not be read"}
    return {"absent": NOT_AT_IBKR}


def portfolio(snap: dict) -> dict:
    """The books that trade and their composite, from RECORD_START (a book that starts later, from its
    first traded session).

    A book's daily record is its official end-of-day history, plus its newest session's after-close
    reading until the official figure for that session lands (pending_reading); or, while it has no
    official history, its after-close readings (the event book). The latest session's bars mark an
    after-close figure "(after close)"; the note that said so under the headline figures was taken off
    (team lead, 2026-11-24: "delete this"). A book that has
    not sent an order is left out and named. A book whose record could not be read is left out too,
    and named in a warning above the figures and in every label that sums the books, so the composite
    never reads as the whole without saying so. (Release-check review of 904bd35, 2026-11-24:
    withholding the whole portfolio over one book's unreadable record hid it until someone repaired
    the record.)"""
    books, excluded, blocked, unjoined = [], [], [], []
    for b in snap["books"]:
        rec, st = daily_record(b), b.get("start", {})
        if "blocked" in rec:
            blocked.append((b, rec["blocked"]))
            continue
        if "absent" in rec:
            excluded.append((b, rec["absent"]))
            continue
        rows, kind, pending = rec["rows"], rec["kind"], rec["pending"]
        if rec["unjoined"]:
            unjoined.append((b, rec["unjoined"]))
        if S.UNMEASURED in st:
            blocked.append((b, "the start of its trading could not be read"))
            continue
        if "value" not in st:
            excluded.append((b, "it has not sent an order yet"))
            continue
        first = st["value"]["first_send"]
        # From RECORD_START, or from the first send when that is later; the base is the close before.
        # A book whose record moved to IBKR starts at its first IBKR session (`since`, export.newest_source),
        # on the base row the exporter derived from that session's own row: its Alpaca rows before it are the
        # earlier record and are not joined (team lead 2026-12-01).
        since = b["official"]["value"].get("since") if kind == "official" else None
        start = max(first, RECORD_START, since or RECORD_START)
        try:
            tr = M.trading_rows(rows, start)
            dated = M.daily(tr)
        except ValueError as e:
            blocked.append((b, str(e)))
            continue
        if not dated:
            excluded.append((b, "its first traded session has no closing record yet" if start == first
                             else f"its first session from {fmt_short(start)} has no reading after the close yet"))
            continue
        books.append({"b": b, "kind": kind, "first": start, "rows": tr, "base": tr[0]["date"], "dated": dated,
                      "p": M.profile(dated), "pending": pending["date"] if pending and pending["date"] >= start else None})
    out = {"books": books, "excluded": excluded, "blocked": blocked, "unjoined": unjoined, "dated": [], "comp": [],
           "left": 0, "folded": [], "pending": [], "p": None, "base": None, "first": None, "aum": None}
    if books:
        comp, by_book, folded, pending = M.composite_by_book({x["b"]["name"]: x["rows"] for x in books})
        if comp:
            dated = [(d, r, pnl) for d, r, pnl, _, _ in comp]
            # AUM (team lead, 2026-11-24: "it should show our capital at the top (or AUM)"): the summed
            # equity of the books in the portfolio at its newest session, from the same rows as every
            # other figure, so it is official or after-close exactly as they are.
            d, active = comp[-1][0], comp[-1][4]
            aum = sum(next(r["equity"] for r in x["rows"] if r["date"] == d)
                      for x in books if x["b"]["name"] in active)
            # ONE SET OF SESSIONS (team lead, 2026-11-24: "the performance tab should always be consistent
            # numbers throughout (even when alpaca numbers replace them), always"). Every book's figures run
            # over the portfolio's counted sessions, from the composite's own per-book series, so the books'
            # P&L always sums to the portfolio's and every chart covers the same sessions. A session one
            # book has no row for is counted with the next counted session, for every book, and named in a
            # note (metrics.composite_by_book; release check of 7ff9e28, 2026-12-23: filtering each book's
            # own series dropped the core's and C4's 2026-12-17 P&L). A book with no session in the
            # portfolio yet is named, not shown.
            kept = []
            for x in books:
                own = by_book.get(x["b"]["name"], [])
                if not own:
                    excluded.append((x["b"], "its sessions are not in the portfolio yet: another book has no record for them"))
                    continue
                if len(own) != len(x["dated"]):
                    x = dict(x, dated=own, p=M.profile(own))
                kept.append(x)
            out.update(books=kept, dated=dated, comp=comp, left=len(folded) + len(pending), folded=folded,
                       pending=pending, p=M.profile(dated),
                       base=min(x["base"] for x in kept), first=min(x["first"] for x in kept), aum=(d, aum))
    return out


def folded_notes(pf: dict) -> str:
    """One line for each counted session that carries sessions a book had no value for (the team lead's
    "Two-day change", 2026-12-23: the change is labelled as covering both sessions)."""
    titles = {x["b"]["name"]: x["b"]["title"] for x in pf["books"]}
    titles.update({b["name"]: b["title"] for b, _ in pf["excluded"] + pf["blocked"]})
    groups = {}
    for s, d, names in pf.get("folded", []):
        g = groups.setdefault(d, ([], set()))
        g[0].append(s)
        g[1].update(names)
    out = []
    for d, (ss, names) in sorted(groups.items()):
        who = " and ".join(titles.get(n, n) for n in sorted(names))
        days = " and ".join(fmt_short(s) for s in ss)
        out.append(f'<p class="meta">{escape(days)} {"is" if len(ss) == 1 else "are"} counted with '
                   f'{escape(fmt_short(d))}: {escape(who)} {"has" if len(names) == 1 else "have"} no value for '
                   f'{"it" if len(ss) == 1 else "them"} in {"its" if len(names) == 1 else "their"} record, so '
                   f'every book\'s P&L from {escape(fmt_short(ss[0]))} to {escape(fmt_short(d))} is shown as one '
                   f'session.</p>')
    return "".join(out)


def _na(p: dict) -> str:
    return f'<span class="meta">needs {M.MIN_RETURNS_FOR_RATIOS} sessions, has {p["n"]}</span>'


def _num(x, p, fmt) -> str:
    return _na(p) if x is None else fmt(x)


def _ratio_s(x) -> str:
    return f"{x:.2f}".replace("-", "−")


def _sgn(x) -> str:
    return f'<span class="{tone(x)}">{pct(x, True)}</span>'


def _dated_pct(t, signed=True) -> str:
    if t is None:
        return "none"
    return f'{pct(t[1], signed)} <span class="meta">({fmt_short(t[0])})</span>'


# The key figures, one column per series: the standard return and risk measures of a fund factsheet
# (team lead, 2026-11-24: "the portfolio results is too many analytics", then "it should still
# demonstrate the live trading, risk etc. (all regular metrics) for our portfolio and books").
# metrics.profile computes more than the page shows.
STAT_GROUPS = (
    ("Return", (
        ("Sessions", lambda p: f'{p["n"]}'),
        ("Return, time-weighted", lambda p: _sgn(p["cum_return"])),
        ("Annualised return", lambda p: _num(p["ann_return"], p, _sgn)),
        ("P&L", lambda p: f'<span class="{tone(p["pnl"])}">{usd(p["pnl"], True)}</span>'),
        ("Sessions with a gain", lambda p: "none" if p["hit_rate"] is None else
         f'{pct(p["hit_rate"], dp=0)} <span class="meta">of sessions that moved</span>'),
    )),
    ("Risk", (
        ("Volatility, annualised", lambda p: _num(p["vol"], p, pct)),
        ("Sharpe ratio", lambda p: _num(p["sharpe"], p, _ratio_s)),
        ("Sortino ratio", lambda p: _num(p["sortino"], p, _ratio_s)),
        ("Maximum drawdown", lambda p: "0.00%" if p["max_drawdown_date"] is None
         else _dated_pct((p["max_drawdown_date"], p["max_drawdown"]), False)),
        ("Current drawdown", lambda p: pct(p["drawdown"])),
    )),
)


def stats_table(cols: list, first: str) -> str:
    """cols: [(title, colour, profile, its first session)]. A column that starts after `first`, the
    portfolio's start, says from when under its name, so a book that joined later is never read as
    having traded the whole period."""
    th = "".join(f'<th class="r"><span class="dot" style="background:{c}"></span>{escape(n)}'
                 + (f'<br><span class="meta">from {fmt_short(d)}</span>' if d != first else "") + '</th>'
                 for n, c, _, d in cols)
    body = []
    for group, rows in STAT_GROUPS:
        body.append(f'<tr class="grp"><td>{escape(group)}</td><td colspan="{len(cols)}"></td></tr>')
        body += [f'<tr><td>{escape(label)}</td>' + "".join(f'<td class="r">{f(p)}</td>' for _, _, p, _ in cols) + "</tr>"
                 for label, f in rows]
    return wrap_table(f'<table class="matrix stats"><thead><tr><th>Measure</th>{th}</tr></thead>'
                      f'<tbody>{"".join(body)}</tbody></table>', "Key figures by book")


# What the P&L of record leaves out, printed beside the headline figures. Read from the code on 2026-12-24:
# each book's value is cash plus shares at the official close (quantt/twin/verify.py `slug_pnl`), and
# that cash moves only by shares times price at each fill or internal cross (quantt/sleeves/ledger.py `apply`). Commissions
# are recorded beside it (verify.json `commissions`) and never taken off; no dividend, distribution (paid in
# cash or in shares), borrow fee or interest is booked. It matters: one special distribution owed on a short made
# a loss read as a gain (E-2026-12-23-12). If the ledger ever books one of these, change this sentence with it.
BASIS_NOTE = ("These results are price-only and are not total returns: dividends and distributions (received on long "
              "positions, owed on short positions), borrow fees, interest and commissions are not included.")


def monthly_table(pf: dict) -> str:
    """The portfolio's return and P&L by calendar month over the whole record, and the record's total: the
    headline figures. A month without all its sessions says so and names the sessions it has
    (metrics.monthly_record)."""
    rows = []
    for m in M.monthly_record(pf["dated"], pf["base"], pf["folded"]):
        name = dt.date.fromisoformat(m["month"] + "-01").strftime("%B %Y")
        if m["partial"]:
            d0, d1 = int(m["first"][8:]), int(m["last"][8:])         # one calendar month: its name is beside it
            mon = fmt_short(m["last"]).split()[1]
            span = f"{d0} {mon} only" if d0 == d1 else f"{d0} to {d1} {mon}"
            name += f' <span class="meta part">partial: {span}</span>'
        rows.append([name, _sgn(m["return"]), f'<span class="{tone(m["pnl"])}">{usd(m["pnl"], True)}</span>', str(m["n"])])
    p = pf["p"]
    rows.append(["<b>Whole record</b>", _sgn(p["cum_return"]),
                 f'<span class="{tone(p["pnl"])}">{usd(p["pnl"], True)}</span>', str(p["n"])])
    return '<div class="months">' + tbl(["Month", "Return", "P&L", "Sessions"], rows, right=(1, 2, 3)) + "</div>"


def newest_row(b: dict) -> tuple:
    """(row, kind, None): the newest row of a book's daily record (daily_record) and its kind, "official"
    (the P&L of record: Alpaca's end-of-day figure, or from the switch the IBKR ledger's at the official close)
    or "after-close reading"; or (None, None, why) when the book has no record
    row to read. Never a session's snapshot in its place: a book with no record row is not measured
    (team lead, 2026-11-29)."""
    rec = daily_record(b)
    if "rows" not in rec:
        return None, None, rec.get("blocked") or rec["absent"]
    if not rec["rows"]:
        return None, None, "its daily record has no row yet"
    # A joined reading is always the record's last row (daily_record appends it).
    kind = "after-close reading" if rec["kind"] == "after-close" or rec["pending"] else "official"
    return rec["rows"][-1], kind, None


def _and(parts: list) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def _no_total(rows: list, pf: dict, date) -> str | None:
    """Why the positioning has no portfolio row, the first reason that holds, or None when it can have one:
    every book has a record row with its P&L, every record ends on the same session, and that session is
    the portfolio's newest with every book in it (so its P&L is the chart's and its capital the AUM)."""
    for r in rows:
        if r["equity"] is None:
            return f"the {r['b']['title']}'s P&L and capital are not measured ({r['unmeasured']})"
    for r in rows:
        if r["pnl"] is None:
            return f"the {r['b']['title']}'s record has no P&L for {fmt_short(r['date'])}"
    if date is None:
        return "the books' records do not end on the same session"
    last = pf["comp"][-1] if pf["comp"] else None
    if last is None:
        return "the portfolio's record has no session yet"
    if last[0] != date:
        return f"the portfolio's newest session is {fmt_short(last[0])}, not {fmt_short(date)}"
    # A newest session that carries a folded one (metrics.composite_by_book) has a P&L over two sessions or
    # more, while each book's bar is its own newest row: the bars would not sum to the total (release check
    # of 879af47, 2026-12-23), so no total is made.
    titles = {r["b"]["name"]: r["b"]["title"] for r in rows}
    carried = [(s, names) for s, d, names in pf.get("folded", []) if d == last[0]]
    if carried:
        who = _and(sorted({titles.get(n, n) for _, names in carried for n in names}))
        return (f"the portfolio's {fmt_short(last[0])} also counts {_and([fmt_short(s) for s, _ in carried])}, "
                f"which the {who} had no value for, so its P&L is not one session's")
    # Every book outside the portfolio is in its excluded or blocked list, with the reason (portfolio).
    reasons = {b["name"]: w for b, w in pf["excluded"] + pf["blocked"]}
    out = [r["b"] for r in rows if r["b"]["name"] not in last[4]]
    if out:
        return "; ".join(f"the {b['title']} is not in the portfolio's record yet ({reasons[b['name']]})" for b in out)
    return None


def _no_position_total(rows: list) -> str | None:
    """Why the portfolio row has no positions or exposure, or None: every book's positions read, priced and
    from the session of its record's newest row. A sum over readings of two sessions would be a figure of
    neither, so it is not made."""
    for r in rows:
        if r["pos"] is None:
            return f"the {r['b']['title']}'s session was not read"
    for r in rows:
        if not r["priced"]:
            return f"the {r['b']['title']}'s positions could not all be priced"
    if any(r["as_of"] for r in rows):
        return "they are not all from one session"
    return None


def positioning(snap: dict, pf: dict) -> dict:
    """Each book's latest session in aggregates, and the portfolio's totals: {rows: [...], total: {...} or
    None, date: the session every book's record ends on, or None, why: why there is no total, or None,
    pos_why: why the total has no positions or exposure, or None}.

    P&L AND CAPITAL ARE THE RECORD'S NEWEST ROW (team lead, 2026-11-29: "Record's newest row"). Each book's
    latest-session P&L and capital are the newest row of its daily record (newest_row): the series the
    headline figures, the key figures and the charts use, official or after-close exactly as those are
    (team lead, 2026-11-24: "the performance tab should always be consistent numbers throughout"). They
    were the newest day with a verify or reconcile file, and on 27 Nov 2026 the Event Book, which did not
    trade that day (its plan refused), showed its 25 Nov P&L and capital beside the other books' 27 Nov,
    so the capital column did not sum to the AUM above it. A book with no record row is not measured, and
    the page says why; no session snapshot stands in for it.

    POSITIONS AND EXPOSURE KEEP THEIR OWN READING, the newest verify or reconcile day (export.session_core,
    session_sleeves). When it is not the record's newest session, the page says "positions and exposure as
    of <date>" for that book (as_of), and its exposure is the reading's own, over the equity read with
    those positions: over another session's capital it would be a ratio of two dates. On the record's
    session it is over the capital column, so the row and the total agree.

    THE TOTAL. The portfolio's row and bars are shown when every book's record ends on one session that is
    the portfolio's newest, with every book in it: its P&L is then that session's P&L in the chart above
    and its capital the AUM. Its positions and exposure are shown only when every book's are read, priced
    and from that session. Otherwise the page states the reason (_no_total, _no_position_total)."""
    rows = []
    for b in snap["books"]:
        row, kind, why = newest_row(b)
        v = b["session"].get("value")
        pos = v["positions"] if v else None
        priced = pos is not None and (not pos["n"] or (not pos["n_unpriced"] and pos["gross_x"] is not None))
        as_of = v["date"] if v and (row is None or v["date"] != row["date"]) else None
        eq = row["equity"] if row else None
        if priced and pos["n"] and eq and not as_of:
            pos = dict(pos, gross_x=pos["gross_usd"] / eq, net_x=pos["net_usd"] / eq)
        # the sessions this book's newest change also covers (team lead 2026-12-23, "Two-day change":
        # labelled as covering both): those after its previous record row and before its newest that it has
        # no row for, folded or still pending in the portfolio. Bounded by the previous row, so a session an
        # earlier change already carried is never named (release check of 03e4149).
        rec_rows = daily_record(b).get("rows") or []
        prev = rec_rows[-2]["date"] if row and len(rec_rows) > 1 else None
        gaps = [(s, names) for s, _, names in pf.get("folded", [])] + list(pf.get("pending", []))
        covers = sorted(s for s, names in gaps if prev and prev < s < row["date"] and b["name"] in names)
        rows.append({"b": b, "date": row["date"] if row else None, "pnl": row["change_usd"] if row else None,
                     "kind": kind, "equity": eq, "unmeasured": why, "pos": pos, "priced": priced, "as_of": as_of,
                     "covers": covers})
    dates = {r["date"] for r in rows if r["date"]}
    date = next(iter(dates)) if len(dates) == 1 else None
    why = _no_total(rows, pf, date) if rows else None
    total, pos_why = None, None
    if rows and why is None:
        last = pf["comp"][-1]
        total = {"pnl": last[2], "equity": pf["aum"][1], "positions": None}
        pos_why = _no_position_total(rows)
        if pos_why is None:
            eq = total["equity"]
            total["positions"] = {"gross_x": sum(r["pos"]["gross_usd"] for r in rows) / eq,
                                  "net_x": sum(r["pos"]["net_usd"] for r in rows) / eq,
                                  "n_long": sum(r["pos"]["n_long"] for r in rows),
                                  "n_short": sum(r["pos"]["n_short"] for r in rows)}
    return {"rows": rows, "total": total, "date": date, "why": why, "pos_why": pos_why}


def _x(v: float, signed: bool = False) -> str:
    return (f"{v:+.2f}x" if signed else f"{v:.2f}x").replace("-", "−")


# Display names of the event strategies and of the core books' fund groups, in the investor deck's words.
STRATEGY_NAMES = {
    "cef_exdate_after": "Fund ex-date, short after",
    "cef_exdate_before_after": "Fund ex-date, both sides",
    "units_exdate_after": "Unit ex-date, short after",
    "units_exdate_before_after": "Unit ex-date, both sides",
    "specdiv_wait": "Special dividend",
    "specdiv_wait_small": "Special dividend, small caps",
    "pead_small_long": "Earnings drift",
    "uit_termination": "Unit trust termination",
    "uit_termination_big_sale": "Unit trust termination, large sales",
}
GROUP_NAMES = {
    "hy": "High yield", "loan": "Loans", "multi": "Multi-sector", "muni": "Municipal",
    "equity_covered_call": "Covered call", "equity_domestic": "Domestic equity", "equity_sector": "Sector equity",
    "multi_asset": "Multi-asset", "preferred": "Preferred",
}


def _name(table: dict, key: str) -> str:
    return table.get(key) or key.replace("_", " ").capitalize()


def positioning_table(snap: dict, ps: dict) -> str:
    """One row per book and the portfolio: capital, positions, long and short market value, gross and net
    exposure as a multiple of equity, and the risk report's concentration (largest position and top three
    as a share of gross). Aggregates only; a figure that was not read says so."""
    nm = '<span class="meta">not measured</span>'
    rows = []
    for r in ps["rows"]:
        b, p = r["b"], r["pos"]
        risk = b.get("risk", {}).get("value") or {}
        name = (f'<span class="dot" style="background:{BOOK_COLOURS.get(b["name"], COMBINED_COLOUR)}"></span>'
                f'{escape(b["title"])}')
        cap = usd(r["equity"]) if r["equity"] is not None else nm
        if p is None:                                    # the session was not read: its positions are a gap
            cells = [nm] * 5
        else:
            long_usd = short_usd = None
            if r["priced"] and p["gross_usd"] is not None:
                long_usd, short_usd = (p["gross_usd"] + p["net_usd"]) / 2, (p["gross_usd"] - p["net_usd"]) / 2
            cells = [f'{p["n"]} <span class="meta">({p["n_long"]} long, {p["n_short"]} short)</span>' if p["n"] else "none",
                     usd(long_usd) if long_usd is not None else (nm if p["n"] else "none"),
                     usd(short_usd) if short_usd is not None else (nm if p["n"] else "none"),
                     _x(p["gross_x"]) if r["priced"] and p["n"] else (nm if p["n"] else "none"),
                     _x(p["net_x"], True) if r["priced"] and p["n"] else (nm if p["n"] else "none")]
        rows.append([name, cap, *cells,
                     # A report that could not measure (2026-12-03: every book at IBKR, whose holdings the
                     # risk report does not read yet) carries the keys with None: not measured, never a number.
                     (pct(risk["largest_share"], dp=0) if risk["largest_share"] is not None else nm)
                     if "largest_share" in risk else '<span class="meta">no report</span>',
                     (pct(risk["top3_share"], dp=0) if risk["top3_share"] is not None else nm)
                     if "top3_share" in risk else '<span class="meta">no report</span>'])
    t = ps["total"]
    if t:
        tp = t["positions"]
        if tp:
            g, n = tp["gross_x"] * t["equity"], tp["net_x"] * t["equity"]
            cells = [f'{tp["n_long"] + tp["n_short"]} <span class="meta">({tp["n_long"]} long, {tp["n_short"]} short)</span>',
                     usd((g + n) / 2), usd((g - n) / 2), _x(tp["gross_x"]), _x(tp["net_x"], True)]
        else:                                            # the note above the table says why
            cells = [""] * 5
        rows.append(["<b>Portfolio</b>", usd(t["equity"]), *cells, "", ""])
    return tbl(["Book", "Capital", "Positions", "Long", "Short", "Gross", "Net", "Largest position", "Top 3"],
               rows, right=(1, 2, 3, 4, 5, 6, 7, 8), label="Positioning by book")


def span_notes(ps: dict) -> str:
    """One line for each book whose latest-session P&L also covers sessions it had no value for."""
    return "".join(f'<p class="meta">{escape(r["b"]["title"])}: its P&amp;L of {escape(fmt_short(r["date"]))} covers '
                   f'{escape(_and([fmt_short(s) for s in r["covers"]] + [fmt_short(r["date"])]))}; its record has no '
                   f'value for {escape(_and([fmt_short(s) for s in r["covers"]]))}.</p>'
                   for r in ps["rows"] if r.get("covers"))


def positioning_section(snap: dict, pf: dict) -> str:
    """Positioning after each book's latest session (team lead, 2026-11-24: "the position could also be more
    detailed"): a table of capital, positions, long and short value, exposure and concentration; bar charts
    of each book's session P&L, positions, gross and net exposure; the core books' exposure by fund group
    (their risk reports); the event book's capital and names by strategy (its sleeve reading); and
    concentration. Books whose session could not be read are named; a book with an unpriced position has
    no exposure bar. Aggregates only, never a holding.

    The line under the heading names the session of the P&L and capital: each book's record's newest row
    (positioning). When the books' records end on different sessions it names each. A book whose positions
    are from another session gets one line, "positions and exposure as of <date>", above the table and the
    charts, which both show them (2026-11-29: the Event Book's 25 Nov positions sat under "27 Nov"); the
    event book's P&L by strategy at IBKR, the twin ledger's own reading, is dated the same way."""
    ps = positioning(snap, pf)
    colour = lambda b: BOOK_COLOURS.get(b["name"], COMBINED_COLOUR)                        # noqa: E731
    t = ps["total"]
    tp = t["positions"] if t else None
    pnl, gross, net, held = [], [], [], []
    if t:
        pnl.append(("Portfolio", PORTFOLIO_COLOUR, [(t["pnl"], 1.0)], usd(t["pnl"], True)))
    if tp:
        gross.append(("Portfolio", PORTFOLIO_COLOUR, [(tp["gross_x"], 1.0)], _x(tp["gross_x"])))
        net.append(("Portfolio", PORTFOLIO_COLOUR, [(tp["net_x"], 1.0)], _x(tp["net_x"], True)))
        held.append(("Portfolio", PORTFOLIO_COLOUR, [(tp["n_long"], 1.0), (-tp["n_short"], 0.45)],
                     f'{tp["n_long"]} long · {tp["n_short"]} short'))
    for r in ps["rows"]:
        b, p = r["b"], r["pos"]
        if r["pnl"] is not None:
            note = "" if r["kind"] == "official" else " (after close)"
            pnl.append((b["title"], colour(b), [(r["pnl"], 1.0)], usd(r["pnl"], True) + note))
        if p is None:
            continue
        if r["priced"] and p["n"]:
            gross.append((b["title"], colour(b), [(p["gross_x"], 1.0)], _x(p["gross_x"])))
            net.append((b["title"], colour(b), [(p["net_x"], 1.0)], _x(p["net_x"], True)))
        held.append((b["title"], colour(b), [(p["n_long"], 1.0), (-p["n_short"], 0.45)],
                     f'{p["n_long"]} long · {p["n_short"]} short'))
    cell = lambda title, rows, label, domain=None: (                                       # noqa: E731
        f'<div><h3 class="chart-title">{title}</h3>' + charts.hbar_chart(rows, label, domain) + '</div>')
    # Gross and net share one scale, so a small net reads as small beside its gross.
    exposure = charts.hbar_domain(gross, net)
    cells = [cell("P&amp;L of the latest session", pnl, "P&L of the latest session by book"),
             cell("Positions, long and short", held, "Long and short positions by book"),
             cell("Gross exposure, x equity", gross, "Gross exposure by book", exposure),
             cell("Net exposure, x equity", net, "Net exposure by book", exposure)]
    conc = []
    for b in snap["books"]:
        risk = b.get("risk", {}).get("value")
        if not risk:
            continue
        groups = sorted(risk.get("groups", {}).items(), key=lambda kv: -kv[1])
        if groups:
            cells.append(cell(f'{escape(b["title"])}: exposure by fund group, x equity',
                              [(_name(GROUP_NAMES, k), colour(b), [(v, 1.0)], _x(v)) for k, v in groups],
                              f"{b['title']} gross exposure by fund group"))
        if risk.get("largest_share") is not None and risk.get("top3_share") is not None:   # unmeasured: no bar
            conc.append((b["title"], colour(b), [(risk["top3_share"], 0.45), (risk["largest_share"], 1.0)],
                         f'{pct(risk["largest_share"], dp=0)} largest · {pct(risk["top3_share"], dp=0)} top 3'))
    ev = next((b for b in snap["books"] if b["name"] == "events"), None)
    ev_on_page = ev is not None and any(r["b"] is ev for r in ps["rows"])
    if ev_on_page and "value" in ev["sleeves"] and ev["sleeves"]["value"]["rows"] and ev["sleeves"]["value"].get("since"):
        # The Event Book's strategies at IBKR (export.sleeves, team lead 2026-12-03): each one's P&L since the
        # book's first session there and the names it holds, from the twin's ledger. Dated when the newest
        # booked session is not the record row's, like the positions.
        sv = ev["sleeves"]["value"]
        last = max(r["date"] for r in sv["rows"])
        strat = sorted((r for r in sv["rows"] if r["date"] == last),
                       key=lambda r: (r["pnl"] is None, -(r["pnl"] or 0.0), r["slug"]))
        ev_date = next((r["date"] for r in ps["rows"] if r["b"] is ev), None)
        names = lambda n: f'{n:.0f} {"name" if n == 1 else "names"}'                       # noqa: E731
        if strat:
            cells.append(cell(f'Event Book: P&amp;L by strategy at IBKR since {fmt_short(sv["since"])}'
                              + (f", to {fmt_short(last)}" if last != ev_date else ""),
                              [(_name(STRATEGY_NAMES, r["slug"]), colour(ev),
                                [(r["pnl"], 1.0)] if r["pnl"] is not None else [],
                                (usd(r["pnl"], True) if r["pnl"] is not None else "not measured")
                                + f' · {names(r["n_names"])}') for r in strat],
                              "Event Book P&L since its first session at IBKR, and names held, by strategy"))
    if conc:
        cells.append(cell("Concentration, share of gross", conc, "Largest position and top three as a share of gross"))
    gap_txt = "".join(f'<p class="gap">{escape(r["b"]["title"])}: P&amp;L and capital not measured '
                      f'({escape(r["unmeasured"])}).</p>' for r in ps["rows"] if r["unmeasured"])
    gap_txt += "".join(f'<p class="gap">{escape(b["title"])}: session not read.</p>'
                       for b in snap["books"] if "value" not in b["session"])
    as_of_txt = "".join(f'<p class="meta">{escape(r["b"]["title"])}: positions and exposure as of '
                        f'{fmt_short(r["as_of"])}.</p>' for r in ps["rows"] if r["as_of"])
    by_date = {}
    for r in ps["rows"]:
        if r["date"]:
            by_date.setdefault(r["date"], []).append(r["b"]["title"])
    if len(by_date) == 1:
        when_txt = fmt_short(next(iter(by_date)))
    elif by_date:
        when_txt = _and([f"{fmt_short(d)} ({', '.join(ts)})" for d, ts in sorted(by_date.items())])
    else:
        when_txt = "each book's latest session"
    note = (f'No portfolio total: {ps["why"]}' if ps["why"] else
            f'No portfolio total for positions and exposure: {ps["pos_why"]}' if ps["pos_why"] else "")
    return ('<section class="section soft"><div class="wrap">'
            f'<h2>Positioning</h2><p class="meta">After the close of {escape(when_txt)}.</p>{as_of_txt}{gap_txt}'
            + span_notes(ps)
            + (f'<p class="meta">{escape(note)}.</p>' if note else "")
            + positioning_table(snap, ps)
            + f'<div class="chart-grid">{"".join(cells)}</div></div></section>')


# The Portfolio / By book switch. Every switch on the page sets every chart (static/site.js).
SWITCH = ('<div class="view-switch" role="group" aria-label="Chart view" hidden>'
          '<button type="button" data-view="portfolio" aria-pressed="true">Portfolio</button>'
          '<button type="button" data-view="books" aria-pressed="false">By book</button></div>')


def portfolio_section(snap: dict, pf: dict) -> str:
    """Returns and risk since RECORD_START: four headline figures; the cumulative return of the portfolio
    and, on a switch, of each book; each session's P&L; the drawdown; and the overall statistics as a
    table (team lead, 2026-11-24: "graphs and bar charts demonstrate returns, risk and positioning ...
    with tables for overall stats")."""
    warn = "".join(f'<p class="gap">Not included: {escape(b["title"])} ({escape(w)}).</p>' for b, w in pf["blocked"])
    if not pf["p"]:
        # Say why there is no portfolio (release-check review of 455eff4: with every book unreadable,
        # "no traded session yet" was false and dropped the reason).
        # Release-check review of b76a7f4: with one book unreadable, the others' reasons were dropped.
        why = (warn + "".join(f'<p class="meta">{escape(b["title"])} not included: {escape(w)}.</p>'
                              for b, w in pf["excluded"]) if pf["blocked"]
               else f'<p class="meta">First figures after the close of {fmt_short(RECORD_START)}.</p>') + "".join(
            f'<p class="meta">{escape(b["title"])}: {escape(w)}.</p>' for b, w in pf["unjoined"])
        return f'<section class="section"><div class="wrap"><h2>Portfolio</h2>{record_note(snap)}{why}</div></section>'
    p = pf["p"]
    colour = lambda x: BOOK_COLOURS.get(x["b"]["name"], COMBINED_COLOUR)                    # noqa: E731
    notes = folded_notes(pf) + "".join([f'<p class="meta">{len(pf["pending"])} '
                                         f'{"session" if len(pf["pending"]) == 1 else "sessions"} left out: a book '
                                         'has no record for it yet.</p>'] if pf["pending"] else []) + "".join(
        f'<p class="meta">{escape(b["title"])} not included: {escape(w)}.</p>' for b, w in pf["excluded"]) + "".join(
        f'<p class="meta">{escape(b["title"])}: {escape(w)}.</p>' for b, w in pf["unjoined"])
    # Return and P&L are shown apart and the return is named time-weighted: on 2026-11-24 the portfolio
    # read +0.06% beside -$472, both right, because its losses fell when three books were trading and
    # its gains when one was. A reader shown "+0.06% (-$472)" would read an error.
    kpis = [fig(usd(pf["aum"][1]), "AUM"),
            fig(pct(p["cum_return"], True), "Return, time-weighted"),
            fig(usd(p["pnl"], True), "Total P&amp;L"),
            fig(_ratio_s(p["sharpe"]) if p["sharpe"] is not None else "n/a", f"Sharpe ratio ({p['n']} {'session' if p['n'] == 1 else 'sessions'})"),
            fig(pct(p["max_drawdown"]), "Maximum drawdown")]
    growth = [{"name": "Portfolio", "color": PORTFOLIO_COLOUR, "bold": True,
               "points": M.index_points(pf["dated"], pf["base"])}]
    under = [{"name": "Portfolio", "color": PORTFOLIO_COLOUR, "bold": True,
              "points": M.drawdown_index(pf["dated"], pf["base"])}]
    for x in pf["books"]:
        growth.append({"name": x["b"]["title"], "color": colour(x), "cls": "bk",
                       "points": M.index_points(x["dated"], x["base"])})
        under.append({"name": x["b"]["title"], "color": colour(x), "cls": "bk",
                      "points": M.drawdown_index(x["dated"], x["base"])})
    switch = SWITCH
    cols = [("Portfolio", PORTFOLIO_COLOUR, p, pf["first"])] + [(x["b"]["title"], colour(x), x["p"], x["first"])
                                                              for x in pf["books"]]
    return (f'<section class="section"><div class="wrap"><h2>Portfolio</h2>'
            f'{record_note(snap)}{warn}{notes}<div class="figures kpis">{"".join(kpis)}</div>'
            f'<p class="basis">{escape(BASIS_NOTE)}</p>'
            f'<div class="chart-head"><h3 class="chart-title">Returns: cumulative</h3>{switch}</div>'
            + charts.line_chart(growth, "Cumulative return of the portfolio and of each book", fmt="pct")
            + '<h3 class="chart-title">Returns: P&amp;L by session</h3>'
            + charts.bar_chart([(d, v) for d, _, v in pf["dated"]], "Portfolio P&L of each session")
            + '<h3 class="chart-title">Risk: drawdown from peak</h3>'
            + charts.line_chart(under, "Drawdown of the portfolio and of each book", fmt="pct", height=240)
            + '<h3 class="block-title">Key figures</h3>' + stats_table(cols, pf["first"])
            + '<h3 class="block-title">Monthly returns</h3>' + monthly_table(pf) + '</div></section>')


def render_body(snap: dict) -> str:
    exported = snap["exported_at_utc"]
    banner = ('<div class="wrap"><p class="gap" style="margin-top:20px">Synthetic data: every number on this page is '
              'invented for testing and is not the book.</p></div>') if snap["synthetic"] else ""
    pf = portfolio(snap)               # one computation feeds every figure on the page
    # The newest session the portfolio counts, apart from the time the page was built: a page rebuilt every
    # 30 minutes says "Updated" today while its figures can be a session or more behind.
    asof = f'Data as of {fmt_short(pf["dated"][-1][0])}' if pf["dated"] else "No session counted yet"
    head = page_head("Performance", "Paper-trading results", "Results of our three books, trading on paper.",
                     f'<p class="meta stamps"><span>{asof}</span><span>Updated {escape(when(exported))}</span></p>')
    return head + banner + portfolio_section(snap, pf) + positioning_section(snap, pf)


def render(snap: dict) -> str:
    return page("performance", "Paper-trading results", render_body(snap),
                "Paper-trading results of the Event Driven Trading team's three books.")


def check(snap: dict) -> list:
    return S.validate(snap) + S.find_private(snap)


def build(path: Path, out: Path) -> None:
    snap = json.loads(Path(path).read_text())
    problems = check(snap)
    if problems:
        raise SystemExit("snapshot refused, no page written:\n  " + "\n  ".join(problems))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(snap), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("snapshot", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("dashboard/out/performance/index.html"))
    a = ap.parse_args(argv)
    build(a.snapshot, a.out)
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
