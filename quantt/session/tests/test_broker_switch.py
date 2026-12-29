"""The switch to IBKR (contract B9; quantt/session/switch.py) for the core and C4: the setting, the
twin's ledger read, the decide on it, the Alpaca send's refusal and the Alpaca verify's stand-down.

WHAT EACH TEST GUARDS, AND HOW IT FAILS ON THE OLD CODE (727b5c7, sat-candidate-20261128)
  * the decide on a fixture twin ledger: holdings and equity are the ledger's, and the Alpaca
    account, positions and order history are never read. On 727b5c7 `Deps` has no `broker`
    field, so the test cannot build its deps; given the same client it reads `account()` first,
    which this client refuses.
  * the gates of a switched book: the stress cap is judged on the LEDGER equity, and Alpaca's
    buying power and its fit do not apply. Old code: the account read refuses.
  * no decide on a ledger the twin has not booked through the as-of, nor for a book the ledger
    does not hold, nor with a held name that has no close: each FAILs naming it.
  * the send refuses with gate `broker`, writes no STARTED and sends nothing, DRY_RUN or not.
    Old code: the send reads the account and transmits the decided plan.
  * a plan decided for IBKR is never sent from Alpaca after a revert (key deleted). Old code:
    it is sent.
  * a session before the key's `from` is the Alpaca session byte for byte.
  * the Alpaca verify stands down with a pointer to the twin's record, and FAILs if a set went
    from Alpaca anyway. Old code: it reads the day as MISSED (no STARTED, a plan with orders).
Hermetic: test_run's FakeClient (subclassed to refuse every account read), tmp_path, netguard.
Every number is a fixture, never a market claim.
"""
import datetime as dt
import json
from pathlib import Path

import pytest

from quantt.session import gate as gt
from quantt.session import run as rn
from quantt.session import switch as sw
from quantt.session import verify as vf
from quantt.session.tests.test_run import ASOF, BOOK, CLOSES, D, SPEC, FakeClient, make
from quantt.sleeves import ledger as led
from quantt.twin import ledger_view
from src.deploy.sleeve import FLAT, LONG, SHORT, PositionTarget

ET = rn.gt.ET
LATE = {"mode": "late_market", "window_minutes_before_close": [8, 2], "bp_shortfall": "scale"}
SETTING = sw.Setting(name="ibkr", start=D, capital_usd=None)
SEND_UTC = dt.datetime(2026, 9, 29, 19, 53, tzinfo=dt.timezone.utc)      # 15:53 ET


class NoAccountClient(FakeClient):
    """Alpaca market data only. Any read of the book's Alpaca ACCOUNT fails the test."""

    def account(self):
        raise AssertionError("a switched book read its Alpaca account")

    def positions(self):
        raise AssertionError("a switched book read its Alpaca positions")

    def orders(self, *, status, after=None, **kw):
        raise AssertionError(f"a switched book read its Alpaca orders ({status})")

    def submit_order(self, *a, **kw):
        raise AssertionError("a switched book's Alpaca send transmitted")


def twin_dir(tmp_path, sleeves=None, *, booked=True, started=True, asof=ASOF) -> Path:
    """A twin state directory: ledger.json in quantt/sleeves/ledger.py's format, and the twin's
    verify record for the as-of session, as the twin build writes them (switch.py)."""
    t = tmp_path / "twin"
    t.mkdir(exist_ok=True)
    sleeves = sleeves if sleeves is not None else {
        "cef": {"shares": {"AAA": 100, "BBB": -50}, "cash": -500.0, "stale_sessions": 0},
        "c4": {"shares": {"ZZZ": 7}, "cash": -70.0, "stale_sessions": 0},
        "events/a": {"shares": {"IWM": -4}, "cash": 1000.0, "stale_sessions": 0}}
    (t / "ledger.json").write_text(json.dumps({"version": 1, "session": asof.isoformat(),
                                               "sleeves": sleeves}))
    if booked is not None:
        (t / asof.isoformat()).mkdir(exist_ok=True)
        (t / asof.isoformat() / "verify.json").write_text(json.dumps({
            "session_date": asof.isoformat(), "ok": True, "reason": "fixture", "started": started,
            "ledger_applied": booked, "slug_pnl": {"cef": 0.0}, "bookings": []}))
        if started:
            (t / asof.isoformat() / "STARTED").write_text(json.dumps(
                {"written_utc": f"{asof.isoformat()}T19:30:00+00:00"}))
    return t


def switched(tmp_path, *, client=None, now_utc=None, env=None, twin=None, setting=SETTING,
             targets=None, **kw):
    state = tmp_path / "state"
    state.mkdir(parents=True, exist_ok=True)
    c = client or NoAccountClient(state, **kw)
    c, deps, state, seen, out = make(tmp_path, env=env, client=c, execution=LATE,
                                     now_utc=now_utc, **({"targets": targets} if targets else {}))
    deps.broker = setting
    deps.twin_state = twin if twin is not None else twin_dir(tmp_path)
    return c, deps, state, seen, out


