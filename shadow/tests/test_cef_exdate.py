"""The ex-date books: which ex-dates a decision uses, eligibility, never one-sided, and,
through the engine, that the short earns exactly X+1..X+3 and the long X-3..X-1.
Also the point-in-time panel: an ex-date not yet seen cannot be traded. Synthetic data.

The capped books (team lead 2026-12-02): no name above MAX_NAME_WEIGHT, sides balanced, gross
at most 1, an empty side flat; and the UNCAPPED functions pinned bit for bit, because the live
events book trades their decisions until next week's release switches it."""
import datetime as dt
import json

import pandas as pd
import pytest

from ops.schedule.nyse_calendar import is_trading_day
from shadow import book as book_mod
from shadow import engine
from shadow.fetch import exdates
from shadow.signals import cef_exdate as sig

D = dt.date
DAYS = [d.date() for d in pd.bdate_range("2026-03-02", "2026-04-17") if is_trading_day(d.date())]
SYMS = ["AAA", "BBB", "CCC", "DDD", "EEE"]


def _px(days=DAYS, syms=SYMS, close=10.0, volume=200_000):
    return pd.DataFrame([{"date": pd.Timestamp(d), "symbol": s, "close": close, "volume": volume}
                         for d in days for s in syms])


def _ex(rows):
    return pd.DataFrame([{"first_seen": pd.Timestamp(fs), "symbol": s, "ex_date": pd.Timestamp(x), "amount": 0.1}
                         for fs, s, x in rows], columns=["first_seen", "symbol", "ex_date", "amount"])


def test_the_dates_a_decision_uses_step_over_a_weekend():
    fri = D(2026, 3, 13)
    assert sig.post_dates(fri) == {D(2026, 3, 12), fri, D(2026, 3, 16)}
    assert sig.pre_dates(fri) == {D(2026, 3, 18), D(2026, 3, 19), D(2026, 3, 20)}


def test_eligibility_needs_price_liquidity_and_a_print_today():
    asof = DAYS[25]
    px = _px(DAYS[:26])
    px.loc[px["symbol"] == "AAA", "close"] = 1.5                         # under $2
    px.loc[px["symbol"] == "BBB", "volume"] = 10_000                     # $100k a day
    px = px[~((px["symbol"] == "CCC") & (px["date"] == pd.Timestamp(asof)))]   # no print today
    assert sig.eligible(px, asof) == ["DDD", "EEE"]
    assert sig.eligible(px[px["date"] < pd.Timestamp(asof)], asof) == []        # panel does not reach asof


def test_after_shorts_post_ex_funds_and_longs_the_rest():
    asof = DAYS[25]
    px = _px(DAYS[:26])
    ex = _ex([(DAYS[20], "AAA", asof), (DAYS[20], "BBB", DAYS[24]), (DAYS[20], "CCC", DAYS[22])])
    w = sig.after(asof, {"px": px, "exdates": ex})
    assert w[["AAA", "BBB"]].tolist() == [-0.25, -0.25]                  # X = D and X = D-1
    assert w[["CCC", "DDD", "EEE"]].tolist() == pytest.approx([1 / 6] * 3)   # X = D-3 is out of the window
    assert w.sum() == pytest.approx(0.0) and w.abs().sum() == pytest.approx(1.0)


def test_a_one_sided_day_is_flat():
    asof = DAYS[25]
    px = _px(DAYS[:26])
    assert sig.after(asof, {"px": px, "exdates": _ex([])}).empty                      # nothing to short
    ex = _ex([(DAYS[20], "AAA", asof)])
    assert sig.before_after(asof, {"px": px, "exdates": ex}).empty                    # a short, no long


def test_before_after_takes_both_sides_and_a_fund_in_both_windows_is_short():
    asof = DAYS[25]
    px = _px(DAYS[:26])
    ex = _ex([(DAYS[20], "AAA", asof), (DAYS[20], "BBB", DAYS[28]), (DAYS[20], "CCC", DAYS[30]),
              (DAYS[20], "AAA", DAYS[29])])                              # AAA: post-ex now and pre-ex for its next
    w = sig.before_after(asof, {"px": px, "exdates": ex})
    assert w.to_dict() == {"BBB": 0.25, "CCC": 0.25, "AAA": -0.5}


