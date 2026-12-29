"""Without `crash_budget` a session at IBKR is the old code's byte for byte: the pin was made on 5cca67a4.

HOW THE PIN WAS MADE. This file copied into a `git archive` of 5cca67a4, `print(pin(Path(<empty dir>)))` run there in a
fresh process, then on this tree: identical. Never edit it by hand; re-derive it the same way. The Alpaca sessions
are pinned by test_bp_shortfall_noop.py and quantt/session/tests/test_broker_switch_noop.py. Fixtures only."""
import hashlib
from pathlib import Path

from quantt.sleeves.tests import test_broker_switch_events as ts
from quantt.sleeves.tests import test_run as tr
from quantt.sleeves.tests.test_bp_shortfall_noop import world

PIN = "8bbc7239dfce700610eb65e6dba8be23ac7d9b9c17eaac8ea3911af4e1979863"


def pin(tmp: Path) -> str:
    w = world(tmp / "w")
    ts.switch_on(w)
    ts.twin(w)
    codes = [tr.do_plan(w), tr.do_send(w), tr.do_verify(w)]
    files = "".join(f"{p.relative_to(w.state)}\n{p.read_text()}" for p in sorted(w.state.rglob("*")) if p.is_file())
    return hashlib.sha256(f"{codes}{files}{w.out.getvalue()}".replace(str(tmp), "<WORK>").encode()).hexdigest()


def test_a_book_without_the_key_is_the_old_codes_byte_for_byte(tmp_path):
    assert pin(tmp_path) == PIN
