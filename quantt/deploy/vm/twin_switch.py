"""May the IBKR twin's PAPER sending be on for today's session? Decided on the machine that sends.

WHY (2026-12-28): the check and the switch both ran from one laptop, and a permission prompt there cost that
session every order. This job makes the same check where the orders are made, so a session needs no laptop.

IT TURNS SENDING ON ONLY IF EVERY CHECK BELOW PASSES, all read now. One that fails, or cannot be read, means
off. `order-approver` still decides: this job only finds out whether its GO is for exactly what would be sent.
  1. person    no stop file (PERSON_OFF). A person makes it, only a person removes it, and nothing here ever does
               (a test reads this file for that). `DRY_RUN=1` cannot say "a person stopped it", because it is also
               how sending rests between sessions. Sending found off again after this job turned it on today is
               taken for a person's stop too.
  2. clock     a weekday, New York time, 12:55 to 15:28; the broker data's clock agrees within CLOCK_MAX_S; a
               16:00 close. A day that closes at 13:00 sends at 12:30 and is not covered: sending stays off.
  3. approval  the latest file for this session in APPROVALS, in the approver's own form, says GO for the twin, and
               none of the session says NO-GO: one NO-GO ends the day, whoever files a GO after it.
               Files count by number (none, _2, _3 ...); a gap, a time out of order or an odd name refuses. One that
               twin_ask.py filed counts only while the answers were read in full a few minutes ago.
  4. code      the twin's clone is clean, at the GO's commit, and carries the GO's tag.
               The send's unit runs that clone, with that Python, on the twin's own state.
  5. paper     the send's unit, as systemd has it loaded, connects to PAPER_PORT on this machine, and the account
               id it is given is a paper one. Any other value refuses: no list of forbidden values is kept.
  6. list      the order list rebuilt now, by the twin's own dry send, has the GO's fingerprint, and that dry send
               names no refusal but DRY_RUN and arming. It has at most `max_orders` orders (ask.json, root's copy), each
               leg counted: the daily check refuses more, and a GO filed by hand never passed that check. It is the send's own code, so its halts, ledger, buying
               power, open orders and logged-in account are the send's own checks.
Turning on also records the approval of that exact list (`run_twin.sh approve`). The send then refuses any other
list, AUTO_ARMED or not (quantt/session/gate.py gate_arming), so a list that changes after 15:24 is not sent.

MODES (switch.json, root's copy beside this file): "record" does all of it but the last step and changes
nothing; "act" also turns sending on, or off when a check fails. Every run is one line in RECORD.

ROOT, STANDARD LIBRARY ONLY, `python3 -I`: it runs from a root-owned directory and imports nothing from the
twin's clone, which quantt owns. It sends no order, cancels none, and changes no limit.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
HERE = Path(__file__).resolve().parent
SEND = "quantt-twin-send.service"
UNIT = Path("/etc/systemd/system") / SEND
PERSON_OFF = Path("/etc/quantt-twin/PERSON_SAYS_OFF")       # = quantt/twin/config.py PERSON_OFF, by a test
STATE = Path("/var/lib/quantt-twin-switch")
RECORD = Path("/var/log/quantt-twin/switch.record")
ACCOUNT_FILE = Path("/run/quantt-twin/ibkr.env")
TWIN_STATE, BOOKS_CLONE = "/home/quantt/quantt_state/twin", "/home/quantt/prod/quantt-alpaca"     # = run_twin.sh, by a test
PAPER_PORT = "4002"
PAPER_ACCOUNT = re.compile(r"QUANTT_IBKR_ACCOUNT=D[A-Z0-9]{4,}\n?")
                                                                          # = quantt/broker/ibkr.py PAPER_ACCOUNT_PREFIX, by a test
WINDOW = (dt.time(12, 55), dt.time(15, 28))                 # nothing is turned on from 15:28: the first send is 15:30
CLOCK_MAX_S = 60
LIST_TIMEOUT_S = 150                                        # inside the unit's 240 s, with room to turn off
EXPECTED_REFUSALS = {"dry_run", "arming"}                   # a dry send always names the first
EXIT_DRY = 10                                               # quantt.session.run EXIT_DRY, by a test
FILED_HERE = "Filed by twin_ask.py."                         # the line twin_ask.py puts in a decision it files
LOOKED_MAX_S = 7 * 60                                       # its looks: every 5 minutes, then 15:15 and 15:23
FIELDS = ("verdict", "book", "session", "tag", "commit", "plan_sha", "approved_at")


class Refused(RuntimeError):
    """A check that did not pass, or a reading that could not be made. Either way sending is not turned on."""


@dataclasses.dataclass
class Machine:
    """Everything outside this file, so that a test can stand in for it."""
    tree: Path
    python: Path
    unit: Path = UNIT
    person_off: Path = PERSON_OFF
    state: Path = STATE
    record: Path = RECORD
    account_file: Path = ACCOUNT_FILE
    bin: Path = HERE
    owner: int = 0                                          # who must own an approval: root
    run: object = subprocess.run
    now: object = lambda: dt.datetime.now(dt.timezone.utc)

    def out(self, cmd: list, timeout: float = 30, ok: tuple = (0,)) -> str:
        try:
            r = self.run(cmd, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Refused(f"{Path(cmd[0]).name} did not answer: {type(e).__name__}") from None
        if r.returncode not in ok:
            raise Refused(f"`{' '.join(map(str, cmd[:6]))}` ended with exit {r.returncode}")
        return r.stdout


def there(p: Path) -> bool:
    """Whether anything is at `p`, a broken link included. Only "no such file" is a no; any other error raises
    (os.path.lexists would call a directory it may not read "absent")."""
    try:
        os.lstat(p)
    except FileNotFoundError:
        return False
    return True


def settings(path: Path) -> str:
    """The mode, "record" or "act". "act" needs the ruling's date beside it."""
    d = json.loads(Path(path).read_text())
    if d.get("mode") == "record":
        return "record"
    if d.get("mode") == "act" and re.fullmatch(r"\d{4}-\d\d-\d\d", str(d.get("ruling"))):
        return "act"
    raise Refused(f"{path}: mode {d.get('mode')!r} with ruling {d.get('ruling')!r} is not a setting")


