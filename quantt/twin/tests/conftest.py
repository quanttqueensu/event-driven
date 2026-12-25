"""Every twin test runs on a fake account that holds no corporate-action residue, so it reads an empty
residue file; the shipped ops/twin/residues.json is pinned by test_residues.py, by its own path.

Set and restored by hand, not through `monkeypatch`: several tests call `monkeypatch.undo()` midway
(test_followups, test_release_check3), which would put the shipped file back under them."""
import json

import pytest

from quantt.twin import announced, residues


@pytest.fixture(autouse=True)
def _no_residues(tmp_path_factory):
    p = tmp_path_factory.mktemp("residues") / "residues.json"
    p.write_text(json.dumps({"residues": {}}))
    old = residues.RESIDUES_FILE
    residues.RESIDUES_FILE = p
    yield p
    residues.RESIDUES_FILE = old


@pytest.fixture(autouse=True)
def _nothing_announced(tmp_path_factory):
    """The shipped ops/twin/announced_distributions.json names real funds; a test announces its own."""
    p = tmp_path_factory.mktemp("announced") / "announced_distributions.json"
    p.write_text(json.dumps({"announced": []}))
    old = announced.ANNOUNCED_FILE
    announced.ANNOUNCED_FILE = p
    yield p
    announced.ANNOUNCED_FILE = old
