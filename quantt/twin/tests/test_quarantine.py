"""The raw IBKR read, corporate actions read before the booking, and the quarantine (team lead
2026-12-03, "implement these"), on fakes. The first test replays the session of 2026-12-02 in the
fixture's calendar: IBKR listed PBT twice (the trust's old contract, where the twin's buy landed, and
the new one) beside the escrow unit PBT.ESC. Before this change the verify's read raised on the two
rows, saved nothing, and the whole account went unbooked; that test fails on 7c8ad6a.

The fakes are synthetic: these tests are about the twin's code, never about the market. The shape of
the replay (two rows under one ticker, the old conId 10931, the residue at -119, Alpaca's
reorganization e08d3698 effective the day before it was processed) is from ops/twin/residues.json and
the ops tab's account of the evening, not from a fetched IBKR record. Its dates (effective 2026-12-01,
processed 2026-12-02) are moved to the fixture's session (11-26 and 11-27), keeping that relation.
Whether Alpaca's feed lists such a row by the evening of its process date is not measured [U]; if
it does not, the name is held as unexplained (a FAIL for a person) and the rest still books, which
`test_one_unexplained_name_is_quarantined_and_flagged_and_the_rest_books` covers. Neither Alpaca source
lists a pending reorganization ahead of it (the ops tab, 2026-12-03 [V]): the feed explains a
broken name after the fact here, and cannot screen one before a trade."""
from __future__ import annotations

import datetime as dt
import io
import json

import pytest

from quantt.twin import quarantine, run, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_send import S, armed, world_and_books
from quantt.twin.tests.test_verify import FILLS

DAY = "2026-11-27"
MON = dt.date(2026, 11, 30)
PBT_CA = {"id": "e08d3698-b06e-4538-a069-0947dbce194c", "type": "reorganization",
          "date": dt.date(2026, 11, 26), "date_field": "effective_date", "process_date": dt.date(2026, 11, 27),
          "parties": [("PBT", "subject"), ("PBT", "allocated")]}


def residue(path, sym, q):
    path.write_text(json.dumps({"residues": {sym: {"shares": q, "since": DAY, "slug": "legacy",
                                                   "corporate_action": "test", "ruling": "test"}}}))


def vjson(st, day=DAY):
    return json.loads((st["twin"] / day / "verify.json").read_text())


def ledger_totals(st):
    led = json.loads((st["twin"] / "ledger.json").read_text())
    out = {}
    for sl in led["sleeves"].values():
        for s, q in sl["shares"].items():
            out[s] = out.get(s, 0) + q
    return {s: q for s, q in out.items() if q}


def pbt_evening(tmp_path, _no_residues):
    """The send of the fixture's session with a legacy short of 119 PBT, which the plan buys back;
    then the reorganization: the buy lands on the OLD contract's row, the new contract's row shows
    the short, and the escrow unit appears."""
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10, "PBT": -119})
    mk.daily["PBT"] = 2.5
    mk.prints["PBT"] = 2.5
    armed(st)
    assert run.send(d) == 0, out.getvalue()
    assert ("PBT", "BUY", 119) in {(s, o.action, o.totalQuantity) for _, s, o in w.placed}
    w.fill_all_at({**FILLS, "PBT": 2.5}, F.et(2026, 11, 27, 12, 59, 50))
    assert "PBT" not in w.positions                      # -119 + 119
    w.positions["PBT"] = -119                            # the new contract
    w.extra_position_rows = [("PBT", 119, 10931)]        # the old one, with the buy on it
    w.positions["PBT.ESC"] = -119
    residue(_no_residues, "PBT.ESC", -119)
    mk.ca_events = [PBT_CA]
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    return st, w, mk, d, out


