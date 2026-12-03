"""IBKR's Flex Web Service: a second, durable source for a session's executions and end-of-day positions.

WHY (team lead 2026-12-03, "implement these"). The twin books a session from the TWS API's
`reqExecutions`, which returns the current day's executions only: "Only the current day's executions
can be retrieved" [V: interactivebrokers.github.io/tws-api EClient::reqExecutions, read 2026-12-03],
and IB Gateway cannot widen it ("limited to only executions since midnight" [V: tws-api
executions_commissions.html]). When the day's read was lost, on 2026-12-02, nothing at IBKR could give
it back, and the session was rebuilt by hand. A Flex statement is IBKR's own record of the account,
fetched over HTTPS on any later day, up to 365 days back [V: ibkrguides flex3.htm, "From Date / to
Date Override (yyyymmdd- up to 365 days)"].

WHAT IBKR DOCUMENTS [V: ibkrguides.com clientportal/performanceandstatements/flex3.htm and
flex3error.htm, read 2026-12-03 through the desk's docs check]:
  * SendRequest?t=TOKEN&q=QUERY_ID&v=3 answers <Status>Success</Status> with a <ReferenceCode>, or
    <Status>Fail</Status> with <ErrorCode> and <ErrorMessage>; GetStatement?t=TOKEN&q=REFERENCE&v=3
    returns the statement. "Programmatic access requires the User-Agent HTTP header to be set."
  * 1019 "Statement generation in progress. Please try again shortly." and 1001, 1004-1009, 1021
    are retried; 1012 token expired, 1013 IP restriction, 1015 token invalid, and the rest, raise.
  * 1018: "Limited to one request per second, 10 requests per minute (per token)." POLL_WAIT_S keeps
    a fetch below that.
  * Activity data is "available up to the previous business day" [V: configure-flex-with-ai.htm]:
    a session's statement is fetched the next business day.

WHAT IS NOT VERIFIED [U], and why nothing books from Flex until it is: whether the Flex Web Service
answers for a PAPER account (the paper portal lists Flex queries; no IBKR page read says the web
service serves them); whether the audit-trail field orderReference is filled on paper (one IBKR
excerpt says those features "are currently unavailable for Paper Trading Accounts"); the time zone
of `dateTime`; that `ibExecID` equals the API's execId; the sign of `ibCommission`. So the twin
books from a Flex statement only after `quantt.twin.flex` has fetched one for a day whose API read
is saved and found every execution and position equal (`compare_with_read`): an empirical check of
every one of those, on our own account, recorded in the twin's state.

The token is a credential (CLAUDE.md order-path rule 5): read from the environment, never printed,
logged or recorded; this module's errors name the variable, never the value, and a transport error
is re-raised with the token masked. The statement carries the account id: `parse` keeps no account
field, and the XML itself is never saved.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import time
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ENV_TOKEN = "QUANTT_IBKR_FLEX_TOKEN"
ENV_QUERY = "QUANTT_IBKR_FLEX_QUERY_ID"
BASE = "https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService"
SEND_URL, GET_URL = f"{BASE}/SendRequest", f"{BASE}/GetStatement"
VERSION = "3"
USER_AGENT = "quantt-twin"                 # a generic client name (CLAUDE.md: no personal details)
RETRYABLE = frozenset({"1001", "1004", "1005", "1006", "1007", "1008", "1009", "1019", "1021"})
POLL_WAIT_S = 7.0                          # 10 requests a minute per token [V, 1018]: one per 7 s stays under
POLL_MAX = 8                               # about a minute of "generation in progress", then a named failure
DATETIME_FORMAT = "%Y%m%d;%H%M%S"          # the query must be set to this (docs/RUNBOOK.md 9.9)
STATEMENT_TZ = ZoneInfo("America/New_York")    # [U] until compare_with_read has matched a day's times


class FlexError(RuntimeError):
    """The Flex Web Service refused, failed or answered something this module cannot read."""


@dataclasses.dataclass(frozen=True)
class FlexConfig:
    token: str = dataclasses.field(repr=False)
    query_id: str

    @classmethod
    def from_env(cls, env) -> "FlexConfig":
        missing = [k for k in (ENV_TOKEN, ENV_QUERY) if not env.get(k)]
        if missing:
            raise FlexError(f"{', '.join(missing)} not set: the Flex token and query are the team lead's to create "
                            "(docs/RUNBOOK.md section 9.9); no default")
        return cls(token=env[ENV_TOKEN], query_id=env[ENV_QUERY])


def _xml(text: str, what: str) -> ET.Element:
    # A document type or entity declaration is how an XML bomb is built; IBKR's answers carry none.
    head = text[:4096]
    if "<!DOCTYPE" in head or "<!ENTITY" in text:
        raise FlexError(f"{what}: a DOCTYPE or ENTITY declaration; not read")
    try:
        return ET.fromstring(text)
    except ET.ParseError as e:
        raise FlexError(f"{what}: not XML ({e})") from None


def _get(http, url: str, params: dict, token: str) -> str:
    try:
        r = http.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=60, allow_redirects=False)
    except Exception as e:  # noqa: BLE001 -- re-raised, named, with the token masked
        raise FlexError(f"{url.rsplit('/', 1)[-1]}: {type(e).__name__}: {str(e).replace(token, '***')}") from None
    if r.status_code != 200:
        raise FlexError(f"{url.rsplit('/', 1)[-1]}: HTTP {r.status_code}")
    return r.text


def _fail(root: ET.Element) -> tuple:
    return (root.findtext("ErrorCode") or "").strip(), (root.findtext("ErrorMessage") or "").strip()


def fetch(cfg: FlexConfig, *, http, day: dt.date, sleep=time.sleep) -> str:
    """The statement for one day (fd = td = day) as XML text. `http` is a requests-like session."""
    base = {"t": cfg.token, "v": VERSION}
    root = _xml(_get(http, SEND_URL, {**base, "q": cfg.query_id, "fd": f"{day:%Y%m%d}", "td": f"{day:%Y%m%d}"},
                     cfg.token), "SendRequest")
    status = (root.findtext("Status") or "").strip()
    if status != "Success":
        code, msg = _fail(root)
        raise FlexError(f"SendRequest: {status or 'no Status'} {code} {msg}".strip())
    ref = (root.findtext("ReferenceCode") or "").strip()
    if not ref:
        raise FlexError("SendRequest: Success with no ReferenceCode")
    for i in range(POLL_MAX):
        sleep(POLL_WAIT_S)
        text = _get(http, GET_URL, {**base, "q": ref}, cfg.token)
        root = _xml(text, "GetStatement")
        if root.tag == "FlexQueryResponse":
            return text
        code, msg = _fail(root)
        if code not in RETRYABLE:
            raise FlexError(f"GetStatement: {code or 'no code'} {msg}".strip())
    raise FlexError(f"GetStatement: still not ready after {POLL_MAX} tries {POLL_WAIT_S:.0f} s apart (last: {code} {msg})")


def _num(v, what):
    try:
        return float(v)
    except (TypeError, ValueError):
        raise FlexError(f"{what} = {v!r} is not a number") from None


def commissions_compared(read: dict) -> int:
    """How many of a saved API read's executions carry a commission report (what compare_with_read
    can check Flex's commission against)."""
    return sum(1 for e in read["executions"] if e.get("commission") is not None)


