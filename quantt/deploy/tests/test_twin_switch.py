"""The job that may turn the twin's PAPER sending on and off by itself (docs/RUNBOOK.md 9.11): the switch
(twin_switch.py), the switch-off (twin_send_off.sh) and their installer. No root, no systemd, no broker: a small
stand-in keeps the send's unit as systemd would, and the switch-off script is really run against it.

THE CASES THE DESIGN ASKS FOR are all here by name: an old GO, a wrong tag, a changed list, a NO-GO after a GO, two
GOs, a halt, a clock change, an early close, a restart at 15:25, a live port."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
VM = REPO / "quantt/deploy/vm"
OFF = VM / "twin_send_off.sh"
INSTALL = REPO / "quantt/deploy/install_twin_switch.sh"
NEW_FILES = (VM / "twin_switch.py", OFF, INSTALL, REPO / "ops/twin/switch.json")
_spec = importlib.util.spec_from_file_location("twin_switch", VM / "twin_switch.py")
S = importlib.util.module_from_spec(_spec)
sys.modules["twin_switch"] = S                   # dataclasses looks the module up there
_spec.loader.exec_module(S)

DAY = dt.date(2027, 1, 8)                       # a Friday, 16:00 close
SHA, OTHER = "a" * 64, "b" * 64
COMMIT, TAG = "c" * 40, "release-20270107-1"
FAKE_ID = "DU0000001"                           # made up, paper shape


def ny(h, m, s=0, day=DAY):
    return dt.datetime.combine(day, dt.time(h, m, s), tzinfo=S.NY)


def go(verdict="GO", sha=SHA, at="12:30:00", **kw):
    f = {"verdict": verdict, "book": "twin", "session": str(DAY), "tag": TAG, "commit": COMMIT, "plan_sha": sha,
         "approved_at": f"{DAY}T{at}-05:00", **kw}
    return "\n".join(f"{k}: {v}" for k, v in f.items()) + "\n\n1. Paper: port read.\n"


class World:
    """The machine: the unit on disk, what systemd has loaded, git, the dry send, the approve command."""

    def __init__(self, tmp: Path, mode="act"):
        self.tmp, self.calls = tmp, []
        self.time = ny(13, 0, 5)
        (tmp / "bin").mkdir()
        (tmp / "state/approvals").mkdir(parents=True)
        os.chmod(tmp / "state/approvals", 0o700)
        self.unit = tmp / "units" / S.SEND
        self.unit.parent.mkdir()
        self.env = {"QUANTT_IBKR_HOST": "127.0.0.1", "QUANTT_IBKR_PORT": "4002", "QUANTT_STATE_DIR": S.TWIN_STATE,
                    "QUANTT_BOOKS_CLONE": S.BOOKS_CLONE}
        self.dir, self.cmd, self.extra = tmp / "tree", f"{tmp}/py -B -m quantt.twin send", ""
        self.write_unit("1")
        (tmp / "ibkr.env").write_text(f"QUANTT_IBKR_ACCOUNT={FAKE_ID}\n")
        (tmp / "bin/switch.json").write_text(json.dumps({"mode": mode, "ruling": "2027-01-06" if mode == "act" else None}))
        self.loaded = self.unit.read_text()
        self.reloads_work, self.dropins = True, ""
        self.list_sha, self.refusals, self.close, self.dry_exit = SHA, ["dry_run"], "16:00", 10
        (tmp / "bin/ask.json").write_text(json.dumps({"max_orders": 220}))
        self.orders = "2 MOC order(s), est. $4,321 traded\n"
        self.their_clock, self.approved, self.on_list, self.on_approve, self.shown = None, [], None, None, lambda text: text
        self.head, self.tags, self.status = COMMIT, [TAG], ""
        self.approve(go())
        self.m = S.Machine(tree=tmp / "tree", python=tmp / "py", unit=self.unit, person_off=tmp / "PERSON_SAYS_OFF",
                           state=tmp / "state", record=tmp / "record", account_file=tmp / "ibkr.env", bin=tmp / "bin",
                           owner=os.getuid(), run=self.run, now=lambda: self.time)

    def write_unit(self, dry):
        self.unit.write_text("[Service]\nType=oneshot\n" + f"Environment=DRY_RUN={dry}\n"
                             + "".join(f"Environment={k}={v}\n" for k, v in self.env.items()))

    def approve(self, text, n=1):
        p = self.tmp / "state/approvals" / (f"{DAY}_twin.md" if n == 1 else f"{DAY}_twin_{n}.md")
        p.write_text(text)
        os.chmod(p, 0o600)

    def loaded_env(self):
        return " ".join(ln.split("=", 1)[1] for ln in self.loaded.splitlines() if ln.startswith("Environment="))

    @property
    def sending(self):
        return "DRY_RUN=0" in self.loaded or "DRY_RUN=0" in self.unit.read_text()

    def dry_text(self):
        t = (self.their_clock or self.time).astimezone(S.NY)
        return (f"twin dry {DAY} (as-of 2027-01-07), clock {t:%Y-%m-%d %H:%M:%S} ET, close {self.close}\n"
                f"{self.orders}plan_sha {self.list_sha}\n" + "".join(f"  REFUSED [{g}] words\n" for g in self.refusals)
                + "DRY (--dry): nothing was transmitted, and nothing can be from this mode\nexit 10 DRY\n")

    def run(self, cmd, capture_output, text, timeout):
        cmd = [str(c) for c in cmd]
        self.calls.append(cmd)
        done = lambda out="", rc=0: subprocess.CompletedProcess(cmd, rc, out, "")   # noqa: E731
        if cmd[:2] == ["systemctl", "show"]:
            stale = self.loaded != self.unit.read_text()
            return done(self.shown(f"Environment={self.loaded_env()}\nDropInPaths={self.dropins}\nNeedDaemonReload="
                        f"{'yes' if stale else 'no'}\nFragmentPath={self.unit}\nWorkingDirectory={self.dir}\nUser=quantt\n"
                        f"EnvironmentFiles={self.tmp}/ibkr.env (ignore_errors=no)\n"
                        f"ExecStart={{ path={self.tmp}/py ; argv[]={self.cmd} ; ignore_errors=no ; pid=0 }}\n{self.extra}"
                        + "".join(f"{ln.split('=', 1)[0]}={{ path=/x ; argv[]={ln.split('=', 1)[1]} ; }}\n"
                                  for ln in self.loaded.splitlines() if ln.startswith("Exec"))))
        if cmd == ["systemctl", "daemon-reload"]:
            if self.reloads_work:
                self.loaded = self.unit.read_text()
            return done()
        if "git" in cmd:
            return done({"status": self.status, "rev-parse": self.head, "tag": "\n".join(self.tags)}[cmd[cmd.index("-C") + 2]])
        if cmd[1].endswith("run_twin.sh") and "send" in cmd:
            assert cmd[-2:] == ["send", "--dry"]
            if self.on_list:
                self.on_list()
            return done(self.dry_text(), self.dry_exit)
        if cmd[1].endswith("run_twin.sh") and "approve" in cmd:
            self.approved.append(cmd[-1])
            if self.on_approve:
                self.on_approve()
            return done()
        if cmd[1].endswith("twin_send_off.sh"):
            r = off(self, cmd[cmd.index("--why") + 1])
            return done("", r.returncode)
        raise AssertionError(cmd)

    def go(self, h=13, m=0, s=5):
        self.time = ny(h, m, s)
        return S.switch(self.m)


def off(w: World, why: str):
    """The real switch-off script, with a `systemctl` that keeps `loaded` in a file."""
    b = w.tmp / "stub"
    b.mkdir(exist_ok=True)
    (w.tmp / "loaded").write_text(w.loaded)
    reload_ = f"cp '{w.unit}' '{w.tmp}/loaded'" if w.reloads_work else ":"
    (b / "systemctl").write_text(f"""#!/bin/sh
