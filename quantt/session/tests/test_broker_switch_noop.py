"""The switch to IBKR (contract B9; quantt/session/switch.py) changes nothing with its key absent: pinned on 727b5c7.

THE KEY. `broker` in a book's settings file (ops/books/*.json for the core and C4,
ops/sleeves/events_sleeves.json for the events book). Absent means Alpaca, as before, and this
build ships it absent everywhere (test_broker_switch.py checks the released files). The
`.claude/rules/frozen-specs.md` rule: a new key must default to current behaviour, PROVED by diffing the output
byte for byte with the key absent.

WHAT IS PROVED HERE. With the key absent, every output of the three runners and the collector is
BYTE-IDENTICAL to 727b5c7's (sat-candidate-20261128, the base this build was cut from: main plus
the weekend release's reviewed branches):
  * CORE decide, final check and armed send (plan.json, every run record, STARTED, orders.jsonl,
    send.json, the orders that reached the fake broker, and everything the runs printed, which
    is the unit's session.out.log), on test_rulings_20261124_noop's
    synthetic 13-fund book, stale-NAV gate absent and `report`, the drawdown and
    corporate-action records on;
  * C4 the same three runs on its frozen spec and test_c4_book's generated 74-fund panel;
  * CORE VERIFY through `verify.main` on a traded day, a refused day and a holiday (verify.log,
    scores.csv, reconcile.json, tca.csv, the printed line, the exit code, every client call, and
    which post-verdict hooks ran);
  * EVENTS plan, armed send and verify over two sessions (plan.json, STARTED, orders.jsonl,
    send.json, verify.json, ledger.json, ledger_before.json, sleeve_scores.csv, every run record,
    the printed text, what was submitted and every client call);
  * the COLLECTOR through its entry point `main()` for cef, C4 and events (two scheduled runs
    each: exit codes, stdout and stderr, client calls and every file written), and its collect()
    on every test_collect_books plan, in process against 727b5c7's collect.py
    (`noop_base.load_at_base`), on test_collect's fakes.
The existing pinned suites (test_rulings_20261124_noop, test_combine_noop, test_panels_noop,
test_missing_nav_hold, test_drawdown*, test_collect_events and the rest) also pass unchanged.

HOW THE PINS WERE MADE. `git archive 727b5c7` into a scratch directory, the real data/
symlinked in read only, this file copied into that tree, and `print_pins()` run there in a fresh
process under PYTHONHASHSEED 1, its output written to broker_switch_noop_pins.json; then
`print_pins()` on this tree, whose output is the same bytes. Every tmp path is replaced by
`<WORK>` before hashing, and STARTED is hashed without its pid. To re-derive, do exactly that
again; never edit a hash by hand. This file uses only names that exist at 727b5c7, for that
reason. Synthetic data and fixtures test the code, never a claim about the market.
"""
import contextlib
import datetime as dt
import hashlib
import io
import json
import tempfile
from pathlib import Path

import pytest

BASE = "727b5c7"


def _sha(b) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def _tree(state: Path, work: Path, skip=()) -> dict:
    out = {}
    for p in sorted(state.rglob("*")):
        if p.is_file() and p.name not in skip:
            text = p.read_text().replace(str(work), "<WORK>")
            if p.name == "STARTED":
                d = json.loads(text)
                d.pop("pid", None)
                text = json.dumps(d, sort_keys=True)
            out[str(p.relative_to(state))] = _sha(text)
    return out


# ------------------------------------------------------------------ core and C4 sessions

def _printing(t, mp) -> list:
    """Route every run's `out` (what the unit's session.out.log receives) into one list:
    test_rulings_20261124_noop builds each run's deps with `out=_Quiet()`."""
    buf = []

    class Capture:
        def write(self, text):
            buf.append(text)

        def flush(self):
            return None
    mp.setattr(t, "_Quiet", Capture)
    return buf


def _core_pins(work: Path, mp) -> dict:
    from quantt.session.tests import test_rulings_20261124_noop as t
    buf = _printing(t, mp)
    base, sha = t._synthetic_base(work)
    out = {"panel": sha, **t._book_outputs(work / "syn", mp, t.SYN_SPEC, t.BOOK, base, (None, "report"))}
    out["printed"] = _sha("".join(buf).replace(str(work), "<WORK>"))
    return out


