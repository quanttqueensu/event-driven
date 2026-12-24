"""The IB Gateway's watchdog (quantt/deploy/vm/ibgw_watchdog.sh) RUN here against fake `ss`, `systemctl`,
`ps`, `date` and `sleep` on PATH, and its units as install_twin_vm.sh writes them, read as text.

Why it exists (team lead 2026-12-21; EVIDENCE_LOG E-2026-12-21-01): IBC's 03:00 daily restart hung at
"Authenticating" on 2026-12-09 and 2026-12-15 with the API port closed until Sunday's cold restart, and
7 of the 8 sessions from 2026-12-09 to 2026-12-18 sent nothing; systemd saw a live process. What is
pinned: it restarts only a unit that is active, has run 10 minutes, and has no listener at three looks, or
an open port with nobody logged in at six (2026-12-24), or was not restarted tonight; never in a twin
window, in the nightly closedown, beside a running twin job or while a twin command holds the session lock;
at most once a slot and five times a New York date, so failed logins at night never spend the restart of
11:41 or 14:53; a person's stop is left alone; a Gateway the night did not start is a failed run; a failed `ss`, or a login check that could
not run, never reads as "logged out"; and the installer copies, writes, validates, enables and uninstalls
it, as root, at times outside every window. The login check itself and the night: test_ibgw_night.py."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
DOG = REPO / "quantt/deploy/vm/ibgw_watchdog.sh"
INSTALL = REPO / "quantt/deploy/install_twin_vm.sh"
OPEN = "LISTEN 0      50                 *:4002            *:*"
DNS = "LISTEN 0      4096   127.0.0.53%lo:53         0.0.0.0:*"

# Every value the fakes answer is a file in FAKE_DIR (state, pid, up, hm, dow, running, vnc, ...), so a test
# can change it during the looks: the fake `sleep` applies FAKE_DIR/on_sleep ("name=value" lines) once.
FAKES = {
    # each look pops the next line of ss_seq (open|closed|fail); the last line repeats
    "ss": r"""#!/bin/sh
f="$FAKE_DIR/ss_seq"; s="$(head -n 1 "$f")"
[ "$(wc -l < "$f" | tr -d ' ')" -gt 1 ] && { tail -n +2 "$f" > "$f.t"; mv "$f.t" "$f"; }
echo "ss $*" >> "$FAKE_DIR/calls"
[ "$s" = "fail" ] && exit 1
[ "$s" = "open" ] && cat "$FAKE_DIR/open_line"
cat "$FAKE_DIR/dns_line"
exit 0
""",
    "systemctl": r"""#!/bin/sh
echo "systemctl $*" >> "$FAKE_DIR/calls"
v() { cat "$FAKE_DIR/$1"; }
case "$1 $2 $3 $5" in
  "show -p ActiveState quantt-ibgw.service") v state; exit 0 ;;
  "show -p MainPID quantt-ibgw.service") v pid; exit 0 ;;
  "show -p ActiveState quantt-ibgw-vnc.service") v vnc; exit 0 ;;
esac
case "$1" in
  list-units) [ "$(v list_rc)" = "0" ] || exit 1
              [ -n "$(v running)" ] && echo "$(v running) loaded activating start QUANTT IBKR twin"; exit 0 ;;
  try-restart) [ -n "$(v after_restart)" ] && v after_restart > "$FAKE_DIR/ss_seq"
               [ -n "$(v after_login)" ] && v after_login > "$FAKE_DIR/login_seq"; exit "$(v restart_rc)" ;;
esac
exit 0
""",
    # the login check, as quantt: each call pops the next line of login_seq (a word below); the last repeats
    "runuser": r"""#!/bin/sh
echo "runuser $*" >> "$FAKE_DIR/calls"
f="$FAKE_DIR/login_seq"; s="$(head -n 1 "$f")"
[ "$(wc -l < "$f" | tr -d ' ')" -gt 1 ] && { tail -n +2 "$f" > "$f.t"; mv "$f.t" "$f"; }
case "$s" in
  in) echo "logged in: API version 178, 1 account(s)"; exit 0 ;;
  mute) echo "port 4002 is open but gave no API session within 30s"; exit 41 ;;
  busy) echo "a twin command holds the Gateway session lock"; exit 3 ;;
  *) echo "Traceback (most recent call last):"; echo "SomeError: x"; exit "$s" ;;
esac
""",
    "ps": '#!/bin/sh\necho "ps $*" >> "$FAKE_DIR/calls"\necho "  $(cat "$FAKE_DIR/up")"\n',
    "sleep": r"""#!/bin/sh
echo "sleep $*" >> "$FAKE_DIR/calls"
if [ -f "$FAKE_DIR/on_sleep" ]; then
  while IFS='=' read -r k val; do [ -n "$k" ] && printf '%s\n' "$val" > "$FAKE_DIR/$k"; done < "$FAKE_DIR/on_sleep"
  rm -f "$FAKE_DIR/on_sleep"
