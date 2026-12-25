"""The morning health board: one pass/fail line per book and per job, the routine non-errors explained.

    python3 -m ops.health_board                    # the last session, the next one, every job
    python3 -m ops.health_board --date 2026-12-01  # judge that session instead
    python3 -m ops.health_board --json

WHY (team lead, 2026-12-01, "sure", to "a morning health board: one pass/fail line per book and
per job, with the routine non-errors filtered out, so real problems show up at 9 a.m. and not at
night"). On 2026-12-01 `systemctl --failed` listed eight quantt units. Six were not faults: the
collectors' evening DATA INCOMPLETE (exit 5) while Alpaca's EOD point is not out yet, the sessions'
stale-NAV wait (exit 11 before 06:00, which the team lead ruled on 2026-11-24), the events book's
15:46 backup slot refusing to send a second set after the 15:41 slot sent one (rule 2's guard
doing its job), and the twin feed's known exit 11. Two were real and had gone unseen: the report
alerts' SMTP secret has not existed in the vault since that unit was installed (2026-11-18; every
HALVE/KILL e-mail since then could not have been sent), and nobody had read either among the
noise. A list where most red lines are normal teaches the reader to skip red lines.

SO IT JUDGES OUTCOMES, NOT UNIT STATES. For each book it follows the session's records: the plan
was decided, the set went (the twin's STARTED and its per-book scores, or Alpaca's verdict line
before the switch), the verify booked it with a P&L for every one of the book's slugs, and the
collector wrote the book's EOD row. A unit that systemd calls failed is ROUTINE only when a rule
below explains it from those records (the outcome it is responsible for is there, or the refusal
is the ruled wait); anything a rule does not explain is FAIL. KNOWN is a fault with an open item
(a dated entry in KNOWN below, never a hidden one): it is printed and counted, not filtered.

READ ONLY, AS ops/daily_page.py IS. One ssh call to the alias `quantt-vm` runs one fixed script,
built from the two dates being judged (checked to be ISO dates before they are put into it); it
reads `systemctl show` and files the VM already writes (`sudo -n cat`, the state directories are
another user's). No broker call, no key, no write anywhere, and no code path from here sends,
changes or cancels an order (CLAUDE.md: any monitor is read-only). It prints counts, verdicts and
refusal texts, never a position list.

NO FALLBACKS. A file that is not there is named (MISSING) and the step that needed it is FAIL or
PENDING by the clock, never assumed fine. The exit codes and the wait cutoff below are copies of
the live code's constants, each pinned to its source by ops/tests/test_health_board.py, so a
change there fails the test rather than quietly changing what this board calls routine.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

from ops import daily_page as dp
from ops import prod_state as ps
from ops.schedule.nyse_calendar import is_trading_day, next_trading_day, previous_trading_day

ET = ZoneInfo("America/New_York")
BOOKS = ("cef", "c4", "events")
SEND_UNIT = {"cef": "quantt-cef-session.service", "c4": "quantt-c4-session.service",
             "events": "quantt-events-send.service", "twin": "quantt-twin-send.service"}
STATE_ROOT = dp.STATE_ROOT
TWIN_ROOT = f"{STATE_ROOT}/twin"
TWIN_SETTINGS = "/home/quantt/prod/quantt-twin/ops/twin/ibkr_twin.json"      # the twin's own clone (install_twin_vm.sh)
TWIN_ANNOUNCED = "/home/quantt/prod/quantt-twin/ops/twin/announced_distributions.json"

# Copies of the live code's constants, pinned by ops/tests/test_health_board.py.
SESSION_EXIT_REFUSED = 11          # quantt/session/run.py EXIT_REFUSED
SLEEVES_EXIT_REFUSED = 11          # quantt/sleeves/run.py EXIT_REFUSED (the events send)
COLLECT_EXIT_INCOMPLETE = 5        # quantt/collect/collect.py EXIT_INCOMPLETE
MORNING_FROM = dt.time(6, 0)       # quantt/session/run.py MORNING_FROM: the stale-NAV wait's cutoff
# When each outcome is due (ET), from the installed timers (quantt/deploy, install_twin_vm.sh,
# install_events_vm.sh). Before its time a missing outcome is PENDING; after it, FAIL.
DUE = {"plan_core": dt.time(6, 30),     # MORNING_FROM's slot (06:00) has run; it decides on the panel as it is
       "plan_events": dt.time(12, 20),     # events plan slots 09:45-12:15 (a 15:20 slot follows)
       "verify": dt.time(18, 0),           # twin verify 17:45, Alpaca books' verify 17:30/17:35
       "eod": dt.time(9, 0)}               # the morning after: the collector's EOD row

# Faults with an open item. Printed and counted as KNOWN, never dropped. Each entry is (since, what,
# fixed): dated, saying where it is tracked, and naming when its fix was installed (ET), or None while
# none is. A run that ENDED after `fixed` ran the fixed code and is judged like any other job: its
# failure is FAIL, never KNOWN, so the board says whether the fix worked (a unit keeps its last
# result across the installer's daemon-reload, so the run before the install still reads as the
# fault it was). Delete the entry once every unit it names has run on the fix.
FEED_FIX_INSTALLED = dt.datetime(2026, 12, 2, 18, 1, tzinfo=ET)    # release-20261202-1 on the twin's clone: its installer ended 18:01:06
KNOWN = {
    "quantt-twin-feed-close.service": ("2026-11-27", "the twin's after-close market-data feed exited 11 "
                                       "(setgid) or 20 (timeout) every session; it places no order; "
                                       "fixed in release-20261202-1 (team lead 2026-12-02, 'we need to "
                                       "fix this STAT')", FEED_FIX_INSTALLED),
    "quantt-twin-feed-evening.service": ("2026-11-27", "as quantt-twin-feed-close: the same feed, "
                                         "evening run", FEED_FIX_INSTALLED),
}

# Units the team lead ruled not needed: not judged, not counted, removed in the next planned release.
RETIRED = {
    "quantt-reports-secret.service": ("2026-12-02", "the report alerts' e-mail settings; team lead: "
                                      "\"we dont need it\""),
}

ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
TS = re.compile(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2})")
RELEASE = re.compile(r"\(.*?(release-[0-9]{8}-[0-9]+)\)")
VERDICT = re.compile(r"^(\d{4}-\d{2}-\d{2}) (PASS|WATCH|FAIL) (\S+) (.*)$")

PASS, WATCH, FAIL, PENDING, ROUTINE, KNOWN_V, OK, UNMEASURED = (
    "PASS", "WATCH", "FAIL", "PENDING", "ROUTINE", "KNOWN", "OK", "UNMEASURED")
BAD = (FAIL, UNMEASURED)


class BoardError(RuntimeError):
    """The VM could not be read at all (each missing file is a named gap instead)."""


# ------------------------------------------------------------------ the dates

def session_dates(now: dt.datetime, date: dt.date | None = None) -> tuple:
    """(D0, D1): the session judged and the next one. D0 is `date` when given; else today when
    today trades and its verify is due (DUE["verify"]), else the previous trading day."""
    if date is not None:
        if not is_trading_day(date):
            raise BoardError(f"{date} is not a NYSE trading day (ops/schedule/nyse_calendar.py)")
        return date, next_trading_day(date)
    today = now.astimezone(ET).date()
    if is_trading_day(today) and now.astimezone(ET).time() >= DUE["verify"]:
        d0 = today
    else:
        d0 = previous_trading_day(today)
    return d0, next_trading_day(d0)


def at(day: dt.date, t: dt.time) -> dt.datetime:
    return dt.datetime.combine(day, t, tzinfo=ET)


# ------------------------------------------------------------------ the read

def remote_script(d0: dt.date, d1: dt.date) -> str:
    """The one read-only script. The dates are checked before they are put into it."""
    for d in (d0, d1):
        if not ISO.fullmatch(d.isoformat()):
            raise BoardError(f"{d!r} is not an ISO date")
    B, E, M, DONE = dp.BEGIN, dp.END, dp.MISSING, dp.DONE
    lines = [f"""emit() {{ if sudo -n test -r "$2"; then echo "{B}$1"; sudo -n cat "$2"; echo; echo "{E}$1"; else echo "{M}$1 $2"; fi; }}""",
             f'echo "{B}units"',
             "for u in $(systemctl list-units --all --no-legend --plain 'quantt*.service' | awk '{print $1}'); do "
             "printf '%s\\t%s\\t%s\\n' \"$u\" \"$(systemctl show -p Result -p ExecMainStatus -p ExecMainExitTimestamp "
             "-p ActiveState -p Description \"$u\" | tr '\\n' '\\t')\" "
             "\"$(systemctl show -p Environment \"$u\" | tr ' ' '\\n' | grep -o 'DRY_RUN=[^ ]*' | head -1)\"; done",
             f'echo "{E}units"',
             f'echo "{B}flags"',
             *[f'printf "%s %s %s\\n" {b} "$(sudo -n test -e {STATE_ROOT}/{b}/AUTO_ARMED && echo armed || echo no-auto-armed)" '
               f'"$(sudo -n test -e {STATE_ROOT}/{b}/HALT && echo HALT || echo no-halt)"' for b in (*BOOKS, "twin")],
             f'echo "{E}flags"',
             f'echo "{B}now"', "date -u +%Y-%m-%dT%H:%M:%SZ", f'echo "{E}now"']
    for b in BOOKS:
        for d in (d0, d1):
            lines.append(f"emit plan_{b}_{d} {STATE_ROOT}/{b}/{d}/plan.json")
        lines.append(f"emit eod_{b} {STATE_ROOT}/{b}/eod_equity.csv")
        lines.append(f"if sudo -n test -r {STATE_ROOT}/{b}/{dp.SOURCES_FILE}; then emit src_{b} "
                     f"{STATE_ROOT}/{b}/{dp.SOURCES_FILE}; fi")
        lines.append(f"""if sudo -n test -r {dp.LOG_ROOT}/{b}/{dp.VERIFY_LOG}; then echo "{B}verdict_{b}"; sudo -n grep -E '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}} (PASS|WATCH|FAIL) {b} ' {dp.LOG_ROOT}/{b}/{dp.VERIFY_LOG} | tail -n 5; echo; echo "{E}verdict_{b}"; else echo "{M}verdict_{b} {dp.LOG_ROOT}/{b}/{dp.VERIFY_LOG}"; fi""")
    lines.append(f"emit events_send_{d0} {STATE_ROOT}/events/{d0}/send.json")
    lines.append(f"emit twin_verify_{d0} {TWIN_ROOT}/{d0}/verify.json")
    lines.append(f'if sudo -n test -e {TWIN_ROOT}/{d0}/STARTED; then echo "{B}twin_started_{d0}"; echo yes; '
                 f'echo "{E}twin_started_{d0}"; else echo "{M}twin_started_{d0} {TWIN_ROOT}/{d0}/STARTED"; fi')
    lines.append(f"emit twin_status {dp.TWIN_STATUS}")
    lines.append(f"emit twin_settings {TWIN_SETTINGS}")
    lines.append(f"emit twin_announced {TWIN_ANNOUNCED}")
    lines += [f"echo {DONE}", ""]
    return "\n".join(lines)


def fetch(script: str, run=None, alias: str = ps.VM_ALIAS, timeout: float = 30) -> str:
    """The script's raw reply over one ssh call. Refuses under the test network guard unless a
    fake `run` is passed (ssh is a child process the guard cannot see; prod_state.vm)."""
    if run is None:
        from ops import netguard
        if netguard.is_active():
            raise BoardError("netguard is active in this process (a test run): no ssh to the VM; pass a fake `run`")
    run = run or subprocess.run
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={ps.SSH_CONNECT_TIMEOUT_S}", alias, "sh -s"]
    try:
        r = run(cmd, capture_output=True, text=True, timeout=timeout, input=script)
    except subprocess.TimeoutExpired:
        raise BoardError(f"ssh {alias} did not finish within {timeout}s") from None
    except OSError as e:
        raise BoardError(f"ssh {alias}: {type(e).__name__}: {e}") from None
    if r.returncode == 255:
        raise BoardError(f"ssh {alias} failed (exit 255): {ps.scrub(r.stderr)}")
    if dp.DONE not in r.stdout.splitlines():
        raise BoardError(f"ssh {alias} exited {r.returncode} and its reply was cut short: {ps.scrub(r.stderr)}")
    return r.stdout


def _json(got: dict, missing: dict, name: str):
    """(value, why): the parsed section, or None and why it is not there."""
    if name in missing:
        return None, f"MISSING {missing[name]}"
    if name not in got:
        return None, f"the reply has no section {name}"
    try:
        return json.loads(got[name]), None
    except json.JSONDecodeError as e:
        return None, f"{name} is not JSON ({e.msg})"


def _ts(text: str):
    m = TS.search(text or "")
    if not m:
        return None
    return dt.datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}").replace(tzinfo=ET)


def units(text: str) -> dict:
    """{unit: {result, status, exited, active, release, dry_run}} from the units section."""
    out = {}
    for line in (text or "").splitlines():
        parts = line.split("\t")
        if not parts or not parts[0].endswith(".service"):
            continue
        kv = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
        st = kv.get("ExecMainStatus", "")
        m = RELEASE.search(kv.get("Description", ""))
        out[parts[0]] = {"result": kv.get("Result"), "status": int(st) if st.lstrip("-").isdigit() else None,
                         "exited": _ts(kv.get("ExecMainExitTimestamp", "")), "active": kv.get("ActiveState"),
                         "release": m.group(1) if m else None, "dry_run": kv.get("DRY_RUN")}
    return out


def flags(text: str) -> dict:
    out = {}
    for line in (text or "").splitlines():
        w = line.split()
        if len(w) == 3:
            out[w[0]] = {"auto_armed": w[1] == "armed", "halt": w[2] == "HALT"}
    return out


# ------------------------------------------------------------------ the books

def _slugs(book: str, mapping: dict) -> list:
    return sorted(s for s in mapping if s == book or s.startswith(book + "/"))


def _step(verdict: str, text: str) -> dict:
    return {"verdict": verdict, "text": text}


def _by_clock(now: dt.datetime, due: dt.datetime, text: str) -> dict:
    return _step(PENDING if now < due else FAIL, text + ("" if now < due else f" (due {due:%Y-%m-%d %H:%M} ET)"))


def plan_step(book: str, day: dt.date, plan, why, now: dt.datetime) -> dict:
    """Was `day`'s plan decided? A refusal by the stale-NAV wait before its cutoff is ROUTINE."""
    due = at(day, DUE["plan_events"] if book == "events" else DUE["plan_core"])
    if plan is None:
        return _by_clock(now, due, f"no plan for {day}: {why}")
    st = plan.get("status")
    n = len(plan.get("orders") or [])
    brk = plan.get("broker")
    where = f"at IBKR from {brk.get('from')}" if isinstance(brk, dict) else "at Alpaca"
    if st == "decided":
        return _step(PASS, f"decided, {n} order(s), {where}{jump_note(plan)}")
    refusals = plan.get("refusals") or []
    text = "; ".join(f"[{r.get('gate')}] {str(r.get('detail'))[:160]}" for r in refusals) or "no refusal recorded"
    if st == "refused" and waiting(plan) and now < at(day, MORNING_FROM):
        return _step(ROUTINE, f"waiting on the stale-NAV gate (team lead 2026-11-24); goes ahead from "
                              f"{MORNING_FROM:%H:%M} on {day}; {n} order(s) {where} so far")
    return _by_clock(now, due, f"status {st!r}: {text}") if st == "refused" else _step(FAIL, f"status {st!r}: {text}")