def _c4_pins(work: Path, mp) -> dict:
    from quantt.session.tests import test_rulings_20261124_noop as t
    buf = _printing(t, mp)
    out = t._c4_pins(work, mp)
    out["printed"] = _sha("".join(buf).replace(str(work), "<WORK>"))
    return out


# ------------------------------------------------------------------ core verify

def _verify_pins(work: Path, mp) -> dict:
    from quantt.session import verify as vf
    from quantt.session.tests import test_verify as tv
    from quantt.session.tests.unswitched import unswitched
    unswitched(mp, work.parent / f"{work.name}_settings")  # the released files less the key
    out = {}
    for case in ("traded", "refused", "holiday"):
        state = work / case
        (state / tv.D.isoformat()).mkdir(parents=True)
        if case == "traded":
            tv.started(state, [tv.rec("AAA", "sell", 50), tv.rec("CCC", "buy", 20)])
            client = tv.traded_day()
        elif case == "refused":
            tv.plan(state, refusals=[("halt", "x")])
            client = tv.FakeClient()
        else:
            client = tv.FakeClient(sessions=(tv.PREV, tv.NEXT))
        hooks = []
        mp.setenv("QUANTT_STATE_DIR", str(state))
        mp.setattr(vf, "_make_client", lambda book, c=client: c)
        mp.setattr(vf, "run_shadow", lambda c, s, d, **k: hooks.append(["shadow", str(d)]))
        mp.setattr(vf, "run_distributions", lambda c, s, d, **k: hooks.append(["dist", str(d)]))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = vf.main(["verify", "--book", "cef", "--date", tv.D.isoformat()])
        out[case] = {"exit": rc, "files": _tree(state, work), "printed": _sha(buf.getvalue()),
                     "calls": _sha(json.dumps(client.calls, default=str)), "hooks": hooks}
    return out


# ------------------------------------------------------------------ events

def _events_world(root: Path):
    from types import SimpleNamespace

    from quantt.sleeves import run as sr
    from quantt.sleeves.tests import test_run as tr
    state, ddir = root / "events", root / "shadow_state"
    state.mkdir(parents=True)
    ddir.mkdir()
    book = root / "events_sleeves.json"
    book.write_text(json.dumps(tr.BOOK))
    c = tr.FakeClient()
    out = io.StringIO()
    deps = sr.Deps(client=c, env={"DRY_RUN": "0", "QUANTT_SLEEVES_DECISIONS_DIR": str(ddir)}, state=state,
                   utcnow=lambda: c.now, out=out, book_path=book, sleep=lambda s: None, halts=lambda b: [])
    tr.decision(ddir, "a", {"AAA": 0.1, "IWM": -0.1})
    tr.decision(ddir, "b", {"BBB": 0.1, "IWM": -0.1})
    return SimpleNamespace(c=c, deps=deps, state=state, ddir=ddir, book=book, out=out)


def _events_pins(work: Path, mp) -> dict:
    from quantt.sleeves import run as sr
    from quantt.sleeves.tests import test_run as tr
    w = _events_world(work / "ev")
    (w.state / "AUTO_ARMED").write_text("armed by the test\n")
    codes = []
    for day, wa, wb in ((tr.F, 0.12, 0.08), (tr.SESSIONS[3], 0.06, 0.15)):   # both sessions trade
        tr.decision(w.ddir, "a", {"AAA": wa, "IWM": -0.1}, asof=tr.SESSIONS[tr.SESSIONS.index(day) - 1])
        tr.decision(w.ddir, "b", {"BBB": wb, "IWM": -0.1}, asof=tr.SESSIONS[tr.SESSIONS.index(day) - 1])
        w.c.now, w.c.is_open = tr.at(day, 14, 0), True
        codes.append(sr.plan(w.deps))
        w.c.now, w.c.is_open = tr.at(day, 15, 53), True
        codes.append(sr.send(w.deps))
        w.c.now, w.c.is_open = tr.at(day, 16, 30), False
        codes.append(sr.verify(w.deps))
    return {"exits": codes, "files": _tree(w.state, work),
            "printed": _sha(w.out.getvalue().replace(str(work), "<WORK>")),
            "submitted": _sha(json.dumps(w.c.submitted)), "calls": _sha(json.dumps(w.c.calls))}


