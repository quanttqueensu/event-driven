"""ops/record_prepared_distribution.py and the file it reads: STK, RVT and RMT, prepared on 2026-12-24. The counts
here are made up. Files only."""
import datetime as dt
import json

import pytest

from ops import record_prepared_distribution as rpd
from quantt.twin import residues

DAY = dt.date(2026, 12, 30)
PUBLISHED = {"price": "39.09", "source": "the fund's page, 2026-12-29"}            # STK's, made up: its notice gives none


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


@pytest.fixture
def path(tmp_path):
    """Not the shipped file, which has these names from the day they are recorded: this must pass on that release."""
    p = tmp_path / "residues.json"
    p.write_text(json.dumps({"_note": "test", "residues": {}, "stock_distributions": {}}))
    return p


def pasted(symbol, ibkr, ledger, held, last="0", probe=True, booked="2026-12-28", rows=(), day=DAY) -> str:
    """The two outputs a person pastes, each under the line that says its day: the probe's line, and the script's lines
    for the name (RUNBOOK 9.10)."""
    diff = rpd.Decimal(ibkr) - int(ledger)
    line = f"PROBE OFF THE LEDGER {symbol}: IBKR {ibkr}, the ledger {int(ledger):+d}, difference {diff:+}\n" if probe and diff else ""
    first = int(ledger) - int(last) - int(held)                                      # what brought the count from `held` to the ledger's
    rows = rows or [f"2026-12-10 sent 0 executed 0 in 0 order(s), IBKR held {held}.0",             # before every ex-date
                    f"2026-12-24 sent {first} executed {first}.0 in 1 order(s), IBKR held {int(ledger) - int(last)}.0",
                    f"2026-12-28 sent {last} executed {last}.0 in 1 order(s), IBKR held {ledger}.0"]
    return (f"PROBE OF {day} 14:31 New York\nPROBE gateway logged in; base CAD\n" + line + f"SCRIPT OF {day} 14:32 New York\nXYZ ledger 5 booked to {booked}\n   2026-12-28 sent 5 executed 5 in 1 order(s), "
            f"IBKR held 5.0\n{symbol} ledger {ledger} booked to {booked}\n" + "".join(f"   {r}\n" for r in rows))


def run(path, symbol, ibkr, ledger, held, today=DAY, text=None, last="0", **kw):
    f = path.with_name("pasted.txt")
    f.write_text(pasted(symbol, ibkr, ledger, held, last, day=today) if text is None else text)
    a = {"symbol": symbol, "read": str(f), "held": held, "ruling": "who, when", **(PUBLISHED if symbol == "STK" else {}), **kw}
    return rpd.main([x for k, v in a.items() if v is not None for x in (f"--{k}", v)], path, today=today)


def got(path):
    return {s: str(e["shares"]) for s, e in residues.load_stock_distributions(path).items()}


# {name: (IBKR, the ledger, held then)}, each at the size its notice gives, and the extra it makes
PAID = {"RVT": ("8.2991", "0", "100"), "RMT": ("14.6296", "0", "100"), "STK": ("-133.8445", "-100", "-100")}
EXTRA = {"RVT": "8.2991", "RMT": "14.6296", "STK": "-33.8445"}


@pytest.mark.parametrize("names", [("STK",), ("RVT",), ("RMT",), ("RVT", "RMT"), ("STK", "RVT"), ("STK", "RVT", "RMT")])
def test_any_of_the_three_is_recorded_and_the_others_need_nothing(path, names):
    before = json.loads(path.read_text())
    for s in names:
        assert run(path, s, *PAID[s]) == 0
    assert got(path) == {s: EXTRA[s] for s in names}
    after = json.loads(path.read_text())
    for s in names:
        e = after["stock_distributions"].pop(s)
        assert set(e) == set(residues.REQUIRED) and e["ruling"] == "who, when"          # no count that we hold
    assert after == before


