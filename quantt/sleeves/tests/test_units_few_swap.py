"""The units ex-date pair becomes one small few-names book (planned 2026-12-29), rehearsed on the RELEASED
book file: the pair closes, the new book opens at $2,250, in one set. Synthetic prices. No file is changed."""
import pytest

from quantt.sleeves import config, net, promote
from quantt.sleeves import run as sr
from quantt.sleeves.tests.test_exdate_few_swap import _decide
from shadow.signals import cef_exdate as base
from shadow.signals import cef_exdate_few as sig
from shadow.tests.test_cef_exdate_few import ASOF, NAMES, _panels

NEW = "units_exdate_before_after_few"
# what the account holds that day: the uncapped pair if both units changes go in on one evening, else the capped pair
PAIRS = pytest.mark.parametrize("old", [{"units_exdate_after": base.after, "units_exdate_before_after": base.before_after},
                                        {"units_exdate_after_cap": base.after_capped, "units_exdate_before_after_cap": base.before_after_capped}])


def _units_day(old):
    """The released file on the day the units pair becomes one small book: what is held, and what each new decision wants."""
    cfg = config.load(sr.BOOK_PATH)
    assert not any(cfg.sleeve(s).enabled for s in old) and cfg.sleeve(NEW).enabled
    p, closes = _panels(NAMES[1::2][:25], NAMES[0:20:2]), dict.fromkeys(NAMES, 10.0)
    held = {s: net.sleeve_targets(fn(ASOF, p).to_dict(), cfg.sleeve(s).capital_usd, closes, {}, lambda s: True, lambda s: True)[0]
            for s, fn in old.items()}
    return cfg, held, {NEW: sig.units_before_after(ASOF, p).to_dict()}, closes


@PAIRS
def test_the_released_file_turns_the_units_pair_into_one_small_book_in_one_set(old):
    """Every other sleeve has no decision here, so it holds nothing and orders nothing."""
    cfg, held, want, closes = _units_day(old)
    assert promote.stage_of(cfg.sleeve(NEW)) == "QUARTER" and cfg.sleeve(NEW).capital_usd == 2250.0
    nt, after, orders, factor = _decide(cfg, held, want, closes, cfg.min_order_usd)
    assert factor == 1.0 and nt and set(after) == set(nt)                  # every dropped name is closed
    assert {s: after[s] for s in nt} == pytest.approx(nt, abs=2)           # a change under $25 waits
    usd = [q * closes[s] for s, q in after.items()]
    assert sum(map(abs, usd)) <= 2250.0 + 25 * len(usd) and abs(sum(usd)) <= 25 * len(usd)
    assert max(map(abs, usd)) <= 0.10 * 2250.0 + 25
    assert all(o.qty == int(o.qty) for o in orders) and len({(o.symbol, o.leg) for o in orders}) == len(orders)


@PAIRS
def test_a_held_name_with_no_close_keeps_the_old_units_book_on_beside_the_new_one(old):
    """The case the operator must not send: it is why the order check wants "flatten" and "decided"."""
    first, second = old
    cfg, held, want, closes = _units_day(old)
    gone = next(s for s in held[first] if s not in want[NEW])
    del closes[gone]
    plans = net.plan_sleeves(cfg, {s.slug: {"weights": want.get(s.slug, {})} for s in cfg.sleeves if s.enabled}, held, {}, closes,
                             lambda s: True, lambda s: True)
    by = {x.slug: x for x in plans}
    assert (by[first].action, by[second].action, by[NEW].action) == ("hold", "flatten", "decided")
    assert by[first].targets == held[first]