def jump_note(plan: dict) -> str:
    """What the bad-price guard recorded on a day it did not refuse: a bad row still in the panel,
    a fund it could not judge. Empty when it is off or saw nothing."""
    r = plan.get("discount_jump") or {}
    out = [f"{label} {', '.join(sorted(r[k]))}" for k, label in (
        ("flags", "discount jump on record, check the panel:"),
        ("judged_on_older_nav", "no as-of NAV, close judged on an older one:"),
        ("not_judged", "bad-price guard could not judge:")) if r.get(k)]
    return "".join(f"; {x}" for x in out)


def waiting(plan: dict) -> bool:
    """Every refusal is the data gate, and the NAV gate deferred at least one name (its `wait`).
    Never when the bad-price guard refused: its refusal is a `data` one too, and it does not clear
    by waiting, so it must not read as a routine NAV wait."""
    if (plan.get("discount_jump") or {}).get("action") == "refused":
        return False
    refusals = plan.get("refusals") or []
    checks = (plan.get("nav_gate") or {}).get("checks") or []
    return bool(refusals) and all(r.get("gate") == "data" for r in refusals) \
        and any(c.get("action") == "deferred" for c in checks)


def book_chain(book: str, d0: dt.date, got: dict, missing: dict, now: dt.datetime) -> dict:
    """The session D0's outcome for one book, step by step."""
    steps = {}
    plan, why = _json(got, missing, f"plan_{book}_{d0}")
    steps["plan"] = plan_step(book, d0, plan, why, now)
    ibkr = isinstance((plan or {}).get("broker"), dict)
    due_v = at(d0, DUE["verify"])
    if ibkr:
        v, vwhy = _json(got, missing, f"twin_verify_{d0}")
        started = f"twin_started_{d0}" in got
        if v is None:
            steps["sent"] = _step(PASS if started else (PENDING if now < due_v else FAIL),
                                  "the twin's set went (STARTED)" if started else "no STARTED for the twin")
            steps["booked"] = _by_clock(now, due_v, f"no twin verify record: {vwhy}")
        else:
            sc = (v.get("scores") or {}).get(book)
            n = len((plan or {}).get("orders") or [])
            if sc is None:
                steps["sent"] = _step(PASS if n == 0 else FAIL,
                                      "no order for this book" if n == 0 else f"the plan had {n} order(s) and the twin scored none")
            else:
                full, orders = sc.get("full"), sc.get("orders")
                steps["sent"] = _step(PASS if full == orders else WATCH,
                                      f"{full}/{orders} full at IBKR, fill vs close {sc.get('bp'):+.1f}bp"
                                      if isinstance(sc.get("bp"), (int, float)) else f"{full}/{orders} full at IBKR")
            sp = v.get("slug_pnl") or {}
            mine = _slugs(book, sp)
            null = [s for s in mine if not isinstance(sp.get(s), (int, float)) or isinstance(sp.get(s), bool)]
            if not v.get("ok") or not v.get("ledger_applied"):
                steps["booked"] = _step(FAIL, f"twin verify ok={v.get('ok')} ledger_applied={v.get('ledger_applied')}: "
                                              f"{str(v.get('reason'))[:200]}")
            elif not mine:
                steps["booked"] = _step(FAIL, f"the twin record has no slug of {book}")
            elif null:
                steps["booked"] = _step(FAIL, f"booked, but no P&L for {len(null)} of {len(mine)} slug(s): {', '.join(null)}")
            else:
                steps["booked"] = _step(PASS, f"booked; ledger P&L {sum(sp[s] for s in mine):+,.2f} USD over {len(mine)} slug(s)")
    else:
        lines = [VERDICT.match(x) for x in (got.get(f"verdict_{book}") or "").splitlines()]
        mine = [m for m in lines if m and m.group(1) == d0.isoformat() and m.group(3) == book]
        if not mine:
            steps["verified"] = _by_clock(now, due_v, f"no Alpaca verify verdict for {d0}"
                                          + (f" ({missing[f'verdict_{book}']} missing)" if f"verdict_{book}" in missing else ""))
        else:
            m = mine[-1]
            steps["verified"] = _step({"PASS": PASS, "WATCH": WATCH}.get(m.group(2), FAIL),
                                      f"Alpaca verify {m.group(2)}: {m.group(4)[:160]}")
    steps["eod"] = eod_step(book, d0, got, missing, now)
    return {"book": book, "date": d0.isoformat(), "at": "IBKR" if ibkr else "Alpaca", "steps": steps,
            "verdict": worst(s["verdict"] for s in steps.values())}


