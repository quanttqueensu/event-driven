"""Corporate-action residues (quantt/twin/residues.py), on fakes: a position IBKR holds that no plan may
trade (2026-12-02: PBT.ESC, the escrow unit of Permian Basin Royalty Trust's reorganization). The send
must neither order it nor refuse on it; the verify must book around it; any other quantity refuses."""
from __future__ import annotations

import dataclasses
import json
from decimal import Decimal

import pytest

from quantt.broker.ibkr import UnexpectedReply
from quantt.twin import config, residues, run, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_send import A, S, armed, world_and_books
from quantt.twin.tests.test_verify import FILLS


def write(p, res):
    p.write_text(json.dumps({"residues": res}))
    return p


def entry(q):
    return {"shares": q, "since": "2026-12-02", "slug": "events/x", "corporate_action": "test CA", "ruling": "test"}


def test_the_shipped_file_records_pbt_esc_at_minus_119():
    res = residues.load(config.REPO / "ops" / "twin" / "residues.json")
    assert res["PBT.ESC"]["shares"] == -119 and res["PBT.ESC"]["slug"] == "events/units_exdate_after"


def test_split_takes_out_a_residue_at_its_exact_quantity_and_refuses_any_other():
    res = {"ESCX": entry(-7)}
    assert residues.split({"AAA": 5, "ESCX": -7}, res) == ({"AAA": 5}, {"ESCX": -7})
    for pos in ({"AAA": 5, "ESCX": -5}, {"AAA": 5}, {"ESCX": 7}):
        with pytest.raises(residues.ResidueError, match="ESCX: IBKR holds"):
            residues.split(pos, res)
    assert residues.split({"AAA": 5}, {}) == ({"AAA": 5}, {})


def test_a_malformed_or_missing_file_raises(tmp_path):
    with pytest.raises(residues.ResidueError):
        residues.load(tmp_path / "absent.json")
    for bad in ({"ESCX": {"shares": 0}}, {"ESCX": dict(entry(-7), shares=True)},
                {"ESCX": dict(entry(-7), shares=-7.0)}, {"ESCX": {k: v for k, v in entry(-7).items() if k != "ruling"}}):
        with pytest.raises(residues.ResidueError):
            residues.load(write(tmp_path / "r.json", bad))


def test_the_send_orders_nothing_for_a_residue_and_does_not_refuse_on_it(tmp_path, _no_residues):
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    w.positions["ESCX"] = -7                      # the corporate action lands after the epoch
    w.unknown_symbols.add("ESCX")                 # and IBKR has no contract a client can resolve
    write(_no_residues, {"ESCX": entry(-7)})
    armed(st)
    assert run.send(d) == 0, out.getvalue()
    assert "ESCX" not in {s for _, s, _ in w.placed}
    rec = run.latest_send_record(st["twin"] / "2026-11-27")
    assert rec["residues"] == {"ESCX": -7} and not rec["refusals"]


def test_the_send_refuses_when_a_residue_is_not_at_its_recorded_quantity(tmp_path, _no_residues):
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    w.positions["ESCX"] = -5
    write(_no_residues, {"ESCX": entry(-7)})
    armed(st)
    assert run.send(d) == run.EXIT_REFUSED
    assert not w.placed
    rec = run.latest_send_record(st["twin"] / "2026-11-27")
    assert [r["gate"] for r in rec["refusals"]] == ["residues"]


def test_the_verify_books_around_a_residue_and_records_it_apart(tmp_path, _no_residues):
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    w.positions["ESCX"] = -7
    w.unknown_symbols.add("ESCX")
    write(_no_residues, {"ESCX": entry(-7)})
    armed(st)
    assert run.send(d) == 0, out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 27, 12, 59, 50))
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    assert verify.verify(d) == 0, out.getvalue()
    v = json.loads((st["twin"] / "2026-11-27" / "verify.json").read_text())
    assert v["ledger_applied"] and v["ok"]
    assert v["residues"]["held"] == {"ESCX": -7} and v["residues"]["marked"] is False
    assert "ESCX" not in v["positions_after"]
    assert all("ESCX" not in r["shares"] for r in json.loads((st["twin"] / "ledger.json").read_text())["sleeves"].values())


