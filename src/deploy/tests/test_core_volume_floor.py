"""Core's volume floor is $2m a day; C4's stays at $3m (team lead, 2026-12-24, docs/SYSTEM.md §5).

WHY A TEST. Below `min_names` eligible funds the sleeve flattens, so this one number decides
whether the book is invested or in cash. Every other sleeve test builds its own fixture spec with
a $3m floor, so the released value could move, either way, and none of them would notice.

The behaviour test reads the floor from the released spec and fails on v9 ($3m): the thin fund
below, about $2.5m a day, is refused there.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.deploy.sleeves import cef_discount as cefmod
from src.deploy.tests.test_group_cap import _signed, _spec, _targets, _write_panel

REPO = Path(cefmod.__file__).resolve().parents[3]
THIN = "TAX5"


def _frozen(name: str) -> dict:
    return json.loads((REPO / "ops" / "specs" / f"{name}.frozen.json").read_text())["frozen"]


def test_the_released_floors_and_the_note():
    core, c4 = _frozen("cef_discount"), _frozen("c4_families")
    assert core["min_adv_usd"] == 2_000_000.0
    assert c4["min_adv_usd"] == 3_000_000.0
    for word in ("UNITS", "WHY", "NOT DERIVED", "NOT CHOSEN", "CONSEQUENCE", "READ BY", "REVERT",
                 "FLATTENS", "3000000", "spec-cef_discount.v9.20261102"):
        assert word in core["_min_adv_usd_note"], word


def _held(floor: float, asof: str) -> set:
    spec = _spec(band=False)
    spec["frozen"]["min_adv_usd"] = floor
    return set(_signed(_targets(spec, asof)))


def test_a_fund_trading_between_2m_and_3m_a_day_is_held(tmp_path, monkeypatch):
    asof, _ = _write_panel(tmp_path, monkeypatch)
    px = pd.read_parquet(cefmod.PX_PATH)
    thin = px["ticker"] == THIN
    px.loc[thin, "volume"] = 2_500_000.0 / px.loc[thin, "close"]
    px.to_parquet(cefmod.PX_PATH)

    live = _held(_frozen("cef_discount")["min_adv_usd"], asof)
    assert THIN in live
    assert THIN not in _held(3_000_000.0, asof)              # the old floor refused it
    assert len(live) > 6                                     # not vacuous: the book is invested


def test_the_book_is_not_sold_when_volume_alone_falls(tmp_path, monkeypatch):
    """Every fund at $2.5m a day: flat at the old floor, invested at the released one."""
    asof, _ = _write_panel(tmp_path, monkeypatch)
    px = pd.read_parquet(cefmod.PX_PATH)
    px["volume"] = 2_500_000.0 / px["close"]
    px.to_parquet(cefmod.PX_PATH)
    assert len(_held(_frozen("cef_discount")["min_adv_usd"], asof)) >= 6
    assert _held(3_000_000.0, asof) == set()


def test_c4_research_reads_c4s_floor_not_the_cores(monkeypatch):
    """`c4_families.build_book` is what the C4 benchmark compares the sleeve with. It read the
    core's floor while the two were equal; it must follow C4's spec now that they are not."""
    from scripts.cef import band_frontier as bf
    from scripts.cef import c4_families as c4
    monkeypatch.setattr(bf, "MIN_ADV", 1_234_567.0)          # whatever the core's floor is
    seen = {}

    def fake(**kw):
        seen.update(kw)
        return pd.DataFrame(), None

    monkeypatch.setattr(bf, "build_targets", fake)
    monkeypatch.setattr(c4, "declared_mask", lambda *_a, **_k: None)
    c4.build_book(["AAA"])
    assert seen["min_adv"] == pytest.approx(_frozen("c4_families")["min_adv_usd"])
