"""`partnership_hedge`: an ETF held against C4's energy partnership funds, inside the gross ceiling.

WHY. Those few funds fall together in a crash. The key is absent from every spec: absent it must do
nothing; set, the book must never carry their net exposure without its hedge, pass its ceiling, or trade
on a borrow or a close nobody measured. Synthetic data: the conclusions are about this code."""
import json
from pathlib import Path

import pandas as pd
import pytest

from quantt.session.decide import decide
from src.deploy import registry
from src.deploy.sleeve import FLAT, SHORT
from src.deploy.sleeves.cef_discount import CEFDiscountSleeve, _ceiling_first, _hedge_step
from src.deploy.tests import c4_v5
from src.deploy.tests.test_c4_sleeve_keys import _by, _dates, _frames, _live_like, _run, _set, _with
from src.deploy.tests.test_group_cap import NAV_USD, _spec, _write_panel

FUNDS = ["MUN1", "MUN2", "TAX1"]                 # stand-ins for the partnership funds; MUN* is bought, TAX* is sold short
CAP = 1.5
KEY = {"symbol": "HDG", "funds": FUNDS, "step": 0.02}
KEYS = {"below_min_names": "hold", "partnership_hedge": KEY}
CLOSE = 40.0
HELD = {"MUN1": 9000.0, "TAX3": -5000.0}


def _facts(day, **over):
    return {"partnership_hedge": {"asof": day, "close": CLOSE, "can_trade": True, "can_short": True, **over}}


@pytest.fixture
def asof(tmp_path, monkeypatch):
    return _write_panel(tmp_path, monkeypatch)[0]


def _go(asof, held=HELD, cap=CAP, facts=None, extras=None, **keys):
    return _by(_run(_with(_spec(max_gross_stress=cap), **{**KEYS, **keys}), asof, held,
                    {**_facts(asof, **(facts or {})), **(extras or {})}))


def _weights(by, m=1.0):
    P = _frames()[0]
    last = P[P["date"] == P["date"].max()].set_index("ticker")["close"].to_dict() | {"HDG": CLOSE}
    return {k: (t.qty * last[k] / NAV_USD if t.qty is not None else float(t.weight)) for k, t in by.items() if t.side != FLAT}


def _net(w):
    return sum(w.get(t, 0.0) for t in FUNDS)


# ------------------------------------------------------------------ what it does

@pytest.mark.parametrize("cap", [CAP, 0.4])
@pytest.mark.parametrize("m", [1.0, 1.26])
def test_the_hedge_offsets_the_net_and_the_total_stays_under_the_ceiling(asof, cap, m):
    by = _go(asof, cap=cap, sizing_multiplier=m)
    w = _weights(by)
    assert _net(w) > 0.05 * min(cap, 1) and by["HDG"].side == SHORT
    assert abs(w["HDG"] + _net(w)) <= KEY["step"] + 1e-9
    assert sum(abs(x) for x in w.values()) <= cap + 1e-9


def test_inside_its_step_the_hedge_keeps_its_shares(asof):
    aim = -_net(_weights(_go(asof)))
    near = round((aim + 0.015) * NAV_USD / CLOSE)
    t = _go(asof, {**HELD, "HDG": float(near)})["HDG"]
    assert t.qty == near and t.weight is None
    far = _go(asof, {**HELD, "HDG": float(round((aim + 0.05) * NAV_USD / CLOSE))})["HDG"]
    assert far.qty is None and far.weight == pytest.approx(aim)


def test_the_ceiling_scales_the_target_before_the_band():
    w = pd.Series({"MUN1": 0.8, "TAX3": -0.6, "MUN4": 0.6})
    assert _ceiling_first(w, ("MUN1",), 1.4, 0.005).to_dict() == pytest.approx((w * 1.4 / 2.8).to_dict())
    assert _ceiling_first(w, ("MUN1",), 2.8, 0.005).equals(w)
    tiny = pd.concat([w, pd.Series({"TINY": 0.004})])                    # takes none of the room, as in the simulated book
    assert _ceiling_first(tiny, ("MUN1",), 1.4, 0.005).drop("TINY").equals(_ceiling_first(w, ("MUN1",), 1.4, 0.005))