echo "$*" >> '{w.tmp}/systemctl.log'
case "$1" in
  show) printf 'Environment='; sed -n 's/^Environment=//p' '{w.tmp}/loaded' | tr '\\n' ' '; echo ;;
  daemon-reload) {reload_} ;;
esac
""")
    os.chmod(b / "systemctl", 0o755)
    r = subprocess.run(["sh", str(OFF), "--why", why, "--unit-dir", str(w.unit.parent), "--state", str(w.tmp / "state"),
                        "--record", str(w.tmp / "record"), "--env-file", str(w.tmp / "ibkr.env")], capture_output=True, text=True,
                       env={"PATH": f"{b}:{os.environ['PATH']}"})
    w.loaded = (w.tmp / "loaded").read_text()
    return r


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def stays_off(w, line, *words):
    assert line["result"] == "OFF" and not w.sending, line
    assert any(all(x in y for x in words) for y in line["why"]), line["why"]


# ---------------------------------------------------------------- it turns on, for exactly one list

def test_every_check_passing_turns_sending_on_and_approves_that_list_first(w):
    line = w.go()
    assert line["result"] == "ON" and line["why"] == [] and w.sending and w.approved == [SHA]
    names = [" ".join(c) for c in w.calls]
    assert next(i for i, c in enumerate(names) if " approve " in c) < names.index("systemctl daemon-reload")
    assert w.unit.stat().st_mode & 0o777 == 0o644
    assert w.unit.read_text().count("DRY_RUN") == 1
    assert w.go(14)["result"] == "ON" and w.go(15, 24)["result"] == "ON"


def test_it_ships_acting_only_with_a_ruling_that_is_recorded():
    d = json.loads((REPO / "ops/twin/switch.json").read_text())
    assert S.settings(REPO / "ops/twin/switch.json") == "act"
    assert f"### Team lead, {d['ruling']} — the machine switches paper sending on by itself" in (REPO / "docs/SYSTEM.md").read_text()


def test_in_mode_record_it_only_writes_down_what_it_would_have_done(tmp_path):
    w = World(tmp_path, mode="record")
    before = w.unit.read_text()
    assert w.go()["result"] == "WOULD-TURN-ON"
    w.list_sha = OTHER
    assert w.go(15, 24)["result"] == "WOULD-STAY-OFF"
    assert w.unit.read_text() == before and w.approved == [] and not (tmp_path / "state/on.json").exists()
    assert not any("daemon-reload" in c or "twin_send_off.sh" in " ".join(c) for c in w.calls)
    lines = [json.loads(x) for x in (tmp_path / "record").read_text().splitlines()]
    assert [x["mode"] for x in lines] == ["record"] * 2 and lines[1]["why"]


def test_in_record_mode_a_send_a_person_armed_is_left_on(tmp_path):
    w = World(tmp_path, mode="record")
    w.write_unit("0"); w.loaded = w.unit.read_text()
    w.approve(go("NO-GO"))
    assert w.go()["result"] == "WOULD-STAY-OFF" and w.sending


@pytest.mark.parametrize("d", [{"mode": "act", "ruling": None}, {"mode": "on", "ruling": "2027-01-06"}, {},
                               {"mode": "act", "ruling": "yes"}])
def test_a_setting_that_is_not_one_stops_the_job(w, d):
    (w.tmp / "bin/switch.json").write_text(json.dumps(d))
    with pytest.raises(S.Refused):
        w.go()
    assert not w.sending


# ---------------------------------------------------------------- the design's cases

def test_an_old_go_does_nothing(w):
    p = w.tmp / "state/approvals"
    (p / f"{DAY}_twin.md").rename(p / "2027-01-07_twin.md")
    stays_off(w, w.go(), "no approval for")
    w.approve(go(session="2027-01-07"))                                    # yesterday's words under today's name
    stays_off(w, w.go(14), "not the twin on")


def test_the_wrong_tag_the_wrong_commit_and_an_edited_clone(w):
    w.tags = ["release-20270106-1"]
    stays_off(w, w.go(), "approved tag")
    w.tags, w.head = [TAG], "d" * 40
    stays_off(w, w.go(), "installed commit")
    w.head, w.status = COMMIT, " M quantt/twin/run.py"
    stays_off(w, w.go(), "local changes")


def test_a_list_changed_at_1520_turns_sending_off_again(w):
    assert w.go()["result"] == "ON"
    w.list_sha = OTHER
    stays_off(w, w.go(15, 24), "not the approved one")


def test_a_new_go_for_the_changed_list_turns_it_on(w):
    w.go()
    w.list_sha = OTHER
    w.approve(go(sha=OTHER, at="15:22:00"), 2)
    assert w.go(15, 24)["result"] == "ON" and w.approved == [SHA, OTHER]


def test_a_no_go_after_a_go_turns_it_off(w):
    w.go()
    w.approve(go("NO-GO", at="13:30:00"), 2)
    stays_off(w, w.go(14), "_twin_2.md says NO-GO")


def test_one_no_go_ends_the_day_whoever_files_a_go_after_it(w):
    """The team lead's terminal, 2027-01-02: a GO filed by hand after a NO-GO turned sending on."""
    w.approve(go("NO-GO"))
    w.approve(go(at="12:50:00"), 2)
    stays_off(w, w.go(), "_twin.md says NO-GO")
    assert w.approved == []


