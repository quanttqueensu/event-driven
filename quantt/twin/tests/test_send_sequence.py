"""The twin's send order: a batch stopped by the clock must leave the small orders, never the large ones.

Synthetic orders only (CLAUDE.md: a test of our code, not a claim about the market)."""
import datetime as dt

import numpy as np
import pytest

from quantt.session.decide import transmit_sequence
from quantt.twin import combine
from quantt.twin.books import TwinRefused

DAY = dt.date(2026, 12, 14)


def order(sym, usd, leg=1, px=10.0):
    q = max(1, int(round(abs(usd) / px)))
    side = "buy" if usd > 0 else "sell"
    return combine.TwinOrder(sym, side, q, combine.order_ref(DAY, sym, leg), 0, 0, px, leg)


def a_day(seed, n=260, big=20):
    """Many small orders and a few large ones, the shape of a real day's list."""
    r = np.random.default_rng(seed)
    usd = np.r_[r.uniform(20, 900, n - big), r.uniform(3_000, 30_000, big)] * r.choice([-1, 1], n)
    return [order(f"S{i:03d}", u) for i, u in enumerate(usd)]


def unsent(seq, k):
    tot = sum(o.est_notional for o in seq)
    return sum(o.est_notional for o in seq[k:]) / tot


@pytest.mark.parametrize("seed", range(5))
def test_a_batch_stopped_by_the_clock_leaves_the_small_orders(seed):
    orders = a_day(seed)
    k = len(orders) - 20                                  # the 2026-12-14 stop: 241 of 261 went
    assert unsent(combine.send_sequence(orders), k) < 0.02
    assert unsent(transmit_sequence(orders), k) > 0.25    # the old order: the reason for this one


@pytest.mark.parametrize("seed", range(5))
def test_the_running_net_stays_within_the_largest_order_and_the_days_final_net(seed):
    orders = a_day(seed)
    net = np.cumsum([o.signed_qty * o.est_price for o in combine.send_sequence(orders)])
    bound = max(o.est_notional for o in orders) + abs(net[-1])
    assert np.abs(net).max() <= bound + 1e-6


def test_every_order_goes_once_and_the_sequence_does_not_depend_on_the_input_order():
    orders = a_day(7)
    a, b = combine.send_sequence(orders), combine.send_sequence(orders[::-1])
    assert a == b and sorted(o.order_ref for o in a) == sorted(o.order_ref for o in orders)


def test_a_large_change_of_side_goes_early_closing_leg_first():
    orders = a_day(3, n=60, big=5) + [order("FLIP", -300, 1), order("FLIP", -45_000, 2)]
    refs = [(o.symbol, o.leg) for o in combine.send_sequence(orders)]
    assert refs.index(("FLIP", 1)) < refs.index(("FLIP", 2)) <= 4


def test_an_opening_leg_without_its_closing_leg_refuses():
    with pytest.raises(TwinRefused, match="leg 2 without its leg 1"):
        combine.send_sequence([order("FLIP", -900, 2)])


def test_make_orders_uses_it():
    from quantt.twin.books import SlugPlan
    plans = [SlugPlan("cef", "trade", "", {"BIG": 900, "A": 1, "B": -2}, ())]
    seq, _ = combine.make_orders(plans, {}, DAY, {"BIG": 10.0, "A": 10.0, "B": 10.0})
    assert [o.symbol for o in seq] == ["A", "BIG", "B"]       # the probe, then the largest


@pytest.mark.parametrize("seed", range(5))
def test_the_first_order_is_the_smallest_so_a_dead_gateway_leaves_nothing_large(seed):
    """2026-11-27: the batch stopped at order 1, unacknowledged. That order must not be the largest."""
    orders = a_day(seed) + [order("FLIP", -5, 1), order("FLIP", -45_000, 2)]
    seq = combine.send_sequence(orders)
    alone = [o for o in orders if o.symbol != "FLIP"]
    assert seq[0].est_notional == min(o.est_notional for o in alone)
    assert seq[1].est_notional == max(o.est_notional for o in orders) or seq[1].symbol == "FLIP"


def test_a_list_of_one_change_of_side_still_goes_closing_leg_first():
    seq = combine.send_sequence([order("FLIP", -900, 2), order("FLIP", -300, 1)])
    assert [o.leg for o in seq] == [1, 2]
