"""The look before the send agrees with the real sender: what it calls READY is sent, and each fault of
December 2026 is named before the slot rather than after it."""
from __future__ import annotations

import datetime as dt
import io
import json

import pytest

from quantt.twin import hold_one, run, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests import test_hold_one as H
from quantt.twin.tests.conftest import _no_residues, _nothing_announced  # noqa: F401  (autouse: no real residues)
from quantt.twin.tests.test_book_holds import DAY, setup
from quantt.twin.tests.test_send import A, S
from quantt.sleeves import ledger
from scripts.ops import will_it_send as W

BEFORE = F.et(2026, 11, 27, 12, 23)
NEXT = "Fri 2026-11-27 12:30:00 EST"          # a 13:00 close: the slots are 12:30, 12:34 and 12:40


def log(state, day, n, gap_s):
    d = state / day
    d.mkdir()
    t0 = dt.datetime(2026, 11, 25, 20, 30, tzinfo=dt.timezone.utc)
    (d / "orders.jsonl").write_text("".join(json.dumps(
        {"event": "intent", "order_ref": f"r{i}", "close_et": "2026-11-25T16:00:00-05:00", "at": (t0 + dt.timedelta(seconds=i * gap_s)).isoformat()}) + "\n" for i in range(n)))


def stamp(st, when=BEFORE, **sections):
    at = when.astimezone(dt.timezone.utc).isoformat()
    base = {"gateway": {"logged_in": True, "why": "probe connected", "at": at},
            run.COMPARED: {"names": [], "names_n": 0, "recorded": [], "why": None, "at": at}}
    (st["twin"] / "status.json").write_text(json.dumps({"version": 1, **base, **sections}))


@pytest.fixture
def day(tmp_path):
    st, w, mk, d, out = setup(tmp_path)
    F.write_events_plan(st["events"], S, A, {"units_test": {"GGT": 10}}, {}, {"GGT": 5.0})
    log(st["twin"], "2026-11-25", 20, 3.3)
    stamp(st)
    env = {**F.env_for(st, DRY_RUN="0"), "QUANTT_STATE_DIR": str(st["twin"]), "QUANTT_IBKR_PORT": "4002"}
    return st, d, env


def ask(day, now=BEFORE, port=True, timer="active", nxt=NEXT):
    st, d, env = day
    found = W.look(env, now, unit_env=d.unit_env, own_clone=st["own_clone"], port_open=lambda p: port and p == 4002,
                   timer={"ActiveState": timer, "NextElapseUSecRealtime": nxt})
    out = io.StringIO()
    return W.report(found, now, out), out.getvalue()


def test_what_it_calls_ready_the_real_sender_sends(day):
    st, d, env = day
    files = {p: p.read_bytes() for p in st["twin"].parent.rglob("*") if p.is_file()}
    code, text = ask(day)
    assert code == 0 and text.startswith("READY"), text
    assert files == {p: p.read_bytes() for p in st["twin"].parent.rglob("*") if p.is_file()}      # it wrote nothing
    assert run.send(d) == 0
    sent = json.loads((st["twin"] / DAY / "send.json").read_text())
    assert f"at most {len(sent['orders'])} order(s)" in text
    code, text = ask(day)
    assert code == 0 and text.startswith("NO SEND IS DUE") and "already finished" in text


def test_decembers_hung_gateway_is_named_before_the_slot(day):
    code, text = ask(day, port=False)
    assert code == 1 and text.startswith("WILL SEND NOTHING") and "nothing listens on its port" in text


