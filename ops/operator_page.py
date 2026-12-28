"""The operator page: one private HTML file saying whether the desk is all right, and if not, where.

    python3 -m ops.operator_page                 # writes ~/quantt_state_view/operator.html, prints its path
    python3 -m ops.operator_page --out /some/private/dir/operator.html

WHY (docs/STANDARD.md A5.2, docs/ROADMAP.md 7.11). Nothing on this desk sends an alert (team lead,
2026-11-22 and 2026-11-25), so what a person reads is the only alarm. Until now that took three
commands, and none answered, between the send and the evening verify, "did today's orders go?": the
health board judges a session from 18:00. From 2026-12-09 to 2026-12-18 the twin sent nothing on
seven of nine sessions (EVIDENCE_LOG E-2026-12-21-01). This page judges today's set as soon as the
last send slot has passed, at the early-close times on an early close (quantt/twin/config.py
`times` and `expected_close`; no time is written here).

IT READS WITH THE READERS THERE ARE. `ops.health_board` and `ops.daily_page` each make their one
read-only ssh call and their judgements stand; this file adds today's sends and the layout. The two
calls fail separately: a side that could not be read is UNMEASURED and the other is still shown.
With neither, the page is still written, saying UNMEASURED, because an old page left in place would
go on saying what was true yesterday. No code path here sends, changes or cancels an order.

UNKNOWN IS NEVER OK AND NEVER ZERO. The page's verdict is the worst thing on it. Three things are shown
and not counted, because no operator action clears them: what the desk has not built (the events
book's risk report), blocks a risk report says it could not measure, and the report-only residual.

PRIVATE. It holds P&L and the names the board already prints, so it is written mode 0600 in a 0700
directory and refuses any path inside a git worktree (this repository is public) or under /srv (the
public site's root). Account numbers and addresses are removed from every text and everything is
escaped, since refusal texts quote brokers. The page loads nothing and runs no script.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import os
import re
import sys
import tempfile
from pathlib import Path

from ops import daily_page as dp
from ops import health_board as hb
from ops import prod_state as ps
from ops.schedule.nyse_calendar import is_trading_day, next_trading_day
from quantt.twin import config as tc

DEFAULT_OUT = Path("~/quantt_state_view/operator.html")
FORBIDDEN = (Path("/srv"),)
# A slot's run writes its first record within this; after it, no record and no running unit is no send.
START_SLACK = dt.timedelta(minutes=1)
CLOCK_SKEW = dt.timedelta(minutes=2)
FINE = (hb.PASS, hb.OK, hb.PENDING, hb.ROUTINE, hb.KNOWN_V)       # what does not need a person today
UNM = hb.UNMEASURED


class PathRefused(RuntimeError):
    """The output path is one this private page may not be written to."""


# ------------------------------------------------------------------ text

_ACCOUNT = re.compile(r"(?<![A-Za-z0-9])(?:D?[UF][A-Z]?[ -]?\d{5,}|PA[0-9A-Z]{8,})(?![A-Za-z0-9])", re.I)       # IBKR's and Alpaca paper's account numbers


def esc(x) -> str:
    """Any value as page text: account numbers, addresses and the ssh alias out, then escaped."""
    t = ps._IPV6.sub("<address>", ps._IPV4.sub("<address>", str(x)))
    return html.escape(_ACCOUNT.sub("<account>", t).replace(ps.VM_ALIAS, "the VM"), quote=True)


def usd(x) -> str:
    return UNM if x is None else f"{x:+,.2f}"


def age(then, now) -> str:
    if then is None or now is None:
        return UNM
    m = int((now - then).total_seconds() // 60)
    return "just now" if m < 1 else f"{m}m" if m < 60 else f"{m // 60}h {m % 60:02d}m" if m < 2880 else f"{m // 1440}d {m % 1440 // 60}h"


def when(x) -> str:
    """An ISO time as New York's, or UNMEASURED."""
    return UNM if x is None else f"{dt.datetime.fromisoformat(x).astimezone(hb.ET):%a %m-%d %H:%M}"


