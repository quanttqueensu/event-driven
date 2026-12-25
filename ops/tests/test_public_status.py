"""ops/public_status.py: what may reach the public page, and that a silent machine is never read as well."""
import copy
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

import pytest

from ops import daily_page as dp
from ops import health_board as hb
from ops import public_status as ps
from ops.tests import test_health_board as th

NOW = th.t(th.D1, 9)
UTC = dt.timezone.utc


CLONES = "\n".join(f"{d}\trelease-20261201-1" for d in ps.CLONES.values())


def made(now=NOW, site_age=20, d1_started=False, clones=CLONES, **kw):
    kw.setdefault("plans", th.ALL_PLANS)
    kw.setdefault("eods", th.ALL_EOD)
    kw.setdefault("twin_verify", th.verify())
    named = {u.split("\t")[0] for u in kw.get("units", ())}
    kw["units"] = [*kw.get("units", ()), *(th.unit_line(u, active="active", exited="") for u in hb.ALWAYS_ON if u not in named)]
    if d1_started:
        kw["extra"] = [th.section(f"twin_started_{th.D1}", "yes")]
    raw = th.reply(now=now, **kw).replace(f"{ps.CLONES['books']}\trelease-20261201-1", clones)
    return ps.reduce(hb.build(raw, now, th.D0, th.D1), dp.sections(raw)[0], now,
                     None if site_age is None else now - dt.timedelta(minutes=site_age))


def test_a_healthy_machine_publishes_an_allowed_record_and_reads_as_well():
    rec = made()
    assert ps.problems(rec) == []
    assert rec["overall"] == "ok" and rec["sending"] == "on" and rec["releases"]["books"] == "release-20261201-1"
    assert rec["last_session"]["books"]["cef"] == {"planned": "yes", "sent": "yes", "booked": "yes"}
    assert set(rec["jobs"].values()) == {"on_time"}
    assert ps.judge(json.dumps(rec), NOW + dt.timedelta(minutes=10))[0] == 0


def test_nothing_private_in_the_boards_records_reaches_the_file_or_the_page(tmp_path):
    secret = "U1234567 /home/quantt/x 10.0.0.4 SYMB"
    refused = [{"gate": "ledger", "detail": secret}]
    v = json.loads(th.verify(ok=False))
    v["reason"], v["held_books"] = secret, {"cef": secret}
    rec = made(plans={**th.ALL_PLANS, f"plan_c4_{th.D1}": th.plan("refused", refusals=refused)}, twin_verify=json.dumps(v),
               units=[th.unit_line("quantt-secret-thing.service", result="exit-code", status=9)],
               status=json.dumps({"gateway": {"logged_in": False, "why": secret, "at": NOW.isoformat()},
                                  "last_verify": {"session_date": th.D0.isoformat(), "ok": False, "reason": secret}}))
    out = ps.write(rec, tmp_path)
    for name in ("status.json", "index.html"):
        text = (out / name).read_text()
        for word in (*secret.split(), "secret-thing", "100,000", "100000", "243", "bp", "/home", "$"):
            assert word not in text, (name, word)
    assert rec["overall"] == "attention" and rec["broker_login"] == "no" and rec["other_jobs_not_well"] == 1
    assert rec["last_session"]["books"]["cef"]["sent"] == "no" and rec["next_session"]["planned"]["c4"] != "yes"


def every_place(node, at=()):
    for k, v in node.items():
        yield from every_place(v, (*at, k)) if isinstance(v, dict) else [(*at, k)]


@pytest.mark.parametrize("place", list(every_place(ps.SHAPE)))
def test_no_field_takes_free_text_or_an_amount(place):
    for bad in ("U1234567", "refused: 12 orders", 123456.78, 100000, ["x"], {"x": 1}, True, "2026-12-02\n"):
        rec = copy.deepcopy(made())
        node = rec
        for k in place[:-1]:
            node = node[k]
        node[place[-1]] = bad
        assert ps.problems(rec), (place, bad)


