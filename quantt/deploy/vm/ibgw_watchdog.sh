#!/bin/sh
# The IB Gateway's watchdog, as root: quantt-ibgw-watchdog.service's ExecStart (PAPER ONLY).
#
#   ibgw_watchdog.sh --port <the Gateway's API port> --lock <the twin's .gateway.lock> --record <file> [--dry]
#
# WRITTEN BY HAND, RUN BY systemd (quantt-ibgw-watchdog.timer: 03:23, 04:23, 08:43, 11:41 and 14:53 Mon-Fri,
# 18:23 Sunday, New York). install_twin_vm.sh copies it to /opt/quantt-ibgw/bin (root-owned).
#
# WHY (team lead 2026-12-21, "Watchdog tonight"; EVIDENCE_LOG E-2026-12-21-01, E-2026-12-24-60). IBC used to
# restart the Gateway inside its own process every day at 03:00 (AutoRestartTime), with no new login. On
# 2026-12-09, 2026-12-15 and 2026-12-22 that restart hung at "Authenticating"; systemd saw a live process,
# and 7 of the 8 sessions from 2026-12-09 to 2026-12-18 sent no order for any book. A restart of the whole
# unit is the path that has logged in every time it was taken.
#
# THE NIGHT, SINCE 2026-12-24. The Gateway ends itself at 03:03 (IBC's ClosedownAt), systemd starts the unit
# again 300 s later, and that start is a full login (quantt/deploy/ibc_config.py, THE NIGHT). The 03:23 run
# of this script proves it: the unit's main process is younger than tonight's 03:03, and the Gateway is
# logged in. If either is not so it restarts the unit, and 04:23 does the same again: two tries before the
# morning. A Gateway that is not running at all by then is NOT-UP, a failed run, and stays one at every later
# slot until a run sees it up, because the health board reads each unit's last result only.
#
# THE TWO SIGNALS.
#   CLOSED: nothing listens on the API port, which is what every refused send met. Read with `ss -ltnH`.
#   MUTE: the port is open, and ibgw_login_check.py (beside this file; run as quantt, read only, one API
#   handshake under the twin's own session lock) gets no session within LOGIN_WAIT_S. That is longer than
#   the 20 s the twin's client allows (quantt/broker/ibkr.py CONNECT_TIMEOUT_S), so a Gateway that is mute
#   here would have refused a send.
#   SLOW IS NOT LOGGED OUT. At 12:00 on 2026-12-24 a probe failed on a slow reply, and the Gateway was
#   logged in four minutes later. So a mute Gateway is restarted only when it fails LOGIN_LOOKS looks in a
#   row, the first and the last at least five minutes apart; one good answer ends the run.
#
# WHEN IT RESTARTS, ALL OF:
#   * quantt-ibgw.service is active and its main process has run at least MIN_UP_S (it is not logging in
#     after a start); and it is CLOSED at LOOKS looks, or has been MUTE and fails LOGIN_LOOKS looks; or, from
#     03:15 to 06:00, its process is older than tonight's closedown;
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
#     own windows) and outside the nightly closedown and start (02:55-03:15, any day), checked at the start
#     AND again just before the restart;
#   * no twin job (quantt-twin-*: send, verify, probe, feed) is running or starting, checked likewise
#     (a failed `systemctl list-units` refuses: it must never read as "none running"); and no twin command
#     run by hand holds the Gateway session lock, which only the login check can see;
#   * this PART OF THE DAY has not had its restart. SLOTS cuts the New York date into five parts, one for
#     each weekday slot, and each part has ONE. So a slot restarts at most once, a night of failed logins can
#     never spend the restart of 11:41 or 14:53 (until 2026-12-24 one count of three was shared, and
#     03:23, 04:23 and 08:43 could use it up before a login that would have worked), and a run by hand uses
#     only its own part's. MAX_PER_DAY is the same bound over the whole date. A login IBC cannot finish (a
#     two-factor prompt, a changed dialog, a wrong password) is not helped by more logins: CAP, a failed
#     unit, says so.
#   * and not in a minute ending in 0, when the books' jobs start (the VM has 944 MB, and a login is the
#     heaviest thing here): it waits for the next minute first, then checks everything above again.
#
# WHAT IT NEVER DOES
#   * start a Gateway a person stopped: a unit that is not active, at the first look or just before the
#     restart, is left alone (systemd never restarts a unit stopped by hand, and neither does this);
#   * place, cancel or read an order, or touch any account or book state: the login check holds no code for it;
#   * restart on an answer it does not understand: any exit of the login check but 0, 3 and 41 refuses;
#   * send an alert ("No phone", team lead 2026-11-25). What it did is in the record, in its log, and
#     in the unit's result, which the health board's JOBS section lists when it failed.
# NOT CAUGHT: a Gateway that answers but has lost its link to IBKR. IBKR restores that link by itself (API
# message 2110), and a restart in the middle of an IBKR outage could leave it at a failed login instead. If a
# cut-off Gateway does not answer a new client either [U], it is MUTE here and is restarted.
#
# EXIT. 0: logged in, or logged in after a restart, or the Gateway was left alone (stopped by a person by day,
# still starting, restarted by someone else during the looks, a VNC login, in use by a twin command, or well
# again between looks), or --dry found what it would restart.
# 1: a failed unit: restarted and still not logged in WAIT_UP_S later; `systemctl try-restart` failed; this
# part of the day has had its restart and the Gateway is not logged in; or NOT-UP (above). 2: refused (a window, a twin job running, a bad
# argument, no `ss`, a login check that could not run).
#
# THE RECORD (--record, in root's log directory /var/log/quantt-twin, 0640): one line per verdict,
# "<YYYY-MM-DD> <HH:MM:SS> <VERDICT> <detail>", New York time. VERDICTs: OK, STARTING, LEFT, REOPENED,
# REFUSED, NOT-UP, CAP, WOULD-RESTART (--dry), RESTART, UP, STILL-DOWN, FAILED. The cap counts RESTART lines.
#
# --dry: every check and look as above, and at the point of restarting it records WOULD-RESTART and
# exits 0 instead. A dry run against a port nothing uses (--port 4999) walks the closed path on the VM
# without touching the Gateway; with something that listens there and says nothing, the mute path.
# A RUN'S LENGTH, worst case (mute): (LOGIN_LOOKS-1) x LOOK_GAP_S = 300 s between looks and LOGIN_LOOKS x
# LOGIN_WAIT_S = 180 s in them, up to 60 s to leave a job's minute, up to 90 s for systemd to stop the Gateway
# (the unit sets no TimeoutStopSec; systemd's default is 90 s), and WAIT_UP_S = 240 s: 14 min 30 s, under the
# unit's TimeoutStartSec=960 and over before the probe that follows each slot. A healthy Gateway: one look.
set -eu