fi
exit 0
""",
    "date": r"""#!/bin/sh
case "$1" in
  +%u) cat "$FAKE_DIR/dow" ;;
  +%H%M) cat "$FAKE_DIR/hm" ;;
  +%M%S) echo "$(cut -c3-4 "$FAKE_DIR/hm")00" ;;
  +%Y-%m-%d) echo "2026-12-22" ;;
  "+%Y-%m-%d %H:%M:%S") echo "2026-12-22 $(cut -c1-2 "$FAKE_DIR/hm"):$(cut -c3-4 "$FAKE_DIR/hm"):00" ;;
  *) echo "fake date: unexpected $*" >&2; exit 9 ;;
esac
""",
}
LOCK = "/home/quantt/quantt_state/twin/.gateway.lock"      # only passed on: the fake runuser opens nothing
DEFAULTS = {"state": "active", "pid": "4242", "up": "1291913", "hm": "0845", "dow": "2", "running": "",
            "vnc": "inactive", "list_rc": "0", "after_restart": "", "restart_rc": "0", "open_line": OPEN,
            "dns_line": DNS, "login_seq": "in", "after_login": ""}


def run(tmp_path, seq, *extra, record_lines=(), on_sleep=None, **vals):
    """Run the watchdog; `vals` override DEFAULTS; `on_sleep` ({name: value}) is applied at the first
    `sleep`, i.e. during the looks. Returns (exit, stdout, stderr, calls, record lines)."""
    d = tmp_path / "fake"
    d.mkdir(parents=True, exist_ok=True)
    for name, body in FAKES.items():
        (d / name).write_text(body)
        (d / name).chmod(0o755)
    for k, v in {**DEFAULTS, **vals}.items():
        (d / k).write_text("\n".join(v) + "\n" if isinstance(v, (list, tuple)) else f"{v}\n")
    if on_sleep:
        (d / "on_sleep").write_text("".join(f"{k}={v}\n" for k, v in on_sleep.items()))
    (d / "ss_seq").write_text("\n".join(seq) + "\n")
    (d / "calls").write_text("")
    rec = tmp_path / "ibgw-watchdog.record"
    if record_lines:
        rec.write_text("\n".join(record_lines) + "\n")
    e = {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "FAKE_DIR": str(d)}
    r = subprocess.run(["sh", str(DOG), "--port", "4002", "--lock", LOCK, "--record", str(rec), *extra],
                       capture_output=True, text=True, env=e, timeout=30)
    calls = (d / "calls").read_text().splitlines()
    lines = rec.read_text().splitlines() if rec.exists() else []
    return r.returncode, r.stdout, r.stderr, calls, lines


def restarts(calls):
    return [c for c in calls if c.startswith(("systemctl restart", "systemctl try-restart"))]


def verdicts(lines):
    return [ln.split()[2] for ln in lines]


def test_the_script_parses():
    r = subprocess.run(["sh", "-n", str(DOG)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_an_open_port_is_left_alone_after_one_look(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["open"])
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["OK"]
    assert not [c for c in calls if c.startswith("sleep")]


def test_the_wedge_of_2026_12_15_is_restarted_once_and_comes_back(tmp_path):
    """Port closed at all three looks, unit active for days: one restart, then the port opens."""
    rc, out, err, calls, lines = run(tmp_path, ["closed"], after_restart="open")
    assert rc == 0, (out, err)
    assert restarts(calls) == ["systemctl try-restart quantt-ibgw.service"]
    assert verdicts(lines) == ["RESTART", "UP"]
    assert "restart 1 of at most 5 today" in lines[0]
    assert [c for c in calls if c.startswith("sleep")][:2] == ["sleep 60", "sleep 60"]   # three looks a minute apart


def test_a_restart_that_does_not_bring_the_port_back_is_a_failed_unit(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], after_restart="closed")
    assert rc == 1 and len(restarts(calls)) == 1 and verdicts(lines) == ["RESTART", "STILL-DOWN"]


def test_a_failed_systemctl_restart_is_a_failed_unit(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], restart_rc="1")
    assert rc == 1 and verdicts(lines) == ["RESTART", "FAILED"]


def test_a_port_that_reopens_between_looks_is_not_restarted(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed", "open"])
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["REOPENED"]


def test_a_gateway_started_under_ten_minutes_ago_is_left_to_log_in(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], up="599")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["STARTING"]


@pytest.mark.parametrize("state", ["inactive", "activating", "failed", "deactivating"])
def test_a_unit_that_is_not_active_is_never_started(tmp_path, state):
    """A person's `systemctl stop` stands, and systemd's own restart is not raced."""
    rc, out, err, calls, lines = run(tmp_path, ["closed"], state=state)
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"]
    assert not [c for c in calls if c.startswith(("systemctl start", "systemctl restart"))]


def test_a_unit_with_no_main_process_is_left_alone(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], pid="0")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"]


@pytest.mark.parametrize("dow,hm", [("1", "1225"), ("2", "1520"), ("3", "1559"), ("4", "1730"),
                                    ("5", "1745"), ("1", "0255"), ("6", "0300"), ("7", "0314")])
def test_never_inside_a_twin_window_or_the_nightly_closedown(tmp_path, dow, hm):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], dow=dow, hm=hm)
    assert rc == 2 and restarts(calls) == [] and verdicts(lines) == ["REFUSED"]


@pytest.mark.parametrize("dow,hm", [("6", "1525"), ("7", "1730"), ("1", "0315"), ("5", "1300")])
def test_the_windows_are_weekday_only_and_end_where_they_say(tmp_path, dow, hm):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], dow=dow, hm=hm, after_restart="open")
    assert rc == 0 and len(restarts(calls)) == 1


def test_never_beside_a_running_twin_job(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], running="quantt-twin-send.service")
    assert rc == 2 and restarts(calls) == [] and "quantt-twin-send.service" in lines[0]


def test_each_part_of_the_day_has_one_restart_and_the_date_five(tmp_path):
    line = "2026-12-22 {}:27 RESTART port 4002 closed".format
    mine = [line("08:45")]
    rc, out, err, calls, lines = run(tmp_path, ["closed"], hm="1059", record_lines=mine, after_restart="open")
    assert rc == 1 and restarts(calls) == [] and verdicts(lines)[-1] == "CAP"       # 08:43's part, used
    # every earlier part's restarts, yesterday's, and today's other verdicts leave this part's alone
    other = [line("03:25"), line("04:25"), "2026-12-21 08:45:00 RESTART x", "2026-12-22 08:44:00 UP y"]
    rc, out, err, calls, lines = run(tmp_path, ["closed"], record_lines=other, after_restart="open")
    assert rc == 0 and len(restarts(calls)) == 1 and "restart 3 of at most 5 today" in lines[-2]
    five = [line(hm) for hm in ("03:25", "03:26", "04:25", "08:45", "11:43")]        # however they came there
    rc, out, err, calls, lines = run(tmp_path, ["closed"], hm="1455", record_lines=five, after_restart="open")
    assert rc == 1 and restarts(calls) == [] and verdicts(lines)[-1] == "CAP"


def test_the_parts_of_the_day_are_the_timers_slots():
    dog = DOG.read_text()
    weekday = [hm.replace(":", "") for hm in slot_times("Mon..Fri")]
    assert len(weekday) == 5 == int(re.search(r"^MAX_PER_DAY=(\d+)", dog, re.M)[1])
    assert re.search(r'^SLOTS="([\d ]+)"', dog, re.M)[1].split() == weekday[1:]


def test_a_failed_ss_refuses_and_is_never_read_as_closed(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["fail"])
    assert rc == 2 and restarts(calls) == [] and verdicts(lines) == ["REFUSED"]


@pytest.mark.parametrize("line", ["LISTEN 0 50 *:14002 *:*", "LISTEN 0 50 127.0.0.1:40020 0.0.0.0:*"])
def test_another_port_listening_is_not_the_api_port(tmp_path, line):
    """`*:14002` or `127.0.0.1:40020` must not read as 4002 open."""
    rc, out, err, calls, lines = run(tmp_path, ["open"], open_line=line)
    assert len(restarts(calls)) == 1 and verdicts(lines) == ["RESTART", "STILL-DOWN"]


def test_dry_walks_the_closed_path_and_restarts_nothing(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], "--dry")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["WOULD-RESTART"]


@pytest.mark.parametrize("args", [[], ["--port", "x", "--lock", "/l", "--record", "/tmp/r"], ["--port", "4002"],
                                  ["--port", "4002", "--lock", "/l", "--record", "rel/path"], ["--bogus"], ["--port"],
                                  ["--port", "4002", "--record", "/tmp/r"],
                                  ["--port", "4002", "--lock", "rel", "--record", "/tmp/r"]])
def test_bad_arguments_refuse(args):
    r = subprocess.run(["sh", str(DOG), *args], capture_output=True, text=True, timeout=30)
    assert r.returncode == 2 and "REFUSED" in r.stderr


def test_its_one_connection_is_the_login_check_and_it_never_touches_an_order():
    code = "\n".join(ln for ln in DOG.read_text().splitlines() if not ln.lstrip().startswith("#"))
    for word in ("quantt.twin", "nc ", "curl", "/dev/tcp", "AUTO_ARMED", "DRY_RUN", "systemctl start",
                 "systemctl stop", "mail", "notify"):
        assert word not in code, word
    assert re.findall(r"^.*python3.*$", code, re.M) == [
        '  WHY="$(runuser -u "${RUN_AS}" -- /usr/bin/python3 -I -B "${CHECK}" --port "${PORT}" --lock "${LOCK}" \\']
    assert 'RUN_AS="quantt"' in code and 'CHECK="$(dirname "$0")/ibgw_login_check.py"' in code
    # the one command that changes anything; every other "systemctl restart" is inside a record message
    cmds = [ln.strip() for ln in code.splitlines() if re.match(r'\s*(if !\s+)?systemctl\s+(try-)?restart', ln)]
    assert cmds == ['if ! systemctl try-restart "${UNIT}"; then']     # never a plain restart: it starts a stopped unit
    assert 'UNIT="quantt-ibgw.service"' in code


def test_a_person_who_stops_the_gateway_during_the_looks_is_left_alone(tmp_path):
    """Release check of 50c2f55 (both reviewers): the state was read once, and `systemctl restart`
    starts an inactive unit, so a stop during the two minutes of looks was undone."""
    rc, out, err, calls, lines = run(tmp_path, ["closed"], on_sleep={"state": "inactive"}, after_restart="open")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"], (lines, calls)


def test_a_gateway_restarted_by_someone_else_during_the_looks_is_left_to_log_in(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], on_sleep={"pid": "5151", "up": "30"}, after_restart="open")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"] and "4242 to 5151" in lines[0]


@pytest.mark.parametrize("vnc", ["active", "activating"])
def test_never_under_a_persons_vnc_login(tmp_path, vnc):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], vnc=vnc, after_restart="open")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"]


def test_a_vnc_login_started_during_the_looks_is_left_alone(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], on_sleep={"vnc": "active"}, after_restart="open")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"]


def test_the_window_and_job_checks_run_again_just_before_the_restart(tmp_path):
    """The second `guards` call is pinned: a window or a twin job that begins during the looks refuses."""
    rc, out, err, calls, lines = run(tmp_path, ["closed"], dow="2", hm="1518", on_sleep={"hm": "1520"})
    assert rc == 2 and restarts(calls) == [] and verdicts(lines) == ["REFUSED"]
    rc, out, err, calls, lines = run(tmp_path / "b", ["closed"], on_sleep={"running": "quantt-twin-probe.service"})
    assert rc == 2 and restarts(calls) == [] and verdicts(lines) == ["REFUSED"]


def test_a_failed_list_units_refuses_and_is_never_read_as_none_running(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], list_rc="1", after_restart="open")
    assert rc == 2 and restarts(calls) == [] and verdicts(lines) == ["REFUSED"]


# ------------------------------------ an open port with nobody logged in (2026-12-24)

def logins(calls):
    return [c for c in calls if c.startswith("runuser")]


def waits(calls):
    """The seconds slept before the restart, or in the whole run when there was none."""
    out = []
    for c in calls:
        if c.startswith("systemctl try-restart"):
            break
        if c.startswith("sleep "):
            out.append(int(c.split()[1]))
    return out


def test_an_open_port_with_nobody_logged_in_is_restarted_once_and_comes_back(tmp_path):
    """The Gateway the watchdog of 2026-12-21 recorded as OK: it listens, and no API session opens."""
    rc, out, err, calls, lines = run(tmp_path, ["open"], login_seq="mute", after_login="in")
    assert rc == 0, (out, err)
    assert restarts(calls) == ["systemctl try-restart quantt-ibgw.service"]
    assert verdicts(lines) == ["RESTART", "UP"] and "gave no API session" in lines[0]
    assert waits(calls) == [60] * 5 and len(logins(calls)) == 6 + 1    # six looks over five minutes, then one good


@pytest.mark.parametrize("slow", [1, 2, 5])
def test_a_slow_gateway_is_not_a_logged_out_one(tmp_path, slow):
    """2026-12-24, 12:00: one probe failed on a slow reply and the Gateway was logged in four minutes later.
    One good answer at any look, the last included, ends the run with nothing done."""
    rc, out, err, calls, lines = run(tmp_path, ["open"], login_seq=["mute"] * slow + ["in"])
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["REOPENED"]
    assert len(logins(calls)) == slow + 1


def test_a_port_that_opens_mute_after_closed_looks_gets_the_longer_patience(tmp_path):
    """Closed twice and then open: a Gateway on its way up is not restarted at the third look."""
    rc, out, err, calls, lines = run(tmp_path, ["closed", "closed", "open"], login_seq=["mute", "mute", "in"])
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["REOPENED"]


@pytest.mark.parametrize("seq", [["busy"], ["mute", "mute", "busy"]])
def test_a_gateway_a_twin_command_is_using_is_left_alone(tmp_path, seq):
    """A command run by hand is no systemd unit, so only the session lock shows it."""
    rc, out, err, calls, lines = run(tmp_path, ["open"], login_seq=seq)
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"] and "in use" in lines[0]


@pytest.mark.parametrize("code", ["1", "2", "20", "126", "127"])
def test_a_login_check_that_could_not_run_refuses_and_restarts_nothing(tmp_path, code):
    """A bug in the check, a missing python or runuser: never read as logged out (E-2026-11-30-66)."""
    rc, out, err, calls, lines = run(tmp_path, ["open"], login_seq=code)
    assert rc == 2 and restarts(calls) == [] and verdicts(lines) == ["REFUSED"]
    assert len(lines) == 1 and f"exit {code}" in lines[0] and "SomeError" in lines[0]     # one line, the last


def test_a_fresh_gateway_with_nobody_logged_in_yet_is_left_to_log_in(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["open"], login_seq="mute", up="599")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["STARTING"]


@pytest.mark.parametrize("change,rc_,verdict", [
    ({"vnc": "active"}, 0, "LEFT"), ({"state": "inactive"}, 0, "LEFT"), ({"pid": "5151"}, 0, "LEFT"),
    ({"hm": "1520"}, 2, "REFUSED"), ({"running": "quantt-twin-send.service"}, 2, "REFUSED")])
def test_every_protection_holds_for_a_mute_gateway_too(tmp_path, change, rc_, verdict):
    rc, out, err, calls, lines = run(tmp_path, ["open"], login_seq="mute", on_sleep=change, after_login="in")
    assert rc == rc_ and restarts(calls) == [] and verdicts(lines) == [verdict]


def test_an_open_port_after_the_restart_is_not_enough(tmp_path):
    """The old script said UP as soon as the port opened. Now it must be logged in, inside the same time."""
    rc, out, err, calls, lines = run(tmp_path, ["closed"], after_restart="open", login_seq="mute")
    assert rc == 1 and verdicts(lines) == ["RESTART", "STILL-DOWN"] and "gave no API session" in lines[1]
    dog = DOG.read_text()
    wait, look = (int(re.search(rf"^{k}=(\d+)", dog, re.M)[1]) for k in ("WAIT_UP_S", "LOGIN_WAIT_S"))
    assert len(logins(calls)) * (10 + look) < wait + 10 + look                 # the time asking takes is counted


# ------------------------------------ the night: restarted, logged in, and tried again

FRESH, OLD = "895", str(24 * 3600 + 895)         # at 03:23: started 03:08 tonight, and 03:08 last night


def test_the_first_night_check_passes_a_gateway_that_restarted_and_logged_in(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["open"], hm="0323", up=FRESH)
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["OK"]


@pytest.mark.parametrize("ss,login", [("open", "in"), ("open", "mute"), ("closed", "in")])
def test_a_gateway_that_was_not_restarted_tonight_is_restarted_at_once(tmp_path, ss, login):
    """The closedown did not happen: a full login is made all the same, logged in or not, with no waiting."""
    rc, out, err, calls, lines = run(tmp_path, [ss], hm="0323", up=OLD, login_seq=login, after_restart="open",
                                     after_login="in")
    assert rc == 0 and len(restarts(calls)) == 1 and verdicts(lines) == ["RESTART", "UP"]
    assert "was not restarted tonight" in lines[0] and waits(calls) == []


@pytest.mark.parametrize("hm", ["0600", "0843", "1141", "1453"])
def test_by_day_a_logged_in_gateway_is_never_restarted_for_its_age(tmp_path, hm):
    rc, out, err, calls, lines = run(tmp_path, ["open"], hm=hm, up=OLD)
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["OK"]


@pytest.mark.parametrize("hm", ["0315", "0323", "0423", "0559"])
@pytest.mark.parametrize("state", ["inactive", "activating", "failed", "deactivating"])
def test_a_gateway_that_did_not_start_at_night_is_a_failed_run(tmp_path, hm, state):
    """The review of 2835d551, item 5: at 03:08 the port filter's check fails, systemd tries every five minutes,
    and the watchdog wrote LEFT and exited 0. It still starts nothing."""
    rc, out, err, calls, lines = run(tmp_path, ["closed"], hm=hm, state=state)
    assert rc == 1 and verdicts(lines) == ["NOT-UP"] and state in lines[0]
    assert not [c for c in calls if c.startswith(("systemctl start", "systemctl restart", "systemctl try-restart"))]


def test_a_gateway_that_keeps_starting_and_dying_at_night_is_a_failed_run(tmp_path):
    """Caught between two tries it is active and minutes old, not logged in."""
    rc, out, err, calls, lines = run(tmp_path, ["closed"], hm="0323", up="200")
    assert rc == 1 and restarts(calls) == [] and verdicts(lines) == ["NOT-UP"]


def test_the_nights_failure_stands_until_a_run_sees_the_gateway_up(tmp_path):
    """The health board reads a unit's LAST result, so an exit 0 at 08:43 would turn the night's failure green."""
    night = "2026-12-22 04:23:00 NOT-UP quantt-ibgw.service is activating"
    for vals in (dict(state="activating"), dict(state="inactive"), dict(up="90")):
        rc, out, err, calls, lines = run(tmp_path, ["closed"], record_lines=[night], **vals)
        assert rc == 1 and restarts(calls) == [] and verdicts(lines) == ["NOT-UP"] * 2, vals
    # a refused run says nothing of the Gateway; one that saw it up does, and so does a new date
    refused, ok = "2026-12-22 05:00:00 REFUSED a twin job is running", "2026-12-22 08:43:00 OK logged in"
    assert run(tmp_path, ["closed"], record_lines=[night, refused], state="inactive")[0] == 1
    for before in ([night, ok], [night.replace("12-22", "12-21")]):
        rc, out, err, calls, lines = run(tmp_path, ["closed"], record_lines=before, state="inactive")
        assert rc == 0 and verdicts(lines)[-1] == "LEFT"


def test_the_health_board_shows_a_failed_watchdog_run():
    from ops import health_board as hb
    u = {"result": "exit-code", "status": 1, "active": "failed", "exited": None}
    assert hb.explain("quantt-ibgw-watchdog.service", u, {}, {}, {}, None, None, None)["verdict"] == hb.FAIL


# ------------------------------------ whole days, with a clock that moves

# The same commands over one clock (seconds since midnight): `sleep` and a slow login check move it, `date`
# reads it, a restart stamps it, and every login made before `heals` fails.
DAY_FAKES = {
    "date": r"""#!/bin/sh
