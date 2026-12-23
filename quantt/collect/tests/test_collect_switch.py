"""The P&L of record of a book that trades at IBKR (contract B9; quantt/session/switch.py): the
collector's eod_equity step writes the twin's ledger value, never an Alpaca row, and dates the
change of source beside the file; and the readers keep working on it without joining two sources.

HOW EACH FAILS ON THE OLD CODE (727b5c7): `Ctx` has no `broker` field and the step always reads
Alpaca's history and writes Alpaca's rows, so a switched book's file would carry the flattened
Alpaca account's equity; no sources file is written; the site export and the daily page take a
to-date figure and a high-water mark across the change of source; the drawdown record's
high-water mark spans it.
Hermetic: synthetic state directories and twin records in tmp_path, a client whose every call
fails the test, netguard. Every equity is a fixture, never a market claim.
"""
import datetime as dt
import json
from pathlib import Path

import pytest

from quantt.collect import collect as co
from quantt.collect.tests.test_collect import FakeClient, et
from quantt.session import drawdown as ddm
from quantt.session import switch as sw

S = dt.date(2026, 10, 1)              # the first session at IBKR (Thursday)
PREV, NEXT = dt.date(2026, 9, 30), dt.date(2026, 10, 2)
ALPACA_ROWS = [("2026-09-28", "100000.0", ""), ("2026-09-29", "100010.0", "10.00"),
               ("2026-09-30", "100020.0", "10.00")]


class NoCall:
    """The collector's client for a switched book's eod_equity step: it must not be called."""

    def __getattr__(self, name):
        raise AssertionError(f"the eod_equity step of a switched book called the Alpaca client ({name})")


def state_with_alpaca_rows(tmp_path, book="cef") -> Path:
    s = tmp_path / book
    s.mkdir()
    (s / co.EOD_FILE).write_text(",".join(co.EOD_COLUMNS) + "\n" + "".join(
        f"{d},{e},{c},2026-10-01T01:00:00+00:00\n" for d, e, c in ALPACA_ROWS))
    return s


def twin_records(tmp_path, pnl: dict, untraded=()) -> Path:
    """The twin's verify records: {date: {slug: pnl}} as its verify writes slug_pnl, each
    session booking one share for every slug listed, except on the `untraded` dates."""
    t = tmp_path / "twin"
    t.mkdir(exist_ok=True)
    for d, sp in pnl.items():
        (t / d.isoformat()).mkdir(exist_ok=True)
        books = [] if d in untraded else [{"slug": slug, "symbol": "XYZ", "shares": 1, "price": 1.0,
                                           "kind": "fill"} for slug in sp]
        (t / d.isoformat() / "verify.json").write_text(json.dumps({
            "session_date": d.isoformat(), "ok": True, "started": True, "ledger_applied": True,
            "slug_pnl": sp, "bookings": books}))
    return t


def ctx(state, client, *, book="cef", setting=sw.Setting("ibkr", S, None), twin=None):
    c = co.Ctx(book=book, client=client, state_dir=state, cef_dir=None, repo=Path("/nonexistent"),
               book_path=None, deployed=[], run=co.no_panels(book), cefconnect_nav=co.no_panels(book))
    c.broker, c.twin_state_dir = setting, twin
    if book != "cef":
        c.eod_from = dt.date(2026, 9, 28)
    return c


def rows(state):
    return [ln.split(",") for ln in (state / co.EOD_FILE).read_text().splitlines()]


def clk(day):
    return {"timestamp": et(day + dt.timedelta(days=1), 2, 0)}


def test_a_switched_book_records_the_ledger_value_and_never_an_alpaca_row(tmp_path):
    state = state_with_alpaca_rows(tmp_path)
    before = (state / co.EOD_FILE).read_text()
    twin = twin_records(tmp_path, {PREV: {"cef": 100.0, "c4": 5.0}, S: {"cef": 250.0, "c4": 9.0},
                                   NEXT: {"cef": 200.0}})
    d = co.step_eod_equity(ctx(state, NoCall(), twin=twin), S, clk(S), {})
    got = rows(state)
    assert got[0] == list(co.EOD_COLUMNS)
    assert [r[:3] for r in got[1:]] == [list(r) for r in ALPACA_ROWS] + [["2026-10-01", "100250.0", "150.00"]]
    assert (state / co.EOD_FILE).read_text().startswith(before)        # earlier rows untouched
    assert d["source"] == sw.SOURCE_TWIN and d["written_now"] == 1
    segs = sw.read_sources(state)
    assert [(x["source"], x["first"], x["last"]) for x in segs] == [
        (sw.SOURCE_ALPACA, dt.date(2026, 9, 28), PREV), (sw.SOURCE_TWIN, S, None)]
    log = (state / "data.log").read_text()
    assert "DATA SOURCE_CHANGE eod_equity.csv: ibkr_twin_ledger from 2026-10-01" in log
    # the next session: one more ledger row, no second change of source
    co.step_eod_equity(ctx(state, NoCall(), twin=twin), NEXT, clk(NEXT), {})
    assert rows(state)[-1][:3] == ["2026-10-02", "100200.0", "-50.00"]
    assert (state / "data.log").read_text().count("SOURCE_CHANGE") == 1
    assert sw.read_sources(state)[-1]["traded_sessions"] == ["2026-10-01", "2026-10-02"]
    assert sw.twin_traded_sessions(state, S) == ["2026-10-01"]