def test_sending_that_is_on_goes_off_at_a_no_go_followed_by_a_go(w):
    assert w.go()["result"] == "ON" and w.sending
    w.approve(go("NO-GO", at="13:30:00"), 2)
    w.approve(go(at="13:40:00"), 3)
    stays_off(w, w.go(14), "_twin_2.md says NO-GO")


def test_a_no_go_that_takes_an_earlier_files_place_while_the_job_runs(w):
    """The latest file is still the GO that was judged, so its name alone does not show it."""
    w.approve(go(at="12:50:00"), 2)
    w.on_approve = lambda: w.approve(go("NO-GO"))
    stays_off(w, w.go(), "_twin.md says NO-GO")
    assert ["systemctl", "daemon-reload"] not in w.calls


def test_the_limit_counts_for_a_go_filed_by_hand_too(w):
    """The same terminal: a GO filed by hand for 261 orders turned sending on."""
    w.orders = "220 MOC order(s), est. $1,234,567 traded\n"
    line = w.go()
    assert line["result"] == "ON" and line["orders"] == 220
    w.orders = "221 MOC order(s), est. $1,234,567 traded\n"              # and sending that is on goes off
    stays_off(w, w.go(14), "221 orders, more than the 220")


@pytest.mark.parametrize("orders", ["", "about 2 MOC order(s), est. $1\n", "2 MOC order(s), est. $1\n2 MOC order(s), est. $1\n"])
def test_a_count_that_cannot_be_read_means_off(w, orders):
    w.orders = orders
    stays_off(w, w.go(), "does not say once how many orders")


@pytest.mark.parametrize("setting", [{}, {"max_orders": None}, {"max_orders": "220"}, {"max_orders": True}, {"max_orders": 0}, {"max_orders": 220.0}])
def test_a_limit_that_cannot_be_read_means_off(w, setting):
    (w.tmp / "bin/ask.json").write_text(json.dumps(setting))
    stays_off(w, w.go(), "no max_orders")


def test_no_limit_file_means_off(w):
    (w.tmp / "bin/ask.json").unlink()
    stays_off(w, w.go(), "FileNotFoundError")


def test_the_count_is_the_line_the_dry_send_prints(w):
    """Its real words, and each leg of a change of side is one."""
    from quantt.twin.combine import TwinOrder, order_table
    legs = [TwinOrder("PDI", "sell", 5, "a", 5, 0, 20.0, 1), TwinOrder("PDI", "sell", 7, "b", 0, -7, 20.0, 2)]
    assert S.check_size(w.m, order_table(legs)) == 2 and S.check_size(w.m, order_table([])) == 0
    assert json.loads((REPO / "ops/twin/ask.json").read_text())["max_orders"] == 220


