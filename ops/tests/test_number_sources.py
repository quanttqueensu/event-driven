"""ops/number_sources.py: every number the live books run on is classed in ops/number_sources.csv."""
from __future__ import annotations

from ops import number_sources


def _row(**kw):
    return {**{"file": "a.py", "key": "X", "class": "evidence", "stale": "", "source": "ops/number_sources.py", "note": ""}, **kw}


HAVE = {("a.py", "X")}


def test_every_live_number_is_classed_and_sourced():
    assert number_sources.problems(number_sources.read_register(), number_sources.found()) == []


def test_a_new_number_a_dropped_one_and_a_repeat_are_named():
    assert number_sources.problems([], HAVE) == ["not in ops/number_sources.csv: a.py X"]
    assert number_sources.problems([_row()], set()) == ["no longer in the file: a.py X"]
    assert any("listed 2 times" in p for p in number_sources.problems([_row(), _row()], HAVE))


def test_a_class_needs_its_source_or_its_reason():
    assert number_sources.problems([_row()], HAVE) == []
    assert number_sources.problems([_row(source="private:report")], HAVE) == []
    assert any("names no source" in p for p in number_sources.problems([_row(source="")], HAVE))
    assert any("does not exist" in p for p in number_sources.problems([_row(source="no/such.md")], HAVE))
    assert any("does not say why" in p for p in number_sources.problems([_row(**{"class": "unsupported"}, source="")], HAVE))
    assert any("is not one of" in p for p in number_sources.problems([_row(**{"class": "guess"})], HAVE))


def test_a_text_row_must_still_be_in_its_file():
    ok = _row(file="ops/number_sources.py", key="text:REGISTER = REPO")
    assert number_sources.problems([ok, _row()], HAVE) == []
    gone = number_sources.problems([_row(file="ops/number_sources.py", key="text:" + "zz" * 9), _row()], HAVE)
    assert len(gone) == 1 and gone[0].startswith("text no longer in the file")


def test_settings_keys_skip_notes_flags_and_the_old_evidence_block():
    got = number_sources.settings_keys({"a": 1, "_n": 2, "b": {"c": 0.5, "on": True, "s": "3"}, "evidence": {"x": 9},
                                 "l": [1, 2], "o": [{"q": 1}, {"r": 2}]})
    assert got == {"a", "b.c", "l", "o[].q", "o[].r"}


def test_module_names_reads_tuples_and_arithmetic_and_skips_paths():
    src = "A, B = 1, 2\nC: float = -0.5\nD = 2 + 1\nE = 'x'\nF = P.parents[1]\nlow = 3\ndef f():\n    G = 1\nH = Decimal('0.35')\n"
    assert number_sources.module_names(src) == {"A", "B", "C", "D", "H"}