def test_the_ledger_row_waits_for_the_twins_verify_and_reads_no_alpaca_meanwhile(tmp_path):
    state = state_with_alpaca_rows(tmp_path)
    twin = twin_records(tmp_path, {PREV: {"cef": 100.0}})
    with pytest.raises(co.StepFailed, match="is the twin's ledger, and the twin's verify record for "
                                            "2026-10-01 is not at"):
        co.step_eod_equity(ctx(state, NoCall(), twin=twin), S, clk(S), {})
    assert [r[0] for r in rows(state)[1:]] == [d for d, _, _ in ALPACA_ROWS]
    # a twin record without the ledger's value (a session it did not book) is named, never guessed
    (twin / S.isoformat()).mkdir()
    (twin / S.isoformat() / "verify.json").write_text(json.dumps(
        {"session_date": S.isoformat(), "ok": True, "started": False, "ledger_applied": False}))
    with pytest.raises(co.StepFailed, match="slug_pnl is None"):
        co.step_eod_equity(ctx(state, NoCall(), twin=twin), S, clk(S), {})


def test_alpaca_rows_on_or_after_from_are_never_relabelled(tmp_path):
    state = state_with_alpaca_rows(tmp_path)
    before = (state / co.EOD_FILE).read_text()
    twin = twin_records(tmp_path, {PREV: {"cef": 100.0}, S: {"cef": 250.0}})
    with pytest.raises(co.StepFailed, match=r"already holds rows \['2026-09-30'\]"):
        co.step_eod_equity(ctx(state, NoCall(), setting=sw.Setting("ibkr", PREV, None), twin=twin),
                           S, clk(S), {})
    assert (state / co.EOD_FILE).read_text() == before and not sw.sources_path(state).exists()


def test_the_events_book_builds_on_its_stated_capital(tmp_path):
    state = state_with_alpaca_rows(tmp_path, "events")
    twin = twin_records(tmp_path, {PREV: {"events/a": 10.0, "events/b": -4.0, "cef": 99.0},
                                   S: {"events/a": 30.0, "events/b": -2.0, "cef": 1.0}})
    co.step_eod_equity(ctx(state, NoCall(), book="events", setting=sw.Setting("ibkr", S, 90_000.0),
                           twin=twin), S, clk(S), {})
    assert rows(state)[-1][:3] == ["2026-10-01", "90028.0", "22.00"]


def _flat_twin_ledger(twin: Path, held=None):
    (twin / "ledger.json").write_text(json.dumps({"version": 1, "session": NEXT.isoformat(), "sleeves": {
        "cef": {"shares": held or {}, "cash": 200.0, "stale_sessions": 0}}}))


R = dt.date(2026, 10, 5)                                       # Monday, back on Alpaca
NOW = dt.datetime(2026, 10, 3, 15, 0, tzinfo=dt.timezone.utc)


def _back_on_alpaca(state):
    client = FakeClient(now=et(R, 21, 0))
    client.eod = {dt.date(2026, 9, 28): 100000.0, dt.date(2026, 9, 29): 100010.0,
                  PREV: 100020.0, S: 99000.0, NEXT: 99010.0, R: 99050.0}
    return co.step_eod_equity(ctx(state, client, setting=None), R, {"timestamp": et(R, 21, 0)}, {})