def test_a_fund_held_for_a_missing_value_still_counts_in_the_net(asof):
    extras = {"nav_hold": {"asof": asof, "names": {"MUN1": "late"}}}
    by = _go(asof, {"MUN1": 20000.0}, extras=extras)
    w = _weights(by)
    assert by["MUN1"].qty == 20000.0 and w["MUN1"] > 0.3 and abs(w["HDG"] + _net(w)) <= KEY["step"] + 1e-9


def test_the_opening_session_opens_the_hedge_too(asof):
    w = _weights(_go(asof, {}, extras={"opening_session": True}))
    assert w["HDG"] == pytest.approx(-_net(w)) and _net(w) > 0


# ------------------------------------------------------------------ a day without a borrow or a close

@pytest.mark.parametrize("facts", [{"can_short": False}, {"can_trade": False}])
def test_without_a_borrow_or_a_close_no_partnership_fund_is_bought(asof, facts):
    free, by = _go(asof, cap=5.0), _go(asof, cap=5.0, facts=facts)                 # a ceiling that never binds
    assert _weights(free)["MUN2"] > 0 and by["MUN2"].side == FLAT                  # wanted, not opened
    assert by["MUN1"].qty == HELD["MUN1"] < free["MUN1"].weight * NAV_USD          # wanted more, kept
    assert by["HDG"].side != SHORT and "dropped" in by["HDG"].reason
    rest = set(by) - set(FUNDS) - {"HDG"}
    assert {t: (by[t].weight, by[t].qty) for t in rest} == {t: (free[t].weight, free[t].qty) for t in rest}


def test_the_step_never_opens_a_short_it_cannot_borrow_and_never_raises_the_net():
    f, w = ("A", "B"), pd.Series({"A": 0.30, "B": -0.05, "C": 0.2})
    cur = {"A": 0.10, "B": -0.15}                          # both moves are purchases
    got, h, stopped = _hedge_step(w, cur, 0.0, f, 0.0, 0.016, True, False)
    assert got.to_dict() == {"A": 0.10, "B": -0.15, "C": 0.2} and stopped == cur and h == pytest.approx(0.05)
    got, h, stopped = _hedge_step(w, {"A": 0.2}, -0.1, f, 0.0, 0.016, True, False)
    assert h == -0.1 and got["A"] == 0.2 and got["B"] == -0.05                     # the held short stays, a sale goes ahead
    got, h, _ = _hedge_step(pd.Series({"A": 0.05}), {"A": 0.4}, -0.4, f, 0.0, 0.016, True, False)
    assert got["A"] == 0.05 and h == pytest.approx(-0.05)                          # buying the hedge back needs no borrow
    got, h, _ = _hedge_step(pd.Series({"A": 0.05}), {"A": 0.4}, -0.4, f, 0.0, 0.016, False, True)
    assert got["A"] == 0.05 and h == -0.4                                          # no close: shares kept
    got, h, _ = _hedge_step(pd.Series({"A": 0.3}), {"A": 0.3}, 0.2, f, 0.0, 0.016, True, False)
    assert h == 0.0                                                                # a long hedge closes, no short opens


def test_a_hedge_that_cannot_trade_is_not_scaled_by_the_ceiling(asof):
    q = -5000.0                                                                    # 40% of capital
    by = _go(asof, {**HELD, "HDG": q}, cap=0.6, facts={"can_trade": False})
    w = _weights(by)
    assert by["HDG"].qty == q and sum(abs(x) for x in w.values()) <= 0.6 + 1e-9


@pytest.mark.parametrize("bad", [None, {"asof": "2020-01-01"}, {"close": None}, {"close": float("nan")}, {"close": 0.0},
                                 {"can_short": None}, {"can_trade": 1}])
def test_facts_nobody_measured_refuse(asof, bad):
    with pytest.raises(ValueError, match="cef"):
        if bad is None:
            _run(_with(_spec(max_gross_stress=CAP), **KEYS), asof, HELD)
        else:
            _go(asof, facts=bad)


