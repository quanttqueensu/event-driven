"""The probe compares every position with the ledger as the next send will (quantt/twin/run.py
`compare_with_ledger`, 2026-12-24): a name off by WHOLE shares passed the 09:00 probe and then refused every
book at the send. It must name each such name, raise nothing false while the ledger is not current, and stop
no send. On fakes."""
import io
import json

import pytest

from quantt.sleeves import ledger
from quantt.twin import residues, run, status, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_residues import entry, extra, held_name, switch_off, write_extra
from quantt.twin.tests.test_verify import FILLS

DAY, MON = "2026-11-27", F.et(2026, 11, 30, 9, 0)


def probe(d):
    d.out = io.StringIO()
    return run.probe(d), d.out.getvalue().splitlines()


def left(st):
    return status.read(st["twin"])[run.COMPARED]


def names(lines):
    return [x.split(": ")[0].removeprefix("PROBE OFF THE LEDGER ") for x in lines if x.startswith("PROBE OFF THE LEDGER ")]


def day_is_over(w, mk, d, change=None):
    w.fill_all_at({**FILLS, "TYX": 30.0}, F.et(2026, 11, 27, 12, 59, 50))
    w.positions.update(change or {})
    mk.now, d.out = F.et(2026, 11, 27, 17, 45, 5), io.StringIO()


@pytest.mark.parametrize("change", [{"TYX": 8}, {"TYX": 0}, {"ZZX": 5}, {"TYX": 5, "ZZX": -3, "AAX": 1}])
def test_a_name_off_by_whole_shares_fails_the_probe_with_the_sends_own_verdict(tmp_path, _no_residues, change):
    st, w, mk, d, out = held_name(tmp_path, 6)
    w.positions.update(change)
    rc, said = probe(d)
    assert rc == 1 and names(said) == sorted(change)
    for s, q in change.items():
        was = 6 if s == "TYX" else 0
        line = next(x for x in said if x.startswith(f"PROBE OFF THE LEDGER {s}:"))
        assert f"the ledger {was:+d}" in line and float(line.split("difference ")[1]) == q - was
    assert said[-1].startswith(f"PROBE FAIL: {len(change)} name(s) are not at the ledger's count")
    assert left(st)["names"] == sorted(change) and left(st)["why"] is None
    assert status.read(st["twin"])["gateway"]["logged_in"]                  # the reading itself was good, and is kept
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    why = next(r["detail"] for r in run.latest_send_record(st["twin"] / DAY)["refusals"] if r["gate"] == "ledger")
    assert all(f"{s}: " in why for s in change) and why.count(": +") + why.count(": -") >= len(change)


def test_an_account_at_the_ledgers_count_passes_and_says_nothing_new(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path, 6)
    rc, said = probe(d)
    assert rc == 0 and [x for x in said if not x.startswith(("PROBE gateway logged in", "PROBE ExchangeRate"))] == []
    assert left(st) == {"names": [], "names_n": 0, "recorded": [], "why": None, "tonight": False, "at": left(st)["at"]}


def test_the_verdict_is_the_sends_function_and_nothing_else(tmp_path, _no_residues, monkeypatch):
    st, w, mk, d, out = held_name(tmp_path, 6)
    seen = []
    monkeypatch.setattr(ledger, "check_against_broker", lambda led, pos: seen.append((ledger.totals(led), dict(pos))))
    assert probe(d)[0] == 0
    assert run.send(d) == 0 and len(seen) == 2 and seen[0] == seen[1]       # the send compares the same two things


def test_recorded_extras_and_residues_are_no_difference_until_they_change(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path, 7.3443)
    w.positions["ESCX"] = -7
    write_extra(_no_residues, {"TYX": extra("1.3443")}, {"ESCX": entry(-7)})
    assert probe(d)[0] == 0 and left(st)["names"] == []
    w.positions["ESCX"] = -5                                                # the send refuses on it: so must the probe
    rc, said = probe(d)
    assert rc == 1 and names(said) == ["ESCX"] and left(st)["names"] == ["ESCX"]
    assert "IBKR -5.0, recorded -7, the ledger +0, difference +2.0" in "\n".join(said)
    assert run.send(d) == run.EXIT_REFUSED and not w.placed


def test_a_quarantined_name_is_not_a_difference_and_every_other_name_still_is(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path, 9)
    (st["twin"] / "quarantine.json").write_text(json.dumps({"symbols": {"TYX": {"since": "2026-11-25", "parties": []}}}))
    assert probe(d)[0] == 0 and left(st)["names"] == []
    w.positions["ZZX"] = 4
    rc, said = probe(d)
    assert rc == 1 and names(said) == ["ZZX"]
    # On two rows the probe refuses, as it always did; the comparison leaves the name out, as the send does.
    del w.positions["ZZX"]
    make = d.ibkr

    def twice(mode):
        client = make(mode)
        ask = client.raw_positions
        client.raw_positions = lambda: [x for r in ask() for x in ([r, dict(r, position=3)] if r["symbol"] == "TYX" else [r])]
        return client
    d.ibkr = twice
    rc, said = probe(d)
    assert rc == 1 and "PROBE FAIL: UnexpectedReply: two position rows for TYX" in said
    assert names(said) == [] and left(st)["names"] == [] and left(st)["why"] is None
    w.positions["ZZX"] = 4                                                  # whole shares in another name: still named
    rc, said = probe(d)
    assert rc == 1 and names(said) == ["ZZX"] and left(st)["names"] == ["ZZX"]