def test_the_verify_does_not_book_when_a_residue_changed(tmp_path, _no_residues):
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    write(_no_residues, {"ESCX": entry(-7)})
    w.positions["ESCX"] = -7
    armed(st)
    assert run.send(d) == 0, out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 27, 12, 59, 50))
    w.positions["ESCX"] = -3                      # changed after the send, before the verify
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    assert verify.verify(d) != 0
    v = json.loads((st["twin"] / "2026-11-27" / "verify.json").read_text())
    assert not v["ledger_applied"] and any("ESCX: IBKR holds" in p for p in v["problems"])


# -- a distribution paid in shares: an extra inside a name the ledger holds (TY, 2026-12-23) -------------

def extra(q):
    return dict(entry(1), shares=q)


def write_extra(p, extras, res=None):
    p.write_text(json.dumps({"residues": res or {}, "stock_distributions": extras}))


def row(sym, q):
    return {"symbol": sym, "local_symbol": sym, "sec_type": "STK", "currency": "USD", "position": q}


def held_name(tmp_path, position=7.3443):
    """The books of test_send plus TYX: the events slug holds 6 and its plan sells to 5; IBKR lists `position`."""
    st, w, mk, d, out = world_and_books(tmp_path)
    F.write_events_plan(st["events"], S, A, {"specdiv_wait": {"IWM": -10, "PDI": 5, "TYX": 5}, "pead_small_long": {"IWM": -5}},
                        {}, {"IWM": 229.0, "PDI": 19.9, "TYX": 30.34})
    led = json.loads((st["twin"] / "ledger.json").read_text())
    led["sleeves"]["events/specdiv_wait"] = {"shares": {"TYX": 6}, "cash": 0.0, "stale_sessions": 0}
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    w.positions["TYX"] = position
    mk.prints["TYX"] = 30.0
    armed(st)
    return st, w, mk, d, out


def test_the_shipped_file_records_ty_at_the_extra_ibkr_shows():
    ty = residues.load_stock_distributions(config.REPO / "ops" / "twin" / "residues.json")["TY"]
    assert ty["shares"] == Decimal("1.3443") == round(Decimal(17) * Decimal("2.3050") / Decimal("29.15"), 4)
    rows = [row("TY", 7.3443), row("PDI", 10.0)]
    assert residues.positions_apart(rows, {"TY": ty}) == ({"PDI": 10, "TY": 6}, {}, {"TY": "1.3443"})
    assert rows[0]["position"] == 7.3443                                       # the raw rows stay as IBKR sent them


@pytest.mark.parametrize("rows", [[], [row("TYX", 7.0)], [row("TYX", 7.35)], [row("TYX", None)],
                                  [row("TYX", 7.3443), row("TYX", 1.0)]])
def test_an_extra_that_changed_or_vanished_raises(rows):
    ex = {"TYX": extra(Decimal("1.3443"))}
    with pytest.raises(residues.ResidueError, match="stock distribution TYX"):
        residues.positions_apart(rows, ex)


def test_an_unrecorded_fraction_still_raises():
    with pytest.raises(UnexpectedReply, match="position AAA = 2.5 is not a whole number"):
        residues.positions_apart([row("TYX", 7.3443), row("AAA", 2.5)], {"TYX": extra(Decimal("1.3443"))})


def test_a_malformed_stock_distribution_raises(tmp_path):
    p = tmp_path / "r.json"
    for bad in (1.3443, "0", "x", "NaN", True, None):
        write_extra(p, {"TYX": extra(bad)})
        with pytest.raises(residues.ResidueError):
            residues.load_stock_distributions(p)
    write_extra(p, {"TYX": {"shares": "1.5"}})
    with pytest.raises(residues.ResidueError, match="lacks"):
        residues.load_stock_distributions(p)
    write_extra(p, {"TYX": extra("1.5")}, {"TYX": entry(2)})
    with pytest.raises(residues.ResidueError, match="both"):
        residues.load_stock_distributions(p)


