"""Special dividends with the ordinary-day test: one heavy session does not make a thin name tradable, and
nothing else changes from `specdiv_wait`. Synthetic."""
import json

import pandas as pd

from shadow import book, engine
from shadow.signals import specdiv, specdiv_median as sig
from shadow.tests.test_specdiv import DAYS, EX, SEEN, _ev, _px


def _panels(asof, px, ev):
    return {"px": px[px["date"].dt.date <= asof], "specdivs": ev[ev["first_seen"].dt.date <= asof]}


def _both(asof, px=None, ev=None):
    p = _panels(asof, _px() if px is None else px, _ev() if ev is None else ev)
    return specdiv.wait(asof, p), sig.wait_median(asof, p)


def _set(px, sym, day, **kw):
    m = (px["symbol"] == sym) & (px["date"].dt.date == day)
    for k, v in kw.items():
        px.loc[m, k] = v
    return px


def test_one_heavy_session_passes_the_live_rule_and_not_this_one():
    px = _set(_px(close=1.0, volume=9_000), "ACME", SEEN, close=3.0, volume=1e8)
    live, med = _both(SEEN, px, _ev(amount=0.50))
    assert not live.empty and med.empty


def test_each_floor_is_judged_by_itself():
    thin = _set(_px(close=50.0, volume=100), "ACME", SEEN, volume=1e7)            # price fine, ordinary day $5,000
    cheap = _set(_px(close=1.0, volume=1e8), "ACME", SEEN, close=3.0)             # volume fine, ordinary close $1
    for px in (thin, cheap):
        live, med = _both(SEEN, px, _ev(amount=0.60))
        assert not live.empty and med.empty


def test_a_name_that_passes_on_an_ordinary_day_is_held_as_the_live_book_holds_it():
    px = _set(_px(close=50.0, volume=10_000), "ACME", SEEN, volume=1e7)           # exactly $500,000 on the median day
    for d in DAYS[:28]:
        live, med = _both(d, px)
        pd.testing.assert_series_equal(live, med)
    assert not _both(SEEN, px)[1].empty and _both(DAYS[DAYS.index(EX) - 2], px)[1].empty


def test_it_is_judged_once_at_first_sight():
    """A thin name does not become tradable because it traded heavily after the news."""
    px = _set(_px(close=50.0, volume=100), "ACME", SEEN, volume=1e7)
    m = (px["symbol"] == "ACME") & (px["date"].dt.date > SEEN)
    px.loc[m, "volume"] = 1e7
    assert _both(DAYS[16], px)[1].empty


def test_a_refused_name_leaves_its_share_to_the_others():
    syms = [f"N{i}" for i in range(6)]
    ev = pd.concat([_ev(sym=s, i=k) for k, s in enumerate(syms)], ignore_index=True)
    px = _px(syms)
    m = px["symbol"] == "N0"
    px.loc[m, "volume"] = 100
    _set(px, "N0", SEEN, volume=1e7)
    live, med = _both(SEEN, px, ev)
    assert live["N1"] == 0.5 / 6 and med["N1"] == 0.10 and "N0" not in med.index and med["IWM"] == -0.5


def test_the_book_file_is_private_and_paired_with_the_live_books_simulation():
    raw = {s: json.loads((engine.REPO / "shadow" / "books" / f"{s}.json").read_text())
           for s in ("specdiv_wait", "specdiv_wait_median")}
    n, o = raw["specdiv_wait_median"], raw["specdiv_wait"]
    assert (n["panels"], n["notional_usd"], n["refresh"]) == (o["panels"], o["notional_usd"], [])
    assert (n["public"], n["compare_to"], n["enabled"]) == (False, "specdiv_wait", True)
    order = [b.slug for b in book.load_all(engine.REPO / "shadow" / "books")]
    assert order.index("specdiv_wait") < order.index("specdiv_wait_median")
    assert book.load(engine.REPO / "shadow" / "books" / "specdiv_wait_median.json").signal_fn() is sig.wait_median