def plan_of(state):
    return json.loads((state / D.isoformat() / "plan.json").read_text())


def text(out):
    return "".join(out)


# ------------------------------------------------------------------ the setting

def test_the_setting_absent_is_none_and_every_bad_value_raises_naming_it():
    where = "book.json"
    assert sw.parse({"x": 1}, book="cef", where=where) is None
    s = sw.parse({"broker": {"name": "ibkr", "from": "2026-11-30", "_note": "n"}}, book="cef",
                 where=where)
    assert s == sw.Setting("ibkr", dt.date(2026, 11, 30), None)
    ev = sw.parse({"broker": {"name": "ibkr", "from": "2026-11-30", "capital_usd": 100000}},
                  book="events", where=where)
    assert ev.capital_usd == 100000.0
    bad = [({"broker": None}, "cef", "must be an object"),
           ({"broker": {"name": "alpaca", "from": "2026-11-30"}}, "cef", "only value built"),
           ({"broker": {"name": "ibkr"}}, "cef", "from is missing"),
           ({"broker": {"name": "ibkr", "from": "30/11/2026"}}, "cef", "not an ISO date"),
           ({"broker": {"name": "ibkr", "from": "2026-11-28"}}, "cef", "not an NYSE trading session"),
           ({"broker": {"name": "ibkr", "from": "2026-11-30", "colour": 1}}, "cef", "unknown key"),
           ({"broker": {"name": "ibkr", "from": "2026-11-30", "capital_usd": 1}}, "c4",
            "frozen spec"),
           ({"broker": {"name": "ibkr", "from": "2026-11-30"}}, "events", "capital_usd is missing"),
           ({"broker": {"name": "ibkr", "from": "2026-11-30", "capital_usd": True}}, "events",
            "finite number"),
           ({"broker": {"name": "ibkr", "from": "2026-11-30"}}, "b6", "no twin slug")]
    for doc, book, why in bad:
        with pytest.raises(sw.SwitchError, match=why):
            sw.parse(doc, book=book, where=where)


def test_the_released_settings_files_carry_the_team_leads_switch_and_the_paths_agree():
    """Shipped dormant until the team lead's ruling of 2026-11-30 ("Tue 1 Dec", moved to "Wed 2 Dec" on 2026-12-01): every book trades at the
    IBKR twin from the session of 2026-12-02, the events book at 170,500 USD (the sum of its enabled
    sleeves' own capital_usd at the switch). The unit-trust sleeve's smaller size (2026-12-23) leaves
    16,500 of it with no sleeve (40,500 since earnings drift was closed): the base of the record does not move with a sleeve's size. A change
    to any of these is a new ruling and a new pin."""
    import datetime as dt
    for book in sw.BOOKS:
        s = sw.setting_for(book)
        assert s is not None and s.name == "ibkr" and s.start == dt.date(2026, 12, 2), book
    assert sw.setting_for("cef").capital_usd is None and sw.setting_for("c4").capital_usd is None
    ev = json.loads(sw.BOOK_FILES["events"].read_text())
    assert sw.setting_for("events").capital_usd == 170500.0
    assert sum(x["capital_usd"] for x in ev["sleeves"] if x["enabled"]) in (66310.0, 107560.0)   # the units pair's 22,000 is 2,250; the 2nd fund ex-date sleeve's 24,250 is given to none; unit trusts at 18,250, or at the 59,500 chosen on 2026-12-28
    for name in ("cef", "c4"):
        assert sw.BOOK_FILES[name] == rn.BOOKS[name].book_path
        assert rn.broker_for(rn.BOOKS[name]) == sw.setting_for(name)
    from quantt.sleeves import run as sr
    assert sw.BOOK_FILES["events"] == sr.BOOK_PATH


def test_the_twin_state_dir_is_required_and_must_be_the_twins(tmp_path):
    with pytest.raises(sw.SwitchError, match="not set"):
        sw.twin_state_dir({})
    with pytest.raises(sw.SwitchError, match="not an existing directory"):
        sw.twin_state_dir({sw.TWIN_STATE_ENV: str(tmp_path / "twin")})
    (tmp_path / "events").mkdir()
    with pytest.raises(sw.SwitchError, match="named 'twin'"):
        sw.twin_state_dir({sw.TWIN_STATE_ENV: str(tmp_path / "events")})
    (tmp_path / "twin").mkdir()
    assert sw.twin_state_dir({sw.TWIN_STATE_ENV: str(tmp_path / "twin")}) == tmp_path / "twin"


