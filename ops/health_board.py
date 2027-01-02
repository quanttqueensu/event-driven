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

A TIMER THAT DID NOT FIRE IS MISSED (docs/STANDARD.md A5.1, docs/ROADMAP.md 7.11). Until 2026-12-24
this board listed services only and called every `Result=success` OK. systemd says "success" of a
unit that has not run since boot and of one whose last run is a week old, and a disabled timer is
not in `list-units` at all, so the failure a desk with no alerts most needs to see read as OK. Now
each timer's own calendar says when it was last due and the unit must have run since:
  * MISSED: a firing was due and the job has not run since it;
  * FAIL: a timer an installer writes (quantt/deploy/install_vm.py's lists) is disabled, stopped or gone;
  * UNMEASURED, never OK: it cannot be told. Every timer is Persistent=false, so a reboot forgets
    LastTrigger and replays nothing: until the next firing nobody can say the last one ran.
The timers follow the weekday, not the exchange: on a holiday they fire and the jobs idle, so a
holiday is judged like any day. The VM's clock is used, because it is the one systemd fires on.
Only the NEWEST due firing is judged: a slot missed before one that ran is not seen here. Two
absences are choices, not faults: RETIRED units are not judged, and a book measured as disarmed
with its own timers off (docs/RUNBOOK.md 8.6, halting step 4) is WATCH, as its arming line is.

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
from quantt.deploy import install_vm as iv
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

# A firing is judged this long after it was due: the timers are AccuracySec=1s, so this is only for a
# job to be started and its state to settle, never a tolerance for a late one.
GRACE = dt.timedelta(minutes=5)
LOOKBACK_DAYS = 8                   # one full week and a day: the longest any weekly calendar can go
# Every timer the desk's installers write. A list in this file would drift from the installers'.
EXPECTED_TIMERS = tuple(sorted({f for t in (
    *(b.unit_files for b in iv.VM_BOOKS.values()), iv.REPORT_UNIT_FILES, iv.SHADOW_UNIT_FILES, iv.EVENTS_UNIT_FILES,
    iv.SITE_UNIT_FILES, iv.C4_FEED_UNIT_FILES, iv.TWIN_UNIT_FILES) for f in t if f.endswith(".timer")}))
ON_DEMAND = ("quantt-ibgw-vnc.service",)          # started by a person, never by a timer or at boot
ALWAYS_ON = ("quantt-ibgw.service", "quantt-ibgw-firewall.service")     # down is a fault, however cleanly it stopped
# The jobs a person stops with a book (docs/RUNBOOK.md 8.6, halting step 4); its reports and feeds are not its runner.
RUNNER_JOBS = ("session", "plan", "send", "verify", "collect")

ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
TS = re.compile(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2})(?: (\S+))?")
RELEASE = re.compile(r"\(.*?(release-[0-9]{8}-[0-9]+)\)")
VERDICT = re.compile(r"^(\d{4}-\d{2}-\d{2}) (PASS|WATCH|FAIL) (\S+) (.*)$")

PASS, WATCH, FAIL, PENDING, ROUTINE, KNOWN_V, OK, UNMEASURED, MISSED = (
    "PASS", "WATCH", "FAIL", "PENDING", "ROUTINE", "KNOWN", "OK", "UNMEASURED", "MISSED")
BAD = (FAIL, MISSED, UNMEASURED)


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

def _names(kind: str) -> str:
    """Shell: every quantt unit of one kind, loaded or only installed."""
    return ("{ systemctl list-units --all --no-legend --plain 'quantt*.%s'; systemctl list-unit-files --no-legend "
            "--plain 'quantt*.%s'; } | awk '{print $1}' | sort -u" % (kind, kind))


