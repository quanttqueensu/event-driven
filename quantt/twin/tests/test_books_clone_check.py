"""The twin reads three book files from the BOOKS' clone (quantt/twin/books.py BOOKS_CLONE_FILES),
the events one through the events runner's loader, which refuses a key it does not know.
`run.check_books_clone` reads them as the send does, and `python3 -m quantt.twin check-books-clone`
is the twin installer's form of it (the ops tab, 2026-12-04: a books release adding `deal_screen`
while the twin is older would make every twin send refuse). Files only; no network, no state."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from quantt.sleeves.config import ConfigError
from quantt.twin import books, run
from quantt.twin.__main__ import main

REPO = Path(__file__).resolve().parents[3]


def _clone(tmp_path, extra_key=None) -> Path:
    for rel in books.BOOKS_CLONE_FILES:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    if extra_key:
        p = tmp_path / "ops/sleeves/events_sleeves.json"
        doc = json.loads(p.read_text())
        doc[extra_key] = {"mode": "off"}
        p.write_text(json.dumps(doc))
    return tmp_path


def test_the_released_book_files_read(tmp_path):
    got = run.check_books_clone(_clone(tmp_path))
    assert got["events_min_order_usd"] == run.events_min_usd(REPO)
    assert set(got["ca_mode"]) == {"cef", "c4"}


def test_a_key_the_loader_does_not_know_refuses_as_the_send_would(tmp_path):
    with pytest.raises(ConfigError, match="deal_screen"):
        run.check_books_clone(_clone(tmp_path, "deal_screen"))


def test_the_twins_own_settings_are_read_with_them(tmp_path, monkeypatch, capsys):
    """A switch its loader refuses would fail every phase; the installer must refuse it first."""
    clone = _clone(tmp_path / "books")
    assert run.check_books_clone(clone)["twin_settings"]["hold_one_name"] is False
    bad = tmp_path / "ibkr_twin.json"
    bad.write_text(json.dumps({**json.loads((REPO / "ops/twin/ibkr_twin.json").read_text()), "hold_one_name": "true"}))
    monkeypatch.setattr(run.config.load, "__defaults__", (bad,))
    with pytest.raises(run.config.ConfigError, match="hold_one_name 'true'"):
        run.check_books_clone(clone)
    assert main(["check-books-clone", "--clone", str(clone)]) == 1
    assert "FAIL check-books-clone" in capsys.readouterr().out


def test_the_command_passes_and_fails_by_its_exit(tmp_path, capsys):
    assert main(["check-books-clone", "--clone", str(_clone(tmp_path / "a"))]) == 0
    assert capsys.readouterr().out.startswith("PASS check-books-clone")
    assert main(["check-books-clone", "--clone", str(_clone(tmp_path / "b", "deal_screen"))]) == 1
    assert "FAIL check-books-clone" in capsys.readouterr().out