def eod_step(book: str, d0: dt.date, got: dict, missing: dict, now: dt.datetime) -> dict:
    due = at(d0 + dt.timedelta(days=1), DUE["eod"])
    if f"eod_{book}" in missing:
        return _by_clock(now, due, f"no EOD history: {missing[f'eod_{book}']} missing")
    try:
        rows = dp.eod_rows(got.get(f"eod_{book}", ""), f"{book}/eod_equity.csv")
    except Exception as e:  # eod_rows raises on a malformed file; the board names it
        return _step(UNMEASURED, f"{book}/eod_equity.csv: {type(e).__name__}: {e}")
    row = next((r for r in rows if r[0] == d0.isoformat()), None)
    src = ""
    if f"src_{book}" in got:
        try:
            segs = (json.loads(got[f"src_{book}"]) or {}).get("segments") or []
            seg = next((s for s in segs if s.get("first") and s["first"] <= d0.isoformat()
                        and (s.get("last") is None or d0.isoformat() <= s["last"])), None)
            src = f" ({seg.get('label') or seg.get('source')})" if seg else ""
        except (json.JSONDecodeError, AttributeError):
            src = " (sources file unreadable)"
    if row is None:
        last = rows[-1][0] if rows else "none"
        return _by_clock(now, due, f"no EOD row for {d0}; newest {last}")
    _, equity, ch = row
    return _step(PASS if ch is not None else WATCH,
                 f"EOD row {d0}{src}: equity {equity:,.2f}, change "
                 + (f"{ch:+,.2f}" if ch is not None else "EMPTY (a gap in the change, see the collector)"))


