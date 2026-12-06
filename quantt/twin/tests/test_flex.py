"""IBKR's Flex statement as the twin's second source (quantt/broker/ibkr_flex.py, quantt/twin/flex.py), on
fakes: no network (the root conftest blocks it). The XML is synthetic, written in the shape IBKR documents
(FlexQueryResponse / FlexStatements / FlexStatement / Trades / Trade, OpenPositions / OpenPosition) with
the attribute names of the open-source ibflex parser; whether a real paper statement matches is exactly
what flex-check settles on the account itself. These tests are about the twin's code only."""
from __future__ import annotations

import datetime as dt
import io
import json
import types

import pytest

from quantt.broker import ibkr_flex as fx
from quantt.twin import flex, run, verify
from quantt.twin.tests import fakes as F
from quantt.twin.tests.test_send import S, armed, world_and_books
from quantt.twin.tests.test_verify import FILLS

TOKEN = "TOKEN-123456789"
ENV = {fx.ENV_TOKEN: TOKEN, fx.ENV_QUERY: "987"}
DAY = "2026-11-27"


def statement(w, day=S, *, refs=True, shift=dt.timedelta(0), extra_trades="", positions=None):
    """A Flex statement for `day` from the fake world's executions and positions."""
    trades = []
    for e in w.executions:
        x, c = e.execution, e.contract
        q = x.shares if x.side == "BOT" else -x.shares
        t = (e.time.astimezone(fx.STATEMENT_TZ) + shift).strftime(fx.DATETIME_FORMAT)
        trades.append(f'<Trade accountId="DU0000000" levelOfDetail="EXECUTION" ibExecID="{x.execId}" conid="1" '
                      f'symbol="{c.symbol}" assetCategory="STK" currency="USD" buySell="{"BUY" if q > 0 else "SELL"}" '
                      f'quantity="{q}" tradePrice="{x.price}" ibCommission="-0.35" ibCommissionCurrency="USD" '
                      f'dateTime="{t}" tradeDate="{day:%Y%m%d}" orderReference="{x.orderRef if refs else ""}"/>')
        trades.append(f'<Trade levelOfDetail="ORDER" ibExecID="" symbol="{c.symbol}" buySell="BUY" quantity="1" '
                      f'tradePrice="1" dateTime="{t}"/>')
    pos = positions if positions is not None else w.positions
    ops = [f'<OpenPosition accountId="DU0000000" levelOfDetail="SUMMARY" conid="1" symbol="{s}" assetCategory="STK" '
           f'currency="USD" position="{q}" costBasisPrice="1" reportDate="{day:%Y%m%d}"/>' for s, q in pos.items()]
    return (f'<FlexQueryResponse queryName="twin" type="AF"><FlexStatements count="1">'
            f'<FlexStatement accountId="DU0000000" fromDate="{day:%Y%m%d}" toDate="{day:%Y%m%d}" whenGenerated="x">'
            f'<Trades>{"".join(trades)}{extra_trades}</Trades><OpenPositions>{"".join(ops)}</OpenPositions>'
            f'</FlexStatement></FlexStatements></FlexQueryResponse>')


class HTTP:
    """A requests-like session answering SendRequest, then GetStatement from a queue."""

    def __init__(self, *gets, send=None):
        self.send = send or ("<FlexStatementResponse><Status>Success</Status><ReferenceCode>555</ReferenceCode>"
                             "<Url>x</Url></FlexStatementResponse>")
        self.gets = list(gets)
        self.calls = []

    def get(self, url, params, headers, timeout, allow_redirects):
        assert headers.get("User-Agent") and allow_redirects is False
        self.calls.append((url.rsplit("/", 1)[-1], dict(params)))
        body = self.send if url == fx.SEND_URL else self.gets.pop(0)
        if isinstance(body, Exception):
            raise body
        return types.SimpleNamespace(status_code=200, text=body)


IN_PROGRESS = ("<FlexStatementResponse><Status>Warn</Status><ErrorCode>1019</ErrorCode>"
               "<ErrorMessage>Statement generation in progress. Please try again shortly.</ErrorMessage>"
               "</FlexStatementResponse>")


# -- the Flex client -------------------------------------------------------------------------------------

def test_the_token_is_required_named_and_never_shown():
    with pytest.raises(fx.FlexError, match=fx.ENV_TOKEN):
        fx.FlexConfig.from_env({fx.ENV_QUERY: "1"})
    cfg = fx.FlexConfig.from_env(ENV)
    assert TOKEN not in repr(cfg)


def test_fetch_waits_while_ibkr_generates_then_returns_the_statement():
    slept = []
    http = HTTP(IN_PROGRESS, "<FlexQueryResponse/>")
    text = fx.fetch(fx.FlexConfig.from_env(ENV), http=http, day=S, sleep=slept.append)
    assert text == "<FlexQueryResponse/>" and slept == [fx.POLL_WAIT_S, fx.POLL_WAIT_S]
    (n0, p0), (n1, p1), _ = http.calls
    assert n0 == "SendRequest" and p0["q"] == "987" and p0["fd"] == p0["td"] == "20261127" and p0["v"] == "3"
    assert n1 == "GetStatement" and p1["q"] == "555"


