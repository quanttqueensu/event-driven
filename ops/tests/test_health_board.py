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


SETTINGS = json.dumps({"bp_fit_fraction": 0.98, "nlv_report_only": True, "hold_one_name": False})


def announced_file(**kw):
    return json.dumps({"announced": [{"symbol": "AAA", "amount": 1.0, "ex_date": "2026-11-20", "pay_date": "2026-12-20",
                                      "pricing_date": "2026-12-02", "price": 10.0, "price_date": "2026-11-20", "margin": 0.15,
                                      "terms": "shares unless cash is elected", "source": "a test", "read": "2026-11-20", **kw}]})


def reply(units=(), plans=None, eods=None, twin_verify=None, events_send=None, flags=None, status=None,
          started=True, settings=SETTINGS, announced='{"announced": []}'):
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
    parts.append(section("twin_settings", settings) if settings else f"{M}twin_settings /x")
    parts.append(section("twin_announced", announced) if announced else f"{M}twin_announced /x")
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


def test_a_bad_price_refusal_is_never_the_routine_nav_wait_and_its_flags_show_on_a_decided_day():
    """Both refusals are `data` ones; the guard's does not clear by waiting."""
    bad = json.loads(plan(status="refused", deferred=True, refusals=[
        *WAIT, {"gate": "data", "detail": "bad-price guard (data.discount_jump_max=0.3): AAA ..."}]))
    bad["discount_jump"] = {"action": "refused", "jumps": {"AAA": {}}}
    u = [unit_line("quantt-cef-session.service", "exit-code", 11, "Wed 2026-12-02 22:30:22 EST", "failed", dry="0")]
    night = board(t(D0, 23), plans=dict(ALL_PLANS, **{f"plan_cef_{D1}": json.dumps(bad)}), units=u)
    assert night["next"]["cef"]["verdict"] != hb.ROUTINE and "bad-price guard" in night["next"]["cef"]["text"]
    assert night["jobs"]["quantt-cef-session.service"]["verdict"] == hb.FAIL
    good = json.loads(plan())
    good["discount_jump"] = {"action": "none", "flags": {"BBB": [{}]}, "judged_on_older_nav": ["CCC"],
                             "not_judged": ["DDD"]}
    text = board(t(D1, 9), plans=dict(ALL_PLANS, **{f"plan_cef_{D0}": json.dumps(good)}))["books"]["cef"]["steps"]["plan"]["text"]
    assert all(f in text for f in ("BBB", "CCC", "DDD", "check the panel"))
    assert "discount" not in board(t(D1, 9))["books"]["cef"]["steps"]["plan"]["text"]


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


def test_the_probes_comparison_with_the_ledger_is_a_line_of_its_own():
    """quantt/twin/run.py compare_with_ledger (2026-12-24): a name off by whole shares, hours before the send."""
    def line(now, when, **c):
        c = {"names": [], "names_n": 0, "why": None, "tonight": False, "at": when.astimezone(dt.timezone.utc).isoformat(), **c}
        return board(now, status=json.dumps({**json.loads(_q_status({})), "probe_ledger": c}))["twin"]["positions"]
    nine, half = t(D1, 9), t(D1, 9, 30)
    got = line(half, nine, names=["AAA", "BBB"], names_n=2)
    assert got["verdict"] == hb.FAIL and "NOT at the ledger's count at 12-03 09:00: AAA, BBB; the send would refuse" in got["text"]
    assert "AAA and 30 more" in line(half, nine, names=["AAA"], names_n=31)["text"]
    assert "could not compare the rest: today's" in line(half, nine, names=["AAA"], names_n=1, why="today's orders went")["text"]
    assert line(half, nine)["verdict"] == hb.PASS
    # A ledger that is not booked yet is not a difference: PENDING until that evening's verify, or UNMEASURED.
    assert line(t(D0, 16), t(D0, 15, 15), why="today's orders went", tonight=True)["verdict"] == hb.PENDING
    got = line(half, nine, why="the session(s) of 2026-12-02 sent orders and the verify has not booked them")
    assert got["verdict"] == hb.UNMEASURED and "not compared with the ledger at 12-03 09:00: the session(s)" in got["text"]
    # An answer from before the last 09:00 probe is none, but a difference stands until a probe clears it.
    old = t(D0, 15, 15)
    assert line(t(D1, 8), old)["verdict"] == hb.PASS and line(t(D1, 9, 10), old)["verdict"] == hb.UNMEASURED
    assert line(t(D1, 9, 10), old, why="x", tonight=True)["verdict"] == hb.UNMEASURED
    assert line(t(D1, 9, 10), old, names=["AAA"], names_n=1)["verdict"] == hb.FAIL
    assert "positions" not in board(half, status=_q_status({}))["twin"]           # a twin release before it