def test_the_install_gives_root_its_own_copy_of_the_limit_with_the_switch():
    text = INSTALL.read_text()
    on = text[text.index("install_on() {"):text.index("install_ask() {")]
    assert '"${TREE}/ops/twin/ask.json" "${BIN}/ask.json"' in on


# ---------------------------------------------------------------- every look that is taken again while turning on

def test_a_stop_file_made_as_the_list_is_approved_is_read_before_sending_goes_on(w):
    w.on_approve = lambda: w.m.person_off.write_text("")
    stays_off(w, w.go(), "a person says off")
    assert w.approved == [SHA] and ["systemctl", "daemon-reload"] not in w.calls


def test_the_clock_is_read_again_after_the_approval(w):
    def late():
        w.time = ny(15, 28)
    w.on_approve = late
    stays_off(w, w.go(15, 24), "is not a time to turn sending on")
    assert ["systemctl", "daemon-reload"] not in w.calls


def test_a_unit_with_two_settings_is_not_rewritten(w):
    w.on_approve = lambda: w.unit.write_text(w.unit.read_text() + "Environment=DRY_RUN=1\n")
    stays_off(w, w.go(), "exactly one DRY_RUN=1")


@pytest.mark.parametrize("edit,why", [
    (lambda t: t.replace("DRY_RUN=0", "DRY_RUN=1"), "has not loaded DRY_RUN=0"),
    (lambda t: t.replace("DropInPaths=", "DropInPaths=/etc/x.conf"), "not the installed file alone"),
    (lambda t: t.replace("QUANTT_IBKR_PORT=4002", "QUANTT_IBKR_PORT=4001"), "paper port"),
    (lambda t: t.replace("/ibkr.env (", "/other.env ("), "does not come from the one file")])
def test_what_systemd_has_loaded_is_read_again_at_the_end(w, edit, why):
    """Right before and wrong after the change: on a first look alone it would be reported ON."""
    w.shown = lambda text: edit(text) if "DRY_RUN=0" in text else text
    stays_off(w, w.go(), why)


def test_another_account_file_refuses_at_the_first_look(w):
    w.shown = lambda text: text.replace("/ibkr.env (", "/other.env (")
    stays_off(w, w.go(), "does not come from the one file")
    assert w.approved == []


@pytest.mark.parametrize("result,code", [("NOT-SHOWN-OFF", 1), ("OFF", 0), ("ON", 0)])
def test_the_job_fails_when_off_cannot_be_shown(monkeypatch, tmp_path, result, code):
    monkeypatch.setattr(S, "switch", lambda m: {"result": result})
    assert S.main(["--tree", str(tmp_path), "--python", str(tmp_path / "py")]) == code


def test_two_gos_the_latest_counts_and_a_doubtful_order_refuses(w):
    w.approve(go(sha=OTHER, at="12:50:00"), 2)
    stays_off(w, w.go(), "not the approved one")                           # the first one's list is no longer allowed
    w.approve(go(at="12:20:00"), 2)
    stays_off(w, w.go(), "order of their numbers")
    w.approve(go(at="12:50:00"), 2)
    assert w.go()["result"] == "ON"
    (w.tmp / "state/approvals" / f"{DAY}_twin_2.md").rename(w.tmp / "state/approvals" / f"{DAY}_twin_3.md")
    stays_off(w, w.go(14), "is missing")


@pytest.mark.parametrize("name", ["_twin_1.md", "_twin_02.md", "_twin.md.new", "_twin_2 .md", "_twin-2.md"])
def test_a_name_an_approval_does_not_have_refuses(w, name):
    (w.tmp / "state/approvals" / f"{DAY}{name}").write_text(go("NO-GO"))
    stays_off(w, w.go(), "not a name")


@pytest.mark.parametrize("gate", ["halt", "ledger", "buying_power", "no_set_in_auction", "staging", "contracts", "new_gate"])
def test_a_halt_or_any_other_refusal_of_the_send_itself(w, gate):
    w.go()
    w.refusals = ["dry_run", gate]
    stays_off(w, w.go(14), "send itself would refuse", gate)


def test_a_dry_send_that_did_not_finish_or_reads_differently(w):
    w.dry_exit = 11
    stays_off(w, w.go(), "exit 11")
    w.dry_exit = 10
    w.dry_text = lambda: "2027-01-08 is not a trading day; nothing to send\n"
    stays_off(w, w.go(), "not in the form")


def test_a_clock_that_was_changed(w):
    w.their_clock = ny(12, 0, 5)
    stays_off(w, w.go(), "clock")
    w.their_clock = ny(13, 5)
    stays_off(w, w.go(), "clock")
    w.their_clock = None
    w.approve(go(at="13:01:00"))
    stays_off(w, w.go(), "dated after now")


@pytest.mark.parametrize("when", [(12, 30), (15, 28), (15, 40), (3, 0)])
def test_at_no_other_time(w, when):
    stays_off(w, w.go(*when), "not a time")
    assert not any("send" in c for c in w.calls)


def test_a_weekend(w):
    w.time = ny(13, 0, day=dt.date(2027, 1, 9))
    stays_off(w, S.switch(w.m), "Saturday")


def test_the_window_is_new_york_in_summer_and_winter():
    for d in (dt.date(2027, 3, 12), dt.date(2027, 3, 15), dt.date(2027, 11, 5), dt.date(2027, 11, 8)):
        assert S.check_clock(ny(15, 24, day=d).astimezone(dt.timezone.utc)) == d


