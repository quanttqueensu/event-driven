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
              release="release-20261201-1", dry=None, started=None, load="loaded", wd="/home/quantt/prod/quantt-alpaca"):
    cols = [f"Result={result}", f"ExecMainStatus={status}", f"ExecMainStartTimestamp={started or exited}",
            f"ExecMainExitTimestamp={exited}", f"ActiveState={active}", f"LoadState={load}", f"WorkingDirectory={wd}",
            f"Description=QUANTT x (release {release})", ""]
    return f"{name}\t{chr(9).join(cols)}\t{'' if dry is None else 'DRY_RUN=' + dry}"


def stamp(when):
    """systemd's own timestamp text, New York."""
    return when.astimezone(hb.ET).strftime("%a %Y-%m-%d %H:%M:%S %Z")


# The calendars the tests name, as systemd 255 prints them back (`systemd-analyze calendar`).
SEND_CAL = [f"Mon..Fri *-*-* {x}:00" for x in ("12:30", "12:40", "15:30", "15:40")]
HOURLY = ["*-*-* *:10:00"]


def timer_block(name, cal=None, last=None, enabled="enabled", active="active", since="Sun 2026-11-01 12:00:00 EST", nxt=""):
    return "\n".join([*(f"TimersCalendar={{ OnCalendar={c} ; next_elapse={nxt} }}" for c in cal or HOURLY),
                      f"NextElapseUSecRealtime={nxt}", f"LastTriggerUSec={last or ''}", f"Id={name}",
                      f"Unit={name[:-6]}.service", "LoadState=loaded", f"ActiveState={active}",
                      f"UnitFileState={enabled}", f"ActiveEnterTimestamp={since}"])


def healthy(now, units, timers):
    """(unit lines, timer blocks): the given ones, and every other installed job as one that ran at its
    last hourly firing. A given unit with no timer given gets one whose firing that run answered."""
    named = {x.split("\t")[0]: x for x in units}
    timers = dict(timers or {})
    ran = now - dt.timedelta(minutes=30)
    for tm in hb.EXPECTED_TIMERS:
        svc = tm[:-6] + ".service"
        if tm not in timers:
            u = hb.units(named[svc])[svc] if svc in named else None
            at = u["exited"] if u else ran
            cal = [f"{at:%a} *-*-* {at:%H:%M}:00"] if u else HOURLY
            timers[tm] = timer_block(tm, cal, stamp(at.replace(second=0) if u else at), nxt=stamp(now + dt.timedelta(minutes=30)))
        if svc not in named:
            named[svc] = unit_line(svc, exited=stamp(ran), dry="0" if svc in hb.SEND_UNIT.values() else None)
    return [x for x in named.values() if x], [x for x in timers.values() if x]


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
          started=True, now=None, timers=None, boot=None, extra=(), unbooked="",
          settings=SETTINGS, announced='{"announced": []}'):
    now = now or t(D1, 9)
    lines, blocks = healthy(now, units, timers)
    parts = [section("units", "\n".join(lines)), section("timers", "\n\n".join(blocks)),
             section("boot", str(int((boot or t(dt.date(2026, 11, 1), 12)).timestamp()))),
             section("clones", "/home/quantt/prod/quantt-alpaca\trelease-20261201-1"),
             section("twin_unbooked", None if unbooked is None else f"{unbooked}\n{hb.LISTED}"),
             section("flags", "\n".join(flags or [f"{b} armed no-halt" for b in (*hb.BOOKS, "twin")])),
             section("now", f"{now.astimezone(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}")]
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
        {"gateway": {"logged_in": True, "at": now.isoformat()},
         "last_verify": {"session_date": D0.isoformat(), "ok": True, "reason": "sent"}})))
    parts.append(section("twin_settings", settings) if settings else f"{M}twin_settings /x")
    parts.append(section("twin_announced", announced) if announced else f"{M}twin_announced /x")
    return "\n".join([*parts, *extra, dp.DONE])


ALL_PLANS = {f"plan_{b}_{d}": plan() for b in hb.BOOKS for d in (D0, D1)}
ALL_EOD = {b: eod("2026-12-01", "2026-12-02") for b in hb.BOOKS}


def board(now, **kw):
    kw.setdefault("plans", ALL_PLANS)
    kw.setdefault("eods", ALL_EOD)
    kw.setdefault("twin_verify", verify())
    return hb.build(reply(now=now, **kw), now, D0, D1)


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