def test_the_send_holds_the_name_and_sends_every_other_order(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path)
    write_extra(_no_residues, {"TYX": extra("1.3443")})
    assert run.send(d) == 0, out.getvalue()
    sent = {s for _, s, _ in w.placed}
    assert "TYX" not in sent and {"PDI", "NAD", "IWM", "MHD"} <= sent          # the events book traded IWM
    rec = run.latest_send_record(st["twin"] / "2026-11-27")
    assert rec["stock_distributions"] == {"TYX": "1.3443"} and not rec["refusals"]
    assert rec["books"]["events"]["status"] == "decided"


def switch_off(d):
    """The hold rule off (quantt/twin/hold_one.py), whatever ops/twin/ibkr_twin.json ships."""
    d.cfg = dataclasses.replace(d.cfg, hold_one_name=False)


def test_without_a_record_the_fraction_stops_every_book(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path)
    switch_off(d)
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    rec = run.latest_send_record(st["twin"] / "2026-11-27")
    assert [r["gate"] for r in rec["refusals"]] == ["ibkr_read"]


@pytest.mark.parametrize("position, gate", [(7.0, "residues"), (8.3443, "ledger")])
def test_the_send_refuses_when_the_extra_or_the_holding_changed(tmp_path, _no_residues, position, gate):
    st, w, mk, d, out = held_name(tmp_path, position)
    write_extra(_no_residues, {"TYX": extra("1.3443")})
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    rec = run.latest_send_record(st["twin"] / "2026-11-27")
    assert [r["gate"] for r in rec["refusals"]] == [gate]


def test_the_probe_reads_an_account_with_a_recorded_extra(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path)
    switch_off(d)
    assert run.probe(d) == 1 and "PROBE FAIL: UnexpectedReply: position TYX" in out.getvalue()
    write_extra(_no_residues, {"TYX": extra("1.3443")})
    assert run.probe(d) == 0, out.getvalue()
    doc = json.loads(sorted((st["twin"] / "probe").glob("*.json"))[-1].read_text())
    assert doc["positions_by_symbol"]["TYX"] == 6 and doc["stock_distributions"] == {"TYX": "1.3443"}
    write_extra(_no_residues, {"TYX": extra("1.25")})
    assert run.probe(d) == 1 and "PROBE FAIL: ResidueError: stock distribution TYX" in out.getvalue()


def test_the_verify_books_the_day_and_measures_the_books_pnl(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path)
    write_extra(_no_residues, {"TYX": extra("1.3443")})
    assert run.send(d) == 0, out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 27, 12, 59, 50))
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    assert verify.verify(d) == 0, out.getvalue()
    day = st["twin"] / "2026-11-27"
    v = json.loads((day / "verify.json").read_text())
    assert v["ledger_applied"] and v["ok"] and not v["quarantine"]["held"]
    assert v["residues"]["stock_distributions"] == {"TYX": "1.3443"} and v["positions_after"]["TYX"] == 6
    assert v["slug_pnl"]["events/specdiv_wait"] is not None
    led = json.loads((st["twin"] / "ledger.json").read_text())
    assert led["sleeves"]["events/specdiv_wait"]["shares"]["TYX"] == 6
    raw = json.loads((day / verify.RAW_FILE).read_text())
    assert [r["position"] for r in raw["positions"] if r["symbol"] == "TYX"] == [7.3443]


def test_the_verify_does_not_book_when_the_extra_changed_after_the_send(tmp_path, _no_residues):
    st, w, mk, d, out = held_name(tmp_path)
    write_extra(_no_residues, {"TYX": extra("1.3443")})
    assert run.send(d) == 0, out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 27, 12, 59, 50))
    w.positions["TYX"] = 7.0                                                   # the fraction was sold for cash
    before = (st["twin"] / "ledger.json").read_text()
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    verify.verify(d)
    assert (st["twin"] / "ledger.json").read_text() == before                  # nothing booked, nothing lost:
    assert (st["twin"] / "2026-11-27" / verify.RAW_FILE).exists()              # the rows are kept for a repair
    assert "stock distribution TYX" in out.getvalue()
