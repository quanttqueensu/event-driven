"""The switch to IBKR (contract B9; quantt/session/switch.py) for the events book: PLAN sizes each
sleeve from its own `events/<slug>` row of the twin's ledger, SEND and VERIFY stand down.

HOW EACH FAILS ON THE OLD CODE (727b5c7): config.load refuses the `broker` key as unknown, so no
switched book can be loaded at all; and with the key stripped, PLAN reads the Alpaca account and
the events runner's own ledger.json, SEND transmits, and VERIFY books the Alpaca fills.
Hermetic: test_run's fake client and world, tmp_path, netguard. Every number is a fixture.
"""
import json

import pytest

from quantt.session import run as core
from quantt.session import switch as sw
from quantt.sleeves import config
from quantt.sleeves import run as sr
from quantt.sleeves.tests.test_run import (D, F, arm, at, do_plan, do_send, do_verify,  # noqa: F401
                                           read, set_book, w)   # `w`: test_run's world fixture

FROM = F.isoformat()
CAP = 50_000.0


def twin(w, sleeves=None, *, booked=True, asof=D):
    """The twin's state directory: its ledger and its verify record for the as-of D."""
    t = w.state.parent / "twin"
    t.mkdir(exist_ok=True)
    sleeves = sleeves if sleeves is not None else {
        "events/a": {"shares": {"AAA": 30}, "cash": -540.0, "stale_sessions": 0},
        "events/b": {"shares": {"BBB": 10}, "cash": -520.0, "stale_sessions": 0},
        "cef": {"shares": {"XYZ": 5}, "cash": 0.0, "stale_sessions": 0}}
    (t / "ledger.json").write_text(json.dumps({"version": 1, "session": str(asof), "sleeves": sleeves}))
    (t / str(asof)).mkdir(exist_ok=True)
    (t / str(asof) / "verify.json").write_text(json.dumps({
        "session_date": str(asof), "ok": True, "started": True, "ledger_applied": booked,
        "reason": "fixture", "bookings": []}))
    (t / str(asof) / "STARTED").write_text(json.dumps({"written_utc": f"{asof}T19:30:00+00:00"}))
    w.deps.env[sw.TWIN_STATE_ENV] = str(t)
    return t


def switch_on(w, **over):
    set_book(w, broker={"name": "ibkr", "from": FROM, "capital_usd": CAP, "_note": "fixture"}, **over)


def account_reads(w):
    return [c for c in w.c.calls if c in ("account", "positions", "submit_order", "activities_fills")]


def test_config_accepts_the_key_and_the_switch_checks_it(w):
    switch_on(w)
    assert config.load(w.book).book == "events"
    s = sr._broker(w.deps, config.load(w.book))
    assert s == sw.Setting("ibkr", F, CAP)
    set_book(w, broker={"name": "ibkr", "from": FROM})
    assert do_plan(w) == core.EXIT_REFUSED and "capital_usd is missing" in w.out.getvalue()


def test_plan_sizes_from_the_twin_ledger_and_never_reads_the_alpaca_account(w):
    switch_on(w)
    twin(w)
    assert do_plan(w) == core.EXIT_PLANNED, w.out.getvalue()
    p = read(w.day / "plan.json")
    assert p["positions"] == {"AAA": 30, "BBB": 10}
    # a: AAA 30 at 20 = 600 - 540 = +60; b: BBB 10 at 50 = 500 - 520 = -20
    assert p["equity"] == pytest.approx(CAP + 40.0)
    assert {s: t["current"] for s, t in p["targets"].items()} == {"AAA": 30, "BBB": 10, "IWM": 0}
    # each sleeve holds its own row: a wants AAA 50 (has 30), b wants BBB 20 (has 10)
    assert sorted((o["symbol"], o["side"], o["qty"]) for o in p["orders"]) == [
        ("AAA", "buy", 20), ("BBB", "buy", 10), ("IWM", "sell", 8)]
    assert p["ledger_session"] == str(D) and p["broker"]["slugs"] == ["events/a", "events/b"]
    assert p["broker"]["ledger_pnl_by_slug"] == {"events/a": pytest.approx(60.0),
                                                 "events/b": pytest.approx(-20.0)}
    assert "bp_scale" not in p and account_reads(w) == []
    assert not (w.state / "ledger.json").exists()        # the events runner's own ledger is not used
    assert "AT IBKR from 2026-11-17" in w.out.getvalue()
    # the plan is one the twin can load: decided, orders and sleeve plans hashing as recorded
    plan, orders = sr.load_plan(w.day, F, "events")
    assert plan["record_sha"] == sr._record_sha(plan)


def test_plan_refuses_on_a_twin_ledger_not_booked_through_the_as_of(w):
    switch_on(w)
    twin(w, booked=False)
    assert do_plan(w) == core.EXIT_REFUSED and "its ledger does not hold it" in w.out.getvalue()
    assert not (w.day / "plan.json").exists() and account_reads(w) == []