t="$(cat "$FAKE_DIR/clock")"; h=$((t / 3600)); m=$((t / 60 % 60)); s=$((t % 60))
case "$1" in
  +%u) cat "$FAKE_DIR/dow" ;;
  +%H%M) printf '%02d%02d\n' "$h" "$m" ;;
  +%M%S) printf '%02d%02d\n' "$m" "$s" ;;
  +%Y-%m-%d) echo "2026-12-22" ;;
  "+%Y-%m-%d %H:%M:%S") printf '2026-12-22 %02d:%02d:%02d\n' "$h" "$m" "$s" ;;
  *) echo "fake date: unexpected $*" >&2; exit 9 ;;
esac
""",
    "sleep": '#!/bin/sh\necho $(($(cat "$FAKE_DIR/clock") + $1)) > "$FAKE_DIR/clock"\n',
    "ps": '#!/bin/sh\necho $(($(cat "$FAKE_DIR/clock") - $(cat "$FAKE_DIR/started")))\n',
    "ss": r"""#!/bin/sh
[ "$(cat "$FAKE_DIR/kind")" = closed ] && [ "$(cat "$FAKE_DIR/started")" -lt "$(cat "$FAKE_DIR/heals")" ] && exit 0
echo "LISTEN 0 50 *:4002 *:*"
""",
    # each failed check takes the next line of `took` seconds; the last repeats
    "runuser": r"""#!/bin/sh
