"""ops/health_board.py: the morning board. Synthetic replies only: these test the code's verdicts,
never a claim about the accounts."""
import datetime as dt
import json
import subprocess

import pytest

from ops import daily_page as dp
from ops import health_board as hb

D0, D1 = dt.date(2026, 12, 2), dt.date(2026, 12, 3)
B, E, M = dp.BEGIN, dp.END, dp.MISSING


def t(day, hh, mm=0):
    return dt.datetime.combine(day, dt.time(hh, mm), tzinfo=hb.ET)


def unit_line(name, result="success", status=0, exited="Wed 2026-12-02 15:40:07 EST", active="inactive",
              release="release-20261201-1", dry=None):
    cols = [f"Result={result}", f"ExecMainStatus={status}", f"ExecMainExitTimestamp={exited}",
            f"ActiveState={active}", f"Description=QUANTT x (release {release})", ""]
    return f"{name}\t{chr(9).join(cols)}\t{'' if dry is None else 'DRY_RUN=' + dry}"


def section(name, text):
    return f"{B}{name}\n{text}\n{E}{name}"


def plan(status="decided", orders=2, broker=True, refusals=(), deferred=False):
    p = {"status": status, "orders": [{"symbol": f"S{i}"} for i in range(orders)],
         "refusals": list(refusals), "nav_gate": {"checks": [{"action": "deferred" if deferred else ""}]}}
    if broker:
        p["broker"] = {"name": "ibkr", "from": "2026-12-02", "capital_usd": 100000.0, "ledger_pnl_usd": -243.45,
                       "ledger_booked_through": {"asof": "2026-12-01", "state": "booked"}}
    return json.dumps(p)


WAIT = [{"gate": "data", "detail": "stale-NAV gate (wait): the NAV dated 2026-12-01 repeats ..."}]


def verify(slug_pnl=None, ok=True):
    sp = slug_pnl if slug_pnl is not None else {"cef": -100.0, "c4": 50.0, "events/a": 10.0, "events/b": 5.0}
    return json.dumps({"ok": ok, "ledger_applied": True, "reason": "sent", "slug_pnl": sp,
                       "scores": {"cef": {"full": 2, "orders": 2, "bp": 4.8}, "c4": {"full": 2, "orders": 2, "bp": 1.0},
                                  "events": {"full": 2, "orders": 2, "bp": 3.0}}})


def eod(*dates):
    return "\n".join(["date,equity,change_usd,read_at_utc"]
                     + [f"{d},{100000 + i},{'' if i == 0 else '1.00'},2026-12-03T00:00:00+00:00" for i, d in enumerate(dates)])


def reply(units=(), plans=None, eods=None, twin_verify=None, events_send=None, flags=None, status=None,
          started=True):
    parts = [section("units", "\n".join(units)),
             section("flags", "\n".join(flags or [f"{b} armed no-halt" for b in (*hb.BOOKS, "twin")])),
             section("now", "2026-12-03T14:00:00Z")]
    plans = plans if plans is not None else {}
    for b in hb.BOOKS:
        for d in (D0, D1):
            k = f"plan_{b}_{d}"
            parts.append(section(k, plans[k]) if k in plans else f"{M}{k} /x/{b}/{d}/plan.json")
        e = (eods or {}).get(b)
        parts.append(section(f"eod_{b}", e) if e is not None else f"{M}eod_{b} /x/{b}/eod_equity.csv")
        parts.append(f"{M}verdict_{b} /var/log/quantt/{b}/verify.out.log")
    parts.append(section(f"events_send_{D0}", events_send) if events_send else f"{M}events_send_{D0} /x")
    parts.append(section(f"twin_verify_{D0}", twin_verify) if twin_verify else f"{M}twin_verify_{D0} /x")
    parts.append(section(f"twin_started_{D0}", "yes") if started else f"{M}twin_started_{D0} /x")
    parts.append(section("twin_status", status or json.dumps(
        {"gateway": {"logged_in": True, "at": "x"}, "last_verify": {"session_date": D0.isoformat(), "ok": True,
                                                                    "reason": "sent"}})))
    return "\n".join(parts + [dp.DONE])


ALL_PLANS = {f"plan_{b}_{d}": plan() for b in hb.BOOKS for d in (D0, D1)}
ALL_EOD = {b: eod("2026-12-01", "2026-12-02") for b in hb.BOOKS}


def board(now, **kw):
    kw.setdefault("plans", ALL_PLANS)
    kw.setdefault("eods", ALL_EOD)
    kw.setdefault("twin_verify", verify())
    return hb.build(reply(**kw), now, D0, D1)


