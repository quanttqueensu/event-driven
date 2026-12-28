"""STK, RVT and RMT arriving in shares (docs/RUNBOOK.md 9.10), on fakes, each recorded by the command a person runs:
a name sold since its ex-date, bought back, or short; one, two or three in a release; days apart; whole shares; cash.
`stock_distributions` was built for TY, which the ledger still held. Counts are made up; the terms are the file's."""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from ops import record_prepared_distribution as rpd
from ops.tests.test_record_prepared_distribution import PUBLISHED, pasted
from quantt.twin import announced, run, verify
from quantt.twin.__main__ import main as command
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_residues import extra, write_extra
from quantt.twin.tests.test_send import A, S, armed, world_and_books
from quantt.twin.tests.test_verify import FILLS

DAY = S.isoformat()
REPO = str(Path(__file__).resolve().parents[3])
SLUG = "events/specdiv_wait"
OTHERS = {"PDI", "NAD", "IWM", "MHD"}                 # every name the three books trade but the three paid in shares
PRICES = {"RVT": 15.0, "RMT": 11.0, "STK": 39.0}
HELD = {"RVT": 100, "RMT": 50, "STK": -90}            # at the ex-date
RVT, RMT, STK = 8.2991, 7.3148, -30.4600              # what each then pays
PRICE = ["--price", PUBLISHED["price"], "--source", PUBLISHED["source"]]          # STK is recorded only with it (RUNBOOK 9.10)


@pytest.fixture(autouse=True)
def _ready(tmp_path, monkeypatch):
    """A copy of the prepared file as it was before anything was recorded: these must pass on the release that records
    a name, and they never write in the shipped file."""
    doc = {s: {k: v for k, v in e.items() if k != rpd.DONE} if s != "_note" else e
           for s, e in json.loads(rpd.PREPARED_FILE.read_text()).items()}
    p = tmp_path / "prepared_distributions.json"
    p.write_text(json.dumps(doc))
    monkeypatch.setattr(rpd, "PREPARED_FILE", p)
    return p


def account(tmp_path, ibkr: dict, held: dict | None = None, wants: dict | None = None, *, on: bool = False):
    """The events slug SLUG holds `held`, and its plan wants `wants` beside its IWM and PDI. IBKR lists `ibkr`. `on` is
    `hold_one_name`, set here so that the shipped file's switch does not decide what these tests are about."""
    st, w, mk, d, out = world_and_books(tmp_path)
    d.cfg = dataclasses.replace(d.cfg, hold_one_name=on)
    F.write_events_plan(st["events"], S, A, {"specdiv_wait": {"IWM": -10, "PDI": 5, **(wants or {})},
                                             "pead_small_long": {"IWM": -5}}, {}, {"IWM": 229.0, "PDI": 19.9, **PRICES})
    if held:
        led = json.loads((st["twin"] / "ledger.json").read_text())
        led["sleeves"][SLUG] = {"shares": dict(held), "cash": 0.0, "stale_sessions": 0}
        (st["twin"] / "ledger.json").write_text(json.dumps(led))
    w.positions.update(ibkr)
    mk.prints.update(PRICES)
    armed(st)
    return st, w, mk, d, out


def record(p, ibkr: dict, held: dict | None = None, since: str = DAY) -> int:
    """RUNBOOK 9.10's command, once for each name in `ibkr`, on the two outputs a person pastes."""
    for s, q in ibkr.items():
        f = Path(p).with_name("pasted.txt")
        f.write_text(pasted(s, str(q), str((held or {}).get(s, 0)), str(HELD[s])))
        if code := rpd.main(["--symbol", s, "--read", str(f), "--held", str(HELD[s]), "--ruling", "test", "--since", since,
                             *(PRICE if s == "STK" else [])], p,
                            today=dt.date(2026, 12, 30)):
            return code
    return 0


def sent(w):
    return {s for _, s, _ in w.placed}


def close_and_verify(w, mk, d, **arrives):
    """The close, then what IBKR adds, then the 17:45 verify."""
    w.fill_all_at({**FILLS, **PRICES}, F.et(2026, 11, 27, 12, 59, 50))
    for s, q in arrives.items():
        w.positions[s] = w.positions.get(s, 0) + q
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    return verify.verify(d)


def booked(st):
    """The slug's holdings of the three names, after a verify that booked the day and passed."""
    v = json.loads((st["twin"] / DAY / "verify.json").read_text())
    assert v["ledger_applied"] and v["ok"] and not v["quarantine"]["held"] and v["slug_pnl"][SLUG] is not None
    led = json.loads((st["twin"] / "ledger.json").read_text())["sleeves"][SLUG]["shares"]
    return {s: q for s, q in led.items() if s in PRICES}