def print_pins():
    """Print the pins as one JSON object, the content of PINS (module docstring, HOW THE PINS
    WERE MADE); never edit the file by hand."""
    out = {}
    for name, fn in (("CORE_PINNED", _core_pins), ("C4_PINNED", _c4_pins),
                     ("VERIFY_PINNED", _verify_pins), ("EVENTS_PINNED", _events_pins)):
        with tempfile.TemporaryDirectory() as d, pytest.MonkeyPatch.context() as mp:
            out[name] = json.loads(json.dumps(fn(Path(d), mp), default=str))
    print(json.dumps(out, indent=1, sort_keys=True))


# ------------------------------------------------------------------ the pins (727b5c7)

PINS = Path(__file__).with_name("broker_switch_noop_pins.json")


def _pinned(name: str) -> dict:
    return json.loads(PINS.read_text())[name]


def test_core_sessions_with_the_key_absent_are_727b5c7s(tmp_path, monkeypatch):
    assert _core_pins(tmp_path, monkeypatch) == _pinned("CORE_PINNED")


def test_c4_sessions_with_the_key_absent_are_727b5c7s(tmp_path, monkeypatch):
    assert _c4_pins(tmp_path, monkeypatch) == _pinned("C4_PINNED")


def test_core_verify_with_the_key_absent_is_727b5c7s(tmp_path, monkeypatch):
    assert _verify_pins(tmp_path, monkeypatch) == _pinned("VERIFY_PINNED")


def test_events_plan_send_verify_with_the_key_absent_are_727b5c7s(tmp_path, monkeypatch):
    assert _events_pins(tmp_path, monkeypatch) == _pinned("EVENTS_PINNED")


# ------------------------------------------------------------------ the collector, in process

def _collect_main(mod, monkeypatch, root: Path, book: str):
    """Two scheduled runs of `mod.main(["--book", book])` (the collector's entry point, as its
    unit runs it), on test_collect's fakes: exit codes, what it printed to stdout and stderr,
    every client call and every file in the state and panel directories."""
    import contextlib
    import pandas as pd
    from quantt.collect.tests import test_collect as tc
    from quantt.collect.tests import test_collect_books as tb
    from scripts.cef import data_books as db
    monkeypatch.setattr(mod, "_utc_now", lambda: tb.FROZEN_UTC)
    panels = None
    env = {}
    if book == "cef":
        state, panels = root / "cef", root / "panels"
        state.mkdir(parents=True)
        panels.mkdir()
        tc.write_panels(panels, close={"AAA": 9.50, "BBB": 19.10})
        pd.DataFrame([{"date": pd.Timestamp(tc.PREV), "nav": 20.00, "ticker": "BBB"},
                      {"date": pd.Timestamp(tc.D), "nav": 10.00, "ticker": "AAA"},
                      {"date": pd.Timestamp(tc.D), "nav": 20.00, "ticker": "BBB"}]
                     ).to_parquet(panels / "cef_nav.parquet")

        def make(b, st):
            return mod.Ctx(book="cef", client=tc.FakeClient(), state_dir=st, cef_dir=panels,
                           repo=Path("/nonexistent"), book_path="ops/books/cef_discount_book.json",
                           deployed=list(tc.DEPLOYED), run=tc.FakeRun(),
                           cefconnect_nav=lambda t, day: {"AAA": 10.02, "BBB": 20.00}[t])
    elif book == "c4":
        state, panels = tb.c4_env(root)
        env["QUANTT_EOD_FROM"] = "2026-09-28"

        def make(b, st):
            return mod.Ctx(book="c4", client=tb.c4_client(), state_dir=st, cef_dir=panels,
                           repo=Path("/nonexistent"), book_path=None, deployed=list(tb.C4_DEP),
                           run=tc.FakeRun(), cefconnect_nav=db.refuse_cefconnect("c4"))
    else:
        state = root / "events"
        state.mkdir(parents=True)
        env["QUANTT_EOD_FROM"] = "2026-09-28"

        def make(b, st):
            return mod.Ctx(book="events", client=tc.FakeClient(), state_dir=st, cef_dir=None,
                           repo=Path("/nonexistent"), book_path=None, deployed=[],
                           run=mod.no_panels("events"), cefconnect_nav=mod.no_panels("events"))
    env["QUANTT_STATE_DIR"] = str(state)
    calls, runs = [], []

    def make_ctx(b, st):
        c = make(b, st)
        calls.append(c.client.calls)
        return c
    for _ in range(2):
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            rc = mod.main(["--book", book], make_ctx=make_ctx, env=env)
        runs.append((rc, o.getvalue().replace(str(root), "<ROOT>"), e.getvalue().replace(str(root), "<ROOT>")))
    dirs = [state] + ([panels] if panels is not None else [])
    files = {str(f.relative_to(d.parent)): f.read_bytes() for d in dirs for f in sorted(d.rglob("*"))
             if f.is_file()}
    return runs, calls, files


