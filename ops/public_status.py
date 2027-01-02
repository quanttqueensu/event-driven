"""The public status page: is the trading machine doing its job, readable without the laptop.

    python3 -m ops.public_status write --out /srv/quantt-site     # on the VM, by quantt-site.service
    python3 -m ops.public_status check --url https://event-driven.quantt.ca/status/status.json

WHY (team lead, 2026-12-24, "how can we do that", then "Yes, build the page"). The morning health
board (ops/health_board.py) reads the VM over ssh, and the VM takes ssh only from the team lead's own
address, so with the laptop shut nobody could tell a working evening from a dead machine. This
module runs the SAME board on the VM itself and publishes a small part of its verdicts beside the
public site. The judging stays in one place: nothing here decides whether a job or a book is well.

WHAT MAY BE PUBLISHED IS A CLOSED LIST, BECAUSE THE PAGE IS PUBLIC. The board's own output has order
counts, P&L, equity, refusal texts and paths. None of it is copied. `reduce` builds a new record in
which every value is one of a few fixed words, a date, a time or a release tag, and `problems` then
refuses the whole record if it has any other key or any other kind of value: a field added to the
board can never reach the page by accident, and neither can an error text. A job this repository does
not install is counted and never named. The page's HTML is made from the checked record only.

A PAGE THAT STOPS IS A FAULT, AND THE READER DECIDES THAT. A dead machine cannot write that it is
dead. So when the board cannot be read or the record is refused, nothing is written and the old page
ages; `check` calls anything older than STALE_MINUTES a failure, as the page tells a person to do.
The unit runs this step before the site's build, so a build that fails does not stop the status, and
the age of the site's newest build is judged here (a unit cannot report on its own run).

READ ONLY ON EVERY TRADING RECORD. The unit has no network, cannot gain privileges and can write only
under the site's root (dashboard/deploy/install_site_vm.sh). The board's script says `sudo` before each
read because over ssh the records are another user's; here the reader IS that user, so `sudo` is
replaced by a shell function that runs the command as it is. What quantt cannot read stays
unmeasured. No path from here sends, changes or cancels an order, or arms anything.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.request
from html import escape
from pathlib import Path

from ops import daily_page as dp
from ops import health_board as hb
from quantt.twin import config

SCHEMA = 1
STALE_MINUTES = 45                  # the unit runs every 30 minutes; one run and a half is a missed one
SUDO_IS_ME = 'sudo() { while :; do case "$1" in -n) shift ;; -u) shift 2 ;; *) break ;; esac; done; "$@"; }\n'

ANSWER = {hb.PASS: "yes", hb.OK: "yes", hb.WATCH: "check", hb.PENDING: "waiting", hb.ROUTINE: "waiting",
          hb.FAIL: "no", hb.MISSED: "no", hb.KNOWN_V: "no", hb.UNMEASURED: "unknown"}
JOB = {hb.PASS: "on_time", hb.OK: "on_time", hb.ROUTINE: "on_time", hb.WATCH: "check", hb.PENDING: "waiting",
       hb.MISSED: "late", hb.FAIL: "failed", hb.KNOWN_V: "failed", hb.UNMEASURED: "unknown"}
ANSWERS, JOB_STATES = tuple(dict.fromkeys(ANSWER.values())), tuple(dict.fromkeys(JOB.values()))
SENT = (*ANSWERS, "none")           # "none": the send looked and no book had anything to change
SENDING = ("on", "off", "unknown")
OVERALL = ("ok", "look", "attention")
CLONES = {"books": "/home/quantt/prod/quantt-alpaca", "twin": "/home/quantt/prod/quantt-twin",
          "site": "/home/quantt/site/quantt-alpaca"}
SITE_JOB = "quantt-site"
# The names that may be printed: jobs this repository installs, so already public in it.
JOBS = tuple(sorted({t[:-len(".timer")] for t in hb.EXPECTED_TIMERS} | {u[:-len(".service")] for u in hb.ALWAYS_ON}))
TITLES = {"cef": "Core", "c4": "C4", "events": "Events"}

DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")          # [0-9], not \d, which also takes other scripts' digits
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
TAG = re.compile(r"release-[0-9]{8}-[0-9]{1,3}")


class StatusError(RuntimeError):
    """No status can be written, or the one read is not to be trusted. Never carries what was refused."""


# ------------------------------------------------------------------ on the VM: read, reduce, refuse, write

def read_here(script: str, run=None, timeout: float = 120) -> str:
    """The board's script, run on this machine as this user."""
    if run is None:
        from ops import netguard
        if netguard.is_active():
            raise StatusError("netguard is active in this process (a test run): pass a fake `run`")
    r = (run or subprocess.run)(["sh"], input=SUDO_IS_ME + script, capture_output=True, text=True, timeout=timeout)
    if dp.DONE not in r.stdout.splitlines():
        raise StatusError(f"the board's script exited {r.returncode} and its reply was cut short")
    return r.stdout