@pytest.mark.parametrize("price, ibkr, ledger, shares, held, ok", [
    ("39.09", "-133.8445", "-100", "-33.8445", "-100", True),      # a third of the holding
    ("51.32", "-125.7790", "-100", "-25.7790", "-100", True),
    ("39.09", "-93.8445", "-60", "-33.8445", "-100", True),        # a ledger's count that has changed since the ex-date
    ("39.09", "-33.8445", "0", "-33.8445", "-100", True),          # all of it
    ("39.09", "-97.6309", "-100", "2.3691", "7", True),            # paid on another day's count, with the other sign
    ("39.09", "-134.3000", "-100", "-34.3000", "-100", True),      # a fraction, less than half a share away
    ("39.09", "-134.8445", "-100", "-34.8445", "-100", False),     # one share of an order filled twice
    ("39.09", "-132.8445", "-100", "-32.8445", "-100", False),
    ("39.09", "-133", "-100", "-33", "-100", True),                # whole shares, and cash for the fraction
    ("39.09", "-134", "-100", "-34", "-100", False),               # rounded up, or one share filled twice
    ("39.09", "-132", "-100", "-32", "-100", False),
    ("38.90", "-134", "-100", "-34", "-100", True),                # 34.0098
    ("38.91", "-134", "-100", "-34", "-100", True),                # 34.0010, and at 38.9149 it is 33.9967
    ("38.91", "-133", "-100", "-33", "-100", True),
    ("39.09", "-66.1555", "-100", "33.8445", "-100", False),       # the short made smaller: not a payment on it
    ("39.09", "-100", "-100", "0", "-100", False)])                # charged in cash: IBKR has the ledger's count
def test_with_the_published_price_the_count_agrees_to_the_share_or_is_refused(path, price, ibkr, ledger, shares, held, ok):
    """Until 2026-12-24 any issue price from 35.18 to 56.45 passed, that is 23.4 to 37.6 shares for 100 held."""
    before = path.read_text()
    assert run(path, "STK", ibkr, ledger, held, price=price) == (0 if ok else 2)
    assert (got(path) == {"STK": shares}) if ok else (path.read_text() == before)


@pytest.mark.parametrize("missing", [{"price": None}, {"source": None}, {"price": None, "source": None}, {"price": ""}, {"source": " "},
                                     {"price": "39.1"}, {"price": "39"}, {"price": "0.00"}, {"price": "about 39.09"}])
def test_stk_is_not_recorded_without_the_price_the_fund_published_and_where(path, _ready, missing):
    """Project setup, 2026-12-24: C4 then stays held, or every book with the hold rule off."""
    before, ready = path.read_text(), _ready.read_text()
    assert run(path, "STK", *PAID["STK"], **missing) == 2 and path.read_text() == before and _ready.read_text() == ready


def early(text, at="14:01") -> str:
    """The same paste with one more probe in front of it, taken at `at`."""
    return text.split("SCRIPT OF")[0].replace("14:31", at) + text


def unpriced(path, extra="-33.8445", last="0", at="14:01", looked="the fund's page, 2026-12-30 08:50", **kw):
    """STK without a published price: 30 bought on 12-17, `last` on 12-28, and then the shares."""
    n, ledger = int(last != "0"), str(-100 + int(last))
    rows = ["2026-12-17 sent 30 executed 30.0 in 1 order(s), IBKR held -100.0", f"2026-12-28 sent {last} executed {last}.0 in {n} order(s), IBKR held {ledger}.0"]
    text = pasted("STK", str(rpd.Decimal(ledger) + rpd.Decimal(extra)), ledger, "-100", rows=rows)
    return run(path, "STK", "", "", "-100", text=early(text, at) if at else text, **{"price": None, "source": None, "unpublished": looked, **kw})