# ------------------------------------------------------------------ today's sends

def _row(who, verdict, text, planned=None, sent=None, rejected=None) -> dict:
    return {"who": who, "verdict": verdict, "text": text, "planned": planned, "sent": sent, "rejected": rejected}


def _gates(refusals) -> str:
    return ", ".join(sorted({str(r.get("gate")) if isinstance(r, dict) else str(r) for r in refusals or []})) or "no gate recorded"


def the_set(day: dt.date, got: dict, missing: dict, board: dict, now: dt.datetime) -> tuple:
    """(row, send record or None): what became of today's one netted set. The run that wrote STARTED has
    the one send.json (quantt/twin/run.py write_send_record); a run that refused is in status.json."""
    who = "whole set (IBKR twin)"
    try:
        close = tc.expected_close(day)
    except LookupError as e:
        return _row(who, UNM, str(e)), None
    t = tc.times(tc.close_et(day, close))
    first, last = t["slots"][0], t["slots"][-1]
    slots = ", ".join(f"{s:%H:%M}" for s in t["slots"])
    key = f"twin_send_{day}"
    record, why = hb._json(got, missing, key)
    started = f"twin_started_{day}" in got
    if (record is None and key not in missing) or (not started and f"twin_started_{day}" not in missing):
        return _row(who, UNM, why or "whether today's set STARTED could not be read"), None
    if record is not None:
        name = (record.get("exit") or {}).get("name")
        n, sent, rej = len(record.get("orders") or []), record.get("sent"), record.get("rejected")
        r = None if rej is None else len(rej)
        if name == "SENT" and sent is not None and r is not None and sent + r == n:
            return _row(who, hb.WATCH if r else hb.PASS, "sent" + (f"; {r} rejected at IBKR" if r else ""), n, sent, r), record
        return _row(who, hb.FAIL, f"the batch did not finish ({name}): {record.get('stopped') or 'orders are missing from its counts'}",
                    n, sent, r), None
    running = (board["_units"].get(hb.SEND_UNIT["twin"]) or {}).get("active") in ("active", "activating", "reloading")
    if started:
        return _row(who, *((hb.PENDING, "the set started and is still going out") if running or now < t["stop_batch"] else
                           (hb.FAIL, "the set STARTED and left no send record: look at IBKR before anything else"))), None
    status, swhy = hb._json(got, missing, "twin_status")
    run = (status or {}).get("last_session_send") or {}
    if run.get("session_date") == day.isoformat():
        ended, n = run.get("exit"), run.get("orders")
        if ended == "NOTHING_TO_SEND":
            return _row(who, hb.PASS, "nothing to send", 0, 0, 0), None
        if ended == "DRY":
            armed = not board["arming"]["twin"]["disarmed"] or board["alerts"]
            return _row(who, hb.FAIL if armed else hb.WATCH, f"ran DRY, nothing sent: {_gates(run.get('refusals'))}", n, 0, 0), None
        text = f"{ended} by gate {_gates(run.get('refusals'))}, nothing sent"
        if now < last + START_SLACK or running:
            return _row(who, hb.WATCH, f"{text}; the last slot is {last:%H:%M} ET", n, 0, 0), None
        return _row(who, hb.FAIL, text, n, 0, 0), None
    if now < first:
        return _row(who, hb.PENDING, f"not yet due: slots {slots} ET (close {close})"), None
    if running or now < last + START_SLACK:
        return _row(who, hb.PENDING, f"in its send window, no record yet; the last slot is {last:%H:%M} ET"), None
    if status is None:
        return _row(who, UNM, f"no set STARTED and the twin's status could not be read: {swhy}"), None
    return _row(who, hb.MISSED, f"every slot passed ({slots} ET) and no send left a record", None, 0, 0), None