# ------------------------------------------------------------------ the pins

def test_constants_are_the_live_codes():
    """The board calls a result routine by these codes and this cutoff: each must be its source's."""
    from quantt.collect import collect
    from quantt.session import run as srun
    from quantt.sleeves import run as lrun
    assert hb.SESSION_EXIT_REFUSED == srun.EXIT_REFUSED
    assert hb.SLEEVES_EXIT_REFUSED == lrun.EXIT_REFUSED
    assert hb.COLLECT_EXIT_INCOMPLETE == collect.EXIT_INCOMPLETE
    assert hb.MORNING_FROM == srun.MORNING_FROM
    assert hb.SEND_UNIT["events"].startswith("quantt-events-send")
    assert dp.SOURCES_FILE == "eod_equity_sources.json"


def test_the_remote_script_only_reads():
    s = hb.remote_script(D0, D1)
    for verb in ("systemctl start", "systemctl stop", "systemctl restart", " rm ", " mv ", " tee ", ">>", " > ",
                 "kill", "chmod", "chown", "install "):
        assert verb not in s, verb
    assert "sudo -n cat" in s and "sudo -n test" in s
    assert f"{D0}/plan.json" in s and f"{D1}/plan.json" in s


def test_fetch_refuses_under_the_netguard():
    with pytest.raises(hb.BoardError, match="netguard"):
        hb.fetch("echo")


def test_fetch_reads_a_reply_through_a_fake_run():
    def run(cmd, **kw):
        assert cmd[0] == "ssh" and "BatchMode=yes" in cmd
        return subprocess.CompletedProcess(cmd, 0, stdout=f"x\n{dp.DONE}\n", stderr="")
    assert hb.fetch("echo", run=run).endswith(f"{dp.DONE}\n")

    def cut(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 0, stdout="x\n", stderr="")
    with pytest.raises(hb.BoardError, match="cut short"):
        hb.fetch("echo", run=cut)


# ------------------------------------------------------------------ the dates

def test_session_dates_follow_the_verify_time_and_the_calendar():
    assert hb.session_dates(t(D0, 9)) == (dt.date(2026, 12, 1), D0)            # morning: yesterday's session
    assert hb.session_dates(t(D0, 18, 5)) == (D0, D1)                          # after the verify: today's
    assert hb.session_dates(t(dt.date(2026, 12, 5), 9)) == (dt.date(2026, 12, 4), dt.date(2026, 12, 7))  # Saturday
    with pytest.raises(hb.BoardError, match="not a NYSE trading day"):
        hb.session_dates(t(D0, 9), dt.date(2026, 12, 25))


# ------------------------------------------------------------------ the books

def test_a_clean_ibkr_session_passes_every_step():
    b = board(t(D1, 9))
    for book in hb.BOOKS:
        ch = b["books"][book]
        assert ch["at"] == "IBKR" and ch["verdict"] == hb.PASS, ch
    assert b["verdict"] == "CLEAR"


def test_a_slug_with_no_pnl_fails_its_book_only():
    v = verify({"cef": -100.0, "c4": 50.0, "events/a": 10.0, "events/b": None})
    b = board(t(D1, 9), twin_verify=v)
    assert b["books"]["events"]["steps"]["booked"]["verdict"] == hb.FAIL
    assert "events/b" in b["books"]["events"]["steps"]["booked"]["text"]
    assert b["books"]["cef"]["verdict"] == hb.PASS
    assert b["verdict"] == "ATTENTION"


def test_no_verify_record_is_pending_before_the_verify_and_fails_after():
    assert board(t(D0, 16), twin_verify=None)["books"]["cef"]["steps"]["booked"]["verdict"] == hb.PENDING
    assert board(t(D0, 18, 30), twin_verify=None)["books"]["cef"]["steps"]["booked"]["verdict"] == hb.FAIL


def test_a_missing_eod_row_is_pending_overnight_and_fails_in_the_morning():
    eods = dict(ALL_EOD, cef=eod("2026-12-01"))
    assert board(t(D0, 22), eods=eods)["books"]["cef"]["steps"]["eod"]["verdict"] == hb.PENDING
    assert board(t(D1, 9, 5), eods=eods)["books"]["cef"]["steps"]["eod"]["verdict"] == hb.FAIL


