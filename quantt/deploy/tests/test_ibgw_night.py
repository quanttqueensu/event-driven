"""The Gateway's night (quantt/deploy/ibc_config.py, THE NIGHT) and its login check
(quantt/deploy/vm/ibgw_login_check.py), RUN here against a local fake Gateway.

Why (2026-12-24): the in-process restart at 03:00 hung on 2026-12-09, -15 and -22. Pinned here: the Gateway
is told to close, never to restart itself; its own daily stop falls while it is down; every start removes a
saved session, so it logs in; nothing starts in the same minute as another job on that VM; the login check
says "not logged in" only when the Gateway gives no API session, says nothing when it cannot tell, sends
nothing but a greeting and a start message, and prints no account."""
from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import os
import re
import shutil
import socket
import struct
import subprocess
import threading
from pathlib import Path

import pytest

from quantt.deploy import ibc_config as C
from quantt.deploy import install_vm as iv

REPO = Path(__file__).resolve().parents[3]
VM = REPO / "quantt/deploy/vm"
CHECK, DOG, RUN = VM / "ibgw_login_check.py", VM / "ibgw_watchdog.sh", VM / "ibgw_run.sh"
INSTALL = REPO / "quantt/deploy/install_twin_vm.sh"
RESTART_S = int(re.search(r"^RestartSec=(\d+)$", INSTALL.read_text(), re.M)[1])
ACCOUNT = "DU0000000"                            # made up


# ---------------------------------------------------------------- the settings IBC gets

def settings() -> dict:
    text = C.render({C.ENV_USERNAME: "u", C.ENV_PASSWORD: "p"}, api_port=4002, order_precautions="bypass")
    return dict(ln.split("=", 1) for ln in text.splitlines() if "=" in ln and not ln.startswith("#"))


def at(hm: str, day: int = 7) -> dt.datetime:    # 2026-12-07 is a Monday
    return dt.datetime.strptime(f"2026-12-{day:02d} {hm}", "%Y-%m-%d %H:%M")


def test_the_gateway_closes_every_night_and_never_restarts_itself():
    kv = settings()
    assert not kv.get("AutoRestartTime")                        # set, IBC would clear the logoff for it
    assert re.fullmatch(r"\d\d:\d\d", kv["ClosedownAt"])       # no weekday: IBC closes it every day
    close = at(kv["ClosedownAt"])
    own_stop = dt.datetime.strptime(f"2026-12-07 {kv['AutoLogoffTime']}", "%Y-%m-%d %I:%M %p")
    # the Gateway's own daily stop, which cannot be switched off, falls while the Gateway is down
    assert close < own_stop < close + dt.timedelta(seconds=RESTART_S) - dt.timedelta(minutes=1)
    # well into the night, as the restart has been since November: IBKR's reset hours are not relied on [U], docs/REFERENCES.md
    assert close > at("02:00")


def test_sundays_cold_restart_follows_the_token_expiry_and_comes_before_mondays_close():
    kv = settings()
    cold = at(kv["ColdRestartTime"], 6)                         # Sunday
    assert cold > at("01:00", 6)
    # IBC schedules whichever of its two times comes first: from Sunday's start, the cold restart does
    assert at(kv["ClosedownAt"], 6) + dt.timedelta(seconds=RESTART_S) < cold < at(kv["ClosedownAt"], 7)


def test_the_watchdog_knows_the_closedown_and_checks_after_a_login_had_time():
    dog, close = DOG.read_text(), at(C.CLOSEDOWN)
    assert re.search(r'^CLOSEDOWN="(\d{4})"', dog, re.M)[1] == C.CLOSEDOWN.replace(":", "")
    up = close + dt.timedelta(seconds=RESTART_S)
    first = at(re.findall(r"^OnCalendar=Mon\.\.Fri \*-\*-\* (\d\d:\d\d):00$", INSTALL.read_text(), re.M)[0])
    min_up = int(re.search(r"^MIN_UP_S=(\d+)", dog, re.M)[1])
    assert first - up > dt.timedelta(seconds=min_up + 60)       # else the first check only says STARTING
    lo, hi = re.search(r'-ge (0\d{3}) \] && \[ "\$\{hm\}" -lt (0\d{3}) \]; then\n    refuse', dog).groups()
    assert at(f"{lo[:2]}:{lo[2:]}") < close and up < at(f"{hi[:2]}:{hi[2:]}") < first


# ---------------------------------------------------------------- nothing in the same minute as another job

