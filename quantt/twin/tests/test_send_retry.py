"""One unanswered read, or one bad book, must not cost the day for every book (2026-12-24 reliability audit).

THE INCIDENTS. On 2026-12-07 the Gateway did not answer one startup request, the 15:30 run ended there,
and the backup ran out of time with 108 of 112 orders placed. The rest here were reproduced offline by the
audit, never seen in prod: a bad field in the events plan refusing the core and C4, and a run that found no
plan at all writing DONE, so plans saved before the backup slot were not sent and verify said PASS.

What must stay true: an attempt that asks again never follows one that wrote STARTED, and a refusal that is
an answer (a halt, a ledger break, the wrong account) is final at once."""
from __future__ import annotations

import json

import pytest

from quantt.broker.alpaca import AlpacaHTTPError
from quantt.twin import run, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_send import A, S, armed, world_and_books

DAY = "2026-11-27"


def _records(st):
    return sorted(p.name for p in (st["twin"] / DAY).glob("send*.json"))


def _gates(st):
    return {r["gate"] for r in run.latest_send_record(st["twin"] / DAY)["refusals"]}


def _failing_ibkr(d, w, times, *, attr="reachable", bad=False, good=True):
    """The first `times` connections meet a broken Gateway, the later ones a healthy one."""
    real, seen = d.ibkr, []

    def ibkr(mode):
        seen.append(mode)
        setattr(w, attr, bad if len(seen) <= times else good)
        return real(mode)
    d.ibkr = ibkr
    return seen


def test_a_startup_request_that_times_out_once_does_not_cost_the_slot(tmp_path):
    """2026-12-07. Fails on 9c2f176: the run ended at the first timeout with nothing sent."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    seen = _failing_ibkr(d, w, 2, attr="sync_error", bad="executions request timed out", good=None)
    assert run.send(d) == run.EXIT_SENT, out.getvalue()
    assert len(seen) == 3
    syms = [(s, o.action) for _c, s, o in w.placed]
    assert syms and len(syms) == len(set(syms)), "one set, once"
    assert (st["twin"] / DAY / "DONE").exists()


def test_a_gateway_that_stays_down_gives_way_to_the_next_slot_and_each_try_is_recorded(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    w.reachable = False
    assert run.send(d) == run.EXIT_REFUSED and w.placed == []
    assert F.et(2026, 11, 27, 12, 32, 30) < mk.now < F.et(2026, 11, 27, 12, 34)   # never past the 12:34 timer
    assert len(_records(st)) > 10 and _gates(st) == {"gateway"}
    mk.now = F.et(2026, 11, 27, 12, 40, 5)                                        # the last slot has its own room
    assert run.send(d) == run.EXIT_REFUSED
    assert F.et(2026, 11, 27, 12, 43) < mk.now < F.et(2026, 11, 27, 12, 45)       # and stops before it is too late
    assert _gates(st) == {"gateway"}                                              # verify reads the cause, not "clock"


def test_an_answer_is_final_a_halt_the_ledger_and_the_wrong_account_are_not_asked_again(tmp_path):
    for i, break_it in enumerate((lambda st, w: (st["twin"] / "HALT").write_text("stop"),
                                  lambda st, w: w.positions.update(ZZZ=5),
                                  lambda st, w: setattr(w, "accounts", ["DU0000002"]))):
        root = tmp_path / str(i)
        root.mkdir()
        st, w, mk, d, out = world_and_books(root)
        armed(st)
        break_it(st, w)
        seen = _failing_ibkr(d, w, 0)
        assert run.send(d) == run.EXIT_REFUSED and w.placed == []
        assert len(seen) == 1, out.getvalue()


def test_a_halt_beside_an_unanswered_rate_is_final(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    w.base, w.fx_bars = "CAD", []
    (st["twin"] / "HALT").write_text("stop")
    seen = _failing_ibkr(d, w, 0)
    run.send(d)
    assert len(seen) == 1 and {"halt", "buying_power"} <= _gates(st)


def test_an_order_that_got_no_answer_is_never_followed_by_another_attempt(tmp_path):
    """The one case where asking again would double the book."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)

    def lost(*_a):
        raise ConnectionError("the session dropped")
    w.before_place = lost
    seen = _failing_ibkr(d, w, 0)
    assert run.send(d) == run.EXIT_FAIL
    assert len(seen) == 1 and (st["twin"] / DAY / "STARTED").exists()