# ------------------------------------------------------------------- the approval

def parse_approval(text: str, name: str) -> dict:
    """The header `order-approver` writes (.claude/agents/order-approver.md): each field once, plan_sha once or more."""
    got: dict = {"plan_sha": []}
    for line in text.splitlines():
        m = re.fullmatch(r"([a-z_]+): (\S.*?)\s*", line)
        if not m:
            break
        k, v = m.groups()
        if k not in FIELDS or (k != "plan_sha" and k in got):
            raise Refused(f"{name}: the line {k!r} is unknown or written twice")
        if k == "plan_sha":
            got[k].append(v)
        else:
            got[k] = v
    missing = [k for k in FIELDS if not got.get(k)]
    if missing:
        raise Refused(f"{name}: no {', '.join(missing)} in its first lines")
    if len(re.findall(r"(?m)^\s*verdict\s*:", text)) != 1:
        raise Refused(f"{name}: more than one verdict")
    if got["verdict"] not in ("GO", "NO-GO"):
        raise Refused(f"{name}: verdict {got['verdict'][:20]!r}")
    if not re.fullmatch(r"[0-9a-f]{40}", got["commit"]) or not all(re.fullmatch(r"[0-9a-f]{64}", s) for s in got["plan_sha"]):
        raise Refused(f"{name}: the commit or a plan_sha is not a full hash")
    try:
        got["at"] = dt.datetime.fromisoformat(got["approved_at"])
    except ValueError:
        raise Refused(f"{name}: approved_at is not a time") from None
    if got["at"].tzinfo is None:
        raise Refused(f"{name}: approved_at has no time zone")
    return got