def monday(st, mk, d, hm=(15, 30, 5)):
    # cef buys 10 more PDI, so the session STARTS and its verify reconciles (a session with nothing to
    # send is recorded without reading IBKR, and a quarantine is neither judged nor released there)
    F.write_core_plan(st["cef"], "cef", MON, S, {"PDI": 110, "NAD": -50}, {"PDI": 100, "NAD": -50},
                      {"PDI": 19.9, "NAD": 12.1})
    F.write_core_plan(st["c4"], "c4", MON, S, {"MHD": 30, "NAD": 20}, {}, {"MHD": 11.0, "NAD": 12.1})
    F.write_events_plan(st["events"], MON, S, {"specdiv_wait": {"IWM": -10, "PDI": 5},
                                               "pead_small_long": {"IWM": -5}}, {}, {"IWM": 229.0, "PDI": 19.9})
    mk.now = F.et(2026, 11, 30, *hm)
    d.out = io.StringIO()


# -- the replay of 2026-12-02 ----------------------------------------------------------------------------

def test_replay_2026_12_02_two_pbt_rows_quarantine_pbt_and_book_everything_else(tmp_path, _no_residues):
    st, w, mk, d, out = pbt_evening(tmp_path, _no_residues)
    assert verify.verify(d) == 0, out.getvalue()
    day = st["twin"] / DAY
    raw = json.loads((day / verify.RAW_FILE).read_text())
    assert sorted((r["local_symbol"], r["position"]) for r in raw["positions"] if r["local_symbol"] == "PBT") \
        == [("PBT", -119.0), ("PBT", 119.0)]
    assert 10931 in {r["con_id"] for r in raw["positions"]}
    v = vjson(st)
    assert v["ok"] and v["ledger_applied"], v["reason"]
    q = v["quarantine"]
    assert q["held"] == ["PBT"] and q["new"]["PBT"]["explained_by"] == [PBT_CA["id"]] and not q["unexplained"]
    assert [(e["side"], e["qty"]) for e in q["new"]["PBT"]["held_back_executions"]] == [("buy", 119)]
    assert q["new"]["PBT"]["raw_read"] == f"{DAY}/{verify.RAW_FILE}"
    tot = ledger_totals(st)
    assert tot["PBT"] == -119                             # the buy is held back, not booked
    assert "OLD" not in tot and tot["PDI"] == 105 and tot["MHD"] == 30   # the rest booked (cef 100 + events 5)
    assert "PBT" in v["reason"] and "quarantined" in v["reason"]
    assert set(quarantine.load(st["twin"])) == {"PBT"}
    assert not (day / verify.UNBOOKED_FILE).exists()


def test_the_next_session_sends_nothing_in_the_quarantined_name_even_on_two_rows_then_waits_for_a_person(
        tmp_path, _no_residues):
    """The old row and the buy on it are gone the next morning, IBKR is back at the ledger's -119,
    and the buy-back's cost was paid: released, the buy would be dropped unbooked (release check of
    95651d2). It stays for a person. Fails on 95651d2, which releases it."""
    st, w, mk, d, out = pbt_evening(tmp_path, _no_residues)
    assert verify.verify(d) == 0, out.getvalue()
    n_before = len(w.placed)
    monday(st, mk, d)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    rec_ = run.latest_send_record(st["twin"] / MON.isoformat())
    assert not rec_["refusals"], rec_["refusals"]
    assert "PBT" in rec_["quarantine"]
    assert all(s != "PBT" for _, s, _ in w.placed[n_before:])
    # overnight IBKR settles the event: the old row and the buy on it are gone, not converted
    w.fill_all_at(FILLS, F.et(2026, 11, 30, 15, 59, 50))
    w.extra_position_rows = []
    mk.now = F.et(2026, 11, 30, 17, 45, 5)
    d.out = io.StringIO()
    assert verify.verify(d) == 1, d.out.getvalue()
    v = vjson(st, MON.isoformat())
    assert v["ledger_applied"] and not v["ok"] and "PBT" in v["quarantine"]["kept"]
    assert not v["quarantine"]["released"]
    assert any("never booked" in f and "raw read" in f for f in v["fails"]), v["fails"]
    assert set(quarantine.load(st["twin"])) == {"PBT"} and ledger_totals(st)["PBT"] == -119


