"""The lock on a question and the seal on its answer, for the daily check of the IBKR twin's PAPER list.

WHY A SECRET PER QUESTION (2026-12-29). The machine that trades asks, and a check that runs elsewhere answers. Many
agents can write where answers arrive, all under one login, so who wrote a file proves nothing. The machine
therefore makes a random secret for each question and sends it with the question. An answer counts only if it is
sealed with that secret, and the secret is worth nothing after that one question. A key kept for good was
turned down: the only place a cloud run could keep one can be read by every other run there.

NOT GOOD ENOUGH FOR REAL MONEY: whoever can read the private repository the question travels in, an agent on the same
login included, could seal a GO. The team lead accepted that for the paper account (docs/SYSTEM.md 5, 2026-12-29).

Used on both sides, so the two can never disagree about a byte: by root on the machine (twin_ask.py) and by the
check (ops/twin/judge_packet.py). Standard library and the openssl program; no secret is ever on a command line.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess

PURPOSE = "quantt IBKR twin PAPER order list, version 1"
SECRET, ID, SHA = re.compile(r"[0-9a-f]{64}"), re.compile(r"[0-9a-f]{32}"), re.compile(r"[0-9a-f]{64}")
SIGNED = ("v", "id", "verdict", "answered_at", "packet_sha256", "record_sha256")     # record: the check's own file
CIPHER = ["openssl", "enc", "-aes-256-ctr", "-md", "sha256", "-pbkdf2", "-iter", "10000", "-pass", "env:LOCK"]


class SealError(RuntimeError):
    """Not genuine, or not readable. The words never hold a secret or what a file holds."""


WORDS = re.compile(r"question: ([0-9a-f]{32})\nsecret: ([0-9a-f]{64})\nsession: (\d{4}-\d\d-\d\d)\nkind: (day|rehearsal)\nasked_at: (\S+)\n")


def question_words(qid: str, secret: str, session: str, kind: str, asked_at: str) -> bytes:
    """What travels beside the packet. The check picks its question by the last three."""
    text = f"question: {qid}\nsecret: {secret}\nsession: {session}\nkind: {kind}\nasked_at: {asked_at}\n"
    if not WORDS.fullmatch(text):
        raise SealError("the question is not in its form")
    return text.encode()


def new_question() -> tuple:
    """(number, secret)."""
    return secrets.token_hex(16), secrets.token_hex(32)


def _key(secret: str, qid: str, use: str) -> bytes:
    """One key for each use, so that nothing made for one can pass for another."""
    if not SECRET.fullmatch(secret) or not ID.fullmatch(qid):
        raise SealError("the question's number or secret is not in its form")
    return hmac.new(bytes.fromhex(secret), f"{PURPOSE}|{qid}|{use}".encode(), hashlib.sha256).digest()


def _openssl(secret: str, qid: str, data: bytes, *more: str) -> bytes:
    # The key goes in the program's own environment, which only its user can read; an argument shows in `ps`.
    r = subprocess.run([*CIPHER, *more], input=data, capture_output=True, timeout=30,
                       env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LOCK": _key(secret, qid, "lock").hex()})
    if r.returncode != 0:
        raise SealError(f"openssl ended with exit {r.returncode}")
    return r.stdout


def lock(secret: str, qid: str, data: bytes) -> bytes:
    body = _openssl(secret, qid, data, "-salt")
    return hmac.new(_key(secret, qid, "proof"), body, hashlib.sha256).hexdigest().encode() + b"\n" + body


def unlock(secret: str, qid: str, locked: bytes) -> bytes:
    """The bytes, only if not one of them was changed. The proof is checked before anything is opened."""
    proof, _, body = locked.partition(b"\n")
    want = hmac.new(_key(secret, qid, "proof"), body, hashlib.sha256).hexdigest().encode()
    if not hmac.compare_digest(proof, want):
        raise SealError("the packet is not the one this question locked")
    return _openssl(secret, qid, body, "-d")


def _seal(secret: str, qid: str, a: dict) -> str:
    text = json.dumps([PURPOSE, *(a[k] for k in SIGNED)], separators=(",", ":"))
    return hmac.new(_key(secret, qid, "answer"), text.encode(), hashlib.sha256).hexdigest()


def answer(secret: str, qid: str, *, verdict: str, answered_at: str, packet: bytes, record: bytes) -> bytes:
    """What the check sends back. `packet` is the bytes it opened and judged: their hash is taken here and never
    from anything the check was told."""
    if verdict not in ("GO", "NO-GO"):
        raise SealError("a verdict is GO or NO-GO")
    a = {"v": 1, "id": qid, "verdict": verdict, "answered_at": answered_at,
         "packet_sha256": hashlib.sha256(packet).hexdigest(), "record_sha256": hashlib.sha256(record).hexdigest()}
    return (json.dumps({**a, "seal": _seal(secret, qid, a)}, sort_keys=True) + "\n").encode()


def read_answer(secret: str, qid: str, packet_sha256: str, raw: bytes) -> dict:
    """The answer, only if it was sealed with this question's secret and is about this question's packet."""
    try:
        a = json.loads(raw.decode("ascii"))
    except ValueError:
        raise SealError("the answer is not in its form") from None
    if not isinstance(a, dict) or set(a) != {*SIGNED, "seal"} or type(a["v"]) is not int or a["v"] != 1 \
            or not all(isinstance(a[k], str) for k in a if k != "v"):
        raise SealError("the answer is not in its form")
    if not hmac.compare_digest(a["seal"].encode(), _seal(secret, qid, a).encode()):
        raise SealError("the answer is not sealed with this question's secret")
    if a["id"] != qid or a["packet_sha256"] != packet_sha256 or a["verdict"] not in ("GO", "NO-GO") \
            or not SHA.fullmatch(a["record_sha256"]):
        raise SealError("the answer is not about this question")
    return a
