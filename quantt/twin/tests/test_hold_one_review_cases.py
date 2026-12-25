"""What a reviewer of the hold rule asks about first (quantt/twin/hold_one.py): two days, each run from the morning's
probe to the board, and the morning's alarm by itself. On fakes with made-up counts. Every other case is in
test_hold_one.py.

ALL RUN WITH THE SWITCH ON WHATEVER ops/twin/ibkr_twin.json SAYS: `account` sets it in the settings it hands the twin.
So they test the same thing on the commit that ships it off and on one that turns it on."""
from __future__ import annotations

import datetime as dt
import io
import json

import pytest

from ops import health_board
from ops import record_stock_distribution as recorder
from ops.tests import test_health_board as B
from quantt.twin import run, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_hold_one import (CLOSES, DAY, MON, ROYCE, S, account, close, monday, morning_after, past, plans,
                                             royce, sent, went)
from quantt.twin.tests.test_residues import extra, write_extra

TUE, WED, THU = dt.date(2026, 12, 1), dt.date(2026, 12, 2), dt.date(2026, 12, 3)


def board(st):
    """The twin's lines of the health board, on what the twin last wrote."""
    return B.board(B.t(B.D1, 9), status=json.dumps({**json.loads(B._q_status({})), **run.status.read(st["twin"])}))["twin"]


def books(r):
    return {n: b["status"] for n, b in r["books"].items()}


@pytest.mark.parametrize("issued_at, again", [(39.09, 60), (39.09, 63), (51.32, 47), (51.32, 48)])
def test_case_1_STK_the_last_order_filled_twice_and_the_payment_nearly_cancels_it_on_three_mornings(
        tmp_path, _no_residues, issued_at, again):
    """C4 bought back `again` STK, IBKR filled that order twice, and a payment nobody listed adds about as many shares
    to the short. What shows is 0.7 to 4 shares, under 0.25% of C4, and C4 traded (review of 2026-12-24). Now its last
    order counts as well: on each of three mornings C4 is held, the core and events trade, and the board fails.

    Recording what shows is no way out: the recorder refuses it, because it is not the payment's size. With the payment
    itself recorded the second fill stands alone, and every book is refused; once the ledger has it, all trade."""
    paid = round(189 * 13.2298 / issued_at, 4)                             # shares, on the 189 short at the ex-date
    st, w, mk, d, out = account(tmp_path)
    past(st, "2026-11-20", STK=-189)
    plans(st, c4_stk=-192 + again)
    assert run.send(d) == 0 and ("STK", "BUY", again) in went(w), out.getvalue()
    close(w, mk, d)
    assert verify.verify(d) == 0, d.out.getvalue()
    w.executions = []
    w.positions["STK"] = round(w.positions["STK"] + again - paid, 4)       # the second fill, and the payment
    shows = round(paid - again, 4)
    assert 0 < shows * CLOSES["STK"] < 0.0025 * 100_000                    # alone, it would hold no book
    n = monday(st, mk, d, w, c4_stk=-192 + again)
    for day, asof, cef in ((MON, S, 110), (TUE, MON, 120), (WED, TUE, 130)):
        if day != MON:
            n = morning_after(st, mk, d, w, day, asof, cef, -199 + again)  # C4 wants to sell 7 STK
        assert run.probe(d) == 0 and "PROBE HELD BACK UNEXPLAINED STK" in d.out.getvalue(), d.out.getvalue()
        assert board(st)["held_name"]["verdict"] == "FAIL"
        assert run.send(d) == 0 and went(w, n) == {("PDI", "BUY", 10)}, d.out.getvalue()
        r = sent(st, day.isoformat())
        assert books(r) == {"cef": "decided", "c4": "hold", "events": "decided"}
        c4 = r["hold_one_name"]["held"]["STK"]["books"]["c4"]          # events is 3 long, so a little over the whole
        assert c4["charged_shares"] == pytest.approx((shows + again) * (192 - again) / (189 - again), abs=0.001)
        assert f"its last order, {again} on {DAY}, counted as filled twice" in r["books"]["c4"]["why"]
        line = board(st)["held_name"]
        assert line["verdict"] == "FAIL" and "STK UNEXPLAINED, look at it TODAY" in line["text"]
        assert "books held: c4" in line["text"]

    ledger, ibkr = -189 + again, w.positions["STK"]
    n = morning_after(st, mk, d, w, THU, WED, 140, -199 + again)
    record = ["--symbol", "STK", "--ibkr", str(ibkr), "--ledger", str(ledger), "--shares", str(round(ibkr - ledger, 4)),
              "--held", "-189", "--amount", "13.2298", "--price", str(issued_at), "--since", "2026-11-30", "--slug", "c4",
              "--action", "a test", "--ruling", "a test"]
    before = _no_residues.read_text()
    assert recorder.main(record, _no_residues) == 2 and _no_residues.read_text() == before
    write_extra(_no_residues, {"STK": extra(str(-paid))})
    assert run.send(d) == run.EXIT_REFUSED and len(w.placed) == n
    assert f"STK: {ledger:+d}, {ledger + again:+d}" in sent(st, THU.isoformat())["refusals"][0]["detail"]
    assert run.probe(d) == 1 and board(st)["positions"]["verdict"] == "FAIL" and "STK" in board(st)["positions"]["text"]
    led = json.loads((st["twin"] / "ledger.json").read_text())
    led["sleeves"]["c4"]["shares"]["STK"] += again
    (st["twin"] / "ledger.json").write_text(json.dumps(led))
    d.out = io.StringIO()
    assert run.probe(d) == 0 and run.send(d) == 0, d.out.getvalue()
    assert books(sent(st, THU.isoformat())) == {"cef": "decided", "c4": "decided", "events": "decided"}
    assert board(st)["positions"]["verdict"] == "PASS" and board(st).get("held_name", {"verdict": "PASS"})["verdict"] == "PASS"


