"""ops/record_stock_distribution.py: the figures must agree before anything is written. Files only."""
import json

import pytest

from ops import record_stock_distribution as rsd
from quantt.twin import residues


@pytest.fixture
def path(tmp_path):
    """Not the shipped file: the day RVT or STK is recorded there, a copy of it would refuse every record below, and
    these tests would stop the release that records it (rehearsal of 2026-12-24)."""
    rest = {"since": "2026-12-23", "slug": "events/x", "corporate_action": "test", "ruling": "test"}
    p = tmp_path / "residues.json"
    p.write_text(json.dumps({"_note": "\u2014", "residues": {"PBT.ESC": {"shares": -119, **rest}},
                             "stock_distributions": {"TY": {"shares": "1.3443", **rest}}}, indent=2, ensure_ascii=False) + "\n")
    return p


def args(**kw):
    a = {"symbol": "RVT", "ibkr": "5.0123", "ledger": "0", "shares": "5.0123", "held": "60", "amount": "1.254",
         "price": "15.11", "since": "2026-12-29",
         "slug": "events/uit_termination", "action": "the fund's notice of 2026-12-01", "ruling": "team lead", **kw}
    return [x for k, v in a.items() for x in (f"--{k}", v)]


def test_the_file_is_written_as_the_twin_reads_it_and_nothing_else_in_it_changes(path, capsys):
    before = json.loads(path.read_text())
    shipped = residues.RESIDUES_FILE.read_text()                           # in the same layout, so a diff shows the entry only
    assert shipped == json.dumps(json.loads(shipped), indent=2, ensure_ascii=False) + "\n"
    assert rsd.main(args(), path) == 0                                     # sold since: the extra IS IBKR's whole figure
    said = capsys.readouterr().out.splitlines()                           # the evidence, and where a person keeps it
    assert "(IBKR 5.0123, ledger 0, issued at about $15.0111: 60 held at the ex-date x $1.254, checked against $15.11)" in said[0]
    assert said[1:] == [rsd.KEEP] and "desk/DECISIONS.md" in rsd.KEEP and sorted(path.parent.iterdir()) == [path]
    assert rsd.main(args(symbol="STK", ibkr="-267.6889", ledger="-200", shares="-67.6889", held="-200",       # made-up counts
                         amount="13.2298", price="39.09"), path) == 0
    assert "IBKR -267.6889, ledger -200, issued at about $39.0900" in capsys.readouterr().out
    got = residues.load_stock_distributions(path)
    assert str(got["RVT"]["shares"]) == "5.0123" and str(got["STK"]["shares"]) == "-67.6889"
    after = json.loads(path.read_text())
    for s in ("RVT", "STK"):               # the file is public: no count we hold, nor a figure that gives one exactly
        assert set(after["stock_distributions"].pop(s)) == set(residues.REQUIRED)
    assert after == before
    rows = [{"symbol": "STK", "sec_type": "STK", "currency": "USD", "position": -267.6889}]
    assert residues.positions_apart(rows, {"STK": got["STK"]})[0] == {"STK": -200}


@pytest.mark.parametrize("extra, held, price, ok", [
    ("5.0123", "60", "15.11", True),       # IBKR's own figure, not the 4.9795 of the close: 0.7% under it
    ("5.5324", "60", "15.11", True), ("5.5330", "60", "15.11", False),       # 10% below the close, and past it
    ("4.5270", "60", "15.11", True), ("4.5260", "60", "15.11", False),       # 10% above it, and past it
    ("6.0123", "60", "15.11", False), ("4.0123", "60", "15.11", False),      # a second fill of one share, either way
    ("4", "60", "15.11", True), ("5", "60", "15.11", True),                  # whole shares, the fraction in cash
    ("3", "60", "15.11", False), ("6", "60", "15.11", False),
    ("-5.0123", "-60", "15.11", True), ("5.0123", "-60", "15.11", False),    # a short pays: more shares short
    ("4.2300", "60", "17.80", True), ("4.2300", "60", "15.11", False)])      # the published issue price settles it
def test_the_extra_must_be_the_notices_payment_within_ten_percent(path, capsys, extra, held, price, ok):
    before = path.read_text()
    assert rsd.PRICE_TOLERANCE == rsd.Decimal("0.10")
    assert rsd.main(args(ibkr=extra, shares=extra, held=held, price=price), path) == (0 if ok else 2)
    assert ok == (path.read_text() != before)
    if not ok:
        assert "Record nothing until it is explained" in (e := capsys.readouterr().err) or "on the other side" in e


@pytest.mark.parametrize("kw, why", [
    (dict(symbol="XX", held="0"), "not a whole number of shares held"),
    (dict(symbol="XX", held="60.5"), "not a whole number of shares held"),
    (dict(symbol="XX", amount="0"), "must both be above zero"), (dict(symbol="XX", price="-1"), "must both be above zero"),
    (dict(symbol="XX", ibkr="7.3443", ledger="6", shares="7.3443"), "the whole of IBKR's position"),
    (dict(symbol="XX", ibkr="7.3443", ledger="6", shares="0.3443"), "the ledger has 6"),
    (dict(symbol="XX", ibkr="7.3443", ledger="6", shares="1.3444"), "is IBKR's figure less the ledger's, 1.3443"),
    (dict(symbol="XX", ibkr="-267.6889", ledger="-200", shares="67.6889"), "the ledger has -200"),
    (dict(symbol="XX", ledger="0.5"), "not a whole number"),
    (dict(symbol="XX", ibkr="6", ledger="6", shares="0"), "nothing to record"),
    (dict(symbol="XX", shares="about 5"), "not a number"),
    (dict(symbol="XX", since="29 Dec"), "not a date"),
    (dict(symbol="XX", action=" "), "--action is empty"),
    (dict(symbol="TY"), "already has an entry"),
    (dict(symbol="PBT.ESC"), "already has an entry")])
def test_it_refuses_and_leaves_the_file_as_it_was(path, capsys, kw, why):
    before = path.read_text()
    assert rsd.main(args(**kw), path) == 2
    said = capsys.readouterr()
    assert why in said.err and not said.out and path.read_text() == before
    assert sorted(x.name for x in path.parent.iterdir()) == [path.name]