def worst(verdicts) -> str:
    order = [FAIL, UNMEASURED, WATCH, PENDING, ROUTINE, KNOWN_V, PASS, OK]
    vs = list(verdicts)
    return min(vs, key=order.index) if vs else UNMEASURED


def next_step(book: str, d1: dt.date, got: dict, missing: dict, now: dt.datetime) -> dict:
    plan, why = _json(got, missing, f"plan_{book}_{d1}")
    if plan is None:
        first = at(d1, dt.time(9, 45)) if book == "events" else at(previous_trading_day(d1), dt.time(22, 0))
        if now < first:
            return _step(PENDING, f"decides from {first:%Y-%m-%d %H:%M} ET")
        return plan_step(book, d1, None, why, now)
    out = plan_step(book, d1, plan, why, now)
    brk = plan.get("broker")
    if isinstance(brk, dict):
        lb = brk.get("ledger_booked_through") or {}
        out["text"] += (f"; sized on capital {brk.get('capital_usd'):,.0f} + ledger P&L "
                        f"{brk.get('ledger_pnl_usd'):+,.2f} (booked through {lb.get('asof')}, {lb.get('state')})"
                        if isinstance(brk.get("capital_usd"), (int, float)) and isinstance(brk.get("ledger_pnl_usd"), (int, float))
                        else "; the broker block has no capital or ledger P&L")
    return out


