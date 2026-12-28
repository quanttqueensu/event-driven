"""`max_name_weight` and `cap_target_gross`: ceilings on the target, before the band (2026-12-28).

What must hold: absent, null and false change nothing, reasons included; each binds when it should, keeps
longs equal to shorts and never raises gross; the held-book cap stays behind them; and a malformed or
misspelt key refuses the spec, because absent is today's book and a typo would read as protection."""
import copy

import numpy as np
import pandas as pd
import pytest

from src.deploy.registry import cef_ceilings, validate_spec
from src.deploy.sleeves.cef_discount import _cap_names
from src.deploy.tests.test_group_cap import (_fingerprint, _held_book, _signed, _spec, _targets,
                                             _write_panel)

M, CAP = 1.3, 1.8


@pytest.fixture
def panel(tmp_path, monkeypatch):
    return _write_panel(tmp_path, monkeypatch)


def spec(band=True, **keys):
    s = _spec(max_gross_stress=CAP, band=band)
    s["frozen"].update(sizing_multiplier=M, **keys)
    return s


def test_absent_null_and_false_are_byte_identical(panel):
    asof, close = panel
    held = _held_book(asof, close, _spec(band=False))
    assert len(held) >= 6
    for holdings in ({}, held):
        base = _fingerprint(_targets(spec(), asof, holdings))
        assert base == _fingerprint(_targets(spec(max_name_weight=None, cap_target_gross=None), asof, holdings))
        assert base == _fingerprint(_targets(spec(cap_target_gross=False), asof, holdings))
        assert "nmax" not in base and "gtarget" not in base
    # Control: the keys can change this book, so the comparison above is not vacuous.
    assert base != _fingerprint(_targets(spec(max_name_weight=0.1, cap_target_gross=True), asof, held))


def test_name_ceiling_binds_in_account_units_and_keeps_the_book_balanced(panel):
    asof, _ = panel
    free = _signed(_targets(spec(band=False), asof))
    top = max(abs(v) for v in free.values())
    cap = 0.8 * top
    s = spec(band=False, max_name_weight=cap)
    got = _signed(_targets(s, asof))
    assert set(got) == set(free)
    assert max(abs(v) for v in got.values()) <= cap + 1e-12         # of the ACCOUNT, not of the unit book
    assert abs(sum(got.values())) < 1e-12
    assert sum(map(abs, got.values())) < sum(map(abs, free.values()))
    assert all(np.sign(got[t]) == np.sign(free[t]) for t in free)
    reasons = [t.reason for t in _targets(s, asof) if t.weight]
    assert reasons and all(f"nmax={cap:.4f}*" in r for r in reasons)


def test_a_ceiling_that_does_not_bind_moves_no_weight(panel):
    asof, _ = panel
    assert _signed(_targets(spec(), asof)) == _signed(_targets(spec(max_name_weight=1.7), asof))


def test_cap_names_shrinks_only_the_larger_side():
    w = pd.Series(dict(a=.50, b=.10, c=-.25, d=-.20, e=-.15))
    got, over = _cap_names(w, .30)
    assert over == ["a"]
    assert got[["a", "b"]].tolist() == [.30, .10]                    # the smaller side after clipping: untouched
    assert got[["c", "d", "e"]].tolist() == pytest.approx([-.25 * .4 / .6, -.20 * .4 / .6, -.15 * .4 / .6])
    assert abs(got.sum()) < 1e-15
    same, none = _cap_names(w, .60)
    assert same is w and none == []


def test_cap_names_refuses_what_it_cannot_measure():
    with pytest.raises(ValueError, match="not finite"):
        _cap_names(pd.Series(dict(a=.5, b=np.nan)), .3)
    with pytest.raises(ValueError, match="balance"):
        _cap_names(pd.Series(dict(a=.5, b=.1)), .3)


def test_the_gross_ceiling_acts_before_the_band(panel):
    """A book held at its own capped target is left alone. Without the key the band sees the uncapped
    target, trades names towards it, and the cap on the held book then scales every line back."""
    asof, close = panel
    s0, s1 = spec(), spec(cap_target_gross=True)
    for s in (s0, s1):
        s["frozen"].update(max_gross_stress=0.9, vol_target_annual=0.30)      # the target's gross is far above
    full = copy.deepcopy(s1)
    del full["frozen"]["band_width"]
    want = _signed(_targets(full, asof))
    assert sum(map(abs, want.values())) == pytest.approx(0.9)
    held = {t: float(int(500_000.0 * v / close[t])) for t, v in want.items()}      # rounded down: just inside

    def orders(s):
        return [t for t in _targets(s, asof, held) if t.weight is not None or t.side == "FLAT"
                if held.get(t.instrument)]
    assert orders(s1) == []                                               # held at target: nothing to do
    assert len(orders(s0)) == len(held)                                   # today's order: every line is traded


def test_the_held_book_cap_still_stands_behind_it(panel):
    asof, close = panel
    s = spec(cap_target_gross=True, max_name_weight=0.6)
    held = {t: float(np.sign(v) * round(1.0 * 500_000.0 / close[t])) for t, v in
            _signed(_targets(spec(band=False), asof)).items()}               # far above the ceiling
    got = _signed(_targets(s, asof, held))
    assert got and sum(map(abs, got.values())) <= CAP + 1e-9


@pytest.mark.parametrize("keys", [
    dict(max_name_weight=60), dict(max_name_weight=1.8), dict(max_name_weight=0), dict(max_name_weight=-.6),
    dict(max_name_weight=True), dict(max_name_weight="0.6"), dict(max_name_weight=float("nan")),
    dict(cap_target_gross=1), dict(cap_target_gross="true"), dict(max_name_wieght=.6), dict(max_nameweight=.6),
    dict(cap_target_gros=True), dict(_max_name_weight=.6), dict(max_name_weight=.6, group_cap=.3)])
def test_malformed_or_misspelt_keys_refuse_the_spec(keys):
    s = spec(**keys)
    with pytest.raises(ValueError):
        cef_ceilings(s["frozen"])
    with pytest.raises(ValueError):
        _targets(s, "2026-01-02")


def test_the_gross_ceiling_needs_a_ceiling():
    with pytest.raises(ValueError, match="max_gross_stress is not set"):
        cef_ceilings({"cap_target_gross": True})


def test_no_released_spec_sets_either_key_and_the_live_one_would_accept_them():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[3] / "ops" / "specs"
    for f in ("cef_discount", "c4_families"):
        frozen = json.loads((root / f"{f}.frozen.json").read_text())["frozen"]
        assert cef_ceilings(frozen) == {"name": None, "target_gross": False}, f
    live = json.loads((root / "cef_discount.frozen.json").read_text())
    live["frozen"].update(max_name_weight=0.6, cap_target_gross=True)
    validate_spec(live)
