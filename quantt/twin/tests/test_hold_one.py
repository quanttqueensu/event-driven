"""One name at a fraction of a share nobody has recorded is held back, and the rest trades and books
(quantt/twin/hold_one.py), on fakes: these tests are about the twin's code, never about the market.

The account is 2026-12-23's in the two names that matter (E-2026-12-23-08, -10, -12): the events book
holds 6 TY, which IBKR lists at 7.3443; C4 is short 192 STK and events holds 3, so the account is short
189. The other names, and the session (2026-11-27), are the fixtures'. With the switch ignored (the
behaviour before this module) every test marked by `hold` in its name fails."""
from __future__ import annotations

import dataclasses
import datetime as dt
import io
import json
import types
from decimal import Decimal

import pytest

from quantt.broker.ibkr import UnexpectedReply
from quantt.twin import announced, config, flex, guard, hold_one, quarantine, residues, run, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_residues import extra, row, write_extra
from quantt.twin.tests.test_send import A, S, armed, world_and_books

DAY, MON = "2026-11-27", dt.date(2026, 11, 30)
FILLS = {"PDI": 20.01, "NAD": 11.99, "IWM": 229.9, "MHD": 11.02, "TY": 30.0, "STK": 39.0}
CLOSES = {"PDI": 19.9, "NAD": 12.1, "IWM": 229.0, "MHD": 11.0, "TY": 30.34, "STK": 39.09}
LEDGER = {"cef": {"PDI": 80}, "c4": {"STK": -192}, "events/cef_exdate_after": {"TY": 6, "STK": 3}}
WHOLE_DAY = {("PDI", "BUY", 20), ("NAD", "SELL", 50), ("MHD", "BUY", 30), ("TY", "SELL", 2), ("IWM", "SELL", 15)}


def plans(st, day=S, asof=A, *, cef=100, c4_stk=-192, mhd=30, ty=4, stk=3, held=None):
    """Every book's plan for `day`. `held`: the core and C4 holdings their plans start from."""
    held = held or {"PDI": 80, "STK": -192}
    F.write_core_plan(st["cef"], "cef", day, asof, {"PDI": cef, "NAD": -50}, {k: held.get(k, 0) for k in ("PDI", "NAD")},
                      CLOSES)
    F.write_core_plan(st["c4"], "c4", day, asof, {"MHD": mhd, "STK": c4_stk}, {k: held.get(k, 0) for k in ("MHD", "STK")},
                      CLOSES)
    F.write_events_plan(st["events"], day, asof, {"cef_exdate_after": {"TY": ty, "STK": stk, "IWM": -10},
                                                  "pead_small_long": {"IWM": -5}}, {}, CLOSES)


def account(tmp_path, *, on=True, **shown):
    """The account of the module docstring, armed. `shown`: what IBKR lists where it is not the ledger."""
    st, w, mk, d, out = world_and_books(tmp_path)
    plans(st)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    led["sleeves"] = {k: {"shares": dict(v), "cash": 0.0, "stale_sessions": 0} for k, v in LEDGER.items()}
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    w.positions = {"PDI": 80, "STK": -189, "TY": 6, **shown}
    mk.prints.update(TY=30.0, STK=39.0)
    mk.daily.update(CLOSES)
    d.cfg = dataclasses.replace(d.cfg, hold_one_name=on)
    armed(st)
    return st, w, mk, d, out


def went(w, n=0):
    return {(s, o.action, o.totalQuantity) for _, s, o in w.placed[n:]}


def sent(st, day=DAY):
    """The day's set, once one has started; before that, the newest run's own record."""
    where = st["twin"] / day
    return run.started_send_record(where) if (where / "STARTED").exists() else run.latest_send_record(where)


def booked(st, day=DAY):
    return json.loads((st["twin"] / day / "verify.json").read_text())


def shares(st):
    return {k: v["shares"] for k, v in json.loads((st["twin"] / "ledger.json").read_text())["sleeves"].items()}


def close(w, mk, d, day=S, *, change=None, fills=FILLS):
    """The orders fill at the close, IBKR then lists `change`, and the clock is at the verify."""
    hh = 12 if day == S else 15
    w.fill_all_at(fills, F.et(day.year, day.month, day.day, hh, 59, 50))
    w.positions.update(change or {})
    mk.now = F.et(day.year, day.month, day.day, 17, 45, 5)
    d.out = io.StringIO()


def status(st):
    return json.loads((st["twin"] / "status.json").read_text())


# -- the send ----------------------------------------------------------------------------------------------

def test_the_account_whole_trades_every_name_on_or_off(tmp_path):
    for on in (True, False):
        (tmp_path / str(on)).mkdir()
        st, w, mk, d, out = account(tmp_path / str(on), on=on)
        assert run.send(d) == 0, out.getvalue()
        assert went(w) == WHOLE_DAY
        assert (hold_one.SECTION in sent(st)) is on


def test_hold_replay_of_2026_12_23_with_tys_record_removed(tmp_path):
    """Off, the 1.3443 nobody recorded stops every book, as it did on the day. On, TY is held, the book
    that holds it trades its other names, and the record names it."""
    st, w, mk, d, out = account(tmp_path, on=False, TY=7.3443)
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert [r["gate"] for r in sent(st)["refusals"]] == ["ibkr_read"]
    d.cfg = dataclasses.replace(d.cfg, hold_one_name=True)
    assert run.send(d) == 0, out.getvalue()
    assert went(w) == WHOLE_DAY - {("TY", "SELL", 2)}                      # events' own IWM went
    r = sent(st)
    assert {n: b["status"] for n, b in r["books"].items()} == {"cef": "decided", "c4": "decided", "events": "decided"}
    h = r["hold_one_name"]["held"]["TY"]
    assert (h["ibkr"], h["ledger"], h["gap"], h["row"]["position"]) == ("7.3443", 6, "1.3443", 7.3443)
    assert h["books"] == {"events": {"charged_shares": 1.3443, "equity_error_usd": 40.79, "equity_usd": 1_000_000.0,
                                     "book_error_usd": 40.79, "of_equity": 0.000041, "names": ["TY"], "within": True,
                                     "why": h["books"]["events"]["why"]}}
    assert "HELD BACK UNEXPLAINED TY: IBKR shows 7.3443, the ledger +6" in out.getvalue()
    assert status(st)["hold_one_name"]["symbols"] == {"TY": {"since": DAY, "mark": "UNEXPLAINED", "books_held": []}}
    assert "TY" not in {o["symbol"] for o in json.loads((st["twin"] / DAY / "STARTED").read_text())["orders"]}


def test_hold_a_short_that_becomes_a_fraction_and_its_book_when_the_fraction_is_large(tmp_path):
    """STK's $13.2298 a share, if it were paid in shares at 39.09: the account's 189 short would owe
    63.9663 more. C4's equity could be out by $2,540, 2.5% of $100,000, so C4 is held at its
    holdings; the core and events trade. A fraction worth $20 holds no book."""
    st, w, mk, d, out = account(tmp_path, STK=-252.9663)
    assert run.send(d) == 0, out.getvalue()
    assert went(w) == WHOLE_DAY - {("MHD", "BUY", 30)}                     # C4's only other order
    r = sent(st)
    e = r["hold_one_name"]["held"]["STK"]["books"]
    assert e["c4"]["equity_error_usd"] == pytest.approx(192 * 13.2298, abs=0.05) and not e["c4"]["within"]
    assert e["events"]["equity_error_usd"] == pytest.approx(3 * 13.2298, abs=0.05) and e["events"]["within"]
    assert r["books"]["c4"]["status"] == "hold" and "2.540%" in r["books"]["c4"]["why"]
    assert status(st)["hold_one_name"]["symbols"]["STK"]["books_held"] == ["c4"]
    (tmp_path / "small").mkdir()
    st, w, mk, d, out = account(tmp_path / "small", STK=-189.5)
    assert run.send(d) == 0 and went(w) == WHOLE_DAY


@pytest.mark.parametrize("c4_stk, stk, legs", [(20, 3, [189, 23]), (-192, 215, [189, 23])])
def test_hold_neither_leg_of_a_change_of_side_goes(tmp_path, c4_stk, stk, legs):
    """STK from -189 to a long, once by C4's plan and once by events' (then C4's short stays, and the
    leg is events' alone): whole, two buys go; at a fraction, none, and every other order does."""
    for name, position in (("whole", -189), ("fraction", -189.5)):
        (tmp_path / name).mkdir()
        st, w, mk, d, out = account(tmp_path / name, STK=position)
        plans(st, c4_stk=c4_stk, stk=stk)
        assert run.send(d) == 0, out.getvalue()
        assert [o.totalQuantity for _, s, o in w.placed if s == "STK"] == (legs if name == "whole" else [])
        assert {x for x in went(w) if x[0] != "STK"} == WHOLE_DAY
    s = {p["slug"]: p["targets"] for p in sent(st)["slugs"]}
    assert s["c4"]["STK"] == -192 and s["events/cef_exdate_after"]["STK"] == 3


@pytest.mark.parametrize("shown, rows, gate, why", [
    ({"TY": 7.3443, "STK": -190.25}, [], "ibkr_read", "2 positions are not whole shares and nothing announced explains them (STK -190.25, TY +7.3443)"),
    ({"TY": 7.3443, "PDI": 81}, [], "ledger", "PDI: +80, +81"),            # a fraction and a mismatch: two
    ({"TY": 7.3443, "ZZZ": 5}, [], "ledger", "ZZZ: +0, +5"),
    ({"TY": 7.3443}, [("TY", 1, 10931)], "ibkr_read", "IBKR lists TY on 2 rows"),
    ({"TY": 7.3443}, [("TY", 0, 10931)], "ibkr_read", "IBKR lists TY on 2 rows"),
    ({"TY": 7.3443}, [("PDI", 1, 10931)], "ibkr_read", "two position rows for PDI"),
    ({"TY": -7.3443}, [], "ibkr_read", "on the other side from the ledger's +6"),
    ({"STK": 189.5}, [], "ibkr_read", "on the other side from the ledger's -189"),
    ({"TY": 8.1001}, [], "ibkr_read", "35% of it"),                        # GAP_MAX
    ({"TY": 5.6557}, [], "ibkr_read", "fewer shares than the ledger's +6"),
    ({"STK": -188.5}, [], "ibkr_read", "fewer shares than the ledger's -189"),
    ({"ZZZ": 1.3443}, [], "ibkr_read", "the ledger holds none of it"),
    ({"TY": float("nan")}, [], "ibkr_read", "is not finite")])
def test_what_is_not_one_plausible_name_refuses_the_account_as_before(tmp_path, shown, rows, gate, why):
    st, w, mk, d, out = account(tmp_path, **shown)
    w.extra_position_rows = rows
    assert run.send(d) == run.EXIT_REFUSED and not w.placed, out.getvalue()
    assert sent(st)["refusals"][0]["gate"] == gate
    assert why in sent(st)["refusals"][0]["detail"]


def test_a_reverse_split_of_an_odd_count_is_not_a_distribution():
    assert hold_one.GAP_MAX == Decimal("0.35")
    assert hold_one.judge(Decimal("7.5"), 15) and hold_one.judge(Decimal("-94.5"), -189)     # 1 for 2
    assert hold_one.judge(Decimal("22.5"), 15)                                               # 3 for 2
    assert hold_one.judge(Decimal("7.3443"), 6) is None and hold_one.judge(Decimal("-252.9663"), -189) is None


def test_a_name_missing_from_ibkrs_rows_refuses(tmp_path):
    st, w, mk, d, out = account(tmp_path, STK=-189.5)
    del w.positions["TY"]
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert "TY: +6, +0" in sent(st)["refusals"][0]["detail"]


# Two funds of one sponsor that pay on one day (the announcements of 2026-12-01 [S]: $1.254 and $1.58 a
# share), here on made-up holdings of 60 and 40, sold between the ex-date and the pay date. The shares
# expected at the closes of 2026-12-18, 15.11 and 10.80: sizes for a test, never figures to record.
ROYCE = {"RVT": round(60 * 1.254 / 15.11, 4), "RMT": round(40 * 1.58 / 10.80, 4)}


def announce(sym, amount, price, *, ex="2026-11-20", pay=DAY, margin=0.15, **kw):
    """An entry in the file of announced payments (ops/twin/announced_distributions.json)."""
    p = announced.ANNOUNCED_FILE
    doc = json.loads(p.read_text())
    doc["announced"].append({"symbol": sym, "amount": amount, "ex_date": ex, "pay_date": pay, "price": price,
                             "margin": margin, "pricing_date": ex, "price_date": ex,
                             "terms": "shares unless cash is elected", "source": "a test", "read": "2026-11-20", **kw})
    p.write_text(json.dumps(doc))


def royce(st, entries=True):
    past(st, "2026-11-19", RVT=50, RMT=70)
    past(st, "2026-11-20", RVT=60, RMT=40)                                 # going into the ex-date's close
    past(st, "2026-11-23", RVT=30)
    if entries:
        announce("RVT", 1.254, 15.11)
        announce("RMT", 1.58, 10.80)


@pytest.mark.parametrize("shown, held, left_out", [
    ({"RVT": ROYCE["RVT"]}, {"RVT"}, set()),
    (ROYCE, {"RVT", "RMT"}, set()),
    ({**ROYCE, "TY": 7.3443}, {"RVT", "RMT", "TY"}, {("TY", "SELL", 2)})])
def test_hold_every_announced_payment_in_names_sold_before_the_pay_date(tmp_path, shown, held, left_out):
    """One, both together, and both beside a fraction nothing explains in a name still held: every other
    order goes, and the day books, FAILING by name until a person records each."""
    assert ROYCE == {"RVT": 4.9795, "RMT": 5.8519}
    st, w, mk, d, out = account(tmp_path, **shown)
    royce(st)
    assert run.send(d) == 0 and went(w) == WHOLE_DAY - left_out, out.getvalue()
    got = sent(st)["hold_one_name"]["held"]
    assert set(got) == held and got["RVT"]["ledger"] == 0 and got["RVT"]["books"] == {}
    assert got["RVT"]["announced"]["held"] == 60 and got["RVT"]["announced"]["expected"] == "4.9795"
    assert "HELD BACK ANNOUNCED RVT: IBKR shows 4.9795, the ledger +0, " in out.getvalue()
    assert "the payment announced: $1.254 a share, payable 2026-11-27, on the +60 held at its ex-date" in out.getvalue()
    close(w, mk, d)
    assert verify.verify(d) == 1, d.out.getvalue()
    v = booked(st)
    assert v["ledger_applied"] and set(v["hold_one_name"]["held"]) == held and v["quarantine"]["held"] == []
    assert all(s in v["reason"] for s in held) and set(status(st)["hold_one_name"]["symbols"]) == held
    assert "RVT" not in v["positions_after"] and shares(st)["cef"] == {"PDI": 100, "NAD": -50}
    assert None not in v["slug_pnl"].values()