# ------------------------------------------------------------------ the jobs

def explain(name: str, u: dict, chains: dict, got: dict, missing: dict, d0: dt.date, d1: dt.date,
            now: dt.datetime) -> dict:
    """One job's last run: OK, or a non-success judged ROUTINE only by a rule that names why."""
    when = f"{u['exited']:%m-%d %H:%M}" if u.get("exited") else "no run since boot"
    base = f"exit {u.get('status')} at {when}"
    if u.get("active") in ("active", "activating", "reloading") or u.get("result") == "success":
        return _step(OK, base)
    if name in KNOWN:
        since, what, fixed = KNOWN[name]
        if fixed is None or (u.get("exited") is not None and u["exited"] < fixed):
            return _step(KNOWN_V, f"{base}; open since {since}: {what}")
        # The run ended after the fix was installed: judged by the rules below like any job.
    m = re.fullmatch(r"quantt-(cef|c4)-session\.service", name)
    if m and u.get("status") == SESSION_EXIT_REFUSED and u.get("exited"):
        t = u["exited"]
        day = next_trading_day(t.date()) if t.time() >= dt.time(17, 0) else t.date()
        plan, why = _json(got, missing, f"plan_{m.group(1)}_{day}")
        if plan is not None and plan.get("status") == "refused" and waiting(plan) and t < at(day, MORNING_FROM):
            if now < at(day, MORNING_FROM):
                return _step(ROUTINE, f"{base}; the stale-NAV wait for {day} (team lead 2026-11-24): goes ahead from "
                                      f"{MORNING_FROM:%H:%M}")
            return _step(FAIL, f"{base}; it waited on the stale-NAV gate for {day} and no later run has replaced "
                               f"this result after {MORNING_FROM:%H:%M}")
        return _step(FAIL, f"{base}; REFUSED and not the stale-NAV wait"
                           + (f" ({why})" if plan is None else f": {str(plan.get('refusals'))[:200]}"))
    m = re.fullmatch(r"quantt-(cef|c4|events)-collect\.service", name)
    if m and u.get("status") == COLLECT_EXIT_INCOMPLETE:
        eod = chains.get(m.group(1), {}).get("steps", {}).get("eod", {})
        if eod.get("verdict") in (PASS, WATCH, PENDING):
            return _step(ROUTINE, f"{base}; DATA INCOMPLETE is the collector waiting on later data; the "
                                  f"book's EOD step reads {eod['verdict']}: {eod.get('text', '')[:120]}")
        return _step(FAIL, f"{base}; DATA INCOMPLETE and the book's EOD step is {eod.get('verdict')}: {eod.get('text')}")
    if name == SEND_UNIT["events"] and u.get("status") == SLEEVES_EXIT_REFUSED and u.get("exited"):
        t = u["exited"]
        send, why = _json(got, missing, f"events_send_{t.date()}") if t.date() == d0 else (None, f"not {d0}")
        sent_at = dt.datetime.fromisoformat(send["at"]).astimezone(ET) if send and isinstance(send.get("at"), str) else None
        if send and send.get("exit") == "SENT" and sent_at and sent_at < t:
            return _step(ROUTINE, f"{base}; the backup slot refused a second set: {len(send.get('sent') or [])} "
                                  f"order(s) were sent at {sent_at:%H:%M} (rule 2's guard)")
        return _step(FAIL, f"{base}; REFUSED with no earlier SENT record for that day ({why or 'see send.out.log'})")
    return _step(FAIL, f"{base}; result {u.get('result')}; no rule explains it")


