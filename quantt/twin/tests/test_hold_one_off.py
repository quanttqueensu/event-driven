"""The switch of quantt/twin/hold_one.py OFF, or absent: the twin does what it did before the module
existed, to the byte. This file names nothing of that module at the top, so it also runs on 9c2f176d,
the commit before it. `send_records_9c2f176d.json` is what `days` returned THERE:

    git worktree add <dir> 9c2f176d; copy this file into its quantt/twin/tests; from <dir>:
    python3 -m quantt.twin.tests.test_hold_one_off > <here>/send_records_9c2f176d.json

Masked, because another branch may change them without touching this rule: the order of the list (the
send's sequence, and the ids and plan_sha that follow from it) and the backup slots; and the stub
Gateway's own noise: its contract ids, from Python's hash, and its clock, the machine's."""
from __future__ import annotations

import dataclasses
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

from quantt.twin import config, residues, run, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_residues import extra, held_name, write_extra
from quantt.twin.tests.test_verify import FILLS

DAY = "2026-11-27"
GOLDEN = Path(__file__).with_name("send_records_9c2f176d.json")


def everything(st, w, out, tmp) -> dict:
    """The orders placed, the printed text, and every file in the twin's state directory. The process
    id, the stub Gateway's clock and the seconds it took to answer are this machine's, and are masked."""
    files = {}
    for p in sorted(st["twin"].rglob("*")):
        if p.is_file() and p.name != ".transmit.lock":
            files[str(p.relative_to(st["twin"]))] = p.read_text()
    placed = [[s, o.action, o.totalQuantity, o.orderType, o.tif, o.orderRef] for _, s, o in w.placed]
    text = json.dumps({"placed": placed, "printed": out.getvalue(), "files": files}, sort_keys=True)
    for noise in (r'\\"pid\\": \d+', r'\\"server_skew_s\\": -?[\d.]+', r'\\"ack_s\\": [\d.]+',
                  r"server clock [+-][\d.]+s"):
        text = re.sub(noise, "<NOISE>" if "clock" in noise else r'\\"noise\\": 0', text)
    return json.loads(text.replace(str(tmp), "<TMP>"))


def one_day(tmp, position, recorded=None, cfg=None) -> dict:
    """The probe, the send and the verify of one session in which IBKR lists the events book's 6 TYX
    at `position`; `recorded`: the extra in residues.json."""
    st, w, mk, d, out = held_name(tmp, position)
    if cfg is not None:
        d.cfg = cfg
    write_extra(residues.RESIDUES_FILE, {"TYX": extra(recorded)} if recorded else {})
    codes = [run.probe(d), run.send(d)]
    if w.open:
        w.fill_all_at({**FILLS, "TYX": 30.0}, F.et(2026, 11, 27, 12, 59, 50))
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    codes.append(verify.verify(d))
    return {"codes": codes, **everything(st, w, out, tmp)}


CASES = {"whole": (6, None), "recorded": (7.3443, "1.3443"), "unrecorded": (7.3443, None), "changed": (7.5, "1.3443"),
         "mismatch": (8, None)}


def days(tmp, cfg=None) -> dict:
    out = {}
    for name, (position, recorded) in CASES.items():
        (tmp / name).mkdir()
        out[name] = one_day(tmp / name, position, recorded, cfg)
    return out


def _masked(day: dict) -> dict:
    """One day with the send's sequence and the backup slots taken out (module docstring)."""
    def walk(x, key=None):
        if isinstance(x, dict):
            return {k: ("<MASKED>" if k in ("plan_sha", "slots", "perm_id", "order_id", "exec_id", "con_id") else walk(v, k))
                    for k, v in x.items()}
        if isinstance(x, list):
            rows = [walk(v) for v in x]
            return sorted(rows, key=lambda r: json.dumps(r, sort_keys=True))
        return x
    files = {}
    for name, text in day["files"].items():
        if name.endswith(".jsonl"):
            files[name] = walk([json.loads(line) for line in text.splitlines()])
        elif name.endswith((".json", "STARTED")):
            files[name] = walk(json.loads(text))
        else:
            files[name] = text
    printed = sorted(re.sub(r"[0-9a-f]{64}", "<SHA>", day["printed"]).splitlines())
    return {"codes": day["codes"], "placed": walk(day["placed"]), "printed": printed, "files": files}