@pytest.mark.parametrize("bought", [60, 45, 5, -20, -4])
def test_hold_a_sold_name_a_sleeve_has_bought_again(tmp_path, bought):
    """The unit-trust sleeve is back in RVT when both are paid. The payment is on the 60, whatever is
    held by then, so a small holding (95% of 5), a short, or one the payment carries past zero does not stop
    every book."""
    st, w, mk, d, out = account(tmp_path, RVT=bought + ROYCE["RVT"], RMT=ROYCE["RMT"])
    royce(st)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    led["sleeves"]["events/uit_termination"] = {"shares": {"RVT": bought}, "cash": 0.0, "stale_sessions": 0}
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    mk.daily["RVT"] = 15.11
    F.write_events_plan(st["events"], S, A, {"cef_exdate_after": {"TY": 4, "STK": 3, "IWM": -10}, "uit_termination": {"RVT": 60},
                                             "pead_small_long": {"IWM": -5}}, {}, {**CLOSES, "RVT": 15.11})
    assert run.send(d) == 0 and went(w) == WHOLE_DAY, out.getvalue()       # and no order for the 60 it wants
    got = sent(st)["hold_one_name"]["held"]
    assert set(got) == {"RVT", "RMT"} and got["RVT"]["announced"]["held"] == 60 and got["RVT"]["ledger"] == bought
    e = got["RVT"]["books"]["events"]
    assert e["within"] and e["equity_error_usd"] == pytest.approx(60 * 1.254, abs=0.01)


def test_hold_both_paid_in_whole_shares_with_cash_for_the_fraction(tmp_path):
    st, w, mk, d, out = account(tmp_path, RVT=4, RMT=6)
    royce(st)
    past(st, "2026-11-20", RVT=60, RMT=45)                                 # 45 x 1.58 / 10.80 = 6.58
    assert run.send(d) == 0 and went(w) == WHOLE_DAY, out.getvalue()
    assert set(sent(st)["hold_one_name"]["held"]) == {"RVT", "RMT"}


def test_hold_the_probe_names_each_announced_payment(tmp_path):
    st, w, mk, d, out = account(tmp_path, **ROYCE)
    royce(st)
    d.out = io.StringIO()
    assert run.probe(d) == 0, d.out.getvalue()
    assert "PROBE HELD BACK ANNOUNCED RVT" in d.out.getvalue() and "PROBE HELD BACK ANNOUNCED RMT" in d.out.getvalue()
    assert set(status(st)["hold_one_name"]["symbols"]) == {"RVT", "RMT"}


def test_hold_the_day_books_with_both_paid_and_one_name_nothing_explains_in_quarantine(tmp_path):
    """The payments and a stray PDI share all come after the send: PDI is the one unexplained name."""
    st, w, mk, d, out = account(tmp_path)
    royce(st)
    assert run.send(d) == 0
    close(w, mk, d, change={**ROYCE, "PDI": 101})
    assert verify.verify(d) == 1
    v = booked(st)
    assert v["ledger_applied"] and v["quarantine"]["unexplained"] == ["PDI"], v["reason"]
    assert set(v["hold_one_name"]["held"]) == {"RVT", "RMT"}


@pytest.mark.parametrize("beside, want", [
    (None, ["RMT", "RVT"]), ("a fraction nobody explains", []), ("a quarantined name", []), ("a name a corporate action explains", []),
    ("a stopped send", []),
    ("no record of the send", []), ("a book over the bound", [])])
def test_hold_a_day_held_back_only_for_payments_says_so_to_the_daily_check(tmp_path, beside, want):
    """The real verify's own file, not a made-up one: quantt/twin/packet.py reads it."""
    from quantt.twin import packet
    st, w, mk, d, out = account(tmp_path, **ROYCE, **({"TY": 7.3443} if beside == "a fraction nobody explains" else {}))
    royce(st)
    if beside == "a book over the bound":                                  # holdings that cancel out hold both books
        led = json.loads((st["twin"] / "ledger.json").read_text())
        led["sleeves"]["cef"]["shares"]["RVT"], led["sleeves"]["c4"]["shares"]["RVT"] = 20, -20
        (st["twin"] / "ledger.json").write_text(json.dumps(led))
        mk.daily["RVT"], mk.prints["RVT"] = 15.11, 15.11
    assert run.send(d) == 0, out.getvalue()
    close(w, mk, d, change={"PDI": 101} if beside in ("a quarantined name", "a name a corporate action explains") else None)
    if beside == "a name a corporate action explains":                     # a note in the verify, not a failure
        mk.ca_events = [{"id": "r1", "type": "reorganization", "date": S, "date_field": "effective_date", "process_date": S,
                         "parties": [("PDI", "subject"), ("PDI", "allocated")]}]
    f = st["twin"] / DAY / "send.json"
    if beside == "a stopped send":
        f.write_text(json.dumps({**json.loads(f.read_text()), "stopped": "cutoff"}))
    if beside == "no record of the send":
        f.unlink()
    assert verify.verify(d) == 1
    v = booked(st)
    assert v["ledger_applied"] and not v["ok"] and {"RVT", "RMT"} <= set(v["hold_one_name"]["held"]), v["reason"]
    if beside == "a name a corporate action explains":
        assert v["quarantine"]["held"] == ["PDI"] and len(v["fails"]) == 2
    assert packet.only_payments(v) == want, v["fails"]


def test_hold_two_announced_and_one_unexplained_together_and_a_second_unexplained_stops_every_book(tmp_path):
    """The two payments and a fraction in TY that nothing explains: three names held, each named with its
    mark, the unexplained one first, and every other name of every book trades. With a fraction in STK as
    well nothing is sent, and the refusal names all four."""
    st, w, mk, d, out = account(tmp_path, **ROYCE, TY=7.3443)
    royce(st)
    assert run.send(d) == 0 and went(w) == WHOLE_DAY - {("TY", "SELL", 2)}, out.getvalue()
    lines = [ln.split("HELD BACK ")[1] for ln in out.getvalue().splitlines() if "HELD BACK " in ln]
    assert [ln.split(":")[0] for ln in lines] == ["UNEXPLAINED TY", "ANNOUNCED RMT", "ANNOUNCED RVT"]
    assert "looks at it TODAY" in lines[0] and "TODAY" not in lines[1] + lines[2]
    close(w, mk, d)
    assert verify.verify(d) == 1 and booked(st)["ledger_applied"]
    assert [f.split(":")[0] for f in booked(st)["fails"]] == ["HELD BACK UNEXPLAINED TY", "HELD BACK ANNOUNCED RMT",
                                                             "HELD BACK ANNOUNCED RVT"]
    assert {s: e["mark"] for s, e in status(st)["hold_one_name"]["symbols"].items()} == {
        "TY": "UNEXPLAINED", "RMT": "ANNOUNCED", "RVT": "ANNOUNCED"}
    (tmp_path / "two").mkdir()
    st, w, mk, d, out = account(tmp_path / "two", **ROYCE, TY=7.3443, STK=-190.5)
    announced_before = announced.ANNOUNCED_FILE.read_text()
    royce(st, entries=False)
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert announced.ANNOUNCED_FILE.read_text() == announced_before
    why = sent(st)["refusals"][0]["detail"]
    assert "2 positions are not whole shares and nothing announced explains them (STK -190.5, TY +7.3443)" in why
    for name in ("RMT +5.8519 ANNOUNCED", "RVT +4.9795 ANNOUNCED", "STK -190.5 UNEXPLAINED", "TY +7.3443 UNEXPLAINED"):
        assert name in why


@pytest.mark.parametrize("by, left", [
    ({"cef": 30, "c4": -30}, {("TY", "SELL", 2), ("IWM", "SELL", 15)}),                          # the account's net is zero
    ({"c4": 100, "events/a": 30, "events/b": -30}, {("PDI", "BUY", 20), ("NAD", "SELL", 50)})])  # one book's own net is
def test_hold_an_announced_payment_in_a_name_whose_holdings_cancel_out(tmp_path, by, left):
    """No share of the gap can be worked out from holdings that cancel, so every book with the name is held
    and named, and the others trade."""
    net = sum(by.values())
    st, w, mk, d, out = account(tmp_path, RVT=net + ROYCE["RVT"])
    royce(st)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    for slug, n in by.items():
        led["sleeves"].setdefault(slug, {"shares": {}, "cash": 0.0, "stale_sessions": 0})["shares"]["RVT"] = n
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    mk.daily["RVT"] = 15.11
    assert run.send(d) == 0 and went(w) == left, out.getvalue()
    with_it = {slug.split("/")[0] for slug in by}
    e = sent(st)["hold_one_name"]["held"]["RVT"]["books"]
    assert set(e) == with_it and not any(x["within"] for x in e.values())
    for b in with_it:
        assert sent(st)["books"][b]["status"] == "hold" and "the holdings of RVT cancel out" in sent(st)["books"][b]["why"]
        assert f"{b} is held too" in out.getvalue()


@pytest.mark.parametrize("shown, code, why", [
    (-252.9663, 0, None),                                       # a fraction under 35%: the one unexplained name
    (-252, 11, "STK: -189, -252"),                              # whole shares: a mismatch like any other
    (-256.5, 11, "the difference is 36%")])                     # a fraction of 35% or more
def test_hold_a_payment_on_a_short_that_is_not_listed(tmp_path, shown, code, why):
    """A notice with no pricing date has no entry. What IBKR then shows on the short decides."""
    st, w, mk, d, out = account(tmp_path, STK=shown, **ROYCE)
    royce(st)
    assert run.send(d) == code, out.getvalue()
    if code:
        said = sent(st)["refusals"][0]["detail"]
        assert not w.placed and (why in said or "36% of it" in said), said
    else:
        assert went(w) == {("PDI", "BUY", 20), ("NAD", "SELL", 50), ("TY", "SELL", 2), ("IWM", "SELL", 15)}
        got = sent(st)["hold_one_name"]["held"]
        assert "announced" not in got["STK"] and not got["STK"]["books"]["c4"]["within"]


def morning_after(st, mk, d, w, day, asof, cef, c4_stk):
    """The session after `asof`, on the ledger its verify left, with the core buying 10 PDI."""
    if w.open:
        close(w, mk, d, asof)
    assert verify.verify(d) == 1, d.out.getvalue()                         # the hold fails every verify
    w.executions = []
    held = {k: sum(s.get(k, 0) for b, s in shares(st).items() if b == ("cef" if k in ("PDI", "NAD") else "c4"))
            for k in ("PDI", "NAD", "MHD", "STK")}
    plans(st, day, asof, cef=cef, c4_stk=c4_stk, held=held)
    mk.now, d.out = F.et(day.year, day.month, day.day, 15, 30, 5), io.StringIO()
    return len(w.placed)


@pytest.mark.parametrize("price", [39.09, 51.32])
@pytest.mark.parametrize("again", [-15, 0, 15, 30, 40, 47, 48, 60, 63])
def test_a_second_fill_under_an_unlisted_payment_holds_the_book_every_morning(tmp_path, again, price):
    """C4's last order in STK is filled a second time just as a payment no entry lists is added to its short. A
    second BUY that nearly cancels the payment leaves a share or two to see. Judged on what shows, C4 traded;
    counting its last order, it does not. Nor on the mornings after, when the newest session has no order in
    STK because the name was held. The board fails on each."""
    from ops.tests import test_health_board as B
    paid, c4 = 189 * 13.2298 / price, -192 + again
    st, w, mk, d, out = account(tmp_path)
    past(st, "2026-11-20", STK=-189)
    mk.daily["STK"] = price
    plans(st, c4_stk=c4)
    assert run.send(d) == 0, out.getvalue()
    close(w, mk, d)
    assert verify.verify(d) == 0, d.out.getvalue()
    w.executions = []
    w.positions["STK"] = round(w.positions["STK"] + again - paid, 4)
    n, shows = monday(st, mk, d, w, c4_stk=c4), paid - again
    for day, asof, cef in ((MON, S, 110), (dt.date(2026, 12, 1), MON, 120), (dt.date(2026, 12, 2), dt.date(2026, 12, 1), 130)):
        if day != MON:
            n = morning_after(st, mk, d, w, day, asof, cef, c4 - 7)
        rc = run.send(d)
        if shows < 0 or shows >= 0.35 * abs(c4 + 3):       # fewer shares short, or 35% and more: every book is refused
            assert rc == run.EXIT_REFUSED and len(w.placed) == n
            return
        assert rc == 0 and went(w, n) == {("PDI", "BUY", 10)}, d.out.getvalue()
        got = sent(st, day.isoformat())
        e = got["hold_one_name"]["held"]["STK"]
        assert e["last_order"] == {"session": DAY, "order": abs(again), "books": {"c4": abs(again)} if again else {}}
        assert e["books"]["c4"]["charged_shares"] >= paid - 0.001 and not e["books"]["c4"]["within"]
        assert got["books"]["c4"]["status"] == "hold"
        assert ("counted as filled twice" in got["books"]["c4"]["why"]) == bool(again)
        line = B.board(B.t(B.D1, 9), status=json.dumps({**json.loads(B._q_status({})), **run.status.read(st["twin"])}))["twin"]["held_name"]
        assert line["verdict"] == "FAIL" and "STK UNEXPLAINED, look at it TODAY" in line["text"] and "books held: c4" in line["text"]