def test_a_name_is_released_only_when_ibkr_is_back_at_the_ledger_and_nothing_was_held_back():
    """quarantine.decide on its own (release check of 95651d2, scenario A): MHD, 30 in the ledger, a
    buy of 30 held back, then a 1:2 reverse split. IBKR shows 30, the ledger's figure, and the buy's
    cost was paid: it is kept for a person. With nothing held back, the same reading releases it."""
    buy = {"side": "buy", "qty": 30, "price": 11.02}
    common = dict(disagree={}, conflicts={}, pos={"MHD": 30}, totals={"MHD": 30}, actions=[],
                  actions_error=None, start=dt.date(2026, 11, 27), F=MON)
    q = quarantine.decide(held={"MHD": {"since": DAY, "parties": [], "held_back_executions": [buy]}}, **common)
    assert q["released"] == {} and "never booked" in q["keep"]["MHD"]["note"] and not q["refuse"]
    q = quarantine.decide(held={"MHD": {"since": DAY, "parties": [], "held_back_executions": []}}, **common)
    assert list(q["released"]) == ["MHD"] and q["keep"] == {}


def test_a_since_that_is_not_a_date_is_a_named_refusal(tmp_path):
    (tmp_path / quarantine.QUARANTINE_FILE).write_text(json.dumps({"symbols": {"MHD": {"since": "soon", "parties": []}}}))
    with pytest.raises(quarantine.QuarantineError, match="not a date"):
        quarantine.load(tmp_path)


def test_a_quarantined_name_whose_held_back_buy_stood_stays_quarantined_and_fails_for_a_person(
        tmp_path, _no_residues):
    st, w, mk, d, out = pbt_evening(tmp_path, _no_residues)
    assert verify.verify(d) == 0
    monday(st, mk, d)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 30, 15, 59, 50))
    w.extra_position_rows = []
    del w.positions["PBT"]                                # the buy stood: -119 + 119 = 0 on the new contract
    mk.now = F.et(2026, 11, 30, 17, 45, 5)
    d.out = io.StringIO()
    assert verify.verify(d) == 1
    v = vjson(st, MON.isoformat())
    assert v["ledger_applied"] and not v["ok"] and "PBT" in v["quarantine"]["kept"]
    assert any("stood" in f and "raw read" in f for f in v["fails"])
    assert set(quarantine.load(st["twin"])) == {"PBT"} and ledger_totals(st)["PBT"] == -119


# -- what is and is not quarantined -----------------------------------------------------------------------

def sent_filled(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    armed(st)
    assert run.send(d) == 0, out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 27, 12, 59, 50))
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    return st, w, mk, d, out


def test_one_unexplained_name_is_quarantined_and_flagged_and_the_rest_books(tmp_path):
    st, w, mk, d, out = sent_filled(tmp_path)
    w.positions["MHD"] += 1                               # one stray share, no corporate action
    assert verify.verify(d) == 1
    v = vjson(st)
    assert v["ledger_applied"] and not v["ok"]
    assert v["quarantine"]["unexplained"] == ["MHD"]
    assert any("QUARANTINED, no corporate action explains it: MHD" in f for f in v["fails"])
    tot = ledger_totals(st)
    assert "MHD" not in tot and tot["PDI"] == 105        # MHD's buy held back; the rest booked
    assert (q := quarantine.load(st["twin"]))["MHD"]["unexplained"]
    assert [x["qty"] for x in q["MHD"]["held_back_executions"]] == [30]


def test_two_unexplained_names_still_refuse_and_book_nothing(tmp_path):
    st, w, mk, d, out = sent_filled(tmp_path)
    w.positions["MHD"] += 1
    w.positions["PDI"] += 1
    assert verify.verify(d) == 1
    v = vjson(st)
    assert not v["ledger_applied"]
    assert any("2 names disagree" in p for p in v["problems"])
    assert any(p.startswith("MHD: IBKR holds") for p in v["problems"])
    assert quarantine.load(st["twin"]) == {}


def test_a_corporate_action_outside_the_window_explains_nothing(tmp_path, _no_residues):
    st, w, mk, d, out = pbt_evening(tmp_path, _no_residues)
    mk.ca_events = [dict(PBT_CA, date=dt.date(2026, 11, 2), process_date=dt.date(2026, 11, 3))]
    assert verify.verify(d) == 1
    v = vjson(st)
    assert v["ledger_applied"] and v["quarantine"]["unexplained"] == ["PBT"]