@pytest.mark.parametrize("break_it,word", [
    (lambda st, env: (st["twin"] / "HALT").write_text("x"), "HALT exists"),
    (lambda st, env: (st["books_clone"] / "ops" / "HALT.md").write_text("# HALT\n## 2026-11-27  test\n"), "HALT.md"),
    (lambda st, env: env.update(DRY_RUN="1"), "DRY_RUN=1"),
    (lambda st, env: env.pop("DRY_RUN"), "DRY_RUN=None"),
    (lambda st, env: env.update(QUANTT_TWIN_STAGING="1"), "rehearsal"),
    (lambda st, env: (st["twin"] / "AUTO_ARMED").unlink(), "nothing is approved"),
    (lambda st, env: (st["twin"] / "2026-11-25" / "STARTED").write_text("{}"), "never booked"),
], ids=["halt", "halt_file", "dry", "dry_unset", "staging", "unapproved", "unbooked"])
def test_whatever_stops_the_real_sender_reads_as_nothing_sent(day, break_it, word):
    st, d, env = day
    break_it(st, env)
    code, text = ask(day)
    assert code == 1 and word in text, text
    d.env = env
    run.send(d)
    assert not (st["twin"] / DAY / "STARTED").exists()


def test_a_wrong_holding_and_a_stopped_timer_and_a_failed_login_stop_it(day):
    st, _d, _env = day
    assert ask(day, timer="inactive")[0] == 1
    at = BEFORE.astimezone(dt.timezone.utc).isoformat()
    stamp(st, **{run.COMPARED: {"names": ["TY"], "names_n": 1, "why": None, "at": at}})
    assert ask(day)[0] == 1 and "TY" in ask(day)[1]
    stamp(st, gateway={"logged_in": False, "why": "unresponsive", "at": at})
    assert ask(day)[0] == 1


def test_an_old_reading_is_never_ready(day):
    st, _d, _env = day
    # Yesterday's, and this morning's when the noon probe should have spoken: a busy Gateway leaves no word.
    for when in (F.et(2026, 11, 25, 15, 15), F.et(2026, 11, 27, 9, 0, 20)):
        stamp(st, when=when)
        code, text = ask(day)
        assert code == 3 and text.startswith("CANNOT TELL") and text.count("UNKNOWN") == 2, text
    stamp(st, when=F.et(2026, 11, 27, 12, 0, 20))
    assert ask(day)[0] == 0


def test_a_book_that_will_not_trade_is_named_and_events_may_still_decide(day):
    st, _d, _env = day
    (st["events"] / DAY / "plan.json").unlink()
    assert ask(day, now=F.et(2026, 11, 27, 11, 56))[0] == 3                 # 12:20 has not come: not yet
    code, text = ask(day)
    assert code == 2 and "events will not trade: no plan.json" in text
    (st["cef"] / "AUTO_ARMED").unlink()
    assert "cef will not trade" in ask(day)[1]
    (st["c4"] / DAY / "plan.json").unlink()
    code, text = ask(day)
    assert code == 1 and "no book has a plan it can send" in text


def test_an_order_still_waiting_for_an_auction_stops_it_as_it_stops_the_sender(day):
    st, d, _env = day
    p = st["twin"] / "2026-11-25" / "orders.jsonl"
    p.write_text(p.read_text().replace("2026-11-25T16:00", "2026-11-27T13:00"))
    code, text = ask(day)
    assert code == 1 and "no second set goes" in text
    run.send(d)
    assert not (st["twin"] / DAY / "STARTED").exists()


def test_a_batch_too_long_for_its_slot_is_said_before_it_is_cut(day):
    st, _d, _env = day
    # 16.5 minutes less the start-up is 950 s from the first slot; at 400 s an order two fit, and there are four.
    log(st["twin"], "2026-11-24", 20, 400)
    code, text = ask(day)
    assert code == 2 and "would be cut off" in text and "400.0 s each" in text


def test_no_pace_on_record_is_not_a_guess(day):
    st, _d, _env = day
    (st["twin"] / "2026-11-25" / "orders.jsonl").unlink()
    code, text = ask(day)
    assert code == 3 and "no earlier send's log gives a pace" in text


def test_it_reads_the_kernels_own_list_and_never_guesses(tmp_path):
    t = tmp_path / "tcp"
    t.write_text("  sl  local_address rem_address   st\n   0: 0100007F:0FA2 00000000:0000 0A x\n   1: 0100007F:0FA3 00000000:0000 01 x\n")
    assert W.listening(4002, (str(t),)) and not W.listening(4003, (str(t),))
    with pytest.raises(OSError):
        W.listening(4002, (str(tmp_path / "none"),))