def test_a_small_last_order_or_none_leaves_the_book_trading(tmp_path):
    """TY as on 2026-12-23, when no order had gone in it the session before: 1.3443 shares, about $41, on a
    book of $100,000. A last order of two shares adds two; one of 10 holds the book."""
    def ty(order, eq=100_000.0):
        last = {"session": DAY, "order": order, "books": {"events": order} if order else {}}
        return _errors({"TY": (6, "1.3443")}, {"events/a": {"TY": 6}}, {"TY": 30.34}, eq, last)["TY"]["events"]
    assert ty(0) == {**ty(0), "equity_error_usd": 40.79, "within": True} and "twice" not in ty(0)["why"]
    assert ty(2) == {**ty(2), "equity_error_usd": 101.47, "within": True}
    assert ty(10) == {**ty(10), "equity_error_usd": 344.19, "within": False} and ty(10, 200_000.0)["within"]
    for i, order in enumerate((0, 2)):
        (tmp_path / str(i)).mkdir()
        st, w, mk, d, out = account(tmp_path / str(i))
        past(st, "2026-11-20", TY=17)
        plans(st, ty=6 - order)
        assert run.send(d) == 0 and (("TY", "SELL", 2) in went(w)) == bool(order)
        close(w, mk, d)
        assert verify.verify(d) == 0, d.out.getvalue()
        w.executions = []
        w.positions["TY"] = round(6 - order + 1.3443, 4)
        n = monday(st, mk, d, w, ty=3)
        assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}, d.out.getvalue()
        got = sent(st, MON.isoformat())
        assert got["books"]["events"]["status"] == "decided"
        assert got["hold_one_name"]["held"]["TY"]["last_order"]["order"] == order


def test_a_name_sold_out_charges_each_book_that_traded_it_for_its_own_order(tmp_path):
    """C4 covers its 192 short and an events sleeve sells its 3: one order of 189, two books, opposite ways, and
    no slug holds STK after it. A payment on the old short then shows. Once a verify has compared the name
    again with no order in it, no book is charged."""
    st, w, mk, d, out = account(tmp_path)
    past(st, "2026-11-20", STK=-189)
    plans(st, c4_stk=0, stk=0)
    assert run.send(d) == 0 and ("STK", "BUY", 189) in went(w), out.getvalue()
    close(w, mk, d)
    assert verify.verify(d) == 0 and not any(s.get("STK") for s in shares(st).values()), d.out.getvalue()
    w.executions = []
    w.positions["STK"] = -40.5
    n = monday(st, mk, d, w, c4_stk=0, stk=0)
    unpriced = {s: c for s, c in CLOSES.items() if s != "STK"}             # no plan has a price for it any more
    F.write_core_plan(st["cef"], "cef", MON, S, {"PDI": 110, "NAD": -50}, {"PDI": 100, "NAD": -50}, unpriced)
    F.write_core_plan(st["c4"], "c4", MON, S, {"MHD": 40}, {"MHD": 30}, unpriced)
    F.write_events_plan(st["events"], MON, S, {"cef_exdate_after": {"TY": 4, "IWM": -10}, "pead_small_long": {"IWM": -5}}, {}, unpriced)
    assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}, d.out.getvalue()
    got = sent(st, MON.isoformat())
    e = got["hold_one_name"]["held"]["STK"]
    assert e["close"] == 39.09                                             # so the send asked for it
    assert e["ledger"] == 0 and e["last_order"] == {"session": DAY, "order": 189, "books": {"c4": 192, "events": 3}}
    assert {b: x["charged_shares"] for b, x in e["books"].items()} == {"c4": 232.5, "events": 43.5}
    assert got["books"]["c4"]["status"] == "hold" and got["books"]["events"]["status"] == "decided"      # its equity is larger
    # The same payment a session later. Friday's figure agreed, and Monday's set has no order in STK.
    for when in ("before Monday's verify", "after it"):
        (tmp_path / when).mkdir()
        st, w, mk, d, out = account(tmp_path / when)
        past(st, "2026-11-20", STK=-189)
        plans(st, c4_stk=0, stk=0)
        assert run.send(d) == 0
        close(w, mk, d)
        assert verify.verify(d) == 0, d.out.getvalue()
        w.executions = []
        monday(st, mk, d, w, c4_stk=0, stk=0)
        F.write_core_plan(st["c4"], "c4", MON, S, {"MHD": 40}, {"MHD": 30}, CLOSES)
        assert run.send(d) == 0, d.out.getvalue()
        close(w, mk, d, MON, change={"STK": -40.5} if when.startswith("before") else {})
        mk.prints["STK"] = 39.0
        assert verify.verify(d) == (1 if when.startswith("before") else 0), d.out.getvalue()
        if when.startswith("before"):              # the verify goes back to Friday, whose order it was, and finds a price
            e = booked(st, MON.isoformat())["hold_one_name"]["held"]["STK"]
            assert e["last_order"]["session"] == DAY and not e["books"]["c4"]["within"] and e["close"] == 39.0
            continue
        w.executions, w.positions["STK"] = [], -40.5
        tue = dt.date(2026, 12, 1)
        plans(st, tue, MON, cef=120, c4_stk=0, stk=0, held={"PDI": 110, "NAD": -50, "MHD": 40, "STK": 0}, mhd=44)
        mk.now, d.out = F.et(2026, 12, 1, 15, 30, 5), io.StringIO()
        n = len(w.placed)
        assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10), ("MHD", "BUY", 4)}, d.out.getvalue()
        assert sent(st, "2026-12-01")["hold_one_name"]["held"]["STK"]["books"] == {}


def test_the_verify_counts_its_own_sessions_order_that_came_back_with_no_execution(tmp_path):
    """C4 orders 60 STK, IBKR returns no execution for it, and the position shows a payment less nearly 60."""
    st, w, mk, d, out = account(tmp_path)
    past(st, "2026-11-20", STK=-189)
    plans(st, c4_stk=-132)
    assert run.send(d) == 0 and ("STK", "BUY", 60) in went(w), out.getvalue()
    close(w, mk, d)
    w.executions = [e for e in w.executions if e.contract.symbol != "STK"]
    w.positions["STK"] = round(-189 + 60 - 63.966, 4)
    assert verify.verify(d) == 1, d.out.getvalue()
    e = booked(st)["hold_one_name"]["held"]["STK"]
    assert e["last_order"] == {"session": None, "order": 60, "books": {"c4": 60}} and not e["books"]["c4"]["within"]


def test_last_orders_goes_back_to_the_newest_session_that_compared_the_name(tmp_path):
    def day(name, orders, bookings=(), **v):
        (tmp_path / name).mkdir(exist_ok=True)
        (tmp_path / name / "STARTED").write_text(json.dumps({"orders": [{"symbol": "X", "side": "buy", "qty": q} for q in orders]}))
        (tmp_path / name / "verify.json").write_text(json.dumps({"ledger_applied": True, "bookings": [
            {"slug": s, "symbol": "X", "shares": q} for s, q in bookings], **v}))
    ask = lambda F_=MON, **kw: hold_one.last_orders(tmp_path, F_, ["X"], **kw)["X"]
    zero = {"session": None, "order": 0, "books": {}}
    assert ask() == zero                                                                     # the twin has never sent
    day("2026-11-23", [60, 9], [("c4", 60), ("events/a", 4), ("events/b", 5), ("legacy", 3)])
    want = {"session": "2026-11-23", "order": 69, "books": {"c4": 60, "events": 9}}
    assert ask() == want and ask(dt.date(2026, 11, 23)) == zero                              # never F itself
    for name, held in (("2026-11-24", {"hold_one_name": {"held": {"X": {}}}}), ("2026-11-25", {"quarantine": {"held": ["X"]}})):
        day(name, [], **held)
        assert ask() == want
    assert ask(today={"X": {"order": 7, "books": {"cef": 7}}}) == {**want, "order": 76, "books": {**want["books"], "cef": 7}}
    day("2026-11-27", [])                                                                    # compared, and no order in it
    assert ask() == {"session": "2026-11-27", "order": 0, "books": {}}
    day("2026-11-27", [], ledger_applied=False)                                              # not booked: compared nothing
    assert ask() == want
    # One that cannot be read: no figure, and who traded it last is still looked for.
    for text in ("{cut", "[]", json.dumps({"ledger_applied": True}), json.dumps({"ledger_applied": True, "bookings": [1]})):
        (tmp_path / "2026-11-27" / "verify.json").write_text(text)
        got = ask()
        assert (got["order"], got["session"], got["books"]) == (None, None, want["books"]) and got["unread"].startswith("2026-11-27")
    # STARTED gone, and its verify says that it sent: the orders are not known, who traded the name still is.
    day("2026-11-27", [5], [("cef", 5)], started=True)
    (tmp_path / "2026-11-27" / "STARTED").unlink()
    assert ask() == {"session": None, "order": None, "books": {"cef": 5}, "unread": "2026-11-27: no STARTED, and its verify says it sent"}
    for text, sent_ in ((json.dumps({"ledger_applied": True, "bookings": [{"slug": "cef", "symbol": "Y", "shares": 5}]}), True),
                        (json.dumps({"ledger_applied": False, "started": True}), True), ("{cut", True),
                        (json.dumps({"ledger_applied": False, "started": False}), False), (None, False)):    # nothing sent
        p = tmp_path / "2026-11-27" / "verify.json"
        p.unlink() if text is None else p.write_text(text)
        assert (ask()["order"] is None and ask()["unread"].startswith("2026-11-27")) if sent_ else ask() == want, text
    # Days that sent nothing are no sessions: any number of them, and the last one that sent is still found.
    for n in range(1, hold_one.PAST_SESSIONS + 5):
        p = tmp_path / (MON + dt.timedelta(days=n)).isoformat()
        p.mkdir()
        (p / "verify.json").write_text(json.dumps({"ledger_applied": False, "started": False}))
    assert ask(MON + dt.timedelta(days=n + 1)) == want
    day("2026-11-27", [])
    # None of them compared it.
    for name in ("2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27"):
        day(name, [], hold_one_name={"held": {"X": {}}})
    assert ask() == {"session": None, "order": None, "books": {}}


def test_a_last_order_nobody_can_read_holds_every_book_with_the_name_or_that_traded_it_last(tmp_path):
    got = _errors({"X": (100, "0.5")}, {"c4": {"X": 100}}, {"X": 1.0}, last={"session": None, "order": None, "books": {"cef": 5}})["X"]
    assert set(got) == {"c4", "cef"} and not any(e["within"] for e in got.values())
    assert "the last order in X cannot be read" in got["cef"]["why"] and got["c4"]["charged_shares"] is None
    st, w, mk, d, out = account(tmp_path)
    past(st, "2026-11-20", TY=17)
    assert run.send(d) == 0
    close(w, mk, d)
    assert verify.verify(d) == 0, d.out.getvalue()
    w.executions = []
    w.positions["TY"] = 5.3443
    n = monday(st, mk, d, w)
    assert run.send(d) == 0 and sent(st, MON.isoformat())["books"]["events"]["status"] == "decided"
    n = morning_after(st, mk, d, w, dt.date(2026, 12, 1), MON, 120, -192)
    (st["twin"] / DAY / "STARTED").write_text("{cut")                      # Friday's, which ordered TY; Monday held it
    assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}, d.out.getvalue()
    got = sent(st, "2026-12-01")
    assert got["books"]["events"]["status"] == "hold" and "the last order in TY cannot be read" in got["books"]["events"]["why"]


@pytest.mark.parametrize("sent_", [True, False])
def test_a_past_day_whose_started_file_is_gone_holds_the_book_and_a_day_that_sent_nothing_does_not(tmp_path, sent_):
    """C4 bought 60 STK on Friday, the buy filled twice, and what shows is under a share. With STARTED gone the last
    order read zero and C4 traded, with 60 shares in its account that its ledger did not have. A Friday whose send
    refused has no STARTED either, and its verify says that nothing was sent: that holds nobody."""
    st, w, mk, d, out = account(tmp_path)
    day = st["twin"] / DAY
    if sent_:
        plans(st, c4_stk=-132)
        assert run.send(d) == 0 and ("STK", "BUY", 60) in went(w), out.getvalue()
        close(w, mk, d)
        assert verify.verify(d) == 0, d.out.getvalue()
        (day / "STARTED").unlink()
    else:
        w.positions["PDI"] = 81
        assert run.send(d) == run.EXIT_REFUSED and not w.placed
        w.positions["PDI"], mk.now = 80, F.et(2026, 11, 27, 17, 45, 5)
        assert verify.verify(d) == 1 and booked(st)["started"] is False and not (day / "STARTED").exists()
    w.executions = []
    w.positions["STK"] = round(w.positions["STK"] - 0.9663, 4)
    held = {k: sum(s.get(k, 0) for b, s in shares(st).items() if b == ("cef" if k in ("PDI", "NAD") else "c4"))
            for k in ("PDI", "NAD", "MHD", "STK")}
    plans(st, MON, S, cef=110, c4_stk=held["STK"], held=held)
    mk.now, d.out = F.et(2026, 11, 30, 15, 30, 5), io.StringIO()
    assert run.send(d) == 0, d.out.getvalue()
    got = sent(st, MON.isoformat())
    last, c4 = got["hold_one_name"]["held"]["STK"]["last_order"], got["books"]["c4"]
    if sent_:
        assert c4["status"] == "hold" and "the last order in STK cannot be read" in c4["why"]
        assert last["order"] is None and last["books"] == {"c4": 60} and last["unread"].startswith(DAY)
    else:
        assert c4["status"] == "decided" and last == {"session": None, "order": 0, "books": {}}


NEAR = Decimal("1.3443")                # TY: 17 at its ex-date x $2.3050 / 29.15, and 15% either way: 1.1427 to 1.5458


@pytest.mark.parametrize("sym, extra_, ex, announced_", [
    ("TY", NEAR, "2026-11-20", True),
    ("TY", Decimal("1.1427"), "2026-11-20", True), ("TY", Decimal("1.1426"), "2026-11-20", False),       # size, below
    ("TY", Decimal("1.5458"), "2026-11-20", True), ("TY", Decimal("1.5459"), "2026-11-20", False),       # size, above
    ("PDI", NEAR, "2026-11-20", False),                                                                 # another ticker
    ("TY", -NEAR, "2026-11-20", False),                                                                 # the other sign
    ("TY", NEAR, "2026-11-23", False),                                                                  # 60 held at that ex-date
    ("TY", NEAR, "2026-11-25", False)])                                                                 # 6 held at that one
def test_a_payment_is_announced_only_if_ticker_sign_ex_date_holding_and_size_all_match(tmp_path, sym, extra_, ex, announced_):
    """A near miss is the one unexplained name, and says which payment it is not."""
    st, w, mk, d, out = account(tmp_path)
    past(st, "2026-11-19", TY=-60, PDI=80)
    past(st, "2026-11-20", TY=17, PDI=80)
    past(st, "2026-11-23", TY=60, PDI=80)
    past(st, "2026-11-25", TY=6, PDI=80)
    announce("TY", 2.3050, 29.15, ex=ex)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    w.positions[sym] = float(w.positions[sym] + extra_)
    rows = [row(s, q) for s, q in w.positions.items()]
    *_, held = hold_one.read_rows(rows, hold_one.Rule(True, lambda: led, dict, hold_one.past_counts(st["twin"], S),
                                                      announced.due(st["twin"], S)))
    assert set(held) == {sym} and (hold_one.mark(held[sym]) == "ANNOUNCED") is announced_
    assert ("announced_other" in held[sym]) == (sym == "TY" and not announced_)
    if sym == "TY" and not announced_:
        assert "which is not the payment due in it ($2.305 a share" in hold_one.in_words(sym, held[sym], None)