def test_stk_without_a_published_price_prints_all_three_conditions_with_their_evidence(path, _ready, capsys):
    """Project setup, 2026-12-24: the one exception, and the private record states each condition with what shows it."""
    assert unpriced(path) == 0 and got(path) == {"STK": "-33.8445"}
    said = capsys.readouterr().out
    for x in ("NO PUBLISHED PRICE, looked for: the fund's page, 2026-12-30 08:50. ", "(a) on 2026-12-28 IBKR held the ledger's count, and the last order in it was 30, on 2026-12-17; ",
              "(b) 33.8445 shares is within 25.7790 to 33.8445 at the closes $51.32 and $39.09; ", "(c) the same count at 14:01 and 14:31. ",
              "If the fund publishes its price later, compare this record with it once.", "NOTHING ASSUMED about a late second fill: the last count without"):
        assert x in said, (x, said)
    assert "looked for" not in path.read_text() + _ready.read_text()


@pytest.mark.parametrize("last", ["-1", "1", "-30"])
def test_condition_a_a_read_after_the_last_order_showed_the_ledgers_count(path, capsys, last):
    assert unpriced(path, last=last) == 2 and got(path) == {}
    assert f"condition (a): no evening's read after the last order in it ({last} on 2026-12-28)" in capsys.readouterr().err


@pytest.mark.parametrize("extra, ok", [("-25.7790", True), ("-30.1234", True), ("-33", True), ("-25", True),
                                       ("-33.8455", False), ("-25.7780", False), ("-34", False), ("-24", False), ("-44.8445", False)])
def test_condition_b_the_count_is_within_the_two_closes(path, capsys, extra, ok):
    assert unpriced(path, extra) == (0 if ok else 2) and (ok or got(path) == {})
    assert ok or "condition (b): 100 held x $13.2298 is 25.7790 to 33.8445 shares" in capsys.readouterr().err


@pytest.mark.parametrize("at, why", [(None, "and has 14:31"), ("14:02", "and has 14:02 and 14:31"), ("14:31", "and has 14:31"), ("14:01", None), ("09:00", None)])
def test_condition_c_two_reads_of_the_day_half_an_hour_apart_show_the_same_count(path, capsys, at, why):
    assert unpriced(path, at=at) == (2 if why else 0)
    assert not why or f"condition (c): it needs two probes of today that show the name, 30 minutes apart or more, {why}" in capsys.readouterr().err


def test_two_reads_that_differ_or_that_do_not_show_the_name_are_not_two_reads(path):
    one = pasted("STK", "-133.8445", "-100", "-100")
    ask = {"price": None, "source": None, "unpublished": "the fund's page"}
    for other in (early(one).replace("IBKR -133.8445, the ledger -100, difference -33.8445", "IBKR -120.5000, the ledger -100, difference -20.5000", 1),
                  "PROBE OF 2026-12-30 12:00 New York\nPROBE gateway logged in; base CAD\n" + one):
        assert run(path, "STK", "", "", "-100", text=other, **ask) == 2 and got(path) == {}
    assert run(path, "STK", "", "", "-100", text=early(one), **ask) == 0


def test_the_exception_is_said_aloud_and_is_for_stk_alone(path, capsys):
    assert unpriced(path, looked=None) == 2 and unpriced(path, looked=" ") == 2                       # a forgotten --price
    assert capsys.readouterr().err.count("because its notice gives no price") == 2
    assert unpriced(path, **PUBLISHED) == 2 and got(path) == {}
    assert run(path, "RVT", *PAID["RVT"], text=early(pasted("RVT", *PAID["RVT"])), unpublished="the fund's page") == 2 and got(path) == {}
    assert capsys.readouterr().err.count("--unpublished is for a name whose notice gives no price") == 2