UNIT="quantt-ibgw.service"
RUN_AS="quantt"      # the only user the port filter lets reach the API port
CHECK="$(dirname "$0")/ibgw_login_check.py"
LOOKS=3              # looks at a closed port before a restart ...
LOGIN_LOOKS=6        # ... and once the port has been open and mute, this many in all ...
LOOK_GAP_S=60        # ... this far apart: closed for two minutes, or mute for five, is not a blip
LOGIN_WAIT_S=30      # how long one login check waits (above, MUTE)
MIN_UP_S=600         # a Gateway started under 10 minutes ago is still logging in (a good login takes ~15-45 s)
WAIT_UP_S=240        # how long after the restart it must be logged in (installs and Sunday restarts: < 60 s)
SLOTS="0423 0843 1141 1453"   # each starts a new part of the day; the first part begins at 00:00 (03:23's)
MAX_PER_DAY=5        # restarts per New York date: one for each part
CLOSEDOWN="0303"     # = quantt/deploy/ibc_config.py CLOSEDOWN (pinned by a test)

PORT=""; LOCK=""; RECORD=""; DRY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --port) [ $# -ge 2 ] || { echo "REFUSED: --port needs a value" >&2; exit 2; }; PORT="$2"; shift 2 ;;
    --lock) [ $# -ge 2 ] || { echo "REFUSED: --lock needs a value" >&2; exit 2; }; LOCK="$2"; shift 2 ;;
    --record) [ $# -ge 2 ] || { echo "REFUSED: --record needs a value" >&2; exit 2; }; RECORD="$2"; shift 2 ;;
    --dry) DRY=1; shift ;;
    *) echo "REFUSED: unknown argument '$1'" >&2; exit 2 ;;
  esac