def test_hold_no_order_opens_a_name_set_aside_that_no_slug_holds(tmp_path):
    st, w, mk, d, out = account(tmp_path, **ROYCE)
    royce(st)
    F.write_events_plan(st["events"], S, A, {"cef_exdate_after": {"TY": 4, "STK": 3, "IWM": -10}, "uit_termination": {"RVT": 60},
                                             "pead_small_long": {"IWM": -5}}, {}, {**CLOSES, "RVT": 15.11})
    assert run.send(d) == 0 and went(w) == WHOLE_DAY, out.getvalue()


@pytest.mark.parametrize("shown, held, gate, why", [
    ({**ROYCE, "PDI": 81}, {}, "ledger", "PDI: +80, +81"),                 # both, and a real mismatch
    ({**ROYCE, "ZZZ": 5}, {}, "ledger", "ZZZ: +0, +5"),
    ({**ROYCE, "TY": 7.3443, "STK": -190.5}, {}, "ibkr_read", "2 positions are not whole shares and nothing announced "
                                                              "explains them (STK -190.5, TY +7.3443)"),
    ({**ROYCE, "ZZZ": 1.5}, {}, "ibkr_read", "ZZZ = 1.5 is not a whole number of shares, and is not held back: the ledger "
                                             "holds none of it"),
    ({"RVT": -55.0205}, {}, "ibkr_read", "held it on the difference's side"),       # the last sale filled twice
    ({"RVT": 21.05}, {}, "ibkr_read", "35% of the +60 held on 2026-11-20"),
    ({"RVT": 3}, {}, "ledger", "RVT: +0, +3"), ({"RVT": 6}, {}, "ledger", "RVT: +0, +6"),
    ({"RVT": 0.5}, {"RVT": {"cef": 30, "c4": -30}}, "ibkr_read", "the slugs that hold it cancel out"),
    ({"RVT": 5.98, "RMT": 6.8519}, {}, "ibkr_read", "2 positions are not whole shares and nothing announced"),
    ({"RVT": 3.98, "RMT": 4.8519}, {}, "ibkr_read", "2 positions are not whole shares and nothing announced"),
    ({"RVT": -4.9795, "RMT": 5.8519}, {}, "ibkr_read", "RVT = -4.9795 is not a whole number"),       # the other way
    ({"RVT": -5, "RMT": 5.8519}, {}, "ledger", "RVT: +0, -5")])
def test_beside_the_names_set_aside_anything_else_unexplained_refuses(tmp_path, shown, held, gate, why):
    """One whole share more or less than each payment, a second fill of one share, is outside both ranges; and
    a payment on a long adds shares, so the same size the other way is not one."""
    st, w, mk, d, out = account(tmp_path, **shown)
    royce(st)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    for s, by in held.items():
        for slug, q in by.items():
            led["sleeves"][slug]["shares"][s] = q
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert sent(st)["refusals"][0]["gate"] == gate and why in sent(st)["refusals"][0]["detail"]


def test_the_shipped_file_of_announced_payments_reads_and_the_installer_asks_for_it():
    path = config.REPO / "ops" / "twin" / "announced_distributions.json"
    assert {"RVT", "RMT", "BDJ", "BSTZ", "BUI", "BME"} == {e["symbol"] for e in announced.load(path)}
    assert path.read_text() == json.dumps(json.loads(path.read_text()), indent=2, ensure_ascii=False) + "\n"
    sh = (config.REPO / "quantt" / "deploy" / "install_twin_vm.sh").read_text()
    assert "quantt/twin/announced.py ops/twin/announced_distributions.json; do" in sh


def test_two_names_sold_and_not_announced_refuse_and_one_is_the_unexplained_name(tmp_path):
    st, w, mk, d, out = account(tmp_path, **ROYCE)
    royce(st, entries=False)
    assert run.send(d) == run.EXIT_REFUSED and "2 positions are not whole shares" in sent(st)["refusals"][0]["detail"]
    del w.positions["RMT"]
    (tmp_path / "one").mkdir()
    st, w, mk, d, out = account(tmp_path / "one", RVT=ROYCE["RVT"])
    royce(st, entries=False)
    assert run.send(d) == 0 and went(w) == WHOLE_DAY, out.getvalue()
    assert sent(st)["hold_one_name"]["held"]["RVT"]["held_before"] == {"count": 60, "session": "2026-11-20"}


# The BlackRock funds of 2026-11-24 (the release [S]): whole shares and cash for the fraction, paid on one
# day. The holdings, at the ex-date and since, are made up; the prices are the closes of 2026-12-23.
BLACKROCK = {"BDJ": (100, 1.2208, 8.13), "BSTZ": (-100, 0.8438, 24.63), "BUI": (3, 2.274, 23.26), "BME": (7, 0.9131, 45.23)}
SINCE = {"BDJ": 110, "BSTZ": -70, "BUI": 11, "BME": 7}


@pytest.mark.parametrize("whole", [True, False])
@pytest.mark.parametrize("short_paid", [True, False])
def test_hold_four_announced_payments_on_one_day_in_shares_or_whole_shares_and_a_short_either_way(tmp_path, whole,
                                                                                                   short_paid):
    """All four held on, the short too: more shares short, or cash and no change. No order goes in a name
    that was paid; one paid in cash trades as usual. The four together are inside the book's bound."""
    paid = {s: n * a / p for s, (n, a, p) in BLACKROCK.items()}
    paid = {s: float(int(q)) if whole else round(q, 4) for s, q in paid.items()}
    if not short_paid:
        paid["BSTZ"] = 0.0
    st, w, mk, d, out = account(tmp_path, **{s: SINCE[s] + q for s, q in paid.items()})
    past(st, "2026-11-20", **{s: n for s, (n, _, _) in BLACKROCK.items()})
    for s, (_, a, p) in BLACKROCK.items():
        announce(s, a, p)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    led["sleeves"]["events/uit_termination"] = {"shares": SINCE, "cash": 0.0, "stale_sessions": 0}
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    px = {s: p for s, (_, _, p) in BLACKROCK.items()}
    mk.daily.update(px)
    F.write_events_plan(st["events"], S, A, {"cef_exdate_after": {"TY": 4, "STK": 3, "IWM": -10},
                                             "uit_termination": {**SINCE, "BSTZ": -59}, "pead_small_long": {"IWM": -5}}, {},
                        {**CLOSES, **px})
    assert run.send(d) == 0, out.getvalue()
    came = {s for s, q in paid.items() if q}
    assert came == ({"BDJ"} | ({"BSTZ"} if short_paid else set()) | (set() if whole else {"BUI", "BME"}))
    assert went(w) == WHOLE_DAY | (set() if short_paid else {("BSTZ", "BUY", 11)}), out.getvalue()
    got = sent(st)["hold_one_name"]["held"]
    assert set(got) == came and all(h["books"]["events"]["within"] and h["books"]["events"]["names"] == sorted(came)
                                    for h in got.values())
    close(w, mk, d, fills={**FILLS, "BSTZ": 24.63})
    assert verify.verify(d) == 1 and booked(st)["ledger_applied"], d.out.getvalue()
    assert set(booked(st)["hold_one_name"]["held"]) == came and booked(st)["quarantine"]["held"] == []


@pytest.mark.parametrize("price", [39.09, 45.0])
def test_hold_a_short_paid_more_shares_short_holds_its_book_and_trades_the_others(tmp_path, price):
    """A large payment announced on a net short of 189."""
    st, w, mk, d, out = account(tmp_path, STK=round(-189 - 189 * 10.0 / price, 4), **ROYCE)
    royce(st)
    announce("STK", 10.0, 39.09, ex=DAY, pay="2026-11-25")      # paid before its ex-date
    led = json.loads((st["twin"] / "ledger.json").read_text())                  # and nothing booked since
    (st["twin"] / "ledger.json").write_text(json.dumps({**led, "session": "2026-11-25"}))
    assert run.send(d) == 0, out.getvalue()
    got = sent(st)["hold_one_name"]["held"]
    assert set(got) == {"STK", "RVT", "RMT"} and got["STK"]["announced"]["held"] == -189
    assert not got["STK"]["books"]["c4"]["within"] and got["STK"]["books"]["events"]["within"]
    assert went(w) == {("PDI", "BUY", 20), ("NAD", "SELL", 50), ("TY", "SELL", 2), ("IWM", "SELL", 15)}


def test_a_payment_is_explained_only_from_its_pay_date_on_a_holding_from_before_its_ex_date(tmp_path):
    st, w, mk, d, out = account(tmp_path)
    past(st, "2026-11-20", RVT=60)
    past(st, "2026-11-23", RVT=30)
    ask = lambda F_, **kw: (announce("RVT", 1.254, 15.11, **kw), announced.due(st["twin"], F_)())[1]
    assert ask(S, pay="2026-11-30") == {}                                  # not payable yet
    assert announced.due(st["twin"], MON)()["RVT"][0]["held"] == 60
    assert announced.due(st["twin"], dt.date(2027, 1, 14))()["RVT"] and announced.due(st["twin"], dt.date(2027, 1, 15))() == {}
    _empty()
    assert ask(S, ex="2026-11-23")["RVT"][0]["held"] == 30                 # the ledger going into the ex-date's close
    _empty()
    assert ask(S, ex="2026-11-21")["RVT"][0]["held"] == 30                 # the next booked one, when that day has none
    _empty()
    assert ask(S, ex="2026-11-25") == {}                                   # the ledger now: none
    _empty()
    assert ask(S, ex="2026-10-01") == {}                                   # before the record begins (booked to 10-01)
    _empty()
    led = json.loads((st["twin"] / "ledger.json").read_text())
    (st["twin"] / "ledger.json").write_text(json.dumps({**led, "session": "2026-11-25"}))
    announce("STK", 10.0, 39.09, ex="2026-11-30", pay="2026-11-25")     # paid, and not ex yet
    assert announced.due(st["twin"], S)() == {} and announced.due(st["twin"], MON)()["STK"][0]["held"] == -189
    path = st["twin"] / "2026-11-20" / "ledger_before.json"
    for text in ("{cut", json.dumps({**json.loads(path.read_text()), "session": 20261119}),
                 json.dumps({**json.loads(path.read_text()), "session": "yesterday"})):
        path.write_text(text)
        _empty()
        with pytest.raises(UnexpectedReply, match="2026-11-20.*cannot be read"):
            ask(S)
        path.write_text(json.dumps({**led, "session": "2026-11-19"}))


def _empty():
    announced.ANNOUNCED_FILE.write_text(json.dumps({"announced": []}))


def test_a_recorded_payment_explains_no_second_difference(tmp_path, _no_residues):
    """RVT recorded; then 5 more shares: a mismatch, not the same payment again."""
    write_extra(_no_residues, {"RVT": extra("4.9795")})
    st, w, mk, d, out = account(tmp_path, RVT=9.9795, RMT=ROYCE["RMT"])
    royce(st)
    assert run.send(d) == run.EXIT_REFUSED and "RVT: +0, +5" in sent(st)["refusals"][0]["detail"]


@pytest.mark.parametrize("q, last_order, code", [(5.3443 - 1, "TY", 11), (5.3443 - 1, "PDI", 0), (5.3443, "TY", 0)])
def test_a_payment_and_a_second_fill_in_one_name_refuse(tmp_path, q, last_order, code):
    """TY's payment is due. Friday sold 2 TY, its verify matched, and the figure is 1 short of the payment:
    that is half of a second sale, and a payment. The same figure in a name Friday did not trade is the one
    unexplained name; the payment alone is explained."""
    st, w, mk, d, out = account(tmp_path)
    announce("TY", 2.3050, 29.15, pay="2026-11-30")
    past(st, "2026-11-20", TY=17)
    if last_order != "TY":
        plans(st, ty=6)
    assert run.send(d) == 0
    close(w, mk, d)
    assert verify.verify(d) == 0, d.out.getvalue()
    w.positions["TY"] = q if last_order == "TY" else q + 2
    w.executions = []
    n = monday(st, mk, d, w)
    assert run.send(d) == code and (len(w.placed) > n) == (code == 0), d.out.getvalue()
    r = sent(st, MON.isoformat())
    if code:
        assert [x["gate"] for x in r["refusals"]] == ["no_set_in_auction"]
        assert "the difference is not the payment due in it ($2.305 a share" in r["refusals"][0]["detail"]
    assert ("announced" in r["hold_one_name"]["held"]["TY"]) == (q == 5.3443)


@pytest.mark.parametrize("ty, paid, code", [
    (8, 0, 11),        # Friday bought 2 and they filled twice; nothing was paid
    (9, 0, 11),        # bought 3, and 2 of the 3 filled twice
    (7, 2, 0),         # bought 1: a second fill of it cannot be 2
    (4, 2, 0),         # sold 2: nor can that
    (6, 2, 0)])        # not ordered
def test_a_whole_share_payment_the_last_order_could_have_made_refuses(tmp_path, ty, paid, code):
    """TY is due 2 shares, whole: 17 held, and 2/17 of the price a share. IBKR shows 2 more than the ledger in
    every case; `paid` is how many of them the payment made."""
    st, w, mk, d, out = account(tmp_path)
    announce("TY", 2.0, 17.0, pay="2026-11-30")
    past(st, "2026-11-20", TY=17)
    plans(st, ty=ty)
    assert run.send(d) == 0
    close(w, mk, d)
    assert verify.verify(d) == 0, d.out.getvalue()
    w.positions["TY"] = ty + 2
    w.executions = []
    monday(st, mk, d, w)
    F.write_events_plan(st["events"], MON, S, {"cef_exdate_after": {"TY": ty, "STK": 3, "IWM": -10},
                                               "pead_small_long": {"IWM": -5}}, {}, CLOSES)
    assert run.send(d) == code, d.out.getvalue()
    r = sent(st, MON.isoformat())
    assert r["hold_one_name"]["held"]["TY"]["announced"]["held"] == 17
    if code:
        assert "would look like the payment due" in r["refusals"][0]["detail"]