@pytest.mark.parametrize("ty, corrected, gate, says", [
    (7.7443, "1.7443", "residues", "stock distribution TY: IBKR holds 7.7443"),              # 0.4 more than the record
    (8.3443, "2.3443", "ledger", "TY: +6, +7")])                                             # a whole share more
def test_case_2_RVT_RMT_and_TY_on_one_day_and_TY_differs_from_its_record_so_every_book_stops(
        tmp_path, _no_residues, ty, corrected, gate, says):
    """RVT and RMT arrive as announced. TY, whose 1.3443 is recorded, shows more than that, and nothing says why.

    THE EXPECTED RESULT IS THAT EVERY BOOK STOPS, the core, C4 and events alike, with the switch on. A stock with a
    record is never held by the rule, so a second difference in it stops every book until its record is corrected. All
    three stocks are named hours before, by the probe and on the board; the send's own refusal names TY, the one that
    stops the books.
    ONCE TY'S RECORD IS CORRECTED every book trades, RVT and RMT still unrecorded, and no order goes in any of the
    three, though events' plan sells a TY."""
    write_extra(_no_residues, {"TY": extra("1.3443")})
    st, w, mk, d, out = account(tmp_path, **ROYCE, TY=ty)
    royce(st)
    d.out = io.StringIO()
    assert run.probe(d) == 1
    named = {x.split("LEDGER " if "OFF THE LEDGER" in x else "ANNOUNCED ")[1].split(":")[0]
             for x in d.out.getvalue().splitlines() if x.startswith(("PROBE OFF THE LEDGER ", "PROBE HELD BACK "))}
    assert named == {"RVT", "RMT", "TY"}, d.out.getvalue()
    only = "TY ALREADY HAS A RECORD in residues.json: once this is explained, correct that entry and add no new one"
    assert only in d.out.getvalue() and d.out.getvalue().count("ALREADY HAS A RECORD") == 1
    assert only.replace("this is ", "") in board(st)["positions"]["text"]
    lines = [x for k, x in board(st).items() if k in ("positions", "held_name")]
    assert all(x["verdict"] == "FAIL" for x in lines) and all(s in " ".join(x["text"] for x in lines) for s in named)
    d.out = io.StringIO()
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    r = sent(st)
    assert [x["gate"] for x in r["refusals"]] == [gate] and says in r["refusals"][0]["detail"]
    assert "TY" not in (r.get("hold_one_name") or {}).get("held", {})

    write_extra(_no_residues, {"TY": extra(corrected)})
    d.out = io.StringIO()
    assert run.probe(d) == 0, d.out.getvalue()
    assert run.send(d) == 0 and went(w) == {("PDI", "BUY", 20), ("NAD", "SELL", 50), ("MHD", "BUY", 30), ("IWM", "SELL", 15)}
    r = sent(st)
    assert books(r) == {"cef": "decided", "c4": "decided", "events": "decided"}
    assert set(r["hold_one_name"]["held"]) == {"RVT", "RMT"} and r["stock_distributions"] == {"TY": corrected}
    line = board(st)["held_name"]
    assert line["verdict"] == "FAIL" and "RVT ANNOUNCED" in line["text"] and "RMT ANNOUNCED" in line["text"]