def test_a_feed_that_cannot_be_read_explains_nothing_and_says_so(tmp_path, _no_residues):
    st, w, mk, d, out = pbt_evening(tmp_path, _no_residues)

    def broken(*a, **kw):
        raise RuntimeError("alpaca down (stub)")
    mk.corporate_actions = broken
    assert verify.verify(d) == 1
    v = vjson(st)
    assert v["quarantine"]["unexplained"] == ["PBT"]
    assert "alpaca down" in v["quarantine"]["corporate_actions_error"]
    assert "alpaca down" in quarantine.load(st["twin"])["PBT"]["unexplained"]


def test_the_send_refuses_two_rows_under_a_name_that_is_not_quarantined(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    w.extra_position_rows = [("OLD", 3, 10931)]
    armed(st)
    assert run.send(d) == run.EXIT_REFUSED
    assert not w.placed
    rec_ = run.latest_send_record(st["twin"] / DAY)
    assert rec_["refusals"][0]["gate"] == "ibkr_read" and "two position rows for OLD" in rec_["refusals"][0]["detail"]


def test_a_malformed_quarantine_file_refuses_the_send(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    (st["twin"] / quarantine.QUARANTINE_FILE).write_text(json.dumps({"symbols": {"OLD": {"why": "no since"}}}))
    armed(st)
    assert run.send(d) == run.EXIT_REFUSED and not w.placed
    assert run.latest_send_record(st["twin"] / DAY)["refusals"][0]["gate"] == "quarantine"


# -- the raw read ----------------------------------------------------------------------------------------

def test_the_raw_rows_are_saved_before_any_check_and_a_later_run_books_from_them(tmp_path, monkeypatch):
    """A parser that refuses the read on the day (here: forced) must not cost the data. The next
    morning IBKR is not even reachable, and the session is booked from the saved rows."""
    from quantt.broker import ibkr
    st, w, mk, d, out = sent_filled(tmp_path)
    real = ibkr.position_rows

    def refuses(rows):
        raise ibkr.UnexpectedReply("a row this parser cannot read (stub)")
    monkeypatch.setattr(ibkr, "position_rows", refuses)
    assert verify.verify(d) == 1                          # PENDING
    day = st["twin"] / DAY
    assert (day / verify.RAW_FILE).exists() and (day / verify.REST_FILE).exists()
    assert not (day / verify.READ_FILE).exists() and not (day / "verify.json").exists()
    monkeypatch.setattr(ibkr, "position_rows", real)      # the parser is fixed
    w.reachable = False
    w.executions = []                                     # and IBKR has forgotten the day
    mk.now = F.et(2026, 11, 30, 9, 0)
    d.out = io.StringIO()
    assert verify.verify(d) == 0, d.out.getvalue()          # the catch-up books the 27th
    v = vjson(st)
    assert v["ledger_applied"] and v["ibkr_read"].startswith("from the raw rows saved")
    assert ledger_totals(st)["MHD"] == 30


def test_a_failed_account_read_keeps_the_raw_rows_and_says_where(tmp_path, monkeypatch):
    from quantt.broker import ibkr
    st, w, mk, d, out = sent_filled(tmp_path)

    def summary_fails(self):
        raise ibkr.UnexpectedReply("account summary (stub)")
    monkeypatch.setattr(ibkr.IBKRClient, "account_summary", summary_fails)
    d.out = io.StringIO()
    assert verify.verify(d) == 1
    day = st["twin"] / DAY
    assert (day / verify.RAW_FILE).exists() and not (day / verify.REST_FILE).exists()
    assert "saved in ibkr_raw.json" in d.out.getvalue()


# -- the replay of 2026-11-30 (E-2026-11-30-67) ------------------------------------------------------------

def test_replay_2026_11_30_split_and_partial_fills_after_the_close_with_no_commission_reports(tmp_path):
    """IBKR paper filled MOC orders from the quote, from 30 s before the close to 4 min 25 s after,
    some in several executions and three in part, and sent no commission report. The verify must
    sum the executions per order, book a partial fill as what filled, and leave the commissions
    UNMEASURED (None, with the count missing), never zero."""
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    armed(st)
    assert run.send(d) == 0, out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 27, 12, 59, 30), split={"NAD": [10, 8], "MHD": [12, 18]},
                  no_reports=True, step=dt.timedelta(seconds=40))
    n_exec = len(w.executions)
    assert max(e.time for e in w.executions) > F.et(2026, 11, 27, 13, 0)      # fills after the close
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    assert verify.verify(d) == 0, out.getvalue()
    v = vjson(st)
    assert v["ok"] and v["ledger_applied"], v["reason"]
    assert v["fills_by_symbol"]["NAD"]["shares"] == -18 and v["fills_by_symbol"]["MHD"]["shares"] == 30
    assert v["commissions"] is None and v["commission_reports_missing"] == n_exec
    tot = ledger_totals(st)
    assert tot["NAD"] == -18 and tot["MHD"] == 30          # what filled, not what was ordered
    raw = json.loads((st["twin"] / DAY / verify.RAW_FILE).read_text())
    assert len(raw["executions"]) == n_exec and all(e["commission_report"]["exec_id"] == "" for e in raw["executions"])