[ "$(cat "$FAKE_DIR/started")" -ge "$(cat "$FAKE_DIR/heals")" ] && { echo "logged in"; exit 0; }
f="$FAKE_DIR/took"; s="$(head -n 1 "$f")"
[ "$(wc -l < "$f" | tr -d ' ')" -gt 1 ] && { tail -n +2 "$f" > "$f.t"; mv "$f.t" "$f"; }
echo $(($(cat "$FAKE_DIR/clock") + s)) > "$FAKE_DIR/clock"
echo "no API session"; exit 41
""",
    "systemctl": r"""#!/bin/sh
case "$*" in
  *ActiveState*vnc*) echo inactive ;;
  *ActiveState*) echo active ;;
  *MainPID*) cat "$FAKE_DIR/started" ;;
  try-restart*) cat "$FAKE_DIR/clock" >> "$FAKE_DIR/restarted"; cat "$FAKE_DIR/clock" > "$FAKE_DIR/started" ;;
esac
""",
}


def seconds(hm: str) -> int:
    return int(hm[:2]) * 3600 + int(hm[3:5]) * 60


def slot_times(days: str) -> list:
    """The watchdog's own timer lines, "Mon..Fri" or "Sun", as the installer writes them."""
    return re.findall(rf"^OnCalendar={re.escape(days)} \*-\*-\* (\d\d:\d\d):00$", unit_text("quantt-ibgw-watchdog.timer"), re.M)


