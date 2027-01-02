"""The bad-price guard (book json `data.discount_jump_max`; quantt/session/discount_jump.py).

WHAT IS PROVED HERE
  1. FULL SESSIONS on test_combine_noop's generated 13-fund panel, through the real sleeve,
     decide, gates and records. A tripled close, and a NAV at 0.6 times itself, refuse the book on
     their FIRST evening, and on every evening they last. Each of these fails on 2bd69ee, whose
     session decides and plans orders on the bad value: the guard's two fields are set on Deps
     after it is built, and 2bd69ee reads neither.
  2. What must pass passes: a clean day, a real split that moves both, a 35% payout that moves
     both, and a corrected value at the next slot. A split only the close has moved to refuses.
  3. A NAV missing the session before does not hide the jump; a bad row left in the panel is
     flagged and does not refuse; an as-of close with no usable NAV is judged on the earlier one.
  4. THE NO-OP. With the key absent nothing reads the pairs and plan.json has no new key; that
     every byte is the released runner's is pinned by test_missing_nav_hold.py's SYN_PINNED and
     test_rulings_20261124_noop.py, neither re-pinned for this change.

Generated data tests the code, never a claim about the market. Hermetic.
"""
import datetime as dt
import json

import pandas as pd
import pytest

from quantt.session import run as rn
from quantt.session.tests import test_broker_switch as bs
from quantt.session.tests.test_combine_noop import SYN_SPEC
from quantt.session.tests.test_missing_nav_hold import (
    ASOF,
    CLS_SCALE,
    EVE,
    FINAL,
    LATE_SCALE,
    SEND,
    SYN_MISSING,
    _plan,
    _scenario_panel,
    _session,
    _synthetic_held,
)

LIMIT = 0.30
FUND = "SYE"
PREV = dt.date(2026, 9, 24)


def _pairs(a, u):
    from quantt.session import discount_jump as dj
    from src.deploy.sleeves import cef_discount as cefmod
    return dj.read_pairs(cefmod.PX_PATH, cefmod.NAV_PATH, a, u)


def _key_on(mp):
    """Every run_session from here on runs with the key set (module docstring, 1)."""
    real = rn.run_session

    def with_key(book, spec, deps, **kw):
        deps.discount_jump_max, deps.pairs = LIMIT, _pairs
        return real(book, spec, deps, **kw)
    mp.setattr(rn, "run_session", with_key)


@pytest.fixture
def guard_on(monkeypatch):
    _key_on(monkeypatch)


def _panel(work, base, mp, edits=(), nav_missing=()):
    """A copy of the panel with each (file, first date, last date, factor) of `edits` applied to
    FUND, and FUND's NAV rows on the dates `nav_missing` removed."""
    _scenario_panel(base, work / "panel", mp, ASOF)
    for name, first, last, k in edits:
        f = work / "panel" / f"cef_{name}.parquet"
        d, col = pd.read_parquet(f), "close" if name == "prices" else "nav"
        m = (d["ticker"] == FUND) & pd.to_datetime(d["date"]).between(pd.Timestamp(first),
                                                                    pd.Timestamp(last))
        assert m.any()
        d.loc[m, col] *= k
        d.to_parquet(f)
    f = work / "panel" / "cef_nav.parquet"
    d = pd.read_parquet(f)
    m = (d["ticker"] == FUND) & pd.to_datetime(d["date"]).isin([pd.Timestamp(x) for x in nav_missing])
    assert int(m.sum()) == len(nav_missing)
    d[~m].reset_index(drop=True).to_parquet(f)


def _eve(work, held, execution=LATE_SCALE, armed=False, now=EVE):
    code, state, c, text = _session(work, SYN_SPEC, held, now, execution, refresh_exit=0, armed=armed)
    return code, _plan(state), c, text


def _said(plan):
    return [r["detail"] for r in plan["refusals"] if "bad-price guard" in r["detail"]]


# ------------------------------------------------------------------ 1. it refuses, first evening

BAD = {"close x3": ("prices", 3.0), "close x1/2": ("prices", 0.5), "NAV x0.6": ("nav", 0.6),
       "NAV x3": ("nav", 3.0)}