def parse(text: str) -> dict:
    """{"executions": [raw rows], "positions": [raw rows], "corporate_actions": [...], "statements": [...],
    "sections": [...]}, the rows in the shapes of `IBKRClient.raw_executions` and `raw_positions`, so the
    twin's own parsers judge them (quantt.broker.ibkr executions_from_raw, position_rows). No account id
    is kept. A Trade row that is not at execution level, or whose buy/sell is not BUY or SELL (a
    cancellation, for one), raises: it cannot be booked as an execution and is not guessed at."""
    root = _xml(text, "statement")
    if root.tag != "FlexQueryResponse":
        raise FlexError(f"statement: root is <{root.tag}>, not <FlexQueryResponse>")
    stmts = root.findall("./FlexStatements/FlexStatement")
    if not stmts:
        raise FlexError("statement: no <FlexStatement>")
    out = {"statements": [], "executions": [], "positions": [], "corporate_actions": [], "sections": set()}
    for st in stmts:
        out["statements"].append({k: st.get(k) for k in ("fromDate", "toDate", "whenGenerated")})
        for sec in st:
            out["sections"].add(sec.tag)
        for t in st.findall("./Trades/Trade"):
            lvl = t.get("levelOfDetail")
            if lvl is not None and lvl != "EXECUTION":
                continue                     # ORDER / SYMBOL_SUMMARY rows repeat the executions
            xid = t.get("ibExecID")
            bs = t.get("buySell")
            if bs not in ("BUY", "SELL"):
                raise FlexError(f"execution {xid}: buySell {bs!r} is not BUY or SELL")
            raw_t = t.get("dateTime") or ""
            try:
                when = dt.datetime.strptime(raw_t, DATETIME_FORMAT).replace(tzinfo=STATEMENT_TZ)
            except ValueError:
                raise FlexError(f"execution {xid}: dateTime {raw_t!r} is not {DATETIME_FORMAT} (set the query's "
                                "date and time format: docs/RUNBOOK.md 9.9)") from None
            comm = t.get("ibCommission")
            out["executions"].append({
                "exec_id": xid, "con_id": int(t.get("conid")) if t.get("conid") else None,
                "local_symbol": t.get("symbol"), "symbol": t.get("symbol"), "sec_type": t.get("assetCategory"),
                "currency": t.get("currency"), "side": "BOT" if bs == "BUY" else "SLD",
                "shares": abs(_num(t.get("quantity"), f"execution {xid} quantity")),
                "price": _num(t.get("tradePrice"), f"execution {xid} tradePrice"),
                "time": when.isoformat(), "time_aware": True, "perm_id": 0, "order_id": None, "client_id": None,
                "order_ref": t.get("orderReference") or "", "trade_date": t.get("tradeDate"),
                # [U] Flex reports a charge as a negative ibCommission; the API's report is positive.
                "commission_report": None if comm in (None, "") else {
                    "exec_id": xid, "commission": -_num(comm, f"execution {xid} ibCommission"),
                    "currency": t.get("ibCommissionCurrency") or ""}})
        for p in st.findall("./OpenPositions/OpenPosition"):
            lvl = p.get("levelOfDetail")
            if lvl is not None and lvl != "SUMMARY":
                continue
            out["positions"].append({
                "con_id": int(p.get("conid")) if p.get("conid") else None, "local_symbol": p.get("symbol"),
                "symbol": p.get("symbol"), "sec_type": p.get("assetCategory"), "currency": p.get("currency"),
                "position": _num(p.get("position"), f"position {p.get('symbol')}"),
                "avg_cost": p.get("costBasisPrice"), "report_date": p.get("reportDate")})
        for c in st.findall("./CorporateActions/CorporateAction"):
            out["corporate_actions"].append({k: c.get(k) for k in (
                "transactionID", "type", "conid", "symbol", "description", "reportDate", "dateTime", "quantity")})
    out["sections"] = sorted(out["sections"])
    return out