@pytest.mark.parametrize("last, extra, ok", [("0", "8.2991", True), ("-1", "9.2991", False), ("1", "9.9999", False), ("-9", "8.2991", False)])
def test_any_name_with_an_order_above_a_tenth_of_the_payment_needs_the_published_price_too(path, capsys, last, extra, ok):
    """One order more than a tenth of what is left without it: the 10% on the close would not show it filled again."""
    assert run(path, "RVT", extra, "0", "100", last=last) == (0 if ok else 2)
    assert ok or "more than a tenth of the payment" in capsys.readouterr().err
    path.write_text(json.dumps({"_note": "test", "residues": {}, "stock_distributions": {}}))
    if not ok:                                                                      # and with it, to the share
        assert run(path, "RVT", extra, "0", "100", last=last, price="15.11", source="the fund") == (0 if extra == "8.2991" else 2)


def test_a_small_order_leaves_the_check_against_the_close(path, capsys):
    rows = ["2026-12-10 sent 0 executed 0 in 0 order(s), IBKR held 100.0", "2026-12-14 sent -99 executed -99.0 in 1 order(s), IBKR held 1.0",
            "2026-12-15 sent 0 executed 0 in 0 order(s), IBKR held 1.0", "2026-12-28 sent -1 executed -1.0 in 1 order(s), IBKR held 0.0"]
    assert run(path, "RVT", "", "", "1000", text=pasted("RVT", "82.9914", "0", "1000", rows=[r.replace(" 100.0", " 1000.0").replace("-99", "-999") for r in rows])) == 0
    assert "Up to 1 shares of this figure could be such a fill: the order of 2026-12-28 (-1)" in capsys.readouterr().out


@pytest.mark.parametrize("held, why", [("-104", "not the count that the payment goes by"), ("-100", None), ("7", None)])
def test_held_is_the_count_of_the_ex_date_or_the_record_date_and_of_no_other_evening(path, capsys, held, why):
    """With another evening's count, one or two shares filled twice would agree to the share."""
    rows = ["2026-12-04 sent -6 executed -6.0 in 1 order(s), IBKR held 1.0", "2026-12-14 sent -105 executed -105.0 in 1 order(s), IBKR held -104.0",
            "2026-12-21 sent 4 executed 4.0 in 1 order(s), IBKR held -100.0", "2026-12-24 sent 0 executed 0 in 0 order(s), IBKR held -100.0"]
    extra = {"-104": "-35.1983", "-100": "-33.8445", "7": "2.3691"}[held]
    now = str(rpd.Decimal(-100) + rpd.Decimal(extra))
    assert run(path, "STK", "", "", held, text=pasted("STK", now, "-100", "-100", rows=rows)) == (2 if why else 0)
    said = capsys.readouterr()
    assert why in said.err if why else {
        "-100": "IT WENT BY the count at the close before the ex-date, 2026-12-23 (-100.0), and not by the count on the record date, 2026-12-02 (7.0).",
        "7": "IT WENT BY the count on the record date, 2026-12-02 (7.0), and not by the count at the close before the ex-date, 2026-12-23 (-100.0)."
    }[held] in said.out


@pytest.mark.parametrize("symbol, shares, ok", [
    ("RVT", "8", True), ("RVT", "9", True), ("RVT", "6", False), ("RVT", "10", False),
    ("RMT", "14", True), ("RMT", "13", True), ("RMT", "12", False), ("RMT", "17", False)])
def test_whole_shares_are_checked_for_size_too(path, symbol, shares, ok):
    """Cash for the fraction leaves them up to one share short, beyond the 10% (ops/record_stock_distribution.py)."""
    assert run(path, symbol, shares, "0", "100") == (0 if ok else 2)


def test_the_published_price_and_the_first_day_replace_what_was_prepared(path):
    assert run(path, "RVT", "6.2700", "0", "100") == 2
    assert run(path, "RVT", "6.2700", "0", "100", price="20.00", source="the fund", since="2026-12-31") == 0
    assert residues.load_stock_distributions(path)["RVT"]["since"] == "2026-12-31"


@pytest.mark.parametrize("extra, last, ok", [
    ("-33", "-33", False), ("-33", "-60", False),               # the last order again, all or part
    ("-33", "33", True), ("-33", "-26", True),                  # the other way, or too small to have made it
    ("-33.8445", "-60", True)])                                 # a fraction: no order of the twin's did that