# {case: (IBKR, the ledger, the plan)}
CASES = {
    "sold since the ex-date": ({"RVT": RVT}, {}, {}),
    "sold, and a sleeve wants it again": ({"RVT": RVT}, {}, {"RVT": 30}),
    "bought again, and the plan adds": ({"RVT": 70 + RVT}, {"RVT": 70}, {"RVT": 90}),
    "bought again, and the plan sells": ({"RVT": 70 + RVT}, {"RVT": 70}, {}),
    "long at the ex-date, short now": ({"RVT": -30 + RVT}, {"RVT": -30}, {"RVT": -35}),
    "whole shares": ({"RVT": 8.0}, {}, {}),
    "whole shares, both": ({"RVT": 8.0, "RMT": 7.0}, {}, {}),
    "both, sold": ({"RVT": RVT, "RMT": RMT}, {}, {}),
    "both, one bought again": ({"RVT": 70 + RVT, "RMT": RMT}, {"RVT": 70}, {"RVT": 90}),
    "a short, a third larger": ({"STK": -90 + STK}, {"STK": -90}, {"STK": -90}),
    "a short, and the plan covers it": ({"STK": -90 + STK}, {"STK": -90}, {}),
    "a short, larger since the ex-date": ({"STK": -120 + STK}, {"STK": -120}, {"STK": -130}),
    "a short, covered since": ({"STK": STK}, {}, {}),
    "a short, in whole shares": ({"STK": -120.0}, {"STK": -90}, {"STK": -90}),
    "all three": ({"STK": -90 + STK, "RVT": RVT, "RMT": RMT}, {"STK": -90}, {"STK": -90}),
}


@pytest.mark.parametrize("on", [False, True])
@pytest.mark.parametrize("case", CASES)
def test_recorded_every_other_name_trades_and_the_day_books(tmp_path, _no_residues, case, on):
    ibkr, held, wants = CASES[case]
    ibkr = {s: round(q, 4) for s, q in ibkr.items()}
    st, w, mk, d, out = account(tmp_path, ibkr, held, wants, on=on)
    if not on:
        assert run.send(d) == run.EXIT_REFUSED and not w.placed                   # nothing recorded: no book trades
    assert record(_no_residues, ibkr, held) == 0
    assert command(["check-books-clone", "--clone", REPO]) == 0                   # the check before the clone moves
    assert run.probe(d) == 0 and run.send(d) == 0, out.getvalue()
    assert sent(w) == OTHERS
    assert set(run.started_send_record(st["twin"] / DAY)["stock_distributions"]) == set(ibkr)
    assert close_and_verify(w, mk, d) == 0, out.getvalue()
    assert booked(st) == held


@pytest.mark.parametrize("ibkr, recorded, gate", [
    ({"RVT": RVT, "RMT": RMT}, {"RVT": RVT}, "ibkr_read"),                        # two came, one is recorded
    ({"RVT": RVT}, {"RVT": RVT, "RMT": RMT}, "residues"),                         # one came, both are recorded
    ({}, {"RVT": RVT}, "residues"), ({}, {"STK": STK}, "residues"),               # recorded early, or paid in cash
    ({"RVT": 8.0}, {"RVT": RVT}, "residues"),
    ({"RVT": 1 + RVT}, {"RVT": RVT}, "ledger"),                                   # a share more than was recorded
    ({"RVT": RVT, "PDI": 1}, {"RVT": RVT}, "ledger"),                             # any other name is compared as before
    ({"RVT": RVT, "NEW": 0.5}, {"RVT": RVT}, "ibkr_read")])
def test_anything_but_exactly_what_ibkr_shows_stops_every_book(tmp_path, _no_residues, ibkr, recorded, gate):
    st, w, mk, d, out = account(tmp_path, ibkr)
    assert record(_no_residues, recorded) == 0
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert [r["gate"] for r in run.latest_send_record(st["twin"] / DAY)["refusals"]] == [gate]


@pytest.mark.parametrize("ibkr, held, wants", [({}, {}, {"RVT": 30}), ({"STK": -90}, {"STK": -90}, {})])
def test_paid_or_charged_in_cash_needs_no_record_and_the_name_trades(tmp_path, ibkr, held, wants):
    st, w, mk, d, out = account(tmp_path, ibkr, held, wants)
    assert run.probe(d) == 0 and run.send(d) == 0, out.getvalue()
    assert sent(w) == OTHERS | set(wants or held)
    assert close_and_verify(w, mk, d) == 0 and booked(st) == wants


def test_stk_first_and_the_others_in_a_later_release(tmp_path, _no_residues):
    """STK is recorded and the day books with it; the two come in the night, and are recorded beside it."""
    st, w, mk, d, out = account(tmp_path, {"STK": -90 + STK}, {"STK": -90}, {"STK": -90})
    assert record(_no_residues, {"STK": -90 + STK}, {"STK": -90}) == 0
    assert run.send(d) == 0 and close_and_verify(w, mk, d) == 0, out.getvalue()
    w.positions.update({"RVT": RVT, "RMT": RMT})
    mk.now = F.et(2026, 11, 30, 9, 0, 5)
    assert run.probe(d) == 1
    assert record(_no_residues, {"RVT": RVT, "RMT": RMT}, since="2026-11-30") == 0
    assert run.probe(d) == 0, out.getvalue()


def test_a_day_left_unbooked_books_with_only_what_had_come_by_then(tmp_path, _no_residues):
    """RVT is there at the evening's verify, which cannot book; RMT comes in the night. The record of both serves
    today and not that evening's saved rows, so the day is booked first, on the record of RVT alone."""
    st, w, mk, d, out = account(tmp_path, {}, {}, {"RVT": 30})
    assert run.send(d) == 0 and close_and_verify(w, mk, d, RVT=RVT) == 1, out.getvalue()
    w.positions["RMT"] = RMT
    mk.now = F.et(2026, 11, 30, 9, 0, 5)
    assert record(_no_residues, {"RVT": 30 + RVT}, {"RVT": 30}) == 0
    alone = _no_residues.read_text()
    assert record(_no_residues, {"RMT": RMT}, since="2026-11-30") == 0
    assert verify.verify(d, date=S) == 1 and "RMT: IBKR lists it on 0 rows" in out.getvalue()
    both = _no_residues.read_text()
    _no_residues.write_text(alone)
    (st["twin"] / DAY / verify.UNBOOKED_FILE).unlink(missing_ok=True)
    assert verify.verify(d, date=S) == 0, out.getvalue()
    assert booked(st) == {"RVT": 30}
    _no_residues.write_text(both)
    assert run.probe(d) == 0, out.getvalue()