@pytest.mark.parametrize("book", ["cef", "c4", "events"])
def test_the_collectors_main_with_the_key_absent_is_727b5c7s(tmp_path, monkeypatch, book):
    """The collector's entry point, `main`, as its unit runs it (independent review, 2026-11-26)."""
    from quantt.collect import collect as co
    from scripts.cef.tests.noop_base import load_at_base
    base = load_at_base("quantt/collect/collect.py", f"collect_main_{BASE}_{book}", tmp_path, monkeypatch,
                        base=BASE)
    b = _collect_main(base, monkeypatch, tmp_path / "base", book)
    n = _collect_main(co, monkeypatch, tmp_path / "new", book)
    assert n == b, f"{book}: the collector's main() outputs differ from {BASE}"
    assert b[0][0][0] == co.EXIT_OK and b[1] and b[2]                 # it ran, called, wrote


@pytest.mark.parametrize("book", ["cef", "c4", "events"])
def test_the_collectors_eod_step_with_the_key_absent_is_727b5c7s(tmp_path, monkeypatch, book):
    from quantt.collect import collect as co
    from quantt.collect.tests import test_collect_events as te
    from scripts.cef.tests.noop_base import load_at_base
    base = load_at_base("quantt/collect/collect.py", f"collect_{BASE}_{book}", tmp_path, monkeypatch, base=BASE)
    if book == "cef":
        b = [te.core_day(base, monkeypatch, tmp_path / f"base_{i}", plan) for i, plan in enumerate(te.PLANS.values())]
        n = [te.core_day(co, monkeypatch, tmp_path / f"new_{i}", plan) for i, plan in enumerate(te.PLANS.values())]
    elif book == "c4":
        b = te.c4_day(base, monkeypatch, tmp_path / "base_c4", dt.date(2026, 9, 28))
        n = te.c4_day(co, monkeypatch, tmp_path / "new_c4", dt.date(2026, 9, 28))
    else:
        b, n = (_events_collect(mod, monkeypatch, tmp_path / name)
                for mod, name in ((base, "base_ev"), (co, "new_ev")))
    assert n == b, f"{book}: the collector's outputs differ from {BASE}"


def _events_collect(mod, monkeypatch, root: Path):
    from quantt.collect.tests.test_collect import FakeClient
    root.mkdir(parents=True)
    state = root / "events"
    state.mkdir()
    monkeypatch.setattr(mod, "_utc_now", lambda: "2026-09-30T01:30:00+00:00")
    rcs, lines, calls = [], [], []
    for _ in range(2):
        client = FakeClient()
        ctx = mod.Ctx(book="events", client=client, state_dir=state, cef_dir=None, repo=Path("/nonexistent"),
                      book_path=None, deployed=[], run=mod.no_panels("events"),
                      cefconnect_nav=mod.no_panels("events"))
        ctx.eod_from = dt.date(2026, 9, 28)
        rcs.append(mod.collect(ctx, out=lines.append))
        calls.append(client.calls)
    files = {str(p.relative_to(state)): p.read_bytes() for p in sorted(state.rglob("*")) if p.is_file()}
    return rcs, lines, calls, files
