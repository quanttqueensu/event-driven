"""The twin's ruled settings (`ops/twin/ibkr_twin.json`) and its clock rules. Every key is required,
but `hold_one_name` (THE SWITCH, `load`), which is off when absent.

THE TIMES (contract §4.3; team lead 2026-11-25). Measured from the Alpaca calendar's close for the
session, so a 13:00 early close moves every one with it (2026-11-27, the day after Thanksgiving,
is the first armed session and a 13:00 close):

    send slot        close - 30 min     15:30   (12:30 on a 13:00 close)
    first backup     close - 26 min     15:34   (12:34): room for a whole day's batch
    last backup      close - 20 min     15:40   (12:40): a longer outage; sends what fits
    refuse from      close - 15 min     15:45   (12:45): five minutes before the MOC cut-off
    stop the batch   close - 12 min     15:48   (12:48): an order not out by then is not sent
    verify           17:45, after the Alpaca books' verifies (17:30, 17:35), any close; retried 18:30,
                     20:30, 23:00; a 07:00 catch-up (VERIFY_SLOTS_ET)

The MOC cut-off is IBKR's 15:50 for every venue, the earlier of the two published figures (IBKR's
MOC page; NYSE puts Arca's freeze at 15:59; contract §4.3). NYSE's freeze is ten minutes before the
end of Core Trading Hours (Rule 7.35), so it is 12:50 on a 13:00 close. NYSE cancels and reduces no
MOC after the freeze, so nothing here ever cancels.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import math
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO / "ops" / "twin" / "ibkr_twin.json"
STATE_DIR_NAME = "twin"
ENV_STAGING = "QUANTT_TWIN_STAGING"

# THE SLOTS, minutes before the close: the send, then its backups, each a timer firing (install_twin_vm.sh).
# 26 added on 2026-12-08 (team lead, "three slots"). On 2026-12-07 the 15:30 run was refused at once
# (the Gateway timed out on its startup executions request, 34 s after the timer fired), and the only
# backup, 15:40, began placing at 15:40:32: at 3.3 s an order (mean, the 108 it placed; 3.0 s median)
# it reached 15:46:32 with 108 of 112 out, and place_by cut the last 4 (JFR's two legs, BUI, BIT;
# about $21k) [V: the VM's twin/2026-12-07 orders.jsonl and send_1530.json]. The events book alone
# sends about 110 orders a day, so a 15:40 start cannot fit a normal day. 15:34 can: 12.5 minutes to
# place_by. 15:40 stays as the last try, for a Gateway that is down longer than four minutes (a
# restart and its login); it places what fits before place_by, as it always did.
SEND_SLOT_MIN = (30, 26, 20)
REFUSE_FROM_MIN = 15
STOP_BATCH_MIN = 12
CANCEL_REFUSE_MIN = 10       # the freeze: NYSE cancels no MOC after it (cancel-open refuses)
SLOT_SLACK = dt.timedelta(minutes=5)
assert all(a > b for a, b in zip(SEND_SLOT_MIN, SEND_SLOT_MIN[1:])), "slots must run earliest first"
assert SEND_SLOT_MIN[-1] > REFUSE_FROM_MIN > STOP_BATCH_MIN > CANCEL_REFUSE_MIN

# The twin's other fixed times, New York, as its timers fire them (install_twin_vm.sh; pinned there by
# quantt/twin/tests/test_feed.py). The feed (quantt/twin/feed.py) keeps off the Gateway around them.
VERIFY_ET = dt.time(17, 45)
# Every verify slot (the 07:00 catch-up, 17:45, and the retries; quantt/twin/verify.py LAST_SLOT is the
# last). The feed keeps off the Gateway around EVERY one (feed.windows), not only 17:45.
VERIFY_SLOTS_ET = (dt.time(7, 0), VERIFY_ET, dt.time(18, 30), dt.time(20, 30), dt.time(23, 0))
PROBE_ET = (dt.time(9, 0), dt.time(12, 0), dt.time(15, 15))

# THE GATEWAY SESSION LOCK (quantt/broker/ibkr.py, THE SESSION LOCK; B10). Every IBKRClient the desk
# builds takes this one file's flock from connect to disconnect, so the twin's phases and the feed are
# never connected at the same moment. It lives in the twin's own state directory (0700, quantt), so no
# other user can take it. The twin's phases WAIT for it up to TWIN_LOCK_WAIT_S (the feed keeps clear of
# their windows, so a wait is a backstop, never the plan); the feed never waits (quantt/twin/feed.py).
GATEWAY_LOCK_NAME = ".gateway.lock"
TWIN_LOCK_WAIT_S = 90.0

# THE SEND'S PLACEMENT DEADLINE AND RUN LIMIT (final check, 2026-11-25; replaces a limit counted from the
# run's start, which would have cut a slow but healthy batch of 200-300 orders short at 12:37).
#   place_by  = stop_batch - SEND_PLACE_MARGIN_S: 12:46:30 on a 13:00 close, 15:46:30 on a 16:00 close. The
#               batch places nothing from then on, and records the rest as a cut-off (times()).
#   the kill  = SEND_RUN_LIMIT_S after the unit starts (install_twin_vm.sh TimeoutStartSec, pinned to
#               this by a test): from the first slot that is stop_batch itself, 12:48 / 15:48,
#               90 s after place_by and two minutes before the freeze. It is the backstop only: every IBKR
#               request is bounded by REQUEST_TIMEOUT_S, and one order's placement by ibkr.ACK_BUDGET_S (61 s:
#               open-order looks every second from 1 s to ACK_WAIT_S, a status watch ending at most
#               ACK_WAIT_S after placement, and a last look at SECOND_LOOK_S, starting by SECOND_LOOK_S + 1 s).
# WHY THIS NEVER SENDS TWICE. systemd never runs two instances of one unit at once. A timer that elapses
# while its oneshot is still running starts no second run; it fires once that run has ended, and at once
# if a calendar time passed meanwhile: systemd 255 (the VM's) schedules the next calendar elapse from the
# last trigger, so 15:34 is already due when a 15:30 run ends at 15:35 [S: systemd.timer(5), fetched
# 2026-12-08 by the release check's execution-engineer; systemd's timer_enter_waiting, not re-read].
# CORRECTED 2026-12-08 (release check wf_5d213bde-49c of d7ca408, both reviewers): this comment said such a
# firing "is merged into its running start job" and starts nothing; it is held back and runs after.
# From 2026-12-08 that is the everyday case: a healthy 15:30 batch runs about five minutes (15:30:13 to
# 15:35:23 on 2026-12-04), so the 15:34 firing runs as soon as it ends and idles on DONE (exit 5, a
# success to systemd). Any run after a send that wrote STARTED refuses on STARTED, which the first
# wrote exclusively before its first order and never removes, or on the order log's intent lines and any
# order resting at IBKR (quantt/twin/guard.py). A first run that ended before STARTED sent nothing, so the
# next slot's run (15:34 on 2026-12-07's pattern) is a real retry.
# A backup that starts at 12:34 is killed at 12:52, one at 12:40 at 12:58; neither places anything after
# 12:46:30 all the same.
# 90 s since 2026-11-29 (release check of 2d358c8): it must exceed broker.ibkr.ACK_BUDGET_S (61 s), the
# longest one order's placement can take, so an order placed just before place_by is settled before
# the kill. Pinned by quantt/twin/tests/test_hung_gateway.py.
SEND_PLACE_MARGIN_S = 90
# The port filter's verdict, written by root's check (quantt/deploy/vm/ibgw_check_firewall.sh --status)
# into root's own directory, never into the twin's state, which quantt owns (final check, 2026-11-25).
FIREWALL_STATUS = Path("/run/quantt-ibgw-status/firewall.json")
# A PERSON SAYS OFF (docs/RUNBOOK.md 9.11). While this file exists no send transmits, on any setting: a person makes
# it and only a person removes it. It is not DRY_RUN=1, which is also how sending rests between sessions, so the
# job that may turn sending on (quantt/deploy/vm/twin_switch.py) could not tell a person's stop from a rest.
PERSON_OFF = Path("/etc/quantt-twin/PERSON_SAYS_OFF")
SEND_RUN_LIMIT_S = (SEND_SLOT_MIN[0] - STOP_BATCH_MIN) * 60


class ConfigError(RuntimeError):
    """The twin's settings file is missing a key or holds a value outside its range."""


