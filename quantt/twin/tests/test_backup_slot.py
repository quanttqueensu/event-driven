"""The send's backup slots (team lead 2026-12-08, "three slots"): a backup early enough to place a whole
day's batch, and the old 15:40 kept as the last try.

THE INCIDENT. On 2026-12-07 the 15:30 run was refused at once (the Gateway timed out on its startup
executions request) and the only backup, 15:40, placed its first order at 15:40:32. It placed 108 of
112 orders by 15:46:32, at 3.3 s an order on average, and `place_by` (15:46:30) cut the last 4 (JFR's
two legs, BUI, BIT) [V: the VM's twin/2026-12-07 orders.jsonl, send_1530.json and the unit journal].
The events book alone sends about 110 orders a day, so a backup at close - 20 cannot fit an ordinary
day. These tests pin the room a backup leaves, against the measured pace of that day, and pin that the
timers the installer writes are exactly the slots the runner knows."""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from quantt.session.gate import ET
from quantt.twin import config

INSTALL = Path(config.REPO) / "quantt" / "deploy" / "install_twin_vm.sh"

# Measured on 2026-12-07 [V: twin/2026-12-07/orders.jsonl on the VM, read 2026-12-08]: the 15:40 backup's
# timer fired at 15:40:00 and its first `intent` line is 15:40:32 (connect, reads, gates); 108 orders were
# placed from 15:40:32 to 15:46:32, 359 s from the first intent to the last `placed`.
STARTUP_S = 32
PER_ORDER_S = 359 / 108
INCIDENT_ORDERS = 112          # the 2026-12-07 batch, all three books netted
HEADROOM_ORDERS = 200          # what the first backup is meant to fit (about twice an ordinary day)


def _room_orders(slot: dt.datetime, place_by: dt.datetime) -> float:
    """How many orders a run started at `slot` places before `place_by`, at the 2026-12-07 pace."""
    return ((place_by - slot).total_seconds() - STARTUP_S) / PER_ORDER_S


def _closes():
    day = dt.date(2026, 12, 7)
    return [dt.datetime.combine(day, dt.time(16, 0), tzinfo=ET), dt.datetime.combine(day, dt.time(13, 0), tzinfo=ET)]


def test_the_first_backup_places_the_whole_2026_12_07_batch_on_either_close():
    # Fails against the old slots (30, 20): a 15:40 start has room for about 107 orders, and 112 were due.
    for close in _closes():
        t = config.times(close)
        first_backup = t["slots"][1]
        assert _room_orders(first_backup, t["place_by"]) >= INCIDENT_ORDERS, (close, first_backup)
        assert _room_orders(first_backup, t["place_by"]) >= HEADROOM_ORDERS, (close, first_backup)


def test_the_old_backup_alone_could_not_and_stays_as_the_last_try():
    # The arithmetic above reproduces the incident: from close - 20 the batch does not fit ...
    for close in _closes():
        t = config.times(close)
        last = t["slots"][-1]
        assert last == close - dt.timedelta(minutes=20)
        assert _room_orders(last, t["place_by"]) < INCIDENT_ORDERS
        # ... and every slot is a real send slot, earliest first, before the refuse time.
        assert t["slots"] == sorted(t["slots"]) and len(set(t["slots"])) == len(t["slots"]) == 3
        for s in t["slots"]:
            assert config.slot_state(s, close) == "slot"
        assert config.slot_state(t["refuse_from"], close) == "too_late"


def test_the_installed_send_timer_fires_exactly_at_the_runners_slots():
    """The timer is the only thing that starts a backup: a slot the runner knows but no timer fires is
    no backup at all, and a firing the runner does not know is a run nobody planned."""
    t = INSTALL.read_text()
    m = re.search(r"^\s*timer send ((?:\"[^\"]*\"\s*(?:\\\n\s*)?)+)$", t, re.M)
    assert m, "no `timer send` line in install_twin_vm.sh"
    fired = re.findall(r'"Mon\.\.Fri \*-\*-\* (\d{2}:\d{2}):00"', m.group(1))
    assert len(fired) == len(re.findall(r'"[^"]*"', m.group(1))), "a send firing that is not Mon..Fri HH:MM:00"
    want = sorted({f"{s:%H:%M}" for close in _closes() for s in config.times(close)["slots"]})
    assert sorted(fired) == want == ["12:30", "12:34", "12:40", "15:30", "15:34", "15:40"]