def test_after_a_recorded_revert_alpaca_resumes_after_its_last_session_and_never_replaces_one(tmp_path):
    state = state_with_alpaca_rows(tmp_path)
    twin = twin_records(tmp_path, {PREV: {"cef": 100.0}, S: {"cef": 250.0}, NEXT: {"cef": 200.0}})
    co.step_eod_equity(ctx(state, NoCall(), twin=twin), NEXT, clk(NEXT), {})
    _flat_twin_ledger(twin)
    sw.write_revert(state, twin, "cef", NEXT, "fixture: the Gateway was down", NOW)   # the team lead's record
    _back_on_alpaca(state)
    got = {r[0]: r[1:3] for r in rows(state)[1:]}
    assert got["2026-10-01"] == ["100250.0", "150.00"] and got["2026-10-02"] == ["100200.0", "-50.00"]
    # R's change is Alpaca's own: 99050 - Alpaca's 10-02 point 99010, never the ledger row's
    assert got["2026-10-05"] == ["99050.0", "40.00"]
    segs = sw.read_sources(state)
    assert [(x["source"], x["first"], x["last"]) for x in segs][-2:] == [
        (sw.SOURCE_TWIN, S, NEXT), (sw.SOURCE_ALPACA, R, None)]
    assert sw.revert_barrier(state, R) is None


def test_a_release_without_the_key_and_without_a_revert_record_keeps_the_book_at_ibkr(tmp_path):
    """The final check of 2026-11-26: the collector used to close the open IBKR segment by itself on
    its first key-less run, so the barrier lasted one session. Now the segment stays open, the
    collector FAILS naming the missing record, and the Alpaca sends keep refusing, every session."""
    state = state_with_alpaca_rows(tmp_path)
    twin = twin_records(tmp_path, {PREV: {"cef": 100.0}, S: {"cef": 250.0}, NEXT: {"cef": 200.0}})
    co.step_eod_equity(ctx(state, NoCall(), twin=twin), NEXT, clk(NEXT), {})
    before = ((state / co.EOD_FILE).read_bytes(), sw.sources_path(state).read_bytes())
    for _ in range(2):                                         # two key-less runs: still nothing
        with pytest.raises(co.StepFailed, match="REVERT_FROM_IBKR.json is missing"):
            _back_on_alpaca(state)
        assert ((state / co.EOD_FILE).read_bytes(), sw.sources_path(state).read_bytes()) == before
    for day in (R, dt.date(2026, 10, 6), dt.date(2026, 12, 1)):
        assert "until the team lead's revert record" in sw.revert_barrier(state, day)
    # the record lifts the barrier from the session after its last IBKR session, never before
    _flat_twin_ledger(twin)
    sw.write_revert(state, twin, "cef", NEXT, "fixture", NOW)
    assert sw.revert_barrier(state, NEXT) is not None and sw.revert_barrier(state, R) is None


def test_the_revert_helper_refuses_while_the_twin_still_has_the_book(tmp_path, capsys):
    state = state_with_alpaca_rows(tmp_path)
    twin = twin_records(tmp_path, {PREV: {"cef": 100.0}, S: {"cef": 250.0}, NEXT: {"cef": 200.0}})
    with pytest.raises(sw.SwitchError, match="no open ledger segment"):
        sw.write_revert(state, twin, "cef", NEXT, "x", NOW)
    co.step_eod_equity(ctx(state, NoCall(), twin=twin), NEXT, clk(NEXT), {})
    _flat_twin_ledger(twin, held={"AAA": 5})
    with pytest.raises(sw.SwitchError, match="still holds shares for"):
        sw.write_revert(state, twin, "cef", NEXT, "x", NOW)
    _flat_twin_ledger(twin)
    (twin / "2026-10-05").mkdir()
    (twin / "2026-10-05" / "STARTED").write_text("{}")
    with pytest.raises(sw.SwitchError, match="sent a set on"):
        sw.write_revert(state, twin, "cef", NEXT, "x", NOW)
    (twin / "2026-10-05" / "STARTED").unlink()
    for last, why in ((dt.date(2026, 10, 3), "not an NYSE trading session"),
                      (PREV, "before the ledger segment began")):
        with pytest.raises(sw.SwitchError, match=why):
            sw.write_revert(state, twin, "cef", last, "x", NOW)
    with pytest.raises(sw.SwitchError, match="a reason is required"):
        sw.write_revert(state, twin, "cef", NEXT, " ", NOW)
    # a --twin that is not the twin's directory (a book's own state can hold a ledger.json in the
    # same format, which would pass the holdings check vacuously): refused (review of 660b62f)
    for wrong in (state, tmp_path / "not-there" / "twin"):
        with pytest.raises(sw.SwitchError, match="the twin's state directory is an existing directory"):
            sw.write_revert(state, wrong, "cef", NEXT, "x", NOW)
    assert not (state / sw.REVERT_FILE).exists()
    argv = ["revert", "--book", "cef", "--state", str(state), "--twin", str(twin), "--last", "2026-10-02",
            "--reason", "the team lead's ruling"]
    assert sw.main(argv) == 0 and sw.read_revert(state, S)["last_ibkr_session"] == NEXT
    assert sw.main(argv) == 2 and "already records" in capsys.readouterr().err


