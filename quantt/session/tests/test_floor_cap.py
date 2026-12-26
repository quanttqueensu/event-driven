"""floor_cap.py: a minimum order must never make the gate refuse the plan.

The case is the one the sleeve produces when its gross cap binds: every held name is rescaled a
little and one or two trade a lot. `decide.decide` with a minimum skips the small reductions and
keeps the large addition, so the plan ends over the cap; a book switched to IBKR is then refused
(gate_exposure_book) and misses the session. The first test pins that behaviour of the plain
minimum, so this file fails to describe the world if it ever stops being true.
"""
import datetime as dt
import random

from quantt.session import decide as dec
from quantt.session import floor_cap as fc
from quantt.session import gate as gt
from src.deploy.sleeve import FLAT, LONG, SHORT, PositionTarget

D = dt.date(2026, 12, 28)
CAP, EQ, FLOOR = 1.8, 100_000.0, 517.0


def T(sym, w):
    if w == 0:
        return PositionTarget(instrument=sym, side=FLAT, reason="r")
    return PositionTarget(instrument=sym, side=LONG if w > 0 else SHORT, weight=w, reason="r")


def book(weights: dict, held: dict, px: float = 10.0):
    """The sleeve's targets with the cap already applied, and everything decide needs."""
    g = sum(abs(w) for w in weights.values())
    k = min(1.0, CAP / g) if g else 1.0
    closes = {s: px for s in weights}
    kw = dict(session_date=D, universe=tuple(weights), cid_prefix="cef")
    return ([T(s, w * k) for s, w in weights.items()], held, EQ, closes,
            {s: True for s in weights}), kw


def refused(decision, positions, closes):
    return [r.detail for r in gt.gate_exposure_book(decision.orders, positions, closes, EQ, 1e9, CAP)]


def capped_day():
    """Twelve names held at 15% (gross 1.80x, the cap). One wants 19.8%: the cap then shrinks the
    whole book by 2.6%, so the other eleven are each asked for a reduction of about $390."""
    held_w = {f"H{i}": (0.15 if i % 2 else -0.15) for i in range(12)}      # 1.80x, twelve names
    held = {s: int(w * EQ / 10) for s, w in held_w.items()}
    want = dict(held_w, H1=0.198)                                          # +$4.8k on one name
    return book(want, held)


def test_the_plain_minimum_makes_the_ibkr_gate_refuse_a_capped_plan():
    (args, kw) = capped_day()
    zero = dec.decide(*args, min_trade_usd=0.0, **kw)
    assert len(zero.orders) == 12 and refused(zero, args[1], args[3]) == []
    plain = dec.decide(*args, min_trade_usd=FLOOR, **kw)
    assert [o.symbol for o in plain.orders] == ["H1"]
    assert any("max_gross_stress" in r for r in refused(plain, args[1], args[3]))


def test_the_capped_minimum_passes_the_gate_and_sends_no_small_order():
    held_w = {f"H{i}": (0.15 if i % 2 else -0.15) for i in range(12)}
    held = {s: int(w * EQ / 10) for s, w in held_w.items()}
    (args, kw) = book(dict(held_w, H1=0.198, H2=-0.10), held)              # one adds, one gives way
    d = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=CAP, **kw)
    assert {o.symbol for o in d.orders} == {"H1", "H2"}
    assert refused(d, held, args[3]) == [] and all(o.est_notional >= FLOOR for o in d.orders)


def test_no_room_falls_back_to_the_plan_without_a_minimum_and_says_so():
    # H1 is the only trade and the other eleven fill the cap: scaling H1 back to its holding
    # leaves nothing to send, which passes; nothing is sent over the cap.
    (args, kw) = capped_day()
    d = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=CAP, **kw)
    assert refused(d, args[1], args[3]) == []
    assert "minimum order" in d.notes["*"][0]
    # Kept names ALONE past the cap: no factor helps, so today's plan is returned, named.
    held = {"A": 9_200, "B": -9_100, "C": 0}
    (args, kw) = book({"A": 0.90, "B": -0.89, "C": 0.01}, {k: v for k, v in held.items() if v})
    args = ([T("A", 0.918), T("B", -0.908), T("C", 0.02)], *args[1:])
    d = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=CAP, **kw)
    assert "NOT applied" in d.notes["*"][0]
    assert d.orders == dec.decide(*args, min_trade_usd=0.0, **kw).orders


def test_at_zero_the_decision_is_decides_own():
    """The no-op: both specs ship 0, so today's plans do not move by a byte."""
    rng = random.Random(7)
    for _ in range(300):
        args, kw = random_day(rng)
        a = dec.decide(*args, min_trade_usd=0.0, **kw)
        b = fc.decide_capped(*args, min_trade_usd=0.0, max_gross_stress=CAP, **kw)
        assert a == b and a.to_dict() == b.to_dict() and a.plan_sha == b.plan_sha


def random_day(rng):
    n = rng.randint(3, 20)
    w = {f"S{i:02d}": rng.choice((-1, 1)) * rng.uniform(0.02, 0.35) for i in range(n)}
    g = sum(map(abs, w.values()))
    k = rng.uniform(0.98, 1.0) * CAP / g
    held = {s: int(x * k * EQ / 10) for s, x in w.items()}
    want = {s: (x if rng.random() < .85 else rng.choice((0, -x, x * rng.uniform(.5, 2)))) * k
            for s, x in w.items()}
    return book(want, held)