# -- the review of the build (2026-12-03) ---------------------------------------------------------------

def test_a_slug_holding_a_quarantined_name_has_no_measured_pnl(tmp_path, _no_residues):
    st, w, mk, d, out = pbt_evening(tmp_path, _no_residues)
    assert verify.verify(d) == 0
    v = vjson(st)
    assert v["slug_pnl"]["legacy"] is None and v["slug_pnl_unmeasured"] == {"legacy": ["PBT"]}
    assert v["slug_pnl"]["cef"] is not None


def plans_for(st, mk, d, day, asof, pdi, hm=(15, 30, 5)):
    """Every book's plan for `day`; cef moves PDI to `pdi` so the session STARTS and reconciles."""
    F.write_core_plan(st["cef"], "cef", day, asof, {"PDI": pdi, "NAD": -50}, {"PDI": pdi - 10, "NAD": -50},
                      {"PDI": 19.9, "NAD": 12.1})
    F.write_core_plan(st["c4"], "c4", day, asof, {"MHD": 30, "NAD": 20}, {"MHD": 30, "NAD": 20}, {"MHD": 11.0, "NAD": 12.1})
    F.write_events_plan(st["events"], day, asof, {"specdiv_wait": {"IWM": -10, "PDI": 5},
                                                  "pead_small_long": {"IWM": -5}}, {}, {"IWM": 229.0, "PDI": 19.9})
    mk.now = F.et(day.year, day.month, day.day, *hm)
    d.out = io.StringIO()


def test_a_reverse_split_is_held_back_unmarked_and_fails_until_a_person_settles_it(tmp_path):
    """Finding 1: c4 holds 30 MHD; MHD reverse-splits 1:2 on Monday. IBKR shows 15 and the official
    close doubles. Marking the ledger's 30 at the doubled close would be +100% of the position."""
    st, w, mk, d, out = sent_filled(tmp_path)
    assert verify.verify(d) == 0
    plans_for(st, mk, d, MON, S, 110)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 30, 15, 59, 50))
    w.positions["MHD"] = 15
    mk.prints["MHD"] = 22.04
    mk.ca_events = [{"id": "rs1", "type": "reverse_split", "date": MON, "date_field": "ex_date", "process_date": MON,
                     "parties": [("MHD", "subject")]}]
    mk.now = F.et(2026, 11, 30, 17, 45, 5)
    d.out = io.StringIO()
    assert verify.verify(d) == 0, d.out.getvalue()      # expected: named, PASS, MHD held back
    v = vjson(st, MON.isoformat())
    assert v["quarantine"]["new"]["MHD"]["explained_by"] == ["rs1"]
    assert v["slug_pnl"]["c4"] is None and v["slug_pnl_unmeasured"] == {"c4": ["MHD"]}
    tue = dt.date(2026, 12, 1)
    plans_for(st, mk, d, tue, MON, 120)
    before = len(w.placed)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    assert len(w.placed) > before and all(s != "MHD" for _, s, _ in w.placed[before:])    # Tuesday's orders only
    w.fill_all_at(FILLS, F.et(2026, 12, 1, 15, 59, 50))
    mk.now = F.et(2026, 12, 1, 17, 45, 5)
    d.out = io.StringIO()
    assert verify.verify(d) == 1                         # IBKR 15 against the ledger's 30: a person looks
    v = vjson(st, tue.isoformat())
    assert v["ledger_applied"] and any("MHD since 2026-11-30 and not released" in f for f in v["fails"])
    assert v["slug_pnl"]["c4"] is None
    assert json.loads((st["twin"] / "status.json").read_text())["quarantine"]["symbols"]["MHD"]["needs_a_person"]