def day(tmp_path, slots, *, heals="24:00", kind="closed", took=("30",), started="03:08", dow="2"):
    """Every slot's run in turn over one record. Returns ([restart second], [(slot, exit, last verdict)])."""
    d = tmp_path / "day"
    d.mkdir(parents=True)
    for name, body in DAY_FAKES.items():
        (d / name).write_text(body)
        (d / name).chmod(0o755)
    for k, v in {"heals": seconds(heals), "kind": kind, "started": seconds(started), "dow": dow}.items():
        (d / k).write_text(f"{v}\n")
    (d / "restarted").write_text("")
    rec, runs = tmp_path / "day.record", []
    for hm in slots:
        (d / "clock").write_text(f"{seconds(hm)}\n")
        (d / "took").write_text("\n".join(took) + "\n")
        r = subprocess.run(["sh", str(DOG), "--port", "4002", "--lock", LOCK, "--record", str(rec)], text=True, timeout=30,
                           capture_output=True, env={**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "FAKE_DIR": str(d)})
        assert not r.stderr, r.stderr
        runs.append((hm, r.returncode, rec.read_text().splitlines()[-1].split()[2]))
    return [int(x) for x in (d / "restarted").read_text().split()], runs


@pytest.mark.parametrize("kind", ["closed", "mute"])
@pytest.mark.parametrize("heals", ["08:50", "14:50"])
def test_a_night_of_failed_logins_leaves_the_day_its_own_restarts(tmp_path, heals, kind):
    """The review of 2835d551, item 1: with one count of three, logins that failed until after 08:47 left 11:43
    and 14:55 with CAP and nothing done, and the 15:30 send with a dead Gateway. Now the first slot after the
    login works again brings the Gateway back, before the next probe."""
    slots = slot_times("Mon..Fri")
    at, runs = day(tmp_path, slots, heals=heals, kind=kind)
    back = [i for i, (_, rc, v) in enumerate(runs) if v == "UP"]
    assert len(back) == 1 and all((rc, v) == (1, "STILL-DOWN") for _, rc, v in runs[:back[0]]), runs
    assert all((rc, v) == (0, "OK") for _, rc, v in runs[back[0] + 1:]), runs
    assert len(at) == back[0] + 1 <= 5                         # one a slot, none kept back, none spent twice
    assert at[-1] >= seconds(heals) > at[-2]                   # nothing that could have worked was missed
    assert at[-1] < seconds("15:15")