def test_a_dry_check_asks_once(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    w.reachable = False
    seen = _failing_ibkr(d, w, 99)
    run.send(d, dry=True)
    assert len(seen) == 1


def test_a_clock_that_does_not_answer_is_asked_again(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    real, n = mk.clock, []

    def clock():
        n.append(1)
        if len(n) <= 2:
            raise AlpacaHTTPError("GET /v2/clock: no answer", status=None)
        return real()
    mk.clock = clock
    assert run.send(d) == run.EXIT_SENT, out.getvalue()


def test_an_alpaca_outage_through_the_slot_leaves_a_record_naming_it(tmp_path):
    """Fails on 9c2f176: no record at all, so verify could only say that no send ran."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    real = mk.clock

    def clock():
        raise AlpacaHTTPError("GET /v2/clock: 503", status=503)
    mk.clock = clock
    assert run.send(d) == run.EXIT_FAIL and w.placed == []
    mk.clock = real
    mk.now = F.et(2026, 11, 27, 17, 45)
    assert verify.verify(d) == 1
    assert "/v2/clock: 503" in json.loads((st["twin"] / DAY / "verify.json").read_text())["reason"]


@pytest.mark.parametrize("when", [F.et(2026, 11, 26, 12, 30, 5), F.et(2026, 11, 27, 9, 0), F.et(2026, 11, 27, 15, 30, 5)])
def test_an_unread_clock_outside_a_slot_writes_no_send_record(tmp_path, when):
    st, w, mk, d, out = world_and_books(tmp_path)
    mk.now = when

    def clock():
        raise AlpacaHTTPError("no answer", status=None)
    mk.clock = clock
    assert run.send(d) == run.EXIT_FAIL
    assert not list(st["twin"].glob("2026-*/send*.json"))


def test_no_plan_from_any_book_is_a_refusal_and_the_backup_sends_the_plans_that_came(tmp_path):
    """Fails on 9c2f176: the first run wrote DONE, the backup idled, verify said PASS."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    saved = {b: (st[b] / DAY / "plan.json").read_text() for b in ("cef", "c4", "events")}
    for b in saved:
        (st[b] / DAY / "plan.json").unlink()
    assert run.send(d) == run.EXIT_REFUSED and _gates(st) == {"no_plans"}
    assert not (st["twin"] / DAY / "DONE").exists()
    for b, text in saved.items():
        (st[b] / DAY / "plan.json").write_text(text)
    mk.now = F.et(2026, 11, 27, 12, 34, 5)
    assert run.send(d) == run.EXIT_SENT and w.placed


def test_no_plan_all_day_is_a_failed_day(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    for b in ("cef", "c4", "events"):
        (st[b] / DAY / "plan.json").unlink()
    run.send(d)
    mk.now = F.et(2026, 11, 27, 17, 45)
    assert verify.verify(d) == 1
    assert "no_plans" in json.loads((st["twin"] / DAY / "verify.json").read_text())["reason"]


def _nothing_to_change(st):
    for b in ("cef", "c4"):
        F.write_core_plan(st[b], b, S, A, {}, {}, {})
    F.write_events_plan(st["events"], S, A, {"specdiv_wait": {}}, {}, {})


def test_plans_with_nothing_to_change_are_nothing_to_send(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    _nothing_to_change(st)
    assert run.send(d) == run.EXIT_NOTHING, out.getvalue()


def test_an_empty_list_with_a_book_held_is_refused_and_its_late_plan_still_goes(tmp_path):
    """Release check, 2026-12-24: with the other books quiet, the held book's day was DONE and PASS."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    late = (st["c4"] / DAY / "plan.json").read_text()
    _nothing_to_change(st)
    (st["c4"] / DAY / "plan.json").unlink()
    assert run.send(d) == run.EXIT_REFUSED and _gates(st) == {"no_plans"}
    assert "c4: no plan" in run.latest_send_record(st["twin"] / DAY)["refusals"][0]["detail"]
    assert not (st["twin"] / DAY / "DONE").exists()
    (st["c4"] / DAY / "plan.json").write_text(late)
    mk.now = F.et(2026, 11, 27, 12, 34, 5)
    assert run.send(d) == run.EXIT_SENT, out.getvalue()


@pytest.mark.parametrize("stop", ["dry_run", "halt"])
def test_a_day_not_sent_by_choice_stays_a_choice_when_a_plan_is_missing(tmp_path, stop):
    """Review of 009aa87f: `no_plans` beside DRY_RUN=1 exited REFUSED, and verify called the day failed."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    _nothing_to_change(st)
    (st["c4"] / DAY / "plan.json").unlink()
    if stop == "halt":
        (st["twin"] / "HALT").write_text("stop")
    else:
        d.env["DRY_RUN"] = "1"
    run.send(d)
    assert _gates(st) == {stop} and w.placed == [], out.getvalue()


def test_a_unit_not_read_at_the_last_look_is_asked_again(tmp_path, monkeypatch):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    answers = [None, ("send_unit", "the send unit could not be read", True)]
    monkeypatch.setattr(run, "own_unit_refusal", lambda deps: answers.pop(0) if answers else None)
    assert run.send(d) == run.EXIT_SENT, out.getvalue()
    syms = [(s, o.action) for _c, s, o in w.placed]
    assert syms and len(syms) == len(set(syms)), "one set, once"


@pytest.mark.parametrize("bad", [{"notes": ["x"]}, {"notes": {"ZZZ": None}}, {"notes": {"ZZZ": [5]}}, {"closes": {"ZZZ": 10 ** 400}}])
@pytest.mark.parametrize("book", ["c4", "events"])
def test_a_plan_with_unreadable_notes_or_closes_holds_that_book_alone(tmp_path, book, bad):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    p = st[book] / DAY / "plan.json"
    plan = {**json.loads(p.read_text()), **bad}
    if "record_sha" in plan:
        from quantt.sleeves import run as srun
        plan["record_sha"] = srun._record_sha(plan)
    p.write_text(json.dumps(plan))
    assert run.send(d) == run.EXIT_SENT, out.getvalue()
    got = run.latest_send_record(st["twin"] / DAY)["books"]
    assert {n for n, b in got.items() if b["status"] == "hold"} == {book}


def test_a_book_a_person_disarmed_does_not_refuse_a_quiet_day(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    _nothing_to_change(st)
    (st["c4"] / DAY / "plan.json").unlink()
    (st["c4"] / "AUTO_ARMED").unlink()
    assert run.send(d) == run.EXIT_NOTHING, out.getvalue()


def _unit(d, value):
    real = d.unit_env
    d.unit_env = lambda u: value() if u == run.OWN_SEND_UNIT else real(u)


def test_dry_run_set_in_the_unit_while_a_run_waits_stops_it(tmp_path):
    """Order-path rule 4: DRY_RUN=1 always wins. The process still holds the DRY_RUN=0 it started with."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    loaded, real = {"env": "DRY_RUN=0"}, d.sleep
    _unit(d, lambda: loaded["env"])

    def sleep(s):
        loaded["env"] = "DRY_RUN=1"
        real(s)
    d.sleep = sleep
    _failing_ibkr(d, w, 1)
    assert run.send(d) == run.EXIT_DRY and w.placed == [], out.getvalue()
    assert not (st["twin"] / DAY / "STARTED").exists()


def test_dry_run_set_between_the_gates_and_started_stops_the_set(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    seen = []
    _unit(d, lambda: seen.append(1) or ("DRY_RUN=0" if len(seen) == 1 else "DRY_RUN=1"))
    assert run.send(d) == run.EXIT_DRY and w.placed == [] and len(seen) == 2
    assert not (st["twin"] / DAY / "STARTED").exists()


@pytest.mark.parametrize("env", ["", "DRY_RUN=1", "DRY_RUN=0 DRY_RUN=1", "DRY_RUN=00"])
def test_only_exactly_dry_run_0_in_the_loaded_unit_transmits(tmp_path, env):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    _unit(d, lambda: env)
    assert run.send(d) == run.EXIT_DRY and w.placed == []


def test_a_send_unit_that_cannot_be_read_refuses_and_is_asked_again(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    seen = []

    def once():
        seen.append(1)
        if len(seen) == 1:
            raise RuntimeError("systemctl show exited 1")
        return "DRY_RUN=0"
    _unit(d, once)
    assert run.send(d) == run.EXIT_SENT and "own_unit" in out.getvalue(), out.getvalue()


def test_a_failed_read_after_a_dry_run_does_not_turn_the_day_into_a_failure(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    d.env["DRY_RUN"] = "1"
    assert run.send(d) == run.EXIT_DRY
    mk.now = F.et(2026, 11, 27, 12, 34, 5)
    _flaky(mk, "clock", 1)
    run.send(d)
    mk.now = F.et(2026, 11, 27, 17, 45)
    assert verify.verify(d) == 0
    assert "by choice" in json.loads((st["twin"] / DAY / "verify.json").read_text())["reason"]


@pytest.mark.parametrize("closes,extra", [({"IWM": 229.0, "PDI": 0.0}, {}), ({"IWM": 229.0}, {"break_sum": "IWM"})])
def test_a_bad_events_plan_holds_the_events_book_alone(tmp_path, closes, extra):
    """Fails on 9c2f176: the core and C4 were refused with it."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    F.write_events_plan(st["events"], S, A, {"specdiv_wait": {"IWM": -10}}, {}, closes, **extra)
    assert run.send(d) == run.EXIT_SENT, out.getvalue()
    assert {s for _c, s, _o in w.placed} == {"PDI", "NAD", "MHD"}


def test_reductions_need_no_exchange_rate_and_openings_still_do(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    s = {"buying_power": 1.0, "base_currency": "CAD", "usd_per_base": None, "fx": {"why": "no bar"}}
    from types import SimpleNamespace as N
    sell = N(symbol="PDI", side="sell", qty=10, est_price=20.0, opens_short=False, leg=1, signed_qty=-10)
    assert run.bp_check([sell], {"PDI": 10}, s, 0.97)[1] is None
    buy = N(symbol="PDI", side="buy", qty=10, est_price=20.0, opens_short=False, leg=1, signed_qty=10)
    assert "no usable USD exchange rate" in run.bp_check([buy], {}, s, 0.97)[1]


def test_the_newest_record_is_by_number_not_by_spelling(tmp_path):
    for n in ("send_1230.json", "send_1230_9.json", "send_1230_10.json"):
        (tmp_path / n).write_text(json.dumps({"name": n}))
    assert run.latest_send_record(tmp_path)["name"] == "send_1230_10.json"


def _flaky(mk, name, times):
    real, n = getattr(mk, name), []

    def read(*a):
        n.append(1)
        if len(n) <= times:
            raise AlpacaHTTPError(f"GET {name}: 503", status=503)
        return real(*a)
    setattr(mk, name, read)


@pytest.mark.parametrize("read", ["clock", "calendar"])
def test_a_failed_read_after_a_finished_day_does_not_turn_it_into_a_failed_one(tmp_path, read):
    """Independent review, 2026-12-24: 12:30 had nothing to send, one 503 at 12:34, and verify said FAILED."""
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    _nothing_to_change(st)
    assert run.send(d) == run.EXIT_NOTHING
    mk.now = F.et(2026, 11, 27, 12, 34, 5)
    _flaky(mk, read, 1)
    run.send(d)
    mk.now = F.et(2026, 11, 27, 17, 45)
    assert verify.verify(d) == 0, out.getvalue()


def test_a_calendar_that_does_not_answer_is_asked_again_but_only_in_a_slot(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    _flaky(mk, "calendar", 2)
    assert run.send(d) == run.EXIT_SENT, out.getvalue()
    (tmp_path / "b").mkdir()
    st, w, mk, d, out = world_and_books(tmp_path / "b")
    armed(st)
    mk.now = before = F.et(2026, 11, 27, 9, 0)          # hours before the slot: no waiting for it
    _flaky(mk, "calendar", 1)
    assert run.send(d) == run.EXIT_FAIL and mk.now == before


def test_a_run_whose_clock_reads_a_second_early_still_asks_again(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path, now=F.et(2026, 11, 27, 12, 39, 59))
    armed(st)
    _failing_ibkr(d, w, 1)
    assert run.send(d) == run.EXIT_SENT, out.getvalue()


def test_verify_names_a_held_book_and_why(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path)
    armed(st)
    F.write_events_plan(st["events"], S, A, {"specdiv_wait": {"IWM": -10}}, {}, {"IWM": 229.0}, break_sum="IWM")
    assert run.send(d) == run.EXIT_SENT
    from quantt.twin.tests.test_send import PRINTS
    w.fill_all_at(dict(PRINTS), F.et(2026, 11, 27, 13, 0, 1))
    mk.now = F.et(2026, 11, 27, 17, 45)
    verify.verify(d)
    reason = json.loads((st["twin"] / DAY / "verify.json").read_text())["reason"]
    assert reason.startswith("HELD events") and "IWM" in reason[:200]          # what the health board shows
