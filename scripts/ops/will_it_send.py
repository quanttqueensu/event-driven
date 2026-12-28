"""Before the send: will today's session send its orders? One word, and every reason it would not.

    ssh quantt-vm 'cd / && sudo -n -u quantt /home/quantt/venv-twin/bin/python -B -I -' < scripts/ops/will_it_send.py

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

WHAT IT CANNOT SEE is said in the last line: buying power, open orders at IBKR and corporate actions are
looked at by the send alone. The positions are compared by the probe, which this reads.

READ ONLY. It writes nothing, sends nothing, opens no socket (a second client would take the Gateway
from the send), reads no key and prints no position. It is read from standard input, so it needs no install.

Exit 0 READY. 1 WILL SEND NOTHING. 2 WILL NOT SEND EVERYTHING. 3 NOT YET or CANNOT TELL. No verdict line
at all means nobody looked.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shlex
import subprocess
import sys
import types
from pathlib import Path
from zoneinfo import ZoneInfo

CLONE = Path("/home/quantt/prod/quantt-twin")
UNIT, TIMER = "quantt-twin-send.service", "quantt-twin-send.timer"
OK, STOP, PART, LATER, UNKNOWN = "ok", "STOP", "PART", "LATER", "UNKNOWN"
WORDS = ((STOP, 1, "WILL SEND NOTHING"), (PART, 2, "WILL NOT SEND EVERYTHING"), (UNKNOWN, 3, "CANNOT TELL"),
         (LATER, 3, "NOT YET: nothing is wrong so far"), (OK, 0, "READY"))
START_S = 40            # from a slot's timer to the first order: 34 s on 7 December 2026, the longest on record here
LOGS = 5                # how many past sends the pace is read from; the slowest counts
FRESH = dt.timedelta(hours=4)      # the 12:00 probe still counts at 15:23, the 09:00 one does not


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


def look(env: dict, now: dt.datetime, *, unit_env, own_clone: Path, timer: dict, port_open) -> list:
    """[(verdict, sentence)] for the session of `now`'s date. `env` is the send unit's loaded environment."""
    from ops.schedule.nyse_calendar import is_trading_day, previous_trading_day
    from quantt.session.gate import ET
    from quantt.sleeves import ledger
    from quantt.twin import books, combine, config, guard, run
    now = now.astimezone(ET)
    F, out = now.date(), []
    say = lambda v, s: out.append((v, s))  # noqa: E731
    if not is_trading_day(F):
        return [(OK, f"{F} is not a trading day: nothing is due")]
    state = Path(env["QUANTT_STATE_DIR"])
    day, t = state / F.isoformat(), config.times(config.close_et(F, config.expected_close(F)))
    if (day / "DONE").exists():
        return [(OK, f"today's send has already finished ({(day / 'DONE').read_text().strip()[:80]})")]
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
    if (state / "AUTO_ARMED").exists():
        say(OK, "every list is approved in advance (AUTO_ARMED)")
    elif (day / "APPROVED").exists():
        say(OK, "a list is approved for today; the send refuses if its orders are not that list")
    else:
        say(STOP, "nothing is approved: no AUTO_ARMED and no approval for today")
    clone = books.books_clone(env)
    halts = run.twin_halts(types.SimpleNamespace(own_clone=own_clone), clone)
    halts += [f"{state / 'HALT'} exists"] if os.path.lexists(state / "HALT") else []
    say(*((STOP, "halted: " + "; ".join(halts)) if halts else (OK, "no halt")))
    nxt = timer.get("NextElapseUSecRealtime", "")
    say(*((OK, f"the send's timer is on, next {nxt or 'not given'}") if timer.get("ActiveState") == "active"
          else (STOP, f"the send's timer is {timer.get('ActiveState', 'not there')}: nothing starts the send")))

    # the Gateway
    port = int(env["QUANTT_IBKR_PORT"])
    seen = json.loads((state / "status.json").read_text())
    g = seen.get("gateway") or {}
    at = dt.datetime.fromisoformat(g["at"]).astimezone(ET) if g.get("at") else None
    if not port_open(port):
        say(STOP, "the broker's Gateway is NOT logged in: nothing listens on its port. This is December's fault. "
                  "Restart it now: docs/RUNBOOK.md 9.5")
    elif at is None or now - at > FRESH or at.date() != F:
        say(UNKNOWN, f"the Gateway's port is open and nobody has logged in through it since {at:%Y-%m-%d %H:%M}"
            if at else "the Gateway's port is open and no login has ever been recorded")
    elif not g.get("logged_in"):
        say(STOP, f"the Gateway's port is open and the last look, at {at:%H:%M}, could not log in: {g.get('why')}")
    else:
        say(OK, f"the Gateway answered a login at {at:%H:%M}")
    c = seen.get(run.COMPARED) or {}
    cat = dt.datetime.fromisoformat(c["at"]).astimezone(ET) if c.get("at") else None
    if cat is None or cat.date() != F:
        say(UNKNOWN, "today's positions have not been compared with our record")
    elif c.get("names_n"):
        say(STOP, f"{c['names_n']} holding(s) at IBKR differ from our record ({', '.join(c.get('names') or [])}), seen at "
                  f"{cat:%H:%M}: the send refuses every book until each is explained")
    elif c.get("why"):
        say(UNKNOWN, f"the positions could not be compared at {cat:%H:%M}: {c['why']}")
    else:
        say(OK, f"IBKR's positions matched our record at {cat:%H:%M}")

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
    waiting = 0
    for name, r in list(reads.items()):
        off = books.book_not_armed(name, states[name], unit_env, (own_clone, clone)) \
            or books.revert_barrier(name, states[name], F)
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
    if pace is None:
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
    print("  NOT LOOKED AT: buying power, open orders at IBKR, corporate actions. The send checks each.", file=out)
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
        found = look(env, now, unit_env=lambda u: loaded(u, "Environment").get("Environment", ""), own_clone=CLONE,
                     timer=loaded(TIMER, "ActiveState", "NextElapseUSecRealtime"), port_open=listening)
    except Exception as e:  # noqa: BLE001 -- any trouble reading is an answer of its own, and never READY
        found = [(UNKNOWN, f"the look itself failed: {type(e).__name__}: {e}")]
    return report(found, now, out)


if __name__ == "__main__":
    sys.exit(main())