def remote_script(d0: dt.date, d1: dt.date) -> str:
    """The one read-only script. The dates are checked before they are put into it."""
    for d in (d0, d1):
        if not ISO.fullmatch(d.isoformat()):
            raise BoardError(f"{d!r} is not an ISO date")
    B, E, M, DONE = dp.BEGIN, dp.END, dp.MISSING, dp.DONE
    lines = [f"""emit() {{ if sudo -n test -r "$2"; then echo "{B}$1"; sudo -n cat "$2"; echo; echo "{E}$1"; else echo "{M}$1 $2"; fi; }}""",
             f'echo "{B}units"',
             # list-units alone leaves out a unit nothing keeps loaded, such as a disabled timer's service.
             f"for u in $({_names('service')}); do "
             "printf '%s\\t%s\\t%s\\n' \"$u\" \"$(systemctl show -p Result -p ExecMainStatus -p ExecMainStartTimestamp "
             "-p ExecMainExitTimestamp -p ActiveState -p LoadState -p WorkingDirectory -p Description \"$u\" | tr '\\n' '\\t')\" "
             "\"$(systemctl show -p Environment \"$u\" | tr ' ' '\\n' | grep -o 'DRY_RUN=[^ ]*' | head -1)\"; done",
             f'echo "{E}units"',
             f'echo "{B}timers"',
             "systemctl show -p Id -p Unit -p LoadState -p UnitFileState -p ActiveState -p ActiveEnterTimestamp "
             f"-p LastTriggerUSec -p NextElapseUSecRealtime -p TimersCalendar $({_names('timer')})",
             f'echo "{E}timers"',
             f'echo "{B}boot"', "awk '/^btime/ {print $2}' /proc/stat", f'echo "{E}boot"',
             # Each clone a unit runs from, and its tag, asked as the clone's owner (git refuses another's).
             f'echo "{B}clones"',
             f"for d in $(systemctl show -p WorkingDirectory --value $({_names('service')}) | sort -u); do "
             'if sudo -n test -e "$d/.git"; then printf "%s\\t%s\\n" "$d" '
             '"$(sudo -n -u "$(sudo -n stat -c %U "$d")" git -C "$d" describe --tags 2>&1 | head -1)"; fi; done',
             f'echo "{E}clones"',
             f'echo "{B}flags"',
             # Read inside one sudo that must list the directory first: a sudo that fails prints nothing, so
             # the flags are "not read", never "absent".
             *[f"""sudo -n sh -c 'cd {STATE_ROOT}/{b} && ls >/dev/null && printf "%s %s %s\\n" {b} """
               """"$(test -e AUTO_ARMED && echo armed || echo no-auto-armed)" "$(test -e HALT && echo HALT || echo no-halt)"'"""
               for b in (*BOOKS, "twin")],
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
    for d in (d0, d1):
        lines.append(f'if sudo -n test -e {TWIN_ROOT}/{d}/STARTED; then echo "{B}twin_started_{d}"; echo yes; '
                     f'echo "{E}twin_started_{d}"; else echo "{M}twin_started_{d} {TWIN_ROOT}/{d}/STARTED"; fi')
        lines.append(f"emit twin_send_{d} {TWIN_ROOT}/{d}/send.json")
        # DONE without STARTED: the send looked, every book had its plan, and there was nothing to change.
        lines.append(f'if sudo -n test -e {TWIN_ROOT}/{d}/DONE; then echo "{B}twin_done_{d}"; echo yes; '
                     f'echo "{E}twin_done_{d}"; else echo "{M}twin_done_{d} {TWIN_ROOT}/{d}/DONE"; fi')
    # Every session whose set went and that no verify has booked (the send's own rule, quantt/twin/run.py unbooked).
    lines.append(f"""if sudo -n test -d {TWIN_ROOT}; then echo "{B}twin_unbooked"; sudo -n sh -c 'for s in {TWIN_ROOT}/20*/STARTED; do """
                 """[ -e "$s" ] || continue; d=${s%/STARTED}; grep -q "\\"ledger_applied\\": true" "$d/verify.json" 2>/dev/null """
                 f"""|| echo "${{d##*/}}"; done; echo {LISTED}'; echo "{E}twin_unbooked"; else echo "{M}twin_unbooked {TWIN_ROOT}"; fi""")
    lines.append(f"emit twin_status {dp.TWIN_STATUS}")
    lines.append(f"emit twin_settings {TWIN_SETTINGS}")
    lines.append(f"emit twin_announced {TWIN_ANNOUNCED}")
    lines += [f"echo {DONE}", ""]
    return "\n".join(lines)


LISTED = "listed"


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


def _iso(text):
    """An ISO time with its zone, or None when it is not one."""
    try:
        t = dt.datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else None


def _ts(text: str):
    m = TS.search(text or "")
    if not m:
        return None
    # EST names the second pass of the repeated hour in November; anywhere else fold changes nothing.
    return dt.datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}").replace(tzinfo=ET, fold=int(m.group(3) == "EST"))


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
                         "started": _ts(kv.get("ExecMainStartTimestamp", "")), "load": kv.get("LoadState"),
                         "dir": kv.get("WorkingDirectory"),
                         "release": m.group(1) if m else None, "dry_run": kv.get("DRY_RUN")}
    return out


