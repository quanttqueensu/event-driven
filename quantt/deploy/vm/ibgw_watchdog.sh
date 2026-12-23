#!/bin/sh
# The IB Gateway's watchdog, as root: quantt-ibgw-watchdog.service's ExecStart (PAPER ONLY).
#
#   ibgw_watchdog.sh --port <the Gateway's API port> --record <file> [--dry]
#
# WRITTEN BY HAND, RUN BY systemd (quantt-ibgw-watchdog.timer: 03:15, 08:45, 11:45 and 15:05 Mon-Fri,
# 18:20 Sunday, New York). install_twin_vm.sh copies it to /opt/quantt-ibgw/bin (root-owned).
#
# WHY (team lead 2026-12-21, "Watchdog tonight"; EVIDENCE_LOG E-2026-12-21-01). IBC restarts the
# Gateway inside its own process every day at 03:00 (AutoRestartTime), with no new login. On
# 2026-12-09 and on 2026-12-15 that restart reached "Authenticating (trying for another 18
# seconds)..." and logged nothing more until IBC's Sunday 18:00 cold restart (2026-12-13, 2026-12-20).
# For those days nothing listened on the API port; every twin send was refused ([gateway]
# ConnectionRefusedError on 127.0.0.1:4002), and 7 of the 9 sessions from 2026-12-09 to 2026-12-18
# sent no order for any book. systemd saw a live process (quantt-ibgw.service ran from 2026-12-06
# with no restart), so Restart=always never fired; the probe recorded the refusal and, by the
# 2026-11-25 ruling "No phone", nothing else did. A restart of the whole unit is the path that has
# logged in every time it was taken: the installs of 2026-12-01, -02, -03 and -06, each a
# `systemctl restart quantt-ibgw.service`, and IBC's Sunday cold restarts.
#
# THE SIGNAL: NOTHING LISTENS ON THE API PORT. That is exactly what every refused send met. The
# Gateway opens the port once it has logged in and keeps it open all day; a wedged restart leaves it
# closed. Read with `ss -ltnH` (the installer's own listener check), so the watchdog never opens a
# connection to the Gateway: it takes no API session, no Gateway lock, and cannot place, cancel or
# read an order. A Gateway that listens but has lost IBKR's servers is NOT caught here; the probe
# (09:00 12:00 15:15) records that as logged out or unresponsive.
#
# WHEN IT RESTARTS, ALL OF:
#   * quantt-ibgw.service is active, its main process has run at least MIN_UP_S (it is not logging in
#     after a start), and the port is closed at LOOKS looks LOOK_GAP_S apart;
#   * just before the restart the unit is STILL active with the SAME main process as at the first look
#     (release check of 50c2f55, both reviewers: read once, a person's stop during the looks would have
#     been undone by `systemctl restart`, which starts an inactive unit, and a Gateway restarted by a
#     person or the installer during the looks would have been restarted again mid-login); and the
#     restart is `systemctl try-restart`, which does nothing to a unit that is not running, so a stop
#     landing between that last read and the call still stands;
#   * nobody is logging in by hand: quantt-ibgw-vnc.service (on demand only, RUNBOOK 9.5) is not active
#     or activating (release check of 50c2f55: a restart would drop the viewer, as the VNC unit
#     Requires= the Gateway, and start IBC's failed login over the person's);
#   * it is outside every twin window (weekdays 12:20-13:00, 15:20-16:00, 17:30-18:00: the installer's
#     own windows) and outside IBC's own 03:00 restart (02:55-03:10, any day), checked at the start
#     AND again just before the restart;
#   * no twin job (quantt-twin-*: send, verify, probe, feed) is running or starting, checked likewise
#     (a failed `systemctl list-units` refuses: it must never read as "none running");
#   * fewer than MAX_PER_DAY restarts are in the record for today's New York date. A login IBC cannot
#     finish (a two-factor prompt, a changed dialog, a wrong password) is not helped by more logins:
#     the cap stops it, and the record and the failed unit say so.
#
# WHAT IT NEVER DOES
#   * start a Gateway a person stopped: a unit that is not active, at the first look or just before the
#     restart, is left alone (systemd never restarts a unit stopped by hand, and neither does this);
#   * connect to the Gateway, or touch any order, account or book state. A hand-run twin command
#     (run_twin.sh, cancel-open) is not a systemd unit, so the job check cannot see it; it is covered by
#     the port being closed, which means no API client can be connected;
#   * send an alert ("No phone", team lead 2026-11-25). What it did is in the record, in its log, and
#     in the unit's result, which the health board's JOBS section lists when it failed.
#
# EXIT. 0: the port is open, or reopened after a restart, or the Gateway was left alone (stopped by a
# person, still starting, restarted by someone else during the looks, a VNC login, or open again
# between looks), or --dry found what it would restart.
# 1: restarted and still closed WAIT_UP_S later, `systemctl restart` failed, or today's cap is reached
# with the port closed: a failed unit. 2: refused (a window, a twin job running, a bad argument, no
# `ss`).
#
# THE RECORD (--record, in root's log directory /var/log/quantt-twin, 0640): one line per verdict,
# "<YYYY-MM-DD> <HH:MM:SS> <VERDICT> <detail>", New York time. VERDICTs: OK, STARTING, LEFT, REOPENED,
# REFUSED, CAP, WOULD-RESTART (--dry), RESTART, UP, STILL-DOWN, FAILED. The cap counts RESTART lines.
#
# --dry: every check and look as above, and at the point of restarting it records WOULD-RESTART and
# exits 0 instead. A dry run against a port nothing uses (--port 4999) walks the whole closed-port path
# on the VM without touching the Gateway.
# A RUN'S LENGTH, worst case: (LOOKS-1) x LOOK_GAP_S = 120 s of looks, up to 90 s for systemd to stop the
# Gateway (the unit sets no TimeoutStopSec; systemd's default is 90 s), and WAIT_UP_S = 240 s: about
# 7 min 40 s, under the unit's TimeoutStartSec=600 and before the probe that follows each slot.
set -eu