def test_a_new_field_anywhere_refuses_the_write_and_leaves_the_old_page(tmp_path):
    ps.write(made(), tmp_path)
    before = (tmp_path / "status" / "status.json").read_text()
    for put in (lambda r: r.update(equity=1), lambda r: r["jobs"].update({"quantt-x": "on_time"}),
                lambda r: r["last_session"]["books"]["cef"].update(orders=3), lambda r: r.pop("sending")):
        rec = made(NOW + dt.timedelta(minutes=5))
        put(rec)
        with pytest.raises(ps.StatusError) as e:
            ps.write(rec, tmp_path)
        assert "equity" not in str(e.value) and "quantt-x" not in str(e.value)
    assert (tmp_path / "status" / "status.json").read_text() == before


def test_an_old_page_is_a_fault_whatever_it_says():
    text = json.dumps(made())
    assert ps.judge(text, NOW + dt.timedelta(minutes=45))[0] == 0
    assert ps.judge(text, NOW + dt.timedelta(minutes=46))[0] == 2
    assert ps.judge(text, NOW - dt.timedelta(minutes=30))[0] == 2           # written in the future: a wrong clock
    assert ps.judge("<html>Temporarily unavailable</html>", NOW)[0] == 2
    assert ps.judge(json.dumps({"overall": "ok"}), NOW)[0] == 2


def test_sending_off_asks_for_attention_although_the_board_only_watches():
    rec = made(flags=[*(f"{b} armed no-halt" for b in hb.BOOKS), "twin no-auto-armed no-halt"])
    assert rec["sending"] == "off" and rec["overall"] == "attention"
    code, line = ps.judge(json.dumps(rec), NOW)
    assert code == 1 and "sending off" in line
    assert made(flags=["cef armed no-halt"])["sending"] == "unknown"


@pytest.mark.parametrize("age, word", [(30, "on_time"), (46, "late"), (None, "unknown")])
def test_the_sites_own_job_is_judged_by_its_last_build(age, word):
    rec = made(site_age=age)
    assert rec["jobs"]["quantt-site"] == word and (rec["overall"] == "ok") == (word == "on_time")


def test_the_coming_session_says_sent_before_its_verify_and_no_after_the_close():
    assert made(th.t(th.D1, 15, 50), d1_started=True)["next_session"]["sent"] == "yes"
    assert made(th.t(th.D1, 15, 20))["next_session"]["sent"] == "waiting"
    assert made(th.t(th.D1, 16, 20))["next_session"]["sent"] == "no"


def test_a_day_with_nothing_to_change_is_not_a_day_that_failed_to_send():
    rec = made(th.t(th.D1, 16, 20), extra=[th.section(f"twin_done_{th.D1}", "yes")])
    assert rec["next_session"]["sent"] == "none" and "Nothing to send" in ps.page(rec) and ps.problems(rec) == []


def test_an_early_close_is_the_days_real_close():
    day, at = dt.date(2026, 11, 27), lambda h, m: th.t(dt.date(2026, 11, 27), h, m)
    board = {"d1": day.isoformat()}
    assert [ps.sent_next(board, {"units": ""}, at(*t)) for t in ((12, 50), (13, 5))] == ["waiting", "no"]
    assert ps.sent_next({**board, "d1": "2031-03-03"}, {"units": ""}, at(13, 5)) == "unknown"       # no early-close list for that year


def _none_filled():
    v = json.loads(th.verify())
    v["scores"]["cef"] = {"full": 0, "orders": 2, "bp": None}
    return json.dumps(v)


@pytest.mark.parametrize("kw", [
    dict(now=th.t(th.D1, 16, 20)),                                                         # the session closed and nothing went
    dict(flags=["cef no-auto-armed no-halt", *(f"{b} armed no-halt" for b in ("c4", "events", "twin"))]),
    dict(twin_verify=_none_filled()),
])
def test_orders_that_did_not_go_never_read_as_well(kw):
    """Review of 009aa87f: "All well" stood above "Orders sent: No"."""
    rec = made(**kw)
    assert rec["overall"] == "attention" and ps.judge(json.dumps(rec), kw.get("now", NOW))[0] == 1