def test_whole_shares_that_the_last_order_could_have_made_are_refused(path, capsys, extra, last, ok):
    before, ibkr = path.read_text(), str(rpd.Decimal(extra) - 100)
    assert run(path, "STK", ibkr, "-100", "-100", last=last) == (0 if ok else 2)
    assert ok or ("may have filled twice" in capsys.readouterr().err and path.read_text() == before)


def test_the_ruling_covers_one_payment_and_ends_on_its_last_day(path, capsys):
    before = path.read_text()
    assert run(path, "RVT", *PAID["RVT"], today=dt.date(2027, 1, 9)) == 2 and path.read_text() == before
    assert "held until 2027-01-08" in capsys.readouterr().err
    assert run(path, "RVT", *PAID["RVT"], today=dt.date(2027, 1, 8)) == 0
    path.write_text(before)                                                         # IBKR sold it, the entry deleted
    assert run(path, "RVT", *PAID["RVT"]) == 2 and path.read_text() == before
    assert "one payment was recorded" in capsys.readouterr().err
    assert run(path, "RMT", *PAID["RMT"]) == 0                                      # the other name is untouched


def test_the_figures_are_printed_for_the_private_record_and_are_in_no_file(path, _ready, capsys):
    assert run(path, "STK", *PAID["STK"]) == 0
    said = capsys.readouterr().out.splitlines()
    assert "(IBKR -133.8445, ledger -100, last order 0; -100 held x $13.2298: 33.8445 at the published $39.09, the fund's page, 2026-12-29)" \
           in said[0] and "2026-12-23 (-100.0) and on the record date, 2026-12-02 (-100.0)." in said[1] and said[2].startswith("NOTHING ASSUMED") \
        and said[3:] == [rpd.rsd.KEEP]
    assert not any(x in path.read_text() + _ready.read_text() for x in ("133.8445", "39.0900", '"-100"', PUBLISHED["source"]))


def test_a_refused_record_does_not_use_up_the_payment(path, _ready):
    before = _ready.read_text()
    assert run(path, "RVT", "20", "0", "100") == 2 and _ready.read_text() == before
    assert run(path, "RVT", *PAID["RVT"]) == 0


def test_it_refuses_a_name_not_prepared_a_second_record_and_a_figure_that_is_none(path, capsys):
    assert run(path, "XYZ", "8.2991", "0", "100") == 2 and "nothing is prepared for XYZ" in capsys.readouterr().err
    assert run(path, "RVT", *PAID["RVT"]) == 0 and run(path, "RVT", *PAID["RVT"]) == 2
    assert run(path, "RMT", "14.6296", "0", "FILL IN", text=pasted("RMT", "14.6296", "0", "100")) == 2 and "not a number" in capsys.readouterr().err


def test_a_prepared_entry_that_lacks_a_term_or_carries_a_count_is_refused(tmp_path):
    ready = rpd.load()
    assert set(ready) == {"RVT", "RMT", "STK"}
    for bad in ({"held": "100"}, {"amount": None}, {"price": "-1"}, {"price": ""}, {"price": "51.32 to 39.09"}, {"price": "1 to 2 to 3"}):
        p = tmp_path / "prepared.json"
        p.write_text(json.dumps({"_note": "", "STK": {**ready["STK"], **bad}}))
        with pytest.raises(rpd.rsd.RecordRefused, match="prepared entry STK"):
            rpd.load(p)


# -- the figures come from the pasted outputs (operations review, 2026-12-24) -----------------------------------------

SOLD = ["2026-12-10 sent 0 executed 0 in 0 order(s), IBKR held 100.0", "2026-12-14 sent -100 executed -100.0 in 1 order(s), IBKR held 0.0"]