def sends(day: dt.date, got: dict, missing: dict, board: dict, now: dt.datetime) -> list:
    """Today's rows: the set, then each book. IBKR gets one netted order per symbol, so a book's `sent`
    counts its planned symbols whose net order IBKR took; the rest are named as not in the set (crossed
    inside the account, or held back), never as sent."""
    whole, record = the_set(day, got, missing, board, now)
    rows = [whole]
    for b in hb.BOOKS:
        plan, why = hb._json(got, missing, f"plan_{b}_{day}")
        if plan is None:
            waiting = whole["verdict"] == hb.PENDING and f"plan_{b}_{day}" in missing
            rows.append(_row(b, hb.PENDING if waiting else UNM if f"plan_{b}_{day}" not in missing else hb.FAIL,
                             "no plan yet" if waiting else f"no plan: {why}"))
            continue
        if plan.get("status") != "decided":
            s = hb.plan_step(b, day, plan, why, now)
            late = whole["verdict"] != hb.PENDING
            rows.append(_row(b, hb.FAIL if late else s["verdict"], f"plan {plan.get('status')} by gate {_gates(plan.get('refusals'))}"))
            continue
        syms = {o.get("symbol") for o in plan.get("orders") or []}
        n = len(plan.get("orders") or [])
        if not isinstance(plan.get("broker"), dict):
            rows.append(_row(b, UNM, "this plan does not name IBKR, and this page reads only the IBKR twin's sends", n))
        elif not n:
            rows.append(_row(b, hb.PASS, "no order planned", 0, 0, 0))
        elif record is None and whole["verdict"] == hb.PASS:
            # The twin ended "nothing to send" while this book planned orders: it held the book, or the
            # orders crossed inside the account. Its status does not say which, so this is never a PASS.
            rows.append(_row(b, hb.WATCH, f"{n} planned and the twin had nothing to send: held by the twin, or crossed inside the account", n, 0, 0))
        elif record is None:
            text = whole["text"] if whole["verdict"] != hb.FAIL or whole["sent"] == 0 else "the set failed; what went for this book is not known"
            none = whole["sent"] == 0 or whole["verdict"] in (hb.PENDING, hb.MISSED)
            rows.append(_row(b, whole["verdict"], text, n, 0 if none else None, 0 if none else None))
        else:
            read = (record.get("books") or {}).get(b) or {}
            bad = {r.get("symbol") for r in record["rejected"]} & syms
            went = ({o.get("symbol") for o in record["orders"]} & syms) - bad
            rest = syms - went - bad
            # Names the twin kept out on purpose: quarantined, paid in shares, or under the events minimum.
            # A planned name in neither list netted to zero against another book's order.
            small = record.get("events_below_minimum") or []
            kept = rest & ({*(record.get("quarantine") or {}), *(record.get("stock_distributions") or {})}
                           | {x.get("symbol") if isinstance(x, dict) else x for x in small})
            if read.get("status") != "decided":
                rows.append(_row(b, hb.FAIL, f"held by the twin: {read.get('why') or 'no reason recorded'}", n, 0, 0))
            else:
                rows.append(_row(b, hb.WATCH if bad or kept or not went else hb.PASS, "sent" if went else "no order of its own in the set", n, len(went), len(bad)))
                if rest:
                    parts = ([f"{len(kept)} HELD BACK by the twin: {', '.join(sorted(kept))}"] if kept else []) + (
                        [f"{len(rest - kept)} not in the net set (crossed inside the account)"] if rest - kept else [])
                    rows[-1]["text"] += "; " + "; ".join(parts)
    return rows


# ------------------------------------------------------------------ the page's facts