def test_a_release_that_is_not_a_tag_is_something_to_look_at():
    rec = made(clones=CLONES.replace("release-20261201-1", "main-dirty", 1))
    assert rec["releases"]["books"] is None and rec["overall"] != "ok"
    assert "books release not read as a tag" in ps.judge(json.dumps(rec), NOW)[1]


def test_a_record_the_board_cannot_read_is_named_by_type_only(monkeypatch, tmp_path, capsys):
    def broken(*a, **k):
        raise KeyError("U1234567")
    monkeypatch.setattr(ps, "record", broken)
    assert ps.main(["write", "--out", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert "KeyError" in err and "U1234567" not in err and not list(tmp_path.iterdir())


def test_a_missed_job_is_late_and_named():
    timers = {"quantt-cef-collect.timer": th.timer_block("quantt-cef-collect.timer", th.HOURLY, th.stamp(NOW - dt.timedelta(hours=5)))}
    rec = made(timers=timers, units=[th.unit_line("quantt-cef-collect.service", exited=th.stamp(NOW - dt.timedelta(hours=5)))])
    assert rec["jobs"]["quantt-cef-collect"] == "late"
    assert "quantt-cef-collect late" in ps.judge(json.dumps(rec), NOW)[1]


def test_an_always_on_job_that_is_not_there_is_not_well(monkeypatch):
    monkeypatch.setattr(ps, "JOBS", (*ps.JOBS, "quantt-gone"))
    rec = made()
    assert rec["jobs"]["quantt-gone"] == "unknown" and rec["overall"] == "attention"


def test_every_board_verdict_has_a_word():
    verdicts = {hb.PASS, hb.WATCH, hb.FAIL, hb.PENDING, hb.ROUTINE, hb.KNOWN_V, hb.OK, hb.UNMEASURED, hb.MISSED}
    assert set(ps.ANSWER) == set(ps.JOB) == verdicts
    assert set(ps.ANSWERS) | set(ps.JOB_STATES) | set(ps.SENDING) | set(ps.OVERALL) | set(ps.SENT) == set(ps.WORDS)
    for table in (ps.ANSWER, ps.JOB):
        assert not {table[v] for v in hb.BAD} & {*ps.GOOD, *ps.QUIET}


def test_the_sudo_stand_in_runs_the_boards_commands_as_this_user(tmp_path):
    # Real sh, no real sudo: the three forms the board's script uses.
    (tmp_path / "f").write_text("hello\n")
    script = f"""sudo -n cat {tmp_path}/f
sudo -n -u "$(sudo -n id -un)" echo as-me
sudo -n sh -c 'cd {tmp_path} && printf "%s\\n" "$(test -e f && echo there)"'
if sudo -n test -r {tmp_path}/none; then echo bad; else echo absent; fi
echo {dp.DONE}
"""
    assert ps.read_here(script, run=subprocess.run).split() == ["hello", "as-me", "there", "absent", dp.DONE]


def test_a_cut_reply_writes_nothing_and_says_nothing_of_the_script():
    cut = lambda *a, **k: subprocess.CompletedProcess(a, 1, "half", "secret")
    with pytest.raises(ps.StatusError) as e:
        ps.read_here("echo x", run=cut)
    assert "secret" not in str(e.value)
    with pytest.raises(ps.StatusError, match="netguard"):
        ps.read_here("echo x")


def test_the_unit_writes_the_status_first_and_never_stops_the_site_for_it():
    sh = (Path(__file__).resolve().parents[2] / "dashboard/deploy/install_site_vm.sh").read_text()
    steps = re.findall(r"^ExecStart=(-?)\$\{PY\} -B -m (\S+)", sh, re.M)
    assert steps == [("-", "ops.public_status"), ("", "dashboard.export"), ("", "dashboard.site")]
    assert 'SITE_ROOT="/srv/quantt-site"' in sh
    caddy = (Path(__file__).resolve().parents[2] / "dashboard/deploy/Caddyfile.tmpl").read_text()
    assert "@status path /status /status/*" in caddy and "root @status /srv/quantt-site\n" in caddy