def check_day(parsed: dict, day: dt.date) -> None:
    """Raise unless the statement is ONE statement covering exactly `day`, and every position it
    lists is reported for `day` (review of the build, 2026-12-03): a period override IBKR ignored, or
    a second account's statement, must never be read as the session's."""
    st = parsed["statements"]
    want = f"{day:%Y%m%d}"
    if len(st) != 1:
        raise FlexError(f"the response holds {len(st)} statements; one, for {day}, is read")
    if st[0].get("fromDate") != want or st[0].get("toDate") != want:
        raise FlexError(f"the statement covers {st[0].get('fromDate')}..{st[0].get('toDate')}, not {want}")
    bad = sorted({p.get("report_date") for p in parsed["positions"] if p.get("report_date") not in (None, want)})
    if bad:
        raise FlexError(f"positions reported for {bad}, not {want}")


def compare_with_read(parsed: dict, read: dict, day: dt.date) -> list:
    """The differences between a Flex statement for `day` and the twin's own saved read of that day
    (`<day>/ibkr_read.json`): every execution (by id: symbol, side, shares, price, time, order ref)
    and every end-of-day position. Empty: Flex says what the API said, on our account."""
    from quantt.broker.ibkr import executions_from_raw, position_rows
    since = dt.datetime.combine(day, dt.time(0), tzinfo=STATEMENT_TZ)
    diffs = []
    try:
        check_day(parsed, day)
        fx = {e["exec_id"]: e for e in executions_from_raw(parsed["executions"], since)}
        fpos, fmulti = position_rows(parsed["positions"])
    except Exception as e:  # noqa: BLE001 -- the statement cannot be read as the twin reads: that is the answer
        return [f"the statement cannot be read by the twin's parsers: {type(e).__name__}: {e}"]
    api = {e["exec_id"]: e for e in read["executions"]}
    for x in sorted(set(api) | set(fx)):
        a, f = api.get(x), fx.get(x)
        if a is None or f is None:
            diffs.append(f"execution {x}: only in {'Flex' if a is None else 'the API read'}")
            continue
        for k in ("symbol", "side", "qty", "price", "order_ref"):
            if a[k] != f[k]:
                diffs.append(f"execution {x}: {k} {a[k]!r} (API) vs {f[k]!r} (Flex)")
        if dt.datetime.fromisoformat(a["time"]) != dt.datetime.fromisoformat(f["time"]):
            diffs.append(f"execution {x}: time {a['time']} (API) vs {f['time']} (Flex)")
        # The commission's sign and currency, where the API read has a report to compare with (IBKR
        # paper sent none on 2026-11-30): `commissions_compared` counts them, and a Flex-booked day
        # keeps Flex's commissions only if at least one was compared (quantt/twin/flex.py).
        if a.get("commission") is not None:
            if f.get("commission") is None or abs(a["commission"] - f["commission"]) > 1e-6 \
                    or a.get("commission_currency") != f.get("commission_currency"):
                diffs.append(f"execution {x}: commission {a['commission']!r} {a.get('commission_currency')} (API) "
                             f"vs {f.get('commission')!r} {f.get('commission_currency')} (Flex)")
    if fmulti:
        diffs.append(f"Flex lists {sorted(fmulti)} on more than one row")
    apos = read["positions"]
    for s in sorted(set(apos) | set(fpos)):
        if apos.get(s, 0) != fpos.get(s, 0):
            diffs.append(f"position {s}: {apos.get(s, 0):+d} (API) vs {fpos.get(s, 0):+d} (Flex)")
    if "Trades" not in parsed["sections"] or "OpenPositions" not in parsed["sections"]:
        diffs.append(f"the query lacks a section the twin needs: it has {parsed['sections']}, needs Trades and OpenPositions")
    return diffs