def breaks(board: dict | None, page: dict | None, today: list, got: dict, missing: dict) -> list:
    """[(verdict, where, text)]: every open item, worst first."""
    # What stopped the whole set is one break, not one more for each book it stopped.
    out = [(r["verdict"], f"today / {r['who']}", r["text"]) for i, r in enumerate(today) if not i or r["text"] != today[0]["text"]]
    if board is not None:
        for b, ch in board["books"].items():
            out += [(s["verdict"], f"{b} / {k} {ch['date']}", s["text"]) for k, s in ch["steps"].items()]
        for part, label in (("next", f"next session {board['d1']}"), ("arming", "arming"), ("twin", "IBKR twin"), ("jobs", "job")):
            out += [(s["verdict"], f"{label} / {k}", s["text"]) for k, s in board[part].items()]
        v, _ = hb._json(got, missing, f"twin_verify_{board['d0']}")
        res = (v or {}).get("residues") or {}
        for k, what in (("held", "corporate-action residue(s)"), ("stock_distributions", "distribution(s) paid in shares")):
            if res.get(k):
                # A recorded one is ruled on, so it is KNOWN; one IBKR holds at another quantity fails the verify.
                out.append((hb.KNOWN_V, "IBKR twin / residue", f"{len(res[k])} {what} held outside the ledger, not valued (ops/twin/residues.json)"))
    if page is not None:
        for b in page["books"]:
            o, r = b.get("official"), b.get("risk")
            out += [(UNM, f"{b['book']} / record", u) for u in b["unmeasured"] if not u.startswith("risk report: none is built")]
            if o and o["day_change"] is None:
                out.append((UNM, f"{b['book']} / P&L", f"no P&L for the session of {o['last']}"))
            if r:
                out += [(hb.FAIL, f"{b['book']} / risk report", f"ACT: {x}") for x in r["act_lines"]]
                if r["severity"] == "WATCH":
                    out.append((hb.WATCH, f"{b['book']} / risk report", f"severity WATCH as of {r['asof']}"))
    out = [x for x in out if x[0] not in FINE or x[0] == hb.KNOWN_V]
    order = [hb.FAIL, hb.MISSED, UNM, hb.WATCH, hb.KNOWN_V]
    return sorted(out, key=lambda x: order.index(x[0]))


def facts(raw_board, raw_page, now: dt.datetime, d0: dt.date, d1: dt.date) -> dict:
    """Everything the page shows. Each raw reply is text, or the exception that says why there is none."""
    f = {"now": now, "d0": d0, "d1": d1, "board": None, "page": None, "why": [], "today": [], "day": None, "vm": None}
    got, missing = {}, {}
    if isinstance(raw_board, str):
        try:
            got, missing = dp.sections(raw_board)
            f["board"] = hb.build(raw_board, now, d0, d1)
            f["board"]["_units"] = hb.units(got.get("units", ""))
            f["vm"] = hb.vm_clock(got)
        except Exception as e:  # noqa: BLE001 -- shown and UNMEASURED; a record in a new shape must not leave yesterday's page up
            f["why"].append(f"health board: {type(e).__name__}: {e}")
    else:
        f["why"].append(f"health board: {raw_board}")
    if isinstance(raw_page, str):
        try:
            f["page"] = dp.build(raw_page)
        except Exception as e:  # noqa: BLE001 -- as above
            f["why"].append(f"accounts: {type(e).__name__}: {e}")
    else:
        f["why"].append(f"accounts: {raw_page}")
    if f["board"] is not None:
        if f["vm"] is None:
            f["why"].append("the VM's clock could not be read, so today's sends are not judged")
        else:
            f["day"] = f["vm"].astimezone(hb.ET).date()
            if abs(f["vm"] - now) > CLOCK_SKEW:
                f["why"].append(f"this machine's clock and the VM's differ by {age(min(f['vm'], now), max(f['vm'], now))}")
            if is_trading_day(f["day"]):
                try:
                    f["today"] = sends(f["day"], got, missing, f["board"], f["vm"].astimezone(hb.ET))
                except Exception as e:  # noqa: BLE001 -- as above
                    f["today"] = [_row("every book", UNM, f"today's records could not be judged: {type(e).__name__}: {e}")]
    f["breaks"] = breaks(f["board"], f["page"], f["today"], got, missing)
    f["verify"] = hb._json(got, missing, f"twin_verify_{d0}")[0]
    f["status"] = hb._json(got, missing, "twin_status")[0]
    v = hb.worst([UNM if f["why"] else hb.OK] + [x[0] for x in f["breaks"]])
    f["verdict"] = hb.OK if v in FINE else v
    return f