def test_a_session_nobody_booked_is_cannot_compare_and_no_name_is_listed(tmp_path, _no_residues):
    """The verify of Friday's set never ran: on Monday every traded name is away from the ledger."""
    st, w, mk, d, out = held_name(tmp_path, 6)
    assert run.send(d) == 0 and w.placed
    day_is_over(w, mk, d)
    mk.now = MON
    rc, said = probe(d)
    assert rc == 0 and names(said) == [] and not any("PROBE FAIL" in x for x in said)
    assert f"PROBE CANNOT COMPARE with the ledger: the session(s) of {DAY} sent orders and the verify has not booked them" in said
    assert left(st)["names"] == [] and DAY in left(st)["why"] and left(st)["tonight"] is False


@pytest.mark.parametrize("filled", [False, True])
def test_from_the_send_to_the_verify_nothing_is_a_difference(tmp_path, _no_residues, filled):
    """12:30 to 17:45 on this half day: the 15:15 probe runs in it. Then a fill after the booking IS one."""
    st, w, mk, d, out = held_name(tmp_path, 6)
    assert run.send(d) == 0 and w.placed
    if filled:
        day_is_over(w, mk, d)
        mk.now = F.et(2026, 11, 27, 15, 15)
    rc, said = probe(d)
    assert rc == 0 and names(said) == [] and left(st)["tonight"] is True
    assert "today's orders went" in left(st)["why"]
    if filled:
        day_is_over(w, mk, d)
        assert verify.verify(d) == 0, d.out.getvalue()
        assert probe(d)[0] == 0 and left(st) == {**left(st), "names": [], "why": None}       # today's executions are booked
        w.positions["PDI"] += 7                                             # a late fill: the ledger is wrong, and it says so
        w.executions, mk.now = [], MON
        rc, said = probe(d)
        assert rc == 1 and names(said) == ["PDI"]


def test_orders_working_or_executions_nobody_booked_are_cannot_compare(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path, 6)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    ask = lambda **kw: run.not_current(st["twin"], F.et(2026, 11, 27, 9, 0).date(), {**led, "session": "2026-11-25"},
                                       **{"working": 0, "executions": 0, **kw})
    assert ask() == (None, False)
    assert ask(working=3) == ("3 order(s) are working at IBKR", False)
    assert ask(executions=2)[0] == "IBKR has 2 execution(s) today, and the ledger is booked to 2026-11-25"
    assert run.not_current(st["twin"], F.et(2026, 11, 27, 18, 0).date(), {**led, "session": DAY}, 0, 9) == (None, False)


@pytest.mark.parametrize("name, text", [("ledger.json", "{cut"), ("ledger.json", "[]"), ("EPOCH.json", None),
                                        ("quarantine.json", "[]"), ("quarantine.json", "{cut")])
def test_a_ledger_nobody_can_read_is_cannot_compare_and_not_a_crash(tmp_path, _no_residues, name, text):
    st, w, mk, d, out = held_name(tmp_path, 6)
    w.positions["ZZX"] = 4
    p = st["twin"] / name
    p.unlink() if text is None else p.write_text(text)
    rc, said = probe(d)
    assert rc == 0 and names(said) == [] and left(st)["why"]
    assert any(x.startswith("PROBE CANNOT COMPARE with the ledger: ") for x in said)


def test_a_fraction_that_refuses_the_read_still_lists_every_name_and_only_once(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path, 7.3443)
    switch_off(d)
    w.positions["ZZX"] = 4
    rc, said = probe(d)
    assert rc == 1 and names(said) == ["TYX", "ZZX"] == left(st)["names"]
    assert sum(x.startswith("PROBE FAIL") for x in said) == 1
    # The same after the send: only the fraction, because every whole count is meant to differ then.
    w.positions["TYX"] = 6
    d.out = io.StringIO()
    del w.positions["ZZX"]
    assert run.send(d) == 0
    day_is_over(w, mk, d, {"TYX": 5.3443})
    rc, said = probe(d)
    assert rc == 1 and names(said) == ["TYX"] and "the ledger" not in next(x for x in said if "LEDGER TYX" in x).split(":", 1)[1]
    assert any("PROBE CANNOT COMPARE with the ledger: today's orders went" in x for x in said)


def test_what_a_probe_leaves_stops_no_send(tmp_path, _no_residues):
    """The send reads neither the probe's exit code nor its record: with the difference gone it sends, whatever
    the last probe said, and with a record nobody could have written."""
    st, w, mk, d, out = held_name(tmp_path, 8)
    assert probe(d)[0] == 1 and left(st)["names"] == ["TYX"]
    w.positions["TYX"] = 6
    status.update(st["twin"], run.COMPARED, {"names": ["TYX", "PDI"], "why": 7}, "never")
    d.out = io.StringIO()
    assert run.send(d) == 0 and w.placed, d.out.getvalue()


def test_a_fault_in_the_comparison_leaves_the_reading_and_the_gateway_free(tmp_path, _no_residues, monkeypatch):
    st, w, mk, d, out = held_name(tmp_path, 6)

    clients, make = [], d.ibkr
    d.ibkr = lambda mode: clients.append(make(mode)) or clients[-1]

    def broken(*a, **kw):
        assert clients[-1].ib is None                                       # the Gateway is free before it starts
        raise RuntimeError("a fault in the comparison")
    monkeypatch.setattr(run, "compare_with_ledger", broken)
    with pytest.raises(RuntimeError):                                       # a traceback, and the unit is failed
        run.probe(d)
    assert len(list((st["twin"] / "probe").glob("*.json"))) == 1
    assert status.read(st["twin"])["gateway"]["logged_in"]
    monkeypatch.undo()
    d.out = io.StringIO()
    assert run.send(d) == 0 and w.placed