PROBE_COMPARED = dt.time(9, 10)          # the 09:00 probe has compared every position with the ledger


def compared(c: dict, now: dt.datetime) -> dict:
    """The twin's last comparison of IBKR's positions with its ledger (`quantt/twin/run.py`
    compare_with_ledger): a name that differs is a FAIL, hours before the send refuses every book on it.
    A ledger that is not booked yet is not a difference: PENDING when that evening's verify books it,
    UNMEASURED when something else is in the way. An answer older than the last 09:00 probe is no answer."""
    when = dt.datetime.fromisoformat(c["at"]).astimezone(ET)
    names, n = c.get("names") or [], c.get("names_n") or 0
    if names:
        more = f" and {n - len(names)} more" if n > len(names) else ""
        rec = c.get("recorded") or []                    # absent from a twin release before the hold rule's stricter measure
        return _step(FAIL, f"NOT at the ledger's count at {when:%m-%d %H:%M}: {', '.join(names)}{more}; the send would refuse "
                           "every book until each is explained (figures in the probe's output; docs/RUNBOOK.md 9.7)"
                           + "".join(f"; {s} ALREADY HAS A RECORD in residues.json: once explained, correct that entry and add "
                                     "no new one" for s in rec)
                           + (f"; and it could not compare the rest: {c['why']}" if c.get("why") else ""))
    if now >= at(next_trading_day(when.date()), PROBE_COMPARED):
        return _step(UNMEASURED, f"no probe has compared the positions with the ledger since {when:%m-%d %H:%M}")
    if c.get("why"):
        return _step(PENDING if c.get("tonight") else UNMEASURED,
                     f"not compared with the ledger at {when:%m-%d %H:%M}: {c['why']}")
    return _step(PASS, f"every position the send compares was at the ledger's count at {when:%m-%d %H:%M}")


# ------------------------------------------------------------------ the board