def test_ledger_view_reads_the_ledger_format_and_raises_naming_what_is_missing(tmp_path):
    t = twin_dir(tmp_path)
    v = ledger_view(t)
    assert v["cef"] == {"shares": {"AAA": 100, "BBB": -50}, "cash": -500.0}
    assert sorted(v) == ["c4", "cef", "events/a"]
    with pytest.raises(FileNotFoundError, match="ledger.json is missing"):
        ledger_view(tmp_path / "nowhere")
    for body, why in ((["x"], "not a version-1 ledger"),
                      ({"version": 2, "sleeves": {}}, "not a version-1 ledger"),
                      ({"version": 1, "sleeves": {"cef": {"cash": 0.0}}}, "no shares table"),
                      ({"version": 1, "sleeves": {"cef": {"shares": {"A": 1.5}, "cash": 0}}},
                       "non-whole"),
                      ({"version": 1, "sleeves": {"cef": {"shares": {}, "cash": None}}}, "cash")):
        (t / "ledger.json").write_text(json.dumps(body))
        with pytest.raises(led.LedgerError, match=why):
            ledger_view(t)


def test_a_book_slug_and_the_events_slugs_are_read_apart():
    v = {"cef": {"shares": {"A": 1}, "cash": 0.0}, "c4": {"shares": {"B": 2}, "cash": 0.0},
         "events/a": {"shares": {"C": 3, "A": -1}, "cash": 0.0},
         "events/b": {"shares": {"C": 1}, "cash": 0.0}, "legacy": {"shares": {"D": 9}, "cash": 0.0}}
    assert sw.holdings(sw.book_view(v, "cef")) == {"A": 1}
    assert sw.holdings(sw.book_view(v, "events")) == {"A": -1, "C": 4}
    with pytest.raises(sw.SwitchError, match="no row for book 'c4'"):
        sw.book_view({"cef": v["cef"]}, "c4")


# ------------------------------------------------------------------ the decide

def test_a_switched_book_decides_from_the_twin_ledger_and_never_reads_its_alpaca_account(tmp_path):
    c, deps, state, seen, out = switched(tmp_path)
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_PLANNED, text(out)
    plan = plan_of(state)
    # ledger cef: AAA +100, BBB -50, cash -500, marked at the as-of closes AAA 10, BBB 20:
    # P&L = -500 + 1000 - 1000 = -500; equity = the spec's capital 100,000 - 500
    assert plan["equity"] == pytest.approx(99_500.0)
    assert {s: t["current"] for s, t in plan["targets"].items()} == {"AAA": 100, "BBB": -50, "CCC": 0}
    # the sleeve was asked with the ledger's holdings and the ledger equity
    _asof, holdings, equity, opening = seen.targets[0]
    assert holdings == {"AAA": 100, "BBB": -50} and equity == pytest.approx(99_500.0)
    assert opening is False
    b = plan["broker"]
    assert b["name"] == "ibkr" and b["slugs"] == ["cef"] and b["capital_usd"] == 100_000.0
    assert b["ledger_pnl_usd"] == pytest.approx(-500.0)
    assert b["ledger_booked_through"]["state"] == "booked"
    assert plan["status"] == "decided" and "preflight" not in plan and "bp_scale" not in plan
    kinds = {k[0] for k in c.calls}
    assert kinds <= {"clock", "calendar", "asset"}, c.calls
    assert "AT IBKR from 2026-09-29" in text(out)
    run_rec = json.loads(next((state / D.isoformat() / "runs").iterdir()).read_text())
    assert "not_read" in run_rec["account"] and run_rec["positions"] == {"AAA": 100, "BBB": -50}


def test_the_c4_book_reads_its_own_slug_only(tmp_path):
    c4 = rn.Book("c4", "c4", Path("unused.json"), Path("unused_book.json"))
    spec = {**SPEC, "frozen": {**SPEC["frozen"], "universe": ["AAA", "BBB", "CCC", "ZZZ"]}}

    def tg(asof, holdings, equity, opening):
        return [PositionTarget("AAA", LONG, weight=0.01, reason="fixture"),
                PositionTarget("ZZZ", LONG, weight=0.01, reason="fixture"),
                PositionTarget("BBB", SHORT, weight=-0.01, reason="fixture"),
                PositionTarget("CCC", FLAT, reason="flat")]
    c, deps, state, seen, out = switched(tmp_path / "x", targets=tg)
    deps.closes = lambda asof, uni: {s: ({**CLOSES, "ZZZ": 10.0}[s], ASOF) for s in uni}
    deps.navs = lambda asof, uni: {s: asof for s in uni}
    (tmp_path / "x" / "c4").mkdir()
    deps.env["QUANTT_STATE_DIR"] = str(tmp_path / "x" / "c4")
    assert rn.run_session(c4, spec, deps) == rn.EXIT_PLANNED, text(out)
    plan = json.loads((tmp_path / "x" / "c4" / D.isoformat() / "plan.json").read_text())
    assert plan["targets"]["ZZZ"]["current"] == 7 and plan["targets"]["AAA"]["current"] == 0
    assert plan["equity"] == pytest.approx(100_000.0 - 70.0 + 70.0)
    assert plan["broker"]["slugs"] == ["c4"]