def _utc(text: str):
    """A timer's timestamp in UTC, or None where systemd has none. The zone must be New York's: the
    calendars carry none, so on a VM in another zone every due time worked out here would be wrong."""
    if text in ("", "n/a"):
        return None
    m = TS.search(text)
    if not m or m.group(3) not in ("EST", "EDT"):
        raise ValueError(f"timestamp {text!r} is not in New York time")
    return _ts(text).astimezone(dt.timezone.utc)


def timers(text: str) -> dict:
    """{timer: its systemd properties, `calendar` a list} from the timers section (one block per unit)."""
    out = {}
    for block in re.split(r"\n\s*\n", text or ""):
        kv = dict(x.split("=", 1) for x in block.splitlines() if "=" in x)
        if kv.get("Id", "").endswith(".timer"):
            kv["calendar"] = re.findall(r"OnCalendar=(.*?) ;", block)
            out[kv["Id"]] = kv
    return out


DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _set(text: str, top: int, names=None) -> set:
    """One systemd calendar field (`*`, `20,50`, `17..23`, `Mon..Fri`, `0/15`) as the values it matches."""
    num = (lambda x: names.index(x)) if names else int
    out = set()
    for part in text.split(","):
        part, _, step = part.partition("/")
        a, dots, b = part.partition("..")
        lo, hi = (0, top) if part == "*" else (num(a), num(b) if dots else top if step else num(a))
        if not 0 <= lo <= hi <= top:
            raise ValueError(f"calendar field {text!r}")
        out |= set(range(lo, hi + 1, int(step) if step else 1))
    return out


