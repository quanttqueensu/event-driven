"""ops/repair_twin_slug_pnl.py: the pure repair plan, with the twin's own P&L functions. Synthetic
records only: these test the code, never a claim about the account."""
import pytest

from ops import repair_twin_slug_pnl as rp
from quantt.twin import verify as vf

DAY = "2026-12-01"


def ledger(session=DAY):
    return {"session": session, "version": 1, "sleeves": {
        "cef": {"cash": -1000.0, "shares": {"AAA": 100}},
        "events/arca": {"cash": 50.0, "shares": {"IWM": -2, "AAA": 1}},
        "events/flat": {"cash": 0.0, "shares": {}}}}


def record(**kw):
    r = {"session_date": DAY, "ledger_applied": True,
         "official_closes": {"AAA": 10.5}, "official_close_gaps": {"IWM": "UnmappedExchange: ARCA"},
         "slug_pnl": {"cef": 50.0, "events/arca": None, "events/flat": 0.0},
         "slug_day_change": {"cef": 5.0, "events/arca": None, "events/flat": 0.0}}
    r.update(kw)
    return r


def plan(rec=None, led=None, prev=None, fetched=None):
    return rp.plan_repair(rec or record(), led or ledger(), prev if prev is not None else
                          {"cef": 45.0, "events/arca": -490.0, "events/flat": 0.0},
                          fetched if fetched is not None else {"IWM": 275.0}, DAY, vf.slug_pnl, vf._day_change)


def test_it_prices_the_null_slug_and_keeps_the_rest():
    p = plan()
    assert p["slugs"] == {"events/arca": pytest.approx(50.0 - 550.0 + 10.5)}
    assert p["day_change"] == {"events/arca": pytest.approx(-489.5 + 490.0)}
    assert p["new"]["slug_pnl"]["cef"] == 50.0 and p["new"]["slug_day_change"]["cef"] == 5.0
    assert p["new"]["official_closes"] == {"AAA": 10.5, "IWM": 275.0}
    assert p["new"]["official_close_gaps"] == {} and p["gaps_before"] == {"IWM": "UnmappedExchange: ARCA"}


def test_a_previous_record_without_the_slug_leaves_the_change_none():
    assert plan(prev={"cef": 45.0, "events/arca": None})["day_change"] == {"events/arca": None}


def test_a_symbol_still_without_a_close_refuses():
    with pytest.raises(rp.RepairRefused, match=r"still no official close for \['IWM'\]"):
        plan(fetched={})


def test_a_ledger_booked_later_refuses():
    with pytest.raises(rp.RepairRefused, match="a later session was booked"):
        plan(led=ledger(session="2026-12-02"))


def test_a_ledger_that_does_not_reproduce_the_recorded_pnl_refuses():
    with pytest.raises(rp.RepairRefused, match="not the ledger this record booked"):
        plan(rec=record(slug_pnl={"cef": 49.0, "events/arca": None, "events/flat": 0.0}))


def test_nothing_to_repair_and_an_unbooked_record_refuse():
    with pytest.raises(rp.RepairRefused, match="nothing to repair"):
        plan(rec=record(slug_pnl={"cef": 50.0, "events/arca": 1.0, "events/flat": 0.0}))
    with pytest.raises(rp.RepairRefused, match="ledger_applied"):
        plan(rec=record(ledger_applied=False))


def test_a_bad_fetched_close_refuses():
    for bad in (0.0, -1.0, float("nan"), True):
        with pytest.raises(rp.RepairRefused, match="the fetched close for IWM"):
            plan(fetched={"IWM": bad})


def test_the_digest_follows_the_values():
    assert rp.digest(plan()) == rp.digest(plan())
    assert rp.digest(plan()) != rp.digest(plan(fetched={"IWM": 276.0}))


def test_a_slug_answering_for_a_quarantined_name_stays_unmeasured():
    """Release check of 95651d2 (the quant-reviewer): its None is the quarantine's, not a missing
    close's, so no close fills it. Fails on 95651d2, which prices it."""
    rec = record(slug_pnl={"cef": None, "events/arca": None, "events/flat": 0.0},
                 slug_pnl_unmeasured={"cef": ["AAA"]})
    p = plan(rec=rec)
    assert p["new"]["slug_pnl"]["cef"] is None and list(p["slugs"]) == ["events/arca"]
    with pytest.raises(rp.RepairRefused, match="answer for a quarantined name"):
        plan(rec=record(slug_pnl={"cef": None, "events/arca": 1.0, "events/flat": 0.0},
                        slug_pnl_unmeasured={"cef": ["AAA"]}, official_close_gaps={}))