def site_built_at(site_root: Path):
    """When the newest site build was made (its directory's name), or None when that cannot be read."""
    try:
        name = os.path.basename(os.readlink(site_root / "current"))
        return dt.datetime.strptime(name, "%Y%m%dT%H%M%S%fZ").replace(tzinfo=dt.timezone.utc)
    except (OSError, ValueError):
        return None


def sent_next(board: dict, got: dict, now: dt.datetime) -> str:
    """Did the coming session's set go? The board judges a session after its verify (18:00), which is
    too late to learn that nothing was sent. The twin's STARTED record is written before its first order."""
    if "units" not in got:
        return "unknown"
    if f"twin_started_{board['d1']}" in got:
        return "yes"
    if f"twin_done_{board['d1']}" in got:
        return "none"
    day = dt.date.fromisoformat(board["d1"])
    try:
        close = config.close_et(day, config.expected_close(day))
    except (LookupError, ValueError):               # a year with no early-close list: when it was due is not known
        return "unknown"
    return "no" if now >= close else "waiting"


def reduce(board: dict, got: dict, now: dt.datetime, site_at) -> dict:
    """The record to publish: fixed words, dates, times and tags, built new. No text of the board's is copied."""
    fresh = dt.timedelta(minutes=STALE_MINUTES)
    jobs = {n: JOB[board["jobs"][n + ".service"]["verdict"]] if n + ".service" in board["jobs"] else "unknown" for n in JOBS}
    # quantt-site is running while this reads it, so its own state says nothing: its last build does.
    jobs[SITE_JOB] = "unknown" if site_at is None else "on_time" if now - site_at <= fresh else "late"
    others = [s["verdict"] for n, s in board["jobs"].items() if n[:-len(".service")] not in JOBS]
    arm, gw = board["arming"]["twin"], board["twin"]["gateway"]["verdict"]
    sending = "unknown" if arm["verdict"] == hb.UNMEASURED else "on" if arm["verdict"] == hb.PASS else "off"
    step = lambda b, k: ANSWER[(board["books"][b]["steps"].get(k) or {"verdict": hb.UNMEASURED})["verdict"]]
    tag = lambda d: t if (t := (board["clones"].get(d) or {}).get("tag")) and TAG.fullmatch(t) else None
    books_on = {b: "unknown" if (a := board["arming"][b])["verdict"] == hb.UNMEASURED else
                "on" if a["verdict"] == hb.PASS else "off" for b in hb.BOOKS}
    releases = {k: tag(d) for k, d in CLONES.items()}
    last = {b: {"planned": step(b, "plan"), "sent": step(b, "sent"), "booked": step(b, "booked")} for b in hb.BOOKS}
    planned = {b: ANSWER[board["next"][b]["verdict"]] for b in hb.BOOKS}
    nxt = sent_next(board, got, now)
    # THE HEADLINE MAY NEVER BE BETTER THAN A LINE UNDER IT (review, 2026-12-24: it read "All well" above
    # "Orders sent: No"). The board's CLEAR lets a WATCH through, so every word published is judged again.
    shown = {sending, *books_on.values(), ANSWER[gw], ANSWER[board["twin"]["unbooked"]["verdict"]], *jobs.values(),
             *planned.values(), nxt, *(w for ks in last.values() for w in ks.values())}
    bad = board["verdict"] != "CLEAR" or bool({"no", "off", "unknown", "late", "failed"} & shown)
    look = "check" in shown or board["counts"][hb.WATCH] or None in releases.values()
    return {
        "schema": SCHEMA,
        "written_at": now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stale_after_minutes": STALE_MINUTES,
        "overall": "attention" if bad else "look" if look else "ok",
        "sending": sending,
        "books_on": books_on,
        "broker_login": ANSWER[gw],
        "every_session_booked": ANSWER[board["twin"]["unbooked"]["verdict"]],
        "releases": releases,
        "last_session": {"date": board["d0"], "books": last},
        "next_session": {"date": board["d1"], "sent": nxt, "planned": planned},
        "jobs": jobs,
        "other_jobs_not_well": sum(v in hb.BAD for v in others),
    }


def _one_of(*words):
    return lambda v: isinstance(v, str) and v in words


def _like(pattern, none=False):
    return lambda v: (none and v is None) or (isinstance(v, str) and bool(pattern.fullmatch(v)))


def _number(top):
    return lambda v: type(v) is int and 0 <= v <= top