def test_plan_refuses_while_a_sleeve_holds_a_name_the_twin_has_quarantined(w):
    """Release check of f6c4a01 (2026-12-04), as the core's (quantt/session/tests/test_broker_switch.py).
    Fails on f6c4a01, which plans on the ledger's count."""
    switch_on(w)
    t = twin(w)
    (t / "quarantine.json").write_text(json.dumps({"symbols": {"AAA": {"since": str(D), "parties": []}}}))
    assert do_plan(w) == core.EXIT_REFUSED
    assert "book 'events' holds a name the twin has quarantined, or a party" in w.out.getvalue()
    assert "AAA (since" in w.out.getvalue() and "through events/a" in w.out.getvalue()
    assert not (w.day / "plan.json").exists() and account_reads(w) == []


def test_a_name_only_another_book_holds_does_not_stop_the_events_book(w):
    switch_on(w)
    t = twin(w)
    (t / "quarantine.json").write_text(json.dumps({"symbols": {"XYZ": {"since": str(D), "parties": []}}}))
    assert do_plan(w) == core.EXIT_PLANNED, w.out.getvalue()


def test_the_stale_counts_carry_from_the_previous_plan(w):
    """The events ledger kept each sleeve's sessions without a decision; switched, its verify
    stands down and the twin keeps no count, so the newest earlier plan carries it."""
    prev = w.state / str(D)
    prev.mkdir()
    (prev / "plan.json").write_text(json.dumps({"sleeves": [{"slug": "a", "stale_sessions": 1},
                                                            {"slug": "b", "stale_sessions": 0}]}))
    (w.ddir / "a" / "decisions" / f"{D}.json").unlink()        # a has no decision again
    switch_on(w)
    twin(w)
    assert do_plan(w) == core.EXIT_PLANNED, w.out.getvalue()
    a = next(s for s in read(w.day / "plan.json")["sleeves"] if s["slug"] == "a")
    assert a["action"] == "hold" and a["stale_sessions"] == 2


def test_send_stands_down_and_verify_points_at_the_twin(w):
    switch_on(w)
    t = twin(w)
    assert do_plan(w) == core.EXIT_PLANNED
    arm(w)
    for dry in ("0", "1"):
        w.deps.env["DRY_RUN"] = dry
        assert do_send(w) == core.EXIT_AT_IBKR
        send = read(w.day / "send.json")
        assert send["exit"] == "AT_IBKR"
        assert [r["gate"] for r in send["refusals"]] == (["broker"] if dry == "0" else ["dry_run", "broker"])
        assert "this book trades at IBKR" in send["refusals"][-1]["detail"]
        assert not (w.day / "STARTED").exists() and w.c.submitted == []
    assert do_verify(w) == sr.VERIFY_PASS, w.out.getvalue()
    v = read(w.day / "verify.json")
    assert v["ok"] and v["reason"].startswith("AT IBKR: this book trades at IBKR from 2026-11-17")
    assert v["broker"]["twin_verify"] == str(t / str(F) / "verify.json")
    assert v["ledger_applied"] is False and not (w.state / "ledger.json").exists()
    assert not (w.state / "sleeve_scores.csv").exists()
    assert account_reads(w) == []
    assert f"{F} PASS events AT IBKR" in w.out.getvalue()


def test_verify_fails_if_a_set_went_from_alpaca(w):
    switch_on(w)
    twin(w)
    w.c.order_list.append({"client_order_id": f"events-{F:%Y%m%d}-AAA-1", "symbol": "AAA",
                           "status": "filled", "_at": at(F, 15, 55)})
    assert do_verify(w) == sr.VERIFY_FAIL
    assert "a set went from Alpaca beside the twin's" in read(w.day / "verify.json")["reason"]


def test_before_from_every_phase_is_the_alpaca_one(w):
    set_book(w, broker={"name": "ibkr", "from": "2026-11-18", "capital_usd": CAP})
    arm(w)
    assert (do_plan(w), do_send(w), do_verify(w)) == (core.EXIT_PLANNED, core.EXIT_SENT, sr.VERIFY_PASS)
    assert "broker" not in read(w.day / "plan.json") and (w.state / "ledger.json").exists()


def test_a_plan_decided_for_ibkr_is_never_sent_from_alpaca_after_a_revert(w):
    switch_on(w)
    twin(w)
    assert do_plan(w) == core.EXIT_PLANNED
    set_book(w)                                      # the key deleted
    arm(w)
    w.c.pos = {"AAA": 30, "BBB": 10}                 # even with the positions the plan names
    assert do_send(w) == core.EXIT_REFUSED
    send = read(w.day / "send.json")
    assert any(r["gate"] == "broker" and "decided for IBKR" in r["detail"] for r in send["refusals"])
    assert w.c.submitted == []


def test_an_alpaca_send_refuses_while_the_books_own_record_shows_it_at_ibkr(w):
    """MAJOR 9 for the events book: the key absent in the running code, the state's record open at
    IBKR. Refused, nothing sent; once the record is gone the same send goes."""
    assert do_plan(w) == core.EXIT_PLANNED
    arm(w)
    sw.write_sources(w.state, [
        {"source": sw.SOURCE_TWIN, "label": "t", "first": D, "last": None, "traded_sessions": []}],
        note="fixture")
    assert do_send(w) == core.EXIT_REFUSED
    send = read(w.day / "send.json")
    assert any(r["gate"] == "broker" and "trades at IBKR since 2026-11-16" in r["detail"]
               for r in send["refusals"])
    assert w.c.submitted == [] and not (w.day / "STARTED").exists()
    sw.sources_path(w.state).unlink()
    assert do_send(w) == core.EXIT_SENT and w.c.submitted