def test_a_look_that_fails_is_not_ready(monkeypatch, tmp_path):
    monkeypatch.setattr(W, "CLONE", tmp_path)
    monkeypatch.setattr(W, "loaded", lambda *a: (_ for _ in ()).throw(RuntimeError("systemctl show exited 1")))
    out = io.StringIO()
    assert W.main([], out) == 3 and out.getvalue().startswith("CANNOT TELL")


def test_a_rehearsal_says_it_is_one(monkeypatch, tmp_path):
    monkeypatch.setattr(W, "CLONE", tmp_path / "none")
    out = io.StringIO()
    assert W.main(["--at", "2026-11-27T12:23"], out) == 3
    assert out.getvalue().startswith("REHEARSAL") and "2026-11-27 12:23 New York" in out.getvalue()


def test_another_lists_approval_is_never_ready_though_every_list_is_armed(day):
    st, d, _env = day
    (st["twin"] / DAY).mkdir()
    (st["twin"] / DAY / "APPROVED").write_text(json.dumps({"session_date": DAY, "plan_sha": "0" * 64}))
    assert ask(day)[0] == 3
    run.send(d)
    assert not (st["twin"] / DAY / "STARTED").exists()


@pytest.mark.parametrize("key", ["open_orders", "executions_today"])
def test_what_the_probe_saw_on_the_account_stops_it(day, key):
    st, _d, _env = day
    stamp(st, gateway={"logged_in": True, "why": "probe connected", key: 2, "at": BEFORE.astimezone(dt.timezone.utc).isoformat()})
    code, text = ask(day)
    assert code == 1 and "the send refuses on any" in text


@pytest.mark.parametrize("nxt,code", [("Mon 2026-11-30 12:30:00 EST", 1), ("Fri 2026-11-27 12:34:00 EST", 1), ("", 3), ("n/a", 3)])
def test_a_timer_that_misses_the_next_slot_is_not_ready(day, nxt, code):
    assert ask(day, nxt=nxt)[0] == code


def test_after_the_last_slot_with_nothing_started_it_says_so(day):
    code, text = ask(day, now=F.et(2026, 11, 27, 12, 41), nxt="Mon 2026-11-30 12:30:00 EST")
    assert code == 1 and "every slot has passed" in text


def test_nothing_to_send_and_no_session_are_not_called_ready(day):
    st, _d, _env = day
    F.write_core_plan(st["cef"], "cef", S, A, {"PDI": 80}, {"PDI": 80}, {"PDI": 19.9})
    F.write_core_plan(st["c4"], "c4", S, A, {}, {}, {})
    F.write_events_plan(st["events"], S, A, {}, {}, {})
    code, text = ask(day)
    assert code == 3 and text.startswith("NOTHING TO SEND"), text
    code, text = ask(day, now=F.et(2026, 11, 26, 14, 30))                    # Thanksgiving
    assert code == 0 and text.startswith("NO SEND IS DUE")


def test_with_too_little_memory_it_does_not_look(monkeypatch, tmp_path):
    m = tmp_path / "meminfo"
    m.write_text("MemTotal: 944000 kB\nMemAvailable: 150000 kB\n")
    assert W.memory_free(str(m)) == 150000
    monkeypatch.setattr(W, "CLONE", tmp_path)
    monkeypatch.setattr(W, "loaded", lambda *a: {})
    monkeypatch.setattr(W, "memory_free", lambda: 150000)
    monkeypatch.setattr(W, "look", lambda *a, **k: pytest.fail("it looked"))
    out = io.StringIO()
    assert W.main([], out) == 3 and "MB free" in out.getvalue()