# ---------------------------------------------------------------- the installer

def unit_text(name: str) -> str:
    t = INSTALL.read_text()
    body = t[t.index(f"unit_file {name} <<UNIT"):]
    return body[:body.index("\nUNIT\n")]


def test_the_installer_copies_writes_validates_enables_and_uninstalls_the_watchdog():
    t = INSTALL.read_text()
    assert 'install -o root -g root -m 755 "${CODE}/quantt/deploy/vm/ibgw_watchdog.sh" "${BIN}/ibgw_watchdog.sh"' in t
    assert "quantt/deploy/vm/ibgw_login_check.py quantt/deploy/vm/ibgw_watchdog.sh ops/twin/ibkr_twin.json" in t   # check_layout
    assert '"${CODE}/quantt/deploy/vm/ibgw_login_check.py" "${BIN}/ibgw_login_check.py"' in t
    all_units = re.search(r'^ALL_UNITS="([^"]+)"$', t, re.M)[1].split()              # drop-in check, uninstall
    assert {"quantt-ibgw-watchdog.timer", "quantt-ibgw-watchdog.service"} <= set(all_units)
    from quantt.deploy import install_vm as iv                                           # the books' installer knows them
    assert {"quantt-ibgw-watchdog.timer", "quantt-ibgw-watchdog.service"} <= set(iv.TWIN_UNIT_FILES)
    assert "for t in ${JOB_TIMERS} quantt-ibgw-watchdog.timer; do" in t                 # OnCalendar validated
    assert "systemctl enable --now quantt-ibgw-watchdog.timer" in t
    body = t[t.index("enable_units() {"):t.index("check_listeners() {")]
    assert body.index("systemctl stop quantt-ibgw-watchdog.timer") < body.index("systemctl restart quantt-ibgw.service")
    win = t[t.index("check_root_zone_window() {"):t.index("check_layout() {")]
    assert "quantt-ibgw-watchdog.service is running" in win                    # never installs beside a run
    assert all_units.index("quantt-ibgw-watchdog.service") < all_units.index("quantt-ibgw.service")   # uninstall stops it first
    assert 'for u in ${JOB_TIMERS} quantt-ibgw-watchdog.timer; do systemctl disable --now' in t
    # it is not a twin job: never stopped with the job timers, never given DRY_RUN
    assert "quantt-ibgw-watchdog" not in t[t.index("JOB_TIMERS=\""):t.index("JOB_SERVICES=\"")]