def test_a_book_holding_a_quarantined_name_is_held_at_the_send_and_the_others_trade(tmp_path):
    """Release check of f6c4a01 (2026-12-04, both reviewers): c4 holds MHD, quarantined after a 1:2
    reverse split. c4's equity marks the ledger's 30 at the doubled close, so nothing c4 sized on it
    may go, even from a books' clone older than this twin, whose decide does not refuse. cef and
    events still trade. Fails on f6c4a01, which sends c4's buy of 10 NAD."""
    st, w, mk, d, out = sent_filled(tmp_path)
    assert verify.verify(d) == 0
    plans_for(st, mk, d, MON, S, 110)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 30, 15, 59, 50))
    w.positions["MHD"] = 15
    mk.prints["MHD"] = 22.04
    mk.ca_events = [{"id": "rs1", "type": "reverse_split", "date": MON, "date_field": "ex_date", "process_date": MON,
                     "parties": [("MHD", "subject")]}]
    mk.now = F.et(2026, 11, 30, 17, 45, 5)
    d.out = io.StringIO()
    assert verify.verify(d) == 0, d.out.getvalue()
    assert set(quarantine.load(st["twin"])) == {"MHD"}
    tue = dt.date(2026, 12, 1)
    plans_for(st, mk, d, tue, MON, 120)                  # cef buys 10 PDI
    F.write_core_plan(st["c4"], "c4", tue, MON, {"MHD": 30, "NAD": 30}, {"MHD": 30, "NAD": 20},
                      {"MHD": 11.0, "NAD": 12.1})       # c4 would buy 10 NAD
    n = len(w.placed)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    sent = {(s, o.action, o.totalQuantity) for _, s, o in w.placed[n:]}
    assert ("PDI", "BUY", 10) in sent, sent
    assert not any(s in ("MHD", "NAD") for s, _, _ in sent), sent
    r = run.latest_send_record(st["twin"] / tue.isoformat())
    assert r["quarantine_holds"] == {"c4": ["MHD"]} and not r["refusals"], r["refusals"]
    assert r["books"]["c4"]["status"] == "hold" and "quarantined MHD" in r["books"]["c4"]["why"]
    assert r["books"]["cef"]["status"] == "decided" and r["books"]["events"]["status"] == "decided"


def test_held_books_follow_the_name_its_parties_and_every_book_for_a_name_no_slug_answers_for():
    def e(*parties):
        return {"since": DAY, "parties": list(parties)}
    led = {"sleeves": {"cef": {"shares": {"PDI": 10}}, "c4": {"shares": {"MHD": 0, "PAR": 3}},
                       "events/a": {"shares": {"PDI": 5}}, "events/b": {"shares": {"PDI": -5}},
                       "legacy": {"shares": {"PBT": -119}}}}
    assert quarantine.held_books(led, {"PDI": e(), "PBT": e()}) == ({"cef": ["PDI"], "events": ["PDI"]}, [])
    assert quarantine.held_books(led, {"SPN": e("PAR")}) == ({"c4": ["SPN"]}, [])   # a spin-off's child
    assert quarantine.held_books(led, {"MHD": e()}) == ({b: ["MHD"] for b in ("c4", "cef", "events")}, ["MHD"])
    assert quarantine.held_books(led, {}) == ({}, [])
    from quantt.twin.books import slug_book                 # the same map as the twin's own
    assert [quarantine._book_of(s) for s in ("cef", "c4", "events/a", "legacy")] == \
        [slug_book(s) for s in ("cef", "c4", "events/a")] + [None]
    with pytest.raises(quarantine.QuarantineError, match="belongs to no book"):
        quarantine.held_books({"sleeves": {"zzz": {"shares": {"PDI": 1}}}}, {"PDI": e()})


