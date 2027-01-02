#!/bin/sh
# Root install of the job that turns the IBKR twin's PAPER sending on and off by itself (docs/RUNBOOK.md 9.11).
#
#   sudo sh install_twin_switch.sh off --tree <the twin's clone>      the switch-off only: it can only stop trading
#   sudo sh install_twin_switch.sh on  --tree <the twin's clone> --python <its venv python>     after `off`
#   sudo sh install_twin_switch.sh ask --tree <the twin's clone> --python <its venv python>    after `on`: 9.12
#   sudo sh install_twin_switch.sh mail-key                           once: this machine's key to that repository
#   sudo sh install_twin_switch.sh uninstall                          sending is turned off first
#
# TWO STAGES, so the half that only stops trading can go in first and be watched alone. `on` as shipped only
# WRITES DOWN what it would have done: ops/twin/switch.json says "record", and only a released change of that
# file, with the ruling it rests on, makes the job act (twin_switch.py, settings).
#
# ONCE `off` IS IN, a send armed by hand is off again at 16:05 and at every restart: each session has to be armed.
#
# EVERYTHING ROOT RUNS IS A ROOT-OWNED COPY in /opt/quantt-twin-switch. The twin's clone belongs to quantt, so a
# root job that ran a file from it would let whoever holds quantt become root.
#
# UNITS (listed in quantt/deploy/install_vm.py TWIN_SWITCH_UNIT_FILES, or the books' installer refuses beside them)
#   quantt-twin-switch-off.service/.timer   16:05 Mon-Fri, after the close
#   quantt-twin-switch-boot.service         at every start, BEFORE the send's timer, which requires it: if it
#                                           fails, the send's timer does not start and nothing is sent
#   quantt-twin-switch.service/.timer       13:00 14:00 15:24 Mon-Fri: the checks (stage `on`)
#   quantt-twin-ask.service/.timer          13:05 14:05 Mon-Fri: the question for the daily check (stage `ask`)
#   quantt-twin-look.service/.timer         every 5 minutes 13:10-15:15, and 15:23: its answer (stage `ask`)
#   quantt-twin-switch-failed.service       only when the job acts: it died or was killed, so sending goes off
set -eu

UNIT_DIR="/etc/systemd/system"
BIN="/opt/quantt-twin-switch"
STATE="/var/lib/quantt-twin-switch"
STOP_DIR="/etc/quantt-twin"
LOGS="/var/log/quantt-twin"
BOOKS_CLONE="/home/quantt/prod/quantt-alpaca"
SEND="quantt-twin-send.service"
UNITS="quantt-twin-switch.timer quantt-twin-switch.service quantt-twin-switch-failed.service quantt-twin-switch-off.timer quantt-twin-switch-off.service quantt-twin-switch-boot.service"
ASK_UNITS="quantt-twin-ask.timer quantt-twin-ask.service quantt-twin-look.timer quantt-twin-look.service"
KEYS="/etc/quantt-twin-switch"
die() { echo "REFUSED: $*" >&2; exit 2; }
step() { echo "== $*"; }
as_quantt() { runuser -u quantt -- env HOME=/home/quantt "$@"; }

MODE="${1:-}"; [ $# -eq 0 ] || shift
TREE=""; PY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --tree) TREE="$2"; shift 2 ;;
    --python) PY="$2"; shift 2 ;;
    *) die "unknown argument '$1'" ;;
  esac
done

check() {
  [ "$(id -u)" -eq 0 ] || die "run as root (sudo)"
  [ "$(timedatectl show -p Timezone --value)" = "America/New_York" ] || die "the machine's zone is not America/New_York"
  hm="$(date +%H%M)"
  if [ "$(date +%u)" -le 5 ]; then
    for w in "1220 1410" "1520 1610"; do
      if [ "${hm}" -ge "${w% *}" ] && [ "${hm}" -lt "${w#* }" ]; then die "it is ${hm} New York, inside a send or switch window (${w})"; fi
    done
  fi
  running="$(systemctl list-units --type=service --state=activating,running --no-legend 'quantt-twin-*')"
  [ -z "${running}" ] || die "a twin job is running: ${running}"
}