def test_an_alpaca_session_is_judged_by_its_verdict_line():
    plans = dict(ALL_PLANS, **{f"plan_cef_{D0}": plan(broker=False)})
    b = hb.build(reply(plans=plans, eods=ALL_EOD, twin_verify=verify()).replace(
        f"{M}verdict_cef /var/log/quantt/cef/verify.out.log",
        section("verdict_cef", f"{D0} PASS cef traded 3 order(s), 3 filled")), t(D1, 9), D0, D1)
    assert b["books"]["cef"]["at"] == "Alpaca"
    assert b["books"]["cef"]["steps"]["verified"]["verdict"] == hb.PASS


# ------------------------------------------------------------------ the routine rules

def test_the_stale_nav_wait_is_routine_before_its_cutoff_and_a_fault_after():
    plans = dict(ALL_PLANS, **{f"plan_cef_{D1}": plan(status="refused", refusals=WAIT, deferred=True)})
    u = [unit_line("quantt-cef-session.service", "exit-code", 11, "Wed 2026-12-02 22:30:22 EST", "failed", dry="0")]
    night = board(t(D0, 23), plans=plans, units=u)
    assert night["next"]["cef"]["verdict"] == hb.ROUTINE
    assert night["jobs"]["quantt-cef-session.service"]["verdict"] == hb.ROUTINE
    late = board(t(D1, 9), plans=plans, units=u)
    assert late["next"]["cef"]["verdict"] == hb.FAIL
    assert late["jobs"]["quantt-cef-session.service"]["verdict"] == hb.FAIL


def test_a_refusal_that_is_not_the_wait_is_a_fault_at_any_hour():
    other = [{"gate": "exposure", "detail": "projected gross over the cap"}]
    plans = dict(ALL_PLANS, **{f"plan_cef_{D1}": plan(status="refused", refusals=other, deferred=True)})
    u = [unit_line("quantt-cef-session.service", "exit-code", 11, "Wed 2026-12-02 22:30:22 EST", "failed")]
    b = board(t(D0, 23), plans=plans, units=u)
    assert b["jobs"]["quantt-cef-session.service"]["verdict"] == hb.FAIL


def test_collect_incomplete_is_routine_only_while_the_eod_step_is_not_failing():
    u = [unit_line("quantt-cef-collect.service", "exit-code", 5, "Thu 2026-12-03 08:40:01 EST", "failed")]
    assert board(t(D1, 9), units=u)["jobs"]["quantt-cef-collect.service"]["verdict"] == hb.ROUTINE
    eods = dict(ALL_EOD, cef=eod("2026-12-01"))
    assert board(t(D1, 9, 5), units=u, eods=eods)["jobs"]["quantt-cef-collect.service"]["verdict"] == hb.FAIL


def test_the_events_backup_slot_refusal_is_routine_only_after_a_sent_set():
    u = [unit_line("quantt-events-send.service", "exit-code", 11, "Wed 2026-12-02 15:47:17 EST", "failed")]
    sent = json.dumps({"exit": "SENT", "at": "2026-12-02T20:44:37+00:00", "sent": ["a", "b"]})
    assert board(t(D1, 9), units=u, events_send=sent)["jobs"]["quantt-events-send.service"]["verdict"] == hb.ROUTINE
    assert board(t(D1, 9), units=u)["jobs"]["quantt-events-send.service"]["verdict"] == hb.FAIL


def test_an_unexplained_failure_fails_and_a_known_one_is_counted():
    u = [unit_line("quantt-cef-dataqa.service", "exit-code", 1, "Thu 2026-12-03 05:50:00 EST", "failed"),
         unit_line("quantt-twin-feed-close.service", "exit-code", 11, "Wed 2026-12-02 16:58:55 EST", "failed")]
    b = board(t(D1, 9), units=u)
    assert b["jobs"]["quantt-cef-dataqa.service"]["verdict"] == hb.FAIL
    assert b["jobs"]["quantt-twin-feed-close.service"]["verdict"] == hb.KNOWN_V
    assert b["counts"][hb.KNOWN_V] == 1 and b["verdict"] == "ATTENTION"
    assert "quantt-twin-feed-close.service" in hb.render(b)