def _events_main(tmp_path, monkeypatch, start, env_extra=()):
    from quantt.collect.tests.test_collect_events import events_ctx
    state = tmp_path / "events"
    state.mkdir(parents=True)
    monkeypatch.setattr(sw, "setting_for", lambda book: sw.Setting("ibkr", start, 90_000.0))
    env = {"QUANTT_STATE_DIR": str(state), "QUANTT_EOD_FROM": "2026-09-28", **dict(env_extra)}
    rc = co.main(["--book", "events"], make_ctx=lambda b, s: events_ctx(s), env=env)
    return rc, state


def test_main_resolves_the_twin_dir_only_once_the_switch_is_active(tmp_path, monkeypatch):
    """Before `from` the collector runs as without the key and needs no QUANTT_TWIN_STATE_DIR; from
    `from` on, its eod_equity step fails naming the unset variable (independent review, 2026-11-26)."""
    rc, state = _events_main(tmp_path / "a", monkeypatch, dt.date(2026, 11, 30))      # D is 2026-09-29
    assert rc == co.EXIT_OK and rows(state)[-1][0] == "2026-09-29"
    assert not sw.sources_path(state).exists()
    rc, state = _events_main(tmp_path / "b", monkeypatch, dt.date(2026, 9, 29))
    assert rc == co.EXIT_INCOMPLETE
    st = json.loads((state / "data" / "2026-09-29" / "status.json").read_text())["steps"]["eod_equity"]
    assert "QUANTT_TWIN_STATE_DIR is not set" in st["err"] and not (state / co.EOD_FILE).exists()


def test_a_switched_books_account_snapshot_reads_and_writes_nothing(tmp_path):
    state = tmp_path / "cef"
    state.mkdir()
    d = co.step_account_snapshot(ctx(state, NoCall()), S, clk(S), {})
    assert "trades at IBKR from 2026-10-01" in d["not_recorded"]
    assert list(state.iterdir()) == []
    # before `from` it is the step as always (here: the fake client is asked for the account)
    with pytest.raises(AssertionError, match="called the Alpaca client"):
        co.step_account_snapshot(ctx(state, NoCall()), PREV, {"is_open": False,
                                 "next_open": et(S, 9, 30), "timestamp": et(PREV, 21, 0)}, {})


# ------------------------------------------------------------------ the readers, on that file

@pytest.fixture
def switched_state(tmp_path):
    state = state_with_alpaca_rows(tmp_path)
    twin = twin_records(tmp_path, {PREV: {"cef": 100.0}, S: {"cef": 250.0}, NEXT: {"cef": 200.0}},
                        untraded=(NEXT,))
    co.step_eod_equity(ctx(state, NoCall(), twin=twin), NEXT, clk(NEXT), {})
    # the Alpaca account's own records, as the collector wrote them before the switch
    (state / "equity.csv").write_text("date,equity\n2026-09-30,100020.0\n")
    (state / "data" / "2026-09-30").mkdir(parents=True)
    (state / "data" / "2026-09-30" / "account.json").write_text(json.dumps(
        {"account": {"equity": 100020.0}, "positions": {"raw": []}}))
    (state / "scores.csv").write_text("date,traded,verdict,n_orders,n_filled,auction_pnl_usd\n"
                                      "2026-09-29,True,PASS,1,1,5.00\n2026-09-30,True,PASS,1,1,5.00\n")
    return state


def test_risk_daily_reads_one_source_and_never_the_alpaca_account_as_the_books(switched_state):
    from scripts.ops import risk_daily as rd
    b = rd.pnl_block(switched_state, NEXT)
    official = b["data"][co.EOD_FILE]
    assert official["to_date"] == -50.0 and official["equity"] == 100200.0     # inside the ledger segment
    assert any("[ibkr_twin_ledger since 2026-10-01]" in ln for ln in b["lines"])
    assert any("17:30 snapshot: the book trades at IBKR since 2026-10-01" in ln for ln in b["lines"])
    assert any("auction-marked: the book trades at IBKR" in ln for ln in b["lines"])
    # traded: two Alpaca sessions plus one IBKR session (10-02 the twin booked nothing of it)
    assert rd.traded_sessions(switched_state, NEXT) == 3
    s, k = rd.live_sharpe(switched_state, NEXT)
    assert k == 1 and s is None                                # one change inside the ledger segment
    e = rd.exposure_block("cef", switched_state, {"frozen": {"max_gross_stress": 1.8}}, NEXT)
    assert e["status"] == rd.UNMEASURED and "trades at IBKR since 2026-10-01" in e["lines"][0]
    # before the switch date the same files read as always: the Alpaca account is the book's
    assert rd.exposure_block("cef", switched_state, {"frozen": {"max_gross_stress": 1.8}}, PREV)["status"] != rd.UNMEASURED


