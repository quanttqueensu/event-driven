"""Ask for today's check of the IBKR twin's PAPER order list, and take the answer only if it is genuine.

WHY (2026-12-29): `order-approver` measured each session by logging in from one laptop, and its GO had to be carried
here by hand. This job writes the same facts down (quantt/twin/packet.py), leaves them where a check that runs on
its own schedule finds them (docs/DAILY_CHECK_RUN.md), and files the verdict where twin_switch.py reads it. twin_switch.py is unchanged by that: it still rebuilds the list, reads the
account, the code, the person's stop file and the clock, and a GO that no longer fits turns nothing on.

  ask     13:05 and 14:05 New York. One question about the list the send would make now. The second is asked only
          after no answer, or after a GO for a list that has changed since.
  look    about every 5 minutes from 13:10 to 15:15, and at 15:23, one minute before the switch's last look. A GO filed
          here counts at the switch only while the last look that read EVERYTHING is a few minutes old
          (twin_switch.py check_looked): a repository that cannot be read could be hiding a NO-GO.

WHAT IT NEVER DOES
  * File a GO that is not sealed with its own question's secret over its own packet (twin_seal.py). The session, tag,
    commit and plan_sha of the file come from the question this machine kept, never from the answer.
  * File a GO once ANY NO-GO stands for the session, one filed by hand included, or ask again after one: that would
    be a second opinion, which the approver's rules forbid. A NO-GO after a GO is filed, whichever question it is for.
  * Send, cancel or change a limit, or turn sending on.
A step that fails means no answer, so nothing is sent.

MODES (ask.json, root's copy): "write" makes the question, keeps it here and asks nobody; "call" also sends it.
WHERE THINGS GO: the packet and its question to one private repository made only for this, on a branch of its own.
The answer comes back on another branch. WHOEVER CAN READ THAT REPOSITORY COULD MAKE A GO, because the question's
secret is in it (team lead, 2026-12-29: no set-up by hand, paper only). What the seal still stops is a GO that is old,
for another list, or written by something that never read the question. NEVER for real money.
ROOT, STANDARD LIBRARY ONLY, `python3 -I`, beside twin_switch.py in the same root-owned directory.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))                          # `-I` leaves this root-owned directory out
import twin_seal as seal  # noqa: E402
import twin_switch as sw  # noqa: E402
from twin_switch import NY, Refused  # noqa: E402

MAIL_KEY = Path("/etc/quantt-twin-switch/mail_key")
KNOWN_HOSTS = Path("/etc/quantt-twin-switch/known_hosts")
ASK = (dt.time(13, 5), dt.time(14, 30))
LOOK = (dt.time(13, 5), dt.time(15, 24))
LAST_LOOK = dt.time(15, 23)
QUESTIONS = 2                                               # a day
MAIL = re.compile(r"git@github\.com:[A-Za-z0-9-]+/switch-mail\.git")
ANSWER_MAX, ANSWERS_MAX = 2000, 20                          # bytes (a real one is under 500), and commits on one branch


@dataclasses.dataclass
class Ask:
    m: sw.Machine
    mail_key: Path = MAIL_KEY
    known_hosts: Path = KNOWN_HOSTS
    mail: object = MAIL

    @property
    def folder(self) -> Path:
        return self.m.state / "questions"


def settings(path: Path) -> str:
    d = json.loads(Path(path).read_text())
    if d.get("mode") == "write":
        return "write"
    if d.get("mode") == "call" and re.fullmatch(r"\d{4}-\d\d-\d\d", str(d.get("ruling"))):
        return "call"
    raise Refused(f"{path}: mode {d.get('mode')!r} with ruling {d.get('ruling')!r} is not a setting")


def private(p: Path, owner: int) -> str:
    s = os.lstat(p)
    if not stat.S_ISREG(s.st_mode) or s.st_uid != owner or s.st_mode & 0o077:
        raise Refused(f"{p.name} is not a file that only its owner can read")
    return p.read_text()


def mailbox(a: Ask) -> str:
    """The repository, from root's own settings."""
    box = json.loads((a.m.bin / "ask.json").read_text()).get("mailbox")
    if not isinstance(box, str) or not a.mail.fullmatch(box):
        raise Refused("the repository is not in its form")
    return box


# ------------------------------------------------------------------- what this machine has asked

