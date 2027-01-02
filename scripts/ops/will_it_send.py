"""Before the send: will today's session send its orders? One word, and every reason it would not.

    git show <reviewed commit>:scripts/ops/will_it_send.py |
        ssh quantt-vm 'cd / && sudo -n -u quantt nice -n 10 /home/quantt/venv-twin/bin/python -B -I -'

Run it at 13:15 and 14:30 New York, while there is time to put a fault right, and at 15:23, after the
events book's last plan and the 15:15 probe. On a 13:00 close, three hours earlier. Whoever runs it tells
the team lead of any answer but READY, and of no answer: a look nobody could make is itself the news.
`--at 2026-12-28T14:30` after the `-` rehearses it on today's files.

WHY. From 9 to 18 December 2026 seven sessions sent no order for any book: the Gateway was hung at its
login, nothing listened on its port, and each day read as quiet. On 7 and 14 December a send ran out of
time with orders left. Both could be seen before 15:30, and nothing looked. The nightly login and the
watchdog (quantt/deploy/vm/ibgw_watchdog.sh) are the repair; this is the look that says whether it held.

IT ASKS THE SENDER'S OWN QUESTIONS. The books' plans, their arming, the halts and the times are read by
the installed sender's own functions (quantt/twin), so this cannot call a plan good that the send holds.
A sender too old or too new for it is CANNOT TELL, never READY.

WHAT IT CANNOT SEE is said in the last line: buying power, corporate actions, and what changed at IBKR since
the last probe. The probe compares the positions and counts open orders, and this reads what it wrote.

READ ONLY. It writes nothing, sends nothing, opens no socket (a second client would take the Gateway
from the send), reads no key and prints no position. It is read from standard input, so it needs no install.

Exit 0 READY. 1 WILL SEND NOTHING. 2 WILL NOT SEND EVERYTHING. 3 NOT YET, NOTHING TO SEND
or CANNOT TELL. 0 also with NO SEND IS DUE: no session today, or it has finished. No verdict line at all means nobody looked.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import sys
import types
from pathlib import Path
from zoneinfo import ZoneInfo

CLONE = Path("/home/quantt/prod/quantt-twin")
UNIT, TIMER = "quantt-twin-send.service", "quantt-twin-send.timer"
OK, STOP, PART, LATER, UNKNOWN, NONE, OVER = "ok", "STOP", "PART", "LATER", "UNKNOWN", "NONE", "over"
WORDS = ((STOP, 1, "WILL SEND NOTHING"), (PART, 2, "WILL NOT SEND EVERYTHING"), (UNKNOWN, 3, "CANNOT TELL"),
         (LATER, 3, "NOT YET: nothing is wrong so far"), (NONE, 3, "NOTHING TO SEND"), (OVER, 0, "NO SEND IS DUE"),
         (OK, 0, "READY"))
START_S = 40            # from a slot's timer to the first order: 34 s on 7 December 2026, the longest on record here
LOGS = 5                # how many past sends the pace is read from; the slowest counts
PROBE_TAKES = dt.timedelta(minutes=1)      # from then on, a probe that left no word is a missing word
MEMORY_KB = 200 * 1024  # this look peaked at 114 MiB on the machine on 27 December 2026, which has 944 MB in all


def loaded(unit: str, *props: str) -> dict:
    """A unit's properties as systemd has them loaded, which is what will run."""
    r = subprocess.run(["systemctl", "show", unit, *(f"-p{p}" for p in props)], capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        raise RuntimeError(f"systemctl show {unit} exited {r.returncode}")
    return dict(x.split("=", 1) for x in r.stdout.splitlines() if "=" in x)


def listening(port: int, tables=("/proc/net/tcp", "/proc/net/tcp6")) -> bool:
    """Does any process listen on `port`? Read from the kernel's table (state 0A), so the Gateway is not touched."""
    read = False
    for t in tables:
        try:
            rows = Path(t).read_text().splitlines()[1:]
        except FileNotFoundError:
            continue
        read = True
        if any(int(r.split()[1].rsplit(":", 1)[1], 16) == port and r.split()[3] == "0A" for r in rows):
            return True
    if not read:
        raise OSError("the kernel's list of ports could not be read")
    return False


def seconds_an_order(state: Path, before: str) -> float | None:
    """The slowest of the last sends' own pace, from their order logs; None when none can be read.
    ALIGNMENT: only days before today. A batch of fewer than ten orders says little and is passed over."""
    paces = []
    for day in sorted((d for d in state.iterdir() if d.name < before and (d / "orders.jsonl").is_file()), reverse=True):
        at = [dt.datetime.fromisoformat(e["at"]) for e in map(json.loads, (day / "orders.jsonl").read_text().splitlines())
              if e["event"] == "intent"]
        if len(at) >= 10:
            paces.append((at[-1] - at[0]).total_seconds() / (len(at) - 1))
        if len(paces) == LOGS:
            break
    return max(paces) if paces else None


def memory_free(meminfo: str = "/proc/meminfo") -> int:
    """MemAvailable in kB. Raises when it is not there: the send must never compete with this look for memory."""
    return next(int(x.split()[1]) for x in Path(meminfo).read_text().splitlines() if x.startswith("MemAvailable:"))


def look(env: dict, now: dt.datetime, *, unit_env, own_clone: Path, timer: dict, port_open) -> list:
    """[(verdict, sentence)] for the session of `now`'s date. `env` is the send unit's loaded environment."""
    from ops.schedule.nyse_calendar import is_trading_day, previous_trading_day
    from quantt.session.gate import ET
    from quantt.sleeves import ledger
    from quantt.twin import books, combine, config, guard, hold_one, quarantine, run
    now = now.astimezone(ET)
    F, out = now.date(), []
    say = lambda v, s: out.append((v, s))  # noqa: E731
    if not is_trading_day(F):
        return [(OVER, f"{F} is not a trading day: nothing is due")]
    state = Path(env["QUANTT_STATE_DIR"])
    day, t = state / F.isoformat(), config.times(config.close_et(F, config.expected_close(F)))
    if (day / "DONE").exists():
        return [(OVER, f"today's send has already finished ({(day / 'DONE').read_text().strip()[:80]})")]
    if (day / "STARTED").exists():
        return [(STOP, "a send STARTED today and has not finished; no later slot sends again. If none is running now, "
                       "read the order log and IBKR's open orders before anything else")]
    if now >= t["refuse_from"]:
        return [(STOP, f"it is {now:%H:%M}, and no send starts from {t['refuse_from']:%H:%M}")]

    # the switches
    dry = env.get("DRY_RUN")
    say(*((OK, "sending is on (DRY_RUN=0)") if dry == "0" else (STOP, f"sending is off: {UNIT} is loaded with DRY_RUN={dry}")))
    if run.staging(env):
        say(STOP, "this is a rehearsal install, which never sends")
    # An approval for the day is judged first, as the send does: a wrong one beats AUTO_ARMED (release check, 2026-12-27).
    if (day / "APPROVED").exists():
        say(UNKNOWN, "one exact list is approved for today, and the send refuses any other, AUTO_ARMED or not. Only the "
                     "send can tell whether its list is that one")
    elif (state / "AUTO_ARMED").exists():
        say(OK, "every list is approved in advance (AUTO_ARMED)")
    else:
        say(STOP, "nothing is approved: no AUTO_ARMED and no approval for today")
    clone = books.books_clone(env)
    halts = run.twin_halts(types.SimpleNamespace(own_clone=own_clone), clone)
    halts += [f"{state / 'HALT'} exists"] if os.path.lexists(state / "HALT") else []
    say(*((STOP, "halted: " + "; ".join(halts)) if halts else (OK, "no halt")))
    nxt, slot = timer.get("NextElapseUSecRealtime", ""), next((s for s in t["slots"] if s >= now), None)
    if slot is None:
        say(STOP, "every slot has passed and no send STARTED")
    elif timer.get("ActiveState") != "active":
        say(STOP, f"the send's timer is {timer.get('ActiveState', 'not there')}: nothing starts the send")
    else:
        m = re.search(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) E[SD]T", nxt)
        due = dt.datetime.fromisoformat(m.group(1)).replace(tzinfo=ET) if m else None
        # Earlier than the slot is right: the timer also fires at the early close's times, and those runs idle.
        say(*((UNKNOWN, f"when the send's timer next fires could not be read ({nxt or 'nothing given'})") if due is None
              else (OK, f"the send's timer is on, next {due:%H:%M}") if due.date() == F and due <= slot
              else (STOP, f"the send's timer next fires {due:%Y-%m-%d %H:%M}, after today's {slot:%H:%M} slot")))

    # the Gateway
    port = int(env["QUANTT_IBKR_PORT"])
    seen = json.loads((state / "status.json").read_text())
    g = seen.get("gateway") or {}
    at = dt.datetime.fromisoformat(g["at"]).astimezone(ET) if g.get("at") else None
    # The newest probe that should have spoken by now. One that finds the Gateway busy, or dies, leaves no word, and the
    # reading before it must not stand in for it.
    probes = [dt.datetime.combine(F, p, tzinfo=ET) for p in config.PROBE_ET]
    since = max((p for p in probes if p + PROBE_TAKES <= now), default=dt.datetime.combine(F, dt.time(0), tzinfo=ET))
    if not port_open(port):
        say(STOP, "the broker's Gateway is NOT logged in: nothing listens on its port. This is December's fault. "
                  "Restart it now: docs/RUNBOOK.md 9.5")
    elif at is None or at < since:
        say(UNKNOWN, "the Gateway's port is open, and the last login on record is "
                     + (f"{at:%Y-%m-%d %H:%M}" if at else "none") + f": the {since:%H:%M} probe left no word")
    elif not g.get("logged_in"):
        say(STOP, f"the Gateway's port is open and the last look, at {at:%H:%M}, could not log in: {g.get('why')}")
    else:
        say(OK, f"the Gateway answered a login at {at:%H:%M}")
        for key, what in (("open_orders", "open order(s)"), ("executions_today", "execution(s) today")):
            if g.get(key):
                say(STOP, f"the login at {at:%H:%M} saw {g[key]} {what} on the account, and the send refuses on any")
    c = seen.get(run.COMPARED) or {}
    cat = dt.datetime.fromisoformat(c["at"]).astimezone(ET) if c.get("at") else None
    if cat is None or cat < since:
        say(UNKNOWN, f"the positions have not been compared with our record since {since:%H:%M} today")
    elif c.get("names_n"):
        say(STOP, f"{c['names_n']} holding(s) at IBKR differ from our record ({', '.join(c.get('names') or [])}), seen at "
                  f"{cat:%H:%M}: the send refuses every book until each is explained")
    elif c.get("why"):
        say(UNKNOWN, f"the positions could not be compared at {cat:%H:%M}: {c['why']}")
    else:
        say(OK, f"IBKR's positions matched our record at {cat:%H:%M}, names held apart left out")
    # A name held apart (hold_one.py) is in none of that comparison, and holds the books it could put out. On
    # 2026-12-28 this look counted 184 orders and named no holding while one short held two of the three books.
    one = seen.get(hold_one.SECTION) or {}
    apart = one.get("symbols") or {}
    oat = dt.datetime.fromisoformat(one["at"]).astimezone(ET) if one.get("at") else None
    if apart and (oat is None or oat < since):
        say(UNKNOWN, f"{', '.join(sorted(apart))} was held apart, and nothing has read it since {since:%H:%M} today")

    # the record and the books
    pend = guard.pending_in_logs(state, now)               # rule 2: the send refuses while an earlier set is unfilled
    if pend:
        say(STOP, f"the order log has {len(pend)} order(s) sent for an auction that has not closed: no second set goes")
    late = run.unbooked(state, F)
    say(*((STOP, f"the session(s) {', '.join(late)} were sent and never booked") if late
          else (OK, "every earlier session is booked")))
    led, _ = run.read_ledger(state)
    states = books.book_states(env)
    reads = books.read_books(states, F, previous_trading_day(F))
    stopped = {}                                           # {book: the names held apart that hold it too}
    for sym, e in sorted(apart.items()):
        if e["books_held"] is None:                        # a probe wrote it, and a probe judges no book
            has = sorted({b for slug, sh in ledger.shares_of(led).items() if sym in sh and (b := quarantine._book_of(slug))}
                         | set(hold_one.last_orders(state, F, [sym])[sym]["books"]))      # sold out last session: still its book's
            say(PART, f"{sym} is held apart ({e['mark']}) and gets no order. It may hold every book that has it: "
                      f"{', '.join(has) or 'none'}. Only the send, or a dry one, judges which")
        else:
            say(PART, f"{sym} is held apart ({e['mark']}) and gets no order")
            for b in e["books_held"]:
                stopped.setdefault(b, []).append(sym)
    if apart:
        # The probe's own file has the figures that status.json leaves out, and the sender's rule needs them. It is the
        # newest probe that was due, not the record's own writer: a dry run since then writes that record and no file.
        files = [json.loads(p.read_text()) for p in sorted((state / "probe").glob("*.json"))]
        last = max(files, key=lambda p: dt.datetime.fromisoformat(p["at"]), default=None)
        full = (last or {}).get(hold_one.SECTION)
        if full is None or set(full) != set(apart) or dt.datetime.fromisoformat(last["at"]).astimezone(ET) < since:
            say(UNKNOWN, f"the {since:%H:%M} probe's own file on the names held apart is not there or names others, so whether "
                         "they stop every book is not known")
        else:
            for why in run.held_unaccounted(state, F, full):   # its sentence has share counts, so only the name is said
                say(STOP, f"the send would refuse every book: its last order in {why.split()[0]} is not accounted for, and a second "
                          "fill cannot be told from a distribution. The probe's output says why")
    waiting = 0
    for name, r in list(reads.items()):
        off = books.book_not_armed(name, states[name], unit_env, (own_clone, clone)) \
            or books.revert_barrier(name, states[name], F) \
            or (f"the last send or dry run held it for {', '.join(stopped[name])}" if name in stopped else None)
        if off:
            reads[name] = books.hold(name, off)
            say(PART, f"{name} will not trade: {off}")
        elif r.status == "decided":
            say(OK, f"{name} has its plan for today")
        elif name == "events" and now < t["slots"][0] - dt.timedelta(minutes=9):
            waiting += 1                                   # its last plan is made ten minutes before the first slot
            say(LATER, f"events has no plan it can send yet, and decides once more at {t['slots'][0] - dt.timedelta(minutes=10):%H:%M}: {r.why}")
        else:
            say(PART, f"{name} will not trade: {r.why}")
    if not waiting and all(r.status != "decided" for r in reads.values()):
        say(STOP, "no book has a plan it can send")

    # the time
    held = ledger.totals(led)
    want = combine.combined(combine.slug_plans(reads, ledger.shares_of(led)))
    moves = [(held.get(s, 0), want.get(s, 0)) for s in set(held) | set(want) if held.get(s, 0) != want.get(s, 0)]
    n = sum(2 if a * b < 0 else 1 for a, b in moves)       # a change of side goes as two orders
    pace = seconds_an_order(state, F.isoformat())
    if n == 0:
        say(NONE, "no holding would change, so no order is due")
    elif pace is None:
        say(UNKNOWN, f"at most {n} order(s); no earlier send's log gives a pace, so whether they fit is not known")
    else:
        fits = {s: max(0, int(((t["place_by"] - s).total_seconds() - START_S) / pace)) for s in t["slots"] if s >= now}
        room = "; ".join(f"from {s:%H:%M} room for {k}" for s, k in fits.items()) or "a slot is running now"
        first = next(iter(fits.values()), None)
        say(PART if first is not None and n > first else OK,
            f"at most {n} order(s) at {pace:.1f} s each: {room}" + ("" if first is None or n <= first else
                                                                    f". About {n - first} would be cut off, the smallest"))
    return out


def report(found: list, now: dt.datetime, out) -> int:
    worst = next(w for w in WORDS if any(v == w[0] for v, _ in found))
    print(f"{worst[2]}  ({now:%Y-%m-%d %H:%M} New York)", file=out)
    for v, s in sorted(found, key=lambda x: [w[0] for w in WORDS].index(x[0])):
        print(f"  {v:<8}{s}", file=out)
    print("  NOT LOOKED AT: buying power, corporate actions, anything at IBKR since that login. The send checks each.", file=out)
    return worst[1]


def main(argv=None, out=None) -> int:
    out = out or sys.stdout
    ap = argparse.ArgumentParser(prog="will_it_send")
    ap.add_argument("--at", type=dt.datetime.fromisoformat, metavar="YYYY-MM-DDTHH:MM",
                    help="a rehearsal: judge today's files as if it were this New York time")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(CLONE))
    ET = ZoneInfo("America/New_York")
    now = a.at.replace(tzinfo=ET) if a.at else dt.datetime.now(ET)
    if a.at:
        print("REHEARSAL, not a look at the machine at that time:", file=out)
    try:
        if not CLONE.is_dir():
            raise OSError(f"{CLONE} is not there")
        env = dict(x.split("=", 1) for x in shlex.split(loaded(UNIT, "Environment").get("Environment", "")) if "=" in x)
        free = memory_free()
        if free < MEMORY_KB:
            raise MemoryError(f"{free // 1024} MB free on the machine; this look needs {MEMORY_KB // 1024} to stay out of the send's way")
        found = look(env, now, unit_env=lambda u: loaded(u, "Environment").get("Environment", ""), own_clone=CLONE,
                     timer=loaded(TIMER, "ActiveState", "NextElapseUSecRealtime"), port_open=listening)
    except Exception as e:  # noqa: BLE001 -- any trouble reading is an answer of its own, and never READY
        found = [(UNKNOWN, f"the look itself failed: {type(e).__name__}: {e}")]
    return report(found, now, out)


if __name__ == "__main__":
    sys.exit(main())