def test_pnl_report_reads_no_alpaca_account_for_a_switched_book(switched_state):
    from scripts.ops import pnl_report as pr
    rep, code = pr.run_report("cef", switched_state, NEXT, reader=NoCall())
    assert code == pr.EXIT_OK and rep["status"] == pr.UNMEASURED and rep["at_ibkr_since"] == "2026-10-01"
    assert "trades at IBKR since 2026-10-01" in rep["attribution"]["why"]
    assert (switched_state / "reports" / "pnl" / f"{NEXT}.json").exists()


def test_the_site_shows_a_stand_down_session_as_unmeasured_not_empty_holdings(tmp_path):
    """The book's own verify stands down at IBKR and records no holdings; the site reads the session from
    the twin's verify (dashboard/export.py twin_session, team lead 2026-12-01 "Yes, same release"), and
    until that record exists the session is UNMEASURED naming it, never an empty book."""
    from dashboard import export as ex
    twin = tmp_path / "twin"                          # the twin has not verified the session yet
    book = tmp_path / "cef"
    (book / S.isoformat()).mkdir(parents=True)
    (book / S.isoformat() / "reconcile.json").write_text(json.dumps(
        {"verdict": f"{S} PASS cef AT IBKR: ...", "broker": {"name": "ibkr", "from": S.isoformat()},
         "read_at": "2026-10-01T17:30:00-04:00"}))
    r = ex.session_core("cef", book, twin)
    assert r == {"UNMEASURED": "cef/2026-10-01 at IBKR: twin/2026-10-01/verify.json is not there"}
    ev = tmp_path / "events"
    (ev / S.isoformat()).mkdir(parents=True)
    (ev / S.isoformat() / "verify.json").write_text(json.dumps(
        {"session_date": S.isoformat(), "ok": True, "problems": [],
         "broker": {"name": "ibkr", "from": S.isoformat()}}))
    r = ex.session_sleeves("events", ev, twin)
    assert r == {"UNMEASURED": "events/2026-10-01 at IBKR: twin/2026-10-01/verify.json is not there"}


def test_orient_restarts_the_record_at_the_switch_read_from_the_vms_record(switched_state, capsys):
    """The switch date comes from the VM's eod_equity_sources.json through prod_state (pnl_tails
    and pnl_readings), never from this checkout. Until 2026-12-02 the cumulative and the high-water
    mark chained across it (independent re-review, 2026-11-26, MINORs 1 and 2); from then the record
    restarts at IBKR from zero, on the ledger's value at the close before the switch (team lead,
    2026-12-02, "2 Dec, from zero"), and the Alpaca rows are the earlier record, never added."""
    from ops import orient as ori
    from ops import prod_state as ps
    raw = ps.pnl_tails(str(switched_state), ps.PNL_FILES)
    assert raw["eod_sources"]["segments"] == [["alpaca_eod_history", "2026-09-28", "2026-09-30"],
                                              ["ibkr_twin_ledger", "2026-10-01", None]]
    files = ps.pnl_readings(raw, "vm")
    assert ori.source_changes(files) == ((S, "ibkr_twin_ledger"),)
    plain = ori.official_pnl(files["eod_equity"])
    o = ori.official_pnl(files["eod_equity"], source_changes=ori.source_changes(files))
    assert "source_changes" not in plain and "restart" not in plain
    # the ledger's value: 100,100 at the 2026-09-30 close (capital plus the twin's 100), 100,250 and
    # 100,200 after; the record at IBKR is +150 - 50, the Alpaca rows' +10 +10 are the earlier record
    assert o["restart"]["date"] == "2026-10-01" and o["restart"]["base"] == {"date": "2026-09-30",
                                                                             "equity": 100100.0}
    assert o["cumulative_usd"] == pytest.approx(100.0) and o["n_sessions"] == 2
    assert o["restart"]["earlier"]["cumulative_usd"] == pytest.approx(20.0)
    assert plain["cumulative_usd"] == pytest.approx(120.0)             # the old chained figure
    assert o["disagreements"] == [] and "source_changes" not in o and o["vol"]["n"] == 2
    ori._render_pnl({"prod": "vm", "book": "cef", "official": o,
                     "table": {"rows": [], "sums": {}, "notes": [], "file_gaps": []}})
    text = capsys.readouterr().out
    assert "restarted from zero at IBKR on 2026-10-01" in text and "earlier record" in text
    assert "across the change of source" not in text
    # a book that never switched: no file, no key, the reading exactly as before
    sw.sources_path(switched_state).unlink()
    assert "eod_sources" not in ps.pnl_tails(str(switched_state), ps.PNL_FILES)
    assert ori.source_changes(ps.pnl_readings(ps.pnl_tails(str(switched_state), ps.PNL_FILES), "vm")) == ()
    # a record the VM cannot read is UNMEASURED with its reason, never one source
    sw.sources_path(switched_state).write_text("{not json")
    files = ps.pnl_readings(ps.pnl_tails(str(switched_state), ps.PNL_FILES), "vm")
    with pytest.raises(ori.Unmeasured, match="eod_equity_sources.json"):
        ori.source_changes(files)


