#!/bin/sh
# Turn the IBKR twin's paper sending OFF. Root. It can only stop trading: it writes DRY_RUN=1 into
# quantt-twin-send.service, reloads systemd and proves that systemd has loaded 1. It has no way to write 0.
#
#   sh twin_send_off.sh --why close|boot|failure|refused|person [--unit-dir D] [--state D] [--record F] [--env-file F]
#
# WHO RUNS IT (quantt/deploy/install_twin_switch.sh; docs/RUNBOOK.md 9.11): 16:05 New York each weekday, every
# start of the machine before the send's timer may start, and the switch job (twin_switch.py) whenever a
# check does not pass or the job dies. A person may run it too, but a person who wants sending to STAY off makes
# the stop file: the switch could turn sending on again after this script, and never while that file exists.
#
# WHY IT IS SHELL AND NOT PART OF THE SWITCH: whatever breaks the switch (Python, its settings, its files)
# must not break the thing that turns sending off.
#
# IF IT CANNOT PROVE 1, IT STOPS THE SEND'S TIMER and exits 1. A session is then missed, loudly, which is the
# side to fail on. That timer stays stopped until a person starts it or the machine restarts.
# An order already sent is not touched: nothing here talks to the broker.
set -u

WHY=""; UNIT_DIR="/etc/systemd/system"; STATE="/var/lib/quantt-twin-switch"; RECORD="/var/log/quantt-twin/switch.record"
ENV_FILE="/run/quantt-twin/ibkr.env"
while [ $# -gt 0 ]; do
  [ -n "${2:-}" ] || { echo "REFUSED: $1 needs a value" >&2; exit 2; }
  case "$1" in
    --why) WHY="$2" ;;
    --unit-dir) UNIT_DIR="$2" ;;
    --state) STATE="$2" ;;
    --record) RECORD="$2" ;;
    --env-file) ENV_FILE="$2" ;;
    *) echo "REFUSED: unknown argument '$1'" >&2; exit 2 ;;
  esac
  shift 2
done
case "${WHY}" in close|boot|failure|refused|person) ;; *) echo "REFUSED: --why close|boot|failure|refused|person" >&2; exit 2 ;; esac
SEND="quantt-twin-send.service"; TIMER="quantt-twin-send.timer"; UNIT="${UNIT_DIR}/${SEND}"

# One line a run. A record that cannot be written is said on stderr and never stops the switching off.
say() {
  line="{\"at\": \"$(date +%Y-%m-%dT%H:%M:%S%z)\", \"job\": \"off\", \"why\": \"${WHY}\", \"result\": \"$1\", \"was\": \"$2\"}"
  echo "${line}"
  { printf '%s\n' "${line}" >> "${RECORD}"; } 2>/dev/null || echo "WARNING: no line written to ${RECORD}" >&2
}
# Every DRY_RUN systemd has loaded for the send, so that two of them never read as one "1".
loaded() {
  systemctl show -p Environment "${SEND}" 2>/dev/null | sed 's/^Environment=//' | tr ' ' '\n' | tr -d '"' \
    | sed -n 's/^DRY_RUN=//p' | tr '\n' ' ' | sed 's/ $//'
}
# systemd lets the send's EnvironmentFile win over its unit, so a DRY_RUN there is what would run (review of
# ee510fa6). boot_secrets.py writes one line, the account; anything naming DRY_RUN is a damaged file.
overridden() { [ -e "${ENV_FILE}" ] && grep -q 'DRY_RUN' "${ENV_FILE}"; }
unproven() {
  if systemctl stop "${TIMER}"; then say TIMER-STOPPED "${1:-unread}"; else say STILL-ON "${1:-unread}"; fi
  echo "FAILED: DRY_RUN=1 cannot be shown for ${SEND} ($2); see the record" >&2
  exit 1
}

was="$(loaded)"
if [ ! -e "${UNIT}" ]; then
  [ -z "${was}" ] || unproven "${was}" "the unit's file is gone and systemd still has it loaded"
  say NO-UNIT none; exit 0
fi
# on.json is the switch's note that IT turned sending on. It goes only when this script is what ends that: 0 both
# loaded and on disk, and no person asking. Found at 1, or half at 1, a person was here first, and the note is how
# the switch still knows that at 15:24 (review of ee510fa6: it was deleted at 14:00, and 15:24 turned sending on).
if [ "${WHY}" != "person" ] && [ "${was}" = "0" ] && grep -q '^Environment=DRY_RUN=0$' "${UNIT}"; then
  rm -f "${STATE:?}/on.json" 2>/dev/null
fi
if ! overridden && [ "${was}" = "1" ] && ! grep 'DRY_RUN=' "${UNIT}" | grep -v '^#' | grep -qv '^Environment=DRY_RUN=1$'; then
  say ALREADY-OFF 1; exit 0
fi
# A new file moved into place, so a crash leaves the old unit or the new one and never half of one.
if tmp="$(mktemp "${UNIT_DIR}/.${SEND}.XXXXXX")"; then
  if sed 's/^\([[:space:]]*Environment=.*DRY_RUN=\)[^[:space:]"]*/\11/' "${UNIT}" > "${tmp}" && chmod 644 "${tmp}"; then
    mv -f "${tmp}" "${UNIT}"
  fi
  [ ! -e "${tmp}" ] || rm -f "${tmp:?}"
fi
systemctl daemon-reload
now="$(loaded)"
! overridden || unproven "${now}" "${ENV_FILE} sets it too"       # after the 1 is written: that part still helps
[ "${now}" = "1" ] || unproven "${now}" "systemd has '${now}' loaded"
say OFF "${was:-unread}"