def test_an_early_close_is_not_covered(w):
    w.close = "13:00"
    stays_off(w, w.go(13, 0), "closes at 13:00")


def test_a_restart_at_1525_leaves_sending_off(w):
    """The machine comes back with DRY_RUN=0 on disk; the start-up unit runs before the send's timer may start
    (test_the_units_...), and no later run of the switch is left that day."""
    assert w.go(15, 24)["result"] == "ON"
    r = off(w, "boot")
    assert r.returncode == 0 and not w.sending and not (w.tmp / "state/on.json").exists()


@pytest.mark.parametrize("port,host", [("4001", "127.0.0.1"), ("7496", "127.0.0.1"), ("7497", "127.0.0.1"), ("", "127.0.0.1"),
                                       ("4002", "10.0.0.5")])
def test_a_live_port_or_any_port_but_the_paper_one(w, port, host):
    w.env.update(QUANTT_IBKR_HOST=host, QUANTT_IBKR_PORT=port)
    w.write_unit("0"); w.loaded = w.unit.read_text()
    stays_off(w, w.go(), "paper port")


def test_no_live_port_is_named_in_any_file_of_the_switch():
    """If this fails somebody has put a live port into the job. The switch knows one port, the paper one."""
    from quantt.broker import ibkr
    for p in NEW_FILES:
        for port in ibkr.LIVE_PORTS:
            assert str(port) not in p.read_text(), (p.name, port)
    assert int(S.PAPER_PORT) in ibkr.PAPER_PORTS and int(S.PAPER_PORT) not in ibkr.LIVE_PORTS
    assert "[0-9]" not in re.findall(r"PAPER_PORT = (.+)", (VM / "twin_switch.py").read_text())[0]


@pytest.mark.parametrize("text", ["QUANTT_IBKR_ACCOUNT=U1234567\n", "", "QUANTT_IBKR_ACCOUNT=\n",
                                  "QUANTT_IBKR_ACCOUNT=DU0000001\nQUANTT_IBKR_ACCOUNT=U1234567\n",
                                  "QUANTT_IBKR_ACCOUNT=DU0000001\n  QUANTT_IBKR_ACCOUNT=U1234567\n",
                                  "QUANTT_IBKR_ACCOUNT=DU0000001\nQUANTT_IBKR_PORT=7497\n",
                                  "# a note\nQUANTT_IBKR_ACCOUNT=DU0000001\n"])
def test_an_account_that_is_not_one_paper_account_and_it_is_never_shown(w, text):
    (w.tmp / "ibkr.env").write_text(text)
    line = w.go()
    stays_off(w, line, "not one paper account")
    assert "U1234567" not in json.dumps(line) + (w.tmp / "record").read_text()


# ---------------------------------------------------------------- a person's stop always wins

def test_the_stop_file_wins_over_everything(w):
    w.go()
    os.symlink("/nowhere", w.m.person_off)                                 # even a link to nothing
    stays_off(w, w.go(14), "a person says off")
    os.unlink(w.m.person_off)
    assert w.go(15, 24)["result"] == "ON"                                  # a person took it away


def test_a_stop_file_made_while_the_job_runs(w):
    w.on_list = lambda: w.m.person_off.write_text("")                      # after the first look at it
    stays_off(w, w.go(), "a person says off")
    os.unlink(w.m.person_off)
    w.on_list, run = None, w.m.run

    def late(cmd, **kw):                                                   # as systemd loads DRY_RUN=0
        r = run(cmd, **kw)
        if cmd == ["systemctl", "daemon-reload"] and "DRY_RUN=0" in w.loaded:
            w.m.person_off.write_text("")
        return r
    w.m.run = late
    stays_off(w, w.go(14), "a person says off")


def test_a_decision_that_arrives_while_the_job_runs(w):
    w.on_list = lambda: w.approve(go("NO-GO", at="13:00:01"), 2)
    stays_off(w, w.go(), "newer decision")


@pytest.mark.parametrize("already", [False, True])
def test_sending_set_to_1_by_hand_after_the_job_turned_it_on_stays_off_today(w, already):
    if already:
        w.write_unit("0"); w.loaded = w.unit.read_text()
    """The review of ee510fa6: 14:00 stayed off and forgot why, so 15:24 turned sending on again."""
    w.go()
    w.write_unit("1"); w.loaded = w.unit.read_text()
    stays_off(w, w.go(14), "somebody has turned it off")
    stays_off(w, w.go(15, 24), "somebody has turned it off")


@pytest.mark.parametrize("how", ["edited and not loaded", "the switch-off run by hand", "the installer run again"])
def test_every_other_way_a_person_turns_it_off_holds_that_day_too(w, how):
    w.go()
    if how == "the switch-off run by hand":
        assert off(w, "person").returncode == 0
    else:
        w.write_unit("1")
        if how == "the installer run again":
            w.loaded = w.unit.read_text()
    assert w.go(14)["result"] == "OFF" and not w.sending
    stays_off(w, w.go(15, 24), "somebody has turned it off")


def test_an_off_of_our_own_does_not_block_the_rest_of_the_day_and_a_new_day_is_free(w):
    w.go()
    w.refusals = ["dry_run", "gateway"]
    stays_off(w, w.go(14), "gateway")
    w.refusals = ["dry_run"]
    assert w.go(15, 24)["result"] == "ON"
    w.write_unit("1"); w.loaded = w.unit.read_text()
    note = json.loads((w.tmp / "state/on.json").read_text())
    (w.tmp / "state/on.json").write_text(json.dumps({**note, "session": "2027-01-07"}))      # yesterday's
    assert w.go(15, 24)["result"] == "ON"


