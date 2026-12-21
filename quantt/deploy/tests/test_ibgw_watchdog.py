"""The IB Gateway's watchdog (quantt/deploy/vm/ibgw_watchdog.sh) RUN here against fake `ss`, `systemctl`,
`ps`, `date` and `sleep` on PATH, and its units as install_twin_vm.sh writes them, read as text.

Why it exists (team lead 2026-12-21; EVIDENCE_LOG E-2026-12-21-01): IBC's 03:00 daily restart hung at
"Authenticating" on 2026-12-09 and 2026-12-15 with the API port closed until Sunday's cold restart, and
7 of the 9 sessions from 2026-12-09 to 2026-12-18 sent nothing; systemd saw a live process. What is
pinned: it restarts only a unit that is active, has run 10 minutes, and has no listener at three looks;
never in a twin window, in IBC's own restart, or beside a running twin job; at most 3 times a New York
date; a person's stop is left alone; a failed `ss` never reads as "closed"; and the installer copies,
writes, validates, enables and uninstalls it, as root, at times outside every window."""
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

FAKES = {
    # each look pops the next line of ss_seq (open|closed|fail); the last line repeats
    "ss": r'''#!/bin/sh
f="$FAKE_DIR/ss_seq"; s="$(head -n 1 "$f")"
[ "$(wc -l < "$f" | tr -d ' ')" -gt 1 ] && { tail -n +2 "$f" > "$f.t"; mv "$f.t" "$f"; }
echo "ss $*" >> "$FAKE_DIR/calls"
[ "$s" = "fail" ] && exit 1
[ "$s" = "open" ] && echo "${FAKE_OPEN_LINE:-''' + OPEN + r'''}"
echo "''' + DNS + r'''"
exit 0
''',
    "systemctl": r'''#!/bin/sh
echo "systemctl $*" >> "$FAKE_DIR/calls"
case "$1 $2 $3" in
  "show -p ActiveState") echo "${FAKE_STATE:-active}" ;;
  "show -p MainPID") echo "${FAKE_PID:-4242}" ;;
esac
case "$1" in
  list-units) [ -n "${FAKE_RUNNING:-}" ] && echo "${FAKE_RUNNING} loaded activating start QUANTT IBKR twin" ;;
  restart) [ -n "${FAKE_AFTER_RESTART:-}" ] && echo "${FAKE_AFTER_RESTART}" > "$FAKE_DIR/ss_seq"; exit "${FAKE_RESTART_RC:-0}" ;;
esac
exit 0
''',
    "ps": '#!/bin/sh\necho "ps $*" >> "$FAKE_DIR/calls"\necho "  ${FAKE_UP:-1291913}"\n',
    "sleep": '#!/bin/sh\necho "sleep $*" >> "$FAKE_DIR/calls"\n',
    "date": r'''#!/bin/sh
case "$1" in
  +%u) echo "${FAKE_DOW:-1}" ;;
  +%H%M) echo "${FAKE_HM:-0315}" ;;
  +%Y-%m-%d) echo "${FAKE_DAY:-2026-12-22}" ;;
  "+%Y-%m-%d %H:%M:%S") echo "${FAKE_DAY:-2026-12-22} ${FAKE_CLOCK:-03:15:00}" ;;
  *) echo "fake date: unexpected $*" >&2; exit 9 ;;
esac
''',
}


def run(tmp_path, seq, *extra, record_lines=(), **env):
    """Run the watchdog; returns (exit, stdout, stderr, calls, record lines)."""
    d = tmp_path / "fake"
    d.mkdir(exist_ok=True)
    for name, body in FAKES.items():
        (d / name).write_text(body)
        (d / name).chmod(0o755)
    (d / "ss_seq").write_text("\n".join(seq) + "\n")
    rec = tmp_path / "ibgw-watchdog.record"
    if record_lines:
        rec.write_text("\n".join(record_lines) + "\n")
    e = {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "FAKE_DIR": str(d), **env}
    r = subprocess.run(["sh", str(DOG), "--port", "4002", "--record", str(rec), *extra],
                       capture_output=True, text=True, env=e, timeout=30)
    calls = (d / "calls").read_text().splitlines() if (d / "calls").exists() else []
    lines = rec.read_text().splitlines() if rec.exists() else []
    return r.returncode, r.stdout, r.stderr, calls, lines


def restarts(calls):
    return [c for c in calls if c.startswith("systemctl restart")]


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
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_AFTER_RESTART="open")
    assert rc == 0, (out, err)
    assert restarts(calls) == ["systemctl restart quantt-ibgw.service"]
    assert verdicts(lines) == ["RESTART", "UP"]
    assert "restart 1 of at most 3 today" in lines[0]
    assert [c for c in calls if c.startswith("sleep")][:2] == ["sleep 60", "sleep 60"]   # three looks a minute apart


