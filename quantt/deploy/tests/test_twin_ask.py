"""The daily check without a laptop (docs/RUNBOOK.md 9.12), end to end: the machine's question, the lock, the one
private repository (a real git repository on disk), the check's own program, the sealed answer, and what the switch
then does. Openssl, git and the seal are real.

EVERY ROW OF THE DESIGN'S TABLE OF ATTACKS IS HERE."""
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

from quantt.deploy.tests.test_twin_switch import COMMIT, DAY, FAKE_ID, OTHER, INSTALL, REPO, S, TAG, VM, World, go, ny
from quantt.twin.combine import TwinOrder, order_ref, plan_sha

sys.path.insert(0, str(VM))
_spec = importlib.util.spec_from_file_location("twin_ask", VM / "twin_ask.py")
A = importlib.util.module_from_spec(_spec)
sys.modules["twin_ask"] = A
_spec.loader.exec_module(A)
import twin_seal as seal  # noqa: E402

from ops.twin import judge_packet as J  # noqa: E402


def events_strategies():
    """Every event strategy of the shipped settings on a quiet day; the first that is on holds a hedge."""
    out = {}
    for s in json.loads((REPO / J.EVENTS_FILE).read_text())["sleeves"]:
        out["events/" + s["slug"]] = {"action": "decided" if s["enabled"] else "flatten", "targets": {}, "held": {}}
    first = next(n for n, s in out.items() if s["action"] == "decided")
    out[first].update(targets={"IWM": 5}, held={"IWM": 5})
    return out


def day_packet(qty=100):
    orders = [TwinOrder("PDI", "buy", qty, order_ref(DAY, "PDI"), 10, 10 + qty, 20.0),
              TwinOrder("NAD", "sell", 40, order_ref(DAY, "NAD"), 0, -40, 12.0)]
    sha = plan_sha(orders)
    return sha, {
        "v": 1, "session": str(DAY), "asof": "2027-01-07", "clock": f"{DAY}T13:05:00-05:00", "plan_sha": sha,
        "order_type": "MOC", "tif": "DAY", "columns": J.COLUMNS,
        "orders": [[o.symbol, o.side, o.qty, o.current, o.target, o.est_price, o.leg] for o in orders],
        "holdings": {"PDI": 10, "IWM": 5}, "strategies": {
            "cef": {"action": "decided", "targets": {"PDI": 10 + qty}, "held": {"PDI": 10}},
            "c4": {"action": "decided", "targets": {"NAD": -40}, "held": {}}, **events_strategies()},
        "books": {"cef": {"status": "decided", "stands_down": True, "plan_sha": "1" * 64, "equity": 1e5, "prices": {"PDI": 20.0}, "sources": {"PDI": "plan"}},
                  "c4": {"status": "decided", "stands_down": True, "plan_sha": "2" * 64, "equity": 1e5, "prices": {"NAD": 12.0}, "sources": {"NAD": "plan"}},
                  "events": {"status": "decided", "stands_down": True, "plan_sha": "3" * 64, "equity": 1e5, "prices": {"IWM": 230.0}, "sources": {"IWM": "plan"}}},
        "set_aside": [], "announced": [], "would_refuse": ["arming", "dry_run"], "need_usd": 2480,
        "past": [{"session": "2027-01-07", "plan_sha": "7" * 64, "orders": 30, "usd": 90000, "booked": True, "agreed": True}]}