def gateway_lock_path(state: Path) -> Path:
    """`<twin state>/.gateway.lock`, refusing a directory that is not the twin's (named `twin`)."""
    state = Path(state)
    if state.name != STATE_DIR_NAME:
        raise ConfigError(f"the Gateway lock lives in the twin's state directory (named {STATE_DIR_NAME!r}); "
                          f"{state} is not it")
    return state / GATEWAY_LOCK_NAME


@dataclasses.dataclass(frozen=True)
class TwinConfig:
    bp_fit_fraction: float
    nlv_report_only: bool
    hold_one_name: bool = False      # quantt/twin/hold_one.py; off is the behaviour before 2026-12-24


def _no_repeats(pairs: list) -> dict:
    """A JSON object whose keys are each written once. json keeps the LAST of two, so a file saying
    `hold_one_name` false and, lower down, true would be on with nobody having been told."""
    out = {}
    for k, v in pairs:
        if k in out:
            raise ConfigError(f"the key {k!r} is written twice")
        out[k] = v
    return out


def load(path: Path = CONFIG_PATH) -> TwinConfig:
    """THE SWITCH, `hold_one_name` (quantt/twin/hold_one.py): exactly `true` or `false`. Absent is
    off, the behaviour before the key existed (CLAUDE.md: a new key defaults to current behaviour).
    Anything else ("true", 1, null) raises, as does a file that is not JSON or repeats a key: no
    phase starts, so nothing is sent on a switch that cannot be read."""
    try:
        text = Path(path).read_text()
    except (OSError, ValueError) as e:
        raise ConfigError(f"{path} cannot be read ({type(e).__name__}: {e})") from None
    return parse(text, path)