@pytest.mark.parametrize("figure", ["FILL IN: IBKR's figure less the ledger's", None, ""])
def test_an_entry_without_its_figure_is_refused_before_the_clone_moves_and_by_every_phase(
        tmp_path, _no_residues, capsys, figure):
    st, w, mk, d, out = account(tmp_path, {"RVT": RVT})
    write_extra(_no_residues, {"RVT": extra(figure)})
    assert command(["check-books-clone", "--clone", REPO]) == 1
    said = capsys.readouterr().out
    assert "FAIL check-books-clone" in said and "stock distribution RVT: shares is" in said
    assert run.probe(d) == 1 and run.send(d) == run.EXIT_REFUSED and not w.placed


# -- the checker's script, as docs/RUNBOOK.md 9.10 prints it ---------------------------------------------------

def printed(st, start: str, only: bool = False, **swaps):
    """The runbook's block that begins with `start`, as a person pastes it, in a shell; only the user, the folder and
    `swaps` differ. `only`: its first command, up to the end of the script it carries."""
    text = (Path(REPO) / "docs" / "RUNBOOK.md").read_text()
    assert text.count("```bash\n" + start) == 1
    block = start + text.split(start)[1].split("```\n")[0]
    here = {} if only else {"sudo -u quantt python3": f"'{sys.executable}'", "/home/quantt/quantt_state/twin": str(st["twin"])}
    block = block.split("\nEOF\n")[0] + "\nEOF\n" if only else block
    for a, b in {**here, **swaps}.items():
        assert block.count(a) == 1
        block = block.replace(a, b)
    return subprocess.run(["sh", "-c", block], capture_output=True, text=True)


TODAY = "{} OF 2026-12-30 14:31 New York\n"                       # what 9.10 prints above each output, on the day `rpd.main` is given


def checkers_lines(st, *names) -> list:
    """The script's lines, less its first one, which has the day."""
    got = printed(st, "sudo -u quantt python3 -I - STK RVT RMT <<'EOF'\n", **{"STK RVT RMT": " ".join(names), "2026-12-01": "2026-11-01"})
    assert got.returncode == 0 and not got.stderr, got.stderr
    first, *rest = got.stdout.splitlines()
    assert rpd.TAKEN.fullmatch(first)[1] == "SCRIPT" and first[10:20] == dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    return rest


def test_the_checkers_script_shows_what_was_sent_what_was_executed_and_what_ibkr_held(tmp_path):
    st, w, mk, d, out = account(tmp_path, {"STK": -90}, {"STK": -90}, {"STK": -100})
    assert run.send(d) == 0 and close_and_verify(w, mk, d) == 0, out.getvalue()
    assert checkers_lines(st, "STK", "RVT") == [
        "STK ledger -100 booked to 2026-11-27", f"   {DAY} sent -10 executed -10.0 in 1 order(s), IBKR held -100.0",
        "RVT ledger 0 booked to 2026-11-27", f"   {DAY} sent 0 executed 0 in 0 order(s), IBKR held 0"]


def test_the_checkers_script_shows_an_order_filled_twice(tmp_path):
    st, w, mk, d, out = account(tmp_path, {"STK": -90}, {"STK": -90}, {"STK": -100})
    assert run.send(d) == 0 and close_and_verify(w, mk, d) == 0, out.getvalue()
    p = st["twin"] / DAY / verify.RAW_FILE
    raw = json.loads(p.read_text())
    one = next(r for r in raw["executions"] if r["symbol"] == "STK")
    raw["executions"].append({**one, "exec_id": "AGAIN", "perm_id": 1})
    next(r for r in raw["positions"] if r["symbol"] == "STK")["position"] = -110.0
    p.write_text(json.dumps(raw))
    assert checkers_lines(st, "STK")[1] == f"   {DAY} sent -10 executed -20.0 in 2 order(s), IBKR held -110.0"
    p.unlink()
    assert checkers_lines(st, "STK")[1] == f"   {DAY} sent -10 NO ROWS SAVED"


