"""Moving a live ex-date sleeve to a few-names book (shadow/signals/cef_exdate_few.py), rehearsed on
the RELEASED book file: the old sleeves off and a new one on must load, sit on the ladder, open
the new book and CLOSE every old position however small. Synthetic prices. No file is changed."""
import datetime as dt
import json

import pytest

from quantt.session import decide as dec
from quantt.sleeves import config, net, promote
from quantt.sleeves import run as sr
from shadow import engine
from shadow.signals import cef_exdate as base
from shadow.signals import cef_exdate_few as sig
from shadow.tests.test_cef_exdate_few import ASOF, BOOKS, NAMES, _panels

D = dt.date


def _swapped(tmp_path, off, new):
    """The released book file with `off` disabled and `new` = [(slug, full, capital)] on. `off` may
    already be off and `new` already listed, so that a later release's own swap does not break this."""
    raw = json.loads(sr.BOOK_PATH.read_text())
    assert set(off) <= {s["slug"] for s in raw["sleeves"]}
    raw["sleeves"] = [s for s in raw["sleeves"] if s["slug"] not in {n[0] for n in new}]
    for s in raw["sleeves"]:
        s["enabled"] = s["enabled"] and s["slug"] not in off
    raw["sleeves"] += [{"slug": s, "family": s.split("_")[0] + "_exdate", "full_capital_usd": f, "backtest_vol_annual": 0.05,
                        "capital_usd": c, "enabled": True, "modelled_fill_cost_bp": 15.0} for s, f, c in new]
    f = tmp_path / "events_sleeves.json"
    f.write_text(json.dumps(raw))
    return config.load(f)


def _decide(cfg, held, weights, closes, min_usd):
    decs = {s.slug: {"weights": weights.get(s.slug, {})} for s in cfg.sleeves if s.enabled}
    plans = net.plan_sleeves(cfg, decs, held, {}, closes, lambda s: True, lambda s: True)
    plans, factor, _ = net.apply_limits(cfg, plans, closes, 170_500.0)
    nt, pos = net.net_targets(plans), {}
    for sh in held.values():
        for s, q in sh.items():
            pos[s] = pos.get(s, 0) + q
    pos = {s: q for s, q in pos.items() if q}
    uni = sorted(set(nt) | set(pos))
    d = dec.decide([sr._target(s, nt.get(s, 0)) for s in uni], pos, 170_500.0, closes, dict.fromkeys(uni, True),
                   session_date=D(2026, 4, 9), universe=uni, cid_prefix="events", min_trade_usd=min_usd, time_in_force="day")
    after = dict(pos)
    for o in d.orders:
        after[o.symbol] = after.get(o.symbol, 0) + (o.qty if o.side == "buy" else -o.qty)
    return nt, {s: q for s, q in after.items() if q}, d.orders, factor


def test_the_swap_closes_the_old_sleeves_and_opens_the_new_one_in_one_set(tmp_path):
    old, twin = "cef_exdate_after_cap", "cef_exdate_before_after_cap"
    cfg = _swapped(tmp_path, [old, twin], [("cef_exdate_after_few", 132_000.0, 33_000.0)])
    assert promote.stage_of(cfg.sleeve("cef_exdate_after_few")) == "QUARTER"
    p = _panels(NAMES[1::2][:25], NAMES[0:20:2])
    closes = dict.fromkeys(NAMES, 10.0)
    held = {s: net.sleeve_targets(fn(ASOF, p).to_dict(), c, closes, {}, lambda s: True, lambda s: True)[0]
            for s, fn, c in ((old, base.after_capped, 33_000.0), (twin, base.before_after_capped, 24_250.0))}
    want = {"cef_exdate_after_few": sig.funds_after(ASOF, p).to_dict()}
    nt, after, orders, factor = _decide(cfg, held, want, closes, cfg.min_order_usd)
    assert factor == 1.0 and len(nt) == 38 and set(after) == set(nt)       # every dropped name is closed
    assert {s: q for s, q in after.items() if s in nt} == pytest.approx(nt, abs=2)   # a change under $25 waits
    assert len(orders) <= cfg.max_orders and len({(o.symbol, o.leg) for o in orders}) == len(orders)


def test_the_swap_to_the_one_etf_hedge_leaves_the_shorts_and_one_long(tmp_path):
    """The hedge book's own swap: PCEF is new to the account, is half the sleeve, and sits inside max_name_usd."""
    cfg = _swapped(tmp_path, ["cef_exdate_after_cap", "cef_exdate_before_after_cap"],
                   [("cef_exdate_after_pcef", 132_000.0, 33_000.0)])
    p, closes = _panels(NAMES[1::2][:25]), {**dict.fromkeys(NAMES, 10.0), base.LONG_ETF: 20.0}
    held = {"cef_exdate_after_cap": net.sleeve_targets(base.after_capped(ASOF, p).to_dict(), 33_000.0, closes, {},
                                                       lambda s: True, lambda s: True)[0]}
    nt, after, orders, factor = _decide(cfg, held, {"cef_exdate_after_pcef": base.after_capped_pcef(ASOF, p).to_dict()},
                                        closes, cfg.min_order_usd)
    assert factor == 1.0 and nt[base.LONG_ETF] == 825 and [s for s, q in after.items() if q > 0] == [base.LONG_ETF]
    assert sum(q < 0 for q in after.values()) == 25 and 825 * 20.0 <= cfg.max_name_usd


def test_why_the_setting_is_not_raised_instead_a_small_position_would_be_stranded(tmp_path):
    """The rule this module exists to avoid: at a $900 `min_order_usd` the order path holds what it
    should close. If decide.py ever lets closing orders through, this fails and the docstring is due a change."""
    cfg = _swapped(tmp_path, ["cef_exdate_after_cap"], [("cef_exdate_after_few", 132_000.0, 33_000.0)])
    held, closes = {"cef_exdate_after_cap": {"F40": 20}}, dict.fromkeys(NAMES, 10.0)       # $200, no longer wanted
    assert _decide(cfg, held, {}, closes, 900)[1] == {"F40": 20}
    assert _decide(cfg, held, {}, closes, cfg.min_order_usd)[1] == {}


def test_nothing_that_trades_today_reads_the_new_books():
    """The no-op: the released file names no few book, and the live sleeves' signals are the old module's."""
    cfg = config.load(sr.BOOK_PATH)
    assert {pair for pair, _ in BOOKS.values()} <= set(cfg.slugs)
    assert not set(BOOKS) & set(cfg.slugs)
    assert all("cef_exdate_few" not in json.loads((engine.REPO / "shadow" / "books" / f"{s}.json").read_text())["signal"]
               for s in cfg.slugs)