def _run_book(tmp_path, signal, ex_rows):
    px = _px()
    st = tmp_path / "state"
    (st / "panels").mkdir(parents=True)
    px.to_parquet(st / "panels" / "px.parquet")
    _ex(ex_rows).to_parquet(st / "panels" / "ex.parquet")
    f = tmp_path / "bk.json"
    f.write_text(json.dumps({"slug": "bk", "card": "x", "signal": f"shadow.signals.cef_exdate:{signal}",
        "panels": {"px": {"path": "px.parquet", "date_col": "date", "required_asof": True},
                   "exdates": {"path": "ex.parquet", "date_col": "first_seen", "required_asof": False}},
        "refresh": [], "fill": "next_close", "notional_usd": 1_000_000, "started": DAYS[1].isoformat(), "enabled": True}))
    b = book_mod.load(f)
    for d in DAYS[21:-1]:
        engine.decide(b, st, d, now=dt.datetime.combine(d, dt.time(18, 50), tzinfo=engine.NY))
    marks = px.rename(columns={})[["date", "symbol", "close"]].assign(dividend=0.0)
    return b, st, {r["date"]: r for r in engine.mark(b, st, marks)}


def _weights_held_on(st, rows, day):
    asof = rows[str(day)]["decision_asof"]
    return json.loads((st / "bk" / "decisions" / f"{asof}.json").read_text())["weights"] if asof else {}


def test_through_the_engine_the_short_is_held_over_x_plus_1_to_x_plus_3(tmp_path):
    X = DAYS[26]
    b, st, rows = _run_book(tmp_path, "after", [(DAYS[10], "AAA", X)])
    short_days = [d for d in DAYS[24:-1] if _weights_held_on(st, rows, d).get("AAA", 0) < 0]
    assert short_days == [DAYS[27], DAYS[28], DAYS[29]]                  # X+1, X+2, X+3


def test_through_the_engine_the_long_is_held_over_x_minus_3_to_x_minus_1(tmp_path):
    X, Y = DAYS[30], DAYS[24]                                            # BBB's earlier ex-date supplies a short
    b, st, rows = _run_book(tmp_path, "before_after", [(DAYS[10], "AAA", X), (DAYS[10], "BBB", Y),
                            (DAYS[10], "CCC", DAYS[26]), (DAYS[10], "DDD", DAYS[28]), (DAYS[10], "EEE", DAYS[30])])
    long_days = [d for d in DAYS[24:-1] if _weights_held_on(st, rows, d).get("AAA", 0) > 0]
    assert long_days and set(long_days) <= {DAYS[27], DAYS[28], DAYS[29]}    # only ever X-3..X-1
    assert DAYS[29] in long_days


def test_an_ex_date_first_seen_after_the_decision_cannot_be_traded(tmp_path):
    X = DAYS[26]
    # first seen ON the ex-date: the decisions at X-1 (which earn X+1) never saw it
    b, st, rows = _run_book(tmp_path, "after", [(X, "AAA", X), (DAYS[10], "BBB", DAYS[40 % len(DAYS)])])
    assert _weights_held_on(st, rows, DAYS[27]).get("AAA", 0) == 0       # X+1 missed
    assert _weights_held_on(st, rows, DAYS[28]).get("AAA", 0) < 0        # X+2 caught: decided at X, after it was seen


def test_the_ex_date_panel_only_ever_adds_rows():
    t1, t2 = D(2026, 3, 2), D(2026, 3, 3)
    a = exdates.merge(None, [{"symbol": "AAA", "ex_date": D(2026, 3, 13), "amount": 0.1}], t1)
    b = exdates.merge(a, [{"symbol": "AAA", "ex_date": D(2026, 3, 13), "amount": 0.1},
                          {"symbol": "BBB", "ex_date": D(2026, 3, 16), "amount": 0.2}], t2)
    assert len(b) == 2 and b.iloc[0]["first_seen"] == pd.Timestamp(t1) and b.iloc[1]["first_seen"] == pd.Timestamp(t2)
    c = exdates.merge(b, [{"symbol": "AAA", "ex_date": D(2026, 3, 13), "amount": 0.12}], D(2026, 3, 4))
    assert len(c) == 3 and (c.iloc[:2].values == b.values).all()         # a revised amount is a new row