@pytest.mark.parametrize("shown, mark", [({"TY": 7.3443}, "TY UNEXPLAINED, look at it TODAY"),
                                         ({"RVT": ROYCE["RVT"]}, "RVT ANNOUNCED"), ({}, None)])
def test_case_3_the_morning_alarm_a_real_probe_exits_0_and_the_board_fails_naming_the_stock(tmp_path, shown, mark):
    """One name held at 09:00, or none. The probe exits 0 with a name held, because the send will trade the others, so
    its unit looks well and the comparison with the ledger, which leaves held names out, passes. The board's line
    `held_name` is then the only alarm before the send. The board reads the very file the probe wrote."""
    st, w, mk, d, out = account(tmp_path, **shown)
    royce(st)
    mk.now = F.et(2026, 11, 27, 9, 0, 5)
    assert run.probe(d) == 0, out.getvalue()
    wrote = (st["twin"] / "status.json").read_text()
    twin = health_board.build(B.reply(status=wrote, plans=B.ALL_PLANS, eods=B.ALL_EOD, twin_verify=B.verify()), B.t(S, 9, 5),
                              dt.date(2026, 11, 25), S)["twin"]
    line = twin["held_name"]
    assert "(probe of 2026-11-27, switch on)" in line["text"] and twin["positions"]["verdict"] == "PASS"
    if mark is None:
        assert line["verdict"] == "PASS" and "nothing held back" in line["text"]
    else:
        assert line["verdict"] == "FAIL" and mark in line["text"] and "docs/RUNBOOK.md 9.7" in line["text"]
        assert "books judged at the send" in line["text"]                  # the probe judges no book, and says so
        assert ("At the send a book sends nothing when the names held in it could put its equity out by more than the "
                "limit of 0.25%, and the others trade") in line["text"]
    assert not w.placed


def test_case_4_STK_paid_more_than_the_limit_allows_and_the_words_a_person_reads(tmp_path):
    """The whole payment on the 189 short, 2.5% of C4. The probe names the stock and the limit; after the send its own
    line and the board's name the book held, the limit as the reason, and the books this does not stop."""
    st, w, mk, d, out = account(tmp_path, STK=-252.9663)
    d.out = io.StringIO()
    assert run.probe(d) == 0
    said = next(x for x in d.out.getvalue().splitlines() if x.startswith("PROBE HELD BACK UNEXPLAINED STK: IBKR shows"))
    assert ("the send judges which books are held: one whose equity the names held in it could put out by more than "
            "0.25% sends nothing, and the others trade") in said
    d.out = io.StringIO()
    assert run.send(d) == 0 and books(sent(st)) == {"cef": "decided", "c4": "hold", "events": "decided"}
    said = next(x for x in d.out.getvalue().splitlines() if "HELD BACK UNEXPLAINED STK" in x)
    assert ("c4 is held too: its equity could be out by $2,540.13, 2.540% of $100,000 (STK $2,540.13), over the limit "
            "of 0.25%; no other book is held for it") in said
    line = board(st)["held_name"]
    assert line["verdict"] == "FAIL" and "STK UNEXPLAINED, look at it TODAY" in line["text"]
    assert "books held: c4" in line["text"]
    assert ("c4 sends nothing because the names held in it could put its equity out by more than the limit of 0.25%, or "
            "by how much cannot be worked out; this does not stop cef, events") in line["text"]