def firings(specs: list, until: dt.datetime):
    """The calendars' firing times up to `until`, newest first, in UTC, over LOOKBACK_DAYS. Only the
    forms the installers write are read; any other raises, so a new form is a named gap on the board
    and never a timer that silently has no due time."""
    parsed = []
    for spec in specs:
        m = re.fullmatch(r"(?:([A-Z]\S+) )?\*-\*-\* ([^\s:]+):([^\s:]+):00", spec)
        if not m:
            raise ValueError(f"calendar {spec!r} is not a form this board reads")
        parsed.append((_set(m.group(1) or "*", 6, DAYS), _set(m.group(2), 23), _set(m.group(3), 59)))
    today = until.astimezone(ET).date()
    for back in range(LOOKBACK_DAYS):
        day = today - dt.timedelta(days=back)
        times = {dt.time(h, mi) for d, hs, ms in parsed if day.weekday() in d for h in hs for mi in ms}
        for x in sorted(times, reverse=True):
            u = at(day, x).astimezone(dt.timezone.utc)
            # The hour March skips does not exist, so nothing was due in it.
            if u <= until and u.astimezone(ET).time() == x:
                yield u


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
                held = (v.get("held_books") or {}).get(book)
                if held:
                    # 0 of 0 orders is "full" too: a held book's plan must never read as sent.
                    steps["sent"] = _step(FAIL, f"HELD by the twin, none of its {n} planned order(s) sent: {str(held)[:200]}")
                elif n and not orders:
                    steps["sent"] = _step(WATCH, f"the plan had {n} order(s) and the twin sent none of its own: crossed "
                                                 "inside the account, or held")
                else:
                    # Nothing filled at all is a failure; a part of an order is a look (`full` counts whole orders only).
                    some = full or sc.get("scored_usd") or sc.get("unscored")
                    steps["sent"] = _step(PASS if full == orders else WATCH if some else FAIL,
                                          f"{full}/{orders} full at IBKR, fill vs close {sc.get('bp'):+.1f}bp"
                                          if isinstance(sc.get("bp"), (int, float)) else f"{full}/{orders} full at IBKR")
            sp = v.get("slug_pnl") or {}
            mine = _slugs(book, sp)
            null = [s for s in mine if not isinstance(sp.get(s), (int, float)) or isinstance(sp.get(s), bool)]
            if v.get("ok") and v.get("recorded") and not v.get("started") and v.get("reason") == "nothing to send":
                steps["booked"] = _step(PASS, "no book had anything to change: no order went and none is owed a booking")
            elif not v.get("ok") or not v.get("ledger_applied"):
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
    order = [FAIL, MISSED, UNMEASURED, WATCH, PENDING, ROUTINE, KNOWN_V, PASS, OK]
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
    base = f"exit {u.get('status')} at {when}" if u.get("exited") else when
    if u.get("load") == "not-found":
        return _step(WATCH, "another unit names it and its file is not on the VM")
    if name in ALWAYS_ON and u.get("active") != "active":
        return _step(FAIL, f"{base}; it must always run and is {u.get('active')}")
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
        closed = not is_trading_day(t.date())          # a run just after midnight into a weekend or a holiday
        day = next_trading_day(t.date()) if closed or t.time() >= dt.time(17, 0) else t.date()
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
        if not is_trading_day(t.date()):
            # The timer follows the weekday and the send refuses on a holiday (quantt/sleeves/run.py `_send`).
            return _step(ROUTINE, f"{base}; {t.date()} is not a trading day, so the send refused")
        send, why = _json(got, missing, f"events_send_{t.date()}") if t.date() == d0 else (None, f"not {d0}")
        sent_at = dt.datetime.fromisoformat(send["at"]).astimezone(ET) if send and isinstance(send.get("at"), str) else None
        if send and send.get("exit") == "SENT" and sent_at and sent_at < t:
            return _step(ROUTINE, f"{base}; the backup slot refused a second set: {len(send.get('sent') or [])} "
                                  f"order(s) were sent at {sent_at:%H:%M} (rule 2's guard)")
        return _step(FAIL, f"{base}; REFUSED with no earlier SENT record for that day ({why or 'see send.out.log'})")
    return _step(FAIL, f"{base}; result {u.get('result')}; no rule explains it")


def _et(u: dt.datetime) -> str:
    return f"{u.astimezone(ET):%a %m-%d %H:%M} ET"