def test_the_stress_cap_is_judged_on_the_ledger_equity_and_alpacas_buying_power_is_not(tmp_path):
    def big(asof, holdings, equity, opening):      # 2.0x gross: above the fixture's 1.8 cap
        return [PositionTarget("AAA", LONG, weight=1.5, reason="fixture"),
                PositionTarget("BBB", SHORT, weight=-0.5, reason="fixture"),
                PositionTarget("CCC", FLAT, reason="flat")]
    twin = twin_dir(tmp_path, {"cef": {"shares": {}, "cash": -500.0, "stale_sessions": 0}})
    c, deps, state, seen, out = switched(tmp_path, twin=twin, targets=big)
    c.bp = 1.0          # Alpaca buying power: never read for a switched book
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_REFUSED
    plan = plan_of(state)
    exposure = [r["detail"] for r in plan["refusals"] if r["gate"] == "exposure"]
    assert any("max_gross_stress 1.8 x $99,500.00" in d for d in exposure), exposure
    assert not any("buying_power" in d or "buying power" in d for d in exposure), exposure
    assert plan["status"] == "refused" and "bp_scale" not in plan


def test_no_decide_on_a_ledger_not_booked_through_the_as_of(tmp_path):
    for case, booked, started, why in (("absent", None, None, "not decided on it"),
                                       ("unbooked", False, True, "its ledger does not hold it")):
        root = tmp_path / case
        root.mkdir()
        c, deps, state, _, out = switched(root, twin=twin_dir(root, booked=booked, started=started))
        assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL
        assert why in text(out)
        assert not (state / D.isoformat() / "plan.json").exists()
    # a session with no set at the twin has nothing to book: it decides
    root = tmp_path / "noset"
    root.mkdir()
    c, deps, state, _, out = switched(root, twin=twin_dir(root, booked=False, started=False))
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_PLANNED, text(out)


def test_no_decide_while_the_book_holds_a_name_the_twin_has_quarantined(tmp_path):
    """Release check of f6c4a01 (2026-12-04, both reviewers): the twin books a session around a
    quarantined name and leaves the ledger's count, which after a split IBKR no longer holds, so the
    book's equity would mark it at the new close. Fails on f6c4a01, which decides on it."""
    twin = twin_dir(tmp_path)
    q = twin / "quarantine.json"
    q.write_text(json.dumps({"symbols": {"AAA": {"since": ASOF.isoformat(), "why": "fixture", "parties": []}}}))
    c, deps, state, _, out = switched(tmp_path, twin=twin)
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL
    assert "book 'cef' holds a name the twin has quarantined, or a party" in text(out), text(out)
    assert f"AAA (since {ASOF.isoformat()}, through cef)" in text(out)
    assert not (state / D.isoformat() / "plan.json").exists()
    # a spin-off's child, which no slug holds: the parent's book refuses (release check of bdf576c)
    q.write_text(json.dumps({"symbols": {"SPN": {"since": ASOF.isoformat(), "parties": ["AAA"]}}}))
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL
    assert "SPN (since" in text(out) and "through cef" in text(out)
    # a name no slug answers for: every book refuses
    q.write_text(json.dumps({"symbols": {"QQQ": {"since": ASOF.isoformat(), "parties": []}}}))
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL
    assert "which book it belongs to is unknown" in text(out)
    q.write_text("{")                                          # unreadable: refuses, never ignored
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL
    assert "quarantine file cannot be read" in text(out)
    q.write_text(json.dumps({"symbols": {"ZZZ": {"since": ASOF.isoformat(), "parties": []}}}))   # c4's only
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_PLANNED, text(out)


def test_no_decide_when_an_earlier_session_that_went_is_not_booked(tmp_path):
    """The D-1 case (independent review, 2026-11-26): the as-of's own record reads booked, and
    the session before it sent a set the twin never booked. The ledger lacks D-1's fills."""
    twin = twin_dir(tmp_path)                                  # the as-of: booked
    d1 = twin / "2026-09-25"
    d1.mkdir()
    (d1 / "STARTED").write_text(json.dumps({"written_utc": "2026-09-25T19:30:00+00:00"}))
    c, deps, state, _, out = switched(tmp_path, twin=twin)
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL
    assert "the twin sent a set on ['2026-09-25']" in text(out)
    (d1 / "verify.json").write_text(json.dumps({"session_date": "2026-09-25", "ok": False,
                                                "started": True, "ledger_applied": False}))
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL
    assert not (state / D.isoformat() / "plan.json").exists()
    (d1 / "verify.json").write_text(json.dumps({"session_date": "2026-09-25", "ok": True,
                                                "started": True, "ledger_applied": True,
                                                "bookings": []}))
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_PLANNED, text(out)