SHAPE = {
    "schema": lambda v: type(v) is int and v == SCHEMA, "written_at": _like(TIME), "stale_after_minutes": _number(24 * 60),
    "overall": _one_of(*OVERALL), "sending": _one_of(*SENDING), "broker_login": _one_of(*ANSWERS),
    "every_session_booked": _one_of(*ANSWERS), "books_on": {b: _one_of(*SENDING) for b in hb.BOOKS},
    "releases": {k: _like(TAG, none=True) for k in CLONES},
    "last_session": {"date": _like(DATE), "books": {
        b: {k: _one_of(*ANSWERS) for k in ("planned", "sent", "booked")} for b in hb.BOOKS}},
    "next_session": {"date": _like(DATE), "sent": _one_of(*SENT), "planned": {b: _one_of(*ANSWERS) for b in hb.BOOKS}},
    "jobs": {n: _one_of(*JOB_STATES) for n in JOBS},
    "other_jobs_not_well": _number(999),
}


def problems(record, shape=None, at: str = "") -> list:
    """What is wrong with a record, by place and never by value: [] is the only record that may be published."""
    shape = SHAPE if shape is None else shape
    if not isinstance(shape, dict):
        return [] if shape(record) else [f"{at}: not an allowed value"]
    if not isinstance(record, dict):
        return [f"{at or 'the record'}: not an object"]
    out = [f"{at or 'the record'}: {len(set(record) - set(shape))} field(s) not on the list"] if set(record) - set(shape) else []
    out += [f"{at}{k}: missing" for k in shape if k not in record]
    for k in shape:
        if k in record:
            out += problems(record[k], shape[k], f"{at}{k}." if isinstance(shape[k], dict) else f"{at}{k}")
    return out


WORDS = {"yes": "Yes", "no": "No", "waiting": "Not due yet", "check": "Needs a look", "unknown": "Not measured", "on": "On",
         "off": "Off", "on_time": "On time", "late": "Late", "failed": "Failed", "ok": "All well",
         "none": "Nothing to send", "look": "Working, with something to look at", "attention": "Needs attention"}
GOOD, QUIET = ("yes", "on", "on_time", "ok"), ("waiting", "none")


def page(rec: dict) -> str:
    """One page with no script and its styles inside it: it must read when the site's own build is broken."""
    from dashboard.layout import fmt_date, when
    cell = lambda w: f'<td class="{"good" if w in GOOD else "quiet" if w in QUIET else "bad"}">{escape(WORDS[w])}</td>'
    row = lambda name, *w: f"<tr><th scope=row>{escape(name)}</th>{''.join(cell(x) for x in w)}</tr>"
    head = lambda *h: "<tr>" + "".join(f"<th scope=col>{escape(x)}</th>" for x in h) + "</tr>"
    last, nxt, ov = rec["last_session"], rec["next_session"], rec["overall"]
    return (
        '<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="robots" content="noindex"><title>Trading status</title><style>'
        "body{margin:0;font:16px/1.5 Helvetica,Arial,sans-serif;color:#101213;background:#fff}main{max-width:720px;margin:0 auto;padding:32px 20px}"
        "h1{font-size:28px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 8px}table{border-collapse:collapse;width:100%}"
        "th,td{text-align:left;padding:8px 12px 8px 0;border-bottom:1px solid #dfe3e8;font-weight:400}tr>th[scope=col]{color:#5b6470;font-size:14px}"
        ".good{color:#1c6b3c}.bad{color:#a3231b;font-weight:600}.quiet,.note{color:#5b6470}.big{font-size:20px;margin:16px 0 4px}"
        "</style></head><body><main>"
        f'<h1>Trading status</h1><p class="big {"good" if ov == "ok" else "quiet" if ov == "look" else "bad"}">{WORDS[ov]}</p>'
        f'<p>Written {escape(when(rec["written_at"]))}. <span class="note">A new one is written every 30 minutes. If this one is more than '
        f'{rec["stale_after_minutes"]} minutes old, treat the machine as down.</span></p>'
        f'<h2>Now</h2><table>{row("Sending orders (paper account)", rec["sending"])}{row("Logged in at the broker, when last checked", rec["broker_login"])}'
        f'{"".join(row(f"{TITLES[b]} book switched on", rec["books_on"][b]) for b in hb.BOOKS)}'
        f'{row("Every session sent is booked", rec["every_session_booked"])}</table>'
        f'<h2>Session of {fmt_date(last["date"])}</h2><table>{head("Book", "Planned", "Sent", "Booked")}'
        + "".join(row(TITLES[b], *(last["books"][b][k] for k in ("planned", "sent", "booked"))) for b in hb.BOOKS) + "</table>"
        f'<h2>Next: session of {fmt_date(nxt["date"])}</h2><table>'
        + "".join(row(f"{TITLES[b]} planned", nxt["planned"][b]) for b in hb.BOOKS) + row("Orders sent", nxt["sent"]) + "</table>"
        "<h2>Installed releases</h2><table>"
        + "".join(f"<tr><th scope=row>{escape(k.capitalize())}</th><td>{escape(v or 'Not measured')}</td></tr>" for k, v in rec["releases"].items())
        + "</table><h2>Jobs</h2><table>" + "".join(row(n.removeprefix("quantt-"), v) for n, v in rec["jobs"].items()) + "</table>"
        + (f'<p class="bad">{rec["other_jobs_not_well"]} other job(s) need attention.</p>' if rec["other_jobs_not_well"] else "")
        + "</main></body></html>\n")