@pytest.mark.parametrize("text, why", [
    (pasted("RVT", "0", "0", "100"), "nothing arrived in RVT"),                                    # it never arrived
    (pasted("RVT", "0.0", "0", "100", probe=False), "nothing arrived in RVT"),
    (pasted("RVT", "8.2991", "0", "90"), "not the count that the payment goes by"),              # --held mistyped
    (pasted("RMT", "14.6296", "0", "100"), "the script's lines for RVT once"),                     # another name's
    (pasted("RVT", "8.2991", "0", "100").split("RVT ledger")[0], "the script's lines for RVT once"),
    (pasted("RVT", "8.2991", "0", "100") + "PROBE OFF THE LEDGER RVT: IBKR 9.2991, the ledger +0, difference +9.2991\n", "one IBKR figure"),
    (pasted("RVT", "8.2991", "0", "100").replace("PROBE gateway logged in; base CAD", "PROBE FAIL: UnexpectedReply: position RVT = 8.29 is "
                                                 "not a whole number of shares"), "one IBKR figure"),
    (pasted("RVT", "8.2991", "0", "100").replace("the ledger +0, difference +8.2991", "the ledger +3, difference +5.2991"), "another ledger count"),
    (pasted("RVT", "8.2991", "0", "100", rows=[*SOLD[:1], SOLD[1].replace("-100.0 in", "-130.0 in")]), "may have filled twice"),
    (pasted("RVT", "8.2991", "0", "100", rows=[*SOLD, "2026-12-29 sent 6 NO ROWS SAVED"]), "cannot be read"),
    (pasted("RVT", "8.2991", "0", "100").replace("IBKR 8.2991", "IBKR 8.2991, recorded +8.0000"), "already has a record")])
def test_what_the_outputs_do_not_show_is_refused(path, capsys, text, why):
    before = path.read_text()
    assert run(path, "RVT", "", "0", "100", text=text) == 2 and why in capsys.readouterr().err and path.read_text() == before


def test_whole_shares_in_quarantine_are_read_from_the_evenings_line(path):
    """The probe passes over a quarantined name, so it has no line for it."""
    rows = [*SOLD, "2026-12-22 sent 0 executed 0 in 0 order(s), IBKR held 0.0", "2026-12-23 sent 0 executed 0 in 0 order(s), IBKR held 8.0"]
    text, ok = pasted("RVT", "8", "0", "100", probe=False, rows=rows), "PROBE gateway logged in; base CAD\n"
    for no in ("", "PROBE gateway LOGGED OUT or unreachable: no answer\n", "PROBE gateway BUSY (not read): x\n", "PROBE gateway UNRESPONSIVE: x\n",
               ok + "PROBE OF 2026-12-30 14:40 New York\nPROBE gateway LOGGED OUT or unreachable: no answer\n"):
        assert run(path, "RVT", "", "0", "100", text=text.replace(ok, no)) == 2 and got(path) == {}         # it says nothing about today
    assert run(path, "RVT", "", "0", "100", text=text) == 0 and got(path) == {"RVT": "8"}


BEHIND = "PROBE CANNOT COMPARE with the ledger: the session(s) of 2026-12-29 sent orders and the verify has not booked them\n"


def test_after_an_evening_not_booked_the_ledgers_count_is_worked_out(path):
    """The probe then gives IBKR's figure alone, and the ledger is a day behind: 100, and 45 sold that evening."""
    rows = ["2026-12-10 sent 0 executed 0 in 0 order(s), IBKR held 100.0", "2026-12-29 sent -45 executed -45.0 in 1 order(s), IBKR held 63.2991"]
    text = pasted("RVT", "8", "100", "100", probe=False, rows=rows) + "PROBE OFF THE LEDGER RVT: IBKR 63.2991\n" + BEHIND
    assert run(path, "RVT", "", "100", "100", text=text, price="15.11", source="the fund") == 0 and got(path) == {"RVT": "8.2991"}