def test_nothing_of_ours_removes_the_stop_file_and_one_path_names_it():
    from quantt.twin import config
    assert S.PERSON_OFF == config.PERSON_OFF
    assert 'STOP_DIR="/etc/quantt-twin"' in INSTALL.read_text()
    for p in NEW_FILES:
        t = p.read_text()
        for ln in t.splitlines():
            ln = ln.replace("only a person removes it, and nothing here ever does", "")
            if "person_off" in ln.lower() or "STOP_DIR" in ln or "PERSON_SAYS_OFF" in ln:
                assert not re.search(r"unlink|remove|\brm\b|replace\(|rename|write", ln), (p.name, ln)


def test_a_file_that_cannot_be_looked_for_is_not_absent(w, monkeypatch):
    monkeypatch.setattr(S.os, "lstat", lambda p: (_ for _ in ()).throw(PermissionError()))
    stays_off(w, w.go(), "check_person could not be done")


# ---------------------------------------------------------------- the approval's own form and owner

@pytest.mark.parametrize("text,words", [
    (go().replace("tag:", "tagg:"), "unknown"), (go() + "verdict: NO-GO\n", "more than one verdict"),
    ("verdict: NO-GO\n" + go(), "written twice"), (go("go"), "verdict"), (go("GO, if"), "verdict"),
    (go(commit="c" * 12), "full hash"), (go(sha="a" * 63), "full hash"), (go(approved_at="2027-01-08T12:30:00"), "time zone"),
    (go(approved_at="noon"), "not a time"), (go(book="events"), "not the twin"), ("# notes\n" + go(), "no verdict"), ("", "no verdict")])
def test_an_approval_not_in_the_approvers_form(w, text, words):
    w.approve(text)
    stays_off(w, w.go(), words)


def test_the_approvers_own_example_is_read():
    t = (REPO / ".claude/agents/order-approver.md").read_text()
    ex = t[t.index("```\nverdict: GO") + 4:]
    ex = ex[:ex.index("```")].replace("cef | c4 | events | twin", "twin").replace("<full hash>", COMMIT)
    ex = ex.replace("<hash of the plan or order list; one line for each>", SHA)
    a = S.parse_approval(ex, "example")
    assert a["verdict"] == "GO" and a["plan_sha"] == [SHA] and set(a) - {"at"} == set(S.FIELDS)


def test_a_file_or_folder_somebody_else_could_write(w):
    p = w.tmp / "state/approvals"
    os.chmod(p / f"{DAY}_twin.md", 0o666)
    stays_off(w, w.go(), "only root can write")
    os.chmod(p / f"{DAY}_twin.md", 0o600)
    os.chmod(p, 0o777)
    stays_off(w, w.go(), "not root's alone")
    os.chmod(p, 0o700)
    w.m.owner = os.getuid() + 1
    stays_off(w, w.go(), "not root's alone")
    w.m.owner = os.getuid()
    (p / f"{DAY}_twin.md").rename(w.tmp / "elsewhere.md")
    os.symlink(w.tmp / "elsewhere.md", p / f"{DAY}_twin.md")
    stays_off(w, w.go(), "only root can write")


# ---------------------------------------------------------------- the unit, and failures

def test_a_unit_that_is_not_the_installed_file_as_loaded(w):
    w.dropins = "/run/systemd/system/x.d/y.conf"
    stays_off(w, w.go(), "installed file alone")
    w.dropins = ""
    w.unit.write_text(w.unit.read_text() + "# edited\n")
    stays_off(w, w.go(), "installed file alone")
    w.loaded = w.unit.read_text()
    w.env["QUANTT_TWIN_STAGING"] = "1"
    w.write_unit("1"); w.loaded = w.unit.read_text()
    stays_off(w, w.go(), "staging")


@pytest.mark.parametrize("what", ["dir", "python", "state", "second command", "a command before", "second file"])
def test_a_send_that_does_not_run_what_was_checked(w, what):
    if what == "dir":
        w.dir = "/home/quantt/prod/other"
    elif what == "python":
        w.cmd = "/other/python -B -m quantt.twin send"
    elif what == "state":
        w.env["QUANTT_STATE_DIR"] = "/home/quantt/other/twin"
        w.write_unit("1"); w.loaded = w.unit.read_text()
    else:
        w.extra = {"second command": "ExecStart={ path=/x ; argv[]=/x ; }\n", "second file": "EnvironmentFiles=/x (ignore_errors=yes)\n",
                   "a command before": "ExecStartPre={ path=/x ; argv[]=/x ; }\n"}[what]
    line = w.go()
    assert line["result"] == "OFF" and not w.sending and "the send's unit" in " ".join(line["why"])


def test_a_reload_that_does_not_take_is_undone_and_said(w):
    w.reloads_work = False
    line = w.go()
    assert line["result"] == "OFF" and "DRY_RUN=0" not in w.unit.read_text() + w.loaded, line