@pytest.mark.parametrize("taken_out", [False, True])
def test_whole_shares_before_the_verify_hold_every_book_until_the_entry_is_taken_out(tmp_path, _no_residues, taken_out):
    """Rehearsal of 2026-12-24: recorded, and the probe good, and still no book trades. The runbook's command ends it."""
    st, w, mk, d, out = account(tmp_path, {})
    assert run.send(d) == 0 and close_and_verify(w, mk, d, RVT=8.0) == 1, out.getvalue()
    q = json.loads((st["twin"] / "quarantine.json").read_text())["symbols"]["RVT"]
    assert (q["ibkr_position"], q["ledger_shares"]) == (8, 0)
    assert record(_no_residues, {"RVT": 8.0}) == 0
    day, w.executions = dt.date(2026, 11, 30), []
    F.write_core_plan(st["cef"], "cef", day, S, {"PDI": 110, "NAD": -50}, {"PDI": 100, "NAD": -50}, {"PDI": 19.9, "NAD": 12.1})
    F.write_core_plan(st["c4"], "c4", day, S, {"MHD": 30, "NAD": 20}, {"MHD": 30, "NAD": 20}, {"MHD": 11.0, "NAD": 12.1})
    F.write_events_plan(st["events"], day, S, {"specdiv_wait": {"IWM": -10, "PDI": 5}, "pead_small_long": {"IWM": -5}}, {},
                        {"IWM": 229.0, "PDI": 19.9})
    mk.now, n = F.et(2026, 11, 30, 15, 30, 5), len(w.placed)
    assert run.probe(d) == 0
    if taken_out:
        take_out = "sudo -u quantt python3 -I - STK <<'EOF'\n"
        got = printed(st, take_out, STK="RMT")
        assert got.returncode == 1 and "RMT is not in quarantine" in got.stderr
        got = printed(st, take_out, STK="RVT")
        assert got.returncode == 0 and got.stdout == "taken out: RVT | still in quarantine: none\n", got.stderr
    # an empty list with every book held is REFUSED, not "nothing to send", so a later slot looks again (run.py `no_plans`)
    assert run.send(d) == (0 if taken_out else run.EXIT_REFUSED), out.getvalue()
    assert [(s, o.action, o.totalQuantity) for _, s, o in w.placed[n:]] == ([("PDI", "BUY", 10)] if taken_out else [])


def test_the_command_leaves_an_entry_whose_executions_were_held_back(tmp_path):
    st, *_ = account(tmp_path, {})
    p = st["twin"] / "quarantine.json"
    p.write_text(json.dumps({"symbols": {"RVT": {"held_back_executions": [{"qty": 1}]}}}))
    before = p.read_text()
    got = printed(st, "sudo -u quantt python3 -I - STK <<'EOF'\n", STK="RVT")
    assert got.returncode == 1 and "were held back" in got.stderr and p.read_text() == before


# -- when a count may be recorded, and a second difference in a recorded stock ---------------------------------------

def test_the_command_reads_what_the_probe_and_the_script_print(tmp_path, _no_residues):
    """The two real outputs, pasted whole. Again on the next morning's probe: the difference is now recorded, so it refuses."""
    st, w, mk, d, out = account(tmp_path, {"STK": -90.0}, {"STK": -90}, {"STK": -97})
    assert run.send(d) == 0 and close_and_verify(w, mk, d) == 0, out.getvalue()
    w.positions["STK"], w.executions, mk.now = -129.8290, [], F.et(2026, 11, 30, 9, 0, 5)                # 97 x 13.2298 / 39.09
    n, f = len(out.getvalue()), tmp_path / "pasted.txt"
    assert run.probe(d) == 1
    f.write_text(TODAY.format("PROBE") + out.getvalue()[n:] + TODAY.format("SCRIPT") + "\n".join(checkers_lines(st, "STK", "RVT")) + "\n")
    ask = ["--read", str(f), "--ruling", "test", "--since", "2026-11-30", *PRICE]
    day = {"today": dt.date(2026, 12, 30)}
    assert rpd.main(["--symbol", "RVT", "--held", "0", *ask], _no_residues, **day) == 2                  # it never arrived
    assert rpd.main(["--symbol", "STK", "--held", "-94", *ask], _no_residues, **day) == 2                # no evening's count
    assert rpd.main(["--symbol", "STK", "--held", "-97", *ask], _no_residues, **day) == 0
    assert json.loads(_no_residues.read_text())["stock_distributions"]["STK"]["shares"] == "-32.829"
    assert run.probe(d) == 0, out.getvalue()


@pytest.mark.parametrize("on, hour, code", [(False, 19, 0), (True, 19, 0), (True, 15, 2), (True, None, 2)])
def test_a_probe_of_a_day_without_a_session_shows_that_no_order_filled_again(tmp_path, _no_residues, _ready, on, hour, code):
    """STK is ordered on the last evening before it arrives, so no evening after that order shows IBKR's count. Sunday evening's probe
    does, and the one exception to the published price then holds. A probe of the afternoon is no evening's read."""
    _ready.write_text(_ready.read_text().replace('"ex_date": "2026-12-23"', '"ex_date": "2026-11-30"'))            # the fakes' days are in November
    st, w, mk, d, out = account(tmp_path, {"STK": -90.0}, {"STK": -90}, {"STK": -97}, on=on)
    assert run.send(d) == 0 and close_and_verify(w, mk, d) == 0, out.getvalue()
    w.executions, mk.now = [], F.et(2026, 11, 29, hour or 19, 30, 5)
    assert hour is None or run.probe(d) == 0
    for f in (st["twin"] / "probe").glob("20261130T00*.json" if not on else "none"):                              # as saved before 12-23
        f.write_text(json.dumps({k: v for k, v in json.loads(f.read_text()).items() if k != "stock_distributions"}))
    w.positions["STK"], mk.now, n = -129.8289, F.et(2026, 11, 30, 9, 0, 5), len(out.getvalue())                   # 97 x 13.2298 / 39.09
    assert run.probe(d) == (0 if on else 1)
    lines, f = checkers_lines(st, "STK"), tmp_path / "pasted.txt"
    assert ("   2026-11-29 sent 0 executed 0 in 0 order(s), IBKR held -97" in lines) == (hour == 19)
    assert not any("2026-11-30" in x for x in lines)
    one = TODAY.format("PROBE") + out.getvalue()[n:]
    f.write_text(one.replace("14:31", "12:00") + one + TODAY.format("SCRIPT") + "\n".join(lines) + "\n")
    assert rpd.main(["--symbol", "STK", "--read", str(f), "--held", "-97", "--ruling", "test", "--since", "2026-11-30", "--unpublished", "x"], _no_residues,
                    today=dt.date(2026, 12, 30)) == code