def test_both_book_files_load_and_point_at_these_signals():
    for slug, fn in (("cef_exdate_after", sig.after), ("cef_exdate_before_after", sig.before_after)):
        b = book_mod.load(engine.REPO / "shadow" / "books" / f"{slug}.json")
        assert b.signal_fn() is fn and b.notional_usd == 1_000_000 and len(b.refresh) == 2
        assert {p.name: (p.date_col, p.required_asof) for p in b.panels} == {
            "px": ("date", True), "exdates": ("first_seen", False), "exdates_seen": ("date", True)}


# ------------------------------------------------------------------ the capped books (2026-12-02)

SYMS12 = SYMS + ["FFF", "GGG", "HHH", "III", "JJJ", "KKK", "LLL"]
CAP = 0.10        # the value the team lead's ruling was shadow-tested at; the module constant must match


def _pin_cases():
    """(case, function name, asof, panels). The two fixtures above, the one-short day the cap was
    ruled for (in 5 and 12 names), a three-long one-short day, and both one-sided days."""
    asof = DAYS[25]
    px5, px12 = _px(DAYS[:26]), _px(DAYS[:26], syms=SYMS12)
    return [
        ("after_two_shorts", "after", asof, {"px": px5, "exdates": _ex(
            [(DAYS[20], "AAA", asof), (DAYS[20], "BBB", DAYS[24]), (DAYS[20], "CCC", DAYS[22])])}),
        ("after_one_short", "after", asof, {"px": px5, "exdates": _ex([(DAYS[20], "AAA", asof)])}),
        ("after_one_short_of_12", "after", asof, {"px": px12, "exdates": _ex([(DAYS[20], "AAA", DAYS[24])])}),
        ("before_after_mixed", "before_after", asof, {"px": px5, "exdates": _ex(
            [(DAYS[20], "AAA", asof), (DAYS[20], "BBB", DAYS[28]), (DAYS[20], "CCC", DAYS[30]), (DAYS[20], "AAA", DAYS[29])])}),
        ("before_after_one_each", "before_after", asof, {"px": px5, "exdates": _ex(
            [(DAYS[20], "AAA", asof), (DAYS[20], "BBB", DAYS[28])])}),
        ("before_after_three_longs_one_short", "before_after", asof, {"px": px12, "exdates": _ex(
            [(DAYS[20], "AAA", asof), (DAYS[20], "BBB", DAYS[28]), (DAYS[20], "CCC", DAYS[29]), (DAYS[20], "DDD", DAYS[30])])}),
        ("after_flat", "after", asof, {"px": px5, "exdates": _ex([])}),
        ("before_after_flat", "before_after", asof, {"px": px5, "exdates": _ex([(DAYS[20], "AAA", asof)])}),
    ]


# The ORIGINAL `after` / `before_after` on each case, computed from origin/shadow 9c87554's
# shadow/signals/cef_exdate.py loaded on its own (not this file's module), as (symbol,
# float.hex(weight)) in the Series' own order: exact bits, exact order. Regenerate only with a
# ruling to change the live books' rule.
_SIXTH, _QUARTER, _HALF, _EIGHTH, _ELEVENTH_OF_HALF = (
    "0x1.5555555555555p-3", "0x1.0000000000000p-2", "0x1.0000000000000p-1", "0x1.0000000000000p-3", "0x1.745d1745d1746p-5")
PINNED = {
    "after_two_shorts": [("CCC", _SIXTH), ("DDD", _SIXTH), ("EEE", _SIXTH), ("AAA", "-" + _QUARTER), ("BBB", "-" + _QUARTER)],
    "after_one_short": [("BBB", _EIGHTH), ("CCC", _EIGHTH), ("DDD", _EIGHTH), ("EEE", _EIGHTH), ("AAA", "-" + _HALF)],
    "after_one_short_of_12": [(s, _ELEVENTH_OF_HALF) for s in SYMS12[1:]] + [("AAA", "-" + _HALF)],
    "before_after_mixed": [("BBB", _QUARTER), ("CCC", _QUARTER), ("AAA", "-" + _HALF)],
    "before_after_one_each": [("BBB", _HALF), ("AAA", "-" + _HALF)],
    "before_after_three_longs_one_short": [("BBB", _SIXTH), ("CCC", _SIXTH), ("DDD", _SIXTH), ("AAA", "-" + _HALF)],
    "after_flat": [],
    "before_after_flat": [],
}