def test_a_restart_that_does_not_bring_the_port_back_is_a_failed_unit(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_AFTER_RESTART="closed")
    assert rc == 1 and len(restarts(calls)) == 1 and verdicts(lines) == ["RESTART", "STILL-DOWN"]


def test_a_failed_systemctl_restart_is_a_failed_unit(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_RESTART_RC="1")
    assert rc == 1 and verdicts(lines) == ["RESTART", "FAILED"]


def test_a_port_that_reopens_between_looks_is_not_restarted(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed", "open"])
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["REOPENED"]


def test_a_gateway_started_under_ten_minutes_ago_is_left_to_log_in(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_UP="599")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["STARTING"]


@pytest.mark.parametrize("state", ["inactive", "activating", "failed", "deactivating"])
def test_a_unit_that_is_not_active_is_never_started(tmp_path, state):
    """A person's `systemctl stop` stands, and systemd's own restart is not raced."""
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_STATE=state)
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"]
    assert not [c for c in calls if c.startswith(("systemctl start", "systemctl restart"))]


def test_a_unit_with_no_main_process_is_left_alone(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_PID="0")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["LEFT"]


@pytest.mark.parametrize("dow,hm", [("1", "1225"), ("2", "1520"), ("3", "1559"), ("4", "1730"),
                                    ("5", "1745"), ("1", "0255"), ("6", "0300"), ("7", "0309")])
def test_never_inside_a_twin_window_or_ibcs_own_restart(tmp_path, dow, hm):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_DOW=dow, FAKE_HM=hm)
    assert rc == 2 and restarts(calls) == [] and verdicts(lines) == ["REFUSED"]


@pytest.mark.parametrize("dow,hm", [("6", "1525"), ("7", "1730"), ("1", "0310"), ("5", "1300")])
def test_the_windows_are_weekday_only_and_end_where_they_say(tmp_path, dow, hm):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_DOW=dow, FAKE_HM=hm, FAKE_AFTER_RESTART="open")
    assert rc == 0 and len(restarts(calls)) == 1


def test_never_beside_a_running_twin_job(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], FAKE_RUNNING="quantt-twin-send.service")
    assert rc == 2 and restarts(calls) == [] and "quantt-twin-send.service" in lines[0]


def test_at_most_three_restarts_a_new_york_date(tmp_path):
    today = [f"2026-12-22 0{h}:15:00 RESTART port 4002 closed" for h in (3, 8)] + \
            ["2026-12-22 11:45:00 RESTART port 4002 closed"]
    rc, out, err, calls, lines = run(tmp_path, ["closed"], record_lines=today)
    assert rc == 1 and restarts(calls) == [] and verdicts(lines)[-1] == "CAP"
    # yesterday's restarts do not count, nor today's other verdicts
    older = [ln.replace("2026-12-22", "2026-12-21") for ln in today] + ["2026-12-22 03:15:00 UP port 4002 open"] * 5
    rc, out, err, calls, lines = run(tmp_path, ["closed"], record_lines=older, FAKE_AFTER_RESTART="open")
    assert rc == 0 and len(restarts(calls)) == 1


def test_a_failed_ss_refuses_and_is_never_read_as_closed(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["fail"])
    assert rc == 2 and restarts(calls) == [] and verdicts(lines) == ["REFUSED"]


@pytest.mark.parametrize("line", ["LISTEN 0 50 *:14002 *:*", "LISTEN 0 50 127.0.0.1:40020 0.0.0.0:*"])
def test_another_port_listening_is_not_the_api_port(tmp_path, line):
    """`*:14002` or `127.0.0.1:40020` must not read as 4002 open."""
    rc, out, err, calls, lines = run(tmp_path, ["open"], FAKE_OPEN_LINE=line)
    assert len(restarts(calls)) == 1 and verdicts(lines) == ["RESTART", "STILL-DOWN"]


def test_dry_walks_the_closed_path_and_restarts_nothing(tmp_path):
    rc, out, err, calls, lines = run(tmp_path, ["closed"], "--dry")
    assert rc == 0 and restarts(calls) == [] and verdicts(lines) == ["WOULD-RESTART"]


@pytest.mark.parametrize("args", [[], ["--port", "x", "--record", "/tmp/r"], ["--port", "4002"],
                                  ["--port", "4002", "--record", "rel/path"], ["--bogus"], ["--port"]])
def test_bad_arguments_refuse(args):
    r = subprocess.run(["sh", str(DOG), *args], capture_output=True, text=True, timeout=30)
    assert r.returncode == 2 and "REFUSED" in r.stderr


