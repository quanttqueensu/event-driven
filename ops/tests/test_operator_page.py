"""ops/operator_page.py: the one private page. Synthetic replies only: these test the code, never a claim
about the accounts. The board's reply is test_health_board's, the accounts' reply test_daily_page's."""
import datetime as dt
import json
import os
import re
import stat
import subprocess

import pytest

from ops import daily_page as dp
from ops import health_board as hb
from ops import operator_page as op
from ops.tests import test_daily_page as tdp
from ops.tests.test_health_board import (ALL_EOD, ALL_PLANS, D0, D1, SEND_CAL, eod, plan, reply, section, t, timer_block,
                                         unit_line, verify)
from quantt.twin import config as tc

HALF = dt.date(2026, 12, 24)          # NYSE closes at 13:00


def status(day=None, exit_="REFUSED", gates=("gateway",), orders=0):
    s = {"updated_utc": "2026-12-03T13:50:00+00:00", "gateway": {"logged_in": True, "at": "2026-12-03T13:50:00+00:00"},
         "last_verify": {"session_date": D0.isoformat(), "ok": True, "reason": "sent"}}
    if day:
        s["last_session_send"] = {"session_date": day.isoformat(), "exit": exit_, "orders": orders, "refusals": list(gates)}
    return json.dumps(s)


def send(symbols=("S0", "S1"), rejected=(), name="SENT", held=(), sent=None, stopped=None, **more):
    return json.dumps({**more, "exit": {"code": 0, "name": name}, "orders": [{"symbol": s} for s in symbols], "stopped": stopped,
                       "sent": len(symbols) - len(rejected) if sent is None else sent, "rejected": [{"symbol": s} for s in rejected],
                       "books": {b: {"status": "hold" if b in held else "decided", "why": "not armed"} for b in hb.BOOKS}})


def raw_board(now, record=None, started=False, d=(D0, D1), **kw):
    today = now.date()
    extra = [section(f"twin_send_{today}", record) if record else f"{dp.MISSING}twin_send_{today} /x/send.json",
             section(f"twin_started_{today}", "yes") if started or record else f"{dp.MISSING}twin_started_{today} /x/STARTED"]
    kw.setdefault("plans", ALL_PLANS)
    extra += [section(f"plan_{b}_{x}", plan()) for b in hb.BOOKS for x in d if x not in (D0, D1)]
    kw.setdefault("eods", ALL_EOD)
    kw.setdefault("twin_verify", verify())
    return reply(now=now, extra=extra, **kw)


ACCOUNTS = tdp.reply({**tdp.full(risk_c4=tdp.risk()), "eod_events": tdp.eod(tdp.CEF), "verify_events": "2026-01-07 PASS events ok"})


def facts(now, accounts=ACCOUNTS, d=(D0, D1), **kw):
    return op.facts(raw_board(now, d=d, **kw), accounts, now, *d)


def today(f):
    return {r["who"].split()[0]: r for r in f["today"]}


def test_a_clean_day_is_ok_and_shows_what_went():
    f = facts(t(D1, 15, 45), record=send())
    assert f["verdict"] == hb.OK, f["breaks"]
    assert (today(f)["cef"]["planned"], today(f)["cef"]["sent"], today(f)["cef"]["rejected"]) == (2, 2, 0)
    page = op.render(f)
    assert "Everything that was due happened." in page and "Thu 12-03" in page
    assert "UNMEASURED: risk report: none is built" in page        # the events exposure: shown, with why, not counted


# ------------------------------------------------------------------ today's sends, by the clock

def test_the_sends_are_judged_at_the_configs_own_times():
    slots = tc.times(tc.close_et(D1, "16:00"))["slots"]
    for now, want in ((slots[0] - dt.timedelta(minutes=1), hb.PENDING), (slots[0] + dt.timedelta(minutes=2), hb.PENDING),
                      (slots[1] + dt.timedelta(minutes=2), hb.PENDING),
                      (slots[-1] + dt.timedelta(minutes=2), hb.MISSED)):
        rows = today(facts(now))
        assert {r["verdict"] for r in rows.values()} == {want}, now
    assert facts(slots[-1] + dt.timedelta(minutes=2))["verdict"] == hb.MISSED
    assert "not yet due" in rows_text(facts(slots[0] - dt.timedelta(minutes=1)))


