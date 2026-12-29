"""The crash budget (quantt/sleeves/crash_budget.py): buys are cut to the room Core and C4 leave, exits never are,
anything missing buys nothing, "record" changes no order, and without the key the plan is the old code's.
On the code before it, config.load refuses the key, so every test here that sets it fails. Every number is a fixture."""
import json
import math
from types import SimpleNamespace

import pytest

from quantt.session import run as core
from quantt.sleeves import config, crash_budget as cb
from quantt.sleeves import run as sr
from quantt.sleeves.net import SleevePlan
from quantt.sleeves.tests.test_broker_switch_events import CAP, FROM, twin
from quantt.sleeves.tests.test_run import BOOK, D, decision, do_plan, read, set_book, w  # noqa: F401  `w`: the world fixture

TABLE = "symbol,book,ret,first_listed\nCOR,cef,-0.3,\nCNEW,cef,,2021-02-01\nCFA,c4,-0.5,\nCFB,c4,-0.1,\n"
KEY = {"mode": "apply", "sleeves": ["b"], "limit_frac": 0.1, "book_usd": 10_000, "other_loss_usd": 100,
       "sleeve_loss": 0.3, "table": "crash.csv"}
CEF = {"COR": 100, "CNEW": -50}                    # at 20: loses 2,000 x 0.3, gains 1,000 x 0.3 at the average = 300
C4 = {"CFA": 50, "CFB": -100}                      # at 10: 500 x 0.5 less 1,000 x 0.1 = 150
# room = 1,000 - 100 - 300 - 150 = 450; b wants 20 BBB at 50 = 1,000 dollars, 300 at risk: all of it fits


def world(w, *, cef=CEF, c4=C4, held_b=0, key=None, table=TABLE, px=None):
    decision(w.ddir, "b", {"BBB": 0.1})                    # long only, as the budgeted sleeves are
    w.c.px.update({"COR": 20.0, "CNEW": 20.0, "CFA": 10.0, "CFB": 10.0, **(px or {})})
    for s in [s for s, v in w.c.px.items() if v is None]:
        del w.c.px[s]
    row = lambda sh: {"shares": sh, "cash": 0.0, "stale_sessions": 0}  # noqa: E731
    rows = {"events/a": row({}), "events/b": row({"BBB": held_b} if held_b else {})}
    if cef is not None:
        rows["cef"] = row(cef)
    if c4 is not None:
        rows["c4"] = row(c4)
    t = twin(w, rows)
    if table is not None:
        (w.book.parent / "crash.csv").write_text(table)
    over = {} if key is False else {"crash_budget": {**KEY, **(key or {})}}
    set_book(w, broker={"name": "ibkr", "from": FROM, "capital_usd": CAP}, **over)
    return t


def bbb(w):
    assert do_plan(w) == core.EXIT_PLANNED, w.out.getvalue()
    p = read(w.day / "plan.json")
    return sum(o["qty"] * (1 if o["side"] == "buy" else -1) for o in p["orders"] if o["symbol"] == "BBB"), p


def test_with_room_the_plan_is_unchanged_and_the_figures_are_recorded(w):
    world(w)
    q, p = bbb(w)
    r = p["crash_budget"]
    assert q == 20 and r["share"] == 1.0 and r["cut"] == {}
    assert r["books"]["cef"]["loss_usd"] == pytest.approx(300) and r["books"]["cef"]["at_the_average"] == ["CNEW"]
    assert r["books"]["c4"]["loss_usd"] == pytest.approx(150) and r["room_usd"] == pytest.approx(450)
    assert r["room_in_sleeve_usd"] == pytest.approx(1500)


def test_short_of_room_the_buys_are_cut_and_only_in_the_named_sleeve(w):
    world(w, key={"other_loss_usd": 400})                  # room 150 of 300: half
    q, p = bbb(w)
    assert q == 10 and p["crash_budget"]["share"] == pytest.approx(0.5) and p["crash_budget"]["cut"] == {"b": {"BBB": [20, 10]}}
    assert {o["symbol"]: o["qty"] for o in p["orders"]}["AAA"] == 50          # sleeve a is not budgeted
    assert next(s for s in p["sleeves"] if s["slug"] == "b")["targets"]["BBB"] == 10
    plan, _ = sr.load_plan(w.day, sr.dt.date.fromisoformat(FROM), "events")   # what the twin books from hashes as written
    assert plan["record_sha"] == sr._record_sha(plan)