def questions(a: Ask, session: dt.date) -> list:
    """Today's questions, oldest first, each with its secret. Only root can read them."""
    st = os.stat(a.folder, follow_symlinks=False)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != a.m.owner or st.st_mode & 0o077:
        raise Refused("the questions folder is not root's alone")
    names = sorted(p.name for p in a.folder.iterdir() if p.name.startswith(str(session)))
    if names != [f"{session}_{n}.json" for n in range(1, len(names) + 1)]:
        raise Refused("a question of today is missing or oddly named")
    return [json.loads(private(a.folder / n, a.m.owner)) for n in names]


def keep(a: Ask, q: dict) -> None:
    sw.write_new(a.folder / f"{q['session']}_{q['n']}.json", json.dumps(q) + "\n", 0o600)


def decisions(a: Ask, session: dt.date) -> list:
    return [h for _, h in sw.read_approvals(a.m.state / "approvals", session, a.m.now(), a.m.owner)]


def window(now: dt.datetime, between: tuple) -> dt.date:
    t = now.astimezone(NY)
    if t.weekday() > 4 or not between[0] <= t.time() < between[1]:
        raise Refused(f"{t:%A %H:%M} New York is not a time for this")
    return t.date()


# ------------------------------------------------------------------- the packet

def senders(m: sw.Machine) -> list:
    """Every quantt service on this machine with DRY_RUN=0, as systemd has it loaded: the twin's send, and the units
    of each armed book, which the check accepts only when the packet proves that the book stands down for IBKR. A
    unit that does not run from the books' clone, where that proof was read, is marked. It cannot see a scheduler on
    another machine."""
    names = sorted({ln.split()[0] for ln in m.out(["systemctl", "list-unit-files", "quantt-*.service", "--no-legend",
                                                   "--plain"]).splitlines() if ln.strip()})
    if sw.SEND not in names:
        raise Refused("systemd does not list the twin's send")
    out = []
    for n in names:
        got = m.out(["systemctl", "show", n, "-p", "Environment", "-p", "WorkingDirectory"])
        if re.search(r'[= "]DRY_RUN=0["\s]', got + "\n"):
            out.append(n if n == sw.SEND or f"WorkingDirectory={sw.BOOKS_CLONE}\n" in got + "\n" else f"{n} (another clone)")
    return out


def code(m: sw.Machine, tree: str) -> tuple:
    """(tag, commit) of a clone that is clean and at one release tag. A question is not asked about anything else."""
    git = ["runuser", "-u", "quantt", "--", "env", "HOME=/home/quantt", "git", "-C", tree]
    if m.out([*git, "status", "--porcelain"]).strip():
        raise Refused(f"{tree} has local changes")
    commit = m.out([*git, "rev-parse", "HEAD"]).strip()
    tags = [t for t in m.out([*git, "tag", "--points-at", "HEAD"]).split() if re.fullmatch(r"release-\d{8}-\d+", t)]
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or len(tags) != 1:
        raise Refused(f"{tree} is not at one release tag")
    return tags[0], commit


def packet(a: Ask, session: dt.date, qid: str, sha: str, facts: dict) -> bytes:
    m = a.m
    text = m.out(["/bin/sh", str(m.bin / "run_twin.sh"), "--tree", str(m.tree), "--python", str(m.python), "packet",
                  "--sha", sha], timeout=60)
    lines = [ln for ln in text.splitlines() if ln.startswith("packet ")]
    if len(lines) != 1:
        raise Refused("the packet is not one line")
    day = json.loads(lines[0][len("packet "):])
    if day["session"] != str(session) or day["plan_sha"] != sha:
        raise Refused("the packet is about another list")
    full = {"v": 1, "id": qid, "session": str(session), "plan_sha": sha, "asked_at": m.now().isoformat(),
            "paper": True, "port": sw.PAPER_PORT, "day": day, **facts}
    data = json.dumps(full, separators=(",", ":"), sort_keys=True).encode()
    account = m.account_file.read_text().strip().split("=", 1)[1]
    if account.encode() in data:
        raise Refused("the packet holds the account id")
    return data


# ------------------------------------------------------------------- the one repository