def rows_text(f):
    return " ".join(r["text"] for r in f["today"])


def test_an_early_close_is_judged_by_its_own_slots():
    d = (dt.date(2026, 12, 23), HALF)
    assert today(facts(t(HALF, 12, 20), d=d))["cef"]["verdict"] == hb.PENDING
    assert "12:30, 12:34, 12:40" in rows_text(facts(t(HALF, 12, 20), d=d))
    assert today(facts(t(HALF, 12, 42), d=d))["cef"]["verdict"] == hb.MISSED


def test_a_holiday_has_no_sends_and_no_miss():
    now, d = t(dt.date(2026, 12, 25), 16), (HALF, dt.date(2026, 12, 28))
    f = facts(now, d=d)
    assert f["today"] == [] and "The market is closed on 2026-12-25" in op.render(f) and "2026-12-28" in op.render(f)


def test_a_send_running_now_is_not_missed():
    f = facts(t(D1, 15, 42), units=[unit_line("quantt-twin-send.service", active="activating", exited="", dry="0",
                                              started="Thu 2026-12-03 15:30:00 EST")],
              timers={"quantt-twin-send.timer": timer_block("quantt-twin-send.timer", SEND_CAL, "Thu 2026-12-03 15:30:00 EST")})
    assert today(f)["cef"]["verdict"] == hb.PENDING and "quantt-twin-send.service" not in str(f["breaks"])


def test_a_refusal_names_its_gate_and_fails_once_the_backup_has_passed():
    before, after = (facts(t(D1, *x), status=status(D1, gates=("gateway", "halt"))) for x in ((15, 35), (15, 45)))
    assert today(before)["cef"]["verdict"] == hb.WATCH and "15:40" in rows_text(before)
    assert today(after)["cef"]["verdict"] == hb.FAIL and "gateway, halt" in rows_text(after) and today(after)["cef"]["sent"] == 0


def test_a_books_own_refused_plan_names_its_gate():
    plans = dict(ALL_PLANS, **{f"plan_c4_{D1}": plan(status="refused", refusals=[{"gate": "exposure", "detail": "x"}])})
    f = facts(t(D1, 15, 45), record=send(), plans=plans)
    assert today(f)["c4"]["verdict"] == hb.FAIL and "exposure" in today(f)["c4"]["text"] and today(f)["cef"]["verdict"] == hb.PASS


def test_rejected_crossed_and_held_orders_are_never_counted_as_sent():
    f = facts(t(D1, 15, 45), record=send(symbols=("S0", "Z9"), rejected=("S0",), held=("events",)))
    c = today(f)["cef"]
    assert (c["planned"], c["sent"], c["rejected"], c["verdict"]) == (2, 0, 1, hb.WATCH) and "1 not in the net set" in c["text"]
    assert today(f)["events"]["verdict"] == hb.FAIL and "held by the twin: not armed" in today(f)["events"]["text"]


def test_a_batch_that_stopped_leaves_each_books_count_unmeasured():
    f = facts(t(D1, 15, 50), record=send(name="FAIL", sent=1, stopped="cutoff"))
    assert today(f)["whole"]["verdict"] == hb.FAIL and today(f)["cef"]["sent"] is None and "cutoff" in rows_text(f)
    assert "UNMEASURED" in op.render(f)
    f = facts(t(D1, 15, 58), started=True)
    assert today(f)["whole"]["verdict"] == hb.FAIL and "look at IBKR" in rows_text(f)


def test_armed_but_dry_is_the_loudest_thing_on_the_page():
    f = facts(t(D1, 15, 45), units=[unit_line("quantt-twin-send.service", dry="1", exited="Thu 2026-12-03 15:40:05 EST")],
              status=status(D1, "DRY", ("dry_run",), orders=2))
    assert f["verdict"] == hb.FAIL and today(f)["cef"]["verdict"] == hb.FAIL
    page = op.render(f)
    assert "class=alarm" in page and page.index("TWIN ARMED BUT DRY") < page.index("Today's sends")