@pytest.mark.parametrize("on", [False, True])
def test_an_evening_the_arrival_left_unbooked_is_recorded_and_then_booked(tmp_path, _no_residues, _ready, on):
    """The probe has no ledger count then, so the command works it out: 90 short, 7 more sold that evening, and then the shares."""
    st, w, mk, d, out = account(tmp_path, {"STK": -90.0}, {"STK": -90}, {"STK": -97}, on=on)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    (st["twin"] / "ledger.json").write_text(json.dumps({**led, "session": "2026-11-25"}))
    assert run.send(d) == 0 and close_and_verify(w, mk, d, STK=-30.46) == 1
    _ready.write_text(_ready.read_text().replace('"ex_date": "2026-12-23"', f'"ex_date": "{DAY}"'))          # the fakes' days are in November
    first = "STK ledger -90 booked to 2026-11-25\n   2026-11-25 sent 0 executed 0 in 0 order(s), IBKR held -90.0\n"
    text = out.getvalue() + TODAY.format("SCRIPT") + first + "\n".join(checkers_lines(st, "STK")[1:]) + "\n"
    f = tmp_path / "pasted.txt"
    w.executions, mk.now, n = [], F.et(2026, 11, 30, 9, 0, 5), len(out.getvalue())
    w.positions["STK"] = round(w.positions["STK"], 4)
    run.probe(d)
    f.write_text((text + TODAY.format("PROBE") + out.getvalue()[n:]).replace(str(-97 - 30.46), "-127.46"))
    ask = ["--symbol", "STK", "--read", str(f), "--held", "-90", "--ruling", "test", "--since", DAY, *PRICE]
    if on:                                       # that day is booked, and the 7 are held back with the name: not for these steps
        assert "quarantine" in out.getvalue()[n:]
        f.write_text(f.read_text().replace("booked to 2026-11-25", "booked to " + DAY))
        assert rpd.main(ask, _no_residues, today=dt.date(2026, 12, 30)) == 2
        return
    assert "CANNOT COMPARE with the ledger" in out.getvalue()[n:]
    assert rpd.main(ask, _no_residues, today=dt.date(2026, 12, 30)) == 0
    assert json.loads(_no_residues.read_text())["stock_distributions"]["STK"]["shares"] == "-30.46"
    n = len(out.getvalue())
    assert run.probe(d) == 0 and "CANNOT COMPARE" in out.getvalue()[n:]                           # step 6
    (st["twin"] / DAY / verify.UNBOOKED_FILE).unlink(missing_ok=True)
    raw = st["twin"] / DAY / "ibkr_raw.json"                                                    # the fakes add floats
    raw.write_text(raw.read_text().replace(str(-97 - 30.46), "-127.46"))
    assert verify.verify(d, date=S) == 0, out.getvalue()
    n = len(out.getvalue())
    assert run.probe(d) == 0 and "CANNOT COMPARE" not in out.getvalue()[n:]


def test_this_text_belongs_to_this_release():
    """Two branches carry two texts of 9.10. Merged on the other release, the text would tell a person to record what the
    hold rule carries, or to leave what stops every book."""
    on = json.loads((Path(REPO) / "ops" / "twin" / "ibkr_twin.json").read_text())["hold_one_name"]
    assert f"THIS ONE IS FOR THE RELEASE WITH `hold_one_name` {'ON' if on else 'OFF'}.**" in (Path(REPO) / "docs" / "RUNBOOK.md").read_text()


def test_no_step_can_hang_and_the_half_day_times_are_not_needed_while_the_ruling_holds():
    """2026-12-24: a fund's page took 25 seconds. Every line that needs the network carries a limit, and no line opens a page."""
    from quantt.twin import config
    text = (Path(REPO) / "docs" / "RUNBOOK.md").read_text().split("### 9.10 STK, RVT and RMT")[1].split("## Open questions")[0]
    lines = [x for x in text.splitlines() if not x.startswith("**") and ("git push" in x or " fetch -q" in x or "gh pr" in x)]
    assert len(lines) == 7 and all("lim 120 g" in x or "timeout 120 git" in x for x in lines), lines
    assert "http" not in text and "curl" not in text and "No step opens a web page" in text
    assert text.count("pytest exit 0") == 2 and "OUTSIDE THE REVIEW: ${X:-nothing}" in text      # the rehearsal: AS REVIEWED alone passed a changed sender
    assert "No session closes at 13:00 from 12-28 to 2027-01-08" in text and "(12:" not in text and "half day" not in text
    assert not [d for d in config.EARLY_CLOSES_1300 if dt.date(2026, 12, 28) <= d <= dt.date(2027, 1, 8)]