def test_the_kill_rules_say_the_count_spans_both_brokers_and_the_sharpe_one_source(switched_state):
    from scripts.ops import risk_daily as rd
    b = rd.kill_rules_block("cef", switched_state, {}, NEXT)
    assert b["lines"][0] == "3 armed (traded) sessions to 2026-10-02"
    assert any("spans both brokers" in ln and "ibkr_twin_ledger since 2026-10-01" in ln for ln in b["lines"])


def test_the_drawdown_record_keeps_its_high_water_mark_inside_one_source(switched_state):
    spec = {"spec_id": "x", "risk": {"halve_drawdown": 0.12, "kill_drawdown": 0.18}}
    rec = ddm.check(switched_state, spec, NEXT, "report")
    assert rec["status"] == "OK" and rec["source_segment"]["source"] == sw.SOURCE_TWIN
    assert rec["reading"]["hwm"] == 100250.0 and rec["reading"]["rows"] == 2
    assert rec["source_segment"]["rows_before_it"] == 3


def test_orient_reads_the_file_and_names_the_day_the_level_changed(switched_state):
    from ops.orient import official_pnl
    raw = [r[:3] for r in rows(switched_state)[1:]]
    o = official_pnl({"value": {"where": "vm", "file": "eod_equity.csv", "rows": raw, "n_rows": len(raw)}})
    assert o["cumulative_usd"] == pytest.approx(10 + 10 + 150 - 50)       # change_usd, continuous
    assert [x["date"] for x in o["disagreements"]] == ["2026-10-01"]       # the level changed here


def test_the_daily_page_and_the_site_run_over_the_newest_source_and_say_so(switched_state):
    from dashboard import export as ex
    from ops import daily_page as dp
    assert dp.SOURCES_FILE == ex.SOURCES_FILE == sw.SOURCES_FILE
    text = (switched_state / co.EOD_FILE).read_text()
    got = {"eod_cef": text, "src_cef": sw.sources_path(switched_state).read_text()}
    b = dp.book_reading("cef", got, {}, risk_report=False)
    o = b["official"]
    # From the ledger's base at the 2026-09-30 close, as the site (below): the first IBKR session's
    # +150 counts (team lead 2026-12-02, "2 Dec, from zero"; before it the page started at 10-01's row).
    assert (o["first"], o["to_date"], o["hwm"]) == ("2026-09-30", 100.0, 100250.0)
    assert o["source"]["first"] == "2026-10-01" and o["source"]["rows_before_it"] == 3
    assert o["source"]["base"] == "2026-09-30"
    page = {"books": [{k: v for k, v in b.items() if k != "_rows"}], "combined": {"unmeasured": "x"},
            "shadow": {"unmeasured": "x"}}
    assert "Source since 2026-10-01" in dp.render(page)
    r = ex.official("cef", switched_state)
    # The site's record starts at the switch, on a base row the exporter derives from the first IBKR row
    # the collector wrote above (equity less change: the ledger's value at the close of 2026-09-30,
    # capital 100,000 plus the twin's 100), dated on the Alpaca segment's last session; the Alpaca rows
    # are the earlier record and are not joined (dashboard/export.py newest_source, team lead 2026-12-01).
    assert [(x["date"], x["equity"]) for x in r["value"]["rows"]] == [
        ("2026-09-30", 100100.0), ("2026-10-01", 100250.0), ("2026-10-02", 100200.0)]
    assert r["value"]["rows"][0]["change_usd"] is None and r["value"]["since"] == "2026-10-01"
    assert "from 2026-10-01" in r["source"] and "3 earlier row(s)" in r["source"]
    assert [(d, e) for d, e, _ in b["_rows"]] == [(x["date"], x["equity"]) for x in r["value"]["rows"]]
    # a book that never switched reads exactly as before: no sources file, every row
    (switched_state / sw.SOURCES_FILE).unlink()
    assert len(ex.official("cef", switched_state)["value"]["rows"]) == 5
    assert "source" not in dp.book_reading("cef", {"eod_cef": text}, {}, risk_report=False)["official"]