def fires(cal: str) -> set:
    """{(weekday 1-7, 'HH:MM')} of one OnCalendar line of the forms this repository writes."""
    days, _, clock = ("Mon..Sun " + cal if cal.startswith("*") else cal).partition(" ")
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    on = set()
    for d in days.split(","):
        a, _, b = d.partition("..")
        on |= set(range(names.index(a) + 1, names.index(b or a) + 2))
    assert clock.startswith("*-*-* "), cal

    def part(p: str, n: int) -> set:
        out = set()
        for x in p.split(","):
            a, _, b = x.partition("..")
            out |= set(range(n)) if x == "*" else set(range(int(a), int(b or a) + 1))
        return out
    h, m = clock[6:].split(":")[:2]
    return {(d, f"{hh:02d}:{mm:02d}") for d in on for hh in part(h, 24) for mm in part(m, 60)}


def other_jobs() -> dict:
    """Every timer the repository's installers put on that VM, but the watchdog's own."""
    out = {}
    for j in (*iv.VM_JOBS, *iv.C4_VM_JOBS, *iv.REPORT_JOBS):
        out[j.timer] = iv.oncalendar(j.job.schedule)
    twin = INSTALL.read_text()
    joined = twin.replace("\\\n", " ")
    for ph, cals in re.findall(r'^\s*timer ([a-z-]+) (".*")$', joined, re.M):
        out[f"quantt-twin-{ph}.timer"] = re.findall(r'"([^"]+)"', cals)
    # every script in the repository that writes a timer, so a new installer is counted without an edit here
    for f in sorted({*REPO.glob("*/**/deploy/**/*.sh")} - {INSTALL}):
        cals = re.findall(r"^OnCalendar=([^$\n]+)$", f.read_text(), re.M)
        if cals:
            out[str(f.relative_to(REPO))] = cals
    feed = (REPO / "scripts/ops/deploy/install_c4_shadow_feed_vm.sh").read_text()
    out["c4 shadow feed"] = re.search(r'^CALENDARS="([^"]+)"', feed, re.M)[1].split("|")
    assert {"quantt-cef-session.timer", "quantt-c4-session.timer", "quantt-cef-pnl.timer", "quantt-twin-send.timer",
            "quantt/sleeves/deploy/install_events_vm.sh", "shadow/deploy/install_shadow_vm.sh",
            "dashboard/deploy/install_site_vm.sh"} <= set(out) and all(out.values()), sorted(out)
    return out


def test_no_gateway_step_starts_in_the_same_minute_as_another_job():
    """944 MB, and until 2026-12-24 the 03:00 restart started with the core's and C4's hourly jobs."""
    up = (at(C.CLOSEDOWN) + dt.timedelta(seconds=RESTART_S)).strftime("%H:%M")
    # the cold restart starts the Gateway again at once, inside ibcstart.sh's own loop, not through systemd
    mine = [f"*-*-* {C.CLOSEDOWN}:00", f"*-*-* {up}:00", f"Sun *-*-* {C.COLD_RESTART}:00"]
    t = INSTALL.read_text()
    w = t[t.index("unit_file quantt-ibgw-watchdog.timer"):]
    mine += re.findall(r"^OnCalendar=(.+)$", w[:w.index("\nUNIT\n")], re.M)
    assert len(mine) == 9
    for name, cals in other_jobs().items():
        theirs = set().union(*(fires(c) for c in cals))
        for c in mine:
            assert not fires(c) & theirs, (c, name)


LOOKS_LIKE = [("closed", ("0",), "03:08"), ("mute", ("0",), "03:08"), ("mute", ("30",), "03:08"),
              ("mute", ("30",) * 4 + ("0",), "03:08"),       # 03:23's sixth look then falls at 03:30:00
              ("closed", ("0",), "00:01")]           # the last: not restarted tonight, so restarted at once


@pytest.mark.parametrize("days,dow", [("Mon..Fri", "2"), ("Sun", "7")])
def test_no_restart_the_watchdog_makes_starts_in_the_same_minute_as_another_job(tmp_path, days, dow):
    """The review of 2835d551, item 2: a run's start missed every other job, and its restart did not. A port
    closed at 11:43 restarted at 11:45:00, with the events plan; one that hung up at once, at 03:30, 04:30, 08:50
    and 15:00. Every slot is run with a moving clock: closed, hanging up, silent, and changing between them."""
    from quantt.deploy.tests.test_ibgw_watchdog import day, slot_times
    seen = set()
    for i, (kind, took, started) in enumerate(LOOKS_LIKE):
        for j, slot in enumerate(slot_times(days)):
            # logins fail until this slot and work after, so the run ends at its first look after the restart
            restarted, runs = day(tmp_path / f"{i}-{j}", [slot], heals=slot, kind=kind, took=took, dow=dow, started=started)
            assert len(restarted) == 1 and runs[0][1:] == (0, "UP"), (slot, kind, took, runs)
            seen.add(f"{restarted[0] // 3600:02d}:{restarted[0] // 60 % 60:02d}")
    assert len(seen) >= 3
    for name, cals in other_jobs().items():
        theirs = {m for d, m in set().union(*(fires(c) for c in cals)) if (d <= 5) == (dow == "2") and d != 6}
        assert not seen & theirs, (name, sorted(seen & theirs))