@pytest.mark.parametrize("order, code", [("0", 0), ("-1", 2)])
def test_an_execution_that_the_verify_held_back_is_not_taken_for_payment(path, capsys, order, code):
    """The shares came on an evening with an order in the name: it is booked without the order, which is in quarantine with the
    name. The size alone lets the sum through (rehearsal of 2026-12-24)."""
    now = rpd.Decimal("-133.8445") + int(order)
    rows = ["2026-12-22 sent 0 executed 0 in 0 order(s), IBKR held -100.0",
            f"2026-12-28 sent {order} executed {order}.0 in 1 order(s), IBKR held {now}"]
    text = pasted("STK", str(now), "-100", "-100", probe=False, rows=rows) + \
        f"PROBE HELD BACK UNEXPLAINED STK: IBKR shows {now}, a fraction, and the quarantine already holds the name\n"
    assert run(path, "STK", "", "-100", "-100", text=text) == code
    assert not code or "the ledger may lack an execution" in capsys.readouterr().err


def test_a_gap_in_the_saved_evenings_is_no_ground_to_guess(path, capsys):
    rows = ["2026-12-22 sent 0 executed 0 in 0 order(s), IBKR held -100.0", "2026-12-24 sent -7 NO ROWS SAVED",
            "2026-12-28 sent 0 executed 0 in 0 order(s), IBKR held -133.8445"]
    assert run(path, "STK", "", "-100", "-100", text=pasted("STK", "-133.8445", "-100", "-100", rows=rows)) == 2
    assert "moved by 0.0000 with no trade behind it" in capsys.readouterr().err


def test_what_is_assumed_and_not_excluded_is_printed_with_its_size_and_the_published_price_excludes_it(path, capsys):
    """25.779 paid and 10 of the last order filled again, reported after the evening's read, passed every check until the price
    had to be the published one (operations review, 2026-12-24)."""
    assert run(path, "STK", "-135.7790", "-100", "-100", last="-10", price="51.32") == 2
    assert "it has to agree to the share" in capsys.readouterr().err
    assert run(path, "STK", "-125.7790", "-100", "-100", last="-10", price="51.32") == 0
    assert "NOTHING ASSUMED about a late second fill: with the published price" in capsys.readouterr().out


@pytest.mark.parametrize("order, now, size", [("7", "15.2991", "17 shares"), ("0", "8.2991", "10 shares")])
def test_two_orders_since_the_last_count_without_the_shares_both_count(path, capsys, order, now, size):
    """The shares were there on an evening already: what could have filled again goes back to the evening before it."""
    rows = ["2026-12-10 sent 0 executed 0 in 0 order(s), IBKR held 100.0", "2026-12-24 sent -100 executed -100.0 in 1 order(s), IBKR held 0.0",
            "2026-12-28 sent -10 executed -10.0 in 1 order(s), IBKR held -10.0",
            f"2026-12-29 sent {order} executed {order}.0 in {int(order != '0')} order(s), IBKR held {rpd.Decimal(now) - 10}"]
    text = pasted("RVT", str(rpd.Decimal(now) - 10), str(int(order) - 10), "100", booked="2026-12-29", rows=rows)
    assert run(path, "RVT", "", "", "100", text=text) == 2 and f"{size} of orders in it could have filled again" in capsys.readouterr().err


# -- today's outputs, and whole lines (operations review, 2026-12-24) ------------------------------------------------

@pytest.mark.parametrize("change, why", [
    (lambda t: t.replace("2026-12-30 14:31", "2026-12-29 14:31"), "probe's output has to be of today, 2026-12-30, and its line 'PROBE OF ...' says 2026-12-29"),
    (lambda t: t.replace("2026-12-30 14:32", "2026-12-29 14:32"), "script's output has to be of today"),
    (lambda t: t.replace("PROBE OF 2026-12-30 14:31 New York\n", ""), "without its line 'PROBE OF"),
    (lambda t: t.replace("SCRIPT OF 2026-12-30 14:32 New York\n", ""), "'SCRIPT OF ...' says nothing"),
    (lambda t: t.replace("PROBE OF 2026-12-30 14:31 New York\n", "") + "PROBE OF 2026-12-30 14:31 New York\n", "without its line 'PROBE OF"),
    (lambda t: t + "PROBE gateway logged in; base CAD\n", "without its line 'PROBE OF"),                 # a second run, not dated
    (lambda t: t + "PROBE FAIL: UnexpectedReply: position XYZ = 0.5 is not a whole number\n", "without its line 'PROBE OF"),
    (lambda t: "PROBE OF 2026-12-29 09:00 New York\nPROBE gateway logged in; base CAD\n" + t, "says 2026-12-29, 2026-12-30")])
