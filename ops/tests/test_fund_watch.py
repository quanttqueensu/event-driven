"""The fund watch must refuse a partial or malformed read, and alert on the two events of December 2026."""
import datetime as dt

import pytest

from ops import fund_watch as fw

ASOF = dt.date(2026, 11, 24)
STK = {"ticker": "STK", "kind": "special_distribution", "announced": "2026-11-20", "ex_date": "2026-12-23",
       "record_date": "2026-12-02", "pay_date": "2026-12-22", "amount_per_share": 13.2298, "paid_in": "choice",
       "terms": "", "url": "https://example.test/stk"}
NONE = {"ticker": "PDI", "kind": "nothing_found"}


def test_stk_would_have_alerted_a_month_before():
    (r,) = fw.build([STK, NONE], {"STK", "PDI"}, ASOF)
    assert "PAID IN SHARES on 2026-12-22" in r["alerts"]
    assert "SPECIAL EX-DATE 2026-12-23" in r["alerts"]
    assert "DUE BILLS" in r["alerts"]


def test_past_events_do_not_alert():
    (r,) = fw.build([STK], {"STK"}, dt.date(2026, 12, 24))
    assert r["alerts"] == ""


def test_a_fund_with_no_answer_is_refused():
    with pytest.raises(fw.FundWatchError, match="PDI"):
        fw.build([STK], {"STK", "PDI"}, ASOF)


def test_a_fund_nobody_asked_about_is_refused():
    with pytest.raises(fw.FundWatchError, match="STK"):
        fw.build([STK, NONE], {"PDI"}, ASOF)


@pytest.mark.parametrize("bad", [{"kind": "rumour"}, {"ex_date": "late December"}, {"amount_per_share": "13.23"},
                                 {"amount_per_share": -1}, {"url": ""}, {"paid_in": "maybe"}, {"announced": "2026-12-01"}])
def test_a_malformed_answer_is_refused(bad):
    with pytest.raises(fw.FundWatchError):
        fw.build([STK | bad], {"STK"}, ASOF)


def test_one_payment_filed_twice_is_one_event_and_keeps_its_confirmation():
    rows = fw.build([STK, STK | {"kind": "stock_distribution", "confirmed": True}], {"STK"}, ASOF)
    assert len(rows) == 1 and rows[0]["confirmed"]


def test_an_unstated_ex_date_is_flagged_not_guessed():
    (r,) = fw.build([STK | {"ex_date": None, "paid_in": "cash"}], {"STK"}, ASOF)
    assert r["alerts"] == "EX-DATE NOT STATED, record date 2026-12-02: look it up"


def test_refusal_exits_nonzero_and_writes_nothing(tmp_path):
    import json
    (tmp_path / "a.json").write_text(json.dumps([STK])); (tmp_path / "t.txt").write_text("STK PDI")
    out = tmp_path / "c.csv"
    assert fw.main([str(tmp_path / "a.json"), "--tickers", str(tmp_path / "t.txt"), "--out", str(out), "--asof", "2026-11-24"]) == 1
    assert not out.exists()
