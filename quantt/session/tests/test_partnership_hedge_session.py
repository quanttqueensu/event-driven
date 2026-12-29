"""C4's hedge through a whole decide: AMLP's official close, its borrow, and its order, at the twin's ledger.

WHY. The sleeve's half (src/deploy/tests/test_partnership_hedge.py) trusts the facts it is handed. This file
checks who hands them: a close from another day, a borrow nobody asked for, or an order the gates call foreign
would each put an unhedged or a doubled book in the account. Hermetic: C4's generated panel, a fake client."""
import datetime as dt
import json

import pytest

from quantt.broker.alpaca import AlpacaHTTPError, MissingAuctionPrint
from quantt.session import run as rn
from quantt.session import switch as sw
from quantt.session.tests.test_broker_switch import NoAccountClient, twin_dir
from quantt.session.tests.test_c4_book import ASOF, FINAL, SESSION, _c4, _spec, c4_world  # noqa: F401
from src.deploy.registry import cef_partnership_hedge

FUNDS = ["EMO", "KYN", "NML", "NXG"]
KEY = {"symbol": "AMLP", "funds": FUNDS, "step": 0.02}
CLOSE = 48.0


class Client(NoAccountClient):
    """Market data only. `prints`: {day: close or an exception}; a day not in it has no official close."""

    def __init__(self, state, prints, **kw):
        super().__init__(state, clock_ts=FINAL, **kw)
        self.prints, self.asked = prints, []

    def corporate_actions(self, symbols, start, end, **kw):
        self.calls.append(("corporate_actions", tuple(symbols), tuple(kw.get("universe") or ())))
        return []

    def stock_exchanges(self):
        return {"P": "NYSE Arca"}

    def primary_sip_code(self, sym, exchanges):
        assert sym == "AMLP"
        return "P"

    def closing_auction_prints(self, symbols, day, *, condition, exchange_codes):
        assert (symbols, condition, exchange_codes) == (["AMLP"], "M", {"AMLP": "P"})
        self.asked.append(day)
        got = self.prints.get(day, MissingAuctionPrint("no print", symbols=symbols))
        if isinstance(got, Exception):
            raise got
        return {"AMLP": {"price": got}}


def spec_with(key=KEY):
    s = _spec()
    if key is not None:
        s["frozen"]["partnership_hedge"] = key
    return s


def go(tmp_path, monkeypatch, *, key=KEY, prints=None, shares=None, at_ibkr=True, assets=None):
    from quantt.broker import alpaca
    state = tmp_path / "state" / "c4"
    state.mkdir(parents=True, exist_ok=True)
    c = Client(state, {ASOF: CLOSE} if prints is None else prints, assets=assets)
    monkeypatch.setattr(alpaca.AlpacaClient, "from_environment", classmethod(lambda cls, name, **kw: c))
    spec = spec_with(key)
    deps = rn.default_deps(_c4(), spec, {"QUANTT_ENV_FILE": "unused"})
    deps.env = {"QUANTT_STATE_DIR": str(state), "DRY_RUN": "1"}
    deps.refresh = lambda a, t: rn.RefreshResult(exit=0, tail="fixture")
    deps.halts = lambda: []
    deps.utcnow = lambda: FINAL.astimezone(dt.timezone.utc)
    deps.broker = sw.Setting(name="ibkr" if at_ibkr else "alpaca", start=dt.date.fromisoformat(SESSION),
                             capital_usd=None) if at_ibkr else None
    deps.twin_state = twin_dir(tmp_path, {"c4": {"shares": shares or {}, "cash": 0.0, "stale_sessions": 0}}, asof=ASOF)
    f = deps.twin_state / ASOF.isoformat() / "verify.json"                 # the fills that opened what is held
    f.write_text(json.dumps({**json.loads(f.read_text()), "bookings": [
        {"slug": "c4", "symbol": k, "shares": v, "price": 10.0, "kind": "fill"} for k, v in (shares or {}).items()]}))
    said = []
    deps.out = type("Out", (), {"write": lambda self, s: said.append(s), "flush": lambda self: None})()
    code = rn.run_session(_c4(), spec, deps)
    f = state / SESSION / "plan.json"
    return code, (json.loads(f.read_text()) if f.exists() else None), c, "".join(said)


def _net(plan, close):
    return sum(plan["targets"][f]["target"] * close[f] for f in FUNDS)


def test_these_sessions_run_the_live_spec():
    """Every hedged session here decides on the live file's own settings, not a copy that can drift from it."""
    assert spec_with()["frozen"] == {k: v for k, v in rn.load_spec(_c4().spec_path)["frozen"].items()
                                     if k != "_partnership_hedge_note"}


def test_the_fixture_books_use_real_names():
    assert set(FUNDS) < set(_spec()["frozen"]["universe"]) and "AMLP" not in _spec()["frozen"]["universe"]
    assert cef_partnership_hedge(spec_with()["frozen"])["symbol"] == "AMLP"