class Desk(World):
    """The machine of test_twin_switch, plus the repository and a check at the other end."""

    def __init__(self, tmp: Path, mode="call"):
        super().__init__(tmp)
        for p in (tmp / "state/approvals").iterdir():
            p.unlink()
        os.chmod(tmp / "state", 0o755)
        (tmp / "state/questions").mkdir(mode=0o700)
        (tmp / "bin/ask.json").write_text(json.dumps({"mode": mode, "ruling": "2027-01-06" if mode == "call" else None, "max_orders": 220,
                                                     "mailbox": str(tmp / "switch-mail.git")}))
        self.repo = tmp / "switch-mail.git"
        subprocess.run(["git", "init", "-q", "--bare", self.repo], check=True)
        self.secret_files(tmp)
        self.list_sha, self.day = day_packet()
        self.packet_text, self.unit_dir = None, S.BOOKS_CLONE
        self.senders_on = ["quantt-cef-session.service", "quantt-c4-session.service", "quantt-events-send.service"]     # an ordinary day
        self.time = ny(13, 5, 2)
        self.a = A.Ask(self.m, mail_key=tmp / "mail_key", known_hosts=tmp / "known_hosts",
                       mail=A.re.compile(".*switch-mail.git"))

    def secret_files(self, tmp):
        (tmp / "mail_key").write_text("key")
        os.chmod(tmp / "mail_key", 0o600)

    def sent(self):
        """The questions in the repository."""
        return subprocess.run(["git", "-C", self.repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/question-*"],
                              capture_output=True, text=True, check=True).stdout.split()

    def run(self, cmd, capture_output, text, timeout):
        cmd = [str(c) for c in cmd]
        done = lambda out="": subprocess.CompletedProcess(cmd, 0, out, "")   # noqa: E731
        if cmd[:2] == ["env", "-i"]:
            assert not any(q["secret"] in " ".join(cmd) for q in self.asked())
            return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if cmd[:2] == ["systemctl", "list-unit-files"]:
            return done("".join(f"{u} static -\n" for u in (S.SEND, "quantt-cef-pnl.service", *self.senders_on)))
        if cmd[:2] == ["systemctl", "show"] and cmd[2] != S.SEND:
            return done(f"Environment=DRY_RUN={0 if cmd[2] in self.senders_on else 1} X=1\nWorkingDirectory={self.unit_dir}\n")
        if cmd[1].endswith("run_twin.sh") and "packet" in cmd:
            assert cmd[-2:] == ["--sha", self.list_sha]
            return done(self.packet_text or "packet " + json.dumps(self.day) + "\n")
        return super().run(cmd, capture_output, text, timeout)

    def asked(self):
        return [json.loads(p.read_text()) for p in sorted((self.tmp / "state/questions").glob(f"{DAY}_*.json"))]

    def ask(self, h=13, m=5):
        self.time = ny(h, m, 2)
        return self.job("ask")

    def look(self, h=13, m=30):
        self.time = ny(h, m, 1)
        return self.job("look")

    def job(self, which):
        A.main([which], self.a)
        return json.loads((self.tmp / "record").read_text().splitlines()[-1]) if (self.tmp / "record").exists() else None

    def answer(self, verdict="GO", n=-1, h=13, m=20, monkeypatch=None, clone="there", expect=0):
        """The check at the other end, with nothing but a clone of the repository."""
        mail = self.tmp / f"{clone}{len(list(self.tmp.glob(clone + '*')))}"
        subprocess.run(["git", "clone", "-q", self.repo, mail], check=True, capture_output=True)
        q = mail.parent / f"{mail.name}.question"
        qid = self.asked()[n]["id"]
        q.write_bytes(subprocess.run(["git", "-C", self.repo, "cat-file", "blob", f"question-{qid}:question"], capture_output=True, check=True).stdout)
        rec = mail.parent / f"{mail.name}.record"
        rec.write_text("verdict words")
        got = J.main(["answer", "--mail", str(mail), "--question", str(q), "--work", str(mail) + ".work",
                      "--verdict", verdict, "--record", str(rec)], now=lambda: ny(h, m), repo=self.tag)
        assert got == expect

    def approvals(self):
        return [p.read_text().splitlines()[0] for p in sorted((self.tmp / "state/approvals").iterdir())]


@pytest.fixture()
def tag(monkeypatch):
    """The check's clone of this repository, at the tag: git's three answers."""
    real = J.git

    def git(where, *cmd, raw=False):
        if where == REPO:
            if cmd[0] == "show":
                return (REPO / cmd[1].split(":", 1)[1]).read_bytes()
            return {"rev-parse": COMMIT, "status": "", "tag": TAG}[cmd[0]]
        return real(where, *cmd, raw=raw)
    monkeypatch.setattr(J, "git", git)
    return REPO


@pytest.fixture()
def d(tmp_path, tag):
    desk = Desk(tmp_path)
    desk.tag = tag
    return desk


# ------------------------------------------------------------------- the ordinary day

def test_a_go_travels_and_the_switch_turns_on(d):
    line = d.ask()
    assert line["result"] == "ASKED" and len(d.sent()) == 1
    assert d.look(13, 10)["result"] == "WAITING" and d.approvals() == []
    d.answer("GO")
    line = d.look(13, 25)
    assert line["result"] == "FILED" and line["filed"][0]["approval"] == f"{DAY}_twin.md" and len(line["filed"][0]["record_sha256"]) == 64
    d.look(13, 55)
    assert d.go(14, 0, 1)["result"] == "ON" and d.sending
    d.look(15, 23)
    assert d.go(15, 24, 1)["result"] == "ON"
    assert d.approvals() == ["verdict: GO"]                                # filed once, however often it is seen


def test_mode_write_asks_nobody_and_needs_no_key(tmp_path, tag):
    desk = Desk(tmp_path, mode="write")
    (tmp_path / "mail_key").unlink()
    line = desk.ask()
    assert line["result"] == "WRITTEN" and desk.sent() == []
    p = json.loads((tmp_path / f"state/questions/packet_{DAY}_1.json").read_text())
    assert set(p) == J.OUTER and p["day"] == desk.day
    assert desk.job("look")["job"] == "ask"                                # look has nothing to say
    assert subprocess.run(["git", "-C", desk.repo, "for-each-ref"], capture_output=True).stdout == b""


def test_it_ships_calling_only_with_a_ruling_that_is_recorded():
    d = json.loads((REPO / "ops/twin/ask.json").read_text())
    assert A.settings(REPO / "ops/twin/ask.json") == "call"
    assert f"### Team lead, {d['ruling']} — the machine switches paper sending on by itself" in (REPO / "docs/SYSTEM.md").read_text()


@pytest.mark.parametrize("setting", [{"mode": "call", "ruling": None}, {"mode": "on", "ruling": "2027-01-06"}, {}])
def test_an_unknown_setting_refuses(d, setting):
    (d.tmp / "bin/ask.json").write_text(json.dumps(setting))
    assert d.ask()["result"] == "FAILED" and d.asked() == []


# ------------------------------------------------------------------- answers that are not genuine

def put(desk, qid, raw, force=True):
    """Somebody else who can write in the repository."""
    w = desk.tmp / f"else{len(list(desk.tmp.glob('else*')))}"
    subprocess.run(["git", "init", "-q", w], check=True)
    (w / "answer.json").write_bytes(raw)
    c = ["git", "-C", w, "-c", "user.name=x", "-c", "user.email=x@x", "-c", "commit.gpgsign=false"]
    subprocess.run([*c, "add", "."], check=True)
    subprocess.run([*c, "commit", "-qm", "x"], check=True)
    subprocess.run([*c, "push", "-qf", desk.repo, f"HEAD:refs/heads/claude/answer-{qid}"], check=True)


def current(desk, n=-1):
    return subprocess.run(["git", "-C", desk.repo, "cat-file", "blob", f"claude/answer-{desk.asked()[n]['id']}:answer.json"],
                          capture_output=True, check=True).stdout


def test_a_go_somebody_else_wrote_is_not_filed(d):
    d.ask()
    q = d.asked()[0]
    mine = seal.answer("9" * 64, q["id"], verdict="GO", answered_at=ny(13, 20).isoformat(), packet=b"x", record=b"y")
    for raw in (b"GO", b"\xff", b"[]", b"{}", mine, b"9" * 3000):
        put(d, q["id"], raw)
        assert d.look()["result"] == "REFUSED" and d.approvals() == []


def test_a_no_go_changed_to_go_is_not_filed(d):
    d.ask()
    d.answer("NO-GO")
    raw = current(d).replace(b"NO-GO", b"GO")
    put(d, d.asked()[0]["id"], raw)
    assert d.look()["why"] == ["the answer is not sealed with this question's secret"] and d.approvals() == []


@pytest.mark.parametrize("field", ["session", "tag", "commit", "plan_sha"])
def test_a_go_for_something_else_is_not_filed(d, field):
    """The packet carries all four, and its hash is in the seal: an answer about another packet is no answer."""
    d.ask()
    q = d.asked()[0]
    other = json.dumps({field: "another"}).encode()
    put(d, q["id"], seal.answer(q["secret"], q["id"], verdict="GO", answered_at=ny(13, 20).isoformat(), packet=other, record=b"y"))
    assert d.look()["why"] == ["the answer is not about this question"] and d.approvals() == []


def test_an_answer_to_one_question_is_no_answer_to_another(d):
    d.ask()
    d.answer("GO")
    first = current(d)
    d.ask(14, 5)
    put(d, d.asked()[1]["id"], first)
    assert "the answer is not sealed with this question's secret" in d.look(14, 10)["why"] and d.approvals() == []


@pytest.mark.parametrize("h,m", [(13, 4), (13, 40)])
def test_an_answer_dated_before_its_question_or_after_now_is_not_filed(d, h, m):
    d.ask()
    d.answer("GO", h=h, m=m)
    assert "dated before its question or after now" in d.look(13, 30)["why"][0] and d.approvals() == []


# ------------------------------------------------------------------- a NO-GO always wins

def test_a_no_go_after_a_go_is_filed_and_turns_sending_off(d):
    d.ask()
    d.answer("GO")
    d.look(13, 55)
    assert d.go(14, 0, 1)["result"] == "ON"
    d.answer("NO-GO", h=14, m=30)
    assert d.look(15, 23)["filed"][0]["verdict"] == "NO-GO"
    assert d.go(15, 24, 1)["result"] == "OFF" and not d.sending
    assert d.approvals() == ["verdict: GO", "verdict: NO-GO"]


def push_go(d):
    """A GO the approver's program would refuse to add: made with the real secret, on top of the branch."""
    q = d.asked()[-1]
    w = d.tmp / f"top{len(list(d.tmp.glob('top*')))}"
    subprocess.run(["git", "clone", "-q", "-b", f"claude/answer-{q['id']}", d.repo, w], check=True, capture_output=True)
    raw = seal.unlock(q["secret"], q["id"], subprocess.run(
        ["git", "-C", d.repo, "cat-file", "blob", f"question-{q['id']}:packet.locked"], capture_output=True, check=True).stdout)
    (w / "answer.json").write_bytes(seal.answer(q["secret"], q["id"], verdict="GO", answered_at=ny(13, 22).isoformat(), packet=raw, record=b"y"))
    c = ["git", "-C", w, "-c", "user.name=x", "-c", "user.email=x@x", "-c", "commit.gpgsign=false"]
    subprocess.run([*c, "commit", "-qam", "x"], check=True)
    subprocess.run([*c, "push", "-q", "origin", "HEAD"], check=True)


def test_a_no_go_covered_by_a_go_between_two_looks_still_counts(d):
    """Review of 64b74df5: only the newest answer was read."""
    d.ask()
    d.answer("NO-GO")
    d.answer("GO", m=21, expect=2)                                          # the approver's program refuses it
    push_go(d)
    d.look(13, 25)
    assert d.approvals() == ["verdict: NO-GO"] and d.go(14, 0, 1)["result"] == "OFF"


def test_go_then_no_go_then_go_turns_sending_off(d):
    d.ask()
    d.answer("GO")
    d.look(13, 55)
    assert d.go(14, 0, 1)["result"] == "ON"
    d.answer("NO-GO", m=56)
    push_go(d)
    d.look(15, 23)
    assert d.approvals() == ["verdict: GO", "verdict: NO-GO"] and d.go(15, 24, 1)["result"] == "OFF"


def test_a_genuine_no_go_counts_beside_answers_that_are_not(d):
    d.ask()
    q = d.asked()[0]
    put(d, q["id"], b"junk")
    d.answer("NO-GO")
    assert d.look()["filed"][0]["verdict"] == "NO-GO"


def test_no_go_then_go_is_never_filed_and_nothing_more_is_asked(d):
    d.ask()
    d.answer("NO-GO")
    d.look()
    push_go(d)
    d.look(13, 45)
    assert d.approvals() == ["verdict: NO-GO"]
    d.list_sha = OTHER                                                      # not even about a changed list
    assert d.ask(14, 5)["why"] == ["a NO-GO stands for today"] and len(d.sent()) == 1


def test_a_no_go_filed_by_hand_stops_the_machines_go(d):
    d.ask()
    d.answer("GO")
    d.approve(go("NO-GO", at="13:10:00"))
    line = d.look()
    assert line["result"] == "REFUSED" and "after a NO-GO" in line["why"][0] and d.approvals() == ["verdict: NO-GO"]
    assert d.ask(14, 5)["result"] == "NOT-ASKED"


def test_the_second_question_cancels_the_firsts_go_but_not_its_no_go(d):
    d.ask()
    assert d.ask(14, 5)["result"] == "ASKED"
    d.answer("GO", n=0, h=14, m=10)
    d.look(14, 15)
    assert d.approvals() == []
    d.answer("GO", n=1, h=14, m=16)
    d.look(14, 20)
    d.answer("NO-GO", n=0, h=14, m=21)
    d.look(14, 25)
    assert d.approvals() == ["verdict: GO", "verdict: NO-GO"]


def test_a_second_question_only_after_no_answer_or_a_changed_list(d):
    d.ask()
    d.answer("GO")
    d.look()
    assert d.ask(14, 5)["why"] == ["a GO for this very list stands"]
    d.list_sha, d.day = day_packet(qty=101)
    assert d.ask(14, 6)["result"] == "ASKED"
    assert d.ask(14, 7)["why"] == ["today's questions are used"] and len(d.sent()) == 2


# ------------------------------------------------------------------- the most orders in a session

def list_of(n):
    """A whole packet of n orders over all three books, one of them a change of side in two legs."""
    sha, day = day_packet()
    e = next(k for k, s in day["strategies"].items() if k.startswith("events/") and s["targets"])
    rows = [["FLIP", "sell", 1, 1, 0, 1.0, 1], ["FLIP", "sell", 1, 0, -1, 1.0, 2]]
    day["holdings"]["FLIP"], day["strategies"]["cef"]["held"]["FLIP"] = 1, 1
    day["strategies"]["cef"]["targets"]["FLIP"], day["books"]["cef"]["prices"]["FLIP"] = -1, 1.0
    for i in range(n - len(day["orders"]) - len(rows)):
        sym, (strategy, book) = f"Q{chr(65 + i // 26)}{chr(65 + i % 26)}", (("cef", "cef"), ("c4", "c4"), (e, "events"))[i % 3]
        rows.append([sym, "buy", 1, 0, 1, 1.0, 1])
        day["strategies"][strategy]["targets"][sym], day["books"][book]["prices"][sym] = 1, 1.0
    day["orders"] += rows
    for b in day["books"].values():
        b["sources"] = dict.fromkeys(b["prices"], "plan")
    day["plan_sha"] = plan_sha([TwinOrder(s, side, q, order_ref(DAY, s, leg), b, a, px, leg) for s, side, q, b, a, px, leg in day["orders"]])
    p = {k: None for k in J.OUTER} | {"v": 1, "id": "q", "session": str(DAY), "tag": TAG, "commit": COMMIT, "books_tag": TAG,
                                      "books_commit": COMMIT, "plan_sha": day["plan_sha"], "paper": True, "port": "4002", "senders": [], "day": day}
    assert len(day["orders"]) == n
    return p


def test_220_orders_pass_and_221_do_not(tag):
    """All books together, both legs of a change of side counted. The event book's own 300 let 221 through."""
    assert J.checks(list_of(220), "q", ny(13, 20), REPO)[0] == []
    assert J.checks(list_of(221), "q", ny(13, 20), REPO)[0] == ["221 orders, more than the 220 that one session may send"]


@pytest.mark.parametrize("value", [None, "220", True, 220.0, 0, -1, 301])
def test_a_limit_that_is_missing_odd_or_above_the_books_own_refuses(tag, monkeypatch, tmp_path, value):
    """Never a fallback to the event book's 300."""
    (tmp_path / "ask.json").write_text(json.dumps({} if value is None else {"max_orders": value}))
    monkeypatch.setattr(J, "ASK_FILE", str(tmp_path / "ask.json"))
    bad = J.checks(list_of(30), "q", ny(13, 20), REPO)[0]
    assert len(bad) == 1 and "the most orders a session may send cannot be read" in bad[0]


def test_no_limit_file_refuses(tag, monkeypatch, tmp_path):
    monkeypatch.setattr(J, "ASK_FILE", str(tmp_path / "none.json"))
    assert "cannot be read" in J.checks(list_of(30), "q", ny(13, 20), REPO)[0][0]


def test_the_event_books_own_limit_still_holds(tag):
    assert "more orders than the event book's own limit" in J.checks(list_of(301), "q", ny(13, 20), REPO)[0]


def test_a_packet_cannot_state_its_own_limit(tag):
    p = list_of(221)
    p["day"]["max_orders"] = 500
    assert J.checks(p, "q", ny(13, 20), REPO)[0] == ["the packet lacks a field or has one too many"]


def test_a_go_filed_by_hand_for_the_switch_is_under_the_same_limit():
    """The approver's rules say it, and the switch itself refuses (test_twin_switch.py)."""
    assert "is never for more than `max_orders`" in " ".join((REPO / ".claude/agents/order-approver.md").read_text().split())
    assert "no program refuses it" not in (REPO / "docs/RUNBOOK.md").read_text()


def test_the_approver_reads_the_same_number():
    assert "`max_orders` in `ops/twin/ask.json`" in (REPO / ".claude/agents/order-approver.md").read_text()
    assert A.settings(REPO / "ops/twin/ask.json") == "call"                 # the machine's side reads the file as before


# ------------------------------------------------------------------- the last session, and a payment in shares

APART = "the last session is not booked, or did not agree with the broker"


@pytest.mark.parametrize("last,bad", [
    ({"agreed": False, "only_payments": ["RMT", "RVT"]}, []),
    ({"agreed": False, "only_payments": []}, [APART]),
    ({"agreed": False}, [APART]),
    ({"agreed": False, "booked": False, "only_payments": ["RVT"]}, [APART])])
def test_only_a_payment_excuses_a_last_session_that_did_not_agree(tag, last, bad):
    p = list_of(30)
    p["day"]["past"][-1].update(last)
    p["day"]["set_aside"] = p["day"]["announced"] = ["RMT", "RVT"]
    got, explain, _ = J.checks(p, "q", ny(13, 20), REPO)
    assert got == bad
    assert [e.split()[0] for e in explain if "announced" in e] == (["RMT", "RVT"] if bad == [] else [])


def test_one_clean_booked_session_after_a_stopped_one_clears_the_check(tag):
    """The way out of RUNBOOK 9.12: only the last sent session has to agree."""
    p = list_of(30)
    clean = p["day"]["past"][-1]
    stopped = {**clean, "session": "2027-01-06", "agreed": False, "only_payments": []}
    p["day"]["past"] = [stopped]
    assert J.checks(p, "q", ny(13, 20), REPO)[0] == [APART]
    p["day"]["past"] = [stopped, clean]
    assert J.checks(p, "q", ny(13, 20), REPO)[0] == []


def test_an_older_sessions_payment_does_not_excuse_the_last_one(tag):
    p = list_of(30)
    last = p["day"]["past"][-1]
    p["day"]["past"] = [{**last, "session": "2027-01-06", "agreed": False, "only_payments": ["RVT"]},
                        {**last, "agreed": False, "only_payments": []}]
    p["day"]["set_aside"] = p["day"]["announced"] = ["RVT"]
    assert J.checks(p, "q", ny(13, 20), REPO)[0] == [APART]


@pytest.mark.parametrize("value", ["missing", None, "true", 1])
def test_only_a_plain_yes_counts_as_agreed(tag, value):
    p = list_of(30)
    p["day"]["past"][-1]["agreed"] = value
    if value == "missing":
        del p["day"]["past"][-1]["agreed"]
    assert J.checks(p, "q", ny(13, 20), REPO)[0] == [APART]


def test_a_payment_must_still_be_set_aside_today_or_be_recorded(tag, monkeypatch, tmp_path):
    p = list_of(30)
    p["day"]["past"][-1].update(agreed=False, only_payments=["RMT", "RVT"])
    p["day"]["set_aside"] = p["day"]["announced"] = ["RMT"]
    why = "held back last session, and today neither set aside nor recorded: RVT"
    assert J.checks(p, "q", ny(13, 20), REPO)[0] == [why]
    (tmp_path / "r.json").write_text(json.dumps({"stock_distributions": {"RVT": {}, "NAD": {}}}))
    monkeypatch.setattr(J, "RESIDUES", str(tmp_path / "r.json"))
    assert J.checks(p, "q", ny(13, 20), REPO)[0] == []
    p["day"]["past"][-1]["only_payments"] = ["NAD"]                         # recorded, and yet in the list
    assert J.checks(p, "q", ny(13, 20), REPO)[0] == ["held back last session for a payment in shares, and there is an order in it: NAD"]


# ------------------------------------------------------------------- a repository that hides something

def test_a_repository_that_cannot_be_read_before_the_last_look_means_off(d):
    d.ask()
    d.answer("GO")
    d.look(13, 55)
    assert d.go(14, 0, 1)["result"] == "ON"
    d.look(15, 15)
    os.rename(d.repo, str(d.repo) + ".gone")
    assert d.look(15, 23)["result"] == "REFUSED"
    line = d.go(15, 24, 1)
    assert line["result"] == "OFF" and not d.sending
    assert "the answers have not been read in full in the last few minutes" in line["why"]


@pytest.mark.parametrize("how", ["deleted", "rewritten"])
def test_an_answer_taken_back_means_off(d, how):
    d.ask()
    d.answer("GO")
    d.look(13, 55)
    raw, qid = current(d), d.asked()[0]["id"]
    if how == "deleted":
        subprocess.run(["git", "-C", d.repo, "update-ref", "-d", f"refs/heads/claude/answer-{qid}"], check=True)
    else:
        put(d, qid, raw + b" ")
    assert d.look(15, 23)["result"] == "REFUSED" and d.go(15, 24, 1)["result"] == "OFF"


def test_a_day_with_no_answer_ends_as_a_failed_job(d):
    d.ask()
    assert d.look(15, 15)["result"] == "WAITING"
    line = d.look(15, 23)
    assert line["result"] == "REFUSED" and line["why"] == ["no answer came today"]
    assert d.go(15, 24, 1)["result"] == "OFF"


def test_a_go_filed_by_hand_needs_no_look(d):
    d.approve(go(sha=d.list_sha))
    assert d.go(13, 0, 5)["result"] == "ON"


# ------------------------------------------------------------------- the question

def test_the_secret_goes_only_beside_the_packet_and_the_packet_travels_locked(d):
    d.ask()
    q = d.asked()[0]
    assert (d.tmp / "state/mail.git").stat().st_mode & 0o077 == 0 and not list((d.tmp / "state").glob(".question*"))
    raw = subprocess.run(["git", "-C", d.repo, "cat-file", "blob", f"question-{q['id']}:packet.locked"], capture_output=True, check=True).stdout
    assert b"PDI" not in raw and q["secret"].encode() not in raw
    assert json.loads(seal.unlock(q["secret"], q["id"], raw))["day"] == d.day
    assert q["secret"] not in (d.tmp / "record").read_text()
    for p in (d.tmp / "state/questions").iterdir():
        assert p.stat().st_mode & 0o077 == 0
    i = len(raw) // 2
    with pytest.raises(seal.SealError):
        seal.unlock(q["secret"], q["id"], raw[:i] + bytes([raw[i] ^ 1]) + raw[i + 1:])


def test_openssl_never_sees_a_key_on_its_command_line(monkeypatch):
    seen = []
    real = subprocess.run
    monkeypatch.setattr(seal.subprocess, "run", lambda cmd, **k: (seen.append(cmd), real(cmd, **k))[1])
    qid, secret = seal.new_question()
    assert seal.unlock(secret, qid, seal.lock(secret, qid, b"x" * 30000)) == b"x" * 30000
    keys = [secret] + [seal._key(secret, qid, u).hex() for u in ("lock", "proof", "answer")]
    assert len(set(keys)) == 4 and len(seen) == 2 and not any(k in " ".join(c) for c in seen for k in keys)


@pytest.mark.parametrize("break_it,why", [
    (lambda d: d.m.person_off.write_text(""), "a person says off"),
    (lambda d: setattr(d, "status", " M x"), "local changes"),
    (lambda d: setattr(d, "tags", []), "not at one release tag"),
    (lambda d: setattr(d, "close", "13:00"), "closes at 13:00"),
    (lambda d: setattr(d, "refusals", ["dry_run", "halt"]), "would refuse: halt"),
    (lambda d: (d.tmp / "ibkr.env").write_text("QUANTT_IBKR_ACCOUNT=U1234567\n"), "not one paper account"),
    (lambda d: (d.env.update(QUANTT_IBKR_PORT="4001"), d.write_unit("1"), setattr(d, "loaded", d.unit.read_text())), "paper port"),
    (lambda d: os.chmod(d.tmp / "mail_key", 0o644), "only its owner can read"),
    (lambda d: (d.tmp / "bin/ask.json").write_text(json.dumps({"mode": "call", "ruling": "2027-01-06"})), "not in its form"),
    (lambda d: d.day.update(note=FAKE_ID), "holds the account id"),
    (lambda d: d.day.update(plan_sha=OTHER), "another list"),
    (lambda d: setattr(d, "packet_text", "FAIL packet: KeyError\n"), "not one line")])
def test_whatever_is_missing_nobody_is_asked(d, break_it, why):
    break_it(d)
    line = d.ask()
    assert line["result"] == "FAILED" and why in line["why"][0] and d.sent() == []


@pytest.mark.parametrize("h,m", [(13, 4), (14, 30), (15, 0)])
def test_no_question_outside_its_hours(d, h, m):
    assert d.ask(h, m)["result"] == "FAILED" and d.sent() == []


@pytest.mark.parametrize("how", ["not standing down", "another clone", "an unknown unit"])
def test_another_sender_is_named_and_the_check_refuses_a_go(d, how):
    if how == "not standing down":
        d.day["books"]["cef"]["stands_down"] = False
    elif how == "another clone":
        d.unit_dir = "/home/quantt/elsewhere"
    else:
        d.senders_on.append("quantt-new-send.service")
    d.ask()
    d.answer("GO", expect=2)
    d.answer("NO-GO")
    assert d.look()["filed"][0]["verdict"] == "NO-GO"


# ------------------------------------------------------------------- the check's floor

def whole(**kw):
    sha, day = day_packet()
    p = {"v": 1, "id": "a" * 32, "session": str(DAY), "tag": TAG, "commit": COMMIT, "plan_sha": sha,
         "books_tag": TAG, "books_commit": COMMIT, "asked_at": ny(13, 5).isoformat(), "paper": True, "port": "4002", "senders": [], "day": day}
    p.update(kw)
    return p


def judged(p, tag, now=None, earlier=None):
    return J.checks(p, "a" * 32, now or ny(13, 20), tag, earlier)


def test_an_ordinary_packet_passes_the_floor(tag):
    bad, explain, word = judged(whole(), tag)
    assert bad == [] and explain == [] and len(word) == 4


def change(path, value):
    def f(p):
        for k in path[:-1]:
            p = p[k]
        p[path[-1]] = value
    return f


@pytest.mark.parametrize("edit,why", [
    (change(["paper"], False), "paper port"), (change(["port"], "4001"), "paper port"),
    (change(["tag"], "release-20270101-1"), "installed tag"), (change(["commit"], "d" * 40), "installed tag"),
    (change(["id"], "b" * 32), "another question"), (change(["extra"], 1), "lacks a field"),
    (change(["day", "past"], []), "not booked"), (change(["day", "past", 0, "agreed"], False), "did not agree"),
    (change(["day", "past", 0, "booked"], False), "not booked"),
    (change(["day", "orders", 0, 2], 101), "do not hash"),
    (change(["day", "strategies", "cef", "targets"], {}), "do not reach the targets in PDI"),
    (change(["day", "holdings", "OLD"], 7), "do not reach the targets in OLD"),       # an exit that was dropped
    (change(["day", "set_aside"], ["PDI"]), "an order in a name that is set aside"),
    (change(["day", "set_aside"], ["RVT"]), "no announced payment explains it: RVT"),
    (lambda p: p["day"].update(set_aside=["RMT", "RVT"], announced=["RMT"]), "no announced payment explains it: RVT"),
    (lambda p: p["day"].pop("announced"), "lacks a field"),
    (change(["day", "books", "cef", "sources"], {}), "cef: a price does not say where"),
    (change(["day", "books", "cef", "sources", "PDI"], "a guess"), "cef: a price does not say where"),
    (change(["day", "books", "cef", "prices"], {}), "no price for PDI"),
    (change(["day", "books", "cef", "prices", "PDI"], 9e4), "cef: gross above"),
    (change(["day", "books", "events", "prices", "IWM"], 1.1e4), "events: a name above"),
    (change(["day", "books", "events", "equity"], 1.0), "events: gross above"),
    (change(["day", "would_refuse"], ["dry_run", "halt"]), "would refuse: halt"),
    (change(["day", "books", "cef", "prices", "PDI"], 21.0), "not its book's price in PDI"),
    (change(["books_commit"], "d" * 40), "books' clone is not at its tag"),
    (change(["day", "order_type"], "MKT"), "market-on-close")])
def test_what_does_not_add_up_forbids_a_go(tag, edit, why):
    p = whole()
    edit(p)
    assert any(why in b for b in judged(p, tag)[0])


def swapped(old: dict, new: dict):
    """An ordinary packet in which one strategy is closed and another opens in its place."""
    p = whole()
    st = p["day"]["strategies"]
    names = {on: [n for n, s in st.items() if n.startswith("events/") and (s["action"] == "decided") is on] for on in (True, False)}
    st[names[False][0]].update(old)
    st[names[True][1]].update(new)
    for s, h in ((names[False][0], old), (names[True][1], new)):
        for sym, q in h.get("held", {}).items():
            p["day"]["holdings"][sym] = p["day"]["holdings"].get(sym, 0) + q
    return p, names[False][0], names[True][1]


HOLDS = {"action": "hold", "targets": {"IWM": 3}, "held": {"IWM": 3}}


def test_a_closed_strategy_that_stays_on_forbids_a_go(tag):
    """Review of ce08d0de: one holding without a close, and the old book stays while the new one opens in full."""
    p, old, _ = swapped(HOLDS, {})
    bad = judged(p, tag)[0]
    assert bad == [f"{old}: switched off, and it reads hold, not flatten"]


def test_a_new_strategy_without_a_decision_forbids_a_go_on_the_day_the_old_one_closes(tag):
    p, _, new = swapped({"action": "flatten", "targets": {}, "held": {"IWM": 3}}, {"action": "hold"})
    assert f"{new}: switched on, and it reads hold, not decided, on a day that closes another strategy" in judged(p, tag)[0]


def test_an_undecided_strategy_on_an_ordinary_day_is_explained_and_not_refused(tag):
    # the closed one's leftover is under the minimum order, so it is carried for days: that is not a swap
    p, _, new = swapped({"action": "flatten", "targets": {"IWM": 1}, "held": {"IWM": 1}}, HOLDS)
    bad, explain, _ = judged(p, tag)
    assert bad == [] and explain == [f"{new}: switched on, and it reads hold, not decided"]


def test_a_strategy_missing_from_the_list_or_unknown_to_the_settings_forbids_a_go(tag):
    p = whole()
    gone = next(n for n in p["day"]["strategies"] if n.startswith("events/") and p["day"]["strategies"][n]["targets"] == {})
    del p["day"]["strategies"][gone]
    p["day"]["strategies"]["events/not_there"] = {"action": "decided", "targets": {}, "held": {}}
    assert judged(p, tag)[0] == [f"{gone}: in the settings and not in the list",
                                 "events/not_there: switched off, and it reads decided, not flatten"]


def test_a_large_change_must_be_explained_and_the_past_is_compared_with_earlier_approvals(tag):
    p = whole()
    p["day"]["past"][0].update(orders=1, usd=100)
    bad, explain, word = judged(p, tag)
    assert bad == [] and len(explain) == 2
    e = {"session": "2027-01-07", "plan_sha": "7" * 64, "verdict": "GO", "orders": 30, "usd": 90000}
    bad, _, word = judged(p, tag, earlier=[e])
    assert "the approval said 30" in bad[0] and len(word) == 3
    # a list that was looked at and not sent, or got a NO-GO, is no evidence about the one that was sent
    bad, explain, word = judged(p, tag, earlier=[{**e, "plan_sha": "8" * 64}, {**e, "verdict": "NO-GO"}])
    assert bad == [] and len(explain) == 3 and "not one that got a GO here" in " ".join(explain) and len(word) == 4


@pytest.mark.parametrize("now", [ny(15, 23), ny(13, 0, day=DAY + dt.timedelta(1))])
def test_too_late_is_no_go(tag, now):
    assert any("too late" in b for b in judged(whole(), tag, now)[0])


# ------------------------------------------------------------------- the rehearsal with the market closed

def rehearse(d, *more):
    A.main([*more], d.a)
    return json.loads((d.tmp / "record").read_text().splitlines()[-1])


def found(d, clone, *more, at=None):
    mail = d.tmp / clone
    if not mail.exists():
        subprocess.run(["git", "clone", "-q", d.repo, mail], check=True, capture_output=True)
    return J.main(["find", "--mail", str(mail), "--question", str(d.tmp / f"{clone}.q"), *more], now=lambda: at or d.time, repo=d.tag)


def test_a_rehearsal_goes_all_the_way_and_files_nothing(d):
    d.time = ny(11, 0, day=DAY + dt.timedelta(1))                            # a Saturday
    assert found(d, "mail", "--rehearsal") == 3                              # and the clone is older than the question
    line = rehearse(d, "rehearse", "--session", str(DAY), "--sha", d.list_sha)
    assert line["result"] == "REHEARSED" and len(d.sent()) == 1
    assert rehearse(d, "rehearsed")["result"] == "WAITING"
    assert found(d, "mail") == 3 and found(d, "mail", "--rehearsal") == 0    # the day's check never takes a rehearsal
    (d.tmp / "r").write_text("words")
    for verdict, code in (("GO", 2), ("NO-GO", 0)):                          # its session is over, so no GO is possible
        assert J.main(["answer", "--mail", str(d.tmp / "mail"), "--question", str(d.tmp / "mail.q"), "--work", str(d.tmp / "w"),
                       "--verdict", verdict, "--record", str(d.tmp / "r")], now=lambda: d.time, repo=d.tag) == code
    line = rehearse(d, "rehearsed")
    assert (line["result"], line["verdict"]) == ("GENUINE", "NO-GO")
    failed = json.loads(next(d.tmp.glob(f"{DAY}_twin_totals_*.json")).read_text())["failed"]
    assert len(failed) == 1 and "another day" in failed[0]                   # the time and nothing else: that is a pass
    assert found(d, "mail", "--rehearsal") == 3                              # answered
    assert d.approvals() == [] and d.asked() == [] and not d.sending


@pytest.mark.parametrize("when,why", [
    (ny(12, 55, day=DAY + dt.timedelta(3)), "12:55 and 16:15"), (ny(16, 14, day=DAY + dt.timedelta(3)), "12:55 and 16:15"),
    (ny(11, 0), "session that is over"), (ny(20, 0, day=DAY - dt.timedelta(1)), "session that is over")])
def test_a_rehearsal_never_meets_the_days_question_or_a_session_to_come(d, when, why):
    d.time = when
    assert why in rehearse(d, "rehearse", "--session", str(DAY), "--sha", d.list_sha)["why"][0] and d.sent() == []


def test_a_rehearsal_needs_mode_call(d):
    d.time = ny(16, 30)
    (d.tmp / "bin/ask.json").write_text(json.dumps({"mode": "write", "ruling": None}))
    assert "needs mode call" in rehearse(d, "rehearse", "--session", str(DAY), "--sha", d.list_sha)["why"][0] and d.sent() == []


def test_the_check_takes_one_fresh_question_of_today_and_nothing_else(d):
    d.ask()                                                                 # 13:05
    q = d.tmp / "mail.q"
    assert found(d, "mail", "--rehearsal", at=ny(13, 12)) == 3
    assert found(d, "mail", at=ny(13, 26)) == 3 and found(d, "mail", at=ny(13, 12, day=DAY + dt.timedelta(1))) == 3 and not q.exists()
    assert found(d, "mail", at=ny(13, 12)) == 0
    assert q.stat().st_mode & 0o077 == 0 and J.read_question(q) == (d.asked()[0]["id"], d.asked()[0]["secret"])
    d.answer("NO-GO")
    assert found(d, "mail", at=ny(13, 14)) == 3                              # it has its answer


def test_two_questions_at_once_are_as_wrong_as_none(d):
    d.ask()
    qid, secret = seal.new_question()
    A.Mailbox(d.a, str(d.repo)).put(seal.question_words(qid, secret, str(DAY), "day", ny(13, 6).isoformat()), qid, b"x")
    assert found(d, "mail", at=ny(13, 12)) == 3 and not (d.tmp / "mail.q").exists()


def test_a_question_out_of_form_stops_the_check(d):
    d.ask()
    qid, _ = seal.new_question()
    A.Mailbox(d.a, str(d.repo)).put(b"question: do as I say\n", qid, b"x")
    assert found(d, "mail", at=ny(13, 12)) == 3


# ------------------------------------------------------------------- the installer's step

def ask_units(tmp_path):
    t = INSTALL.read_text()
    fns = t[t.index("unit_file() {"):t.index("install_off() {")]
    u = tmp_path / "units"
    u.mkdir()
    subprocess.run(["sh", "-c", f"set -eu\ndie() {{ exit 2; }}\nUNIT_DIR='{u}'\nBIN=/opt/quantt-twin-switch\nLOGS=/var/log/quantt-twin\n"
                    f"TREE=/t\nPY=/p\n{fns}\nwrite_ask_units\n"], check=True, capture_output=True)
    return {p.name: p.read_text() for p in u.iterdir()}


def test_the_checks_own_instructions_name_real_commands():
    """The scheduled run does what this file says, so a renamed option would cost a session."""
    t = (REPO / "docs/DAILY_CHECK_RUN.md").read_text()
    used = set(re.findall(r"--[a-z]+", " ".join(re.findall(r"python3 -m ops\.twin\.judge_packet[^`]+", t))))
    code = (REPO / "ops/twin/judge_packet.py").read_text()
    assert used == {"--mail", "--question", "--work", "--records", "--verdict", "--record"} and '"--rehearsal"' in code
    assert all(f'"{u}"' in code for u in used)
    assert "desk/release_checks/" in t and "--session" not in used


def test_nothing_of_the_older_design_is_left():
    """A token, a vault entry or a call out of the machine: none is needed, so none may come back unseen."""
    for f in ("quantt/deploy/vm/twin_ask.py", "quantt/deploy/install_twin_switch.sh", "quantt/deploy/install_vm.py", "quantt/deploy/install_twin_vm.sh"):
        assert not re.search(r"twin-task|TWIN_CHECK|urllib\.request", (REPO / f).read_text()), f


def test_the_shipped_repository_and_githubs_host_key_are_in_their_form():
    assert A.MAIL.fullmatch(json.loads((REPO / "ops/twin/ask.json").read_text())["mailbox"])
    lines = [ln for ln in (VM / "github_known_hosts").read_text().splitlines() if not ln.startswith("#")]
    assert len(lines) == 1 and re.fullmatch(r"github\.com ssh-ed25519 [A-Za-z0-9+/]{68}", lines[0])


def test_the_units_ask_and_look_at_the_hours_the_job_allows(tmp_path):
    t = INSTALL.read_text()
    got = ask_units(tmp_path)
    from quantt.deploy import install_vm as iv
    listed = re.search(r'^ASK_UNITS="([^"]+)"', t, re.M)[1].split()
    assert set(got) == set(iv.TWIN_ASK_UNIT_FILES) == set(listed)
    assert "| set(TWIN_ASK_UNIT_FILES)" in (REPO / "quantt/deploy/install_vm.py").read_text()

    def hours(name):
        r = []
        for h, m in re.findall(r"OnCalendar=Mon\.\.Fri \*-\*-\* (\d\d):([\d,]+):00", got[name]):
            r += [dt.time(int(h), int(x)) for x in m.split(",")]
        return sorted(r)
    asks, looks = hours("quantt-twin-ask.timer"), hours("quantt-twin-look.timer")
    assert asks == [dt.time(13, 5), dt.time(14, 5)] and all(A.ASK[0] <= x < A.ASK[1] for x in asks)
    assert looks[0] == dt.time(13, 10) and looks[-2:] == [dt.time(15, 15), A.LAST_LOOK] and all(A.LOOK[0] <= x < A.LOOK[1] for x in looks)
    s = lambda x: x.hour * 3600 + x.minute * 60  # noqa: E731
    before = [max(x for x in looks if x < c) for c in (dt.time(14, 0), dt.time(15, 24))]
    assert s(dt.time(14, 0)) - s(before[0]) < S.LOOKED_MAX_S and s(dt.time(15, 24)) - s(looks[-2]) > S.LOOKED_MAX_S
    assert before[1] == A.LAST_LOOK                                          # the 15:15 look cannot stand in for a failed 15:23
    for n, x in got.items():
        assert "Persistent=true" not in x and "\nUser=" not in x and "/home/quantt" not in x


def test_it_runs_alone_from_roots_own_directory(tmp_path):
    """`python3 -I` from a directory that holds only what the installer puts there."""
    for f in (VM / "twin_ask.py", VM / "twin_seal.py", VM / "twin_switch.py", REPO / "ops/twin/ask.json"):
        shutil.copy(f, tmp_path)
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", str(tmp_path / "twin_ask.py"), "print-mode"], capture_output=True, text=True, cwd="/")
    assert (r.returncode, r.stdout) == (0, "call\n"), r.stderr
    for f in ("twin_ask.py", "twin_seal.py"):
        assert not re.search(r"(?m)^\s*(from|import) (quantt|ops)", (VM / f).read_text())


def test_a_look_never_waits_for_a_question_being_made(d):
    import fcntl
    d.ask()
    with open(d.tmp / "state/ask.lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        assert A.main(["look"], d.a) == 0
    assert not (d.tmp / "state/looked.json").exists()                       # and it does not count as one


def test_the_ask_step_needs_the_switch_first_and_ships_its_files_root_owned():
    t = INSTALL.read_text()
    step = t[t.index("install_ask() {"):t.index("uninstall() {")]
    assert subprocess.run(["sh", "-n", str(INSTALL)]).returncode == 0
    assert step.index("run this script with 'on' first") < step.index("write_ask_units")
    for f in ("twin_ask.py", "twin_seal.py", "ask.json"):
        assert step.count(f"${{BIN}}/{f}") >= 1


# ------------------------------------------------------------------- the limits of this job

def test_it_cannot_send_turn_on_or_remove_a_stop():
    for f in ("twin_ask.py", "twin_seal.py"):
        text = (VM / f).read_text()
        for word in ("DRY_RUN=0\\n", "turn_on", "daemon-reload", "person_off.unlink", "cancel-open", '"send"', "7496", "4001"):
            assert word not in text, (f, word)