@pytest.mark.parametrize("broken", ["ibkr.env", "state/approvals"])
def test_a_missing_piece_means_off_and_every_other_check_is_still_written_down(w, broken):
    p = w.tmp / broken
    shutil.rmtree(p) if p.is_dir() else p.unlink()
    w.refusals = ["dry_run", "halt"]
    line = w.go()
    stays_off(w, line, "could not be done: FileNotFoundError")
    stays_off(w, line, "halt")


def test_when_off_cannot_be_shown_the_job_says_so_and_fails(w, monkeypatch):
    w.write_unit("0"); w.loaded = w.unit.read_text()
    w.approve(go("NO-GO"))
    w.reloads_work = False
    line = w.go()
    assert line["result"] == "NOT-SHOWN-OFF"
    assert "stop quantt-twin-send.timer" in (w.tmp / "systemctl.log").read_text()


# ---------------------------------------------------------------- the switch-off script

def test_the_switch_off_turns_off_and_a_second_run_changes_nothing(w):
    w.go()
    r = off(w, "close")
    assert r.returncode == 0 and '"result": "OFF", "was": "0"' in r.stdout and not w.sending
    text = w.unit.read_text()
    assert '"ALREADY-OFF"' in off(w, "close").stdout and w.unit.read_text() == text
    assert [p.name for p in w.unit.parent.iterdir()] == [S.SEND]           # nothing left beside it
    assert "QUANTT_IBKR_PORT=4002" in text                                 # only DRY_RUN is touched


@pytest.mark.parametrize("line", ["Environment=DRY_RUN=0", 'Environment="DRY_RUN=0"', "Environment=A=1 DRY_RUN=0",
                                  "Environment=DRY_RUN=0\nEnvironment=DRY_RUN=0", "  Environment=DRY_RUN=off"])
def test_the_switch_off_on_any_way_of_writing_it(w, line):
    w.unit.write_text(f"[Service]\n{line}\n"); w.loaded = w.unit.read_text()
    r = off(w, "close")
    assert "DRY_RUN=0" not in w.unit.read_text() and "DRY_RUN=off" not in w.unit.read_text()
    assert r.returncode == 0 or "stop quantt-twin-send.timer" in (w.tmp / "systemctl.log").read_text()


def test_on_disk_0_and_loaded_1_is_put_right_too(w):
    w.write_unit("0")                                                      # edited, never loaded: the next reload arms it
    assert off(w, "boot").returncode == 0 and "DRY_RUN=0" not in w.unit.read_text()


def test_an_off_that_cannot_be_proved_stops_the_timer_and_fails(w):
    w.go()
    w.reloads_work = False
    r = off(w, "close")
    assert r.returncode == 1 and "TIMER-STOPPED" in r.stdout
    assert "stop quantt-twin-send.timer" in (w.tmp / "systemctl.log").read_text()


def test_the_switch_off_needs_no_record_no_state_and_no_unit(w):
    w.go()
    (w.tmp / "record").unlink(); (w.tmp / "record").mkdir()
    r = off(w, "close")
    assert r.returncode == 0 and not w.sending and "WARNING" in r.stderr
    w.unit.unlink()
    r = off(w, "boot")                                                     # gone, yet systemd still has it loaded
    assert r.returncode == 1 and "TIMER-STOPPED" in r.stdout
    w.loaded = ""
    r = off(w, "boot")
    assert r.returncode == 0 and "NO-UNIT" in r.stdout


def test_a_settings_file_that_beats_the_unit_is_not_called_off(w):
    """systemd lets ibkr.env win over the unit, so with DRY_RUN there the unit's 1 proves nothing."""
    w.go()
    (w.tmp / "ibkr.env").write_text(f"QUANTT_IBKR_ACCOUNT={FAKE_ID}\nDRY_RUN=0\n")
    r = off(w, "close")
    assert r.returncode == 1 and "TIMER-STOPPED" in r.stdout and not w.sending       # the unit's own 0 is gone too
    assert "stop quantt-twin-send.timer" in (w.tmp / "systemctl.log").read_text()


def test_the_switch_off_cannot_write_a_0():
    code = "\n".join(ln for ln in OFF.read_text().splitlines() if not ln.lstrip().startswith("#"))
    zero = [ln for ln in code.splitlines() if "DRY_RUN=0" in ln]
    assert len(zero) == 1 and "grep -q" in zero[0] and ">" not in zero[0]  # it is looked for, never written
    assert r"\11/" in code and code.count("sed 's/^\\([[:space:]]") == 1
    assert subprocess.run(["sh", str(OFF)], capture_output=True).returncode == 2


# ---------------------------------------------------------------- the units and the installer

def written(tmp_path, mode) -> dict:
    """The units as the installer's own functions write them."""
    t = INSTALL.read_text()
    fns = t[t.index("unit_file() {"):t.index("install_off() {")]
    d = tmp_path / f"u-{mode}"
    d.mkdir()
    sh = (f"set -eu\ndie() {{ echo \"$*\"; exit 2; }}\nUNIT_DIR='{d}'\nBIN=/opt/quantt-twin-switch\nLOGS=/var/log/quantt-twin\n"
          f"TREE=/t\nPY=/p\n{fns}\nwrite_off_units\nwrite_on_units {mode}\n")
    subprocess.run(["sh", "-c", sh], check=True, capture_output=True)
    return {p.name: p.read_text() for p in d.iterdir()}