def test_the_plan_carries_the_hedge_order_priced_at_its_official_close(c4_world, monkeypatch, tmp_path):  # noqa: F811
    code, plan, c, said = go(tmp_path, monkeypatch, shares={"KYN": 2000})
    assert code == rn.EXIT_PLANNED, said
    assert plan["hedge"] == {"symbol": "AMLP", "close_date": ASOF.isoformat(), "asof": ASOF.isoformat(),
                             "close": CLOSE, "can_short": True, "can_trade": True}
    assert c.asked == [ASOF]                                               # no other day's price is asked for
    px = plan["closes"]
    assert px["AMLP"] == CLOSE
    net = _net(plan, px)
    assert abs(net) > 0.02 * plan["equity"]                                # else the test shows nothing
    assert abs(net + plan["targets"]["AMLP"]["target"] * CLOSE) <= 0.02 * plan["equity"] + 200
    (o,) = [o for o in plan["orders"] if o["symbol"] == "AMLP"]
    assert o["side"] == ("sell" if net > 0 else "buy") and o["est_price"] == CLOSE
    assert o["client_order_id"].startswith("c4-")
    # and the twin, which is what trades it, reads that plan as decided with the hedge in its targets
    from quantt.twin.books import read_session_book
    read = read_session_book("c4", tmp_path / "state" / "c4", dt.date.fromisoformat(SESSION), ASOF)
    assert read.status == "decided", read.why
    assert read.slugs[0].targets["AMLP"] == plan["targets"]["AMLP"]["target"] != 0 and read.closes["AMLP"] == CLOSE


def test_a_held_hedge_is_valued_and_its_corporate_actions_are_read(c4_world, monkeypatch, tmp_path):  # noqa: F811
    code, plan, c, said = go(tmp_path, monkeypatch, shares={"KYN": 2000, "AMLP": -300})
    assert code == rn.EXIT_PLANNED, said
    assert plan["targets"]["AMLP"]["current"] == -300
    assert plan["equity"] == pytest.approx(100_000 + 2000 * plan["closes"]["KYN"] - 300 * CLOSE)
    ca = plan["corporate_actions"]
    assert "AMLP" in ca["names"] and any("AMLP" in k[2] for k in c.calls if k[0] == "corporate_actions"), (ca, c.calls[-3:])


def test_a_day_without_its_close_keeps_the_hedge_and_buys_no_partnership_fund(c4_world, monkeypatch, tmp_path):  # noqa: F811
    from ops.schedule.nyse_calendar import previous_trading_day
    prev = previous_trading_day(ASOF)
    code, plan, c, said = go(tmp_path, monkeypatch, shares={"KYN": 100, "AMLP": -30}, prints={prev: 47.0})
    assert code == rn.EXIT_PLANNED, said
    assert c.asked == [ASOF, prev] and plan["hedge"]["can_trade"] is False
    assert plan["hedge"]["close_date"] == prev.isoformat() and plan["closes"]["AMLP"] == 47.0
    assert plan["targets"]["AMLP"]["target"] == -30
    assert not [o for o in plan["orders"] if o["symbol"] == "AMLP" or (o["symbol"] in FUNDS and o["side"] == "buy")]


def test_a_hedge_that_cannot_be_borrowed_opens_no_short_and_buys_no_partnership_fund(c4_world, monkeypatch, tmp_path):  # noqa: F811
    code, plan, c, said = go(tmp_path, monkeypatch, shares={"KYN": 100}, assets={"AMLP": {"shortable": False}})
    assert code == rn.EXIT_PLANNED, said
    assert plan["hedge"]["can_short"] is False
    assert not [o for o in plan["orders"] if (o["symbol"] == "AMLP" and o["side"] == "sell")
                or (o["symbol"] in FUNDS and o["side"] == "buy")]


def test_no_close_for_six_sessions_decides_nothing(c4_world, monkeypatch, tmp_path):  # noqa: F811
    code, plan, c, said = go(tmp_path, monkeypatch, prints={})
    assert code not in (rn.EXIT_PLANNED,) and "no official close" in said
    assert len(c.asked) == rn.HEDGE_CLOSE_SESSIONS + 1 and plan is None or plan["status"] != "decided"


def test_a_failed_read_is_retried_and_never_taken_for_a_day_without_a_close(c4_world, monkeypatch, tmp_path):  # noqa: F811
    from ops.schedule.nyse_calendar import previous_trading_day
    down = AlpacaHTTPError.__new__(AlpacaHTTPError)
    Exception.__init__(down, "HTTP 503")
    code, plan, c, said = go(tmp_path, monkeypatch, prints={ASOF: down, previous_trading_day(ASOF): 47.0})
    assert code != rn.EXIT_PLANNED and c.asked == [ASOF] and "503" in said


def test_the_key_is_refused_outside_the_twin(c4_world, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(Client, "account", rn_account)
    monkeypatch.setattr(Client, "positions", lambda self: type("P", (), {"qty": {}, "raw": []})())
    monkeypatch.setattr(Client, "orders", lambda self, **kw: [])
    code, plan, c, said = go(tmp_path, monkeypatch, at_ibkr=False)
    assert code != rn.EXIT_PLANNED and "not at the twin" in said and c.asked == []


def rn_account(self):
    from quantt.session.tests.test_run import FakeClient
    return FakeClient.account(self)


def test_without_the_key_the_session_never_asks_about_the_hedge(c4_world, monkeypatch, tmp_path):  # noqa: F811
    code, plan, c, said = go(tmp_path, monkeypatch, key=None, shares={"KYN": 2000})
    assert code == rn.EXIT_PLANNED, said
    assert c.asked == [] and ("asset", "AMLP") not in c.calls
    assert "hedge" not in plan and "AMLP" not in json.dumps(plan)
    p = rn.spec_params(spec_with(None))
    assert p["hedge"] is None and rn.traded(p) is p["universe"]