def read_approvals(folder: Path, session: dt.date, now: dt.datetime, owner: int) -> list:
    """[(file name, header)] of every decision for the session, oldest first. The whole set is read: a later
    file that cannot be read must not leave an earlier GO standing. Only root may have written any of it."""
    st = os.stat(folder, follow_symlinks=False)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != owner or st.st_mode & 0o022:
        raise Refused("the approvals folder is not root's alone")
    found = {}
    for p in sorted(folder.iterdir()):
        if not p.name.startswith(f"{session}_twin"):
            continue
        m = re.fullmatch(rf"{session}_twin(?:_([1-9]\d*))?\.md", p.name)
        n = int(m[1] or 1) if m else 0
        if not m or n in found or (m[1] and n < 2):
            raise Refused(f"{p.name} is not a name an approval has")
        s = os.lstat(p)
        if not stat.S_ISREG(s.st_mode) or s.st_uid != owner or s.st_mode & 0o022:
            raise Refused(f"{p.name} is not a file that only root can write")
        found[n] = (p.name, parse_approval(p.read_text(), p.name))
    if sorted(found) != list(range(1, len(found) + 1)):
        raise Refused(f"an approval for {session} is missing: only number(s) {sorted(found)}")
    seq = [found[n] for n in sorted(found)]
    for name, a in seq:
        if a["session"] != str(session) or a["book"] != "twin":
            raise Refused(f"{name} is for {a['book'][:20]} {a['session'][:20]}, not the twin on {session}")
        if a["at"] > now:
            raise Refused(f"{name} is dated after now")
    if any(b[1]["at"] <= a[1]["at"] for a, b in zip(seq, seq[1:])):
        raise Refused("the approvals' times are not in the order of their numbers")
    return seq


def read_approval(folder: Path, session: dt.date, now: dt.datetime, owner: int) -> tuple:
    """The latest decision for the session, GO or NO-GO."""
    seq = read_approvals(folder, session, now, owner)
    if not seq:
        raise Refused(f"no approval for {session}")
    return seq[-1]


# ------------------------------------------------------------------- the machine

def loaded(m: Machine) -> dict:
    """The send's unit as systemd has it LOADED, which is what runs."""
    text = m.out(["systemctl", "show", SEND, "-p", "Environment", "-p", "DropInPaths", "-p", "NeedDaemonReload",
                  "-p", "FragmentPath", "-p", "WorkingDirectory", "-p", "User", "-p", "EnvironmentFiles",
                  "-p", "ExecStartPre", "-p", "ExecStart"])
    lines = [ln.split("=", 1) for ln in text.splitlines() if "=" in ln]
    got = dict(lines)
    if len(got) != len(lines):
        raise Refused("the send's unit has two commands or two files of settings")
    env = [w.strip('"').split("=", 1) for w in got.get("Environment", "").split() if "=" in w]
    if len({k for k, _ in env}) != len(env):
        raise Refused("the send's unit sets one variable twice")
    return {"env": dict(env), "dropins": got.get("DropInPaths"), "reload": got.get("NeedDaemonReload"),
            "path": got.get("FragmentPath"), "dir": got.get("WorkingDirectory"), "user": got.get("User"),
            "files": got.get("EnvironmentFiles"), "before": got.get("ExecStartPre", ""), "run": got.get("ExecStart", "")}


def check_unit(m: Machine, u: dict) -> None:
    if u["path"] != str(m.unit) or u["dropins"] != "" or u["reload"] != "no":
        raise Refused("the send's unit is not the installed file alone, or was edited and not loaded")
    if u["env"].get("DRY_RUN") not in ("0", "1"):
        raise Refused("the send's unit has no DRY_RUN of 0 or 1")
    if any(k == "QUANTT_TWIN_STAGING" for k in u["env"]):
        raise Refused("the send's unit is a staging one")
    # What was checked must be what runs (review of ee510fa6): the clone and Python of this job's own arguments.
    argv = re.search(r"argv\[\]=(.*?) ;", u["run"])
    if u["dir"] != str(m.tree) or u["user"] != "quantt" or u["before"] or not argv \
            or argv[1] != f"{m.python} -B -m quantt.twin send":
        raise Refused("the send's unit does not run the clone that was checked")
    if u["env"].get("QUANTT_STATE_DIR") != TWIN_STATE or u["env"].get("QUANTT_BOOKS_CLONE") != BOOKS_CLONE:
        raise Refused("the send's unit does not use the twin's own state and the books' clone")