def test_the_watchdog_unit_is_root_and_runs_the_root_owned_copy():
    u = unit_text("quantt-ibgw-watchdog.service")
    assert "\nUser=" not in u and "\nGroup=" not in u                                    # root: systemctl restart
    assert "ExecStart=/bin/sh ${BIN}/ibgw_watchdog.sh --port ${GW_PORT} --lock ${STATE}/${LOCK_NAME} --record ${LOGS}/ibgw-watchdog.record" in u
    assert "Type=oneshot" in u and "DRY_RUN" not in u
    assert longest_run_s() < int(re.search(r"TimeoutStartSec=(\d+)", u)[1])


def longest_run_s() -> int:
    """Every look mute to its limit, 90 s for systemd to stop the Gateway (its default), then the wait."""
    k = {n: int(re.search(rf"^{n}=(\d+)", DOG.read_text(), re.M)[1])
         for n in ("LOOKS", "LOGIN_LOOKS", "LOOK_GAP_S", "LOGIN_WAIT_S", "WAIT_UP_S")}
    assert k["LOGIN_LOOKS"] > k["LOOKS"] and (k["LOGIN_LOOKS"] - 1) * k["LOOK_GAP_S"] >= 300   # five minutes mute
    from quantt.broker import ibkr
    from quantt.twin import config
    assert ibkr.CONNECT_TIMEOUT_S < k["LOGIN_WAIT_S"] < config.TWIN_LOCK_WAIT_S   # more patient than a send is;
    # and up to 60 s to leave a minute another job starts in
    return (k["LOGIN_LOOKS"] - 1) * k["LOOK_GAP_S"] + k["LOGIN_LOOKS"] * k["LOGIN_WAIT_S"] + 60 + 90 + k["WAIT_UP_S"]