def write(rec: dict, site_root: Path) -> Path:
    """Publish a checked record: each file is replaced whole, the page first, so status.json is never newer than it."""
    bad = problems(rec)
    if bad:
        raise StatusError("status refused, nothing written: " + "; ".join(bad))
    out = site_root / "status"
    out.mkdir(mode=0o755, exist_ok=True)
    for name, text in (("index.html", page(rec)), ("status.json", json.dumps(rec, indent=1) + "\n")):
        tmp = out / f".{name}.tmp"
        tmp.write_text(text, encoding="utf-8")
        os.chmod(tmp, 0o644)
        os.replace(tmp, out / name)
    return out


def record(now: dt.datetime, site_root: Path, run=None) -> dict:
    d0, d1 = hb.session_dates(now)
    raw = read_here(hb.remote_script(d0, d1), run)
    return reduce(hb.build(raw, now, d0, d1), dp.sections(raw)[0], now, site_built_at(site_root))


# ------------------------------------------------------------------ anywhere: read the page and judge it

def judge(text: str, now: dt.datetime) -> tuple:
    """(exit code, one line). 0 well or only something to look at, 1 it asks for attention, 2 stale or not to be trusted."""
    try:
        rec = json.loads(text)
    except json.JSONDecodeError:
        return 2, "the status is not JSON"
    bad = problems(rec)
    if bad:
        return 2, "the status is not in the agreed form: " + "; ".join(bad)
    age = (now - dt.datetime.strptime(rec["written_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)).total_seconds() / 60
    if not -5 <= age <= STALE_MINUTES:
        return 2, f"STALE: written {age:.0f} minutes ago; treat the machine as down until it is read another way"
    if rec["overall"] == "ok":
        return 0, f"all well, written {age:.0f} minutes ago"
    last, nxt = rec["last_session"], rec["next_session"]
    odd = [f"{n} {w}" for n, w in [
        ("sending", rec["sending"]), *((f"{b} book sending", w) for b, w in rec["books_on"].items()),
        ("broker login", rec["broker_login"]), ("every session booked", rec["every_session_booked"]),
        *((f"{last['date']} {b} {k}", w) for b, ks in last["books"].items() for k, w in ks.items()),
        *((f"{nxt['date']} {b} planned", w) for b, w in nxt["planned"].items()), (f"{nxt['date']} sent", nxt["sent"]),
        *rec["jobs"].items()] if w not in GOOD + QUIET]
    if rec["other_jobs_not_well"]:
        odd.append(f"{rec['other_jobs_not_well']} other job(s)")
    odd += [f"{k} release not read as a tag" for k, v in rec["releases"].items() if v is None]
    said = "; ".join(odd) or "a check that this page does not show (run ops.health_board)"
    return (0, f"working, written {age:.0f} minutes ago; look at: {said}") if rec["overall"] == "look" else (1, f"ATTENTION: {said}")


def fetch(url: str) -> str:
    # urllib sends its own generic name; nothing about the desk goes in the request.
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read(200_000).decode("utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="do", required=True)
    w = sub.add_parser("write", help="on the VM: publish the status beside the site")
    w.add_argument("--out", type=Path, required=True, help="the site root; status/ is made in it")
    c = sub.add_parser("check", help="anywhere: read the published status and say whether it is well")
    c.add_argument("--url", required=True)
    a = ap.parse_args(argv)
    try:
        if a.do == "write":
            print(f"published {write(record(dt.datetime.now(hb.ET), a.out), a.out)}")
            return 0
        code, line = judge(fetch(a.url), dt.datetime.now(dt.timezone.utc))
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        # A record on the machine in a form the board does not read. Its text may hold the record: type only.
        print(f"status UNMEASURED: a record could not be read ({type(e).__name__}); nothing written", file=sys.stderr)
        return 2
    except (StatusError, hb.BoardError, dp.PageError, OSError, subprocess.TimeoutExpired) as e:
        # A subprocess error prints its input, the whole script: name its type only.
        print(f"status UNMEASURED: {e if not isinstance(e, subprocess.TimeoutExpired) else 'the read did not finish in time'}", file=sys.stderr)
        return 2
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
