"""The person's stop file at the send (config.PERSON_OFF), and the dry send's words as the machine's own switch reads
them (quantt/deploy/vm/twin_switch.py; docs/RUNBOOK.md 9.11). A change of those words fails here, before the switch
would refuse every session for not knowing them."""
from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path

import pytest

from quantt.deploy.tests.test_twin_switch import S
from quantt.twin import config, run
from quantt.twin.tests.test_send import armed, world_and_books


def test_the_real_dry_send_is_read_and_its_halt_is_seen(tmp_path):
    """The words this job reads are the twin's own, taken from a real dry run on the twin's fakes."""
    st, tw, mk, d, out = world_and_books(tmp_path)
    armed(st)
    assert run.send(d, dry=True) == S.EXIT_DRY
    text = out.getvalue()
    day = dt.date.fromisoformat(re.search(r"twin dry (\S+)", text)[1])

    class M:
        tree = python = bin = Path("/x")
        now = staticmethod(lambda: mk.now)
        out = staticmethod(lambda cmd, timeout, ok: text)
    if ", close 13:00" in text:                                            # the fakes' day closes early
        with pytest.raises(S.Refused, match="closes at 13:00"):
            S.rebuilt(M, day)
        text = text.replace(", close 13:00", ", close 16:00")
    assert S.rebuilt(M, day) == re.search(r"plan_sha (\w{64})", text)[1]
    (st["twin"] / "HALT").write_text("stop\n")
    out.truncate(0); out.seek(0)
    run.send(d, dry=True)
    text = out.getvalue().replace(", close 13:00", ", close 16:00")
    with pytest.raises(S.Refused, match="halt"):
        S.rebuilt(M, day)


def test_the_send_itself_obeys_the_stop_file_and_calls_it_a_choice(tmp_path, monkeypatch):
    st, tw, mk, d, out = world_and_books(tmp_path)
    armed(st)
    monkeypatch.setattr(config, "PERSON_OFF", tmp_path / "PERSON_SAYS_OFF")
    os.symlink("/nowhere", config.PERSON_OFF)
    assert run.send(d) == run.EXIT_REFUSED and tw.placed == []
    assert "a person says off" in out.getvalue() and "halt" in run.BY_CHOICE
    os.unlink(config.PERSON_OFF)
    assert run.send(d) == run.EXIT_SENT and tw.placed