def test_the_uncapped_functions_are_pinned_bit_for_bit():
    """WHY: the live events book trades these four books' decisions until next week's release.
    A cap that leaked into `_book` would change what it trades tonight; this fails first."""
    for case, fn, asof, panels in _pin_cases():
        w = getattr(sig, fn)(asof, panels)
        assert w.dtype == float, case
        assert [(s, float.hex(float(v))) for s, v in w.items()] == PINNED[case], case


def test_the_cap_binds_on_a_one_short_day():
    """The case ruled on: one fund to short. Uncapped it is half the book; capped it is CAP, and
    the longs are scaled down to the same total, spread equally."""
    for case, n_long in (("after_one_short", 4), ("after_one_short_of_12", 11)):
        _, _, asof, panels = next(c for c in _pin_cases() if c[0] == case)
        w = sig.after_capped(asof, panels)
        assert w["AAA"] == pytest.approx(-CAP)
        longs = w.drop("AAA")
        assert len(longs) == n_long and longs.tolist() == pytest.approx([CAP / n_long] * n_long)
        assert w.sum() == pytest.approx(0.0) and w.abs().sum() == pytest.approx(2 * CAP)
    _, _, asof, panels = next(c for c in _pin_cases() if c[0] == "before_after_three_longs_one_short")
    w = sig.before_after_capped(asof, panels)
    assert w.to_dict() == pytest.approx({"AAA": -CAP, "BBB": CAP / 3, "CCC": CAP / 3, "DDD": CAP / 3})


def test_capped_sides_balance_gross_at_most_one_and_no_name_above_the_cap():
    """Every pairing of side sizes up to 30: no name above the cap, the sides equal (dollar
    neutral), gross at most 1; and where the cap binds on neither side, `_book`'s weights exactly."""
    assert sig.MAX_NAME_WEIGHT == CAP
    names = [f"S{i:02d}" for i in range(60)]
    for nl in range(1, 31):
        for ns in range(1, 31):
            longs, shorts = set(names[:nl]), set(names[30:30 + ns])
            w = sig._capped_book(longs, shorts)
            assert w.abs().max() <= CAP + 1e-15, (nl, ns)
            assert w[w > 0].sum() == pytest.approx(-w[w < 0].sum(), abs=1e-15), (nl, ns)
            assert w.abs().sum() <= 1.0 + 1e-12, (nl, ns)
            assert set(w.index) == longs | shorts and (w[sorted(longs)] > 0).all() and (w[sorted(shorts)] < 0).all()
            if 0.5 / nl <= CAP and 0.5 / ns <= CAP:
                assert w.to_dict() == sig._book(longs, shorts).to_dict(), (nl, ns)


def test_an_empty_side_is_flat_and_one_name_on_it_is_capped():
    """Capping never makes a book one-sided: a side with no name is flat, as uncapped. The
    moment that side has one name, the name is capped, not half the book."""
    asof = DAYS[25]
    px = _px(DAYS[:26])
    assert sig.after_capped(asof, {"px": px, "exdates": _ex([])}).empty                 # nothing to short
    one = _ex([(DAYS[20], "AAA", asof)])
    assert sig.before_after_capped(asof, {"px": px, "exdates": one}).empty              # a short, no long
    assert sig._capped_book(set(), {"AAA"}).empty and sig._capped_book({"AAA"}, set()).empty
    assert sig.after_capped(asof, {"px": px, "exdates": one})["AAA"] == pytest.approx(-CAP)
    ba = _ex([(DAYS[20], "AAA", asof), (DAYS[20], "BBB", DAYS[28])])
    assert sig.before_after_capped(asof, {"px": px, "exdates": ba}).to_dict() == pytest.approx({"AAA": -CAP, "BBB": CAP})


@pytest.mark.parametrize("bad", [0.0, -0.1, 0.51])
def test_a_cap_outside_zero_to_half_refuses(monkeypatch, bad):
    monkeypatch.setattr(sig, "MAX_NAME_WEIGHT", bad)
    with pytest.raises(ValueError, match="MAX_NAME_WEIGHT"):
        sig._capped_book({"AAA"}, {"BBB"})


def test_through_the_engine_the_capped_short_is_held_x_plus_1_to_x_plus_3_at_the_cap(tmp_path):
    """The same dates as the uncapped book (the cap changes size, never timing), at CAP."""
    X = DAYS[26]
    b, st, rows = _run_book(tmp_path, "after_capped", [(DAYS[10], "AAA", X)])
    held = {d: _weights_held_on(st, rows, d) for d in DAYS[24:-1]}
    short_days = [d for d, w in held.items() if w.get("AAA", 0) < 0]
    assert short_days == [DAYS[27], DAYS[28], DAYS[29]]                  # X+1, X+2, X+3
    for d in short_days:
        assert held[d]["AAA"] == pytest.approx(-CAP) and sum(held[d].values()) == pytest.approx(0.0)