# ------------------------------------------------------------------ the HTML

CSS = """
:root{color-scheme:light dark;--bg:#f6f7f8;--card:#fff;--ink:#16191d;--dim:#5b636d;--line:#dde1e6;
--bad:#b3261e;--badbg:#fdeceb;--warn:#8a5300;--warnbg:#fff3dc;--ok:#1b6b3a;--okbg:#e6f4ea;--mutebg:#eceff2}
@media(prefers-color-scheme:dark){:root{--bg:#111417;--card:#1a1e23;--ink:#e8eaed;--dim:#a0a8b2;--line:#2d333a;
--bad:#ff9d94;--badbg:#43201d;--warn:#ffc56b;--warnbg:#3d2d10;--ok:#86d9a2;--okbg:#17351f;--mutebg:#262c33}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1120px;margin:0 auto;padding:20px 16px 48px}h1{font-size:15px;font-weight:600;margin:0;color:var(--dim)}
h2{font-size:17px;margin:30px 0 8px}p{margin:6px 0}.dim,small{color:var(--dim)}small{font-size:13px}
.top{border-radius:10px;padding:16px 18px;border:1px solid var(--line);background:var(--card)}
.top strong{display:block;font-size:34px;line-height:1.15;margin:4px 0}.top.bad{background:var(--badbg)}.top.bad strong{color:var(--bad)}
.top.warn{background:var(--warnbg)}.top.warn strong{color:var(--warn)}.top.ok{background:var(--okbg)}.top.ok strong{color:var(--ok)}
.alarm{margin:12px 0;padding:14px 18px;border-radius:10px;background:var(--bad);color:var(--bg);font-weight:700}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{text-align:left;vertical-align:top;padding:8px 12px;border-top:1px solid var(--line);overflow-wrap:break-word}.s{white-space:nowrap}
thead th{border-top:0;font-size:13px;font-weight:600;color:var(--dim);overflow-wrap:normal}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.v{display:inline-block;padding:1px 8px;border-radius:5px;font-size:12px;font-weight:700;background:var(--mutebg);white-space:nowrap}
.v.bad{background:var(--badbg);color:var(--bad)}.v.warn{background:var(--warnbg);color:var(--warn)}.v.ok{background:var(--okbg);color:var(--ok)}
summary{cursor:pointer;padding:8px 0;color:var(--dim)}
@media(max-width:700px){main{padding:12px 10px 40px}thead{display:none}tr{display:block;padding:8px 0;border-top:1px solid var(--line)}
tbody tr:first-child{border-top:0}td{display:flex;gap:10px;border:0;padding:3px 12px;text-align:left}td.n{text-align:left;white-space:normal}
td::before{content:attr(data-h);flex:0 0 88px;color:var(--dim);font-size:13px}td>span:not(.v){min-width:0}}
"""


def _tone(v: str) -> str:
    return "bad" if v in hb.BAD else "warn" if v == hb.WATCH else "ok" if v in (hb.PASS, hb.OK) else ""


class V(str):
    """A verdict: drawn as a labelled chip, always with its word, never by colour alone."""


class N(str):
    """A figure: right-aligned."""