def held(day, books_held, when=BEFORE, probe=True):
    st, d, env = day
    if probe:
        (st["twin"] / "probe").mkdir()
        entry = {"ibkr": "10.5", "ledger": 10, "quarantined": False}
        (st["twin"] / "probe" / "p.json").write_text(json.dumps(
            {"at": when.astimezone(dt.timezone.utc).isoformat(), "hold_one_name": {"GGT": entry}}))
    stamp(st, hold_one_name={"switch": "on", "by": "x", "session_date": DAY, "at": when.astimezone(dt.timezone.utc).isoformat(),
                             "symbols": {"GGT": {"since": DAY, "mark": "UNEXPLAINED", "books_held": books_held}}})


def test_a_name_held_apart_is_named_with_the_book_it_stops(day):
    """2026-12-28: it said that the positions matched and counted 184 orders, with two books held for one name."""
    n = int(ask(day)[1].split("at most ")[1].split()[0])
    held(day, ["events"])
    code, text = ask(day)
    assert code == 2 and "GGT is held apart (UNEXPLAINED)" in text, text
    assert "events will not trade: the last send or dry run held it for GGT" in text
    assert int(text.split("at most ")[1].split()[0]) < n


def test_a_probe_judges_no_book_so_every_book_with_the_name_is_named(day):
    held(day, None)
    code, text = ask(day)
    assert code == 2 and "It may hold every book that has it" in text, text


def test_a_name_held_apart_that_nothing_has_read_since_is_not_known(day):
    held(day, [], when=F.et(2026, 11, 26, 9, 0))
    assert "nothing has read it since" in ask(day)[1]


def test_no_name_held_apart_leaves_it_ready(day):
    stamp(day[0], hold_one_name={"switch": "on", "by": "probe", "session_date": DAY, "at": BEFORE.astimezone(dt.timezone.utc).isoformat(), "symbols": {}})
    assert ask(day)[0] == 0


def after_the_probe(st, d, now):
    """The look on what the real probe left, for Monday 30 November's 15:30 slot."""
    env = {**F.env_for(st, DRY_RUN="0"), "QUANTT_STATE_DIR": str(st["twin"]), "QUANTT_IBKR_PORT": "4002"}
    found = W.look(env, now, unit_env=d.unit_env, own_clone=st["own_clone"], port_open=lambda p: True,
                   timer={"ActiveState": "active", "NextElapseUSecRealtime": "Mon 2026-11-30 15:30:00 EST"})
    out = io.StringIO()
    return W.report(found, now, out), out.getvalue()


def test_a_held_name_whose_last_order_is_unaccounted_stops_every_book(tmp_path):
    """Review of 2026-12-28: it said PART here with an order count, and the real send refused every book."""
    st, w, mk, d, _ = H.account(tmp_path)
    H.announce("TY", 2.3050, 29.15, pay="2026-11-30")
    H.past(st, "2026-11-20", TY=17)
    assert run.send(d) == 0
    H.close(w, mk, d)
    assert verify.verify(d) == 0
    w.positions["TY"], w.executions = 4.3443, []
    n = H.monday(st, mk, d, w)
    mk.now = F.et(2026, 11, 30, 15, 16, 30)
    run.probe(d)
    code, text = after_the_probe(st, d, mk.now)
    assert code == 1 and "refuse every book: its last order in TY" in text and "4.3443" not in text, text
    mk.now = F.et(2026, 11, 30, 15, 30, 5)
    assert run.send(d) == run.EXIT_REFUSED and len(w.placed) == n


def test_a_name_sold_out_last_session_still_names_its_book(day, monkeypatch):
    """Review of 2026-12-28: it said "none", and the real send held C4, which had traded the name last."""
    held(day, None)
    monkeypatch.setattr(ledger, "shares_of", lambda led: {})
    monkeypatch.setattr(hold_one, "last_orders", lambda state, day_, names: {s: {"books": {"c4": 1}} for s in names})
    assert "It may hold every book that has it: c4." in ask(day)[1]


def test_without_the_probes_own_file_it_does_not_know_whether_every_book_stops(day):
    held(day, ["events"], probe=False)
    assert "whether they stop every book is not known" in ask(day)[1]