def test_the_watchdog_times_are_after_the_gateways_starts_and_outside_every_window():
    u = unit_text("quantt-ibgw-watchdog.timer")
    cal = re.findall(r"^OnCalendar=(.+)$", u, re.M)
    assert cal == [f"Mon..Fri *-*-* {hm}:00" for hm in ("03:23", "04:23", "08:43", "11:41", "14:53")] + \
        ["Sun *-*-* 18:23:00"]
    assert "Persistent=false" in u and "Unit=quantt-ibgw-watchdog.service" in u
    run_s = longest_run_s()
    from quantt.twin import config as tc
    def m(hm: str) -> int:
        h, mi = hm.split(":")[:2]
        return int(h) * 60 + int(mi)
    probes = [t.hour * 60 + t.minute for t in tc.PROBE_ET]
    for c in cal[:5]:
        start = m(c.split()[-1])
        end = start + run_s / 60
        for lo, hi in ((12 * 60 + 20, 13 * 60), (15 * 60 + 20, 16 * 60), (17 * 60 + 30, 18 * 60), (2 * 60 + 55, 3 * 60 + 15)):
            assert not (lo <= start < hi or lo < end <= hi), c
        # every closed-port run is over before the probe that follows it
        nxt = [p for p in probes if p > start]
        assert not nxt or end <= nxt[0], c


@pytest.mark.parametrize("dow,hm,refused", [
    ("1", "0255", True), ("6", "0303", True), ("7", "0314", True), ("3", "0308", True), ("1", "0254", False),
    ("7", "0315", False), ("2", "1525", True), ("2", "1300", False)])
def test_the_installer_refuses_the_gateways_own_restart_on_any_day(dow, hm, refused):
    """The review of 2835d551, item 11: an install at 03:02 would log in just before the 03:03 closedown."""
    t = INSTALL.read_text()
    fn = t[t.index("check_root_zone_window() {"):t.index("check_layout() {")]
    stubs = f"""set -eu
die() {{ echo "REFUSED: $*"; exit 1; }}
TZ_NAME=America/New_York
id() {{ echo 0; }}
runuser() {{ :; }}
timedatectl() {{ echo "$TZ_NAME"; }}
systemctl() {{ :; }}
date() {{ case "$1" in +%u) echo {dow} ;; +%H%M) echo {hm} ;; esac; }}
"""
    r = subprocess.run(["sh", "-c", stubs + fn + "\ncheck_root_zone_window\necho went-on\n"], capture_output=True, text=True)
    assert (r.returncode == 1 and hm in r.stdout and "went-on" not in r.stdout) if refused else r.stdout == "went-on\n", r


def test_the_documents_give_the_timers_slots_and_the_whole_way_back():
    """The review of 2835d551, item 3: the older installer disarms the twin, and the runbook did not say so."""
    book, runner = ((REPO / f"docs/{n}.md").read_text() for n in ("RUNBOOK", "RUNNER"))
    week, sun = ", ".join(slot_times("Mon..Fri")), slot_times("Sun")[0]
    assert f"{week} Mon-Fri and {sun} Sunday" in " ".join(book.split())
    assert f"{week} Mon-Fri; {sun} Sunday" in " ".join(runner.split())
    back = book[book.index("*To go back*"):]
    back = " ".join(back[:back.index("\n\n")].split())
    assert "`DRY_RUN=1` into every twin job" in back and "armed again" in back and "recorded go" in back