def table(heads: list, rows: list) -> str:
    def cell(h, x):
        body = f'<span class="v {_tone(x)}">{esc(x)}</span>' if isinstance(x, V) else f"<span>{esc(x)}</span>"
        # A short value (a book, a date, an age) is never broken over two lines; the long texts take the rest.
        cls = " class=n" if isinstance(x, N) else " class=s" if len(x) <= 16 else ""
        return f'<td data-h="{esc(h)}"{cls}>{body}</td>'
    cls = [" class=n" if rows and isinstance(rows[0][i], N) else "" for i in range(len(heads))]
    return ("<table><thead><tr>" + "".join(f"<th{c}>{esc(h)}</th>" for h, c in zip(heads, cls)) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(cell(h, x) for h, x in zip(heads, r)) + "</tr>" for r in rows) + "</tbody></table>")


def _count(x) -> N:
    return N(UNM if x is None else x)


def _sends_html(f: dict) -> str:
    if f["board"] is None or f["day"] is None:
        return f"<p>{UNM}: the VM's records of today's sends were not read.</p>"
    if not is_trading_day(f["day"]):
        return f"<p>The market is closed on {f['day']}, so nothing is due. The next session is {next_trading_day(f['day'])}.</p>"
    # A count nobody expects yet is a dash; a count that should exist and does not is UNMEASURED.
    def num(r, k):
        return N("–") if r[k] is None and (r["verdict"] == hb.PENDING or k == "planned" and r["verdict"] in (hb.MISSED, hb.FAIL)) else _count(r[k])
    return table(["Book", "Verdict", "Planned", "Sent", "Rejected", "What happened"],
                 [[r["who"], V(r["verdict"]), num(r, "planned"), num(r, "sent"), num(r, "rejected"), r["text"]] for r in f["today"]])


def _recon_html(f: dict) -> str:
    b = f["board"]
    if b is None:
        return f"<p>{UNM}: the twin's records were not read.</p>"
    rows = [[f"{k}: ledger booked against IBKR, {c['date']}", V(c["steps"]["booked"]["verdict"]), c["steps"]["booked"]["text"]]
            for k, c in b["books"].items() if "booked" in c["steps"]]
    rows += [[f"{k}: end-of-day row, {c['date']}", V(c["steps"]["eod"]["verdict"]), c["steps"]["eod"]["text"]] for k, c in b["books"].items()]
    rows += [[label, V(b["twin"][k]["verdict"]), b["twin"][k]["text"]] for k, label in
             (("verify", "newest twin verify"), ("unbooked", "sessions sent and not booked"), ("quarantine", "quarantined names")) if k in b["twin"]]
    nlv = (f["verify"] or {}).get("net_liquidation") or {}
    r = nlv.get("residual_usd")
    tail = f"{usd(r)} USD" if r is not None else f"{UNM} (that session's verify.json says why)" if nlv else f"{UNM} (no verify record)"
    return table(["Check", "Verdict", "Detail"], rows) + \
        f"<p class=dim>IBKR's net liquidation less the ledger, {f['d0']}: {esc(tail)}. Report only, not counted in the verdict.</p>"


def _pnl_html(f: dict) -> str:
    p = f["page"]
    if p is None:
        return f"<p>{UNM}: the accounts' records were not read.</p>"
    rows, notes = [], []
    for b in [*p["books"], {"book": "all books", "official": p["combined"] if "unmeasured" not in p["combined"] else None, "all": True}]:
        o, r = b.get("official"), b.get("risk") or {}
        exp = "; ".join(r["lines"]["exposure"][:2]) if r.get("status", {}).get("exposure") not in (None, UNM) and r["lines"].get("exposure") else None
        why = p["combined"].get("unmeasured") if b.get("all") and o is None else None
        if exp is None:
            exp = f"{UNM}: " + ("no combined exposure is computed" if b.get("all") else "the risk report could not measure it" if r
                                else next((u for u in b["unmeasured"] if u.startswith("risk report")), "no risk report"))
        elif r.get("asof") and o and r["asof"] != o["last"]:
            exp += f" (as of {r['asof']})"
        rows.append([b["book"], o["last"] if o else UNM, N(usd(o["day_change"]) if o else UNM), N(usd(o["to_date"]) if o else UNM),
                     N(f"{o['drawdown']:.2%}" if o else UNM), N(f"{o['equity']:,.2f}" if o else UNM), exp + (f"; {why}" if why else "")])
        for x in r.get("lines", {}).get("drawdown", [])[:2]:
            notes.append(f"{b['book']} drawdown lines, {r['asof']}: {x}")
        gaps = sorted(k for k, s in r.get("status", {}).items() if s == UNM)
        if gaps:
            notes.append(f"{b['book']}: its risk report could not measure {', '.join(gaps)} (not counted in the verdict)")
    c = p["combined"]
    notes += [f"{x} is behind; the all-books line stops at the last session every book has" for x in c.get("behind", [])]
    notes += [f"{x} is left out of the all-books line: no readable history" for x in c.get("left_out", [])]
    return table(["Book", "Session", "Day P&L", "To date", "Drawdown", "Equity", "Exposure"], rows) \
        + "<p class=dim>US dollars, gross, paper accounts: each account's P&L of record.</p>" + "".join(f"<p class=dim>{esc(n)}</p>" for n in notes)