check_tree() {
  case "${TREE}" in /*) ;; *) die "--tree <the twin's clone> is required, as an absolute path" ;; esac
  for f in "$@"; do [ -f "${TREE}/${f}" ] || die "${TREE}/${f} is missing"; done
  changes="$(as_quantt git -C "${TREE}" status --porcelain)" || die "git cannot read ${TREE}"
  [ -z "${changes}" ] || die "${TREE} has local modifications"
  as_quantt git -C "${TREE}" tag --points-at HEAD | grep -q '^release-[0-9]' || die "${TREE} is not at a release-* tag"
  [ -f "${UNIT_DIR}/${SEND}" ] || die "${UNIT_DIR}/${SEND} does not exist; install the twin first (install_twin_vm.sh)"
  ! grep -q 'QUANTT_TWIN_STAGING=1' "${UNIT_DIR}/${SEND}" || die "the installed twin is staging, which never sends"
  grep -q '^TWIN_SWITCH_UNIT_FILES' "${BOOKS_CLONE}/quantt/deploy/install_vm.py" \
    || die "the books' clone does not know these units, so its installer would refuse beside them; move it to this release first"
}

unit_file() {
  case "$1" in quantt-twin-switch*|quantt-twin-ask.*|quantt-twin-look.*) ;; *) die "internal: $1 is not a switch unit" ;; esac
  cat > "${UNIT_DIR}/$1"
  chmod 644 "${UNIT_DIR}/$1"
  echo "   ${UNIT_DIR}/$1"
}

write_off_units() {
  unit_file quantt-twin-switch-off.service <<UNIT
# WRITTEN by quantt/deploy/install_twin_switch.sh. Turns the twin's paper sending off; it cannot turn it on.
[Unit]
Description=QUANTT IBKR twin: paper sending off

[Service]
Type=oneshot
ExecStart=/bin/sh ${BIN}/twin_send_off.sh --why close
TimeoutStartSec=60
UNIT
  unit_file quantt-twin-switch-off.timer <<UNIT
# After the 16:00 close. Not replayed when missed: a machine that was down turns sending off as it starts.
[Unit]
Description=QUANTT IBKR twin: paper sending off after the close

[Timer]
OnCalendar=Mon..Fri *-*-* 16:05:00
AccuracySec=1s
Persistent=false
Unit=quantt-twin-switch-off.service

[Install]
WantedBy=timers.target
UNIT
  # DefaultDependencies=no: with them this unit would wait for basic.target, which waits for the timers, which
  # wait for this unit. systemd breaks such a loop by dropping a job, and it could drop this one.
  unit_file quantt-twin-switch-boot.service <<UNIT
# WRITTEN by quantt/deploy/install_twin_switch.sh. Sending is off after every start of the machine.
[Unit]
Description=QUANTT IBKR twin: paper sending off at every start
DefaultDependencies=no
After=sysinit.target
Before=quantt-twin-send.timer quantt-twin-send.service shutdown.target
Conflicts=shutdown.target

[Service]
Type=oneshot
ExecStart=/bin/sh ${BIN}/twin_send_off.sh --why boot
TimeoutStartSec=60

[Install]
RequiredBy=quantt-twin-send.timer
UNIT
}

write_on_units() {
  # $1 the mode the installed settings give: record | act
  if [ "$1" = "act" ]; then
    on_failure="OnFailure=quantt-twin-switch-failed.service"
    unit_file quantt-twin-switch-failed.service <<UNIT
# WRITTEN by quantt/deploy/install_twin_switch.sh. The switch job died or was killed: sending goes off.
[Unit]
Description=QUANTT IBKR twin: paper sending off after a failure of the switch

[Service]
Type=oneshot
ExecStart=/bin/sh ${BIN}/twin_send_off.sh --why failure
TimeoutStartSec=60
UNIT
  else
    on_failure="# mode record: the job changes nothing, so its failure changes nothing either"
    rm -f "${UNIT_DIR:?}/quantt-twin-switch-failed.service"
  fi
  # 240 s: a run at 15:24 is over, or killed and sending off, before the first send at 15:30.
  unit_file quantt-twin-switch.service <<UNIT
# WRITTEN by quantt/deploy/install_twin_switch.sh (mode $1). ROOT, because only root may edit the send's unit. It
# never talks to the broker itself: the order list is rebuilt as quantt, by run_twin.sh's dry send.
[Unit]
Description=QUANTT IBKR twin: may paper sending be on today ($1)
Wants=quantt-secret.service quantt-twin-secret.service
After=quantt-secret.service quantt-twin-secret.service quantt-ibgw.service
${on_failure}

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I -B ${BIN}/twin_switch.py --tree ${TREE} --python ${PY}
TimeoutStartSec=240
StandardOutput=append:${LOGS}/switch.out.log
StandardError=append:${LOGS}/switch.err.log
UNIT
  unit_file quantt-twin-switch.timer <<UNIT
# New York. 13:00 and 14:00 leave time to repair what is missing; 15:24 follows the events book's 15:20 plan and
# precedes the first send at 15:30. A day that closes at 13:00 is not covered: its sends are at 12:30 to 12:40.
[Unit]
Description=QUANTT IBKR twin: the switch's schedule

[Timer]
OnCalendar=Mon..Fri *-*-* 13:00:00
OnCalendar=Mon..Fri *-*-* 14:00:00
OnCalendar=Mon..Fri *-*-* 15:24:00
AccuracySec=1s
Persistent=false
Unit=quantt-twin-switch.service

[Install]
WantedBy=timers.target
UNIT
}

write_ask_units() {
  after="quantt-secret.service quantt-twin-secret.service"
  # 235 s for the question: the dry send may take 150. 55 s for a look: the last one, at 15:23, is over before the
  # switch reads what it left at 15:24. One that is killed leaves nothing new, and the switch then refuses.
  for job in ask look; do
    if [ "${job}" = "ask" ]; then limit=235; what="the question for the daily check"; else limit=55; what="the daily check's answer"; fi
    unit_file "quantt-twin-${job}.service" <<UNIT
# WRITTEN by quantt/deploy/install_twin_switch.sh. ROOT, because only root may file a decision. It sends no order
# and turns nothing on.
[Unit]
Description=QUANTT IBKR twin: ${what}
Wants=${after}
After=${after} quantt-ibgw.service

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I -B ${BIN}/twin_ask.py ${job} --tree ${TREE} --python ${PY}
TimeoutStartSec=${limit}
StandardOutput=append:${LOGS}/${job}.out.log
StandardError=append:${LOGS}/${job}.err.log
UNIT
  done
  unit_file quantt-twin-ask.timer <<UNIT
# New York. After the events book's last morning plan (12:15) and the switch's own 13:00 and 14:00 runs.
[Unit]
Description=QUANTT IBKR twin: the question's schedule

[Timer]
OnCalendar=Mon..Fri *-*-* 13:05:00
OnCalendar=Mon..Fri *-*-* 14:05:00
AccuracySec=1s
Persistent=false
Unit=quantt-twin-ask.service

[Install]
WantedBy=timers.target
UNIT
  unit_file quantt-twin-look.timer <<UNIT
# Not 14:55: the Gateway's watchdog may restart it in that minute. Not 15:20: with that look a failed one at 15:23 would still be fresh enough at 15:24 (twin_switch.py LOOKED_MAX_S).
[Unit]
Description=QUANTT IBKR twin: the answer's schedule

[Timer]
OnCalendar=Mon..Fri *-*-* 13:10,15,20,25,30,35,40,45,50,55:00
OnCalendar=Mon..Fri *-*-* 14:00,05,10,15,20,25,30,35,40,45,50:00
OnCalendar=Mon..Fri *-*-* 15:00,05,10,15,23:00
AccuracySec=1s
Persistent=false
Unit=quantt-twin-look.service

[Install]
WantedBy=timers.target
UNIT
}

install_off() {
  check
  check_tree quantt/deploy/vm/twin_send_off.sh
  step "the switch-off, root-owned, in ${BIN}"
  install -d -o root -g root -m 755 "${BIN}" "${STATE}" "${STOP_DIR}"
  install -o root -g root -m 755 "${TREE}/quantt/deploy/vm/twin_send_off.sh" "${BIN}/twin_send_off.sh"
  write_off_units
  systemctl daemon-reload
  systemctl enable quantt-twin-switch-boot.service >/dev/null
  systemctl enable --now quantt-twin-switch-off.timer >/dev/null
  echo "installed: sending goes off at 16:05 and at every start. What sending is now was not changed."
}

install_on() {
  check
  check_tree quantt/deploy/vm/twin_switch.py quantt/deploy/vm/run_twin.sh ops/twin/switch.json ops/twin/ask.json quantt/twin/config.py
  [ -x "${PY}" ] || die "--python <the twin's venv python> is required"
  [ -f "${BIN}/twin_send_off.sh" ] || die "the switch-off is not installed; run this script with 'off' first"
  for u in quantt-twin-switch-off.timer quantt-twin-switch-boot.service; do
    systemctl is-enabled "${u}" >/dev/null 2>&1 || die "${u} is not enabled; run this script with 'off' first"
  done
  grep -q '^PERSON_OFF = ' "${TREE}/quantt/twin/config.py" || die "the twin at ${TREE} does not obey the stop file"
  step "the switch, root-owned, in ${BIN}"
  install -d -o root -g root -m 700 "${STATE}/approvals"
  install -o root -g root -m 755 "${TREE}/quantt/deploy/vm/twin_switch.py" "${BIN}/twin_switch.py"
  install -o root -g root -m 755 "${TREE}/quantt/deploy/vm/run_twin.sh" "${BIN}/run_twin.sh"
  install -o root -g root -m 644 "${TREE}/ops/twin/switch.json" "${BIN}/switch.json"
  install -o root -g root -m 644 "${TREE}/ops/twin/ask.json" "${BIN}/ask.json"     # the most orders a list may have
  mode="$(/usr/bin/python3 -I -B "${BIN}/twin_switch.py" --print-mode)" || die "ops/twin/switch.json is refused"
  write_on_units "${mode}"
  systemctl daemon-reload
  systemctl enable --now quantt-twin-switch.timer >/dev/null
  echo "installed in mode ${mode}. Approvals are read from ${STATE}/approvals; the record is ${LOGS}/switch.record"
}

install_ask() {
  check
  check_tree quantt/deploy/vm/twin_ask.py quantt/deploy/vm/twin_seal.py quantt/twin/packet.py ops/twin/ask.json
  [ -x "${PY}" ] || die "--python <the twin's venv python> is required"
  systemctl is-enabled quantt-twin-switch.timer >/dev/null 2>&1 || die "the switch is not installed; run this script with 'on' first"
  # The switch must be the one that knows how fresh the answers have to be, and run_twin.sh the one that knows `packet`.
  for f in twin_switch.py run_twin.sh; do
    cmp -s "${TREE}/quantt/deploy/vm/${f}" "${BIN}/${f}" || die "${BIN}/${f} is another release's; run this script with 'on' first"
  done
  command -v openssl >/dev/null || die "openssl is missing"
  grep -q '^TWIN_ASK_UNIT_FILES' "${BOOKS_CLONE}/quantt/deploy/install_vm.py" \
    || die "the books' clone does not know these units; move it to this release first"
  step "the question and its answer, root-owned, in ${BIN}"
  install -d -o root -g root -m 700 "${STATE}/questions"
  install -o root -g root -m 755 "${TREE}/quantt/deploy/vm/twin_ask.py" "${BIN}/twin_ask.py"
  install -o root -g root -m 644 "${TREE}/quantt/deploy/vm/twin_seal.py" "${BIN}/twin_seal.py"
  install -o root -g root -m 644 "${TREE}/ops/twin/ask.json" "${BIN}/ask.json"
  mode="$(/usr/bin/python3 -I -B "${BIN}/twin_ask.py" print-mode)" || die "ops/twin/ask.json is refused"
  if [ "${mode}" = "call" ]; then
    [ -f "${KEYS}/mail_key" ] || die "this machine has no key to the repository; run this script with 'mail-key' first"
    install -o root -g root -m 644 "${TREE}/quantt/deploy/vm/github_known_hosts" "${KEYS}/known_hosts"
  fi
  write_ask_units
  systemctl daemon-reload
  systemctl enable --now quantt-twin-ask.timer quantt-twin-look.timer >/dev/null
  echo "installed in mode ${mode}. Questions are kept in ${STATE}/questions; the record is ${LOGS}/switch.record"
}

mail_key() {
  # Made here and never copied: only its public half leaves this machine. An existing one is kept.
  [ "$(id -u)" -eq 0 ] || die "run as root (sudo)"
  command -v ssh-keygen >/dev/null || die "ssh-keygen is missing"
  install -d -o root -g root -m 700 "${KEYS}"
  [ -e "${KEYS}/mail_key" ] || ssh-keygen -q -t ed25519 -N "" -C "quantt-twin-switch-mail" -f "${KEYS}/mail_key"
  chmod 600 "${KEYS}/mail_key"
  echo "The public half, to add to the repository as a deploy key with write access:"
  cat "${KEYS}/mail_key.pub"
}

uninstall() {
  check
  if [ -f "${BIN}/twin_send_off.sh" ]; then sh "${BIN}/twin_send_off.sh" --why person || die "sending could not be shown to be off"; fi
  for u in ${ASK_UNITS} ${UNITS}; do
    systemctl disable --now "${u}" 2>/dev/null || true
    rm -f "${UNIT_DIR:?}/${u:?}"
  done
  systemctl daemon-reload
  # The send's timer required the start-up unit; stopping that one may have stopped the timer with it.
  [ ! -f "${UNIT_DIR}/quantt-twin-send.timer" ] || systemctl start quantt-twin-send.timer
  echo "uninstalled, with sending off. The record, the approvals, the repository's key and any stop file are kept."
}

case "${MODE}" in
  off) install_off ;;
  on) install_on ;;
  ask) install_ask ;;
  mail-key) mail_key ;;
  uninstall) uninstall ;;
  *) die "usage: sudo sh $0 off|on|ask|mail-key|uninstall --tree <clone> [--python <venv python>]" ;;
esac