def test_a_refusal_raises_with_its_code_and_a_transport_error_masks_the_token():
    bad = "<FlexStatementResponse><Status>Fail</Status><ErrorCode>1015</ErrorCode><ErrorMessage>Token is invalid.</ErrorMessage></FlexStatementResponse>"
    with pytest.raises(fx.FlexError, match="1015 Token is invalid"):
        fx.fetch(fx.FlexConfig.from_env(ENV), http=HTTP(send=bad), day=S, sleep=lambda s: None)
    with pytest.raises(fx.FlexError) as ei:
        fx.fetch(fx.FlexConfig.from_env(ENV), http=HTTP(ConnectionError(f"GET ...?t={TOKEN}&q=555 failed")),
                 day=S, sleep=lambda s: None)
    assert TOKEN not in str(ei.value) and "***" in str(ei.value)
    with pytest.raises(fx.FlexError, match="still not ready"):
        fx.fetch(fx.FlexConfig.from_env(ENV), http=HTTP(*[IN_PROGRESS] * fx.POLL_MAX), day=S, sleep=lambda s: None)


def test_parse_refuses_a_doctype_a_cancellation_and_an_unset_time_format():
    with pytest.raises(fx.FlexError, match="DOCTYPE"):
        fx.parse('<!DOCTYPE x [<!ENTITY a "b">]><FlexQueryResponse/>')
    base = ('<FlexQueryResponse><FlexStatements><FlexStatement><Trades>'
            '<Trade levelOfDetail="EXECUTION" ibExecID="X1" symbol="A" assetCategory="STK" currency="USD" '
            'buySell="{bs}" quantity="5" tradePrice="1" dateTime="{t}"/></Trades></FlexStatement></FlexStatements>'
            '</FlexQueryResponse>')
    with pytest.raises(fx.FlexError, match="buySell"):
        fx.parse(base.format(bs="BUY (Ca.)", t="20261127;155930"))
    with pytest.raises(fx.FlexError, match="dateTime"):
        fx.parse(base.format(bs="BUY", t="2026-11-27, 15:59:30"))
    p = fx.parse(base.format(bs="SELL", t="20261127;155930"))
    assert p["executions"][0]["side"] == "SLD" and p["executions"][0]["shares"] == 5.0
    assert "accountId" not in json.dumps(p)


# -- flex-check, flex-read and the verify ------------------------------------------------------------------

def booked(tmp_path):
    st, w, mk, d, out = world_and_books(tmp_path, legacy={"OLD": 10})
    armed(st)
    assert run.send(d) == 0, out.getvalue()
    w.fill_all_at(FILLS, F.et(2026, 11, 27, 12, 59, 50))
    mk.now = F.et(2026, 11, 27, 17, 45, 5)
    return st, w, mk, d, out


def test_flex_check_passes_when_the_statement_equals_the_api_read(tmp_path):
    st, w, mk, d, out = booked(tmp_path)
    assert verify.verify(d) == 0
    o = io.StringIO()
    assert flex.check(ENV, st["twin"], S, out=o, http=HTTP(statement(w)), sleep=lambda s: None) == 0, o.getvalue()
    assert json.loads((st["twin"] / flex.VERIFIED_FILE).read_text())["executions"] == len(w.executions)


@pytest.mark.parametrize("kw,why", [({"refs": False}, "order_ref"), ({"shift": dt.timedelta(hours=1)}, "time"),
                                    ({"positions": {"OLD": 1}}, "position")])
def test_flex_check_fails_and_verifies_nothing_on_any_difference(tmp_path, kw, why):
    st, w, mk, d, out = booked(tmp_path)
    assert verify.verify(d) == 0
    o = io.StringIO()
    assert flex.check(ENV, st["twin"], S, out=o, http=HTTP(statement(w, **kw)), sleep=lambda s: None) == 1
    assert why in o.getvalue() and not (st["twin"] / flex.VERIFIED_FILE).exists()
    assert json.loads((st["twin"] / flex.CHECKS_DIR / f"{DAY}.json").read_text())["differences_n"] > 0


def lost_day(tmp_path):
    """The read of the 27th was never taken (the verify did not run that day); on Monday morning IBKR
    returns no executions of the 27th, and its Gateway is not even reachable."""
    st, w, mk, d, out = booked(tmp_path)
    xml = statement(w)
    w.reachable = False
    w.executions = []
    mk.now = F.et(2026, 11, 30, 9, 0)
    return st, w, mk, d, xml


