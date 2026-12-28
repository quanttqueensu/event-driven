"""The optional book keys (public, decides, compare_to): absent means what every book did before; bad values refuse."""
import json
from pathlib import Path

import pytest

from shadow import book as book_mod

BOOKS = Path(__file__).resolve().parents[1] / "books"
C4 = ("c4_mirror", "c4_spy_hedge")
# Born after the optional keys and carrying them (team lead 2026-12-02, the CIO review); each is
# pinned by its own test: the capped ex-date books and cef_exdate_after_pcef in test_cef_exdate.py, specdiv_wait_beta in
# test_specdiv_beta.py, core_rates_hedge in test_rates_regime.py, borrow_collect in test_ibkr_borrow.py,
# c4_fee_cut, c4_fee_cut_cefetf, c4_pcef_hedge and c4_pcef_const (2026-12-05/06) in test_c4_fee_cut.py.
LATER = ("cef_exdate_after_cap", "cef_exdate_before_after_cap", "units_exdate_after_cap",
         "units_exdate_before_after_cap", "specdiv_wait_beta", "core_rates_hedge", "borrow_collect", "c4_fee_cut",
         "c4_fee_cut_cefetf", "c4_pcef_hedge", "c4_pcef_const",
         # 2026-12-05, the CEF after-ex variants: pinned in test_cef_exdate_variants.py
         "cef_exdate_after_yield", "cef_exdate_after_cap_yield", "cef_exdate_after_cap_risk", "cef_exdate_after_pcef",
         "cef_exdate_dear_pcef",      # 2026-12-28: pinned in test_cef_exdate_dear.py
         # 2026-12-24, three more unit-trust sponsors: pinned in test_uit_termination_other.py
         "uit_termination_other",
         "bondcef_taxloss_season", "bondcef_taxloss_season_ief",     # pinned in test_bondcef_taxloss.py
         "specdiv_wait_median",     # 2026-12-28, pinned in test_specdiv_median.py
         # 2026-12-28, C4's rule with an AMLP hedge, and its copy: pinned in test_c4_amlp_hedge.py
         "c4_amlp_hedge", "c4_amlp_hedge_hold", "c4_rule_copy")
BASE = {"slug": "t1", "card": "none", "signal": "shadow.tests._signals:last_return", "fill": "next_close",
        "panels": {}, "refresh": [], "notional_usd": 1_000_000, "started": "2026-01-05", "enabled": True}
# 2026-12-29, the ex-date books in few names: pinned in test_cef_exdate_few.py
LATER += ("cef_exdate_after_few", "cef_exdate_before_after_few", "units_exdate_before_after_few")


def _write(d, **over):
    raw = {**BASE, **over}
    f = d / f"{raw['slug']}.json"
    f.write_text(json.dumps(raw))
    return f


def test_the_eleven_other_books_carry_no_new_key_and_load_as_before():
    others = [p for p in sorted(BOOKS.glob("*.json")) if p.stem not in C4 + LATER]
    assert len(others) == 11
    for p in others:
        assert not set(json.loads(p.read_text())) & set(book_mod.OPTIONAL), p.name
        b = book_mod.load(p)
        assert (b.public, b.decides, b.compare_to) == (True, "any", None)


def test_the_c4_books_are_private_decide_in_the_morning_and_refresh_once_in_slug_order():
    books = {b.slug: b for b in book_mod.load_all(BOOKS)}
    order = [b.slug for b in book_mod.load_all(BOOKS)]
    assert order.index("c4_mirror") < order.index("c4_spy_hedge")      # the mirror's refresh runs first
    m, h = books["c4_mirror"], books["c4_spy_hedge"]
    assert (m.public, m.decides, h.public, h.decides) == (False, "morning", False, "morning")
    assert m.refresh and h.refresh == () and h.compare_to == "c4_mirror" and m.compare_to is None


@pytest.mark.parametrize("over, match", [
    ({"public": "no"}, "public"),
    ({"decides": "evening"}, "decides"),
    ({"compare_to": "t1"}, "compare_to"),
    ({"compare_to": "Bad Slug"}, "compare_to"),
])
def test_a_bad_optional_key_refuses(tmp_path, over, match):
    with pytest.raises(book_mod.BookError, match=match):
        book_mod.load(_write(tmp_path, **over))


def test_compare_to_must_name_a_book_with_the_same_notional(tmp_path):
    _write(tmp_path, slug="aa", compare_to="bb")
    with pytest.raises(book_mod.BookError, match="same notional"):
        book_mod.load_all(tmp_path)
    _write(tmp_path, slug="bb", notional_usd=5)
    with pytest.raises(book_mod.BookError, match="same notional"):
        book_mod.load_all(tmp_path)
    _write(tmp_path, slug="bb")
    assert [b.slug for b in book_mod.load_all(tmp_path)] == ["aa", "bb"]