def test_step_8_turns_the_twin_off_and_step_10_on_and_both_read_back_what_systemd_has(tmp_path):
    """The printed lines, on a copy of the send's unit: `loaded` answers from what daemon-reload took, not from the file. When the
    twin is still on, the block says STOP: `send --dry` cannot show it, because its script sets DRY_RUN itself (review, 2026-12-24)."""
    text = (Path(REPO) / "docs" / "RUNBOOK.md").read_text().split("### 9.10 STK, RVT and RMT")[1].split("## Open questions")[0]
    off = text.split("   U=/etc")[1].split("   ```")[0].replace("/systemd/system/quantt-twin-send.service", "U=unit", 1).split("\n", 1)[1]
    on = next(x for x in text.splitlines() if "Environment=DRY_RUN=0/" in x)
    unit = tmp_path / "unit"
    unit.write_text("[Service]\nEnvironment=DRY_RUN=0\nEnvironment=X=1\n")
    stubs = ("U=unit; cp unit in_force; sudo() { \"$@\"; }\nsystemctl() { case $1 in daemon-reload) cp unit in_force;; "
             "show) echo Environment=$(grep ^Environment= in_force | cut -d= -f2-);; esac; }\n")
    go = lambda block, more="": subprocess.run(["sh", "-c", stubs + more + block.replace("sed -i ", "sed -i.old ")], cwd=tmp_path,
                                               capture_output=True, text=True)
    for broken in ("sed() { false; }\n", "systemctl() { [ $1 = daemon-reload ] || echo Environment=DRY_RUN=0; }\n", "systemctl() { :; }\n"):
        got = go(off, broken)                                                # the line did not change, or systemd did not take it
        assert "STILL ON: STOP" in got.stdout and "OFF" not in got.stdout, got
        unit.write_text("[Service]\nEnvironment=DRY_RUN=0\nEnvironment=X=1\n")
    got = go(off)
    assert got.stdout == "DRY_RUN=0\nOFF\n" and "DRY_RUN=1\n" in unit.read_text(), got.stderr
    assert go(off).stdout == "DRY_RUN=1\nOFF\n"                               # it was off before: the first line says so, and 9.10 stops
    loaded = next(x for x in off.splitlines() if "loaded() {" in x)
    got = go(loaded + "\n" + on)
    assert got.stdout == "DRY_RUN=0\n" and unit.read_text() == "[Service]\nEnvironment=DRY_RUN=0\nEnvironment=X=1\n", got.stderr


@pytest.mark.parametrize("go_in_time", [True, False])
def test_the_list_of_step_8_leaves_the_real_send_alone_and_without_a_go_nothing_goes(tmp_path, _no_residues, go_in_time):
    """Recorded, off, `send --dry` for the approver, on again: the 15:30 send still goes. With no go the slot runs dry."""
    st, w, mk, d, out = account(tmp_path, {"STK": -120.46}, {"STK": -90}, {"STK": -90})
    assert record(_no_residues, {"STK": -120.46}, {"STK": -90}) == 0
    d.env["DRY_RUN"] = "1"
    now, mk.now = mk.now, F.et(2026, 11, 27, 12, 2, 0)                                           # before the slot, as on the day
    assert run.send(d, dry=True) == run.EXIT_DRY and not w.placed, out.getvalue()
    refused = [x.strip() for x in out.getvalue().splitlines() if "REFUSED" in x]
    assert len(refused) == 1 and refused[0].startswith("REFUSED [dry_run]") and "plan_sha" in out.getvalue()      # as step 8 says
    mk.now = now
    if go_in_time:
        d.env["DRY_RUN"] = "0"
    assert run.send(d) == (0 if go_in_time else run.EXIT_DRY) and sent(w) == (OTHERS if go_in_time else set()), out.getvalue()


def test_the_order_of_the_day():
    """The push publishes the count, so the checker comes first (operations review). The approver wants a release check that says GO on the
    installed commit (.claude/agents/order-approver.md), and an installed tag (Project setup). `main` gets it last. 2026-12-24."""
    text = (Path(REPO) / "docs" / "RUNBOOK.md").read_text().split("### 9.10 STK, RVT and RMT")[1].split("## Open questions")[0]
    at = [text.index(x) for x in ("\n2. **A branch from the installed tag", '"$I^{commit}"', "\n4. **Someone else", "\n5. **Push", "**Not before CONFIRMED and a passed suite",
                                  "git push -u origin $N", "gh pr create", "\n6. **The release check.**", "\n7. **Tag it", "git push origin $T",
                                  "check-books-clone --clone", "\n8. **Off, then the clone", "STILL ON: STOP", "\n9. **The go.**", "\n10. **On again",
                                  "**Then merge the pull request into `main`", "\n11. **The next morning", "\n**When it stops.**")]
    assert at == sorted(at) and text.count("git push") == 2 and "release check says GO on the exact commit" in (
        Path(REPO) / ".claude" / "agents" / "order-approver.md").read_text()


def test_step_2_checks_that_the_merge_leaves_the_switch_alone():
    """The switched-on release's branch merges on the switched-off one with no conflict, and turns the rule on (rehearsal of
    2026-12-24). No test can see that afterwards: the text and the switch agree again."""
    assert "git diff --quiet $I HEAD -- ops/twin/ibkr_twin.json quantt/twin/hold_one.py && echo SAME SWITCH" in (
        Path(REPO) / "docs" / "RUNBOOK.md").read_text()


def test_the_runbook_has_the_ruling_word_for_word():
    """Decided 2026-12-24 (desk/DECISIONS.md, private). One line, so that a search finds it whole."""
    assert ("\nA count is recorded in ops/twin/residues.json only when that name's shares have arrived AND the name is stopping at "
            "least one book from sending; while the hold rule carries the name, nothing is published. This covers STK, RVT and "
            "RMT, and correcting TY's existing record. Any other name needs its own decision.\n"
            ) in (Path(REPO) / "docs" / "RUNBOOK.md").read_text()