def timer_step(name: str, tm: dict | None, u: dict, vm_now, boot, disarmed: bool, read: bool) -> dict:
    """Did the job whose timer is `name` run when it was last due? (module docstring, MISSED). `read` is
    whether the reply listed the timers at all: a list that is missing says nothing about one timer."""
    if not read:
        return _step(UNMEASURED, "the reply has no list of timers, so whether it ran when due is not known")
    if tm is None or tm.get("LoadState") == "not-found":
        return _step(FAIL, f"{name} is not on the VM" + ("" if u else " and neither is its service")
                     + ": nothing starts this job (removed on purpose: list it in RETIRED)")
    enabled, active = tm.get("UnitFileState"), tm.get("ActiveState")
    if not enabled or not active:
        return _step(UNMEASURED, f"{name}: systemd gave no enabled or active state")
    if enabled not in ps._ENABLED_WORDS or active != "active":
        both = enabled in ps._NOT_ENABLED_WORDS and active == "inactive"
        return _step(WATCH if both and disarmed else FAIL, f"{name} is {enabled} and {active}: "
                     + ("off with its disarmed book (docs/RUNBOOK.md 8.6)" if both and disarmed else "it will not fire" if active != "active"
                        else "it will not start after a reboot"))
    if vm_now is None:
        return _step(UNMEASURED, "the VM's clock could not be read")
    try:
        last, since = _utc(tm.get("LastTriggerUSec", "")), _utc(tm.get("ActiveEnterTimestamp", ""))
        if not tm["calendar"]:
            raise ValueError("no calendar read")
        dues = list(firings(tm["calendar"], vm_now - GRACE))
    except ValueError as e:
        return _step(UNMEASURED, f"{name}: {e}")
    if not dues:
        return _step(UNMEASURED, f"{name}: no firing was due in the last {LOOKBACK_DAYS} days")
    due = dues[0]
    if u.get("active") in ("active", "activating", "reloading"):
        # systemd starts the job again when a running one exits past a firing (docs/RUNBOOK.md 8.3), so
        # one firing behind a running job is normal. A second behind it is a job that hangs.
        behind = [d for d in dues if u.get("started") is None or d > u["started"]]
        if u.get("started") is None or len(behind) >= 2:
            return _step(WATCH, "running, start time not read" if u.get("started") is None else
                         f"still running since {_et(u['started'])}, with {len(behind)} firings due since")
        return _step(OK, f"running since {_et(u['started'])}")
    ran = max((x for x in (u.get("started"), u.get("exited")) if x), default=None)
    if ran is not None and ran >= due:
        if last is None or last < due:
            return _step(WATCH, f"due {_et(due)}: it ran at {_et(ran)}, started by something other than its timer")
        return _step(OK, f"ran when due ({_et(due)})")
    if last is not None and last >= due:
        return _step(MISSED, f"due {_et(due)}: the timer fired at {_et(last)} and the job did not run")
    if last is not None:
        return _step(MISSED, f"due {_et(due)} and did not fire; last fired {_et(last)}")
    if boot is None:
        return _step(UNMEASURED, "no firing on record and the VM's boot time could not be read")
    if due < boot:
        return _step(UNMEASURED, f"no history since the reboot of {_et(boot)}: whether the firing due {_et(due)} "
                                 "ran is not known, and it is not replayed")
    if since is None or since > due:
        return _step(UNMEASURED, f"no firing on record; the timer was started after the one due {_et(due)}")
    return _step(MISSED, f"due {_et(due)} and never fired since the boot of {_et(boot)}")


def job_steps(got: dict, us: dict, arming: dict, explained: dict, vm_now) -> dict:
    """{service: its verdict, text, last run and next firing}: how the last run ended and whether it ran when due."""
    tms = timers(got.get("timers", ""))
    b = got.get("boot", "").strip()
    boot = dt.datetime.fromtimestamp(int(b), dt.timezone.utc) if b.isdigit() else None
    by_service = {t[:-len(".timer")] + ".service": t for t in {*EXPECTED_TIMERS, *tms}}
    out = {}
    for n in sorted({*us, *by_service} - set(RETIRED)):
        u, s = us.get(n) or {}, explained.get(n)
        t = by_service.get(n)
        nxt = None
        if t is not None:
            m = re.fullmatch(r"quantt-(cef|c4|events|twin)-(\w+)\.service", n)
            off = bool(m and m.group(2) in RUNNER_JOBS and arming[m.group(1)].get("disarmed"))
            w = timer_step(t, tms.get(t), u, vm_now, boot, off, "timers" in got)
            v = worst([w["verdict"], s["verdict"]] if s else [w["verdict"]])
            # An explained ending (ROUTINE, KNOWN) keeps its own word when the job did run on time.
            s = _step(v, "; ".join(x["text"] for x in (w, s) if x and (x is w or u.get("exited"))))
            try:
                nxt = _utc(tms[t]["NextElapseUSecRealtime"]) or (
                    # systemd leaves it blank while the timer's own job is running, and gives it when that ends
                    # (read on the VM, 2026-12-24: the after-close feed). Blank otherwise: none is scheduled.
                    "after this run" if u.get("active") in ("active", "activating", "reloading") else "none")
            except (KeyError, ValueError):
                nxt = None              # shown as UNMEASURED by the readers, never as "none due"
        elif s["verdict"] == OK and n not in ON_DEMAND and not u.get("exited") and u.get("active") != "active":
            s = _step(UNMEASURED, "no run since boot, and no timer says when one was due")
        ran = u.get("started") or u.get("exited")
        out[n] = {**s, "last": ran.isoformat() if ran else None, "next": nxt if nxt is None or isinstance(nxt, str) else nxt.astimezone(ET).isoformat(),
                  "timed": t is not None}
    return out