CAPPED_BOOKS = {"cef_exdate_after_cap": ("cef_exdate_after", "after_capped"),
                "cef_exdate_before_after_cap": ("cef_exdate_before_after", "before_after_capped"),
                "units_exdate_after_cap": ("units_exdate_after", "after_capped"),
                "units_exdate_before_after_cap": ("units_exdate_before_after", "before_after_capped")}


def test_the_four_capped_book_files_mirror_their_uncapped_book():
    """Same panels, fill, notional and card as the book each is compared to, so the private
    scoreboard's pair differs only in the cap; private, started on the ruling's day.

    NO REFRESH OF ITS OWN (2026-12-02). The nightly run loads books in file-name order
    (`book.load_all`) and refreshes then decides each in turn, so a capped book that re-fetched
    would decide on a Yahoo pull a minute newer than its original's, and the pair would then read
    "different panels" on any session where the provider changed a bar between the two pulls.
    With no refresh it decides on exactly the panels its original has just fetched, and the
    nightly Yahoo load does not double. That holds only while each capped file sorts directly
    after its original and the original refreshes: asserted here, so a rename that broke it fails."""
    loaded = book_mod.load_all(engine.REPO / "shadow" / "books")   # also checks compare_to
    books, order = {b.slug: b for b in loaded}, [b.slug for b in loaded]
    for slug, (orig, fn) in CAPPED_BOOKS.items():
        c, o = books[slug], books[orig]
        assert c.signal_fn() is getattr(sig, fn) and c.signal == f"shadow.signals.cef_exdate:{fn}"
        assert (c.panels, c.fill, c.notional_usd, c.card) == (o.panels, o.fill, o.notional_usd, o.card)
        assert c.refresh == () and len(o.refresh) == 2
        assert order.index(slug) == order.index(orig) + 1, (slug, orig)
        assert (c.started, c.enabled, c.public, c.decides, c.compare_to) == (D(2026, 12, 2), True, False, "any", orig)
        assert o.signal_fn() is getattr(sig, fn.replace("_capped", ""))     # the live books still read the uncapped rule


# ---- the capped after-book with one ETF as its long leg

def test_the_pcef_book_has_the_capped_books_shorts_and_one_long():
    asof = DAYS[25]
    px = _px(DAYS[:26])
    for names in (["AAA"], ["AAA", "BBB"], ["AAA", "BBB", "CCC"]):
        panels = {"px": px, "exdates": _ex([(DAYS[20], s, asof) for s in names])}
        cap, w = sig.after_capped(asof, panels), sig.after_capped_pcef(asof, panels)
        pd.testing.assert_series_equal(w[w < 0], cap[cap < 0])
        assert list(w[w > 0].index) == ["PCEF"]
        assert w.sum() == pytest.approx(0.0) and w.abs().sum() == pytest.approx(cap.abs().sum())


def test_the_pcef_book_is_flat_when_the_capped_book_is():
    asof = DAYS[25]
    assert sig.after_capped_pcef(asof, {"px": _px(DAYS[:26]), "exdates": _ex([])}).empty


def test_the_pcef_book_refuses_a_universe_that_holds_the_etf():
    asof = DAYS[25]
    panels = {"px": _px(DAYS[:26], SYMS + ["PCEF"]), "exdates": _ex([(DAYS[20], "AAA", asof)])}
    with pytest.raises(ValueError, match="PCEF"):
        sig.after_capped_pcef(asof, panels)


def test_the_pcef_book_file_differs_from_the_capped_book_only_in_its_own_keys():
    books = book_mod.Path(book_mod.__file__).parent / "books"
    a, b = (json.loads((books / f"{s}.json").read_text()) for s in ("cef_exdate_after_cap", "cef_exdate_after_pcef"))
    assert {k for k in a if a[k] != b[k]} == {"slug", "card", "signal", "started", "compare_to"}
    assert b["signal"] == "shadow.signals.cef_exdate:after_capped_pcef" and b["compare_to"] == a["slug"]
    assert b["public"] is False
