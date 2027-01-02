"""scripts/ops/discount_jump_check.py: made-up panels; what it must catch, name and never pass over."""
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from scripts.ops import discount_jump_check as dj

DAYS = pd.bdate_range("2026-12-15", periods=8)
LAST = "2026-12-24"


def panels(root, book, close=None, nav=None, drop_nav=()):
    d = root / book
    d.mkdir()
    rows = [(t, tk) for t in DAYS for tk in ("AAA", "BBB")]
    px = pd.DataFrame(rows, columns=["date", "ticker"]).assign(close=9.5)
    nv = pd.DataFrame(rows, columns=["date", "ticker"]).assign(nav=10.0)
    for (i, tk), v in (close or {}).items():
        px.loc[(px["date"] == DAYS[i]) & (px["ticker"] == tk), "close"] = v
    for (i, tk), v in (nav or {}).items():
        nv.loc[(nv["date"] == DAYS[i]) & (nv["ticker"] == tk), "nav"] = v
    for i, tk in drop_nav:
        nv = nv[~((nv["date"] == DAYS[i]) & (nv["ticker"] == tk))]
    px.to_parquet(d / "cef_prices.parquet")
    nv.to_parquet(d / "cef_nav.parquet")


@pytest.mark.parametrize("c4, code, words", [
    ({}, 0, "no jump"),
    ({"close": {(7, "AAA"): 28.5}}, 1, "JUMP AAA 2026-12-24: discount moved +190.0"),      # a tripled close on the newest day
    ({"nav": {(7, "BBB"): 5.0}}, 1, "JUMP BBB 2026-12-24"),                                # a one-day NAV error
    ({"close": {(4, "AAA"): 28.5}}, 1, "JUMP AAA 2026-12-21"),                             # earlier in the window
    ({"close": {(7, "AAA"): 12.0}}, 0, "largest move 25.0"),                               # the largest genuine move
    ({"drop_nav": [(7, "AAA")]}, 2, "NOT CHECKED on 2026-12-24 (no close, no NAV, or no earlier day): AAA"),
    ({"close": {(7, "AAA"): float("nan")}}, 2, "NOT CHECKED"),
    ({"nav": {(5, "AAA"): 0.0}}, 2, "NOT CHECKED AAA 2026-12-22: no close above zero"),
    ({"close": {(5, "AAA"): 95.0}, "drop_nav": [(5, "AAA")]}, 2, "NOT CHECKED AAA 2026-12-22"),   # a wrong close hidden by a missing NAV
    ({"drop_nav": [(i, "AAA") for i in range(7)]}, 2, "NOT CHECKED on 2026-12-24"),                # nothing earlier to compare with
    ({"drop_nav": [(7, "AAA"), (7, "BBB")]}, 2, "closes end 2026-12-24, asset values 2026-12-23"),
])
def test_what_it_says(tmp_path, capsys, c4, code, words):
    panels(tmp_path, "cef_c4", **c4)
    panels(tmp_path, "cef")
    assert dj.main(LAST, tmp_path) == code
    assert words in capsys.readouterr().out


def test_a_missing_panel_is_not_measured_and_never_hides_a_jump(tmp_path, capsys):
    panels(tmp_path, "cef", close={(7, "AAA"): 28.5})
    assert dj.main(LAST, tmp_path) == 1 and "NOT MEASURED: cef_c4" in capsys.readouterr().out
    assert dj.main(LAST, tmp_path / "none") == 2


def test_an_old_panel_is_not_a_check_of_the_session_asked_for(tmp_path, capsys):
    panels(tmp_path, "cef_c4")
    panels(tmp_path, "cef")
    assert dj.main("2026-12-28", tmp_path) == 2 and "the session asked for is 2026-12-28" in capsys.readouterr().out


def test_empty_panels_are_not_measured(tmp_path):
    for b in ("cef_c4", "cef"):
        panels(tmp_path, b, drop_nav=[(i, tk) for i in range(8) for tk in ("AAA", "BBB")])
    assert dj.main(LAST, tmp_path) == 2


def test_it_runs_from_standard_input_without_the_repository(tmp_path):
    src = Path(dj.__file__).read_text()
    r = subprocess.run([sys.executable, "-B", "-I", "-", LAST], input=src, capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 2 and "NOT MEASURED" in r.stdout and not r.stderr
    for args in ([], ["2026-02-30"], ["2026-12-24", "x"]):         # 2, never 1: 1 is the word for a jump
        assert subprocess.run([sys.executable, "-B", "-I", "-", *args], input=src, capture_output=True, text=True, cwd=tmp_path).returncode == 2
    assert "to_parquet" not in src and "open(" not in src