def _jobs_html(f: dict) -> str:
    b = f["board"]
    if b is None:
        return f"<p>{UNM}: systemd was not read.</p>"

    def rows(keep):
        return [[n[len("quantt-"):-len(".service")], V(s["verdict"]), when(s["last"]) if s["last"] else "none since boot",
                 age(dt.datetime.fromisoformat(s["last"]), f["vm"]) if s["last"] else "–",
                 "no timer" if not s["timed"] else "none: timer off" if s["next"] == "none" else "when this run ends" if s["next"] == "after this run" else when(s["next"]), s["text"]]
                for n, s in sorted(b["jobs"].items(), key=lambda x: (x[1]["verdict"] in (hb.ROUTINE, hb.KNOWN_V), x[0])) if keep(s["verdict"])]
    heads = ["Job", "Verdict", "Last run", "Age", "Next run", "Detail"]
    odd, fine = rows(lambda v: v != hb.OK), rows(lambda v: v == hb.OK)
    return (table(heads, odd) if odd else "<p>Every job ran when it was due.</p>") + \
        (f"<details{'' if odd else ' open'}><summary>{len(fine)} job(s) OK</summary>{table(heads, fine)}</details>" if fine else "")


def _release_html(f: dict) -> str:
    b = f["board"]
    if b is None:
        return f"<p>{UNM}: the clones and the arming were not read.</p>"
    arm = table(["Send unit", "Verdict", "State"], [[k, V(s["verdict"]), s["text"]] for k, s in b["arming"].items()])
    if not b["clones"]:
        return arm + f"<p>Releases {UNM}: no clone could be read.</p>"
    return arm + "<br>" + table(["Clone", "Tag now", "Its units were installed from"],
                                [["/".join(Path(d).parts[-3:]), c["tag"] or UNM, ", ".join(c["units"]) or "no release named"] for d, c in b["clones"].items()])