def test_a_known_fault_after_its_fix_was_installed_is_judged_not_known():
    """The feed fix (release-20261202-1) is installed at FEED_FIX_INSTALLED: the 16:20 run before it
    is the old fault (KNOWN); a refusal from the evening run after it is the fix failing (FAIL)."""
    fixed = hb.FEED_FIX_INSTALLED
    assert hb.KNOWN["quantt-twin-feed-evening.service"][2] == fixed
    before = (fixed - dt.timedelta(minutes=40)).strftime("%a %Y-%m-%d %H:%M:%S EST")
    after = (fixed + dt.timedelta(minutes=70)).strftime("%a %Y-%m-%d %H:%M:%S EST")
    u = [unit_line("quantt-twin-feed-close.service", "exit-code", 11, before, "failed"),
         unit_line("quantt-twin-feed-evening.service", "exit-code", 11, after, "failed")]
    b = board(t(D1, 9), units=u)
    assert b["jobs"]["quantt-twin-feed-close.service"]["verdict"] == hb.KNOWN_V
    assert b["jobs"]["quantt-twin-feed-evening.service"]["verdict"] == hb.FAIL
    ok = [unit_line("quantt-twin-feed-evening.service", "success", 3, after)]   # PARTIAL is a success exit
    assert board(t(D1, 9), units=ok)["jobs"]["quantt-twin-feed-evening.service"]["verdict"] == hb.OK


# ------------------------------------------------------------------ arming and the twin

def test_arming_reads_dry_run_auto_armed_and_halt():
    u = [unit_line("quantt-cef-session.service", dry="0"), unit_line("quantt-c4-session.service", dry="1"),
         unit_line("quantt-events-send.service", dry="0"), unit_line("quantt-twin-send.service", dry="0")]
    fl = ["cef armed no-halt", "c4 armed no-halt", "events armed HALT", "twin no-auto-armed no-halt"]
    a = board(t(D1, 9), units=u, flags=fl)["arming"]
    assert a["cef"]["verdict"] == hb.PASS
    assert a["c4"]["verdict"] == hb.WATCH and "DRY_RUN=1" in a["c4"]["text"]
    assert a["events"]["verdict"] == hb.FAIL
    assert a["twin"]["verdict"] == hb.WATCH and "absent" in a["twin"]["text"]


def test_a_logged_out_gateway_fails():
    st = json.dumps({"gateway": {"logged_in": False, "at": "x", "why": "42"}, "last_verify": {}})
    b = board(t(D1, 9), status=st)
    assert b["twin"]["gateway"]["verdict"] == hb.FAIL
    assert b["twin"]["verify"]["verdict"] == hb.FAIL       # 09:00 the next day: D0's verify is overdue


def test_a_retired_unit_is_neither_judged_nor_counted():
    u = [unit_line("quantt-reports-secret.service", "exit-code", 1, "Thu 2026-12-03 05:50:00 EST", "failed")]
    b = board(t(D1, 9), units=u)
    assert "quantt-reports-secret.service" not in b["jobs"] and b["verdict"] == "CLEAR"


def test_the_next_sessions_verify_before_the_board_moves_to_it_is_not_a_fail():
    """2026-12-03 17:47: the twin had verified that day at 17:45, the board judges the day before until
    18:00, and read FAIL 'newest verify is 2026-12-03, not 2026-12-02'."""
    st = json.dumps({"gateway": {"logged_in": True, "at": "x"},
                     "last_verify": {"session_date": D1.isoformat(), "ok": True, "reason": "sent"}})
    assert board(t(D1, 17, 47), status=st)["twin"]["verify"]["verdict"] == hb.PASS
    st_bad = json.dumps({"gateway": {"logged_in": True, "at": "x"},
                         "last_verify": {"session_date": D1.isoformat(), "ok": False, "reason": "x"}})
    assert board(t(D1, 17, 47), status=st_bad)["twin"]["verify"]["verdict"] == hb.FAIL


def _q_status(symbols):
    return json.dumps({"gateway": {"logged_in": True, "at": "x"},
                       "last_verify": {"session_date": D0.isoformat(), "ok": True, "reason": "sent"},
                       "quarantine": {"session_date": D0.isoformat(), "symbols": symbols}})


def test_a_quarantined_name_is_a_watch_and_one_a_person_must_see_is_a_fail():
    """quantt/twin/quarantine.py (2026-12-03): a name held back is named every morning it stands."""
    b = board(t(D1, 9), status=_q_status({"PBT": {"since": "2026-12-02", "unexplained": False,
                                                   "needs_a_person": False}}))
    assert b["twin"]["quarantine"]["verdict"] == hb.WATCH and "PBT 2026-12-02" in b["twin"]["quarantine"]["text"]
    b = board(t(D1, 9), status=_q_status({"MHD": {"since": "2026-12-02", "unexplained": True,
                                                   "needs_a_person": False}}))
    assert b["twin"]["quarantine"]["verdict"] == hb.FAIL and "a person looks at MHD" in b["twin"]["quarantine"]["text"]
    assert board(t(D1, 9), status=_q_status({}))["twin"]["quarantine"]["verdict"] == hb.PASS
    assert "quarantine" not in board(t(D1, 9))["twin"]       # a twin release before the quarantine