# ------------------------------------------------------------------ the whole book

def test_on_a_thin_day_the_book_and_its_hedge_keep_their_shares(asof):
    P, _ = _frames()
    held = {**HELD, "HDG": -700.0}
    by = _go(asof, held, min_adv_usd=1e12)
    assert {k: t.qty for k, t in by.items() if t.side != FLAT} == held
    none = _go(asof, {"HDG": -700.0}, min_adv_usd=1e12)
    assert none["HDG"].side == FLAT                                                # no fund held: the hedge closes


def test_every_name_gets_one_target_and_the_orders_carry_the_hedge(asof):
    out = _run(_with(_spec(max_gross_stress=CAP), **KEYS), asof, HELD, _facts(asof))
    names = [t.instrument for t in out]
    assert sorted(names) == sorted({*_spec()["frozen"]["universe"], "HDG"})
    P = _frames()[0]
    cl = P[P["date"] == P["date"].max()].set_index("ticker")["close"].to_dict() | {"HDG": CLOSE}
    d = decide(out, {k: int(v) for k, v in HELD.items()}, NAV_USD, cl, dict.fromkeys(names, True),
               session_date=_dates()[-1].date(), universe=names, cid_prefix="t", min_trade_usd=0.0)
    assert [o.side for o in d.orders if o.symbol == "HDG"] == ["sell"]


# ------------------------------------------------------------------ the spec

BAD = [None, True, {}, {**KEY, "x": 1}, {**KEY, "symbol": "MUN1"}, {**KEY, "symbol": "hdg"}, {**KEY, "symbol": ""}, {**KEY, "funds": []},
       {**KEY, "funds": ["MUN1", "MUN1"]}, {**KEY, "funds": ["ZZZ"]}, {**KEY, "funds": "MUN1"}, {**KEY, "step": 0},
       {**KEY, "step": 2}, {**KEY, "step": True}, {**KEY, "step": "0.02"}, {**KEY, "step": float("nan")}]


@pytest.mark.parametrize("spec", [
    *[_with(_live_like(), **{**KEYS, "max_gross_stress": CAP, "partnership_hedge": b}) for b in BAD],
    _with(_live_like(), **KEYS),                                                   # no ceiling
    _with({**_live_like(), "frozen": _spec(band=False, max_gross_stress=CAP)["frozen"]}, **KEYS),
    _with(_live_like(), max_gross_stress=CAP, partnership_hedge=KEY),              # a thin day would close the book
    _with(_live_like(), max_gross_stress=CAP, group_cap=0.3, **KEYS),
    _with(_live_like(), max_gross_stress=CAP, below_min_names="hold", partnership_hedges=KEY)])
def test_a_malformed_key_refuses_in_the_registry_and_the_sleeve(spec):
    for build in (lambda: registry.validate_spec(spec), lambda: CEFDiscountSleeve(spec, NAV_USD)):
        with pytest.raises(ValueError, match="partnership_hedge"):
            build()


def test_a_good_key_validates_and_only_c4_sets_it():
    """v6 is v5 plus the key and its note, byte for byte (c4_v5 checks the hash). FAILS on v5, by design."""
    registry.validate_spec(_with(_live_like(), max_gross_stress=CAP, **KEYS))
    for p in c4_v5.SPEC.parent.glob("*.frozen.json"):
        assert ("partnership_hedge" in json.loads(p.read_text())["frozen"]) == (p == c4_v5.SPEC), p.name
    live = json.loads(c4_v5.SPEC.read_text())
    assert (live["spec_id"], live["_supersedes"]) == ("c4_families.v6.20261229", "c4_families.v5.20261103")
    assert live["frozen"]["partnership_hedge"] == {"symbol": "AMLP", "funds": ["EMO", "KYN", "NML", "NXG"], "step": 0.02}
    note = live["frozen"].pop("_partnership_hedge_note")
    assert "close AMLP FIRST" in note and "REVERT" in note and "UNITS" in note
    del live["frozen"]["partnership_hedge"]
    assert live["frozen"] == c4_v5.v5_spec()["frozen"]