def test_a_disarmed_switched_book_still_decides_as_an_unswitched_one_does(tmp_path):
    """Arming is unchanged by the switch: DRY_RUN=1 and no AUTO_ARMED stop only the send (the twin
    reads this book's send unit and AUTO_ARMED at its own send); the decide writes its plan."""
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    ca, da, sa, _, _ = make(a, env={"DRY_RUN": "1"}, execution=LATE)
    cb, db, sb, _, out = switched(b, env={"DRY_RUN": "1"})
    assert rn.run_session(BOOK, SPEC, da) == rn.run_session(BOOK, SPEC, db) == rn.EXIT_PLANNED, text(out)
    pa = json.loads((sa / D.isoformat() / "plan.json").read_text())
    pb = json.loads((sb / D.isoformat() / "plan.json").read_text())
    assert pa["status"] == pb["status"] == "decided" and pa["refusals"] == pb["refusals"] == []
    assert not (sb / "AUTO_ARMED").exists()


def test_the_twin_dir_is_resolved_only_once_the_switch_is_active(tmp_path):
    """Before `from` the session needs no QUANTT_TWIN_STATE_DIR (it runs as without the key);
    from `from` on, an unset one FAILs naming it."""
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    ca, da, sa, _, _ = make(a, execution=LATE, positions={"AAA": 10})
    cb, db, sb, _, _ = make(b, execution=LATE, positions={"AAA": 10})
    db.broker = sw.Setting("ibkr", D + dt.timedelta(days=1), None)
    assert db.twin_state is None and sw.TWIN_STATE_ENV not in db.env
    assert rn.run_session(BOOK, SPEC, da) == rn.run_session(BOOK, SPEC, db) == rn.EXIT_PLANNED
    assert (sa / D.isoformat() / "plan.json").read_text() == (sb / D.isoformat() / "plan.json").read_text()
    c, deps, state, _, out = switched(tmp_path / "c")
    deps.twin_state = None
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL and "QUANTT_TWIN_STATE_DIR is not set" in text(out)
    deps.env[sw.TWIN_STATE_ENV] = str(tmp_path / "c" / "twin")
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_PLANNED, text(out)


def test_no_decide_for_a_book_the_ledger_does_not_hold_or_a_held_name_without_a_close(tmp_path):
    a = tmp_path / "a"
    a.mkdir()
    c, deps, state, _, out = switched(a, twin=twin_dir(a, {"c4": {"shares": {}, "cash": 0.0,
                                                                  "stale_sessions": 0}}))
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL and "no row for book 'cef'" in text(out)
    b = tmp_path / "b"
    b.mkdir()
    c, deps, state, _, out = switched(b, twin=twin_dir(b, {"cef": {"shares": {"QQQ": 3}, "cash": 0.0,
                                                                   "stale_sessions": 0}}))
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL
    assert "cef holds QQQ and there is no mark for it" in text(out)


def test_a_switched_book_must_be_a_late_market_single_sleeve_book(tmp_path):
    c, deps, state, _, out = switched(tmp_path)
    deps.execution = {"mode": "cls"}
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_FAIL and "not late_market" in text(out)


def test_the_corporate_action_gate_dates_held_names_on_the_twins_own_bookings(tmp_path):
    twin = twin_dir(tmp_path)
    d = twin / "2026-09-25"
    d.mkdir()
    (d / "STARTED").write_text(json.dumps({"written_utc": "2026-09-25T19:30:00+00:00"}))
    (d / "verify.json").write_text(json.dumps({
        "session_date": "2026-09-25", "ok": True, "started": True, "ledger_applied": True,
        "bookings": [{"slug": "cef", "symbol": "AAA", "shares": 100, "price": 9.0, "kind": "fill"},
                     {"slug": "cef", "symbol": "BBB", "shares": -50, "price": 21.0, "kind": "fill"},
                     {"slug": "c4", "symbol": "ZZZ", "shares": 7, "price": 10.0, "kind": "fill"}]}))

    class CA(NoAccountClient):
        def corporate_actions(self, symbols, start, end, **kw):
            self.calls.append(("ca", tuple(symbols), start, end))
            return []
    c, deps, state, _, out = switched(tmp_path, twin=twin, client=CA(tmp_path / "state"))
    deps.corp_actions = "report"
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_PLANNED, text(out)
    ca = plan_of(state)["corporate_actions"]
    assert ca["status"] == "CLEAR", ca.get("why")
    # the trading day before the twin's 2026-09-25 send: 2026-09-24
    assert ca["names"]["AAA"]["held_since"] == "2026-09-24"
    assert ca["names"]["BBB"]["held_since"] == "2026-09-24"
    assert sw.closed_orders(twin, "cef")[0]["client_order_id"] == "twin-2026-09-25-AAA"