class Mailbox:
    """A bare repository in root's own folder. Nothing from it is ever checked out or run: one small file is read."""

    def __init__(self, a: Ask, url: str):
        self.a, self.url, self.dir = a, url, a.m.state / "mail.git"
        private(a.mail_key, a.m.owner)
        self.env = ["env", "-i", "PATH=/usr/bin:/bin", f"HOME={a.m.state}", "GIT_CONFIG_NOSYSTEM=1",
                    "GIT_CONFIG_GLOBAL=/dev/null", "GIT_TERMINAL_PROMPT=0",
                    *(f"GIT_{w}_{k}={v}" for w in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "twin"), ("EMAIL", "twin@localhost"))),
                    f"GIT_SSH_COMMAND=ssh -i {a.mail_key} -o IdentitiesOnly=yes -o BatchMode=yes "
                    f"-o StrictHostKeyChecking=yes -o UserKnownHostsFile={a.known_hosts} -o ConnectTimeout=15"]
        if not sw.there(self.dir):
            self.git("init", "-q", "--bare", str(self.dir), at=False)
        os.chmod(self.dir, 0o700)                           # it holds each question's secret

    def git(self, *cmd: str, at: bool = True) -> str:
        return self.a.m.out([*self.env, "git", "-c", "transfer.fsckObjects=true", *(["--git-dir", str(self.dir)] if at else []), *cmd], timeout=45)

    def put(self, words: bytes, qid: str, data: bytes) -> None:
        """One commit, two files: the packet, and the words (`question_words`) the check picks it by."""
        with tempfile.TemporaryDirectory(dir=self.a.m.state, prefix=".question.") as tmp:
            env = self.env
            self.env = [*env, f"GIT_INDEX_FILE={tmp}/index"]
            try:
                for name, body in (("packet.locked", data), ("question", words)):
                    (Path(tmp) / name).write_bytes(body)
                    blob = self.git("hash-object", "-w", "--no-filters", f"{tmp}/{name}").strip()
                    self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{name}")
                commit = self.git("commit-tree", self.git("write-tree").strip(), "-m", "a question").strip()
            finally:
                self.env = env
        self.git("push", "-q", self.url, f"{commit}:refs/heads/question-{qid}")

    def get(self, qid: str, seen: str | None) -> tuple | None:
        """(the branch's commit, the answer of EVERY commit on it), or None when there is no such branch. Every one,
        because the newest alone could cover a NO-GO given between two looks (review of 64b74df5). A repository that
        does not answer raises. So does a branch that no longer holds `seen`, its commit at the last look: somebody
        took something back."""
        ref = f"refs/heads/claude/answer-{qid}"
        got = self.git("ls-remote", self.url, ref).split()
        if not got and seen is None:
            return None
        if len(got) != 2 or got[1] != ref or not re.fullmatch(r"[0-9a-f]{40}", got[0]):
            raise Refused("the repository's list of branches is not in its form")
        self.git("fetch", "-q", "--no-tags", self.url, got[0])
        if seen:
            self.git("merge-base", "--is-ancestor", seen, got[0])
        commits = self.git("rev-list", got[0]).split()
        if len(commits) > ANSWERS_MAX:
            raise Refused("there are too many answers to one question")
        return got[0], [self.blob(c) for c in commits]

    def blob(self, commit: str) -> bytes:
        """One commit's answer, or nothing when it holds none that could be one: no reason to miss the others."""
        try:
            if int(self.git("cat-file", "-s", f"{commit}:answer.json")) > ANSWER_MAX:
                return b""
            return self.git("cat-file", "blob", f"{commit}:answer.json").encode()
        except (Refused, UnicodeDecodeError):
            return b""


# ------------------------------------------------------------------- the two jobs

def ask(a: Ask) -> dict:
    m, mode = a.m, settings(a.m.bin / "ask.json")
    session = window(m.now(), ASK)
    sw.check_person(m)
    asked, done = questions(a, session), decisions(a, session)
    if any(d["verdict"] == "NO-GO" for d in done) or any("NO-GO" in q["answers"] for q in asked):
        return {"result": "NOT-ASKED", "why": ["a NO-GO stands for today"]}
    if len(asked) >= QUESTIONS:
        return {"result": "NOT-ASKED", "why": ["today's questions are used"]}
    box = Mailbox(a, mailbox(a)) if mode == "call" else None    # before anything is written: no half question
    u = sw.loaded(m)
    sw.check_unit(m, u)
    sw.check_paper(m, u)
    tag, commit = code(m, str(m.tree))
    books_tag, books_commit = code(m, sw.BOOKS_CLONE)
    facts = {"tag": tag, "commit": commit, "books_tag": books_tag, "books_commit": books_commit, "senders": senders(m)}
    sha = sw.rebuilt(m, session)
    if any(d["verdict"] == "GO" and sha in d["plan_sha"] and (d["tag"], d["commit"]) == (tag, commit) for d in done):
        return {"result": "NOT-ASKED", "why": ["a GO for this very list stands"], "plan_sha": sha}
    qid, secret = seal.new_question()
    data = packet(a, session, qid, sha, facts)
    locked = seal.lock(secret, qid, data)
    q = {"n": len(asked) + 1, "id": qid, "secret": secret, "session": str(session), "tag": tag, "commit": commit,
         "plan_sha": sha, "packet_sha256": hashlib.sha256(data).hexdigest(), "asked_at": json.loads(data)["asked_at"],
         "answers": []}
    keep(a, q)
    out = {"question": qid, "tag": tag, "plan_sha": sha, "packet_sha256": q["packet_sha256"], "why": []}
    if mode == "write":
        sw.write_new(a.folder / f"packet_{session}_{q['n']}.json", data.decode() + "\n", 0o600)
        return {"result": "WRITTEN", **out}
    sw.check_person(m)
    box.put(seal.question_words(qid, secret, str(session), "day", q["asked_at"]), qid, locked)
    return {"result": "ASKED", **out}