@pytest.mark.parametrize("bad", sorted(BAD))
def test_a_bad_value_refuses_the_whole_book_on_its_first_evening(tmp_path, monkeypatch, guard_on, bad):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    name, k = BAD[bad]
    _panel(tmp_path, base, monkeypatch, [(name, ASOF, ASOF, k)])
    code, plan, c, text = _eve(tmp_path, held)
    assert plan["orders"] == [] and plan["targets"] == {}
    (why,) = _said(plan)
    assert why.count("discount moved") == 1 and f"{FUND}: discount moved" in why
    assert f"from {PREV} to {ASOF}" in why and "points" in why
    assert code == rn.EXIT_REFUSED and plan["discount_jump"]["action"] == "refused"
    assert list(plan["discount_jump"]["jumps"]) == [FUND] and "bad-price guard" in text


def test_an_armed_cls_session_sends_nothing_on_a_bad_close(tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _panel(tmp_path, base, monkeypatch, [("prices", ASOF, ASOF, 3.0)])
    code, plan, c, _ = _eve(tmp_path, held, execution=CLS_SCALE, armed=True)
    assert c.accepted == {} and code == rn.EXIT_REFUSED and _said(plan)


def test_a_refused_plan_is_not_sent_the_next_afternoon(tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _panel(tmp_path, base, monkeypatch, [("prices", ASOF, ASOF, 3.0)])
    _eve(tmp_path, held)
    code, state, c, _ = _session(tmp_path, SYN_SPEC, held, SEND, LATE_SCALE, refresh_exit=0, armed=True)
    assert c.accepted == {} and not (state / "2026-09-28" / "STARTED").exists()
    assert code == rn.EXIT_FAIL                            # "not a decided late-market plan"


def test_a_book_at_ibkr_refuses_too(tmp_path):
    """The switched book's gates are its own list (`_at_ibkr_gates`): the refusal reaches it."""
    c, deps, state, _, out = bs.switched(tmp_path)
    a = bs.ASOF
    row = lambda k: [(a - dt.timedelta(days=1), 10.0, 10.0), (a, 10.0 * k, 10.0)]  # noqa: E731
    deps.discount_jump_max = LIMIT
    deps.pairs = lambda asof, uni: {s: row(3.0 if s == "AAA" else 1.0) for s in uni}
    code = rn.run_session(bs.BOOK, bs.SPEC, deps)
    plan = bs.plan_of(state)
    assert code == rn.EXIT_REFUSED and plan["orders"] == [] and "AAA" in _said(plan)[0]


# ------------------------------------------------------------------ 2. what passes

@pytest.mark.parametrize("label,edits", [
    ("clean", []),
    ("1:3 reverse split, both moved", [("prices", ASOF, ASOF, 3.0), ("nav", ASOF, ASOF, 3.0)]),
    ("2:1 split, both moved", [("prices", ASOF, ASOF, 0.5), ("nav", ASOF, ASOF, 0.5)]),
    ("35% payout, both ex", [("prices", ASOF, ASOF, 0.65), ("nav", ASOF, ASOF, 0.65)])])
def test_a_real_day_decides_exactly_as_without_the_key(tmp_path, monkeypatch, label, edits):
    """The plan is the unguarded session's plus its record. (On the two falls the generated
    book's own volatility scaling leaves nothing to send, with the key or without it.)"""
    base, held = _synthetic_held(tmp_path, monkeypatch)
    plans = {}
    for key in ("off", "on"):
        w = tmp_path / key
        _panel(w, base, monkeypatch, edits)
        with monkeypatch.context() as mp:
            if key == "on":
                _key_on(mp)
            code, plan, _, _ = _eve(w, held)
        assert code in (rn.EXIT_PLANNED, rn.EXIT_NOTHING) and plan["refusals"] == [] and plan["targets"]
        plans[key] = json.loads(json.dumps(plan).replace(str(w), "<W>"))      # the drawdown record's path
    r = plans["on"].pop("discount_jump")
    assert plans["on"] == plans["off"] and "discount_jump" not in plans["off"]
    assert r["action"] == "none" and r["jumps"] == {} and r["flags"] == {} and r["not_judged"] == []


def test_a_split_only_the_close_has_moved_to_refuses(tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _panel(tmp_path, base, monkeypatch, [("prices", ASOF, ASOF, 1 / 3)])
    code, plan, _, _ = _eve(tmp_path, held)
    assert code == rn.EXIT_REFUSED and _said(plan)


def test_a_later_slot_decides_once_the_value_is_corrected(tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    bad = tmp_path / "bad"
    _panel(bad, base, monkeypatch, [("prices", ASOF, ASOF, 3.0)])
    assert _eve(bad, held)[0] == rn.EXIT_REFUSED
    from src.deploy.sleeves import cef_discount as cefmod
    pd.read_parquet(base / "cef_prices.parquet").to_parquet(cefmod.PX_PATH)       # the next fetch
    code, plan, _, _ = _eve(bad, held, now=EVE + dt.timedelta(minutes=30))
    assert code == rn.EXIT_PLANNED and plan["orders"] and plan["refusals"] == []


# ------------------------------------------------------------------ 3. gaps and older rows

def test_a_nav_missing_the_day_before_does_not_hide_the_jump(tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _panel(tmp_path, base, monkeypatch, [("prices", ASOF, ASOF, 3.0)], nav_missing=[PREV])
    code, plan, _, _ = _eve(tmp_path, held)
    assert code == rn.EXIT_REFUSED and f"from 2026-09-23 to {ASOF}" in _said(plan)[0]


def test_a_bad_row_left_in_the_panel_is_flagged_and_does_not_refuse(tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    d = dt.date(2026, 9, 22)
    _panel(tmp_path, base, monkeypatch, [("prices", d, d, 3.0)])
    code, plan, _, text = _eve(tmp_path, held)
    assert code == rn.EXIT_PLANNED and plan["refusals"] == []
    r = plan["discount_jump"]
    assert r["action"] == "none" and [j["date"] for j in r["flags"][FUND]] == ["2026-09-22", "2026-09-23"]
    assert text.count("DISCOUNT JUMP FLAG") == 2


def test_the_day_a_bad_value_comes_back_decides_and_is_flagged(tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _panel(tmp_path, base, monkeypatch, [("prices", PREV, PREV, 3.0)])
    code, plan, _, _ = _eve(tmp_path, held)
    assert code == rn.EXIT_PLANNED and plan["refusals"] == []
    assert [j["date"] for j in plan["discount_jump"]["flags"][FUND]] == [str(PREV), str(ASOF)]


@pytest.mark.parametrize("since,good", [(PREV, "2026-09-23"), (dt.date(2026, 9, 17), "2026-09-16"),
                                        (dt.date(2026, 3, 2), "2026-02-27")])
@pytest.mark.parametrize("name,k", [("prices", 3.0), ("nav", 0.6)])
def test_a_bad_value_that_stays_refuses_every_evening(tmp_path, monkeypatch, guard_on, since, good,
                                                      name, k):
    """Review 1, finding 1: two sessions, seven, and one that began before every flag window. The
    first version compared the bad value with itself and traded on it."""
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _panel(tmp_path, base, monkeypatch, [(name, since, ASOF, k)])
    code, plan, _, _ = _eve(tmp_path, held)
    assert code == rn.EXIT_REFUSED and plan["orders"] == [] and plan["targets"] == {}
    assert f"from {good} to {ASOF}, standing since {since}" in _said(plan)[0]


@pytest.mark.parametrize("nav", [None, 0.0, -1.0, float("inf")])
def test_a_wrong_close_is_judged_when_the_as_of_nav_is_missing_or_unusable(tmp_path, monkeypatch,
                                                                          guard_on, nav):
    """Review 1, findings 2 and 5. The missing-NAV hold keeps the fund, and its close would still
    value the equity: at the final check, where the hold acts, the book is refused."""
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _panel(tmp_path, base, monkeypatch, [("prices", ASOF, ASOF, 3.0)] if nav is None else
           [("prices", ASOF, ASOF, 3.0), ("nav", ASOF, ASOF, nav)],
           nav_missing=[ASOF] if nav is None else [])
    code, state, _, _ = _session(tmp_path, SYN_SPEC, held, FINAL, LATE_SCALE, key="hold",
                                 refresh_exit=4 if nav is None else 0)
    plan = _plan(state)
    assert code == rn.EXIT_REFUSED and plan["orders"] == []
    assert "NAV" in _said(plan)[0] and "none, judged on the earlier one" in _said(plan)[0]


def test_a_right_close_without_an_as_of_nav_leaves_the_missing_nav_hold_as_it_was(
        tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _scenario_panel(base, tmp_path / "panel", monkeypatch, ASOF, nav=(SYN_MISSING,))
    code, state, _, _ = _session(tmp_path, SYN_SPEC, held, FINAL, LATE_SCALE, refresh_exit=4, key="hold")
    plan = _plan(state)
    assert code == rn.EXIT_PLANNED and plan["refusals"] == []
    assert plan["discount_jump"]["judged_on_older_nav"] == [SYN_MISSING] == plan["missing_nav"]["held"]


def test_a_fund_without_an_as_of_close_stays_with_gate_5(tmp_path, monkeypatch, guard_on):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _scenario_panel(base, tmp_path / "panel", monkeypatch, ASOF, close=(SYN_MISSING,))
    code, state, _, _ = _session(tmp_path, SYN_SPEC, held, EVE, LATE_SCALE, refresh_exit=4)
    plan = _plan(state)
    assert plan["discount_jump"]["not_judged"] == [SYN_MISSING] and _said(plan) == []
    assert code == rn.EXIT_REFUSED and any("close not dated" in r["detail"] for r in plan["refusals"])


# ------------------------------------------------------------------ the walk itself

def _rows(*discounts, nav=10.0):
    d0 = dt.date(2024, 1, 1)
    return [(d0 + dt.timedelta(days=i), nav * (1 + x), nav) for i, x in enumerate(discounts)]


def _check(rows, accepted=None):
    from quantt.session import discount_jump as dj
    asof = rows[-1][0]
    return dj.check({"A": rows}, asof, LIMIT, asof - dt.timedelta(days=4), accepted=accepted)


def test_an_old_bad_row_never_becomes_the_reference_of_a_healthy_fund():
    """A window that began on the bad row would take it for the good one and refuse here. The
    history is walked whole, so no length of time after the fault does that."""
    for n in range(1, 300, 7):
        r = _check(_rows(*[0.0] * 5, 2.0, *[0.0] * n))
        assert r["action"] == "none", n


def test_a_slow_move_past_the_limit_is_not_a_jump_and_a_drifting_bad_run_stays_open():
    assert _check(_rows(*[-0.02 * i for i in range(25)]))["action"] == "none"
    run = [0.0, 2.0, 1.75, 1.5, 1.25, 1.0, 0.75, 0.5, 0.29, 0.16]
    assert _check(_rows(*run))["action"] == "refused"
    assert _check(_rows(*run, 0.14))["action"] == "none"


def test_an_error_just_past_the_limit_does_not_clear_itself_on_the_next_ordinary_move(
        tmp_path, monkeypatch, guard_on):
    """Review 2, finding 3, as a full session: about 31 points opened, an ordinary move brought it
    under 30, and the book planned on the bad close."""
    assert _check(_rows(0.0, 0.31, 0.295))["action"] == "refused"
    base, held = _synthetic_held(tmp_path, monkeypatch)
    P, N = (pd.read_parquet(base / f"cef_{x}.parquet") for x in ("prices", "nav"))

    def at(d, col, frame):
        m = (frame["ticker"] == FUND) & (pd.to_datetime(frame["date"]) == pd.Timestamp(d))
        return float(frame.loc[m, col].iloc[0])
    day0 = dt.date(2026, 9, 23)
    disc = at(day0, "close", P) / at(day0, "nav", N)
    k = [(disc + up) * at(d, "nav", N) / at(d, "close", P) for d, up in ((PREV, 0.31), (ASOF, 0.295))]
    _panel(tmp_path, base, monkeypatch, [("prices", PREV, PREV, k[0]), ("prices", ASOF, ASOF, k[1])])
    code, plan, _, _ = _eve(tmp_path, held)
    assert code == rn.EXIT_REFUSED and f"standing since {PREV}" in _said(plan)[0]
    assert abs(plan["discount_jump"]["jumps"][FUND]["move"]) < LIMIT


def test_an_accepted_jump_passes_and_only_that_jump():
    real = _rows(-0.5, -0.5, -0.1, -0.1, -0.1)
    assert _check(real)["action"] == "refused"
    ruling = real[2]
    r = _check(real, {"A": ruling})
    assert r["action"] == "none" and r["accepted"]["A"]["matched"] is True
    assert _check(real, {"A": real[1]})["action"] == "refused"                # the wrong date
    again = _rows(-0.5, -0.5, -0.1, -0.1, 1.9)
    assert _check(again, {"A": ruling})["jumps"]["A"]["from"] == again[3][0]  # a later one
    with pytest.raises(ValueError, match="not in the universe"):
        _check(real, {"B": ruling})


@pytest.mark.parametrize("close,nav", [(0.0, 10.0), (900.0, 10.0), (9.01, 10.0), (9.0, 10.01), (9.0, None)])
def test_an_acceptance_never_passes_other_values_a_zero_close_or_a_missing_nav(close, nav):
    """Review 2, finding 2: the entry named a date only, and passed all of these."""
    from quantt.session import discount_jump as dj
    rows = _rows(-0.5, -0.5, -0.1)
    day = rows[-1][0]
    ruling = {"A": (day, 9.0, 10.0)}
    assert _check(rows, ruling)["action"] == "none"
    r = _check([*rows[:-1], (day, close, nav)], ruling)
    assert r["action"] == "refused" and r["accepted"]["A"]["matched"] is False
    assert any("NOT APPLIED" in x for x in dj.lines(r))


def test_a_bad_first_row_blocks_until_it_is_repaired():
    assert _check(_rows(2.0, *[0.0] * 300))["action"] == "refused"
    assert _check(_rows(0.0, *[0.0] * 300))["action"] == "none"


def test_the_accepted_ruling_reaches_the_session_and_a_malformed_one_raises(tmp_path):
    from dataclasses import replace
    c, deps, state, _, out = bs.switched(tmp_path)
    a = bs.ASOF
    deps.discount_jump_max, deps.discount_jump_accepted = LIMIT, {"AAA": (a, 30.0, 10.0)}
    deps.pairs = lambda asof, uni: {s: [(a - dt.timedelta(days=1), 10.0, 10.0),
                                        (a, 30.0 if s == "AAA" else 10.0, 10.0)] for s in uni}
    assert rn.run_session(bs.BOOK, bs.SPEC, deps) == rn.EXIT_PLANNED
    assert bs.plan_of(state)["discount_jump"]["accepted"] == {
        "AAA": {"date": a.isoformat(), "close": 30.0, "nav": 10.0, "matched": True}}
    f = tmp_path / "b.json"
    book = replace(rn.BOOKS["cef"], book_path=f)
    ok = {"date": "2026-09-25", "close": 9.0, "nav": 10, "ruled_by": "team lead", "why": "a tender at NAV"}

    def read(block, **more):
        f.write_text(json.dumps({"data": {"discount_jump_max": 0.3, "discount_jump_accepted": block,
                                          **more}}))
        return rn.discount_jump_accepted_for(book)
    assert read({"AAA": ok}) == {"AAA": (dt.date(2026, 9, 25), 9.0, 10.0)}
    for bad in ({}, [], {"AAA": "2026-09-25"}, *({"AAA": {**ok, **x}} for x in (
            {"why": " "}, {"date": "soon"}, {"close": 0}, {"close": "9.0"}, {"nav": -1}, {"nav": None},
            {"nav": True}, {"nav": float("inf")})), {"AAA": {k: v for k, v in ok.items() if k != "nav"}}):
        with pytest.raises(rn.SessionError, match="discount_jump_accepted"):
            read(bad)
    f.write_text(json.dumps({"data": {"stale_nav": "wait", "discount_jump_accepted": {"AAA": ok}}}))
    with pytest.raises(rn.SessionError, match="without"):
        rn.discount_jump_accepted_for(book)


def test_the_read_only_command_gives_the_sessions_verdict_and_writes_nothing(tmp_path, capsys):
    from quantt.session import discount_jump as dj
    uni = rn.spec_params(rn.load_spec(rn.BOOKS["cef"].spec_path))["universe"]
    days = pd.bdate_range("2026-09-14", ASOF)
    rows = pd.DataFrame([{"date": d, "ticker": s, "close": 9.0, "nav": 10.0} for s in uni for d in days])
    for k, want in ((1.0, 0), (3.0, 1)):
        x = rows.copy()
        x.loc[(x["ticker"] == uni[0]) & (x["date"] == pd.Timestamp(PREV)), "close"] *= 3.0
        x.loc[(x["ticker"] == uni[0]) & (x["date"] == pd.Timestamp(ASOF)), "close"] *= k
        x[["date", "ticker", "close"]].to_parquet(tmp_path / "cef_prices.parquet")
        x[["date", "ticker", "nav"]].to_parquet(tmp_path / "cef_nav.parquet")
        assert dj.main(["--book", "cef", "--panel", str(tmp_path)]) == want
        said = capsys.readouterr().out
        assert ("WOULD REFUSE" in said) is bool(want) and f"as-of {ASOF}" in said
        assert f"in the history: {uni[0]}" in said
    assert dj.main(["--book", "cef", "--panel", str(tmp_path), "--asof", "2026-09-23"]) == 0
    assert sorted(f.name for f in tmp_path.iterdir()) == ["cef_nav.parquet", "cef_prices.parquet"]


# ------------------------------------------------------------------ 4. the key

def test_the_key_absent_reads_nothing_and_records_nothing(tmp_path, monkeypatch):
    base, held = _synthetic_held(tmp_path, monkeypatch)
    _panel(tmp_path, base, monkeypatch, [("prices", ASOF, ASOF, 3.0)])
    monkeypatch.setattr("quantt.session.discount_jump.read_pairs",
                        lambda *a: pytest.fail("the guard is off and read the panel"))
    code, plan, _, _ = _eve(tmp_path, held)
    assert code == rn.EXIT_PLANNED and "discount_jump" not in plan and plan["orders"]


def test_the_key_without_a_reader_fails_the_session(tmp_path):
    c, deps, state, _, out = bs.switched(tmp_path)
    deps.discount_jump_max = LIMIT
    assert rn.run_session(bs.BOOK, bs.SPEC, deps) == rn.EXIT_FAIL and "no pair reader" in bs.text(out)


@pytest.mark.parametrize("name", ["cef", "c4"])
def test_both_books_set_it_with_a_note_and_default_deps_wires_it(monkeypatch, name):
    from quantt.broker import alpaca
    monkeypatch.setattr(alpaca.AlpacaClient, "from_environment", classmethod(lambda c, n, **k: object()))
    book = rn.BOOKS[name]
    data = json.loads(book.book_path.read_text())["data"]
    assert data["discount_jump_max"] == 0.30 and "REVERT" in data["_discount_jump_max_note"]
    deps = rn.default_deps(book, rn.load_spec(book.spec_path), {"QUANTT_ENV_FILE": "unused"})
    assert deps.discount_jump_max == 0.30 and callable(deps.pairs)


@pytest.mark.parametrize("bad", [30, 0, 1, -0.3, True, "0.3", None, float("nan")])
def test_a_limit_that_is_not_a_fraction_raises(tmp_path, bad):
    from dataclasses import replace
    f = tmp_path / "b.json"
    f.write_text(json.dumps({"data": {"discount_jump_max": bad}}))
    with pytest.raises(rn.SessionError, match="not a fraction"):
        rn.discount_jump_max_for(replace(rn.BOOKS["cef"], book_path=f))


def test_the_reader_drops_later_rows_raises_on_a_duplicate_and_a_zero_close_refuses(tmp_path):
    from quantt.session import discount_jump as dj
    d = [dt.date(2026, 9, 23), PREV, ASOF]
    px = pd.DataFrame({"date": pd.to_datetime(d), "ticker": "A", "close": [9.0, 0.0, 27.0]})
    nv = pd.DataFrame({"date": pd.to_datetime(d), "ticker": "A", "nav": [10.0, 10.0, 10.0]})
    p, n = tmp_path / "p.parquet", tmp_path / "n.parquet"
    px.to_parquet(p), nv.to_parquet(n)
    pairs = dj.read_pairs(p, n, PREV, ("A", "B"))
    assert pairs == {"A": [(d[0], 9.0, 10.0), (PREV, 0.0, 10.0)], "B": []}       # no lookahead
    r = dj.check(pairs, PREV, LIMIT, d[0])
    assert r["jumps"]["A"]["move"] is None and "not a positive number" in r["why"]
    assert r["not_judged"] == ["B"]
    assert "not a positive number" in dj.check({"A": pairs["A"][1:]}, PREV, LIMIT, d[0])["why"]
    assert dj.read_pairs(p, n, ASOF, ("A",))["A"] == [(d[0], 9.0, 10.0), (ASOF, 27.0, 10.0)]
    pd.concat([px, px.tail(1)]).to_parquet(p)
    with pytest.raises(ValueError, match="duplicate"):
        dj.read_pairs(p, n, ASOF, ("A",))