@pytest.fixture
def off():
    """The settings file as the release ships it, with the switch off whatever it ships: off is the way back
    (docs/RUNBOOK.md 9.7), so it must stay what it was before the rule existed."""
    assert config.CONFIG_PATH == config.REPO / "ops" / "twin" / "ibkr_twin.json"
    return dataclasses.replace(config.load(), hold_one_name=False)


def test_the_send_and_verify_records_are_those_of_the_commit_before(tmp_path, off):
    want = json.loads(GOLDEN.read_text())
    got = json.loads(json.dumps({k: _masked(v) for k, v in days(tmp_path, off).items()}))
    assert set(got) == set(want) == set(CASES)
    # What the probe adds since 2026-12-24, switch off or on (run.py `compare_with_ledger`), and nothing else: its
    # lines, one section of status.json, and exit 1 for the name two whole shares off, on which the send
    # already refused. The send and the verify, every other record and every other line are as they were.
    added = {c: [x for x in got[c]["printed"] if x.startswith(("PROBE OFF THE LEDGER ", "PROBE FAIL: 1 name(s)"))] for c in CASES}
    assert {c: len(x) for c, x in added.items()} == {"whole": 0, "recorded": 0, "unrecorded": 1, "changed": 1, "mismatch": 2}
    assert added["unrecorded"] == ["PROBE OFF THE LEDGER TYX: IBKR 7.3443, the ledger +6, difference +1.3443"]
    assert (want["mismatch"]["codes"], got["mismatch"]["codes"]) == ([0, *got["mismatch"]["codes"][1:]], [1, *want["mismatch"]["codes"][1:]])
    got["mismatch"]["codes"][0] = 0
    for case in CASES:
        got[case]["printed"] = [x for x in got[case]["printed"] if x not in added[case]]
        assert got[case]["files"]["status.json"].pop(run.COMPARED)["names"] == ([] if case in ("whole", "recorded") else ["TYX"])
        # The verify's `held_books` (2026-12-24, the books the twin held and why): one empty key on a day that traded.
        assert got[case]["files"][f"{DAY}/verify.json"].pop("held_books", {}) == {}
        for part in want[case]:
            assert got[case][part] == want[case][part], (case, part)
    assert got["whole"]["codes"] == [0, 0, 0] and len(got["whole"]["placed"]) >= 5     # the day traded
    assert got["unrecorded"]["codes"][1] == run.EXIT_REFUSED and got["unrecorded"]["placed"] == []


def test_absent_off_and_the_strict_reader_leave_the_same_bytes(tmp_path, monkeypatch, off):
    """Unmasked: every file, the printed text and the order list in sequence, for the key absent, for
    the key false, and with the whole of hold_one.py replaced by functions that raise."""
    from quantt.twin import hold_one
    doc = json.loads(config.CONFIG_PATH.read_text())
    got = {}
    for name in ("absent", "false"):
        body = {k: v for k, v in doc.items() if k != "hold_one_name"}
        if name == "false":
            body["hold_one_name"] = False
        p = tmp_path / f"{name}.json"
        p.write_text(json.dumps(body))
        (tmp_path / name).mkdir()
        got[name] = days(tmp_path / name, config.load(p))

    def never(*a, **kw):
        raise AssertionError("hold_one.py ran with its switch off")
    for f in ("judge", "explain", "book_errors", "in_words", "_fraction", "mark", "last_orders"):
        monkeypatch.setattr(hold_one, f, never)
    monkeypatch.setattr(hold_one, "read_rows", lambda rows, rule, *a, **kw: (*residues.positions_apart(rows), {}))
    monkeypatch.setattr(hold_one, "reopen", lambda read, rule: read)
    monkeypatch.setattr(hold_one, "note", lambda *a, **kw: None)
    (tmp_path / "strict").mkdir()
    got["strict"] = days(tmp_path / "strict", off)
    assert got["absent"] == got["false"] == got["strict"]
    assert not any("hold_one" in json.dumps(x) for x in got.values())


if __name__ == "__main__":                       # writes the golden file (module docstring)
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    residues.RESIDUES_FILE = tmp / "residues.json"
    json.dump({k: _masked(v) for k, v in days(tmp).items()}, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    shutil.rmtree(tmp)