def file_verdict(a: Ask, q: dict, got: dict) -> str:
    """Write the decision in the approver's own form, under the next number. Every value but the verdict is this
    machine's own. `link`, not `replace`: a file somebody filed by hand in this very second is never overwritten."""
    session = dt.date.fromisoformat(q["session"])
    folder = a.m.state / "approvals"
    n = len(sw.read_approvals(folder, session, a.m.now(), a.m.owner)) + 1
    name = f"{session}_twin.md" if n == 1 else f"{session}_twin_{n}.md"
    text = "".join(f"{k}: {v}\n" for k, v in (
        ("verdict", got["verdict"]), ("book", "twin"), ("session", q["session"]), ("tag", q["tag"]), ("commit", q["commit"]),
        ("plan_sha", q["plan_sha"]), ("approved_at", a.m.now().isoformat())))
    text += (f"\n{sw.FILED_HERE} Question {q['id']}, asked {q['asked_at']}, answered {got['answered_at']}.\n"
             f"The packet's hash: {q['packet_sha256']}. The check's own file: {got['record_sha256']}.\n")
    sw.parse_approval(text, name)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".filing.")
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.link(tmp, folder / name)
    finally:
        os.unlink(tmp)
    return name


def take(a: Ask, q: dict, latest: bool, raws: list) -> dict | None:
    """One question's answers: the verdict filed, or a reason it is not. None when it was filed before. One genuine
    NO-GO among them decides, whatever came before or after it and whatever its date; a GO counts only when every
    answer on the branch is genuine."""
    genuine, bad = [], None
    for raw in raws:
        try:
            genuine.append(seal.read_answer(q["secret"], q["id"], q["packet_sha256"], raw))
        except seal.SealError as e:
            bad = bad or e
    got = next((g for g in genuine if g["verdict"] == "NO-GO"), None)
    if got is None:
        if bad:
            raise bad
        got = genuine[0]
        at = dt.datetime.fromisoformat(got["answered_at"])
        if at.tzinfo is None or not dt.datetime.fromisoformat(q["asked_at"]) <= at <= a.m.now():
            raise Refused("the answer is dated before its question or after now")
    if got["verdict"] in q["answers"] or "NO-GO" in q["answers"]:
        return None
    if got["verdict"] == "GO":
        if not latest:
            return None                                     # the later question cancelled it
        if any(d["verdict"] == "NO-GO" for d in decisions(a, dt.date.fromisoformat(q["session"]))):
            raise Refused("a GO arrived after a NO-GO of today and is not filed")
    name = file_verdict(a, q, got)
    q["answers"].append(got["verdict"])
    keep(a, q)
    return {"question": q["id"], "verdict": got["verdict"], "approval": name, "record_sha256": got["record_sha256"]}


def look(a: Ask) -> dict:
    if settings(a.m.bin / "ask.json") != "call":
        return {"result": "NOTHING", "why": []}
    session, why, filed = window(a.m.now(), LOOK), [], []
    asked = questions(a, session)
    if not asked:
        return {"result": "NOTHING", "why": []}
    box = Mailbox(a, mailbox(a))
    waiting = 0
    for q in asked:                                         # each on its own: one bad answer hides no other
        try:
            there = box.get(q["id"], q.get("seen"))
            got = take(a, q, q is asked[-1], there[1]) if there else None
            if there and q.get("seen") != there[0]:
                q["seen"] = there[0]
                keep(a, q)
            waiting += there is None
            filed += [got] if got else []
        except (Refused, seal.SealError) as e:
            why.append(str(e))
        except Exception as e:  # noqa: BLE001 -- a reason by its type; nothing was filed
            why.append(f"an answer could not be read: {type(e).__name__}")
    if not why and waiting and not any(q["answers"] for q in asked) and a.m.now().astimezone(NY).time() >= LAST_LOOK:
        why.append("no answer came today")                  # a failed job, so that the health board shows it
    if not why:
        sw.write_new(a.m.state / "looked.json", json.dumps({"session": str(session), "at": a.m.now().isoformat()}) + "\n", 0o600)
    return {"result": "FILED" if filed else "REFUSED" if why else "WAITING" if waiting else "NOTHING", "why": why, "filed": filed}