# ---- a session with no ledger value (team lead 2026-12-23, "Two-day change"; collect._twin_change).
# On 2026-12-17 the twin had no official close for two held names, so the events book had no row that
# day and its 2026-12-18 change was left empty for good; every reader refused the blank and the public
# site dropped the book. On 2f38b97 each test below fails: the change stays empty and nothing is logged.
MON, TUE = dt.date(2026, 10, 5), dt.date(2026, 10, 6)
EV = sw.Setting("ibkr", S, 90_000.0)


def _events(tmp_path, pnl):
    tmp_path.mkdir(parents=True, exist_ok=True)
    state = state_with_alpaca_rows(tmp_path, "events")
    twin = twin_records(tmp_path, pnl)
    return state, twin, (lambda: ctx(state, NoCall(), book="events", setting=EV, twin=twin))


def _log(state):
    return (state / "data.log").read_text()


def test_a_session_with_no_close_has_no_row_and_the_next_change_runs_from_the_last_value(tmp_path):
    state, twin, c = _events(tmp_path, {PREV: {"events/a": 10.0}, S: {"events/a": 30.0, "events/b": -2.0},
                                        NEXT: {"events/a": None, "events/b": -5.0},
                                        MON: {"events/a": 70.0, "events/b": -6.0}})
    co.step_eod_equity(c(), S, clk(S), {})
    with pytest.raises(co.StepFailed, match=r"slug_pnl\['events/a'\] is None: a held symbol had no"):
        co.step_eod_equity(c(), NEXT, clk(NEXT), {})
    d = co.step_eod_equity(c(), MON, clk(MON), {})
    # 2026-10-02 has no row and nothing is guessed for it; 10-05's change is its ledger value less
    # 10-01's (64 - 28), the two measured values either side
    assert [r[:3] for r in rows(state)[-2:]] == [["2026-10-01", "90028.0", "18.00"],
                                                ["2026-10-05", "90064.0", "36.00"]]
    assert d["spans"] == [{"date": "2026-10-05", "since": "2026-10-01", "without_value": ["2026-10-02"]}]
    assert [g["date"] for g in d["gaps"]] == ["2026-10-02"]          # no gap for 10-05's change
    line = ("DATA EOD_SPAN 2026-10-05 change_usd 36.00 runs from the ledger's value at the close of "
            "2026-10-01: 2026-10-02 had no value of its own")
    assert _log(state).count(line) == 1
    # every later run re-reads the row, keeps it, says so in its detail and logs it no more
    d = co.step_eod_equity(c(), MON, clk(MON), {})
    assert d["spans"][0]["without_value"] == ["2026-10-02"] and d["revised"] == 0
    assert _log(state).count("EOD_SPAN") == 1


def test_the_blank_the_old_code_left_is_filled_and_the_revision_names_the_change(tmp_path):
    state, twin, c = _events(tmp_path, {PREV: {"events/a": 10.0}, S: {"events/a": 30.0},
                                        NEXT: {"events/a": None}, MON: {"events/a": 70.0},
                                        TUE: {"events/a": 75.0}})
    co.step_eod_equity(c(), MON, clk(MON), {})
    text = (state / co.EOD_FILE).read_text()                         # as 2f38b97 left it on the VM
    (state / co.EOD_FILE).write_text(text.replace("2026-10-05,90070.0,40.00,", "2026-10-05,90070.0,,"))
    d = co.step_eod_equity(c(), TUE, clk(TUE), {})
    assert [r[:3] for r in rows(state)[-2:]] == [["2026-10-05", "90070.0", "40.00"],
                                                ["2026-10-06", "90075.0", "5.00"]]
    assert "DATA EOD_REVISED 2026-10-05 equity 90070.0 -> 90070.0, change_usd empty -> 40.00" in _log(state)
    f = [x for x in d["flags"] if x["check"] == "eod_revised"]
    assert [(x["date"], x["old_change_usd"], x["new_change_usd"]) for x in f] == [("2026-10-05", "", "40.00")]
    assert _log(state).count("EOD_SPAN 2026-10-05 change_usd 40.00") == 2   # written at MON, revised now


def test_two_sessions_without_a_value_are_both_named(tmp_path):
    state, twin, c = _events(tmp_path, {PREV: {"events/a": 10.0}, S: {"events/a": 30.0},
                                        NEXT: {"events/a": None}, MON: {"events/a": None},
                                        TUE: {"events/a": 75.0}})
    d = co.step_eod_equity(c(), TUE, clk(TUE), {})
    assert [r[:3] for r in rows(state)[-2:]] == [["2026-10-01", "90030.0", "20.00"],
                                                ["2026-10-06", "90075.0", "45.00"]]
    assert d["spans"] == [{"date": "2026-10-06", "since": "2026-10-01",
                           "without_value": ["2026-10-02", "2026-10-05"]}]