def check_paper(m: Machine, u: dict) -> None:
    """The value read is never shown: it can only be an account id. systemd lets the file win over the unit, so
    the file must be exactly the one line boot_secrets.py writes, and the only such file."""
    if u["env"].get("QUANTT_IBKR_PORT") != PAPER_PORT or u["env"].get("QUANTT_IBKR_HOST") != "127.0.0.1":
        raise Refused("the send does not connect to the paper port on this machine")
    if "QUANTT_IBKR_ACCOUNT" in u["env"] or u["files"] != f"{m.account_file} (ignore_errors=no)":
        raise Refused("the send's account does not come from the one file it should")
    if not PAPER_ACCOUNT.fullmatch(m.account_file.read_text()):
        raise Refused("the account the send is given is not one paper account")


def check_code(m: Machine, a: dict) -> None:
    git = ["runuser", "-u", "quantt", "--", "env", "HOME=/home/quantt", "git", "-C", str(m.tree)]
    if m.out([*git, "status", "--porcelain"]).strip():
        raise Refused("the twin's clone has local changes")
    if m.out([*git, "rev-parse", "HEAD"]).strip() != a["commit"]:
        raise Refused("the installed commit is not the approved one")
    if a["tag"] not in m.out([*git, "tag", "--points-at", "HEAD"]).split():
        raise Refused("the approved tag is not on the installed commit")


def rebuilt(m: Machine, session: dt.date) -> str:
    """The fingerprint of the order list the send would make now."""
    return dry_list(m, session)[0]


def dry_list(m: Machine, session: dt.date) -> tuple:
    """(fingerprint, text) of the order list the send would make now. Read from the dry send's own output, never
    from a file it left: a file could be an earlier run's."""
    cmd = ["/bin/sh", str(m.bin / "run_twin.sh"), "--tree", str(m.tree), "--python", str(m.python), "send", "--dry"]
    began = m.now()
    text = m.out(cmd, timeout=LIST_TIMEOUT_S, ok=(EXIT_DRY,))
    head = re.findall(r"(?m)^twin dry (\S+) \(as-of \S+\), clock (\S+ \S+) ET, close (\d\d:\d\d)$", text)
    sha = re.findall(r"(?m)^plan_sha ([0-9a-f]{64})$", text)
    if len(head) != 1 or len(sha) != 1:
        raise Refused("the dry send's answer is not in the form this job knows")
    day, clock, close = head[0]
    if day != str(session):
        raise Refused(f"the dry send is for {day}, not {session}")
    if close != "16:00":
        raise Refused(f"the market closes at {close} today, and this job covers a 16:00 close only")
    theirs = dt.datetime.fromisoformat(clock).replace(tzinfo=NY)
    slack = dt.timedelta(seconds=CLOCK_MAX_S)
    if not began - slack <= theirs <= m.now() + slack:
        raise Refused("this machine's clock and the market data's clock disagree")
    other = sorted(set(re.findall(r"(?m)^  REFUSED \[([^\]]+)\]", text)) - EXPECTED_REFUSALS)
    if other:
        raise Refused(f"the send itself would refuse: {', '.join(other)}")
    return sha[0], text