@pytest.mark.parametrize("held, traded", [(5, 0), (15, 0), (30, -10)])
def test_what_is_held_is_neither_added_to_nor_sold_by_the_budget_and_exits_still_go(w, held, traded):
    world(w, held_b=held, key={"other_loss_usd": 400})
    assert bbb(w)[0] == traded


def test_a_budgeted_sleeve_that_wants_a_short_buys_nothing(w):
    world(w)
    decision(w.ddir, "b", {"BBB": 0.1, "IWM": -0.1})
    q, p = bbb(w)
    assert q == 0 and "short IWM" in p["crash_budget"]["refused"]


def test_no_room_buys_nothing(w):
    world(w, key={"other_loss_usd": 5000})
    q, p = bbb(w)
    assert q == 0 and p["crash_budget"]["share"] == 0.0 and p["crash_budget"]["room_usd"] < 0


@pytest.mark.parametrize("kw, why", [
    (dict(cef=None), "no row for book 'cef'"), (dict(c4=None), "no row for book 'c4'"),
    (dict(table=None), "cannot be read"), (dict(table=TABLE.replace("CFB,c4,-0.1,\n", "")), "does not name"),
    (dict(table=TABLE.replace("-0.5", "")), "neither a return nor a first listing date"),
    (dict(table=TABLE.replace("2021-02-01", "2019-02-01")), "before the week"),
    (dict(table=TABLE.replace("-0.5", "nan")), "outside -1 to 1"),
    (dict(px={"CFA": None}), "no close on the as-of session for ['CFA']")])
def test_anything_missing_buys_nothing_never_full_size_and_exits_still_go(w, kw, why):
    world(w, held_b=30, **kw)
    q, p = bbb(w)
    assert q == -10 and p["crash_budget"]["share"] == 0.0 and why in p["crash_budget"]["refused"]
    assert "nothing new is bought" in w.out.getvalue()
    world(w, held_b=0, **kw)
    assert bbb(w)[0] == 0


def test_a_failed_price_read_and_a_quarantined_core_name_buy_nothing(w, monkeypatch):
    t = world(w)
    (t / "quarantine.json").write_text(json.dumps({"symbols": {"COR": {"since": str(D), "parties": []}}}))
    q, p = bbb(w)
    assert q == 0 and "quarantined" in p["crash_budget"]["refused"]
    (t / "quarantine.json").unlink()
    real = sr.prices.closes
    monkeypatch.setattr(sr.prices, "closes", lambda c, names, d, now: (_ for _ in ()).throw(OSError("down"))
                        if "COR" in names else real(c, names, d, now))
    q, p = bbb(w)
    assert q == 0 and "OSError: down" in p["crash_budget"]["refused"]


@pytest.mark.parametrize("mode", ["record", "apply"])
@pytest.mark.parametrize("name, broken", [
    ("share_allowed", lambda *a: {"share": math.nan, "room_usd": 0.0}), ("target_dollars", lambda *a: math.nan),
    ("target_dollars", lambda *a: math.inf), ("book_loss", lambda *a: {"loss_usd": math.nan}),
    ("apply", lambda *a: 1 / 0), ("read_table", lambda *a: None)])
def test_no_failure_inside_the_budget_stops_the_plan(w, monkeypatch, mode, name, broken):
    """Review's question of 2026-12-28: `apply` stood outside the try, so a share that is not a number stopped it all."""
    world(w, held_b=30, key={"mode": mode})
    monkeypatch.setattr(cb, name, broken)
    q, p = bbb(w)                                               # b's exit from 30 to 20, and sleeve a's buy, still go
    assert q == -10 and any(o["symbol"] == "AAA" for o in p["orders"])
    r = p["crash_budget"]
    assert r["share"] == 0.0 and "refused" in r and "CRASH BUDGET" in w.out.getvalue()


