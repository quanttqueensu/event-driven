"""The ex-date books in few names: how many, which, how large, both sides equal, never one-sided.
Synthetic prices throughout. The swap into the live book file is tested in
quantt/sleeves/tests/test_exdate_few_swap.py."""
import datetime as dt

import pandas as pd
import pytest

from shadow import book as book_mod
from shadow import engine
from shadow.signals import cef_exdate as base
from shadow.signals import cef_exdate_few as sig
from shadow.tests.test_cef_exdate import DAYS, _ex, _px

D = dt.date
ASOF = DAYS[25]
NAMES = [f"F{99 - i}" for i in range(60)]           # F99 the most traded, F40 the least: NOT symbol order


def _panel(names=NAMES, days=DAYS[:26]):
    px = _px(days, syms=names)
    px["volume"] = px["symbol"].map({s: 1_000_000 - 10_000 * i for i, s in enumerate(names)})
    return px


def _panels(shorts, longs=(), names=NAMES):
    rows = [(DAYS[20], s, ASOF) for s in shorts] + [(DAYS[20], s, DAYS[28]) for s in longs]
    return {"px": _panel(names), "exdates": _ex(rows)}


def _check(w, min_weight):
    assert w[w > 0].sum() == pytest.approx(-w[w < 0].sum(), abs=1e-12)
    assert w.abs().max() <= base.MAX_NAME_WEIGHT + 1e-12
    assert w.abs().min() >= min_weight - 1e-9
    assert w.abs().sum() <= 1 + 1e-12


def test_a_full_side_holds_nineteen_funds_the_most_traded_first():
    shorts = NAMES[1::2][:25]
    w = sig.funds_after(ASOF, _panels(shorts))
    longs = [s for s in NAMES if s not in shorts]
    assert set(w[w < 0].index) == set(shorts[:19]) and set(w[w > 0].index) == set(longs[:19])
    assert w.abs().tolist() == pytest.approx([0.5 / 19] * 38)
    _check(w, sig.MIN_WEIGHT_FUNDS)


def test_one_short_is_capped_and_the_hedge_is_three_names_not_fifty_nine():
    w = sig.funds_after(ASOF, _panels(["F59"]))
    assert w.to_dict() == pytest.approx({"F59": -0.10, "F99": 0.10 / 3, "F98": 0.10 / 3, "F97": 0.10 / 3})
    assert len(base.after_capped(ASOF, _panels(["F59"]))) == 60          # the book it replaces


def test_every_pairing_of_side_sizes_is_balanced_capped_and_above_the_minimum():
    adv = {s: 100.0 - i for i, s in enumerate(NAMES)}
    for m in (sig.MIN_WEIGHT_FUNDS, sig.MIN_WEIGHT_UNITS):
        for nl in range(1, 31):
            for ns in range(1, 31):
                c = base._capped_book(set(NAMES[:nl]), set(NAMES[30:30 + ns]))
                w = sig.few(c, adv, m)
                _check(w, m)
                assert set(w.index) <= set(c.index) and ((w > 0) == (c[w.index] > 0)).all(), (nl, ns)
                assert w.abs().sum() == pytest.approx(c.abs().sum()), (nl, ns)     # fewer names, the same dollars


def test_an_empty_side_is_flat_and_an_ex_date_not_yet_seen_is_not_traded():
    assert sig.funds_after(ASOF, _panels([])).empty
    assert sig.funds_before_after(ASOF, _panels(["F91"])).empty             # a short, no long
    assert sig.units_before_after(ASOF, _panels([], ["F91"])).empty         # a long, no short


def test_the_both_sides_books_take_only_names_near_their_own_ex_date():
    p = _panels(["F91", "F93"], ["F92", "F50"])
    for fn in (sig.funds_before_after, sig.units_before_after):
        assert fn(ASOF, p).to_dict() == pytest.approx({"F91": -0.10, "F93": -0.10, "F92": 0.10, "F50": 0.10})


def test_a_side_too_small_for_one_name_makes_the_book_flat():
    adv = {"AAA": 1.0, "BBB": 1.0}
    assert sig.few(pd.Series({"AAA": 0.05, "BBB": -0.05}), adv, 0.06).empty


def test_where_the_cap_binds_on_one_side_the_other_is_scaled_to_match():
    """At a minimum equal to the cap a 0.19 side holds one name, 0.10 of the book; the other side,
    0.30 over three names, must come down to it, or the book would be a market bet."""
    adv = dict(zip("ABCDE", (5.0, 4.0, 3.0, 2.0, 1.0)))
    w = sig.few(pd.Series({"A": 0.095, "B": 0.095, "C": -0.10, "D": -0.10, "E": -0.10}), adv, 0.10)
    assert w.to_dict() == pytest.approx({"A": 0.10, "C": -0.10 / 3, "D": -0.10 / 3, "E": -0.10 / 3})


def test_a_tie_in_volume_goes_to_the_symbol_so_two_runs_agree():
    c = base._capped_book({"BBB", "AAA", "CCC", "DDD"}, {"ZZZ"})
    adv = dict.fromkeys(c.index, 1.0)
    w = sig.few(c, adv, 0.05)
    assert sorted(w.index) == ["AAA", "BBB", "ZZZ"] == sorted(sig.few(c[::-1], adv, 0.05).index)


@pytest.mark.parametrize("bad", [0.0, -0.01, 0.11])
def test_a_minimum_outside_zero_to_the_cap_refuses(bad):
    with pytest.raises(ValueError, match="min_weight"):
        sig.few(base._capped_book({"AAA"}, {"BBB"}), {"AAA": 1.0, "BBB": 1.0}, bad)


def test_a_name_that_cannot_be_ranked_is_named_and_a_later_row_trips_the_alignment_check():
    with pytest.raises(ValueError, match="ZZZ"):
        sig._adv(_panel(), {"F99", "ZZZ"}, ASOF)
    with pytest.raises(AssertionError):
        sig._adv(_panel(days=DAYS[:27]), {"F99"}, ASOF)


BOOKS = {"cef_exdate_after_few": ("cef_exdate_after_cap", sig.funds_after),
         "cef_exdate_before_after_few": ("cef_exdate_before_after_cap", sig.funds_before_after),
         "units_exdate_before_after_few": ("units_exdate_before_after", sig.units_before_after)}


def test_each_book_is_paired_with_the_book_it_could_replace_on_the_same_panels():
    """No refresh of its own, as for the capped books: it must decide on the panels its original
    fetched minutes earlier, so it has to sort after that original (test_cef_exdate.py says why)."""
    loaded = book_mod.load_all(engine.REPO / "shadow" / "books")
    books, order = {b.slug: b for b in loaded}, [b.slug for b in loaded]
    for slug, (pair, fn) in BOOKS.items():
        b, o, src = books[slug], books[pair], books[slug.removesuffix("_few")]
        assert b.signal_fn() is fn and b.compare_to == pair
        assert (b.panels, b.fill, b.notional_usd, b.card) == (o.panels, o.fill, o.notional_usd, o.card)
        assert b.refresh == () and len(src.refresh) == 2 and order.index(src.slug) < order.index(slug)
        assert (b.started, b.enabled, b.public) == (D(2026, 12, 28), True, False)