def test_a_day_with_nothing_to_send_owes_no_booking_and_a_day_not_sent_does():
    plans = {k: plan(orders=0) for k in ALL_PLANS}
    v = {"ok": True, "started": False, "recorded": True, "ledger_applied": False, "slug_pnl": {}, "reason": "nothing to send"}
    b = board(t(D1, 9), plans=plans, twin_verify=json.dumps(v), started=False)
    assert {b["books"][x]["steps"]["booked"]["verdict"] for x in hb.BOOKS} == {hb.PASS}
    for other in ({"reason": "not sent by choice (dry_run)"}, {"ok": False}, {"started": True}):
        b = board(t(D1, 9), plans=plans, twin_verify=json.dumps({**v, **other}), started=False)
        assert {b["books"][x]["steps"]["booked"]["verdict"] for x in hb.BOOKS} == {hb.FAIL}


@pytest.mark.parametrize("score, verdict", [({"scored_usd": 990.0}, hb.WATCH), ({"scored_usd": 0, "unscored": []}, hb.FAIL)])
def test_an_order_filled_in_part_is_a_look_and_one_not_filled_a_failure(score, verdict):
    v = json.loads(verify())
    v["scores"]["cef"] = {"full": 0, "orders": 1, "bp": None, **score}
    assert board(t(D1, 9), twin_verify=json.dumps(v))["books"]["cef"]["steps"]["sent"]["verdict"] == verdict


def test_a_stale_nav_wait_just_after_midnight_into_a_holiday_is_the_wait():
    u = [unit_line("quantt-cef-session.service", "exit-code", hb.SESSION_EXIT_REFUSED, "Fri 2026-12-25 00:30:05 EST", "failed")]
    now, d0, d1 = t(dt.date(2026, 12, 25), 0, 40), dt.date(2026, 12, 24), dt.date(2026, 12, 28)
    raw = reply(now=now, units=u, extra=[section(f"plan_cef_{d1}", plan("refused", refusals=WAIT, deferred=True))])
    assert hb.build(raw, now, d0, d1)["jobs"]["quantt-cef-session.service"]["verdict"] == hb.ROUTINE


def test_the_events_send_refusing_on_a_holiday_is_routine():
    """Christmas and New Year fall on weekdays: the timer fires and the send refuses, which is no fault."""
    u = [unit_line("quantt-events-send.service", "exit-code", 11, "Fri 2026-12-25 15:47:17 EST", "failed")]
    now, d0, d1 = t(dt.date(2026, 12, 28), 9), dt.date(2026, 12, 24), dt.date(2026, 12, 28)
    b = hb.build(reply(now=now, units=u), now, d0, d1)
    assert b["jobs"]["quantt-events-send.service"]["verdict"] == hb.ROUTINE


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
    st = json.dumps({"gateway": {"logged_in": True, "at": t(D1, 9).isoformat()},
                     "last_verify": {"session_date": D1.isoformat(), "ok": True, "reason": "sent"}})
    assert board(t(D1, 17, 47), status=st)["twin"]["verify"]["verdict"] == hb.PASS
    st_bad = json.dumps({"gateway": {"logged_in": True, "at": t(D1, 9).isoformat()},
                         "last_verify": {"session_date": D1.isoformat(), "ok": False, "reason": "x"}})
    assert board(t(D1, 17, 47), status=st_bad)["twin"]["verify"]["verdict"] == hb.FAIL