def test_a_day_that_cannot_be_measured_is_share_zero_exactly():
    cfg = SimpleNamespace(sleeves=("u",))
    pl = [SleevePlan("u", "decided", "", {"A": 7, "B": 100, "C": 3, "D": 5}, 0), SleevePlan("v", "decided", "", {"A": 1}, 0)]
    h = {"u": {"B": 40, "C": 9, "D": -2}}                       # D: a short remnant is not "held", so it is not kept
    assert cb.no_new_buys(cfg, pl, h) == cb.apply(cfg, pl, h, 0.0)
    assert cb.no_new_buys(cfg, pl, h)[0][0].targets == {"B": 40, "C": 3}


def test_a_book_still_at_alpaca_buys_nothing_under_the_budget(w):
    (w.book.parent / "crash.csv").write_text(TABLE)
    set_book(w, crash_budget=KEY)
    q, p = bbb(w)
    assert q == 0 and "not at IBKR" in p["crash_budget"]["refused"]


def test_record_mode_changes_no_order_even_when_nothing_can_be_measured(w):
    world(w, key=False)
    _, off = bbb(w)
    for kw in (dict(key={"mode": "record", "other_loss_usd": 5000}), dict(key={"mode": "record"}, cef=None)):
        world(w, **kw)
        _, on = bbb(w)
        assert on["crash_budget"]["share"] == 0.0 and on["crash_budget"]["applied"] is False
        assert on["crash_budget"]["cut"] == {"b": {"BBB": [20, 0]}}
        a, b = dict(off), dict(on)
        b.pop("crash_budget")
        for x in (a, b):
            x.pop("decided_utc")
        assert a == b                                          # record_sha and plan_sha included
        assert "RECORDED ONLY" in w.out.getvalue()


def test_the_loss_is_the_holdings_through_the_table_by_a_second_method():
    table = {"A": {"book": "cef", "ret": -0.25}, "B": {"book": "cef", "ret": -0.35}, "N": {"book": "cef", "ret": None}}
    got = cb.book_loss("cef", {"A": 10, "B": -4, "N": 3, "Z": 0}, {"A": 8.0, "B": 5.0, "N": 2.0}, table)["loss_usd"]
    assert got == pytest.approx(80 * .25 - 20 * .35 + 6 * .30)


@pytest.mark.parametrize("share", [0.0, 0.3, 0.999, 1.0])
def test_apply_never_buys_more_than_the_share_nor_sells(share):
    cfg = SimpleNamespace(sleeves=("u",))
    t, h = {"A": 7, "B": 100, "C": 3}, {"u": {"B": 40, "C": 9}}
    new, _ = cb.apply(cfg, [SleevePlan("u", "decided", "", t, 0)], h, share)
    got = new[0].targets
    assert got.get("C") == 3                                     # the sleeve's own cut goes through
    assert got.get("B") == (100 if share == 1 else 40)
    assert got.get("A", 0) == (7 if share == 1 else math.trunc(7 * share))
    with pytest.raises(cb.BudgetError):
        cb.apply(cfg, [], h, float("nan"))


@pytest.mark.parametrize("bad", [{"mode": "on"}, {"sleeves": []}, {"sleeves": ["zz"]}, {"sleeves": "b"}, {"limit_frac": 6.8},
                                 {"sleeve_loss": 0}, {"book_usd": None}, {"other_loss_usd": -1}, {"table": "../x.csv"}, {"typo": 1}])
def test_the_key_is_checked(tmp_path, bad):
    p = tmp_path / "events_sleeves.json"
    p.write_text(json.dumps({**BOOK, "crash_budget": {**KEY, **bad}}))
    with pytest.raises(config.ConfigError):
        config.load(p)
    p.write_text(json.dumps({**BOOK, "crash_budget": {k: v for k, v in KEY.items() if k != "sleeve_loss"}}))
    with pytest.raises(config.ConfigError):
        config.load(p)


def test_the_committed_table_names_every_fund_core_and_c4_may_hold():
    root = sr.REPO / "ops"
    t = cb.read_table(root / "sleeves" / "crash_returns_2020-03.csv")
    for book, spec in (("cef", "cef_discount"), ("c4", "c4_families")):
        u = json.loads((root / "specs" / f"{spec}.frozen.json").read_text())["frozen"]["universe"]
        assert {s for s, x in t.items() if x["book"] == book} - {"AMLP"} == set(u)