def test_random_capped_days_never_break_the_cap():
    """The property, on 2,000 synthetic days around the cap; and the days are hard enough, since
    the plain minimum is refused on many of them."""
    rng, plain_refused, small = random.Random(11), 0, 0
    for _ in range(2000):
        args, kw = random_day(rng)
        pos, closes = args[1], args[3]
        plain_refused += bool(refused(dec.decide(*args, min_trade_usd=FLOOR, **kw), pos, closes))
        d = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=CAP, **kw)
        assert refused(d, pos, closes) == []
        if "NOT applied" not in str(d.notes.get("*")):
            small += sum(o.est_notional < FLOOR and o.target != 0 for o in d.orders)
    assert plain_refused > 100 and small == 0


def test_a_book_that_drifted_over_the_cap_is_brought_back_by_its_small_reductions():
    """Forty names at 2.005x after a price move: every reduction is under the minimum. Skipped, the
    book stays past Reg T and the gate refuses it; at 1.95x it would pass and stay over the cap."""
    for gross in (2.005, 1.95, 1.82):
        w = {f"N{i:02d}": (1 if i % 2 else -1) * gross / 40 for i in range(40)}
        args, kw = book(w, {s: round(x * EQ / 10) for s, x in w.items()})
        plain = dec.decide(*args, min_trade_usd=FLOOR, **kw)
        assert plain.orders == () and bool(refused(plain, args[1], args[3])) == (gross > 2)
        d = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=CAP, **kw)
        after = gt.projected_positions(d.orders, args[1])
        assert sum(abs(q) * 10.0 for q in after.values()) <= CAP * EQ
        assert refused(d, args[1], args[3]) == [] and "NOT applied" in d.notes["*"][0]


def test_a_small_close_is_sent_and_a_small_resize_is_not():
    closes = {"AAA": 10.0, "BBB": 10.0}
    args = ([T("AAA", 0), T("BBB", 0.0110)], {"AAA": 20, "BBB": 100}, EQ, closes, {})
    kw = dict(session_date=D, universe=("AAA", "BBB"), cid_prefix="cef")
    d = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=CAP, **kw)
    assert [(o.symbol, o.side, o.qty) for o in d.orders] == [("AAA", "sell", 20)]
    assert dec.decide(*args, min_trade_usd=FLOOR, **kw).orders == ()       # the events rule, unchanged


def test_an_unpriced_holding_is_left_to_the_gate():
    args, kw = book({"A": 0.2, "B": -0.2}, {"A": 1000})
    args = (args[0], {"A": 1000, "ZZZ": 5}, *args[2:])
    d = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=CAP, **kw)
    assert any("no close to value ['ZZZ']" in r for r in refused(d, args[1], args[3]))


def test_the_twin_would_send_what_a_plain_minimum_skipped():
    """Why the targets are rewritten: under `decide.decide` alone a skipped name's target still
    differs from its holding, and the twin trades to the target."""
    args, kw = capped_day()
    plain = dec.decide(*args, min_trade_usd=FLOOR, **kw)
    assert sum(t["target"] != t["current"] for t in plain.targets.values()) == 12
    d = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=None, **kw)
    assert [s for s, t in d.targets.items() if t["target"] != t["current"]] == ["H1"]


def test_no_cap_in_the_spec_is_the_plain_minimum():
    args, kw = capped_day()
    a = fc.decide_capped(*args, min_trade_usd=FLOOR, max_gross_stress=None, **kw)
    assert a.orders == dec.decide(*args, min_trade_usd=FLOOR, **kw).orders


def test_a_switched_book_with_a_minimum_plans_the_day_instead_of_missing_it(tmp_path):
    """The whole decide, as the VM runs it for a book at IBKR. Before floor_cap.py this day ended
    EXIT_REFUSED on `max_gross_stress`: AAA's reduction ($300) was skipped, CCC's addition went."""
    from quantt.session import run as rn
    from quantt.session.tests import test_broker_switch as bs

    from quantt.twin import books, combine
    D0 = bs.D

    ledger = {"cef": {"shares": {"AAA": 9_000, "BBB": -4_000}, "cash": -10_000.0,
                      "stale_sessions": 0},
              "c4": {"shares": {}, "cash": 0.0, "stale_sessions": 0}}

    def at_the_cap(asof, positions, equity, opening, **kw):     # gross exactly 1.80x
        return [T("AAA", 0.897), T("BBB", -0.797), T("CCC", 0.106)]

    spec = {**bs.SPEC, "rebalance": {"min_trade_usd": FLOOR}}
    c, deps, state, seen, out = bs.switched(tmp_path, twin=bs.twin_dir(tmp_path, ledger),
                                            targets=at_the_cap)
    assert rn.run_session(bs.BOOK, spec, deps) == rn.EXIT_PLANNED, bs.text(out)
    plan = bs.plan_of(state)
    assert [o["symbol"] for o in plan["orders"]] == ["CCC"]
    assert "minimum order 517" in plan["notes"]["*"][0]
    # And the twin, which copies the plan's TARGETS, sends that one order and not the skipped two.
    read = books.read_session_book("cef", state, D0, bs.ASOF)
    assert read.status == "decided", read.why
    plans = [books.SlugPlan("cef", "decided", "", read.slugs[0].targets)]
    orders, _ = combine.make_orders(plans, {"AAA": 9_000, "BBB": -4_000}, D0, read.closes)
    assert [o.symbol for o in orders] == ["CCC"]
    assert plan["targets"]["AAA"]["below_minimum"] != plan["targets"]["AAA"]["target"] == 9_000