@pytest.mark.parametrize("change, why", [
    ({"source": " "}, "has no source"), ({"source": None}, "has no source"), ({"terms": ""}, "has no terms"),
    ({"symbol": 5}, "has no symbol"), ({"pay_date": "29 Dec"}, "pay_date is '29 Dec', not a date"),
    ({"read": None}, "read is None, not a date"), ({"pricing_date": None}, "pricing_date is None, not a date"),
    ({"price_date": "the close"}, "price_date is 'the close', not a date"), ({"amount": 0}, "amount is 0, not a number above zero"),
    ({"price": 10 ** 7}, "price is 10000000, not a number above zero and under 1,000,000"),
    ({"price": "15.11"}, "price is '15.11'"), ({"margin": True}, "margin is True"),
    ({"margin": 0.36}, "margin 0.36 is above 0.35"), ({"symbol": "RMT"}, "is listed twice")])
def test_an_announced_entry_that_cannot_be_checked_refuses_the_file(tmp_path, change, why):
    """With the switch on every read refuses; with it off nothing reads the file but the installer's check."""
    st, w, mk, d, out = account(tmp_path)
    announce("RMT", 1.58, 10.80)
    announce("RVT", 1.254, 15.11, **{k: v for k, v in change.items() if k not in ("symbol", "amount", "price", "margin")})
    doc = json.loads(announced.ANNOUNCED_FILE.read_text())
    doc["announced"][1].update(change)
    announced.ANNOUNCED_FILE.write_text(json.dumps(doc))
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert sent(st)["refusals"][0]["gate"] == "residues" and why in sent(st)["refusals"][0]["detail"]
    with pytest.raises(residues.ResidueError, match="announced distribution 2"):
        run.check_books_clone(residues.config.REPO)
    (tmp_path / "off").mkdir()
    st, w, mk, d, out = account(tmp_path / "off", on=False)
    assert run.send(d) == 0 and went(w) == WHOLE_DAY


def test_an_amount_with_its_point_in_the_wrong_place_or_a_key_given_twice_refuses_the_file(tmp_path):
    """12.54 typed for 1.254 made fifty stray shares look like the payment, and json keeps the last of two
    values for one key without a word."""
    announce("RVT", 12.54, 15.11)
    with pytest.raises(residues.ResidueError, match="12.54 a share at 15.11 could add 95% to a holding"):
        announced.load()
    _empty()
    announce("RVT", 3.5, 11.5)                                             # exactly 35% with its margin
    assert announced.load()[0]["amount"] == Decimal("3.5")
    _empty()
    announce("RVT", 3.51, 11.5)
    with pytest.raises(residues.ResidueError, match="could add 35%"):
        announced.load()
    _empty()
    announce("RVT", 1.254, 15.11)
    p = announced.ANNOUNCED_FILE
    p.write_text(p.read_text().replace('"amount": 1.254', '"amount": 1.254, "amount": 9.9'))
    with pytest.raises(residues.ResidueError, match="amount is given twice in one entry"):
        announced.load()


def test_an_explained_name_is_not_a_second_unexplained_one_and_still_needs_its_orders_accounted_for(tmp_path):
    """PDI in quarantine with nothing to explain it holds the core, as it does alone."""
    st, w, mk, d, out = account(tmp_path, **ROYCE)
    royce(st)
    quarantine.save(st["twin"], {"PDI": {"since": "2026-11-25", "parties": [], "unexplained": "no action"}},
                    lambda p, doc: p.write_text(json.dumps(doc)))
    assert run.send(d) == 0 and went(w) == {x for x in WHOLE_DAY if x[0] not in ("PDI", "NAD")}, out.getvalue()
    _empty()
    (tmp_path / "sale").mkdir()
    st, w, mk, d, out = account(tmp_path / "sale", **ROYCE)
    royce(st)
    day = st["twin"] / "2026-11-25"                                        # the session of the last sale
    day.mkdir()
    (day / "STARTED").write_text(json.dumps({"orders": [{"symbol": "RVT", "side": "sell", "qty": 35}]}))
    (day / "verify.json").write_text(json.dumps({"ledger_applied": True, "fills_by_symbol": {"RVT": {"shares": -30}},
                                                 "positions_after": {}}))
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert "ordered -35 and its verify had executions for -30" in sent(st)["refusals"][0]["detail"]


def test_hold_a_day_with_two_names_set_aside_reopens_as_each_is_recorded(tmp_path, _no_residues):
    """The day is unbooked on two names nothing explains. Recording RVT alone takes it off and leaves RMT
    held."""
    st, w, mk, d, out = account(tmp_path)
    royce(st)
    assert run.send(d) == 0
    close(w, mk, d, change={**ROYCE, "PDI": 101, "NAD": -49})
    assert verify.verify(d) == 1 and not booked(st)["ledger_applied"]
    w.positions["PDI"] = 100
    read = json.loads((st["twin"] / DAY / verify.READ_FILE).read_text())
    write_extra(_no_residues, {"RVT": extra("4.9795")})
    rule = hold_one.Rule(True, dict, dict)
    got = hold_one.reopen(read, rule)
    assert set(got["held_back"]) == {"RMT"} and got["stock_distributions"] == {"RVT": "4.9795"}
    write_extra(_no_residues, {"RVT": extra("4.9795"), "RMT": extra("5.8519")})
    got = hold_one.reopen(read, dataclasses.replace(rule, on=False))
    assert "held_back" not in got and set(got["stock_distributions"]) == {"RVT", "RMT"}


def test_a_fraction_in_a_name_no_recent_ledger_held_refuses_until_a_person_records_all_of_it(tmp_path, _no_residues):
    st, w, mk, d, out = account(tmp_path, ZZZ=1.3443)
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    write_extra(_no_residues, {"ZZZ": extra("1.3443")})
    assert run.send(d) == 0 and went(w) == WHOLE_DAY, out.getvalue()


def past(st, day, **held):
    """A ledger booked on `day`: what the account held, net, going into that day's close."""
    d = st["twin"] / day
    d.mkdir(exist_ok=True)
    (d / "ledger_before.json").write_text(json.dumps({"version": 1, "session": "2026-10-01", "sleeves": {
        "events/uit_termination": {"shares": held, "cash": 0.0, "stale_sessions": 0}}}))


def test_hold_a_name_whose_side_changed_after_its_ex_date(tmp_path):
    """The account was long 200 STK at the ex-date and is short 189 when 4.5 shares are paid on it."""
    st, w, mk, d, out = account(tmp_path, STK=-184.5)
    past(st, "2026-11-19", STK=40)
    past(st, "2026-11-20", STK=200)
    past(st, "2026-11-23", STK=-150)
    assert run.send(d) == 0 and went(w) == WHOLE_DAY, out.getvalue()
    h = sent(st)["hold_one_name"]["held"]["STK"]
    assert h["held_before"] == {"count": 200, "session": "2026-11-20"} and h["gap"] == "4.5"
    assert h["books"]["c4"]["within"] and h["books"]["c4"]["charged_shares"] == pytest.approx(4.5 * 192 / 189, abs=1e-3)


@pytest.mark.parametrize("shown, day, was, why", [
    ({"STK": -184.5}, "2026-11-20", None, "no ledger booked in the last 30 sessions held it on the difference's side"),
    ({"STK": -184.5}, "2026-11-20", {"STK": -200}, "no ledger booked in the last 30 sessions"),
    ({"STK": -184.5}, "2026-10-14", {"STK": 200}, "no ledger booked in the last 30 sessions"),      # 31 sessions back
    ({"STK": -184.5}, "2026-11-20", {"STK": 12}, "38% of the +12 held on 2026-11-20"),
    ({"TY": -1.5}, "2026-11-20", {"TY": -60}, "on the other side from the ledger's +6")])           # past zero
def test_fewer_shares_than_the_ledgers_refuses_unless_the_other_side_explains_it(tmp_path, shown, day, was, why):
    st, w, mk, d, out = account(tmp_path, **shown)
    if was:
        past(st, day, **was)
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert sent(st)["refusals"][0]["gate"] == "ibkr_read" and why in sent(st)["refusals"][0]["detail"]


def test_a_past_ledger_is_read_from_thirty_sessions_back_and_never_from_a_later_day(tmp_path):
    st, w, mk, d, out = account(tmp_path)
    past(st, "2026-10-15", STK=7)                                          # 30 sessions before 2026-11-27
    past(st, "2026-10-14", STK=70)
    past(st, "2026-11-30", STK=700)
    assert hold_one.past_counts(st["twin"], S)("STK") == {"long": {"count": 7, "session": "2026-10-15"}}
    (st["twin"] / "2026-11-20").mkdir()
    (st["twin"] / "2026-11-20" / "ledger_before.json").write_text("{cut")
    with pytest.raises(UnexpectedReply, match="2026-11-20.*cannot be read"):
        hold_one.past_counts(st["twin"], S)("STK")


def test_a_future_or_a_foreign_stock_at_a_fraction_is_not_held():
    rule = hold_one.Rule(True, lambda: {"sleeves": {"c4": {"shares": {"TY": 6}}}}, dict)
    for bad in ({"sec_type": "FUT"}, {"currency": "CAD"}, {"position": None}, {"position": "seven"}):
        with pytest.raises(UnexpectedReply):
            hold_one.read_rows([{**row("TY", 7.3443), **bad}], rule)


# -- order-path rule 2 -------------------------------------------------------------------------------------

def monday(st, mk, d, w, *, cef=110, **kw):
    """Monday's plans, on the ledger Friday left: the core buys 10 PDI."""
    plans(st, MON, S, cef=cef, held={"PDI": 100, "NAD": -50, "MHD": 30, "STK": -192}, **kw)
    mk.now = F.et(2026, 11, 30, 15, 30, 5)
    d.out = io.StringIO()
    return len(w.placed)


@pytest.mark.parametrize("only", [None, ("PDI", 20)])
def test_a_second_full_set_of_fills_still_refuses(tmp_path, only):
    """Friday's set books. Then IBKR shows it filled twice (or one order of it), with TY at a fraction
    on top. Every doubled name is whole shares off the ledger, so Monday's send refuses, and so does
    the verify of a second set whose executions IBKR does return."""
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    placed = [(s, o.action, o.totalQuantity) for _, s, o in w.placed if s != "TY"]
    close(w, mk, d)
    assert verify.verify(d) == 0, d.out.getvalue()
    for s, side, q in placed:
        if only is None or s == only[0]:
            w.positions[s] += q if side == "BUY" else -q
    w.executions = []
    w.positions["TY"] = 5.3443                                             # the ledger's 4, and the distribution
    n = monday(st, mk, d, w)
    assert run.send(d) == run.EXIT_REFUSED and len(w.placed) == n, d.out.getvalue()
    r = sent(st, MON.isoformat())
    assert [x["gate"] for x in r["refusals"]] == ["ledger"] and "PDI: +100, +120" in r["refusals"][0]["detail"]


def second_set(w, symbols):
    """The same orders again, from another client: executions with other ids, and the positions moved."""
    for e in [e for e in w.executions if e.contract.symbol in symbols]:
        x = types.SimpleNamespace(**{**vars(e.execution), "execId": e.execution.execId + "b", "permId": 1, "clientId": 77,
                                     "orderId": 5})
        w.executions.append(types.SimpleNamespace(execution=x, contract=e.contract, time=e.time,
                                                  commissionReport=e.commissionReport))
        w.positions[e.contract.symbol] += x.shares if x.side == "BOT" else -x.shares


@pytest.mark.parametrize("symbols", [("PDI", "NAD", "IWM", "MHD", "TY"), ("TY",)])
def test_a_second_set_the_same_day_is_foreign_at_the_verify_whatever_the_fraction_hides(tmp_path, symbols):
    """The one-order set in the fraction's own name is what a position alone could hide."""
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    close(w, mk, d)
    second_set(w, symbols)
    w.positions["TY"] += 0.3443
    before = shares(st)
    assert verify.verify(d) == 1
    v = booked(st)
    assert not v["ledger_applied"] and any("FOREIGN" in p for p in v["problems"]) and shares(st) == before


def next_day(st, mk, d, w, day, asof, *, cef):
    """The plans of a session after Monday's: the core buys, nobody else trades."""
    plans(st, day, asof, cef=cef, held={"PDI": cef - 10, "NAD": -50, "MHD": 30, "STK": -192})
    mk.now, d.out = F.et(day.year, day.month, day.day, 15, 30, 5), io.StringIO()
    return len(w.placed)


def test_hold_three_sessions_after_a_name_traded_and_reconciled_the_day_before(tmp_path):
    """The ordinary case (review B's replay): Friday sells 2 TY and its verify matches IBKR's 4 to the
    share. The distribution lands overnight. Refusing because Friday ordered TY would stop every book
    on Monday, Tuesday and Wednesday."""
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    close(w, mk, d)
    assert verify.verify(d) == 0, d.out.getvalue()
    w.positions["TY"] = 5.3443
    asof, cef = S, 110
    for day in (MON, dt.date(2026, 12, 1), dt.date(2026, 12, 2)):
        w.executions = []
        n = next_day(st, mk, d, w, day, asof, cef=cef)
        assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}, (day, d.out.getvalue())
        close(w, mk, d, day)
        assert verify.verify(d) == 1 and booked(st, day.isoformat())["ledger_applied"], d.out.getvalue()
        asof, cef = day, cef + 10


@pytest.mark.parametrize("evening, morning, why", [
    ({"TY": 6.3443}, {"TY": 6.3443}, "its verify could not compare it"),   # the fill unseen, already under the fraction
    ({"TY": 6}, {"TY": 6.3443}, "ordered -2 and its verify had executions for +0")])       # the fill came late
def test_the_send_refuses_while_the_last_sessions_order_in_the_held_name_is_not_accounted_for(tmp_path, evening, morning,
                                                                                              why):
    """IBKR returned no execution for Friday's sale of 2 TY, and the payment is 2.3443. Every other name booked."""
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    close(w, mk, d)
    w.executions = [e for e in w.executions if e.contract.symbol != "TY"]
    w.positions.update(evening)
    verify.verify(d)
    assert booked(st)["ledger_applied"] and shares(st)["events/cef_exdate_after"]["TY"] == 6, d.out.getvalue()
    w.positions.update(morning)
    w.executions = []
    n = monday(st, mk, d, w)
    assert run.send(d) == run.EXIT_REFUSED and len(w.placed) == n
    r = sent(st, MON.isoformat())["refusals"]
    assert [x["gate"] for x in r] == ["no_set_in_auction"] and why in r[0]["detail"], r