def render(f: dict) -> str:
    v, bad = f["verdict"], [x for x in f["breaks"] if x[0] != hb.KNOWN_V]
    say = {hb.OK: "Everything that was due happened.", hb.WATCH: "Nothing failed; something needs a look."}.get(
        v, "The desk's state could not be fully read. Do not take this as fine." if v == UNM else "Something that was due failed or did not happen.")
    board, page, st = f["board"], f["page"], f["status"] or {}
    ages = [f"VM read at {f['vm'].astimezone(hb.ET):%Y-%m-%d %H:%M} ET" if f["vm"] else f"VM {UNM}"]
    if board is not None:
        try:
            ages.append(f"twin status {age(dt.datetime.fromisoformat(st['updated_utc']), f['vm'])} old")
        except (KeyError, ValueError, TypeError):
            ages.append(f"twin status age {UNM}")
        ages.append(f"last session judged {f['d0']}")
    if page is not None:
        ages += [f"{b['book']} P&L to {b['official']['last'] if b.get('official') else UNM}" for b in page["books"]]
    out = ["<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
           "<meta name=robots content=noindex><meta name=referrer content=no-referrer>"
           "<meta http-equiv=Content-Security-Policy content=\"default-src 'none'; style-src 'unsafe-inline'\">"
           f"<title>{esc(v)} – operator page</title><style>{CSS}</style></head><body><main>",
           f"<div class='top {_tone(v)}'><h1>Operator page</h1><strong>{esc(v)}</strong><p>{esc(say)}"
           + (f" {len(bad)} open item(s)." if bad else "") + "</p>"
           f"<p><b>Measured {f['now'].astimezone(hb.ET):%A %Y-%m-%d %H:%M} ET.</b> This page does not refresh itself.</p>"
           f"<small>{esc('; '.join(ages))}</small></div>"]
    out += [f"<div class=alarm>{esc(a)}</div>" for a in (board["alerts"] if board else [])]
    out += [f"<p>{V(UNM)}: {esc(w)}</p>" for w in f["why"]]
    day = f" {f['day']}" if f["day"] else ""
    shown = f["breaks"]
    out += [f"<h2>Today's sends{esc(day)}</h2>", _sends_html(f), "<h2>Open breaks</h2>",
            table(["Verdict", "Where", "What"], [[V(a), b, c] for a, b, c in shown]) if shown else
            "<p>None.</p>" if board is not None and page is not None else f"<p>{UNM}: not everything was read.</p>",
            "<h2>Reconciliation</h2>", _recon_html(f), "<h2>P&amp;L, drawdown and exposure</h2>", _pnl_html(f),
            "<h2>Jobs</h2>", _jobs_html(f), "<h2>Releases and arming</h2>", _release_html(f), "</main></body></html>"]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ the file

def check_path(out: Path) -> Path:
    """`out`, with links resolved, or PathRefused (module docstring, PRIVATE). A directory other users can
    open is refused, not changed: it may be one other things live in."""
    out = Path(os.path.abspath(out.expanduser()))
    real = out.parent.resolve() / out.name
    for p in (out, real):
        for d in p.parents:
            if d in FORBIDDEN:
                raise PathRefused(f"{p} is under {d}, which the public site is served from")
            if os.path.lexists(d / ".git"):
                raise PathRefused(f"{p} is inside the git worktree {d}; this page is private")
    if real.is_dir():
        raise PathRefused(f"{real} is a directory")
    if real.parent.exists():
        s = real.parent.stat()
        if s.st_uid != os.getuid() or s.st_mode & 0o077:
            raise PathRefused(f"{real.parent} must be yours alone (chmod 700), it is mode {s.st_mode & 0o777:o}")
    return real


def write(real: Path, text: str) -> None:
    """Temp file beside it, fsync, rename: a reader sees the old page or the new one, never half."""
    real.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{real.name}.", dir=real.parent)       # mkstemp makes it 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, real)
    except BaseException:
        os.unlink(tmp)
        raise


def main(argv=None, run=None, now: dt.datetime | None = None) -> int:
    """0 only when the verdict is OK; 1 for any other verdict; 2 when the path is refused, before any read."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"where to write it (default {DEFAULT_OUT})")
    a = ap.parse_args(argv)
    try:
        real = check_path(a.out)
    except PathRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    now = now or dt.datetime.now(hb.ET)
    d0, d1 = hb.session_dates(now)
    raw = []
    for read in (lambda: hb.fetch(hb.remote_script(d0, d1), run=run), lambda: dp.fetch(run=run)):
        try:
            raw.append(read())
        except (hb.BoardError, dp.PageError) as e:
            raw.append(e)
    f = facts(*raw, now, d0, d1)
    write(real, render(f))
    print(f"{f['verdict']}  {real}")
    return 0 if f["verdict"] == hb.OK else 1


if __name__ == "__main__":
    sys.exit(main())
