"""The release that moves specdiv_wait to specdiv_wait_median, rehearsed on the RELEASED book file: the old sleeve
closes, the new one opens, in one set of orders, and only the difference trades. Synthetic prices."""
import datetime as dt
import json

from quantt.session import decide as dec
from quantt.sleeves import config, net, promote
from quantt.sleeves import run as sr
from quantt.twin import combine
from shadow import engine

OLD, NEW = "specdiv_wait", "specdiv_wait_median"


def test_the_old_sleeve_is_off_the_new_one_is_on_the_ladder_and_the_session_count_is_waived():
    cfg = config.load(sr.BOOK_PATH)
    old, new = cfg.sleeve(OLD), cfg.sleeve(NEW)
    assert (old.enabled, new.enabled, new.promotion_waived) == (False, True, True)
    assert promote.stage_of(new) == "QUARTER" and new.capital_usd == old.capital_usd == 6_560.0 and new.family == old.family
    books = {s: json.loads((engine.REPO / "shadow" / "books" / f"{s}.json").read_text()) for s in (OLD, NEW)}
    assert books[NEW]["enabled"] and books[NEW]["compare_to"] == OLD and books[OLD]["enabled"]     # the old one fetches the panels


def test_one_set_closes_what_the_new_book_drops_and_keeps_what_both_hold():
    cfg = config.load(sr.BOOK_PATH)
    old, new = cfg.sleeve(OLD), cfg.sleeve(NEW)
    names = [f"N{chr(65 + i // 26)}{chr(65 + i % 26)}" for i in range(5)]
    closes = {**{s: 12.5 for s in names}, "IWM": 250.0}
    can = lambda s: True                                                              # noqa: E731
    w_old = {**{s: 0.1 for s in names}, "IWM": -0.1 * len(names)}
    keep = names[1:]
    w_new = {**{s: 0.1 for s in keep}, "IWM": -0.1 * len(keep)}
    held = {OLD: net.sleeve_targets(w_old, old.capital_usd, closes, {}, can, can)[0]}
    decs = {s.slug: {"weights": w_new if s.slug == NEW else {}} for s in cfg.sleeves if s.enabled}
    plans, factor, _ = net.apply_limits(cfg, net.plan_sleeves(cfg, decs, held, {}, closes, can, can), closes, 170_500.0)
    by = {p.slug: p for p in plans}
    assert by[OLD].action == "flatten" and not by[OLD].targets and factor == 1.0
    nt, pos = net.net_targets(plans), dict(held[OLD])
    uni = sorted(set(nt) | set(pos))
    d = dec.decide([sr._target(s, nt.get(s, 0)) for s in uni], pos, 170_500.0, closes, dict.fromkeys(uni, True),
                   session_date=dt.date(2026, 12, 31), universe=uni, cid_prefix="events", min_trade_usd=cfg.min_order_usd,
                   time_in_force="day")
    after = dict(pos)
    for o in d.orders:
        after[o.symbol] = after.get(o.symbol, 0) + (o.qty if o.side == "buy" else -o.qty)
    after = {s: q for s, q in after.items() if q}
    assert not set(names[:1]) & set(after) and set(after) == set(keep) | {"IWM"}
    assert all(abs(after[s] - nt[s]) * closes[s] < cfg.min_order_usd for s in nt)      # only noise is left waiting
    assert len(d.orders) <= cfg.max_orders and len({o.symbol for o in d.orders}) == len(d.orders)
    assert {o.symbol for o in d.orders} == {names[0], "IWM"}                          # the refused name and its hedge, nothing else


def test_a_change_too_small_to_trade_stays_under_the_old_slug_so_the_check_runs_until_it_is_empty():
    """Why the settings note asks for the check on every session until the old sleeve is empty: a one-share change is held,
    booked to the old slug; if a name in it then has no close, the old slug holds while the new one opens in full."""
    cfg = config.load(sr.BOOK_PATH)
    can = lambda s: True                                                              # noqa: E731
    w = {"AAA": 0.1, "DDD": 0.1, "IWM": -0.2}
    decs = {s.slug: {"weights": w if s.slug == NEW else {}} for s in cfg.sleeves if s.enabled}
    held = {OLD: net.sleeve_targets(w, cfg.sleeve(OLD).capital_usd, {"AAA": 12.5, "DDD": 12.5, "IWM": 250.0}, {}, can, can)[0]}
    closes = {"AAA": 12.7, "DDD": 12.5, "IWM": 250.0}
    ev = lambda ps: [combine.SlugPlan(combine.EVENTS_PREFIX + p.slug, p.action, p.why, dict(p.targets)) for p in ps]      # noqa: E731
    led = {combine.EVENTS_PREFIX + k: v for k, v in held.items()}
    plans, small = combine.apply_events_minimum(ev(net.plan_sleeves(cfg, decs, held, {}, closes, can, can)), led, closes,
                                                cfg.min_order_usd)
    left = {p.slug.removeprefix(combine.EVENTS_PREFIX): p.targets for p in plans}
    assert "AAA" in small and left[OLD]["AAA"] == held[OLD]["AAA"] and "AAA" not in left[NEW]
    by = {p.slug: p for p in net.plan_sleeves(cfg, decs, {OLD: left[OLD]}, {}, {**closes, "AAA": float("nan")}, can, can)}
    assert by[OLD].action == "hold"                                                   # the state the check must catch