def test_a_second_fill_under_the_fraction_at_the_verify_goes_to_the_quarantine(tmp_path):
    """Both came before Friday's read, and IBKR returned the first fill's execution only."""
    st, w, mk, d, out = account(tmp_path)
    plans(st, ty=8)
    assert run.send(d) == 0 and ("TY", "BUY", 2) in went(w)
    close(w, mk, d, change={"TY": 6 + 2 + 2 + 0.3443})
    assert verify.verify(d) == 1
    assert list(quarantine.load(st["twin"])) == ["TY"]
    w.executions = []
    n = monday(st, mk, d, w)
    assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}
    assert sent(st, MON.isoformat())["quarantine_holds"] == {"events": ["TY"]}


def test_unaccounted_reads_the_newest_session_that_sent(tmp_path):
    def day(name, orders, v):
        (tmp_path / name).mkdir()
        (tmp_path / name / "STARTED").write_text(json.dumps({"orders": orders}))
        if v is not None:
            (tmp_path / name / "verify.json").write_text(json.dumps(v))
    sell = [{"symbol": "ZZZ", "side": "sell", "qty": 1}, {"symbol": "ZZZ", "side": "sell", "qty": 2}]
    ok = {"ledger_applied": True, "fills_by_symbol": {"ZZZ": {"shares": -3}}, "positions_after": {"ZZZ": 5}}
    ask = lambda counts, before=MON: guard.unaccounted(tmp_path, before, counts)
    assert ask({"ZZZ": 5}) == {}                                            # nothing ever sent
    day("2026-11-24", sell, None)
    assert "is not booked" in ask({"ZZZ": 5})["ZZZ"] and ask({"STK": -189}) == {} and ask({}) == {}
    day("2026-11-25", sell, ok)
    assert ask({"ZZZ": 5}) == {}
    assert "IBKR showed +5" in ask({"ZZZ": 6})["ZZZ"]
    day("2026-11-27", sell, {**ok, "positions_after": {}, "quarantine": {"held": ["ZZZ"]}})
    assert "could not compare" in ask({"ZZZ": 5})["ZZZ"] and ask({"ZZZ": 5}, S) == {}
    for text in ("{cut", "[]", json.dumps({**ok, "positions_after": [["ZZZ", 5]]}), json.dumps({**ok, "fills_by_symbol": [1]}),
                 json.dumps({**ok, "quarantine": 7})):                     # each a refusal with a reason, never a crash
        (tmp_path / "2026-11-27" / "verify.json").write_text(text)
        with pytest.raises(guard.GuardUnknown, match="2026-11-27"):
            ask({"ZZZ": 5})


def bought_today(st, w):
    """Someone's BUY of 5 PDI this morning, and the 5 sold again, so no position shows it."""
    at = F.et(2026, 11, 27, 10, 0)
    w.executions = [types.SimpleNamespace(
        time=at, commissionReport=None, contract=types.SimpleNamespace(symbol="PDI", localSymbol="PDI", secType="STK",
                                                                       currency="USD"),
        execution=types.SimpleNamespace(execId=f"X{i}", side=side, shares=5.0, price=20.0, permId=5 + i, orderId=5 + i,
                                        clientId=9, orderRef="", acctNumber=F.ACCOUNT, time=at))
        for i, side in enumerate(("BOT", "SLD"))]


def resting(st, w):
    m = F.stub_module(w)
    o = m.Order()
    o.action, o.totalQuantity, o.orderType, o.tif, o.clientId = "BUY", 20, "MOC", "DAY", 9
    w.open = [F._Trade(m.Stock("PDI", "SMART", "USD"), o, "PreSubmitted")]


def in_the_log(st, w):
    """An order line for this auction in the twin's own log, with no STARTED and nothing at the broker."""
    (st["twin"] / "2026-11-25").mkdir(exist_ok=True)
    (st["twin"] / "2026-11-25" / "orders.jsonl").write_text(json.dumps({
        "event": "intent", "symbol": "PDI", "side": "buy", "qty": 20, "session_date": DAY,
        "close_et": F.et(2026, 11, 27, 13, 0).isoformat()}) + "\n")


@pytest.mark.parametrize("trip, why", [(bought_today, "2 execution(s) on the account today"),
                                       (resting, "1 open order(s) on the account"),
                                       (in_the_log, "the twin's order log records 1 order(s)")])
def test_hold_each_rule_2_source_still_refuses_by_itself_while_a_name_is_held(tmp_path, trip, why):
    """Every position agrees, so only the source itself can refuse: with it off, the set would go."""
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    trip(st, w)
    n = len(w.placed)
    assert run.send(d) == run.EXIT_REFUSED and len(w.placed) == n, out.getvalue()
    r = sent(st)
    assert {x["gate"] for x in r["refusals"]} == {"no_set_in_auction"} and why in r["refusals"][0]["detail"]
    assert set(r["hold_one_name"]["held"]) == {"TY"}


def test_hold_a_second_send_the_same_day_sends_nothing(tmp_path):
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    assert run.send(d) == 0
    n = len(w.placed)
    mk.now = F.et(2026, 11, 27, 12, 40, 5)
    assert run.send(d) == run.EXIT_IDLE
    (st["twin"] / DAY / "DONE").unlink()
    assert run.send(d) == run.EXIT_REFUSED and len(w.placed) == n
    assert {"no_set_in_auction"} == {r["gate"] for r in sent(st)["refusals"]} or "STARTED exists" in out.getvalue()


# -- the verify --------------------------------------------------------------------------------------------

def test_hold_a_book_that_was_held_is_named_before_the_name_held_back(tmp_path):
    """The board shows 200 characters: a whole book that sent nothing must not sit behind one odd name."""
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    (st["c4"] / DAY / "plan.json").unlink()
    assert run.send(d) == 0, out.getvalue()
    close(w, mk, d)
    assert verify.verify(d) == 1
    reason = booked(st)["reason"]
    assert reason.startswith("HELD c4: ") and "HELD BACK UNEXPLAINED TY" in reason


def test_hold_the_verify_books_every_other_name_and_fails_naming_the_one(tmp_path):
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    assert run.send(d) == 0
    close(w, mk, d)
    assert verify.verify(d) == 1                                           # a person must look
    v = booked(st)
    assert v["ledger_applied"] and not v["ok"] and [f[:24] for f in v["fails"]] == ["HELD BACK UNEXPLAINED TY"]
    assert v["reason"].startswith("HELD BACK UNEXPLAINED TY: IBKR shows 7.3443") and "but the held-back TY" in v["reason"]
    assert shares(st) == {"cef": {"PDI": 100, "NAD": -50}, "c4": {"STK": -192, "MHD": 30}, "events/pead_small_long": {"IWM": -5},
                          "events/cef_exdate_after": {"TY": 6, "STK": 3, "IWM": -10}}
    h = v["hold_one_name"]["held"]["TY"]
    assert h["books"]["events"]["within"] and h["books"]["events"]["equity_error_usd"] == 40.33     # at the close, 30.00
    assert v["slug_pnl"]["events/cef_exdate_after"] is not None and v["slug_pnl_unmeasured"] == {}
    assert quarantine.load(st["twin"]) == {}                               # nothing a later run trusts
    raw = json.loads((st["twin"] / DAY / verify.RAW_FILE).read_text())
    assert [r["position"] for r in raw["positions"] if r["symbol"] == "TY"] == [7.3443]
    s = status(st)
    assert s["hold_one_name"]["by"] == "verify" and set(s["hold_one_name"]["symbols"]) == {"TY"}
    assert "HELD BACK UNEXPLAINED TY" in s["last_verify"]["reason"] and not s["last_verify"]["ok"]


def test_hold_a_book_outside_the_bound_has_no_measured_pnl_and_its_next_change_covers_the_gap(tmp_path):
    """Listed in `slug_pnl_unmeasured`, C4's change on the day it is released would be blank for good, and
    the site refuses a blank (review of 2026-12-24)."""
    from quantt.collect import collect
    st, w, mk, d, out = account(tmp_path, STK=-252.9663)
    assert run.send(d) == 0
    close(w, mk, d)
    assert verify.verify(d) == 1
    v = booked(st)
    assert v["ledger_applied"] and v["slug_pnl"]["c4"] is None and v["slug_pnl_unmeasured"] == {}
    assert not v["hold_one_name"]["held"]["STK"]["books"]["c4"]["within"]      # the record says why
    assert v["slug_pnl"]["events/cef_exdate_after"] is not None and v["slug_pnl"]["cef"] is not None
    before = st["twin"] / "2026-11-25"
    before.mkdir()
    (before / "verify.json").write_text(json.dumps({**v, "session_date": "2026-11-25", "slug_pnl": {"c4": 10.0}}))
    assert collect._twin_change(st["twin"], MON, "c4", 69.5, dt.date(2026, 11, 24)) == (59.5, None, [S])


def test_hold_every_day_until_it_is_recorded_and_then_it_trades(tmp_path, _no_residues):
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    assert run.send(d) == 0
    close(w, mk, d)
    assert verify.verify(d) == 1
    w.executions = []
    n = monday(st, mk, d, w)
    assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}, d.out.getvalue()
    close(w, mk, d, MON)
    assert verify.verify(d) == 1 and booked(st, MON.isoformat())["ledger_applied"]
    assert status(st)["hold_one_name"]["symbols"]["TY"]["since"] == DAY    # not Monday
    write_extra(_no_residues, {"TY": extra("1.3443")})                     # a person records it
    tue = dt.date(2026, 12, 1)
    w.executions = []
    plans(st, tue, MON, cef=120, held={"PDI": 110, "NAD": -50, "MHD": 30, "STK": -192})
    mk.now, d.out, n = F.et(2026, 12, 1, 15, 30, 5), io.StringIO(), len(w.placed)
    assert run.send(d) == 0 and sent(st, tue.isoformat())["hold_one_name"]["held"] == {}
    assert went(w, n) == {("PDI", "BUY", 10)}                              # recorded: held by residues.py's rule
    close(w, mk, d, tue)
    assert verify.verify(d) == 0, d.out.getvalue()
    assert status(st)["hold_one_name"]["symbols"] == {}


def test_hold_a_fraction_that_arrives_after_the_send_in_a_name_not_traded(tmp_path):
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    close(w, mk, d, change={"STK": -189.5})
    assert verify.verify(d) == 1, d.out.getvalue()
    v = booked(st)
    assert v["ledger_applied"] and set(v["hold_one_name"]["held"]) == {"STK"} and v["quarantine"]["held"] == []
    assert shares(st)["events/cef_exdate_after"]["TY"] == 4 and shares(st)["c4"]["STK"] == -192


def test_hold_a_fraction_in_a_name_traded_that_day_goes_to_the_quarantine_with_its_executions(tmp_path):
    """TY's sale of 2 filled, then the distribution came: 4 + 1.3443. Whether the sale stood cannot be
    read off the position, so it is held back for a person and the events book is held until then."""
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    close(w, mk, d, change={"TY": 5.3443})
    assert verify.verify(d) == 1, d.out.getvalue()
    v = booked(st)
    q = quarantine.load(st["twin"])
    assert v["ledger_applied"] and list(q) == ["TY"] and v["hold_one_name"]["held"] == {}
    assert [(e["side"], e["qty"]) for e in q["TY"]["held_back_executions"]] == [("sell", 2)]
    assert "5.3443, which nobody has recorded" in q["TY"]["why"] and q["TY"]["ibkr_rows"][0]["position"] == 5.3443
    assert shares(st)["events/cef_exdate_after"]["TY"] == 6 and v["slug_pnl"]["events/cef_exdate_after"] is None
    w.executions = []
    n = monday(st, mk, d, w)
    assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}, d.out.getvalue()
    r = sent(st, MON.isoformat())
    assert r["hold_one_name"]["held"]["TY"]["quarantined"] and r["quarantine_holds"] == {"events": ["TY"]}
    close(w, mk, d, MON)
    assert verify.verify(d) == 1 and list(quarantine.load(st["twin"])) == ["TY"]
    n = monday(st, mk, d, w)                                               # the off switch refuses as before
    (st["twin"] / MON.isoformat() / "DONE").unlink()
    d.cfg = dataclasses.replace(d.cfg, hold_one_name=False)
    assert run.send(d) == run.EXIT_REFUSED and len(w.placed) == n


@pytest.mark.parametrize("why", ["announced", "unexplained"])
def test_hold_a_name_first_traded_the_day_its_payment_shows_leaves_the_day_unbooked_until_it_is_recorded(
        tmp_path, _no_residues, why):
    """A sleeve buys 20 RVT from nothing and the payment on the 60 sold earlier shows by the verify; or the core
    sells 50 NAD from nothing and IBKR shows half a share more. In quarantine the name would have no owner,
    so every book would stop with a blank P&L, even once it was recorded. The day stays unbooked, loudly;
    recorded, the next verify books it whole from the saved read and every book trades."""
    st, w, mk, d, out = account(tmp_path)
    if why == "announced":
        royce(st)
        F.write_events_plan(st["events"], S, A, {"cef_exdate_after": {"TY": 4, "STK": 3, "IWM": -10},
                                                 "uit_termination": {"RVT": 20}, "pead_small_long": {"IWM": -5}}, {},
                            {**CLOSES, "RVT": 15.11})
        sym, change, more = "RVT", {"RVT": 20 + ROYCE["RVT"]}, "4.9795"
    else:
        sym, change, more = "NAD", {"NAD": -50.5}, "-0.5"
    before = (st["twin"] / "ledger.json").read_text()
    assert run.send(d) == 0, out.getvalue()
    close(w, mk, d, change=change, fills={**FILLS, "RVT": 15.11})
    mk.prints["RVT"] = 15.11
    assert verify.verify(d) == 1, d.out.getvalue()
    v = booked(st)
    assert not v["ledger_applied"] and quarantine.load(st["twin"]) == {} and (st["twin"] / "ledger.json").read_text() == before
    assert f"{sym}: no sleeve held it before today" in v["reason"] and f"({why.upper()}); record the extra" in v["reason"]
    w.executions, held = [], {"PDI": 100, "NAD": -50, "MHD": 30, "STK": -192}
    mk.now, d.out, n = F.et(2026, 11, 30, 9, 30), io.StringIO(), len(w.placed)
    write_extra(_no_residues, {sym: extra(more)})                          # a person records it that morning
    assert verify.verify(d) == 0, d.out.getvalue()                         # by hand: Friday first, from the saved read
    assert booked(st)["ledger_applied"] and shares(st)["cef"] == {"PDI": 100, "NAD": -50}
    assert why != "announced" or shares(st)["events/uit_termination"] == {"RVT": 20}
    assert None not in booked(st)["slug_pnl"].values()
    monday(st, mk, d, w)
    if why == "announced":
        F.write_events_plan(st["events"], MON, S, {"cef_exdate_after": {"TY": 4, "STK": 3, "IWM": -10},
                                                   "uit_termination": {"RVT": 20}, "pead_small_long": {"IWM": -5}}, {},
                            {**CLOSES, "RVT": 15.11})
    assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}, d.out.getvalue()