# ---------------------------------------------------------------- every start is a full login

def test_every_start_of_the_unit_removes_a_saved_session_first(tmp_path):
    """ibcstart.sh resumes a session without a login when it finds a file named `autorestart` under Jts."""
    run, jts, ibc, fake = (tmp_path / n for n in ("run", "Jts", "ibc", "fake"))
    for d in (run, jts / "ibgateway/1050/jars", jts / "ibgateway/1050/jre/bin", jts / "abcdef", ibc / "scripts", fake):
        d.mkdir(parents=True)
    (run / "config.ini").write_text("x")
    (jts / "abcdef/autorestart").write_text("session")
    (jts / "abcdef/keep.xml").write_text("settings")
    for p, body in ((ibc / "scripts/ibcstart.sh", f'echo "IBC sees: [$(find {jts} -name autorestart)]"'),
                    (jts / "ibgateway/1050/jre/bin/java", ":"), (fake / "xauth", "cat > /dev/null"),
                    (fake / "Xvfb", "exec /bin/sleep 30 > /dev/null 2>&1"), (fake / "sleep", ":")):
        p.write_text(f"#!/bin/sh\n{body}\n")
        p.chmod(0o755)
    script = tmp_path / "ibgw_run.sh"
    script.write_text(RUN.read_text().replace("  /run/*) ;;", f"  {run}/*) ;;"))
    r = subprocess.run(["sh", str(script), "1050", str(jts), str(ibc), str(run / "config.ini")], text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
                       env={**os.environ, "PATH": f"{fake}:{os.environ['PATH']}"})
    assert r.returncode == 0 and "IBC sees: []" in r.stdout, r.stdout
    assert "removed before this start: 1" in r.stdout and "abcdef" not in r.stdout
    assert (jts / "abcdef/keep.xml").exists()                  # its settings are not touched


# ---------------------------------------------------------------- the login check, against a fake Gateway

def frame(*fields) -> bytes:
    body = b"".join(str(f).encode() + b"\0" for f in fields)
    return struct.pack(">I", len(body)) + body


HELLO = frame(178, "20261224 03:25:00 EST")
LOGGED_IN = frame(9, 1, 1) + frame(4, 2, -1, 2104, "farm ok") + frame(15, 1, f"{ACCOUNT},")


class Gateway:
    """One accepted connection: `hello` answers the greeting and `after` the start message; None says nothing,
    "" hangs up. `got` keeps every byte it was sent."""

    def __init__(self, hello=HELLO, after=LOGGED_IN):
        self.hello, self.after, self.got = hello, after, b""
        self.s = socket.socket()
        self.s.bind(("127.0.0.1", 0))
        self.s.listen(8)
        self.port = self.s.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            with c, contextlib.suppress(ConnectionError):     # a client that left early is the test's own business
                for n, reply in ((4 + 4 + 9, self.hello), (4 + 9, self.after)):
                    while len(self.got) < n and (b := c.recv(4096)):
                        self.got += b
                    if reply == b"":
                        break
                    if reply is not None:
                        c.sendall(reply)
                while reply != b"" and (b := c.recv(4096)):     # the client hangs up first
                    self.got += b


def ask(tmp_path, port: int, wait: str = "0.6", lock: Path | None = None):
    if lock is None:
        lock = tmp_path / ".gateway.lock"
        lock.touch()
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", str(CHECK), "--port", str(port), "--lock", str(lock),
                        "--wait", wait], capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout + r.stderr


def test_a_logged_in_gateway_reads_logged_in_and_no_account_is_printed(tmp_path):
    gw = Gateway()
    rc, said = ask(tmp_path, gw.port, wait="10")
    assert rc == 0 and "logged in" in said and "1 account(s)" in said and ACCOUNT not in said