def test_a_session_before_from_is_the_alpaca_session_byte_for_byte(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    pos = {"AAA": 10}
    ca, da, sa, _, _ = make(a, execution=LATE, positions=pos)
    cb, db, sb, _, _ = make(b, execution=LATE, positions=pos)
    db.broker = sw.Setting("ibkr", D + dt.timedelta(days=1), None)
    db.twin_state = twin_dir(b)
    assert rn.run_session(BOOK, SPEC, da) == rn.run_session(BOOK, SPEC, db) == rn.EXIT_PLANNED
    pa = (sa / D.isoformat() / "plan.json").read_text()
    pb = (sb / D.isoformat() / "plan.json").read_text()
    assert pa == pb and "broker" not in json.loads(pb)
    assert ca.calls == cb.calls


# ------------------------------------------------------------------ the send

def _decided(tmp_path):
    c, deps, state, _, out = switched(tmp_path)
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_PLANNED, text(out)
    (state / "AUTO_ARMED").touch()
    return state


@pytest.mark.parametrize("dry", ["0", "1"])
def test_the_alpaca_send_refuses_names_why_writes_no_started_and_sends_nothing(tmp_path, dry):
    state = _decided(tmp_path / "d")
    c, deps, _, _, out = switched(tmp_path / "d", now_utc=SEND_UTC, env={"DRY_RUN": dry},
                                  twin=tmp_path / "d" / "twin", clock_ts=SEND_UTC.astimezone(ET))
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_AT_IBKR == 7
    day = state / D.isoformat()
    assert not (day / "STARTED").exists()
    send = json.loads((day / "send.json").read_text())
    gates = [r["gate"] for r in send["refusals"]]
    assert gates == (["broker"] if dry == "0" else ["dry_run", "broker"])
    assert "this book trades at IBKR" in send["refusals"][-1]["detail"]
    assert send["exit"] == "AT_IBKR" and send["broker"]["name"] == "ibkr"
    assert send["plan_sha"] == plan_of(state)["plan_sha"]
    assert {k[0] for k in c.calls} <= {"clock", "calendar"}, c.calls
    assert "REFUSED [broker] this book trades at IBKR" in text(out)


def test_a_plan_decided_for_ibkr_is_never_sent_from_alpaca_after_a_revert(tmp_path):
    state = _decided(tmp_path)
    plan = plan_of(state)
    pos = {s: t["current"] for s, t in plan["targets"].items() if t["current"]}
    c = FakeClient(state, positions=pos, clock_ts=SEND_UTC.astimezone(ET))
    c, deps, _, _, out = make(tmp_path, client=c, execution=LATE, now_utc=SEND_UTC)
    assert deps.broker is None                          # the key deleted
    assert rn.run_session(BOOK, SPEC, deps) == rn.EXIT_REFUSED
    send = json.loads((state / D.isoformat() / "send.json").read_text())
    assert any(r["gate"] == "broker" and "decided for IBKR" in r["detail"] for r in send["refusals"])
    assert c.submits() == [] and not (state / D.isoformat() / "STARTED").exists()


def test_the_broker_gate_name_is_known_and_the_book_gates_are_what_they_say():
    assert "broker" in gt.GATES and gt.Refusal("broker", "x").gate == "broker"
    from quantt.session.decide import Order
    o = Order("AAA", "sell", 10, 0, "cef-20260929-AAA-0", 0, -10, 10.0, "x", "day")
    assert gt.gate_shortability_book((o,), {}, {"AAA": False})[0].gate == "shortability"
    assert gt.gate_shortability_book((o,), {}, {"AAA": True}) == []
    assert gt.gate_started(True, D)[0].gate == "no_set_in_auction" and gt.gate_started(False, D) == []
    # Reg T on the ledger equity: 50% of $100 gross against $40 of equity
    r = gt.gate_exposure_book((o,), {}, {"AAA": 10.0}, 40.0, 1e9, None)
    assert [x.gate for x in r] == ["exposure"] and "ledger equity $40.00" in r[0].detail
    assert gt.gate_sanity_book((o,), ("AAA",), {"QQQ": 1}, "cef", D)[0].detail.startswith(
        "account holds non-universe")


# ------------------------------------------------------------------ the verify

class VerifyClient:
    """The GETs the stand-down makes: clock, calendar, orders."""

    def __init__(self, orders=(), now=None):
        self.now = now or dt.datetime.combine(D, dt.time(17, 30), tzinfo=ET)
        self._orders = list(orders)
        self.calls = []

    def clock(self):
        self.calls.append("clock")
        nxt = dt.datetime.combine(D + dt.timedelta(days=1), dt.time(9, 30), tzinfo=ET)
        return {"timestamp": self.now, "is_open": False, "next_open": nxt, "next_close": nxt}

    def calendar(self, start, end):
        self.calls.append("calendar")
        return [{"date": d, "open": "09:30", "close": "16:00"} for d in (ASOF, D) if start <= d <= end]

    def orders(self, *, status, after=None, until=None, **kw):
        self.calls.append(("orders", status))
        return list(self._orders)


def test_the_alpaca_verify_stands_down_pointing_at_the_twins_record(tmp_path):
    state = tmp_path / "state"
    (state / D.isoformat()).mkdir(parents=True)
    twin = twin_dir(tmp_path)
    env = {sw.TWIN_STATE_ENV: str(twin)}
    v, stood = vf.verify_at_ibkr(VerifyClient(), state, "cef", None, setting=SETTING, env=env)
    assert stood and v.ok and v.reason.startswith("AT IBKR: this book trades at IBKR from 2026-09-29")
    assert str(twin / D.isoformat() / "verify.json") in v.reason
    assert "not written yet" in v.reason
    assert v.line().startswith("2026-09-29 PASS cef AT IBKR")
    # once the twin has verified, its verdict is quoted
    (twin / D.isoformat()).mkdir()
    (twin / D.isoformat() / "verify.json").write_text(json.dumps(
        {"session_date": D.isoformat(), "ok": True, "reason": "sent 3 MOC order(s)"}))
    v, _ = vf.verify_at_ibkr(VerifyClient(), state, "cef", None, setting=SETTING, env=env)
    assert v.ok and "(PASS: sent 3 MOC order(s))" in v.reason


def test_the_stand_down_fails_when_a_set_went_from_alpaca_or_the_twin_is_not_named(tmp_path):
    state = tmp_path / "state"
    (state / D.isoformat()).mkdir(parents=True)
    env = {sw.TWIN_STATE_ENV: str(twin_dir(tmp_path))}
    ours = {"client_order_id": f"cef-{D:%Y%m%d}-AAA-0", "symbol": "AAA"}
    v, _ = vf.verify_at_ibkr(VerifyClient([ours]), state, "cef", None, setting=SETTING, env=env)
    assert not v.ok and "a set went from Alpaca beside the twin's" in v.reason
    (state / D.isoformat() / "STARTED").write_text("{}")
    v, _ = vf.verify_at_ibkr(VerifyClient(), state, "cef", None, setting=SETTING, env=env)
    assert not v.ok and "STARTED exists" in v.reason
    with pytest.raises(sw.SwitchError, match="not set"):
        vf.verify_at_ibkr(VerifyClient(), state, "cef", None, setting=SETTING, env={})

def test_a_session_before_from_is_verify_days_own(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(vf, "verify_day", lambda client, state, book, day, **kw: seen.append(day) or "V")
    later = sw.Setting("ibkr", D + dt.timedelta(days=1), None)
    v, stood = vf.verify_at_ibkr(VerifyClient(), tmp_path, "cef", None, setting=later, env={})
    assert (v, stood, seen) == ("V", False, [D])


def test_verify_main_writes_the_stand_down_line_and_runs_no_alpaca_score_hook(tmp_path, monkeypatch,
                                                                               capsys):
    state = tmp_path / "state"
    (state / D.isoformat()).mkdir(parents=True)
    twin = twin_dir(tmp_path)
    monkeypatch.setenv("QUANTT_STATE_DIR", str(state))
    monkeypatch.setenv(sw.TWIN_STATE_ENV, str(twin))
    monkeypatch.setattr(vf, "_make_client", lambda book: VerifyClient())
    monkeypatch.setattr(vf, "_broker_setting", lambda book: SETTING)
    hooks = []
    monkeypatch.setattr(vf, "run_shadow", lambda *a, **k: hooks.append("shadow"))
    monkeypatch.setattr(vf, "run_distributions", lambda *a, **k: hooks.append("dist"))
    assert vf.main(["verify", "--book", "cef"]) == 0
    line, = (state / "verify.log").read_text().splitlines()
    assert line.startswith("2026-09-29 PASS cef AT IBKR")
    rj = json.loads((state / D.isoformat() / "reconcile.json").read_text())
    assert rj["broker"]["twin_verify"] == str(twin / D.isoformat() / "verify.json")
    assert hooks == [] and "hooks: not run, the session is at IBKR" in capsys.readouterr().out
    assert not (state / "scores.csv").exists()


# ------------------------------------------------------------------ the revert barrier (MAJOR 9)

def _open_ledger_segment(state: Path, start=D):
    sw.write_sources(state, [
        {"source": sw.SOURCE_ALPACA, "label": "a", "first": dt.date(2026, 9, 1), "last": start - dt.timedelta(days=1)},
        {"source": sw.SOURCE_TWIN, "label": "t", "first": start, "last": None, "traded_sessions": []}],
        note="fixture")


@pytest.mark.parametrize("name", ["cef", "c4"])
def test_an_alpaca_send_refuses_while_the_books_own_record_shows_it_at_ibkr(tmp_path, name):
    """A release WITHOUT the key reaches a book whose state still shows an open IBKR segment: the
    decide runs on Alpaca, and the Alpaca send must not go beside the twin's (independent
    re-review, 2026-11-26). Without the segment the same send goes, so the barrier is what stops it."""
    book = rn.Book(name, name, Path("unused.json"), Path("unused_book.json"))
    results = {}
    for case in ("open_segment", "no_record", "unreadable"):
        root = tmp_path / case
        st = root / name
        st.mkdir(parents=True)
        # a filled order of the book's own spends C4's first-session gate (not under test here)
        closed = [{"client_order_id": f"{name}-20260925-AAA-0", "symbol": "AAA", "filled_qty": "10",
                   "submitted_at": "2026-09-25T19:52:00Z"}]
        c, deps, _, _, out = make(root, env={"QUANTT_STATE_DIR": str(st)}, execution=LATE,
                                  positions={"AAA": 10}, closed=closed)
        assert deps.broker is None                                     # the running code has no key
        assert rn.run_session(book, SPEC, deps) == rn.EXIT_PLANNED, text(out)
        (st / "AUTO_ARMED").touch()
        if case == "open_segment":
            _open_ledger_segment(st)
        elif case == "unreadable":
            sw.sources_path(st).write_text("{not json")
        c2 = FakeClient(st, positions={"AAA": 10}, closed=closed, clock_ts=SEND_UTC.astimezone(ET))
        c2, deps2, _, _, out2 = make(root, env={"QUANTT_STATE_DIR": str(st)}, client=c2, execution=LATE,
                                     now_utc=SEND_UTC)
        code = rn.run_session(book, SPEC, deps2)
        results[case] = (code, c2.submits(), (st / D.isoformat() / "STARTED").exists())
        if case != "no_record":
            send = json.loads((st / D.isoformat() / "send.json").read_text())
            why = [r["detail"] for r in send["refusals"] if r["gate"] == "broker"]
            assert why and ("trades at IBKR since 2026-09-29" in why[0] if case == "open_segment"
                            else "cannot be read" in why[0]), why
    assert results["open_segment"][0] == results["unreadable"][0] == rn.EXIT_REFUSED
    assert results["open_segment"][1:] == results["unreadable"][1:] == ([], False)
    assert results["no_record"][0] == rn.EXIT_SENT and results["no_record"][1]



def test_a_cls_send_refuses_while_the_books_own_record_shows_it_at_ibkr(tmp_path):
    """Release check of 2ad5fa9: the barrier guarded the late-market send only; the `cls` path,
    which transmits from run_session itself, sent beside the twin. Without the segment the same
    cls session sends, so the barrier is what stops it."""
    results = {}
    for case in ("open_segment", "no_record"):
        c, deps, state, _, out = make(tmp_path / case)
        assert deps.broker is None and (deps.execution or {}).get("mode", "cls") == "cls"
        (state / "AUTO_ARMED").touch()
        if case == "open_segment":
            _open_ledger_segment(state)
        results[case] = (rn.run_session(BOOK, SPEC, deps), c.submits(), text(out))
    assert results["no_record"][0] == rn.EXIT_SENT and results["no_record"][1]
    code, subs, out = results["open_segment"]
    assert code == rn.EXIT_REFUSED and subs == [] and "trades at IBKR since" in out


def test_default_deps_never_resolves_the_twin_dir(monkeypatch, tmp_path):
    """MINOR 5: the real `default_deps`, the key set, no QUANTT_TWIN_STATE_DIR: it builds the deps
    and leaves the twin's directory to run_session, which resolves it only from `from` on.
    Moving the resolution back into default_deps fails here."""
    from quantt.broker import alpaca as al
    monkeypatch.setattr(al.AlpacaClient, "from_environment", staticmethod(lambda name: "a client"))
    monkeypatch.setattr(rn, "broker_for", lambda book: sw.Setting("ibkr", D, None))
    book = rn.BOOKS["cef"]
    env = {"QUANTT_ENV_FILE": str(tmp_path / "k.env"), "QUANTT_STATE_DIR": str(tmp_path)}
    deps = rn.default_deps(book, rn.load_spec(book.spec_path), env)
    assert deps.broker == sw.Setting("ibkr", D, None) and deps.twin_state is None
    assert sw.TWIN_STATE_ENV not in deps.env