def test_the_name_held_at_a_fraction_of_a_share_is_a_fail_every_morning_it_stands():
    """quantt/twin/hold_one.py: a stop-gap until a person records it, so it is never a PASS or a WATCH."""
    def line(section):
        s = json.loads(_q_status({}))
        return board(t(D1, 9), status=json.dumps({**s, "hold_one_name": section}))["twin"]["held_name"]
    on = {"switch": "on", "by": "probe", "session_date": D1.isoformat()}
    got = line({**on, "symbols": {"STK": {"since": "2026-12-02", "books_held": ["c4"]}}})
    assert got["verdict"] == hb.FAIL
    for word in ("STK", "since 2026-12-02", "not traded", "books held: c4", "9.7", f"probe of {D1}", "switch on"):
        assert word in got["text"]
    assert "no book held" in line({**on, "symbols": {"TY": {"since": "2026-12-02", "books_held": []}}})["text"]
    both = line({**on, "symbols": {"AAA": {"since": "2026-12-02", "mark": "ANNOUNCED", "books_held": []},
                                   "TY": {"since": "2026-12-03", "mark": "UNEXPLAINED", "books_held": []}}})
    assert both["verdict"] == hb.FAIL and both["text"].index("TY UNEXPLAINED, look at it TODAY") < both["text"].index("AAA ANNOUNCED: ")
    assert line({**on, "symbols": {"AAA": {"since": "2026-12-02", "mark": "ANNOUNCED", "books_held": []}}})["verdict"] == hb.FAIL
    assert "UNEXPLAINED" in line({**on, "symbols": {"AAA": {"since": "2026-12-02", "books_held": []}}})["text"]    # no mark
    asked = line({**on, "symbols": {"STK": {"since": "2026-12-02", "books_held": None}}})["text"]
    assert "books judged at the send" in asked and "no book held" not in asked       # the probe judges none
    assert line({**on, "symbols": {}})["verdict"] == hb.PASS
    assert "held_name" not in board(t(D1, 9), status=_q_status({}))["twin"]       # the switch never on


@pytest.mark.parametrize("text, verdict, word", [
    (SETTINGS, "PASS", "hold_one_name off"),
    (json.dumps({"bp_fit_fraction": 0.98, "nlv_report_only": True}), "PASS", "hold_one_name off"),
    (json.dumps({"bp_fit_fraction": 0.98, "nlv_report_only": True, "hold_one_name": True}), "PASS", "hold_one_name on"),
    (json.dumps({"bp_fit_fraction": 0.98, "nlv_report_only": True, "hold_one_name": "true"}), "FAIL", "nothing is sent"),
    ('{"bp_fit_fraction": 0.98,', "FAIL", "cannot be read"),
    (None, "UNMEASURED", "")])
def test_the_twins_settings_have_a_line_of_their_own(text, verdict, word):
    """A file the twin's loader refuses fails every phase at its start; without this line the board showed
    only failed units."""
    got = board(t(D1, 9), settings=text)["twin"]["settings"]
    assert got["verdict"] == getattr(hb, verdict) and word in got["text"]
    assert "emit twin_settings /home/quantt/prod/quantt-twin/ops/twin/ibkr_twin.json" in hb.remote_script(D0, D1)


@pytest.mark.parametrize("kw, verdict, word", [
    ({"pricing_date": "2026-12-03"}, "PASS", "1 announced payment"),            # priced today: no close yet
    ({"pricing_date": "2026-12-02"}, "WATCH", "AAA (priced 2026-12-02, `price` is from 2026-11-20, pays 2026-12-20)"),
    ({"pricing_date": "2026-12-02", "price_date": "2026-12-02"}, "PASS", "1 announced payment"),
    ({"source": ""}, "FAIL", "has no source"),
    (None, "UNMEASURED", "")])
def test_an_announced_payment_with_a_price_from_before_its_pricing_date_is_a_watch(kw, verdict, word):
    """Left with the older close, a real payment can fall outside its range and stop every book."""
    assert D1.isoformat() == "2026-12-03"
    got = board(t(D1, 9), announced=None if kw is None else announced_file(**kw))["twin"]["announced"]
    assert got["verdict"] == getattr(hb, verdict) and word in got["text"]
    assert "emit twin_announced /home/quantt/prod/quantt-twin/ops/twin/announced_distributions.json" in hb.remote_script(D0, D1)