def build(raw: str, now: dt.datetime, d0: dt.date, d1: dt.date) -> dict:
    got, missing = dp.sections(raw)
    us = units(got.get("units", ""))
    fl = flags(got.get("flags", ""))
    chains = {b: book_chain(b, d0, got, missing, now) for b in BOOKS}
    nxt = {b: next_step(b, d1, got, missing, now) for b in BOOKS}
    arming = {}
    for b in (*BOOKS, "twin"):
        u, f = us.get(SEND_UNIT[b]) or {}, fl.get(b) or {}
        dry, auto, halt = u.get("dry_run"), f.get("auto_armed"), f.get("halt")
        if halt:
            v, t = FAIL, "HALT file present"
        elif dry == "0" and auto:
            v, t = PASS, "armed (DRY_RUN=0, AUTO_ARMED, no HALT)"
        else:
            v, t = WATCH, (f"not armed (DRY_RUN={dry if dry is not None else 'not read'}, "
                           f"AUTO_ARMED {'present' if auto else 'absent'})")
        arming[b] = _step(v, f"{SEND_UNIT[b]}: {t}")
    tw, twhy = _json(got, missing, "twin_status")
    twin = {}
    if tw is None:
        twin["gateway"] = _step(UNMEASURED, twhy)
    else:
        g = tw.get("gateway") or {}
        twin["gateway"] = _step(PASS if g.get("logged_in") else FAIL,
                                f"{'logged in' if g.get('logged_in') else 'NOT logged in'} at {g.get('at')}"
                                + ("" if g.get("logged_in") else f" ({g.get('why')})"))
        lv = tw.get("last_verify") or {}
        lvd = lv.get("session_date")
        if lvd == d0.isoformat():
            twin["verify"] = _step(PASS if lv.get("ok") else FAIL, f"{d0} {'PASS' if lv.get('ok') else 'FAIL'}: "
                                                                    f"{str(lv.get('reason'))[:200]}")
        elif isinstance(lvd, str) and lvd > d0.isoformat():
            # The next session's verify already ran (17:45) while the board still judges D0 (until
            # DUE["verify"], 18:00): the ledger books sessions in order, so D0's was booked before it.
            # On 2026-12-03 at 17:47 this read FAIL "newest verify is 2026-12-03, not 2026-12-02".
            twin["verify"] = _step(PASS if lv.get("ok") else FAIL,
                                   f"{lvd} {'PASS' if lv.get('ok') else 'FAIL'} (the session after {d0}, verified "
                                   f"before this board moves to it at {DUE['verify']:%H:%M}): {str(lv.get('reason'))[:200]}")
        else:
            twin["verify"] = _by_clock(now, at(d0, DUE["verify"]), f"newest verify is {lv.get('session_date')}, not {d0}")
        # The quarantine (quantt/twin/quarantine.py, 2026-12-03): a name the twin holds back books and
        # trades nothing until it is released, so it is a WATCH every morning it stands, and a FAIL
        # when no corporate action explains it or a person must book its held-back fills. A twin
        # release before the quarantine writes no such key, and no name can be held back there.
        qs = tw.get("quarantine")
        if qs is not None:
            held = qs.get("symbols") or {}
            bad = sorted(s for s, e in held.items() if e.get("unexplained") or e.get("needs_a_person"))
            twin["quarantine"] = _step(FAIL if bad else WATCH if held else PASS,
                                       (f"held back since: " + ", ".join(f"{s} {e.get('since')}" for s, e in sorted(held.items()))
                                        + (f"; a person looks at {', '.join(bad)}" if bad else ""))
                                       if held else f"nothing held back (verify of {qs.get('session_date')})")
        # The names held apart because IBKR's figure is not the ledger's (quantt/twin/hold_one.py): a
        # stop-gap until a person records each, so a FAIL every morning one stands. The unexplained one
        # comes first, to be looked at that day; a mark that is not ANNOUNCED reads as unexplained, the
        # louder of the two. The twin writes the section only once its switch has been on.
        one = tw.get("hold_one_name")
        if one is not None:
            from quantt.twin.hold_one import EQUITY_ERROR_MAX
            held = one.get("symbols") or {}
            told = {s: e.get("mark") == "ANNOUNCED" for s, e in held.items()}
            stops = sorted({b for e in held.values() for b in e.get("books_held") or ()})
            limit = f"the names held in it could put its equity out by more than the limit of {EQUITY_ERROR_MAX:.2%}"
            if any(e.get("books_held") is None for e in held.values()):
                reason = f". At the send a book sends nothing when {limit}, and the others trade"
            elif stops:
                reason = (f". {', '.join(stops)} sends nothing because {limit}, or by how much cannot be worked out; this does "
                          f"not stop {', '.join(b for b in BOOKS if b not in stops) or 'any other book'}")
            else:
                reason = ""
            twin["held_name"] = _step(FAIL if held else PASS, (
                "; ".join(f"{s} {'ANNOUNCED' if told[s] else 'UNEXPLAINED, look at it TODAY'}: off the ledger since "
                          f"{e.get('since')}, not traded, "
                          + ("books judged at the send" if e.get("books_held") is None else
                             f"books held: {', '.join(e['books_held'])}" if e["books_held"] else "no book held")
                          for s, e in sorted(held.items(), key=lambda kv: (told[kv[0]], kv[0])))
                + reason + ". A person records each (docs/RUNBOOK.md 9.7)"
                if held else "nothing held back") + f" ({one.get('by')} of {one.get('session_date')}, switch {one.get('switch')})")
        if tw.get("probe_ledger") is not None:          # absent from a twin release before 2026-12-28's
            twin["positions"] = compared(tw["probe_ledger"], now)
    # The twin's own settings, by its own loader (quantt/twin/config.py): one it refuses fails the probe,
    # the send and the verify at their start, which the unit lines show only as failed units (review of
    # 2026-12-24).
    if "twin_settings" in got:
        from quantt.twin import config as twin_config
        try:
            s = twin_config.parse(got["twin_settings"], TWIN_SETTINGS)
            twin["settings"] = _step(PASS, f"hold_one_name {'on' if s.hold_one_name else 'off'}, bp_fit_fraction "
                                           f"{s.bp_fit_fraction}")
        except twin_config.ConfigError as e:
            twin["settings"] = _step(FAIL, f"the twin refuses its settings, so nothing is sent or booked: {e}")
    else:
        twin["settings"] = _step(UNMEASURED, missing.get("twin_settings", "not in the VM's reply"))
    # The announced payments the twin judges a difference by (quantt/twin/announced.py). An entry listed
    # before its fund priced the shares has an older close; left there, a real payment can fall outside its
    # range and stop every book, so it is a WATCH from the morning after the pricing date.
    if "twin_announced" in got:
        from quantt.twin import announced
        from quantt.twin.residues import ResidueError
        try:
            entries = announced.parse(got["twin_announced"], TWIN_ANNOUNCED)
            old = announced.old_price(entries, now.astimezone(ET).date())
            twin["announced"] = _step(WATCH if old else PASS, (
                "replace the price with the pricing date's close: " + ", ".join(
                    f"{e['symbol']} (priced {e['pricing_date']}, `price` is from {e['price_date']}, pays {e['pay_date']})"
                    for e in old) + " (docs/RUNBOOK.md 9.7)") if old else f"{len(entries)} announced payment(s) listed")
        except ResidueError as e:
            twin["announced"] = _step(FAIL, f"the twin refuses its file of announced payments: {e}")
    else:
        twin["announced"] = _step(UNMEASURED, missing.get("twin_announced", "not in the VM's reply"))
    jobs = {n: explain(n, u, chains, got, missing, d0, d1, now) for n, u in sorted(us.items()) if n not in RETIRED}
    releases = {}
    for u in us.values():
        if u.get("release"):
            releases[u["release"]] = releases.get(u["release"], 0) + 1
    every = [c["verdict"] for c in chains.values()] + [s["verdict"] for s in nxt.values()] \
        + [s["verdict"] for s in arming.values()] + [s["verdict"] for s in twin.values()] \
        + [s["verdict"] for s in jobs.values()]
    counts = {v: every.count(v) for v in (FAIL, UNMEASURED, WATCH, PENDING, KNOWN_V, ROUTINE)}
    return {"now": now.isoformat(), "vm_now": got.get("now", "").strip(), "d0": d0.isoformat(), "d1": d1.isoformat(),
            "books": chains, "next": nxt, "arming": arming, "twin": twin, "jobs": jobs, "releases": releases,
            "counts": counts, "verdict": "CLEAR" if not (counts[FAIL] or counts[UNMEASURED]) else "ATTENTION"}