def test_a_lost_day_is_booked_from_a_saved_flex_statement_once_flex_is_verified(tmp_path):
    st, w, mk, d, xml = lost_day(tmp_path)
    o = io.StringIO()
    assert flex.read(ENV, st["twin"], S, out=o, http=HTTP(xml), sleep=lambda s: None) == 0, o.getvalue()
    saved = (st["twin"] / DAY / flex.FLEX_FILE).read_text()
    assert "DU0000000" not in saved and TOKEN not in saved
    # checked on an earlier day, of this query, on a day with no commission report to compare
    (st["twin"] / flex.VERIFIED_FILE).write_text(json.dumps({"date": "2026-11-20", "query_id": "987",
                                                             "commissions_compared": 0}))
    d.out = io.StringIO()
    assert verify.verify(d) == 0, d.out.getvalue()
    v = json.loads((st["twin"] / DAY / "verify.json").read_text())
    assert v["ledger_applied"] and v["ibkr_read"].startswith("from IBKR's Flex statement")
    assert v["net_liquidation"]["residual_usd"] is None
    assert v["commissions"] is None and v["commission_reports_missing"] > 0     # the sign was never compared
    assert json.loads((st["twin"] / DAY / verify.READ_FILE).read_text())["source"] == "flex"


def test_an_unverified_flex_statement_books_nothing(tmp_path):
    st, w, mk, d, xml = lost_day(tmp_path)
    assert flex.read(ENV, st["twin"], S, out=io.StringIO(), http=HTTP(xml), sleep=lambda s: None) == 0
    d.out = io.StringIO()
    assert verify.verify(d) == 1
    u = json.loads((st["twin"] / DAY / verify.UNBOOKED_FILE).read_text())
    assert "flex-check" in u["reason"]
    assert not (st["twin"] / DAY / verify.READ_FILE).exists()


def test_flex_read_refuses_when_the_days_own_read_is_saved(tmp_path):
    st, w, mk, d, out = booked(tmp_path)
    assert verify.verify(d) == 0
    o = io.StringIO()
    assert flex.read(ENV, st["twin"], S, out=o, http=HTTP(statement(w)), sleep=lambda s: None) == 1
    assert "Flex is not needed" in o.getvalue()


def test_a_flex_check_of_another_query_does_not_verify_this_one(tmp_path):
    st, w, mk, d, xml = lost_day(tmp_path)
    assert flex.read(ENV, st["twin"], S, out=io.StringIO(), http=HTTP(xml), sleep=lambda s: None) == 0
    (st["twin"] / flex.VERIFIED_FILE).write_text(json.dumps({"query_id": "111", "commissions_compared": 3}))
    d.out = io.StringIO()
    assert verify.verify(d) == 1
    assert "query 987" in json.loads((st["twin"] / DAY / verify.UNBOOKED_FILE).read_text())["reason"]


def test_flex_check_compares_the_commission_and_its_sign(tmp_path):
    """The fake API read has a commission report of +0.35 per execution; Flex reports a charge as
    -0.35 (ibflex's convention [U]); a statement with the sign the other way is a difference."""
    st, w, mk, d, out = booked(tmp_path)
    assert verify.verify(d) == 0
    o = io.StringIO()
    assert flex.check(ENV, st["twin"], S, out=o, http=HTTP(statement(w)), sleep=lambda s: None) == 0, o.getvalue()
    assert json.loads((st["twin"] / flex.VERIFIED_FILE).read_text())["commissions_compared"] == len(w.executions)
    bad = statement(w).replace('ibCommission="-0.35"', 'ibCommission="0.35"')
    (st["twin"] / flex.VERIFIED_FILE).unlink()
    o = io.StringIO()
    assert flex.check(ENV, st["twin"], S, out=o, http=HTTP(bad), sleep=lambda s: None) == 1
    assert "commission" in o.getvalue()


def test_a_statement_for_another_day_is_refused(tmp_path):
    st, w, mk, d, xml = lost_day(tmp_path)
    other = xml.replace('fromDate="20261127" toDate="20261127"', 'fromDate="20261120" toDate="20261127"')
    with pytest.raises(fx.FlexError, match="covers 20261120..20261127"):
        flex.read(ENV, st["twin"], S, out=io.StringIO(), http=HTTP(other), sleep=lambda s: None)
    assert not (st["twin"] / DAY / flex.FLEX_FILE).exists()


def test_flex_check_refuses_a_day_that_was_itself_booked_from_flex(tmp_path):
    st, w, mk, d, xml = lost_day(tmp_path)
    assert flex.read(ENV, st["twin"], S, out=io.StringIO(), http=HTTP(xml), sleep=lambda s: None) == 0
    (st["twin"] / flex.VERIFIED_FILE).write_text(json.dumps({"query_id": "987", "commissions_compared": 0}))
    assert verify.verify(d) == 0
    o = io.StringIO()
    assert flex.check(ENV, st["twin"], S, out=o, http=HTTP(xml), sleep=lambda s: None) == 1
    assert "booked from Flex" in o.getvalue()