def test_hold_the_verify_holds_every_book_of_a_name_whose_holdings_cancel_out(tmp_path):
    """The send's case, at the verify: the payment shows after the send, and the day still books."""
    st, w, mk, d, out = account(tmp_path)
    royce(st)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    led["sleeves"]["cef"]["shares"]["RVT"], led["sleeves"]["c4"]["shares"]["RVT"] = 30, -30
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    F.write_core_plan(st["cef"], "cef", S, A, {"PDI": 100, "NAD": -50, "RVT": 30}, {"PDI": 80, "RVT": 30}, {**CLOSES, "RVT": 15.11})
    F.write_core_plan(st["c4"], "c4", S, A, {"MHD": 30, "STK": -192, "RVT": -30}, {"STK": -192, "RVT": -30}, {**CLOSES, "RVT": 15.11})
    assert run.send(d) == 0 and went(w) == WHOLE_DAY, out.getvalue()
    close(w, mk, d, change={"RVT": ROYCE["RVT"]})
    mk.prints["RVT"] = 15.11
    assert verify.verify(d) == 1, d.out.getvalue()
    v = booked(st)
    assert v["ledger_applied"] and shares(st)["cef"] == {"PDI": 100, "NAD": -50, "RVT": 30}
    e = v["hold_one_name"]["held"]["RVT"]["books"]
    assert set(e) == {"cef", "c4"} and all("the holdings of RVT cancel out" in x["why"] for x in e.values())
    assert v["slug_pnl"]["cef"] is None and v["slug_pnl"]["c4"] is None and v["slug_pnl"]["events/pead_small_long"] is not None


def test_hold_the_probe_fails_when_the_send_would_refuse_on_the_last_sessions_orders(tmp_path):
    """Friday sold 2 TY and its verify matched; on Monday the figure is not the payment due: a second fill."""
    st, w, mk, d, out = account(tmp_path)
    announce("TY", 2.3050, 29.15, pay="2026-11-30")
    past(st, "2026-11-20", TY=17)
    assert run.send(d) == 0
    close(w, mk, d)
    assert verify.verify(d) == 0, d.out.getvalue()
    w.positions["TY"], w.executions = 4.3443, []
    n = monday(st, mk, d, w)
    assert run.probe(d) == 1, d.out.getvalue()
    said = d.out.getvalue()
    assert "PROBE HELD BACK UNEXPLAINED TY" in said and "PROBE FAIL: the send would refuse every book: TY is held back" in said
    assert run.send(d) == run.EXIT_REFUSED and len(w.placed) == n
    assert sent(st, MON.isoformat())["refusals"][0]["detail"] in said      # the same sentence, hours earlier
    (st["twin"] / DAY / "STARTED").write_text("[1]")
    d.out = io.StringIO()
    assert run.probe(d) == 1 and "PROBE FAIL: GuardUnknown" in d.out.getvalue()


@pytest.mark.parametrize("on", [True, False])
def test_a_probe_that_refuses_lists_every_name_off_the_ledger(tmp_path, _no_residues, on):
    """The refusal names one name, so the second appeared only once the first was recorded and released."""
    write_extra(_no_residues, {"PDI": extra("1.5")})
    st, w, mk, d, out = account(tmp_path, on=on, **ROYCE, PDI=81.5, TY=7.3443, STK=-190.5, NAD=3)
    d.out = io.StringIO()
    assert run.probe(d) == 1
    said = [x[len("PROBE OFF THE LEDGER "):] for x in d.out.getvalue().splitlines() if x.startswith("PROBE OFF THE LEDGER ")]
    assert said == ["NAD: IBKR 3.0, the ledger +0, difference +3.0", "RMT: IBKR 5.8519, the ledger +0, difference +5.8519",
                    "RVT: IBKR 4.9795, the ledger +0, difference +4.9795", "STK: IBKR -190.5, the ledger -189, difference -1.5",
                    "TY: IBKR 7.3443, the ledger +6, difference +1.3443"]          # PDI's extra is recorded: not listed
    royce(st)                                      # with the payments listed, the line has what the recorder asks for
    d.out = io.StringIO()
    assert run.probe(d) == 1
    line = next(x for x in d.out.getvalue().splitlines() if x.startswith("PROBE OFF THE LEDGER RVT") or "ANNOUNCED RVT" in x)
    assert "$1.254 a share" in line and "the +60 held at the" in line
    good = announced.ANNOUNCED_FILE.read_text()
    announced.ANNOUNCED_FILE.write_text("{cut")
    d.out = io.StringIO()
    assert run.probe(d) == 1 and "the names cannot be listed" in d.out.getvalue()
    announced.ANNOUNCED_FILE.write_text(good)
    (st["twin"] / "ledger.json").write_text("{cut")
    d.out = io.StringIO()
    assert run.probe(d) == 1
    said = d.out.getvalue()
    assert "PROBE CANNOT COMPARE with the ledger: JSONDecodeError" in said and "OFF THE LEDGER RVT: IBKR 4.9795" in said
    assert "LEDGER NAD" not in said                                       # whole shares, and nothing to judge them by


@pytest.mark.parametrize("on", [True, False])
@pytest.mark.parametrize("shown, fits", [(5, True), (9, False)])
def test_the_probe_says_which_announced_payment_a_whole_share_difference_fits(tmp_path, _no_residues, on, shown, fits):
    """Paid in whole shares, with cash for the fraction: no fraction stops the reader, and the switch decides
    whether the name is held apart or the send refuses on it."""
    st, w, mk, d, out = account(tmp_path, on=on, RVT=shown)
    royce(st)
    d.out = io.StringIO()
    rc, said = run.probe(d), d.out.getvalue()
    if on and fits:
        assert rc == 0 and "PROBE HELD BACK ANNOUNCED RVT" in said and "OFF THE LEDGER" not in said
        assert run.status.read(st["twin"])[run.COMPARED]["names"] == []       # held_name has it: one line for one name
    else:
        assert rc == 1 and f"RVT: IBKR {shown}.0, the ledger +0, difference +{shown}.0; announced" \
            + ("" if fits else ", but not of this size") + ": $1.254 a share" in said
        assert run.send(d) == run.EXIT_REFUSED and not w.placed


def test_hold_a_name_whose_owners_cancel_out_and_that_traded_that_day_is_quarantined_not_unbooked(tmp_path):
    """Two sleeves hold 30 RVT against each other and one buys 20 more: the name has owners, so the quarantine
    holds their books, and every other name of the day is booked."""
    st, w, mk, d, out = account(tmp_path)
    royce(st)
    led = json.loads((st["twin"] / "ledger.json").read_text())
    led["sleeves"]["cef"]["shares"]["RVT"], led["sleeves"]["events/uit_termination"] = 30, {
        "shares": {"RVT": -30}, "cash": 0.0, "stale_sessions": 0}
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    F.write_core_plan(st["cef"], "cef", S, A, {"PDI": 100, "NAD": -50, "RVT": 50}, {"PDI": 80, "RVT": 30}, {**CLOSES, "RVT": 15.11})
    F.write_events_plan(st["events"], S, A, {"cef_exdate_after": {"TY": 4, "STK": 3, "IWM": -10}, "uit_termination": {"RVT": -30},
                                             "pead_small_long": {"IWM": -5}}, {}, {**CLOSES, "RVT": 15.11})
    assert run.send(d) == 0 and ("RVT", "BUY", 20) in went(w), out.getvalue()
    close(w, mk, d, change={"RVT": 20 + ROYCE["RVT"]}, fills={**FILLS, "RVT": 15.11})
    mk.prints["RVT"] = 15.11
    assert verify.verify(d) == 1, d.out.getvalue()
    assert booked(st)["ledger_applied"] and list(quarantine.load(st["twin"])) == ["RVT"]
    assert shares(st)["cef"] == {"PDI": 100, "NAD": -50, "RVT": 30}


def test_the_listing_of_names_off_the_ledger_takes_any_row():
    rows = [row("AA", 5), row("BB", None), row("CC", 3), row("CC", 4), row("PBT.ESC", -119)]
    got = {s: x for s, (x, _) in residues.off_the_ledger(rows, {"AA": 5, "BB": 2, "CC": 7, "DD": -4}).items()}
    assert set(got) - {"PBT.ESC", *residues.load_stock_distributions()} == {"BB", "CC", "DD"}
    assert "IBKR None" in got["BB"] and "IBKR 3 and 4" in got["CC"] and "IBKR 0, the ledger -4, difference +4" in got["DD"]


def test_hold_shares_that_cross_inside_the_account_in_the_name_are_not_booked(tmp_path):
    """C4 buys 1 STK and events sells 1: no order goes, and a normal day books the cross at the close.
    IBKR then shows a fraction, so nothing in STK is booked, and the books keep what they held."""
    for name, change in (("whole", {}), ("fraction", {"STK": -189.5})):
        (tmp_path / name).mkdir()
        st, w, mk, d, out = account(tmp_path / name)
        plans(st, c4_stk=-191, stk=2)
        assert run.send(d) == 0 and went(w) == WHOLE_DAY, out.getvalue()
        close(w, mk, d, change=change)
        assert verify.verify(d) == (1 if change else 0), d.out.getvalue()
        got = shares(st)
        assert (got["c4"]["STK"], got["events/cef_exdate_after"]["STK"]) == ((-192, 3) if change else (-191, 2))


def test_a_quarantined_name_at_a_fraction_that_no_slug_holds_is_not_released(tmp_path):
    """The reader leaves the row out of the positions, so the name reads 0 there, which is also what the
    ledger holds of a spin-off's child: read as settled, it would be released."""
    st, w, mk, d, out = account(tmp_path, SPN=15.5)
    quarantine.save(st["twin"], {"SPN": {"since": "2026-11-25", "parties": ["TY"], "explained_by": ["spin1"]}},
                    lambda p, doc: p.write_text(json.dumps(doc)))
    assert run.send(d) == 0, out.getvalue()
    assert went(w) == WHOLE_DAY - {("TY", "SELL", 2), ("IWM", "SELL", 15)}     # the quarantine holds events
    close(w, mk, d)
    assert verify.verify(d) == 1
    v = booked(st)
    assert v["ledger_applied"] and v["quarantine"]["released"] == {} and list(quarantine.load(st["twin"])) == ["SPN"]


@pytest.mark.parametrize("unexplained", [True, False])
def test_a_fraction_beside_a_name_quarantined_unexplained_is_two(tmp_path, unexplained):
    st, w, mk, d, out = account(tmp_path, TY=7.3443, PDI=81)
    e = {"since": "2026-11-25", "parties": [], **({"unexplained": "no action"} if unexplained else {"explained_by": ["x"]})}
    quarantine.save(st["twin"], {"PDI": e}, lambda p, doc: p.write_text(json.dumps(doc)))
    code = run.send(d)
    if unexplained:
        assert code == run.EXIT_REFUSED and not w.placed
        assert "already holds PDI unexplained" in sent(st)["refusals"][0]["detail"]
    else:
        assert code == 0 and went(w) == {("MHD", "BUY", 30), ("IWM", "SELL", 15)}, out.getvalue()


@pytest.mark.parametrize("change", [{"TY": 5.3443, "PDI": 101}, {"STK": -189.5, "PDI": 101}])
def test_the_verify_books_nothing_on_a_fraction_beside_a_mismatch(tmp_path, change):
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    before = shares(st)
    close(w, mk, d, change=change)
    assert verify.verify(d) == 1
    v = booked(st)
    assert not v["ledger_applied"] and shares(st) == before and quarantine.load(st["twin"]) == {}
    assert any("at most one" in p or "at most 1" in p for p in v["problems"])
    assert any("PDI: IBKR holds +101" in p for p in v["problems"])


def test_two_fractions_at_the_verify_leave_the_day_unbooked_with_its_rows_saved(tmp_path):
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    close(w, mk, d, change={"TY": 5.3443, "STK": -189.5})
    assert verify.verify(d) == 1 and "PENDING" in d.out.getvalue() and "2 positions are not whole" in d.out.getvalue()
    assert (st["twin"] / DAY / verify.RAW_FILE).exists() and not (st["twin"] / DAY / verify.READ_FILE).exists()


def test_hold_a_day_refused_on_two_names_books_from_the_saved_read_once_a_person_records_one(tmp_path, _no_residues):
    """PDI's stray share and STK's fraction leave the day unbooked, with IBKR's read saved. Recording
    STK's extra leaves one name, which the quarantine holds: the saved read is not a dead end."""
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    close(w, mk, d, change={"STK": -189.5, "PDI": 101})
    assert verify.verify(d) == 1 and not booked(st)["ledger_applied"]
    w.reachable = False
    write_extra(_no_residues, {"STK": extra("-0.5")})
    assert verify.verify(d) == 1
    v = booked(st)
    assert v["ledger_applied"] and v["quarantine"]["held"] == ["PDI"] and v["hold_one_name"]["held"] == {}
    assert v["positions_after"]["STK"] == -189 and v["residues"]["stock_distributions"] == {"STK": "-0.5"}


def test_a_saved_read_that_holds_a_name_is_refused_once_the_switch_is_off(tmp_path):
    st, w, mk, d, out = account(tmp_path)
    assert run.send(d) == 0
    close(w, mk, d, change={"STK": -189.5, "PDI": 101})
    assert verify.verify(d) == 1
    d.cfg = dataclasses.replace(d.cfg, hold_one_name=False)
    before = shares(st)
    assert verify.verify(d) == 1 and "hold_one_name is now off" in d.out.getvalue() and shares(st) == before