# ------------------------------------------------------------------ breaks and gaps

def test_breaks_name_the_unbooked_day_the_held_name_the_residue_and_the_missing_pnl():
    st = json.loads(status())
    st["quarantine"] = {"session_date": str(D0), "symbols": {"PBT": {"since": str(D0), "unexplained": True, "needs_a_person": False}}}
    v = json.dumps({**json.loads(verify({"cef": None, "c4": 5.0, "events/a": 1.0})), "residues": {"held": {"PBT.ESC": -119}}})
    f = facts(t(D1, 9), status=json.dumps(st), twin_verify=v, unbooked="2026-11-30")
    got = {(a, b) for a, b, _ in f["breaks"]}
    assert (hb.FAIL, "IBKR twin / unbooked") in got and (hb.FAIL, "IBKR twin / quarantine") in got
    assert (hb.FAIL, f"cef / booked {D0}") in got and (hb.KNOWN_V, "IBKR twin / residue") in got
    assert "PBT.ESC" not in op.render(f)                # no reader showed a residue's name before this page


def test_a_missing_account_record_is_unmeasured_never_zero():
    parts = {**tdp.full(eod_cef=None), "eod_events": tdp.eod(tdp.CEF), "verify_events": "2026-01-07 PASS events ok"}
    f = facts(t(D1, 9), accounts=tdp.reply(parts, missing={"eod_cef": "/s/cef/eod_equity.csv"}))
    assert f["verdict"] == hb.UNMEASURED
    row = re.search(r'<tr><td data-h="Book"[^>]*><span>cef</span>.*?</tr>', op._pnl_html(f)).group(0)
    assert row.count("UNMEASURED") >= 5 and "0.00" not in row


def test_an_unreadable_shape_is_unmeasured_and_the_page_is_still_made():
    f = op.facts(raw_board(t(D1, 9)), "no such reply", t(D1, 9), D0, D1)
    assert f["page"]["combined"] and f["verdict"] == hb.UNMEASURED
    f = facts(t(D1, 15, 45), record=json.dumps({"exit": {"name": "SENT"}, "orders": 7}))
    assert f["verdict"] == hb.UNMEASURED and "could not be judged" in op.render(f)


def test_everything_is_escaped_and_no_account_or_address_is_shown():
    bad = "<script>alert(1)</script> DU1234567 PA3ABCDEFGHI 10.1.2.3 quantt-vm \"'"
    st = json.loads(status(D1, gates=("<b>gate</b>",)))
    st["last_verify"].update(ok=False, reason=bad)
    f = facts(t(D1, 15, 45), status=json.dumps(st))
    page = op.render(f)
    for x in ("<script", "<b>gate", "DU1234567", "PA3ABCDEFGHI", "10.1.2.3", "quantt-vm"):
        assert x not in page, x
    assert "&lt;script&gt;" in page and "&lt;b&gt;gate" in page
    assert not re.search(r"(?:src|href)=|https?://|@import|url\(", page)


# ------------------------------------------------------------------ the command

def fake(board, accounts):
    def run(cmd, input=None, **kw):
        out = accounts if input == dp.REMOTE_SCRIPT else board
        if isinstance(out, Exception):
            raise out
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
    return run


@pytest.fixture
def out(tmp_path):
    return tmp_path / "view" / "operator.html"


def test_the_file_is_private_replaced_whole_and_the_exit_says_ok(out, capsys):
    now = t(D1, 15, 45)
    assert op.main(["--out", str(out)], run=fake(raw_board(now, record=send()), ACCOUNTS), now=now) == 0
    assert capsys.readouterr().out.strip() == f"OK  {out.resolve()}"
    assert stat.S_IMODE(out.stat().st_mode) == 0o600 and stat.S_IMODE(out.parent.stat().st_mode) == 0o700
    assert op.main(["--out", str(out)], run=fake(raw_board(now), ACCOUNTS), now=now) == 1
    assert "MISSED" in out.read_text() and os.listdir(out.parent) == ["operator.html"]


