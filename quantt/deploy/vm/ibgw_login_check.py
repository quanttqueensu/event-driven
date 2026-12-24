"""Is the IB Gateway logged in? One API handshake, READ ONLY, standard library only.

    runuser -u quantt -- /usr/bin/python3 -I -B ibgw_login_check.py --port 4002 \\
        --lock <the twin's state>/.gateway.lock --wait 30

Run by ibgw_watchdog.sh (root) as user quantt: the port filter lets nobody else reach the API port.
install_twin_vm.sh copies it to /opt/quantt-ibgw/bin, root-owned.

WHY (2026-12-24). The watchdog of 2026-12-21 saw only a CLOSED port. A Gateway can also keep the port
open while it is not logged in: IBC's issue 345 records one stuck behind a login dialog where "Port 4002
stays LISTEN but the API does not respond (handshake times out)" [V: github.com/IbcAlpha/IBC/issues/345,
the comment of 2026-05-11, read 2026-12-24]. So the question is put to the Gateway itself.

THE TEST OF "LOGGED IN" is ib_async's own test of an open session (client.py, the pinned 2.1.0): the
Gateway answers the version handshake and then sends BOTH a next order id and at least one managed
account. Nothing after that is asked: no positions, no orders, no executions, so one slow reply to a
heavier request cannot read as a logout. A Gateway that answers but has lost its link to IBKR counts as
logged in here: IBKR says that link is restored by itself, and a restart would not restore it.

WHY NOT THE TWIN'S OWN CLIENT (quantt/broker/ibkr.py, and the login check built on 2026-11-30, branch
sat-release-20261128). The VM has 944 MB. That client imports ib_async and asyncio and syncs the account
at every connect; this is one small process for under a second when the Gateway is well.

IT CANNOT TRADE. It sends two messages, the version greeting and startApi, and holds no code for a third.
It prints a COUNT of accounts, never an id. It takes the twin's Gateway session lock (quantt/broker/ibkr.py,
THE SESSION LOCK) WITHOUT waiting and holds it for at most --wait seconds, under the 90 s a twin job
waits for it (quantt/twin/config.py TWIN_LOCK_WAIT_S). A held lock means a twin command is using the
Gateway: nothing is asked.

EXIT CODES, which the watchdog acts on. 41 is the only one that can lead to a restart, and it is far from
1 and 2 on purpose: Python exits 1 on an uncaught error and 2 on a bad argument, and a bug here must never
restart a healthy Gateway (the lesson of the 2026-11-30 build's release check, E-2026-11-30-66).
  0   logged in
  3   not judged: the session lock is held, or the Gateway says this client id is in use
  41  NOT logged in: refused, hung up, or no session within --wait seconds
  20  the check could not run, or the answer is not one it understands (a changed protocol is not a logout)
"""
from __future__ import annotations

import argparse
import fcntl
import os
import socket
import struct
import sys
import time

LOGGED_IN, NOT_JUDGED, CANNOT_RUN, NOT_LOGGED_IN = 0, 3, 20, 41
# Not one of the twin's (31-34; staging 41-44, install_twin_vm.sh IDS), so it can never displace one.
CLIENT_ID = 35
# ib_async 2.1.0's MinClientVersion and MaxClientVersion (pinned to the library by a test): the same offer
# the twin makes, so the Gateway answers both in the same plain-text form.
VERSIONS = (157, 178)
MSG_ERROR, MSG_NEXT_ID, MSG_ACCOUNTS, MSG_START_API = 4, 9, 15, 71
ID_IN_USE = "326"            # IBKR: "Unable to connect as the client id is already in use"
MAX_MESSAGE = 1 << 20        # a longer "message" is not IBKR's: refuse it rather than read it into 944 MB


class NotUnderstood(Exception):
    """An answer that is not the API's. Never read as logged out."""


def frame(body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + body


def greeting() -> bytes:
    return b"API\0" + frame(b"v%d..%d" % VERSIONS)


def start_api(client_id: int) -> bytes:
    return frame(b"".join(str(f).encode() + b"\0" for f in (MSG_START_API, 2, client_id, "")))


def session(sock: socket.socket, deadline: float) -> tuple:
    """(exit code, one line) from a connected socket, by `deadline` (time.monotonic)."""
    buf = b""

    def message() -> list:
        nonlocal buf
        while True:
            if len(buf) >= 4:
                n = struct.unpack(">I", buf[:4])[0]
                if n > MAX_MESSAGE:
                    raise NotUnderstood(f"a message of {n} bytes")
                if len(buf) >= 4 + n:
                    body, buf = buf[4:4 + n], buf[4 + n:]
                    return body.decode("ascii", "backslashreplace").split("\0")
            left = deadline - time.monotonic()
            if left <= 0:
                raise socket.timeout()
            sock.settimeout(left)
            chunk = sock.recv(65536)
            if not chunk:
                raise ConnectionResetError("the Gateway hung up")
            buf += chunk

    sock.sendall(greeting())
    hello = message()
    if not hello[0].isdigit():
        raise NotUnderstood("the greeting's answer is not a version")
    sock.sendall(start_api(CLIENT_ID))
    next_id, accounts = False, 0
    while not (next_id and accounts):
        m = message()
        if m[0] == str(MSG_NEXT_ID):
            next_id = True
        elif m[0] == str(MSG_ACCOUNTS) and len(m) > 2:
            accounts = len([a for a in m[2].split(",") if a])
        elif m[0] == str(MSG_ERROR) and len(m) > 3 and m[3] == ID_IN_USE:
            return NOT_JUDGED, f"client id {CLIENT_ID} is in use at the Gateway"
    return LOGGED_IN, f"logged in: API version {hello[0]}, {accounts} account(s)"


def check(port: int, lock: str, wait: float) -> tuple:
    try:
        # Never created here: the installer makes it once, and a second file would lock nothing.
        fd = os.open(lock, os.O_RDWR | os.O_NOFOLLOW)
    except OSError as e:
        return CANNOT_RUN, f"cannot open the Gateway session lock ({type(e).__name__})"
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return NOT_JUDGED, "a twin command holds the Gateway session lock"
        os.ftruncate(fd, 0)                     # who holds it, as quantt/broker/ibkr.py writes it
        os.pwrite(fd, f"pid {os.getpid()} client {CLIENT_ID} mode login-check\n".encode(), 0)
        deadline = time.monotonic() + wait
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=wait) as sock:
                return session(sock, deadline)
        except socket.timeout:
            return NOT_LOGGED_IN, f"port {port} is open but gave no API session within {wait:g}s"
        except ConnectionError as e:
            return NOT_LOGGED_IN, f"port {port}: {type(e).__name__} before an API session"
        except NotUnderstood as e:
            return CANNOT_RUN, f"port {port} answered with something that is not the API's: {e}"
    finally:
        os.close(fd)                            # closing the descriptor drops the lock


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ibgw_login_check.py", description=__doc__.split("\n")[0])
    ap.add_argument("--port", required=True, type=int)
    ap.add_argument("--lock", required=True)
    ap.add_argument("--wait", required=True, type=float)
    a = ap.parse_args(argv)
    code, why = check(a.port, a.lock, a.wait)
    print(why)
    return code


if __name__ == "__main__":
    sys.exit(main())