UNIT="quantt-ibgw.service"
LOOKS=3              # looks at the port before a restart ...
LOOK_GAP_S=60        # ... this far apart: a port closed for two minutes is not a blip
MIN_UP_S=600         # a Gateway started under 10 minutes ago is still logging in (a good login takes ~15-45 s)
WAIT_UP_S=240        # how long after the restart the port must open (installs and Sunday restarts: < 60 s)
MAX_PER_DAY=3        # restarts per New York date

PORT=""; RECORD=""; DRY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --port) [ $# -ge 2 ] || { echo "REFUSED: --port needs a value" >&2; exit 2; }; PORT="$2"; shift 2 ;;
    --record) [ $# -ge 2 ] || { echo "REFUSED: --record needs a value" >&2; exit 2; }; RECORD="$2"; shift 2 ;;
    --dry) DRY=1; shift ;;
    *) echo "REFUSED: unknown argument '$1'" >&2; exit 2 ;;
  esac
done
case "${PORT}" in ''|*[!0-9]*) echo "REFUSED: --port <the API port, a number> is required" >&2; exit 2 ;; esac
case "${RECORD}" in /*) ;; *) echo "REFUSED: --record <an absolute path> is required" >&2; exit 2 ;; esac
[ ! -L "${RECORD}" ] || { echo "REFUSED: ${RECORD} is a symlink" >&2; exit 2; }
command -v ss >/dev/null 2>&1 || { echo "REFUSED: ss (iproute2) not found: without it a closed port cannot be told from an unread one" >&2; exit 2; }
umask 027

note() {
  # $1 verdict, $2.. detail: one record line, also printed for the unit's log
  v="$1"; shift
  line="$(date '+%Y-%m-%d %H:%M:%S') ${v} $*"
  echo "${line}"
  printf '%s\n' "${line}" >> "${RECORD}"
}

refuse() { note REFUSED "$*"; echo "REFUSED: $*" >&2; exit 2; }

guards() {
  # the clock's windows, a running twin job, and a person's VNC login
  dow="$(date +%u)"; hm="$(date +%H%M)"
  if [ "${hm}" -ge 0255 ] && [ "${hm}" -lt 0310 ]; then
    refuse "it is ${hm} New York, inside IBC's own 03:00 restart (0255-0310)"
  fi
  if [ "${dow}" -le 5 ]; then
    for w in "1220 1300" "1520 1600" "1730 1800"; do
      set -- ${w}
      if [ "${hm}" -ge "$1" ] && [ "${hm}" -lt "$2" ]; then
        refuse "it is ${hm} New York on a weekday, inside a twin window ($1-$2)"
      fi
    done
  fi
  units="$(systemctl list-units --type=service --state=activating,running --no-legend 'quantt-twin-*')" \
    || refuse "systemctl list-units failed: whether a twin job runs is unknown"
  running="$(printf '%s\n' "${units}" | awk '{print $1}' | tr '\n' ' ')"
  [ -z "$(echo "${running}" | tr -d ' ')" ] || refuse "a twin job is running: ${running}"
  vnc="$(systemctl show -p ActiveState --value quantt-ibgw-vnc.service)" \
    || refuse "systemctl show quantt-ibgw-vnc.service failed: whether a person is logging in is unknown"
  case "${vnc}" in
    active|activating|reloading)
      note LEFT "quantt-ibgw-vnc.service is ${vnc}: a person is logging in by hand; left alone"
      exit 0 ;;
  esac
}

listening() {
  # True when something listens on the API port. A failed `ss` refuses: it must never read as "closed".
  out="$(ss -ltnH)" || refuse "ss -ltnH failed"
  printf '%s\n' "${out}" | awk '{print $4}' | grep -Eq ":${PORT}\$"
}

guards

state="$(systemctl show -p ActiveState --value "${UNIT}")"
if [ "${state}" != "active" ]; then
  note LEFT "${UNIT} is ${state}, not active: stopped by a person or being restarted by systemd; left alone"
  exit 0
fi
pid="$(systemctl show -p MainPID --value "${UNIT}")"
case "${pid}" in ''|0|*[!0-9]*) note LEFT "${UNIT} is active with no main process (${pid}); left alone"; exit 0 ;; esac
up="$(ps -o etimes= -p "${pid}" | tr -d ' ')" || up=""
case "${up}" in ''|*[!0-9]*) note LEFT "the age of ${UNIT}'s main process ${pid} could not be read; left alone"; exit 0 ;; esac

if listening; then
  note OK "port ${PORT} open; ${UNIT} up ${up}s"
  exit 0
fi
if [ "${up}" -lt "${MIN_UP_S}" ]; then
  note STARTING "port ${PORT} closed, but ${UNIT} started ${up}s ago (under ${MIN_UP_S}s): left to log in"
  exit 0
fi
i=1
while [ "${i}" -lt "${LOOKS}" ]; do
  sleep "${LOOK_GAP_S}"
  i=$((i + 1))
  if listening; then
    note REOPENED "port ${PORT} open again at look ${i} of ${LOOKS}; nothing done"
    exit 0
  fi
done

guards
# THE SAME GATEWAY, STILL ACTIVE (release check of 50c2f55): read again, never trusted from the first look.
state2="$(systemctl show -p ActiveState --value "${UNIT}")"
pid2="$(systemctl show -p MainPID --value "${UNIT}")"
if [ "${state2}" != "active" ]; then
  note LEFT "${UNIT} became ${state2} during the looks (a person's stop, or systemd's restart); left alone"
  exit 0
fi
if [ "${pid2}" != "${pid}" ]; then
  note LEFT "${UNIT}'s main process changed from ${pid} to ${pid2} during the looks (restarted by someone else); left to log in"
  exit 0
fi
today="$(date +%Y-%m-%d)"
n="$(grep -c "^${today} [0-9:]* RESTART " "${RECORD}" 2>/dev/null || true)"
n="${n:-0}"
if [ "${n}" -ge "${MAX_PER_DAY}" ]; then
  note CAP "port ${PORT} closed at ${LOOKS} looks ${LOOK_GAP_S}s apart, and ${n} restart(s) today already (at most ${MAX_PER_DAY}): left for a person (docs/RUNBOOK.md 9.5, VNC)"
  exit 1
fi
if [ -n "${DRY}" ]; then
  note WOULD-RESTART "port ${PORT} closed at ${LOOKS} looks ${LOOK_GAP_S}s apart; ${UNIT} up ${up}s; --dry: nothing done"
  exit 0
fi
note RESTART "port ${PORT} closed at ${LOOKS} looks ${LOOK_GAP_S}s apart; ${UNIT} up ${up}s; restart $((n + 1)) of at most ${MAX_PER_DAY} today"
if ! systemctl try-restart "${UNIT}"; then
  note FAILED "systemctl try-restart ${UNIT} failed (read its journal and ibgw.err.log)"
  exit 1
fi
waited=0
while [ "${waited}" -lt "${WAIT_UP_S}" ]; do
  sleep 10
  waited=$((waited + 10))
  if listening; then
    note UP "port ${PORT} open ${waited}s after the restart"
    exit 0
  fi
done
note STILL-DOWN "port ${PORT} still closed ${WAIT_UP_S}s after the restart (read ibgw.out.log: a login IBC could not finish)"
exit 1