def rehearse(a: Ask, session: dt.date, sha: str) -> dict:
    """The whole journey with the market closed: the last dry send's real packet, the real repository and the real
    check. Its question is kept under a name `questions` never reads, so no answer to it can ever be filed. The check
    itself answers NO-GO, because the session is over: a verdict that comes back genuine is what is being tried."""
    m = a.m
    if settings(m.bin / "ask.json") != "call":
        raise Refused("a rehearsal asks the real check, so it needs mode call")
    now = m.now().astimezone(NY)
    if now.weekday() < 5 and dt.time(12, 55) <= now.time() < dt.time(16, 15):
        raise Refused("not between 12:55 and 16:15 on a weekday: the check would answer it in place of the day's question")
    if session > now.date() or (session == now.date() and now.time() < dt.time(16, 15)):
        raise Refused("only for a session that is over")
    box = Mailbox(a, mailbox(a))
    tag, commit = code(m, str(m.tree))
    books_tag, books_commit = code(m, sw.BOOKS_CLONE)
    qid, secret = seal.new_question()
    data = packet(a, session, qid, sha, {"tag": tag, "commit": commit, "books_tag": books_tag,
                                         "books_commit": books_commit, "senders": senders(m)})
    q = {"id": qid, "secret": secret, "packet_sha256": hashlib.sha256(data).hexdigest(), "asked_at": now.isoformat()}
    sw.write_new(a.folder / "rehearsal.json", json.dumps(q) + "\n", 0o600)
    box.put(seal.question_words(qid, secret, str(session), "rehearsal", q["asked_at"]), qid, seal.lock(secret, qid, data))
    return {"result": "REHEARSED", "why": [], "question": qid, "bytes": len(data)}


def rehearsed(a: Ask) -> dict:
    """What came back. It is shown and never filed."""
    q = json.loads(private(a.folder / "rehearsal.json", a.m.owner))
    there = Mailbox(a, mailbox(a)).get(q["id"], None)
    if there is None:
        return {"result": "WAITING", "why": []}
    got = seal.read_answer(q["secret"], q["id"], q["packet_sha256"], there[1][0])
    return {"result": "GENUINE", "why": [], "verdict": got["verdict"], "asked_at": q["asked_at"], "answered_at": got["answered_at"]}


def main(argv: list | None = None, a: Ask | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("job", choices=("ask", "look", "print-mode", "rehearse", "rehearsed"))
    ap.add_argument("--session", type=dt.date.fromisoformat, help="rehearse: the session of the last dry send")
    ap.add_argument("--sha", help="rehearse: that dry send's plan_sha")
    ap.add_argument("--tree", type=Path)
    ap.add_argument("--python", type=Path)
    args = ap.parse_args(argv)
    if args.job == "print-mode":
        print(settings(HERE / "ask.json"))
        return 0
    a = a or Ask(sw.Machine(tree=args.tree, python=args.python))
    with open(a.m.state / "ask.lock", "w") as lock:
        try:                                                # the two jobs never overlap: a question being made is
            fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if args.job == "look" else 0))
        except BlockingIOError:                             # not held up, and the next look is 5 minutes away
            print("a question is being made; this look is left out")
            return 0
        why: list = []
        if args.job == "rehearse":
            got = sw.attempt(why, rehearse, a, args.session, args.sha)
        else:
            got = sw.attempt(why, {"ask": ask, "look": look, "rehearsed": rehearsed}[args.job], a)
    line = {"at": a.m.now().astimezone(NY).isoformat(timespec="seconds"), "job": args.job,
            **(got or {"result": "FAILED", "why": why})}
    if line["result"] != "NOTHING":
        sw.write_record(a.m, line)
    print(json.dumps(line))
    return 1 if line["result"] in ("FAILED", "REFUSED") else 0


if __name__ == "__main__":
    sys.exit(main())