@pytest.mark.parametrize("on", [False, True])
@pytest.mark.parametrize("now, extra, code", [(47.0, "7", 0), (40.0, None, 0), (48.9074, "8.9074", 2), (87.0, "47", 2)],
                         ids=["cash for the fraction", "no longer held", "a share more", "an order filled twice"])
def test_a_second_difference_in_a_recorded_stock_is_corrected_as_the_runbook_says(tmp_path, monkeypatch, _no_residues, now, extra, code, on):
    from ops import record_stock_distribution as rsd
    monkeypatch.setitem(PRICES, "TY", 30.0)
    st, w, mk, d, out = account(tmp_path, {"TY": now}, {"TY": 40}, {"TY": 40}, on=on)
    old = {"shares": "7.9074", "since": "2026-11-25", "slug": SLUG, "corporate_action": "made up", "ruling": "made up"}
    _no_residues.write_text(json.dumps({"residues": {}, "stock_distributions": {"TY": old}}))
    assert run.probe(d) == 1 and run.send(d) == run.EXIT_REFUSED and not w.placed
    line = next(x for x in out.getvalue().splitlines() if x.startswith("PROBE OFF THE LEDGER TY"))
    assert "recorded +7.9074, the ledger +40" in line and "HELD BACK" not in out.getvalue()
    got = printed(st, "python3 - TY <<'EOF'\n", only=True, **{"python3 -": f"'{sys.executable}' -", "ops/twin/residues.json": str(_no_residues)})
    assert got.returncode == 0 and json.loads(got.stdout) == {"TY": old}, got.stderr
    if extra:
        assert rsd.main(["--symbol", "TY", "--ibkr", str(now), "--ledger", "40", "--shares", extra, "--held", "100", "--amount", "2.3050",
                         "--price", "29.15", "--since", "2026-11-25", "--slug", SLUG, "--action", "made up", "--ruling", "made up"],
                        _no_residues) == code
    if code == 0:
        mk.now += dt.timedelta(minutes=4)
        assert run.probe(d) == 0 and run.send(d) == 0 and sent(w) == OTHERS, out.getvalue()


# -- hold_one_name on: which arrivals stop a book (the table in RUNBOOK 9.10) ----------------------------------------

ALL, NONE = OTHERS, set()
LISTED = Path(REPO) / "ops" / "twin" / "announced_distributions.json"      # the shipped file: conftest puts an empty one in its place
BIG = {"STK": 10 * (-90 + STK)}, {"STK": -900}


@pytest.mark.parametrize("ibkr, held, code, trades, says", [
    ({"RVT": RVT, "RMT": RMT}, {}, 0, ALL, "HELD BACK ANNOUNCED RVT"),
    ({"RVT": 8.0, "RMT": 7.0}, {}, 0, ALL, "HELD BACK ANNOUNCED RMT"),
    ({"STK": -90 + STK}, {"STK": -90}, 0, ALL, "no book is held"),                       # under 0.25% of the book
    (*BIG, 0, {"PDI", "NAD", "MHD"}, "events is held too"),                              # over it
    ({**BIG[0], "RVT": RVT, "RMT": RMT}, BIG[1], 0, {"PDI", "NAD", "MHD"}, "HELD BACK UNEXPLAINED STK"),
    ({"STK": -120.0}, {"STK": -90}, run.EXIT_REFUSED, NONE, "REFUSED [ledger]"),
    ({"STK": -89.4}, {"STK": -90}, run.EXIT_REFUSED, NONE, "it is fewer shares than the ledger's -90"),
    ({"STK": -122.0004}, {"STK": -90}, run.EXIT_REFUSED, NONE, "is taken to be under 35%"),
    ({"STK": -90 + STK, "NEW": 0.5}, {"STK": -90}, run.EXIT_REFUSED, NONE, "NEW +0.5 UNEXPLAINED, STK")])
def test_with_the_hold_rule_on_what_stops_a_book_and_what_does_not(tmp_path, monkeypatch, ibkr, held, code, trades, says):
    st, w, mk, d, out = account(tmp_path, {s: round(q, 4) for s, q in ibkr.items()}, held, held, on=True)
    mk.daily.update(PRICES)
    p = tmp_path / "announced.json"
    p.write_text(json.dumps({"announced": [
        {**e, "ex_date": "2026-11-20", "pay_date": DAY, "pricing_date": "2026-11-20", "price_date": "2026-11-20"}
        for e in json.loads(LISTED.read_text())["announced"] if e["symbol"] in ("RVT", "RMT")]}))
    monkeypatch.setattr(announced, "ANNOUNCED_FILE", p)
    for x in ("2026-11-19", "2026-11-20", "2026-11-23"):                             # the counts at the ex-date
        (st["twin"] / x).mkdir()
        (st["twin"] / x / "ledger_before.json").write_text(json.dumps({"version": 1, "session": "2026-10-01", "sleeves": {
            SLUG: {"shares": {"RVT": 100, "RMT": 50}, "cash": 0.0, "stale_sessions": 0}}}))
    assert run.send(d) == code, out.getvalue()
    assert sent(w) == trades and says in out.getvalue()