def render(b: dict) -> str:
    out = [f"QUANTT health board   {b['now'][:16]} ET (VM clock {b['vm_now']})",
           "units by the release they were installed from: "
           + (", ".join(f"{r} ({n})" for r, n in sorted(b["releases"].items())) or "none read"), ""]
    c = b["counts"]
    out.append(f"VERDICT  {b['verdict']}: {c[FAIL]} FAIL, {c[UNMEASURED]} UNMEASURED, {c[WATCH]} WATCH, "
               f"{c[PENDING]} PENDING, {c[KNOWN_V]} KNOWN, {c[ROUTINE]} ROUTINE (explained, not faults)")
    out += ["", f"SESSION {b['d0']} (the last one)"]
    for book, ch in b["books"].items():
        out.append(f"  {ch['verdict']:<8} {book:<7} at {ch['at']}")
        for k, s in ch["steps"].items():
            out.append(f"      {s['verdict']:<8} {k:<9} {s['text']}")
    out += ["", f"NEXT SESSION {b['d1']}"]
    for book, s in b["next"].items():
        out.append(f"  {s['verdict']:<8} {book:<7} {s['text']}")
    out += ["", "ARMING"]
    for k, s in b["arming"].items():
        out.append(f"  {s['verdict']:<8} {k:<7} {s['text']}")
    out += ["", "IBKR TWIN"]
    for k, s in b["twin"].items():
        out.append(f"  {s['verdict']:<8} {k:<7} {s['text']}")
    out += ["", "JOBS (last run; OK ones counted, not listed)"]
    ok = 0
    for n, s in b["jobs"].items():
        if s["verdict"] == OK:
            ok += 1
            continue
        out.append(f"  {s['verdict']:<8} {n:<36} {s['text']}")
    out.append(f"  {ok} job(s) OK")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", type=dt.date.fromisoformat, help="judge this session (default: the last one due)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    now = dt.datetime.now(ET)
    try:
        d0, d1 = session_dates(now, a.date)
        board = build(fetch(remote_script(d0, d1)), now, d0, d1)
    except (BoardError, dp.PageError) as e:
        print(f"health board UNMEASURED: {e}", file=sys.stderr)
        return 2
    print(json.dumps(board, indent=1, default=str) if a.json else render(board))
    return 0 if board["verdict"] == "CLEAR" else 1


if __name__ == "__main__":
    sys.exit(main())