def test_an_output_that_is_not_of_today_is_refused(path, capsys, change, why):
    text, before = pasted("RVT", *PAID["RVT"]), path.read_text()
    assert run(path, "RVT", "", "", "100", text=change(text)) == 2 and why in capsys.readouterr().err and path.read_text() == before
    assert run(path, "RVT", "", "", "100", text="PROBE OF 2026-12-30 09:00 New York\nPROBE gateway logged in; base CAD\n" + text) == 0


@pytest.mark.parametrize("line", [
    "OFF THE LEDGER STK: IBKR -133", "OFF THE LEDGER STK: IBKR -133.8445", "OFF THE LEDGER STK: IBKR -133.8445, the ledger",
    "OFF THE LEDGER STK: IBKR -133.8445, the ledger -100", "OFF THE LEDGER STK: IBKR -133.8445, the ledger -100, difference -33.",
    "OFF THE LEDGER STK: IBKR -133.8445, the ledger -100, difference -33.84", "OFF THE LEDGER STK: IBKR -133.84, the ledger -100, difference -33.8445",
    "HELD BACK UNEXPLAINED STK: IBKR shows -133", "HELD BACK UNEXPLAINED STK: IBKR shows -133.8445, the ledger -100, and nothing",
    "OFF THE LEDGER STK: IBKR -133.8445 and -1.0, the ledger -100, difference -34.8445"])
def test_a_line_cut_in_the_paste_is_refused(path, capsys, line):
    before = path.read_text()
    for end in ("\n", ""):
        text = pasted("STK", "-133.8445", "-100", "-100", probe=False) + "PROBE " + line + end
        assert run(path, "STK", "", "", "-100", text=text) == 2 and path.read_text() == before
        assert "is cut or changed" in capsys.readouterr().err


@pytest.mark.parametrize("figure, code", [("-133.8445", 0), ("-133", 2)])
def test_a_line_may_end_at_the_figure_only_beside_cannot_compare_and_only_for_a_fraction(path, figure, code):
    """With no current ledger the probe lists the fractions alone, without the ledger's count (`residues.off_the_ledger`)."""
    text = pasted("STK", "-133.8445", "-100", "-100", probe=False) + f"PROBE OFF THE LEDGER STK: IBKR {figure}\n"
    assert run(path, "STK", "", "", "-100", text=text) == 2 and run(path, "STK", "", "", "-100", text=text + BEHIND) == code


@pytest.mark.parametrize("line", [
    "HELD BACK UNEXPLAINED STK: IBKR shows -133.8445, the ledger -100, and nothing in residues.json records the -33.8445; no order goes in it",
    "HELD BACK UNEXPLAINED STK: IBKR shows -133.8445, the ledger -100 (it held -120 on 2026-11-10), and nothing in residues.json records the -33.8445; no",
    "HELD BACK ANNOUNCED STK: IBKR shows -133.8445, the ledger -100, and nothing in residues.json records the -33.8445, the payment announced: $1 a share",
    "OFF THE LEDGER STK: IBKR -133.8445, the ledger -100, difference -33.8445; in quarantine since 2026-11-20"])
def test_every_whole_form_of_the_probes_line_is_read(path, line):
    assert run(path, "STK", "", "", "-100", text=pasted("STK", "-133.8445", "-100", "-100", probe=False) + "PROBE " + line + "\n") == 0