def parse(text: str, path) -> TwinConfig:
    """`load` for text read elsewhere (the health board reads the VM's file); `path` names it."""
    try:
        d = json.loads(text, object_pairs_hook=_no_repeats)
    except (ValueError, ConfigError) as e:
        raise ConfigError(f"{path} cannot be read ({type(e).__name__}: {e})") from None
    if not isinstance(d, dict):
        raise ConfigError(f"{path} is not an object")
    for k in ("bp_fit_fraction", "nlv_report_only"):
        if k not in d:
            raise ConfigError(f"{path} has no {k}")
    f = d["bp_fit_fraction"]
    if isinstance(f, bool) or not isinstance(f, (int, float)) or not math.isfinite(f) or not 0 < f <= 1:
        raise ConfigError(f"{path}: bp_fit_fraction {f!r} is not a number in (0, 1]")
    if d["nlv_report_only"] is not True:
        raise ConfigError(f"{path}: nlv_report_only must be true until a measured tolerance is ruled")
    one = d.get("hold_one_name", False)
    if not isinstance(one, bool):
        raise ConfigError(f"{path}: hold_one_name {one!r} is not true or false")
    return TwinConfig(float(f), True, one)


# NYSE's scheduled 13:00 early closes, copied from NYSE's own page (docs/REFERENCES.md §12ib:
# https://www.nyse.com/markets/hours-calendars, "Holidays & Trading Hours", read 2026-11-26).
# Dated, not a rule: the 2026-11-25 build's rule ("the day after Thanksgiving, December 24 and
# July 3, every year") was wrong in both directions. July 3 2026 is a full holiday, there is no
# July early close in 2027, and 24 December 2027 is the observed Christmas holiday. A year not
# listed here makes the twin refuse by name until someone copies that year's page in.
EARLY_CLOSES_1300 = frozenset({
    dt.date(2026, 11, 27), dt.date(2026, 12, 24),
    dt.date(2027, 11, 26),
    dt.date(2028, 7, 3), dt.date(2028, 11, 24),
})
EARLY_CLOSE_YEARS = frozenset({2026, 2027, 2028})


def expected_close(day: dt.date) -> str:
    """The NYSE close this repo expects on a trading day, "HH:MM", to check Alpaca's calendar row
    against (review of the build, finding 14: refuse when they disagree, as the books do on
    whether a day trades). `ops/schedule/nyse_calendar.py` knows full closes only and treats early
    closes as trading days; it is not changed here (the Alpaca books read it). The early closes
    are NYSE's own dated list (EARLY_CLOSES_1300, above). A year outside EARLY_CLOSE_YEARS raises
    LookupError, which the send turns into a named refusal: never a guessed close."""
    from ops.schedule.nyse_calendar import is_trading_day
    if not is_trading_day(day):
        raise ValueError(f"{day} is not a trading day by nyse_calendar")
    if day.year not in EARLY_CLOSE_YEARS:
        raise LookupError(f"no NYSE early-close list for {day.year} in quantt/twin/config.py; "
                          "copy it from NYSE's holidays page before trading that year")
    return "13:00" if day in EARLY_CLOSES_1300 else "16:00"


def close_et(day: dt.date, calendar_close: str) -> dt.datetime:
    from quantt.session.gate import ET
    if not re.fullmatch(r"\d{2}:\d{2}", calendar_close or ""):
        raise ValueError(f"calendar close {calendar_close!r} is not HH:MM")
    hh, mm = map(int, calendar_close.split(":"))
    return dt.datetime.combine(day, dt.time(hh, mm), tzinfo=ET)


def times(close: dt.datetime) -> dict:
    m = dt.timedelta(minutes=1)
    return {"slots": [close - s * m for s in SEND_SLOT_MIN],
            "refuse_from": close - REFUSE_FROM_MIN * m, "stop_batch": close - STOP_BATCH_MIN * m,
            "place_by": close - STOP_BATCH_MIN * m - dt.timedelta(seconds=SEND_PLACE_MARGIN_S),
            "freeze": close - CANCEL_REFUSE_MIN * m, "close": close}


def slot_state(now: dt.datetime, close: dt.datetime) -> str:
    """"early" (before the first slot, less the slack: the 12:30 fire on a 16:00 day), "slot",
    "too_late" (from the refuse time to the close: a REFUSED send), or "after_close" (the 15:30
    fire on a 13:00 day). Only "slot" may send."""
    t = times(close)
    if now < t["slots"][0] - SLOT_SLACK:
        return "early"
    if now >= close:
        return "after_close"
    if now >= t["refuse_from"]:
        return "too_late"
    return "slot"