def test_an_unreachable_vm_still_writes_a_page_saying_unmeasured(out):
    out.parent.mkdir(mode=0o700)
    out.write_text("yesterday: OK")
    down = subprocess.CompletedProcess([], 255, stdout="", stderr="ssh: connect to host 10.1.2.3 port 22: timed out")
    assert op.main(["--out", str(out)], run=lambda *a, **k: down, now=t(D1, 9)) == 1
    page = out.read_text()
    assert "<strong>UNMEASURED</strong>" in page and "yesterday" not in page and "10.1.2.3" not in page
    assert 'class="v ok"' not in page and "None.</p>" not in page


def test_one_side_failing_leaves_the_other_shown(out):
    now = t(D1, 9)
    assert op.main(["--out", str(out)], run=fake(raw_board(now), OSError("no route")), now=now) == 1
    page = out.read_text()
    assert "<strong>UNMEASURED</strong>" in page and "accounts: PageError" not in page and "no route" in page and "twin-send" in page


def test_a_path_in_a_worktree_under_srv_or_in_an_open_directory_is_refused_before_any_read(tmp_path, capsys):
    def never(*a, **k):
        raise AssertionError("read the VM for a refused path")
    repo = tmp_path / "wt"
    (repo / "sub").mkdir(parents=True)
    (repo / ".git").write_text("gitdir: elsewhere\n")             # a linked worktree has a .git file
    link = tmp_path / "link"
    link.symlink_to(repo / "sub")
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o755)
    for p in (repo / "sub" / "o.html", link / "o.html", op.Path(op.__file__).parent / "o.html", "/srv/o.html",
              "/srv/quantt-site/../x/o.html", shared / "o.html"):
        assert op.main(["--out", str(p)], run=never) == 2, p
        assert "REFUSED" in capsys.readouterr().err and not os.path.exists(p)
    assert op.check_path(tmp_path / "new" / "o.html")


def test_the_module_never_names_a_way_to_send():
    src = op.Path(op.__file__).read_text()
    for word in ("place_moc", "submit_order", "quantt.broker", "smtplib", "requests"):
        assert word not in src, word


def test_planned_orders_the_twin_had_nothing_to_send_for_are_never_ok():
    """Independent review, 2026-12-24: a book the twin held read PASS, planned 2, sent 0, and the page OK."""
    f = facts(t(D1, 15, 46), status=status(D1, "NOTHING_TO_SEND", ()))
    assert {b: today(f)[b]["verdict"] for b in hb.BOOKS} == dict.fromkeys(hb.BOOKS, hb.WATCH)
    assert f["verdict"] != hb.OK and any("held by the twin, or crossed" in x[2] for x in f["breaks"])


def test_a_book_with_none_of_its_orders_in_the_set_is_watched():
    f = facts(t(D1, 15, 46), record=send(symbols=("ZZ",)))
    assert today(f)["cef"]["verdict"] == hb.WATCH


def test_every_form_of_ibkr_account_number_is_masked():
    for a in ("DU1234567", "U1234567", "DUM123456", "du1234567", "acct_DU1234567", "DU1234567_x", "DU 1234567"):
        assert a not in op.esc(f"account {a} here")


@pytest.mark.parametrize("why", [{"quarantine": {"S1": {}}}, {"stock_distributions": {"S1": {}}}, {"events_below_minimum": ["S1"]}])
def test_an_order_the_twin_kept_out_is_watched_and_a_crossed_one_is_not(why):
    """Release check, 2026-12-24: 1 of 2 planned orders held back read PASS, and the page OK."""
    f = facts(t(D1, 15, 46), record=send(symbols=("S0",), **why))
    assert today(f)["cef"]["verdict"] == hb.WATCH and "HELD BACK by the twin: S1" in today(f)["cef"]["text"] and f["verdict"] != hb.OK
    f = facts(t(D1, 15, 46), record=send(symbols=("S0",)))
    assert today(f)["cef"]["verdict"] == hb.PASS and "crossed inside the account" in today(f)["cef"]["text"]