def test_an_entry_without_its_parties_is_malformed(tmp_path):
    (tmp_path / quarantine.QUARANTINE_FILE).write_text(json.dumps({"symbols": {"MHD": {"since": DAY}}}))
    with pytest.raises(quarantine.QuarantineError, match="no 'parties' list"):
        quarantine.load(tmp_path)


def spin_off(tmp_path):
    """c4 holds 30 MHD; on Monday MHD spins off SPN, one for two (the quant-reviewer's probe, release
    check of bdf576c). IBKR keeps 30 MHD and adds 15 SPN; MHD's close drops by the child's value."""
    st, w, mk, d, out = sent_filled(tmp_path)
    assert verify.verify(d) == 0
    plans_for(st, mk, d, MON, S, 110)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 30, 15, 59, 50))
    w.positions["SPN"] = 15
    mk.prints["MHD"] = 8.0
    mk.prints["SPN"] = 6.0
    mk.ca_events = [{"id": "spin1", "type": "spin_off", "date": MON, "date_field": "ex_date", "process_date": MON,
                     "parties": [("MHD", "source"), ("SPN", "new")]}]
    mk.now = F.et(2026, 11, 30, 17, 45, 5)
    d.out = io.StringIO()
    return st, w, mk, d, out


def test_a_spin_offs_child_holds_the_parents_book_and_leaves_its_pnl_unmeasured(tmp_path):
    """Release check of bdf576c (the quant-reviewer): the quarantined name is the child, which no slug
    holds, and the parent's book was sized and booked as if nothing had happened. Fails on bdf576c,
    which measures c4's P&L and sends c4's buy of 10 NAD."""
    st, w, mk, d, out = spin_off(tmp_path)
    assert verify.verify(d) == 0, d.out.getvalue()
    v = vjson(st, MON.isoformat())
    assert v["quarantine"]["new"]["SPN"]["explained_by"] == ["spin1"]
    assert v["quarantine"]["new"]["SPN"]["parties"] == ["MHD"]
    assert v["slug_pnl"]["c4"] is None and v["slug_pnl_unmeasured"] == {"c4": ["SPN"]}
    assert v["slug_pnl"]["cef"] is not None
    from quantt.session import switch as sw
    from quantt.twin import ledger_view
    with pytest.raises(sw.SwitchError, match=r"book 'c4' holds .*SPN \(since 2026-11-30, through c4\)"):
        sw.refuse_quarantined(st["twin"], "c4", ledger_view(st["twin"]))
    sw.refuse_quarantined(st["twin"], "cef", ledger_view(st["twin"]))      # cef answers for nothing
    tue = dt.date(2026, 12, 1)
    plans_for(st, mk, d, tue, MON, 120)                  # cef buys 10 PDI
    F.write_core_plan(st["c4"], "c4", tue, MON, {"MHD": 30, "NAD": 30}, {"MHD": 30, "NAD": 20},
                      {"MHD": 8.0, "NAD": 12.1})        # c4 would buy 10 NAD
    n = len(w.placed)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    sent = {(s, o.action, o.totalQuantity) for _, s, o in w.placed[n:]}
    assert ("PDI", "BUY", 10) in sent and not any(s in ("NAD", "SPN", "MHD") for s, _, _ in sent), sent
    r = run.latest_send_record(st["twin"] / tue.isoformat())
    assert r["quarantine_holds"] == {"c4": ["SPN"]} and r["books"]["c4"]["status"] == "hold"