def test_the_units_go_off_at_1605_at_every_start_and_after_a_failure(tmp_path):
    u = written(tmp_path, "act")
    assert "OnCalendar=Mon..Fri *-*-* 16:05:00" in u["quantt-twin-switch-off.timer"]
    boot = u["quantt-twin-switch-boot.service"]
    assert "RequiredBy=quantt-twin-send.timer" in boot and "Before=quantt-twin-send.timer quantt-twin-send.service" in boot
    assert "DefaultDependencies=no" in boot and "--why boot" in boot
    sw = u["quantt-twin-switch.service"]
    assert "OnFailure=quantt-twin-switch-failed.service" in sw and "--why failure" in u["quantt-twin-switch-failed.service"]
    times = re.findall(r"OnCalendar=Mon\.\.Fri \*-\*-\* (\d\d):(\d\d):00", u["quantt-twin-switch.timer"])
    assert times == [("13", "00"), ("14", "00"), ("15", "24")]
    limit = int(re.search(r"TimeoutStartSec=(\d+)", sw)[1])
    from quantt.twin import config
    first = 16 * 60 - config.SEND_SLOT_MIN[0]
    assert (15 * 60 + 24) * 60 + limit <= first * 60 - 60 and S.LIST_TIMEOUT_S < limit
    assert S.WINDOW[1] < dt.time(first // 60, first % 60)
    for name, t in u.items():
        assert "Persistent=true" not in t and "\nUser=" not in t and "/home/quantt" not in t, name


def test_in_record_mode_a_failure_of_the_job_changes_nothing(tmp_path):
    u = written(tmp_path, "record")
    assert not re.search(r"(?m)^OnFailure=", u["quantt-twin-switch.service"]) and "quantt-twin-switch-failed.service" not in u


def test_the_books_installer_knows_every_unit(tmp_path):
    from quantt.deploy import install_vm as iv
    assert set(written(tmp_path, "act")) == set(iv.TWIN_SWITCH_UNIT_FILES)
    listed = re.search(r'^UNITS="([^"]+)"', INSTALL.read_text(), re.M)[1].split()
    assert set(listed) == set(iv.TWIN_SWITCH_UNIT_FILES)
    t = (REPO / "quantt/deploy/install_vm.py").read_text()
    assert "| set(TWIN_SWITCH_UNIT_FILES)" in t


@pytest.mark.skipif(not shutil.which("systemd-analyze"), reason="no systemd here")
def test_systemd_accepts_the_units_and_finds_no_loop(tmp_path):
    u = written(tmp_path, "act")
    d = tmp_path / "root"
    d.mkdir()
    for n, t in u.items():
        (d / n).write_text(re.sub(r"(?m)^ExecStart=.*$", "ExecStart=/bin/true", t))
    (d / S.SEND).write_text("[Service]\nType=oneshot\nExecStart=/bin/true\n")
    (d / "quantt-twin-send.timer").write_text("[Unit]\nRequires=quantt-twin-switch-boot.service\n[Timer]\n"
                                              "OnCalendar=Mon..Fri *-*-* 15:30:00\n[Install]\nWantedBy=timers.target\n")
    r = subprocess.run(["systemd-analyze", "verify", "--man=no", *[str(p) for p in d.iterdir()]], capture_output=True, text=True)
    ours = [ln for ln in (r.stdout + r.stderr).splitlines() if "quantt" in ln or "cycle" in ln]
    assert not ours, ours


def test_the_installer_parses_and_puts_the_off_half_first():
    assert subprocess.run(["sh", "-n", str(INSTALL)]).returncode == 0
    t = INSTALL.read_text()
    on = t[t.index("install_on() {"):t.index("uninstall() {")]
    assert on.index("run this script with 'off' first") < on.index("write_on_units")
    assert "PERSON_OFF = " in on                                           # the installed twin obeys the stop file
    assert "DRY_RUN=0" not in t and "AUTO_ARMED" not in t


# ---------------------------------------------------------------- agreement with the code it leans on

def test_the_constants_are_the_ones_the_twin_uses():
    from quantt.broker import ibkr
    from quantt.session import run as srun
    assert S.EXIT_DRY == srun.EXIT_DRY
    assert S.PAPER_ACCOUNT.pattern.startswith(f"{ibkr.ENV_ACCOUNT}={ibkr.PAPER_ACCOUNT_PREFIX}")
    from quantt.deploy import boot_secrets
    assert S.PAPER_ACCOUNT.fullmatch(boot_secrets.render_env({ibkr.ENV_ACCOUNT: FAKE_ID}))
    from quantt.deploy import install_vm as iv
    assert S.TWIN_STATE == f"/home/{iv.SERVICE_USER}/quantt_state/twin"
    run_twin = (VM / "run_twin.sh").read_text()
    assert 'QUANTT_BOOKS_CLONE="${RUN_HOME}/prod/quantt-alpaca"' in run_twin and 'STATE="${STATE_ROOT}/twin"' in run_twin
    assert S.BOOKS_CLONE == "/home/quantt/prod/quantt-alpaca"
    t = (REPO / "quantt/deploy/install_twin_vm.sh").read_text()
    assert t.count("Environment=DRY_RUN=1\n") >= 1 and "Environment=QUANTT_IBKR_PORT=${GW_PORT}" in t
    code = (VM / "twin_switch.py").read_text()
    assert not re.search(r"(?m)^\s*(from|import) (quantt|ops)", code)        # root runs nothing of quantt's
    assert code.count('"Environment=DRY_RUN=0"') == 1                      # one place writes it