done
case "${PORT}" in ''|*[!0-9]*) echo "REFUSED: --port <the API port, a number> is required" >&2; exit 2 ;; esac
case "${LOCK}" in /*) ;; *) echo "REFUSED: --lock <the twin's Gateway session lock, an absolute path> is required" >&2; exit 2 ;; esac
case "${RECORD}" in /*) ;; *) echo "REFUSED: --record <an absolute path> is required" >&2; exit 2 ;; esac
[ ! -L "${RECORD}" ] || { echo "REFUSED: ${RECORD} is a symlink" >&2; exit 2; }
command -v ss >/dev/null 2>&1 || { echo "REFUSED: ss (iproute2) not found: without it a closed port cannot be told from an unread one" >&2; exit 2; }
[ -f "${CHECK}" ] || { echo "REFUSED: ${CHECK} not found: without it an open port cannot be told from a logged-in Gateway" >&2; exit 2; }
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
  if [ "${hm}" -ge 0255 ] && [ "${hm}" -lt 0315 ]; then
    refuse "it is ${hm} New York, inside the Gateway's nightly closedown and start (0255-0315)"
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

# DID THE NIGHT'S START WORK? From 03:15 to 06:00 the Gateway must be up (it was started at 03:08), so one that
# is not is a FAILED run, whatever stopped it; and it stays one by day while no run since has seen it up:
# LEFT, exit 0, at 08:43 would show the night's failure as OK on the morning's board (review of 2835d551, 5).
today="$(date +%Y-%m-%d)"
night=""
if [ "${hm}" -ge 0315 ] && [ "${hm}" -lt 0600 ]; then night=1; fi
due_up="${night}"
if [ -f "${RECORD}" ] && [ "$(awk -v d="${today}" '$1 == d && $3 != "REFUSED" { v = $3 } END { print v }' "${RECORD}")" = "NOT-UP" ]; then
  due_up=1
fi

state="$(systemctl show -p ActiveState --value "${UNIT}")"
if [ "${state}" != "active" ]; then
  if [ -n "${due_up}" ]; then
    note NOT-UP "${UNIT} is ${state} and has not run since tonight's 03:08 start was due; not started from here (read ibgw.err.log, docs/RUNBOOK.md 9.5)"
    exit 1
  fi
  note LEFT "${UNIT} is ${state}, not active: stopped by a person or being restarted by systemd; left alone"
  exit 0
fi
pid="$(systemctl show -p MainPID --value "${UNIT}")"
case "${pid}" in ''|0|*[!0-9]*) note LEFT "${UNIT} is active with no main process (${pid}); left alone"; exit 0 ;; esac
up="$(ps -o etimes= -p "${pid}" | tr -d ' ')" || up=""
case "${up}" in ''|*[!0-9]*) note LEFT "the age of ${UNIT}'s main process ${pid} could not be read; left alone"; exit 0 ;; esac

minutes() { h="${1%??}"; m="${1#??}"; echo $(( ${h#0} * 60 + ${m#0} )); }     # "0325" -> 205

look() {
  # One look: L=ok|closed|mute and WHY, one line. A twin command holding the session lock ends the run (the
  # Gateway is in use, so a restart would cut it off); a check that could not run refuses: neither is "mute".
  if ! listening; then L="closed"; WHY="port ${PORT} closed"; return 0; fi
  rc=0
  WHY="$(runuser -u "${RUN_AS}" -- /usr/bin/python3 -I -B "${CHECK}" --port "${PORT}" --lock "${LOCK}" \
    --wait "${LOGIN_WAIT_S}" 2>&1)" || rc=$?
  WHY="$(printf '%s\n' "${WHY}" | tail -n 1)"
  case "${rc}" in
    0) L="ok" ;;
    41) L="mute" ;;
    3) note LEFT "${WHY}: the Gateway is in use; left alone"; exit 0 ;;
    *) refuse "the login check could not run (exit ${rc}): ${WHY}" ;;
  esac
}

look
# IS THIS TONIGHT'S PROCESS? `ps` gives its age; one that began before tonight's closedown was not restarted.
# Only from 03:15 to 06:00: by day a wrong restart could cost a session, at night it costs a minute.
old=""
if [ -n "${night}" ] \
    && [ "${up}" -gt "$(( ($(minutes "${hm}") - $(minutes "${CLOSEDOWN}")) * 60 ))" ]; then
  old=1
  seen="${UNIT} was not restarted tonight (${WHY})"
elif [ "${L}" = "ok" ]; then
  note OK "${WHY}; ${UNIT} up ${up}s"
  exit 0
elif [ "${up}" -lt "${MIN_UP_S}" ] && [ -n "${due_up}" ]; then
  # started again and again, or late: at the next look it may be between two tries
  note NOT-UP "${WHY}, and ${UNIT} started only ${up}s ago, not at tonight's 03:08; left to log in"
  exit 1
elif [ "${up}" -lt "${MIN_UP_S}" ]; then
  note STARTING "${WHY}, but ${UNIT} started ${up}s ago (under ${MIN_UP_S}s): left to log in"
  exit 0
fi
if [ -z "${old}" ]; then
  i=1; need="${LOOKS}"
  [ "${L}" = "closed" ] || need="${LOGIN_LOOKS}"
  while [ "${i}" -lt "${need}" ]; do
    sleep "${LOOK_GAP_S}"
    i=$((i + 1))
    look
    if [ "${L}" = "ok" ]; then
      note REOPENED "${WHY} at look ${i} of ${need}; nothing done"
      exit 0
    fi
    [ "${L}" = "closed" ] || need="${LOGIN_LOOKS}"
  done
  seen="${WHY} at the last of ${need} looks ${LOOK_GAP_S}s apart, none logged in"
fi

ms="$(date +%M%S)"
case "${ms}" in ?0??) s="${ms#??}"; sleep "$((60 - ${s#0}))" ;; esac     # a job's minute: wait for the next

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
part="0000"
for s in ${SLOTS}; do [ "${hm}" -lt "${s}" ] || part="${s}"; done
restarts_since() {
  # RESTART lines of today from $1 (HHMM) on. No record yet is none; one that cannot be read stops the run.
  [ -f "${RECORD}" ] || { echo 0; return 0; }
  awk -v d="${today}" -v f="$1" '$1 == d && $3 == "RESTART" && (substr($2, 1, 2) substr($2, 4, 2) "") >= (f "") { n++ }
    END { print n + 0 }' "${RECORD}"
}
n="$(restarts_since 0000)"
if [ "$(restarts_since "${part}")" -ge 1 ] || [ "${n}" -ge "${MAX_PER_DAY}" ]; then
  note CAP "${seen}; this part of the day (from ${part}) has had its restart, ${n} today (at most ${MAX_PER_DAY}): left for a person (docs/RUNBOOK.md 9.5, VNC)"
  exit 1
fi
if [ -n "${DRY}" ]; then
  note WOULD-RESTART "${seen}; ${UNIT} up ${up}s; --dry: nothing done"
  exit 0
fi
note RESTART "${seen}; ${UNIT} up ${up}s; restart $((n + 1)) of at most ${MAX_PER_DAY} today"
if ! systemctl try-restart "${UNIT}"; then
  note FAILED "systemctl try-restart ${UNIT} failed (read its journal and ibgw.err.log)"
  exit 1
fi
waited=0
while [ "${waited}" -lt "${WAIT_UP_S}" ]; do
  sleep 10
  waited=$((waited + 10))
  look
  if [ "${L}" = "ok" ]; then
    note UP "${WHY}, within ${waited}s of the restart"
    exit 0
  fi
  # a mute look spent up to LOGIN_WAIT_S of its own: counted, so the run keeps to its stated length
  [ "${L}" = "closed" ] || waited=$((waited + LOGIN_WAIT_S))
done
note STILL-DOWN "${WHY}, ${WAIT_UP_S}s after the restart (read ibgw.out.log: a login IBC could not finish)"
exit 1