def test_a_quarantined_slug_a_missing_record_and_the_base_stay_gaps(tmp_path):
    # a slug null because it is quarantined: its ledger's later value is no P&L across it
    state, twin, c = _events(tmp_path, {PREV: {"events/a": 10.0}, S: {"events/a": 30.0},
                                        NEXT: {"events/a": None}, MON: {"events/a": 70.0}})
    v = json.loads((twin / NEXT.isoformat() / "verify.json").read_text())
    v["slug_pnl_unmeasured"] = {"events/a": "quarantined: a reverse split held back"}
    (twin / NEXT.isoformat() / "verify.json").write_text(json.dumps(v))
    d = co.step_eod_equity(c(), MON, clk(MON), {})
    assert rows(state)[-1][:3] == ["2026-10-05", "90070.0", ""] and d["spans"] == []
    assert any(g["date"] == "2026-10-05" and "change_usd left empty: the previous session 2026-10-02"
               in g["reason"] for g in d["gaps"])
    # a session the twin wrote no record for: not known, never stepped over
    state, twin, c = _events(tmp_path / "m", {PREV: {"events/a": 10.0}, S: {"events/a": 30.0},
                                              MON: {"events/a": 70.0}})
    d = co.step_eod_equity(c(), MON, clk(MON), {})
    assert rows(state)[-1][:3] == ["2026-10-05", "90070.0", ""] and d["spans"] == []
    assert any("2026-10-02 is not there" in g["reason"] for g in d["gaps"])
    # the record's base (the session before the segment) is never passed: the first row stays empty
    state, twin, c = _events(tmp_path / "b", {dt.date(2026, 9, 29): {"events/a": 1.0},
                                              PREV: {"events/a": None}, S: {"events/a": 30.0}})
    d = co.step_eod_equity(c(), S, clk(S), {})
    assert rows(state)[-1][:3] == ["2026-10-01", "90030.0", ""] and d["spans"] == []


def test_the_site_and_the_daily_page_read_a_record_with_a_spanned_change(tmp_path):
    from dashboard import build as bd
    from dashboard import export as ex
    from ops import daily_page as dp
    state, twin, c = _events(tmp_path, {PREV: {"events/a": 10.0}, S: {"events/a": 30.0},
                                        NEXT: {"events/a": None}, MON: {"events/a": 70.0}})
    co.step_eod_equity(c(), MON, clk(MON), {})
    r = ex.official("events", state)
    assert [(x["date"], x["equity"], x["change_usd"]) for x in r["value"]["rows"]] == [
        ("2026-09-30", 90010.0, None), ("2026-10-01", 90030.0, 20.0), ("2026-10-05", 90070.0, 40.0)]
    assert "blocked" not in bd.daily_record({"official": r, "session": {"UNMEASURED": "none in this test"}})
    got = {"eod_events": (state / co.EOD_FILE).read_text(), "src_events": sw.sources_path(state).read_text()}
    o = dp.book_reading("events", got, {}, risk_report=False)["official"]
    assert o["to_date"] == pytest.approx(60.0)


def test_a_null_beside_a_value_that_is_not_a_number_or_an_unreadable_unmeasured_stays_a_gap(tmp_path):
    """Release check of 7ff9e28: the two guards of `_unpriced_slugs` that no test pinned. A record whose
    book slugs hold a null and a NaN, or whose slug_pnl_unmeasured is not a dict, is not a session left
    unvalued for a missing close only: it is never stepped over."""
    state, twin, c = _events(tmp_path, {PREV: {"events/a": 10.0}, S: {"events/a": 30.0, "events/b": 1.0},
                                        NEXT: {"events/a": None, "events/b": float("nan")},
                                        MON: {"events/a": 70.0, "events/b": 2.0}})
    d = co.step_eod_equity(c(), MON, clk(MON), {})
    assert rows(state)[-1][:3] == ["2026-10-05", "90072.0", ""] and d["spans"] == []
    state, twin, c = _events(tmp_path / "u", {PREV: {"events/a": 10.0}, S: {"events/a": 30.0},
                                              NEXT: {"events/a": None}, MON: {"events/a": 70.0}})
    v = json.loads((twin / NEXT.isoformat() / "verify.json").read_text())
    v["slug_pnl_unmeasured"] = "unreadable"                   # neither a dict nor naming the slug
    (twin / NEXT.isoformat() / "verify.json").write_text(json.dumps(v))
    d = co.step_eod_equity(c(), MON, clk(MON), {})
    assert rows(state)[-1][:3] == ["2026-10-05", "90070.0", ""] and d["spans"] == []