def check_size(m: Machine, text: str) -> int:
    """How many orders the list has, each leg of a change of side counted, and never above the limit the team lead set
    (docs/SYSTEM.md section 5, 2026-12-30). The check at the other end refuses a longer list, but a GO filed by hand did
    not pass through it (the team lead's terminal, 2027-01-02: one for 261 orders turned sending on). Above the limit a
    person decides. Read from root's copy; a count or a limit that cannot be read means off."""
    n = re.findall(r"(?m)^(\d+) MOC order\(s\), est\. ", text)
    if len(n) != 1:
        raise Refused("the dry send does not say once how many orders it has")
    most = json.loads((m.bin / "ask.json").read_text()).get("max_orders")
    if type(most) is not int or most <= 0:
        raise Refused("ask.json has no max_orders that is a whole number above zero")
    if int(n[0]) > most:
        raise Refused(f"{n[0]} orders, more than the {most} that one session may send: a person decides")
    return int(n[0])


def check_no_go(seq: list) -> None:
    """One NO-GO ends the day, as it does for an answer to the machine's own question (twin_ask.py, docs/RUNBOOK.md 9.12)."""
    no = [name for name, a in seq if a["verdict"] != "GO"]
    if no:
        raise Refused(f"{', '.join(no)} says NO-GO, and that ends the day")


def check_looked(m: Machine, session: dt.date, name: str) -> None:
    """A GO that came through the repository counts only while that repository was read in full a few minutes ago, or
    it could be hiding a later NO-GO. A GO filed by hand has no such line and no such rule."""
    if FILED_HERE not in (m.state / "approvals" / name).read_text():
        return
    got = json.loads((m.state / "looked.json").read_text())
    age = (m.now() - dt.datetime.fromisoformat(got["at"])).total_seconds()
    if got["session"] != str(session) or not 0 <= age <= LOOKED_MAX_S:
        raise Refused("the answers have not been read in full in the last few minutes")


def check_clock(now: dt.datetime) -> dt.date:
    t = now.astimezone(NY)
    if t.weekday() > 4 or not WINDOW[0] <= t.time() < WINDOW[1]:
        raise Refused(f"{t:%A %H:%M} New York is not a time to turn sending on")
    return t.date()


def check_person(m: Machine) -> None:
    if there(m.person_off):
        raise Refused(f"a person says off: {m.person_off} exists")


def on_note(m: Machine, session: dt.date) -> bool:
    """Whether THIS job turned sending on for the session, and nothing of ours has turned it off since."""
    p = m.state / "on.json"
    return there(p) and json.loads(p.read_text()).get("session") == str(session)


def attempt(why: list, fn, *args):
    """fn's answer, or None with the reason kept. EVERY check runs, so one record says all that is missing. An
    unexpected error is a reason too, by its type alone: its text could hold what a file holds."""
    try:
        return fn(*args)
    except Refused as e:
        why.append(str(e))
    except Exception as e:  # noqa: BLE001 -- recorded as a reason to stay off, never passed over
        why.append(f"{fn.__name__} could not be done: {type(e).__name__}")
    return None


def judge(m: Machine) -> dict:
    """Every check, read now. {"why": [] means every one passed}."""
    now, why = m.now(), []
    session = attempt(why, check_clock, now)
    attempt(why, check_person, m)
    u = attempt(why, loaded, m)
    if u:
        attempt(why, check_unit, m, u)
        attempt(why, check_paper, m, u)
    out = {"session": session and str(session), "send_was": u and u["env"].get("DRY_RUN"), "why": why}
    if session is None:
        return out                                          # no session to look for an approval or a list for
    if attempt(why, on_note, m, session) and out["send_was"] == "1":
        why.append("this job turned sending on today and somebody has turned it off since")
    got = attempt(why, read_approval, m.state / "approvals", session, now, m.owner)
    if got:
        name, a = got
        out.update(approval=name, verdict=a["verdict"], tag=a["tag"])
        attempt(why, lambda: check_no_go(read_approvals(m.state / "approvals", session, now, m.owner)))
        attempt(why, check_code, m, a)
        attempt(why, check_looked, m, session, name)
    sha, text = attempt(why, dry_list, m, session) or (None, None)
    out["plan_sha"] = sha
    if sha:
        out["orders"] = attempt(why, check_size, m, text)
    if got and sha and sha not in got[1]["plan_sha"]:
        why.append("the order list rebuilt now is not the approved one")
    return out