def test_hold_a_day_with_nothing_to_send_still_fails_naming_it(tmp_path):
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    F.write_core_plan(st["cef"], "cef", S, A, {"PDI": 80}, {"PDI": 80}, CLOSES)
    F.write_core_plan(st["c4"], "c4", S, A, {"STK": -192}, {"STK": -192}, CLOSES)
    F.write_events_plan(st["events"], S, A, {"cef_exdate_after": {"TY": 4, "STK": 3}}, {}, CLOSES)
    assert run.send(d) == run.EXIT_NOTHING, out.getvalue()
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    assert verify.verify(d) == 1
    assert booked(st)["reason"].startswith("nothing to send; HELD BACK UNEXPLAINED TY")


def test_hold_the_flex_read_books_by_the_same_rule(tmp_path):
    from quantt.twin.tests.test_flex import ENV, HTTP, statement
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    assert run.send(d) == 0
    close(w, mk, d)
    xml = statement(w)
    w.reachable, w.executions = False, []
    mk.now = F.et(2026, 11, 30, 9, 0)
    assert flex.read(ENV, st["twin"], S, out=io.StringIO(), http=HTTP(xml), sleep=lambda s: None) == 0
    (st["twin"] / flex.VERIFIED_FILE).write_text(json.dumps({"query_id": "987", "commissions_compared": 0}))
    assert verify.verify(d) == 1, d.out.getvalue()
    v = booked(st)
    assert v["ledger_applied"] and v["ibkr_read"].startswith("from IBKR's Flex") and set(v["hold_one_name"]["held"]) == {"TY"}
    assert shares(st)["cef"] == {"PDI": 100, "NAD": -50} and shares(st)["events/cef_exdate_after"]["TY"] == 6


# -- the probe, the bound, the switch ------------------------------------------------------------------------

def test_hold_the_probe_names_it_hours_before_the_send(tmp_path):
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    mk.now = F.et(2026, 11, 27, 9, 0)
    assert run.probe(d) == 0 and "PROBE HELD BACK UNEXPLAINED TY: IBKR shows 7.3443" in out.getvalue()
    assert status(st)["hold_one_name"] == {**status(st)["hold_one_name"], "by": "probe", "session_date": DAY,
                                           "symbols": {"TY": {"since": DAY, "mark": "UNEXPLAINED", "books_held": None}}}
    w.positions["STK"] = -189.5
    assert run.probe(d) == 1 and "PROBE FAIL: UnexpectedReply: 2 positions" in out.getvalue()
    w.positions.update(STK=-189, TY=6)
    assert run.probe(d) == 0 and status(st)["hold_one_name"]["symbols"] == {}


NO_ORDER = {"session": "2026-11-27", "order": 0, "books": {}}


def _errors(held, sleeves, closes, eq=100_000.0, last=NO_ORDER):
    """`held` {symbol: (the ledger's net, the gap)}; `sleeves` {slug: {symbol: shares}}; `last` every name's last order."""
    return hold_one.book_errors({s: {"ledger": n, "gap": g, "quarantined": False, "last_order": last} for s, (n, g) in held.items()},
                                {k: {"shares": v} for k, v in sleeves.items()}, closes, {b: eq for b in ("cef", "c4", "events")})


def test_what_each_book_is_charged():
    """The account holds 100 (c4 120, events -20) and the gap is 10 shares at $50."""
    def charged(sleeves, close=50.0, eq=100_000.0, net=100):
        got = _errors({"X": (net, "10")}, {k: {"X": q} for k, q in sleeves.items()}, {"X": close}, eq)["X"]
        return {b: (e["equity_error_usd"], e["within"]) for b, e in got.items()}
    assert charged({"c4": 120, "events/a": -20}) == {"c4": (600.0, False), "events": (100.0, True)}
    assert charged({"c4": 60, "cef": 40}) == {"c4": (500.0, False), "cef": (500.0, False)}     # either may own all of it
    assert charged({"c4": 100, "legacy": 0}, eq=200_000.0) == {"c4": (500.0, True)}            # exactly 0.25%
    assert charged({"legacy": 100}) == {}
    assert charged({"c4": 100}, eq=None) == charged({"c4": 100}, eq=0.0) == {"c4": (500.0, False)}
    assert charged({"c4": 100}, close=None) == charged({"c4": 100}, close=float("nan")) == {"c4": (None, False)}
    # the holdings cancel out, across the account or inside one book: every book with the name is held
    assert charged({"c4": 30, "cef": -30}, net=0) == {"c4": (None, False), "cef": (None, False)}
    assert charged({"c4": 100, "events/a": 30, "events/b": -30}) == {"c4": (None, False), "events": (None, False)}


def test_the_last_order_is_charged_whole_to_a_holder_and_each_trader_pays_for_its_own():
    """10 shares show at $1; the account holds 100 (c4 120, events -20)."""
    def charged(order, books, sleeves=None, net=100, **entry):
        held = {"X": {"ledger": net, "gap": "-10", "quarantined": False, **entry,
                      **({} if "announced" in entry else {"last_order": {"session": "2026-11-27", "order": order, "books": books}})}}
        got = hold_one.book_errors(held, {k: {"shares": {"X": q}} for k, q in (sleeves or {"c4": 120, "events/a": -20}).items()},
                                   {"X": 1.0}, {b: 1e6 for b in ("cef", "c4", "events")})["X"]
        return {b: e["charged_shares"] for b, e in got.items()}
    assert charged(0, {}) == {"c4": 12.0, "events": 2.0}
    assert charged(60, {"cef": 60}) == {"c4": 84.0, "events": 14.0, "cef": 70.0}      # cef sold out; c4's payment can hide under it
    assert charged(10, {"c4": 30, "events": 20}) == {"c4": 40.0, "events": 30.0}      # opposite ways: each its own, not the net 10
    assert charged(10, {"c4": 1, "events": 11}) == {"c4": 24.0, "events": 21.0}       # the larger of the two charges
    assert charged(0, {"c4": 20, "events": 20}) == {"c4": 12.0, "events": 2.0}        # all crossed inside: nothing was sent
    assert charged(5, {"cef": 5}, {"c4": 30, "events/a": -30}, 0) == {"c4": None, "events": None, "cef": 15.0}
    assert charged(5, {"c4": 5}, {"c4": 30, "events/a": -30}, 0) == {"c4": None, "events": None}       # still not worked out
    # An announced payment is charged what shows: its range bounds what a second fill can hide.
    assert charged(None, None, announced={"amount": "1"}) == {"c4": 12.0, "events": 2.0}
    with pytest.raises(KeyError, match="last_order"):                                 # a caller that never looked
        hold_one.book_errors({"X": {"ledger": 5, "gap": "1", "quarantined": False}}, {"c4": {"shares": {"X": 5}}}, {"X": 1.0}, {})
    # Every size from 0 to 70, both ways, at both sizes of STK's payment: never within a $100,000 book's limit.
    for paid, px in ((63.966, 39.09), (48.7224, 51.32)):
        for n in range(-70, 71):
            e = _errors({"STK": (-189 + n, str(round(n - paid, 4)))}, {"c4": {"STK": -192 + n}, "events/a": {"STK": 3}}, {"STK": px},
                        last={"session": DAY, "order": abs(n), "books": {"c4": abs(n)}})["STK"]["c4"]
            assert not e["within"] and e["equity_error_usd"] >= paid * px - 0.01


def test_the_bound_is_on_the_total_of_every_name_held_apart_in_a_book():
    """$130 and $140 on $100,000 are 0.13% and 0.14%: inside the bound alone, and 0.27% together."""
    sleeves = {"c4": {"X": 50, "Y": -50}, "events/a": {"Y": -10}}
    one = _errors({"X": (50, "1.3")}, sleeves, {"X": 100.0})
    assert one["X"]["c4"]["within"] and one["X"]["c4"]["book_error_usd"] == 130.0
    two = _errors({"X": (50, "1.3"), "Y": (-60, "-1.4")}, sleeves, {"X": 100.0, "Y": 100.0})
    for s in ("X", "Y"):                       # the opposite sign takes nothing off, and both names say so
        e = two[s]["c4"]
        assert not e["within"] and e["book_error_usd"] == 270.0 and e["of_equity"] == 0.0027 and e["names"] == ["X", "Y"]
        assert "$270.00, 0.270% of $100,000 (X $130.00, Y $140.00)" in e["why"]
    assert (two["X"]["c4"]["equity_error_usd"], two["Y"]["c4"]["equity_error_usd"]) == (130.0, 140.0)
    assert two["Y"]["events"]["within"] and two["Y"]["events"]["names"] == ["Y"]
    # a name no slug holds any more adds nothing, priced or not, however large its payment
    three = _errors({"X": (50, "1.3"), "Z": (0, "900.5")}, sleeves, {"X": 100.0})
    assert three["Z"] == {} and three["X"]["c4"]["within"] and three["X"]["c4"]["names"] == ["X"]
    # one name that cannot be priced leaves the whole book's error unknown
    blind = _errors({"X": (50, "1.3"), "Y": (-60, "-1.4")}, sleeves, {"X": 100.0})
    assert not blind["X"]["c4"]["within"] and "no usable close for Y" in blind["X"]["c4"]["why"]
    assert hold_one.books_out({s: {"books": b} for s, b in two.items()}) == {"c4": two["X"]["c4"]["why"]}


def test_a_name_whose_close_cannot_be_read_holds_the_book(tmp_path):
    """No plan and no vendor prices TY, so what its fraction is worth is unknown: events is held."""
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    mk.daily.pop("TY")
    unpriced = {s: c for s, c in CLOSES.items() if s != "TY"}
    F.write_core_plan(st["cef"], "cef", S, A, {"PDI": 100, "NAD": -50}, {"PDI": 80}, unpriced)
    F.write_core_plan(st["c4"], "c4", S, A, {"MHD": 30, "STK": -192}, {"STK": -192}, unpriced)
    F.write_events_plan(st["events"], S, A, {"cef_exdate_after": {"STK": 3, "IWM": -10}, "pead_small_long": {"IWM": -5}},
                        {}, unpriced)
    assert run.send(d) == 0, out.getvalue()
    assert went(w) == WHOLE_DAY - {("TY", "SELL", 2), ("IWM", "SELL", 15)}
    assert "not measured (no usable close for TY)" in sent(st)["books"]["events"]["why"]


@pytest.mark.parametrize("kind", ["PriceError", "AlpacaError", "OSError"])
def test_hold_a_price_request_that_fails_for_the_held_name_holds_its_book_and_not_the_send(tmp_path, kind):
    """The price is wanted only to judge the held name, so its failure may not end the send for every book."""
    from quantt.broker.alpaca import AlpacaError
    from quantt.sleeves.prices import PriceError
    err = {"PriceError": PriceError, "AlpacaError": AlpacaError, "OSError": OSError}[kind]
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    unpriced = {s: c for s, c in CLOSES.items() if s != "TY"}
    F.write_events_plan(st["events"], S, A, {"cef_exdate_after": {"STK": 3, "IWM": -10}, "pead_small_long": {"IWM": -5}},
                        {}, unpriced)
    for b, tg, cur in (("cef", {"PDI": 100, "NAD": -50}, {"PDI": 80}), ("c4", {"MHD": 30, "STK": -192}, {"STK": -192})):
        F.write_core_plan(st[b], b, S, A, tg, cur, unpriced)

    def fails(symbols, day, utcnow):
        raise err("the vendor did not answer")
    mk.daily_closes = fails
    assert run.send(d) == 0, out.getvalue()
    assert went(w) == WHOLE_DAY - {("TY", "SELL", 2), ("IWM", "SELL", 15)}
    assert "no usable close for TY" in sent(st)["books"]["events"]["why"]
    assert "the vendor did not answer" in sent(st)["hold_one_name"]["held"]["TY"]["close_error"]


def settings(tmp_path, text):
    p = tmp_path / "ibkr_twin.json"
    p.write_text(text)
    return p


def test_the_switch_ships_on_as_ruled_and_reads_only_true_or_false(tmp_path):
    """On by the team lead's ruling of 2026-12-24 (docs/SYSTEM.md section 5); absent is still off."""
    assert config.load().hold_one_name is True
    base = {"bp_fit_fraction": 0.97, "nlv_report_only": True}
    assert config.load(settings(tmp_path, json.dumps(base))).hold_one_name is False
    for v in (True, False):
        assert config.load(settings(tmp_path, json.dumps({**base, "hold_one_name": v}))).hold_one_name is v
    for bad in ("true", "false", "on", 1, 0, None, [], {}, {"on": True}):
        with pytest.raises(config.ConfigError, match="hold_one_name"):
            config.load(settings(tmp_path, json.dumps({**base, "hold_one_name": bad})))
    twice = json.dumps(base)[:-1] + ', "hold_one_name": false, "hold_one_name": true}'
    for text in (twice, "", "{", "[]"):
        with pytest.raises(config.ConfigError):
            config.load(settings(tmp_path, text))
    with pytest.raises(config.ConfigError):
        config.load(tmp_path / "absent.json")


def test_a_malformed_switch_starts_no_phase(tmp_path, monkeypatch):
    """run.Deps reads the settings before any phase, so nothing connects and nothing is sent."""
    p = settings(tmp_path, json.dumps({"bp_fit_fraction": 0.97, "nlv_report_only": True, "hold_one_name": "true"}))
    monkeypatch.setattr(config, "load", lambda path=p, _load=config.load: _load(path))
    with pytest.raises(config.ConfigError, match="'true' is not true or false"):
        world_and_books(tmp_path)


def test_turning_the_switch_off_clears_the_line_it_left(tmp_path):
    st, w, mk, d, out = account(tmp_path, TY=7.3443)
    assert run.probe(d) == 0 and status(st)["hold_one_name"]["symbols"]
    d.cfg = dataclasses.replace(d.cfg, hold_one_name=False)
    w.positions["TY"] = 6
    assert run.probe(d) == 0
    assert status(st)["hold_one_name"]["switch"] == "off" and status(st)["hold_one_name"]["symbols"] == {}


def test_the_recorded_extra_that_changed_is_not_held_by_this_rule(tmp_path, _no_residues):
    st, w, mk, d, out = account(tmp_path, TY=7.5)
    write_extra(_no_residues, {"TY": extra("1.3443")})
    assert run.send(d) == run.EXIT_REFUSED and [r["gate"] for r in sent(st)["refusals"]] == ["residues"]
    write_extra(_no_residues, {"TY": extra("1.5")})
    w.positions["STK"] = -189.5                                            # a recorded name is not the one name
    assert run.send(d) == 0 and set(sent(st)["hold_one_name"]["held"]) == {"STK"}
    assert residues.load_stock_distributions()["TY"]["shares"] == Decimal("1.5")