def clones(got: dict, us: dict) -> dict:
    """{clone path: its tag as git reads it, and the releases its units were installed from}."""
    tags = dict(x.split("\t", 1) for x in got.get("clones", "").splitlines() if "\t" in x)
    return {d: {"tag": g if g and " " not in g else None,        # git's errors are sentences, a tag is one word
                "units": sorted({u["release"] for u in us.values() if u.get("dir") == d and u.get("release")})}
            for d, g in sorted(tags.items())}


def vm_clock(got: dict):
    try:
        return dt.datetime.strptime(got.get("now", "").strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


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


SWITCH_OFF, SWITCH_BOOT = "quantt-twin-switch-off.service", "quantt-twin-switch-boot.service"
OFF_AT = dt.time(16, 5)            # quantt/deploy/install_twin_switch.sh, the switch-off's timer


def send_is_off(us: dict, now: dt.datetime) -> dict | None:
    """Whether the twin's send went off when it should have (docs/RUNBOOK.md 9.11), or None while that job is not
    installed. WHY A LINE OF ITS OWN (review of ee510fa6): the ARMING line calls DRY_RUN=0 a pass at any hour, so a
    switch-off that never ran would have looked like a book ready to trade. One that ran and failed is in JOBS."""
    if SWITCH_OFF not in us:
        # systemd lists a service only while something holds it, and a stopped timer no longer does. The start-up
        # unit is held by the send's own timer, so seeing it alone means the switch-off's timer is not running.
        return _step(FAIL, "the switch-off is installed and its timer is not running") if SWITCH_BOOT in us else None
    dry = (us.get(SEND_UNIT["twin"]) or {}).get("dry_run")
    if dry not in ("0", "1"):
        return _step(UNMEASURED, "the send's DRY_RUN could not be read")
    now = now.astimezone(ET)
    grace = dt.timedelta(minutes=2)
    due = at(now.date(), OFF_AT)                                      # the last time it was due, Monday to Friday
    while due + grace > now or due.weekday() > 4:
        due = at(due.date() - dt.timedelta(days=1), OFF_AT)
    ran = max((u["exited"] for u in (us.get(SWITCH_OFF), us.get(SWITCH_BOOT)) if u and u["exited"]), default=None)
    if ran is None or ran < due:
        return _step(FAIL, f"the switch-off due {due:%m-%d %H:%M} did not run (last: {ran and f'{ran:%m-%d %H:%M}'})")
    if dry == "0" and (now >= at(now.date(), OFF_AT) + grace or not is_trading_day(now.date())):
        return _step(FAIL, "sending is ON after the close: DRY_RUN=0, and it should be 1 until the next session")
    return _step(PASS, f"the switch-off ran at {ran:%m-%d %H:%M}; DRY_RUN={dry} now")


# ------------------------------------------------------------------ the board

def build(raw: str, now: dt.datetime, d0: dt.date, d1: dt.date) -> dict:
    got, missing = dp.sections(raw)
    us = units(got.get("units", ""))
    fl = flags(got.get("flags", ""))
    chains = {b: book_chain(b, d0, got, missing, now) for b in BOOKS}
    nxt = {b: next_step(b, d1, got, missing, now) for b in BOOKS}
    arming, alerts = {}, []
    for b in (*BOOKS, "twin"):
        u, f = us.get(SEND_UNIT[b]) or {}, fl.get(b) or {}
        dry, auto, halt = u.get("dry_run"), f.get("auto_armed"), f.get("halt")
        if halt:
            v, t = FAIL, "HALT file present"
        elif b not in fl:
            v, t = UNMEASURED, "whether AUTO_ARMED and HALT are there could not be read"
        elif b == "twin" and auto and dry != "0":
            # The one contradiction the records cannot show: AUTO_ARMED says every plan is sent, the loaded
            # unit sends nothing, and verify books that day PASS "by choice" (quantt/twin/run.py DELIBERATE).
            v, t = (FAIL if u else UNMEASURED), (
                f"AUTO_ARMED but its loaded unit has DRY_RUN={dry if dry is not None else 'not set' if u else 'not read'}, not 0: "
                "NO BOOK'S ORDERS GO, and verify calls the day PASS by choice (meant: remove AUTO_ARMED)")
            alerts.append(f"TWIN ARMED BUT DRY: {t}")
        elif dry == "0" and auto:
            v, t = PASS, "armed (DRY_RUN=0, AUTO_ARMED, no HALT)"
        else:
            v, t = WATCH, (f"not armed (DRY_RUN={dry if dry is not None else 'not read'}, "
                           f"AUTO_ARMED {'present' if auto else 'absent'})")
        arming[b] = {**_step(v, f"{SEND_UNIT[b]}: {t}"),
                     "disarmed": auto is False or (dry is not None and dry != "0")}     # measured, never assumed
    tw, twhy = _json(got, missing, "twin_status")
    twin = {}
    off = send_is_off(us, now)
    if off:
        twin["send off"] = off
    if tw is None:
        twin["gateway"] = _step(UNMEASURED, twhy)
    else:
        g = tw.get("gateway") or {}
        seen = _iso(g.get("at"))
        if g.get("logged_in") and (seen is None or seen < at(d0, dt.time(0))):
            # The probe, the send and the verify each stamp this: none since D0 began says nothing about now.
            twin["gateway"] = _step(UNMEASURED, f"last seen logged in at {g.get('at')}, before {d0}")
        else:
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
    vm_now = vm_clock(got)
    # The list ends with LISTED, or the shell that wrote it did not finish and an empty list means nothing.
    listed = got.get("twin_unbooked", "").split()
    if listed[-1:] != [LISTED]:
        twin["unbooked"] = _step(UNMEASURED, "the list of sessions sent and not booked could not be read")
    else:
        # Today's set is booked by the evening's verify, so it is not late before that verify is due.
        days = [x for x in listed[:-1] if now >= at(dt.date.fromisoformat(x), DUE["verify"])]
        twin["unbooked"] = _step(FAIL if days else PASS, f"sent and not booked: {', '.join(days)}" if days
                                 else "every session whose set went is booked")
    jobs = job_steps(got, us, arming, {n: explain(n, u, chains, got, missing, d0, d1, now) for n, u in us.items()
                                       if n not in RETIRED}, vm_now)
    releases = {}
    for u in us.values():
        if u.get("release"):
            releases[u["release"]] = releases.get(u["release"], 0) + 1
    every = [c["verdict"] for c in chains.values()] + [s["verdict"] for s in nxt.values()] \
        + [s["verdict"] for s in arming.values()] + [s["verdict"] for s in twin.values()] \
        + [s["verdict"] for s in jobs.values()]
    counts = {v: every.count(v) for v in (FAIL, MISSED, UNMEASURED, WATCH, PENDING, KNOWN_V, ROUTINE)}
    return {"now": now.isoformat(), "vm_now": got.get("now", "").strip(), "d0": d0.isoformat(), "d1": d1.isoformat(),
            "books": chains, "next": nxt, "arming": arming, "twin": twin, "jobs": jobs, "releases": releases,
            "clones": clones(got, us), "alerts": alerts, "counts": counts,
            "verdict": "ATTENTION" if any(counts[v] for v in BAD) else "CLEAR"}


def render(b: dict) -> str:
    out = [f"QUANTT health board   {b['now'][:16]} ET (VM clock {b['vm_now']})",
           "units by the release they were installed from: "
           + (", ".join(f"{r} ({n})" for r, n in sorted(b["releases"].items())) or "none read"), ""]
    c = b["counts"]
    out.append(f"VERDICT  {b['verdict']}: {c[FAIL]} FAIL, {c[MISSED]} MISSED, {c[UNMEASURED]} UNMEASURED, {c[WATCH]} WATCH, "
               f"{c[PENDING]} PENDING, {c[KNOWN_V]} KNOWN, {c[ROUTINE]} ROUTINE (explained, not faults)")
    out += [f"!!!!!!!!  {a}" for a in b["alerts"]]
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
    out += ["", "JOBS (last run, and whether it ran when its timer was due; OK ones counted, not listed)"]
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