def _q_status(symbols):
    return json.dumps({"gateway": {"logged_in": True, "at": t(D1, 9).isoformat()},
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


# ------------------------------------------------------------------ MISSED: did the job run when it was due?

SEND, SEND_T = "quantt-twin-send.service", "quantt-twin-send.timer"


def job(now, name=SEND, cal=SEND_CAL, last=None, exited="", boot=None, flags=None, **unit):
    """One job's verdict on a board where every other job is fine."""
    tkw = {k: unit.pop(k) for k in ("enabled", "active_timer", "since") if k in unit}
    if "active_timer" in tkw:
        tkw["active"] = tkw.pop("active_timer")
    unit.setdefault("dry", "0")
    b = board(now, units=[unit_line(name, exited=exited, **unit)], boot=boot, flags=flags,
              timers={name[:-8] + ".timer": timer_block(name[:-8] + ".timer", cal, last, **tkw)})
    return b, b["jobs"][name]


def test_a_job_that_ran_when_due_is_ok():
    b, j = job(t(D1, 9), last="Wed 2026-12-02 15:40:00 EST", exited="Wed 2026-12-02 15:40:07 EST")
    assert j["verdict"] == hb.OK and b["verdict"] == "CLEAR"


def test_a_timer_that_never_fired_since_a_long_boot_is_missed():
    b, j = job(t(D1, 9))
    assert j["verdict"] == hb.MISSED and "Wed 12-02 15:40" in j["text"]
    assert b["verdict"] == "ATTENTION" and b["counts"][hb.MISSED] == 1 and "1 MISSED" in hb.render(b)


def test_a_stale_last_run_is_missed_although_systemd_says_success():
    b, j = job(t(D1, 9), last="Mon 2026-11-30 15:40:00 EST", exited="Mon 2026-11-30 15:40:07 EST")
    assert j["verdict"] == hb.MISSED and "last fired Mon 11-30" in j["text"] and b["verdict"] == "ATTENTION"


def test_a_missed_firing_outranks_an_explained_old_failure():
    """The events backup's refusal is ROUTINE, but only of the day it ran: with the next firing missed the job is MISSED."""
    sent = json.dumps({"exit": "SENT", "at": "2026-12-02T20:44:37+00:00", "sent": ["a"]})
    n = "quantt-events-send"
    b = board(t(D1, 16), units=[unit_line(f"{n}.service", "exit-code", 11, "Wed 2026-12-02 15:47:17 EST", "failed", dry="0")],
              events_send=sent, timers={f"{n}.timer": timer_block(f"{n}.timer", ["Mon..Fri *-*-* 15:46:00"], "Wed 2026-12-02 15:46:00 EST")})
    assert b["jobs"][f"{n}.service"]["verdict"] == hb.MISSED


def test_a_timer_that_fired_and_whose_job_did_not_run_is_missed():
    _, j = job(t(D1, 9), last="Wed 2026-12-02 15:40:00 EST", exited="Tue 2026-12-01 15:40:07 EST")
    assert j["verdict"] == hb.MISSED and "the job did not run" in j["text"]


def test_a_missed_job_run_by_something_else_is_a_watch():
    _, j = job(t(D1, 9), last="Tue 2026-12-01 15:40:00 EST", exited="Wed 2026-12-02 16:10:07 EST")
    assert j["verdict"] == hb.WATCH


def test_the_grace_keeps_a_firing_due_a_minute_ago_out_of_it():
    kw = dict(last="Wed 2026-12-02 15:40:00 EST", exited="Wed 2026-12-02 15:40:07 EST")
    assert job(t(D1, 12, 31), **kw)[1]["verdict"] == hb.OK
    assert job(t(D1, 12, 36), **kw)[1]["verdict"] == hb.MISSED


@pytest.mark.parametrize("enabled, active", [("disabled", "inactive"), ("enabled", "inactive"), ("disabled", "active"), ("masked", "inactive")])
def test_a_disabled_or_stopped_timer_fails(enabled, active):
    b, j = job(t(D1, 9), last="Wed 2026-12-02 15:40:00 EST", exited="Wed 2026-12-02 15:40:07 EST", enabled=enabled, active_timer=active)
    assert j["verdict"] == hb.FAIL and b["verdict"] == "ATTENTION"


def test_a_timer_that_is_gone_fails_with_or_without_its_service():
    b = board(t(D1, 9), timers={SEND_T: "", "quantt-site.timer": ""})
    assert b["jobs"][SEND]["verdict"] == hb.FAIL and "not on the VM" in b["jobs"][SEND]["text"]
    assert b["jobs"]["quantt-site.service"]["verdict"] == hb.FAIL


def test_a_disarmed_books_own_timers_off_are_a_watch_and_its_reports_are_still_judged():
    """docs/RUNBOOK.md 8.6, halting step 4: a choice the arming line already shows as WATCH."""
    off = {x: timer_block(x, enabled="disabled", active="inactive") for x in ("quantt-c4-verify.timer", "quantt-c4-risk.timer")}
    fl = ["cef armed no-halt", "c4 no-auto-armed no-halt", "events armed no-halt", "twin armed no-halt"]
    b = board(t(D1, 9), timers=off, flags=fl)
    assert b["arming"]["c4"]["verdict"] == hb.WATCH
    assert b["jobs"]["quantt-c4-verify.service"]["verdict"] == hb.WATCH
    assert b["jobs"]["quantt-c4-risk.service"]["verdict"] == hb.FAIL
    assert board(t(D1, 9), timers=off)["jobs"]["quantt-c4-verify.service"]["verdict"] == hb.FAIL       # armed: a fault


def test_a_reboot_leaves_unmeasured_until_the_next_firing_then_missed():
    boot = t(D0, 20)
    b, j = job(t(D1, 9), boot=boot, since=stamp(boot))
    assert j["verdict"] == hb.UNMEASURED and "reboot" in j["text"] and b["verdict"] == "ATTENTION"
    assert job(t(D1, 12, 50), boot=boot, since=stamp(boot))[1]["verdict"] == hb.MISSED


def test_a_timer_first_started_after_the_firing_is_unmeasured_not_missed():
    assert job(t(D1, 9), since="Wed 2026-12-02 21:00:00 EST")[1]["verdict"] == hb.UNMEASURED


def test_a_job_running_now_is_ok_and_one_that_hangs_is_a_watch():
    run = dict(last="Wed 2026-12-02 15:30:00 EST", exited="", active="activating")
    assert job(t(D0, 15, 47), started="Wed 2026-12-02 15:30:00 EST", **run)[1]["verdict"] == hb.OK
    assert job(t(D1, 14), started="Wed 2026-12-02 15:30:00 EST", **run)[1]["verdict"] == hb.WATCH


def test_a_holiday_is_judged_like_any_weekday():
    """Christmas 2026 is a Friday: the timers fire and the jobs idle, so no firing there is a miss."""
    sat = t(dt.date(2026, 12, 26), 9)
    d0, d1 = hb.session_dates(sat)
    assert d0 == dt.date(2026, 12, 24)
    for last, want in (("Fri 2026-12-25 15:40:00 EST", hb.OK), ("Thu 2026-12-24 15:40:00 EST", hb.MISSED)):
        raw = reply(now=sat, units=[unit_line(SEND, exited=last, dry="0")], timers={SEND_T: timer_block(SEND_T, SEND_CAL, last)})
        assert hb.build(raw, sat, d0, d1)["jobs"][SEND]["verdict"] == want


@pytest.mark.parametrize("change", [
    lambda r: r.replace(f"{B}timers", f"{B}other").replace(f"{E}timers", f"{E}other"),
    lambda r: r.replace(f"{B}now", f"{B}x").replace(f"{E}now", f"{E}x"),
    lambda r: r.replace("OnCalendar=*-*-* *:10:00", "OnCalendar=monthly"),
    lambda r: r.replace("LastTriggerUSec=Thu 2026-12-03 08:30:00 EST", "LastTriggerUSec=Thu 2026-12-03 13:30:00 UTC")])
def test_what_cannot_be_decided_is_unmeasured_never_ok(change):
    b = hb.build(change(reply(plans=ALL_PLANS, eods=ALL_EOD, twin_verify=verify())), t(D1, 9), D0, D1)
    assert b["jobs"]["quantt-site.service"]["verdict"] == hb.UNMEASURED and b["verdict"] == "ATTENTION"


def test_a_unit_no_timer_starts_is_not_ok_when_it_never_ran_and_a_stopped_gateway_fails():
    u = [unit_line("quantt-secret.service", exited=""), unit_line("quantt-ibgw-vnc.service", exited=""),
         unit_line("quantt-ibgw.service", exited="Wed 2026-12-02 03:00:00 EST"), unit_line("quantt-twin-secret.service", active="active")]
    j = board(t(D1, 9), units=u)["jobs"]
    assert j["quantt-secret.service"]["verdict"] == hb.UNMEASURED and j["quantt-ibgw-vnc.service"]["verdict"] == hb.OK
    assert j["quantt-ibgw.service"]["verdict"] == hb.FAIL and j["quantt-twin-secret.service"]["verdict"] == hb.OK


def test_every_calendar_the_installers_write_is_read():
    """Each OnCalendar in the installers and templates parses, and its newest firing is one of its own times."""
    import re
    from pathlib import Path
    from quantt.deploy import install_vm as iv
    root = Path(hb.__file__).resolve().parent.parent
    files = [*root.glob("quantt/deploy/templates/systemd/*.timer.tmpl"), root / "quantt/deploy/install_twin_vm.sh",
             root / "quantt/sleeves/deploy/install_events_vm.sh", root / "shadow/deploy/install_shadow_vm.sh",
             root / "dashboard/deploy/install_site_vm.sh", root / "scripts/ops/deploy/install_c4_shadow_feed_vm.sh"]
    form = re.compile(r"(?:[A-Z][a-z]{2}[A-Za-z.,]* )?\*-\*-\* [0-9*.,]+:[0-9*.,]+:00")
    specs = {c for f in files for c in form.findall(f.read_text())}
    specs |= {c for vj in iv.REPORT_JOBS for c in iv.oncalendar(vj.job.schedule)}
    assert len(specs) > 25
    for c in specs:
        assert next(hb.firings([c], t(D1, 9).astimezone(dt.timezone.utc)), None) is not None, c
    f = lambda c: next(hb.firings([c], t(D1, 9).astimezone(dt.timezone.utc))).astimezone(hb.ET)  # noqa: E731
    assert f("*-*-* *:20,50:00") == t(D1, 8, 50) and f("*-*-* 17..23:20:00") == t(D0, 23, 20)
    assert f("Mon,Tue *-*-* 15:52:00") == t(dt.date(2026, 12, 1), 15, 52) and f("Sun *-*-* 18:20:00") == t(dt.date(2026, 11, 29), 18, 20)


def test_the_clock_changes_move_no_due_time():
    f = lambda c, d, h: next(hb.firings([c], t(d, h).astimezone(dt.timezone.utc))).astimezone(hb.ET)  # noqa: E731
    assert f("*-*-* 07:00:00", dt.date(2026, 11, 1), 9) == t(dt.date(2026, 11, 1), 7)
    assert f("*-*-* 02:10:00", dt.date(2026, 3, 8), 9) == t(dt.date(2026, 3, 7), 2, 10)      # 02:10 did not exist on the 8th
    assert hb._utc("Sun 2026-11-01 01:30:00 EST") - hb._utc("Sun 2026-11-01 01:30:00 EDT") == dt.timedelta(hours=1)


def test_an_auto_armed_twin_whose_loaded_unit_is_dry_fails_loudly():
    b = board(t(D1, 9), units=[unit_line(SEND, dry="1")])
    assert b["arming"]["twin"]["verdict"] == hb.FAIL and b["verdict"] == "ATTENTION"
    text = hb.render(b).splitlines()
    assert next(i for i, x in enumerate(text) if "TWIN ARMED BUT DRY" in x) < next(i for i, x in enumerate(text) if x.startswith("SESSION"))
    assert board(t(D1, 9), units=[unit_line(SEND, dry="0")])["alerts"] == []


def test_a_session_sent_and_never_booked_fails_but_todays_waits_for_its_verify():
    assert board(t(D1, 9), unbooked="2026-11-30")["twin"]["unbooked"]["verdict"] == hb.FAIL
    assert board(t(D0, 16), unbooked=str(D0))["twin"]["unbooked"]["verdict"] == hb.PASS
    assert board(t(D0, 18, 5), unbooked=str(D0))["twin"]["unbooked"]["verdict"] == hb.FAIL


def test_a_list_of_unbooked_sessions_that_was_cut_short_is_not_an_empty_list():
    """Independent review, 2026-12-24: the section was there and empty when its shell died, and read PASS."""
    raw = reply(now=t(D1, 9), plans=ALL_PLANS, eods=ALL_EOD, twin_verify=verify())
    assert hb.build(raw, t(D1, 9), D0, D1)["twin"]["unbooked"]["verdict"] == hb.PASS
    cut = raw.replace(f"\n{hb.LISTED}\n", "\n")
    assert cut != raw and hb.build(cut, t(D1, 9), D0, D1)["twin"]["unbooked"]["verdict"] == hb.UNMEASURED


def test_a_timer_whose_job_is_running_is_not_called_off():
    """The VM, 2026-12-24 13:36: the after-close feed was running, systemd left its timer's next firing blank,
    and the operator page said "none: timer off" of an enabled, active timer."""
    n = "quantt-twin-feed-close"
    now = t(D0, 16, 30)
    for active, want in (("activating", "after this run"), ("inactive", "none")):
        jobs = board(now, units=[unit_line(f"{n}.service", exited=stamp(t(D0, 16, 20)), active=active)],
                     timers={f"{n}.timer": timer_block(f"{n}.timer", ["Mon..Fri *-*-* 16:20:00"], stamp(t(D0, 16, 20)))})["jobs"]
        assert jobs[f"{n}.service"]["next"] == want


def _books_day(orders, full=0, held=None, n=2):
    v = json.loads(verify())
    v["scores"]["c4"] = {"full": full, "orders": orders, "bp": None}
    if held is not None:
        v["held_books"] = held
    plans = dict(ALL_PLANS, **{f"plan_c4_{D0}": plan(orders=n)})
    return board(t(D1, 9), twin_verify=json.dumps(v), plans=plans)["books"]["c4"]["steps"]["sent"]


def test_a_held_books_zero_of_zero_never_reads_as_sent():
    """Release check, 2026-12-24: a held book scored 0/0, and the board said PASS and CLEAR."""
    s = _books_day(0, held={"c4": "the plan cannot be read"})
    assert s["verdict"] == hb.FAIL and "HELD" in s["text"] and "cannot be read" in s["text"]
    assert _books_day(0)["verdict"] == hb.WATCH                 # a record from before held_books
    assert _books_day(0, held={})["verdict"] == hb.WATCH        # crossed inside the account
    assert _books_day(0, held={}, n=0)["verdict"] == hb.PASS    # nothing planned, nothing sent


def test_flags_that_could_not_be_read_are_unmeasured_never_absent():
    a = board(t(D1, 9), flags=["cef armed no-halt"])["arming"]
    assert a["cef"]["verdict"] != hb.UNMEASURED and a["twin"]["verdict"] == hb.UNMEASURED


def test_the_flags_script_reports_what_is_there_and_nothing_when_it_cannot_look(tmp_path):
    (tmp_path / "cef").mkdir()
    (tmp_path / "cef" / "AUTO_ARMED").touch()
    (tmp_path / "c4").mkdir()
    (tmp_path / "c4" / "HALT").touch()
    script = hb.remote_script(D0, D1).replace(hb.STATE_ROOT, str(tmp_path)).replace("sudo -n ", "")
    part = script[script.index(f'echo "{B}flags"'):script.index(f'echo "{E}flags"')]
    got = hb.flags(subprocess.run(["sh"], input=part, capture_output=True, text=True).stdout)
    assert got == {"cef": {"auto_armed": True, "halt": False}, "c4": {"auto_armed": False, "halt": True}}


def test_an_old_login_stamp_is_unmeasured():
    st = json.dumps({"gateway": {"logged_in": True, "at": "2026-11-02T14:00:00+00:00"}, "last_verify": {}})
    assert board(t(D1, 9), status=st)["twin"]["gateway"]["verdict"] == hb.UNMEASURED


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


@pytest.mark.parametrize("day,hh,mm,dry,ran,verdict,word", [
    (D0, 9, 0, "1", "Tue 2026-12-01 16:05:01 EST", "PASS", "ran at"),
    (D0, 15, 30, "0", "Tue 2026-12-01 16:05:01 EST", "PASS", "DRY_RUN=0"),            # armed for today's send
    (D0, 16, 6, "0", "Tue 2026-12-01 16:05:01 EST", "PASS", "DRY_RUN=0"),             # within two minutes of its time
    (D0, 16, 30, "0", "Tue 2026-12-01 16:05:01 EST", "FAIL", "did not run"),
    (D0, 18, 0, "0", "Wed 2026-12-02 16:05:01 EST", "FAIL", "sending is ON"),
    (dt.date(2026, 12, 5), 10, 0, "0", "Fri 2026-12-04 16:05:01 EST", "FAIL", "sending is ON"),
    (dt.date(2026, 12, 6), 10, 0, "1", "Fri 2026-12-04 16:05:01 EST", "PASS", "12-04"),
    (D0, 9, 0, "1", "", "FAIL", "did not run")])
def test_a_send_left_on_after_the_close_or_a_switch_off_that_never_ran(day, hh, mm, dry, ran, verdict, word):
    us = hb.units("\n".join([unit_line("quantt-twin-switch-off.service", exited=ran),
                             unit_line("quantt-twin-send.service", dry=dry)]))
    s = hb.send_is_off(us, t(day, hh, mm))
    assert s["verdict"] == verdict and word in s["text"], s
    us["quantt-twin-switch-boot.service"] = {**us["quantt-twin-switch-off.service"], "exited": t(day, hh, mm)}
    if word == "did not run" and dry == "1":
        assert hb.send_is_off(us, t(day, hh, mm))["verdict"] == "PASS"              # a restart turned it off
    del us["quantt-twin-switch-off.service"]
    s = hb.send_is_off(us, t(day, hh, mm))
    assert s["verdict"] == "FAIL" and "timer is not running" in s["text"]          # its timer was stopped
    del us["quantt-twin-switch-boot.service"]
    assert hb.send_is_off(us, t(day, hh, mm)) is None                              # not installed: no line