def test_a_name_no_slug_answers_for_holds_every_book(tmp_path):
    """An unexplained name the ledger does not hold (here a buy held back, so no slug holds it) cannot
    be placed in a book, so no book is sized on the ledger and none trades, as before the build."""
    st, w, mk, d, out = sent_filled(tmp_path)
    w.positions["MHD"] += 1                               # one stray share, no corporate action
    assert verify.verify(d) == 1
    v = vjson(st)
    assert v["ledger_applied"] and "MHD" not in ledger_totals(st)
    assert all(x is None for x in v["slug_pnl"].values()), v["slug_pnl"]
    from quantt.session import switch as sw
    from quantt.twin import ledger_view
    for book in ("cef", "c4", "events"):
        with pytest.raises(sw.SwitchError, match="which book it belongs to is unknown"):
            sw.refuse_quarantined(st["twin"], book, ledger_view(st["twin"]))
    n = len(w.placed)
    monday(st, mk, d)
    run.send(d)
    r = run.latest_send_record(st["twin"] / MON.isoformat())
    assert {b["status"] for b in r["books"].values()} == {"hold"} and len(w.placed) == n, d.out.getvalue()
    assert r["quarantine_holds"] == {b: ["MHD"] for b in ("c4", "cef", "events")}


def test_an_api_execution_with_the_twins_ref_but_another_order_is_foreign(tmp_path):
    """Finding 2: a second set sending the same plan carries the same deterministic refs. On an API
    read it must stay FOREIGN (the ref match is for a Flex read only)."""
    import types
    st, w, mk, d, out = sent_filled(tmp_path)
    e0 = next(e for e in w.executions if e.contract.symbol == "MHD")
    x = types.SimpleNamespace(**{**vars(e0.execution), "execId": "E999", "permId": 999999, "clientId": 77,
                                 "orderId": 5, "shares": 10.0})
    w.executions.append(types.SimpleNamespace(execution=x, contract=e0.contract, time=e0.time,
                                              commissionReport=types.SimpleNamespace(execId="E999", commission=0.35,
                                                                                     currency="USD")))
    w.positions["MHD"] += 10
    assert verify.verify(d) == 1
    v = vjson(st)
    assert not v["ledger_applied"] and any("FOREIGN" in p for p in v["problems"])


def test_the_one_unexplained_name_cap_counts_names_already_held(tmp_path):
    """Finding 3: one stray name a day must not pile up. The first stray share is in the epoch's
    `legacy` name, which `legacy` answers for, so no book is held and Monday sends (a name no slug
    answers for holds every book: test_a_name_no_slug_answers_for_holds_every_book)."""
    st, w, mk, d, out = sent_filled(tmp_path)
    w.positions["OLD"] = w.positions.get("OLD", 0) + 1
    assert verify.verify(d) == 1 and vjson(st)["ledger_applied"]
    assert vjson(st)["quarantine"]["unexplained"] == ["OLD"]
    monday(st, mk, d)
    assert run.send(d) == run.EXIT_SENT, d.out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 30, 15, 59, 50))
    w.positions["IWM"] -= 1
    mk.now = F.et(2026, 11, 30, 17, 45, 5)
    d.out = io.StringIO()
    assert verify.verify(d) == 1
    v = vjson(st, MON.isoformat())
    assert not v["ledger_applied"] and any("2 names disagree" in p for p in v["problems"])


def test_rows_an_earlier_slot_saved_are_not_labelled_fresh(tmp_path, monkeypatch):
    """Finding 4: the 17:45 slot saved the rows and failed on the account summary; 18:30 books them."""
    from quantt.broker import ibkr
    st, w, mk, d, out = sent_filled(tmp_path)
    real = ibkr.IBKRClient.account_summary

    def summary_fails(self):
        raise ibkr.UnexpectedReply("account summary (stub)")
    monkeypatch.setattr(ibkr.IBKRClient, "account_summary", summary_fails)
    assert verify.verify(d) == 1
    monkeypatch.setattr(ibkr.IBKRClient, "account_summary", real)
    mk.now = F.et(2026, 11, 27, 18, 30, 5)
    d.out = io.StringIO()
    assert verify.verify(d) == 0, d.out.getvalue()
    assert vjson(st)["ibkr_read"].startswith("from the raw rows saved")