def test_it_never_connects_to_the_gateway_or_touches_an_order():
    code = "\n".join(ln for ln in DOG.read_text().splitlines() if not ln.lstrip().startswith("#"))
    for word in ("python", "quantt.twin", "nc ", "curl", "/dev/tcp", "AUTO_ARMED", "DRY_RUN", "systemctl start",
                 "systemctl stop", "mail", "notify"):
        assert word not in code, word
    # the one command that changes anything; every other "systemctl restart" is inside a record message
    cmds = [ln.strip() for ln in code.splitlines() if re.match(r'\s*(if !\s+)?systemctl\s+restart', ln)]
    assert cmds == ['if ! systemctl restart "${UNIT}"; then']
    assert 'UNIT="quantt-ibgw.service"' in code


# ---------------------------------------------------------------- the installer

def unit_text(name: str) -> str:
    t = INSTALL.read_text()
    body = t[t.index(f"unit_file {name} <<UNIT"):]
    return body[:body.index("\nUNIT\n")]


def test_the_installer_copies_writes_validates_enables_and_uninstalls_the_watchdog():
    t = INSTALL.read_text()
    assert 'install -o root -g root -m 755 "${CODE}/quantt/deploy/vm/ibgw_watchdog.sh" "${BIN}/ibgw_watchdog.sh"' in t
    assert "quantt/deploy/vm/ibgw_watchdog.sh ops/twin/ibkr_twin.json" in t          # check_layout requires it
    all_units = re.search(r'^ALL_UNITS="([^"]+)"$', t, re.M)[1].split()              # drop-in check, uninstall
    assert {"quantt-ibgw-watchdog.timer", "quantt-ibgw-watchdog.service"} <= set(all_units)
    from quantt.deploy import install_vm as iv                                           # the books' installer knows them
    assert {"quantt-ibgw-watchdog.timer", "quantt-ibgw-watchdog.service"} <= set(iv.TWIN_UNIT_FILES)
    assert "for t in ${JOB_TIMERS} quantt-ibgw-watchdog.timer; do" in t                 # OnCalendar validated
    assert "systemctl enable --now quantt-ibgw-watchdog.timer" in t
    assert 'for u in ${JOB_TIMERS} quantt-ibgw-watchdog.timer; do systemctl disable --now' in t
    # it is not a twin job: never stopped with the job timers, never given DRY_RUN
    assert "quantt-ibgw-watchdog" not in t[t.index("JOB_TIMERS=\""):t.index("JOB_SERVICES=\"")]


def test_the_watchdog_unit_is_root_and_runs_the_root_owned_copy():
    u = unit_text("quantt-ibgw-watchdog.service")
    assert "\nUser=" not in u and "\nGroup=" not in u                                    # root: systemctl restart
    assert "ExecStart=/bin/sh ${BIN}/ibgw_watchdog.sh --port ${GW_PORT} --record ${LOGS}/ibgw-watchdog.record" in u
    assert "Type=oneshot" in u and "DRY_RUN" not in u
    # a closed-port run takes 2 looks' waits + the restart + WAIT_UP_S; the limit covers it
    dog = DOG.read_text()
    gap = int(re.search(r"^LOOK_GAP_S=(\d+)", dog, re.M)[1])
    looks = int(re.search(r"^LOOKS=(\d+)", dog, re.M)[1])
    wait = int(re.search(r"^WAIT_UP_S=(\d+)", dog, re.M)[1])
    limit = int(re.search(r"TimeoutStartSec=(\d+)", u)[1])
    assert (looks - 1) * gap + wait + 60 < limit


def test_the_watchdog_times_are_after_ibcs_restarts_and_outside_every_window():
    u = unit_text("quantt-ibgw-watchdog.timer")
    cal = re.findall(r"^OnCalendar=(.+)$", u, re.M)
    assert cal == ["Mon..Fri *-*-* 03:15:00", "Mon..Fri *-*-* 08:45:00", "Mon..Fri *-*-* 11:45:00",
                   "Mon..Fri *-*-* 15:05:00", "Sun *-*-* 18:20:00"]
    assert "Persistent=false" in u and "Unit=quantt-ibgw-watchdog.service" in u
    dog = DOG.read_text()
    run_s = (int(re.search(r"^LOOKS=(\d+)", dog, re.M)[1]) - 1) * int(re.search(r"^LOOK_GAP_S=(\d+)", dog, re.M)[1]) \
        + int(re.search(r"^WAIT_UP_S=(\d+)", dog, re.M)[1]) + 30
    from quantt.twin import config as tc
    def m(hm: str) -> int:
        h, mi = hm.split(":")[:2]
        return int(h) * 60 + int(mi)
    probes = [t.hour * 60 + t.minute for t in tc.PROBE_ET]
    for c in cal[:4]:
        start = m(c.split()[-1])
        end = start + run_s / 60
        for lo, hi in ((12 * 60 + 20, 13 * 60), (15 * 60 + 20, 16 * 60), (17 * 60 + 30, 18 * 60), (2 * 60 + 55, 3 * 60 + 10)):
            assert not (lo <= start < hi or lo < end <= hi), c
        # every closed-port run is over before the probe that follows it
        nxt = [p for p in probes if p > start]
        assert not nxt or end <= nxt[0], c