def test_it_sends_only_the_greeting_and_the_start_message(tmp_path):
    """The whole of what it can say, byte for byte as the twin's own library says it."""
    gw = Gateway()
    assert ask(tmp_path, gw.port, wait="10")[0] == 0
    client = pytest.importorskip("ib_async.client")
    offer = b"v%d..%d" % (client.Client.MinClientVersion, client.Client.MaxClientVersion)
    assert gw.got == b"API\0" + struct.pack(">I", len(offer)) + offer + frame(71, 2, 35, "")
    ids = re.findall(r'^\s*IDS="([\d ]+)"$', INSTALL.read_text(), re.M)
    assert len(ids) == 2 and not any("35" in i.split() for i in ids)          # never one of the twin's


@pytest.mark.parametrize("gw", [
    dict(hello=None),                                                # the port listens and nothing answers
    dict(hello=b""),                                                 # it hangs up on the greeting
    dict(after=None),                                                # a version, then silence
    dict(after=b""),
    dict(after=frame(9, 1, 1) + frame(15, 1, "")),                   # a session with no account
    dict(after=frame(15, 1, f"{ACCOUNT},"))])                        # an account and no order id
def test_an_open_port_without_an_api_session_is_not_logged_in(tmp_path, gw):
    rc, said = ask(tmp_path, Gateway(**gw).port)
    assert rc == 41 and len(said.splitlines()) == 1 and ACCOUNT not in said, said


def test_a_closed_port_is_not_logged_in(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    assert ask(tmp_path, port)[0] == 41


@pytest.mark.parametrize("hello", [b"HTTP/1.1 400 Bad Request\r\n\r\n", frame("maintenance"), struct.pack(">I", 1 << 30)])
def test_an_answer_it_does_not_understand_is_never_a_logout(tmp_path, hello):
    """A changed protocol would otherwise restart a healthy Gateway three times a day."""
    assert ask(tmp_path, Gateway(hello=hello).port, wait="10")[0] == 20


def test_a_client_id_in_use_is_not_judged(tmp_path):
    gw = Gateway(after=frame(4, 2, -1, 326, "Unable to connect as the client id is already in use"))
    assert ask(tmp_path, gw.port, wait="10")[0] == 3


def test_a_twin_command_holding_the_lock_is_never_disturbed(tmp_path):
    gw, lock = Gateway(), tmp_path / ".gateway.lock"
    lock.write_text("pid 1 client 31 mode trade\n")
    with open(lock) as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        rc, said = ask(tmp_path, gw.port, lock=lock)
        assert rc == 3 and gw.got == b""                             # not even connected
    assert lock.read_text() == "pid 1 client 31 mode trade\n"        # and the holder's own note stands
    assert ask(tmp_path, gw.port, wait="10", lock=lock)[0] == 0


def test_it_never_makes_the_lock_or_follows_a_link_to_one(tmp_path):
    gw, real, link = Gateway(), tmp_path / "real", tmp_path / "link"
    real.touch()
    link.symlink_to(real)
    for bad in (tmp_path / "absent", link):
        assert ask(tmp_path, gw.port, lock=bad)[0] == 20
    assert not (tmp_path / "absent").exists() and gw.got == b""


@pytest.mark.parametrize("hello,rc,verdict", [(HELLO, 0, "OK"), (b"", 0, "WOULD-RESTART")])
def test_the_watchdog_and_the_real_login_check_together(tmp_path, hello, rc, verdict):
    """The two files as installed, side by side: only the system commands around them are fakes."""
    from quantt.deploy.tests.test_ibgw_watchdog import DEFAULTS, FAKES
    gw, d = Gateway(hello=hello), tmp_path / "fake"
    d.mkdir()
    fakes = {**FAKES, "runuser": '#!/bin/sh\n[ "$1 $2 $3" = "-u quantt --" ] || exit 9\nshift 3\nexec "$@"\n'}
    for name, body in fakes.items():
        (d / name).write_text(body)
        (d / name).chmod(0o755)
    for k, v in {**DEFAULTS, "open_line": f"LISTEN 0 50 *:{gw.port} *:*", "ss_seq": "open", "calls": ""}.items():
        (d / k).write_text(f"{v}\n")
    for f in (DOG, CHECK):
        shutil.copy(f, tmp_path / f.name)
    (tmp_path / ".gateway.lock").touch()
    r = subprocess.run(["sh", str(tmp_path / DOG.name), "--port", str(gw.port), "--lock", str(tmp_path / ".gateway.lock"),
                        "--record", str(tmp_path / "rec"), "--dry"], capture_output=True, text=True, timeout=60,
                       env={**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "FAKE_DIR": str(d)})
    assert r.returncode == rc, r.stdout + r.stderr
    assert (tmp_path / "rec").read_text().split()[2] == verdict