@pytest.mark.parametrize("scale, before, code, trades, says", [
    (10, 15, 0, ALL, "no book is held"), (100, 1500, 0, {"PDI", "NAD", "MHD"}, "events is held too"),
    (10, 0, run.EXIT_REFUSED, NONE, "no ledger booked in the last 30 sessions held it on the difference's side")])
def test_a_small_fraction_with_the_other_sign_stops_the_books_that_hold_it_at_most(tmp_path, scale, before, code, trades, says):
    """A payment on another day's count, whose sign is not the one the ledger has now (the table in RUNBOOK 9.10)."""
    held, extra = {"STK": -90 * scale}, {10: 5.0767, 100: 507.6650}[scale]
    st, w, mk, d, out = account(tmp_path, {"STK": -90 * scale + extra}, held, held, on=True)
    mk.daily.update(PRICES)
    (st["twin"] / "2026-11-20").mkdir()
    (st["twin"] / "2026-11-20" / "ledger_before.json").write_text(json.dumps({"version": 1, "session": "2026-10-01", "sleeves": {
        SLUG: {"shares": {"STK": before} if before else {}, "cash": 0.0, "stale_sessions": 0}}}))
    assert run.send(d) == code, out.getvalue()
    assert sent(w) == trades and says in out.getvalue()


def test_which_of_the_three_are_announced_and_until_when_as_the_runbook_says():
    listed = {e["symbol"]: e for e in announced.load(LISTED)}
    assert "STK" not in listed and listed["RVT"]["pay_date"] == listed["RMT"]["pay_date"] == dt.date(2026, 12, 29)
    assert listed["RVT"]["pay_date"] + dt.timedelta(days=announced.MAX_AGE_DAYS) == dt.date(2027, 2, 12)
    text = (Path(REPO) / "docs" / "RUNBOOK.md").read_text()
    assert "it has no entry among the\n  announced payments" in text and "explains the difference until 2027-02-12" in text


def test_one_book_misses_the_first_day_only_and_the_list_of_the_morning_is_there(tmp_path, _no_residues):
    """Clock B of RUNBOOK 9.10: carried on the day it came, recorded on the clone the next morning, and that evening all is well."""
    st, w, mk, d, out = account(tmp_path, *BIG, BIG[1], on=True)
    mk.daily.update(PRICES)
    assert run.send(d) == 0 and sent(w) == {"PDI", "NAD", "MHD"}, out.getvalue()                           # events is held
    assert close_and_verify(w, mk, d) == 1 and "HELD BACK UNEXPLAINED STK" in out.getvalue()
    v = json.loads((st["twin"] / DAY / "verify.json").read_text())
    assert v["ledger_applied"] and not v["ok"] and v["slug_pnl"][SLUG] is None                             # booked, with no P&L for it
    f, n = tmp_path / "pasted.txt", len(w.placed)
    f.write_text(pasted("STK", str(BIG[0]["STK"]), "-900", "-900"))
    assert rpd.main(["--symbol", "STK", "--read", str(f), "--held", "-900", "--ruling", "test", "--since", DAY, *PRICE], _no_residues,
                    today=dt.date(2026, 12, 30)) == 0
    day, w.executions = dt.date(2026, 11, 30), []
    F.write_core_plan(st["cef"], "cef", day, S, {"PDI": 110, "NAD": -50}, {"PDI": 100, "NAD": -50}, {"PDI": 19.9, "NAD": 12.1})
    F.write_core_plan(st["c4"], "c4", day, S, {"MHD": 30, "NAD": 20}, {"MHD": 30, "NAD": 20}, {"MHD": 11.0, "NAD": 12.1})
    F.write_events_plan(st["events"], day, S, {"specdiv_wait": {"IWM": -10, "PDI": 5, "STK": -900}, "pead_small_long": {"IWM": -5}}, {},
                        {"IWM": 229.0, "PDI": 19.9, "STK": 39.0})
    mk.now = F.et(2026, 11, 30, 9, 50, 0)
    assert run.probe(d) == 0
    mk.now = F.et(2026, 11, 30, 15, 30, 5)
    assert run.send(d) == 0 and {s for _, s, _ in w.placed[n:]} == {"PDI", "IWM"}, out.getvalue()             # events trades again, STK does not
    w.fill_all_at({**FILLS, **PRICES}, F.et(2026, 11, 30, 15, 59, 50))
    mk.now = F.et(2026, 11, 30, 17, 45, 5)
    assert verify.verify(d) == 0, out.getvalue()
    v = json.loads((st["twin"] / "2026-11-30" / "verify.json").read_text())
    assert v["ok"] and v["slug_pnl"][SLUG] is not None


def test_the_morning_of_clock_b_is_after_the_events_books_first_list_and_before_every_send_slot():
    """No go is possible before the day's list exists: the core and C4 decide in the night, the events book at 09:45."""
    from quantt.twin import config
    text = (Path(REPO) / "quantt" / "sleeves" / "deploy" / "install_events_vm.sh").read_text().split("quantt-events-plan.timer <<UNIT")[1]
    first = next(x for x in text.splitlines() if x.startswith("OnCalendar="))
    assert first == "OnCalendar=Mon..Fri *-*-* 09:45:00" and max(config.SEND_SLOT_MIN) == 30                 # 12:30 at the earliest
    assert "from 09:50, when the events book's list is there, and on again by 12:00" in (Path(REPO) / "docs" / "RUNBOOK.md").read_text()