# ------------------------------------------------------------------- acting

def write_new(path: Path, text: str, mode: int) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def turn_on(m: Machine, got: dict) -> None:
    """The one place that writes DRY_RUN=0. The approval of the exact list goes first, so that there is never a
    moment with sending on and any list allowed. The stop file is read again after: a person who made it while
    this ran has the last word."""
    session = dt.date.fromisoformat(got["session"])
    m.out(["/bin/sh", str(m.bin / "run_twin.sh"), "--tree", str(m.tree), "--python", str(m.python), "approve",
           "--session", got["session"], "--sha", got["plan_sha"]], timeout=30)
    check_clock(m.now())
    check_person(m)
    if read_approval(m.state / "approvals", session, m.now(), m.owner)[0] != got["approval"]:
        raise Refused("a newer decision arrived while this ran")
    check_no_go(read_approvals(m.state / "approvals", session, m.now(), m.owner))
    # Noted even when a person had it on already: off again later today is then somebody's stop.
    write_new(m.state / "on.json", json.dumps({"session": got["session"], "at": m.now().isoformat()}) + "\n", 0o644)
    if got["send_was"] != "0":
        text = m.unit.read_text()
        if len(re.findall(r"(?m)^Environment=DRY_RUN=1$", text)) != 1 or text.count("DRY_RUN=0"):
            raise Refused("the send's unit does not hold exactly one DRY_RUN=1")
        write_new(m.unit, re.sub(r"(?m)^Environment=DRY_RUN=1$", "Environment=DRY_RUN=0", text), 0o644)
        m.out(["systemctl", "daemon-reload"])
    u = loaded(m)
    check_unit(m, u)
    check_paper(m, u)
    if u["env"]["DRY_RUN"] != "0":
        raise Refused("systemd has not loaded DRY_RUN=0")
    check_person(m)


def turn_off(m: Machine) -> None:
    """The same script as at 16:05. It raises when that script cannot prove sending is off; the unit then ends
    in failure and systemd runs it once more (OnFailure)."""
    m.out(["/bin/sh", str(m.bin / "twin_send_off.sh"), "--why", "refused"], timeout=30)


def write_record(m: Machine, line: dict) -> None:
    with open(m.record, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(line) + "\n")


def switch(m: Machine) -> dict:
    """One run. The result: WOULD-TURN-ON or WOULD-STAY-OFF in mode record; ON, OFF or NOT-SHOWN-OFF in act."""
    mode, got = settings(m.bin / "switch.json"), judge(m)
    if mode == "record":
        got["result"] = "WOULD-STAY-OFF" if got["why"] else "WOULD-TURN-ON"
    else:
        if not got["why"]:
            attempt(got["why"], turn_on, m, got)
        got["result"] = "ON"
        if got["why"]:
            n = len(got["why"])
            attempt(got["why"], turn_off, m)
            got["result"] = "OFF" if len(got["why"]) == n else "NOT-SHOWN-OFF"
    line = {"at": m.now().astimezone(NY).isoformat(timespec="seconds"), "job": "switch", "mode": mode, **got}
    write_record(m, line)
    return line


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--print-mode", action="store_true", help="read switch.json and stop")
    ap.add_argument("--tree", type=Path)
    ap.add_argument("--python", type=Path)
    a = ap.parse_args(argv)
    if a.print_mode:
        print(settings(HERE / "switch.json"))
        return 0
    if not a.tree or not a.python:
        ap.error("--tree and --python are required")
    line = switch(Machine(tree=a.tree, python=a.python))
    print(json.dumps(line))
    return 1 if line["result"] == "NOT-SHOWN-OFF" else 0


if __name__ == "__main__":
    sys.exit(main())
