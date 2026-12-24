"""Regenerate sample_snapshot.json: the exporter run on the synthetic state of dashboard/tests/synth.py.

    python3 -m dashboard.fixtures.make_fixture

Every number is invented (synthetic: true). The test suite checks the committed file is what this
produces, so the fixture cannot drift from the exporter.

THE SAMPLE IS THE RECORD AT IBKR (2026-12-24). It was the Alpaca-era state, and since the page shows IBKR's
record only (2026-12-03) a local build of it was a page with no portfolio. `alpaca_era` is that state still,
for the tests of the exporter's Alpaca reading and of the page's rules on a short record.
"""
import datetime as dt
import json
import tempfile
from pathlib import Path

from dashboard import export as E
from dashboard.tests import synth

NOW = dt.datetime(2026, 12, 23, 23, 20, tzinfo=dt.timezone.utc)
ALPACA_NOW = dt.datetime(2026, 11, 23, 23, 20, tzinfo=dt.timezone.utc)
FIXTURE = Path(__file__).resolve().parent / "sample_snapshot.json"


def _export(make_state, now: dt.datetime) -> dict:
    with tempfile.TemporaryDirectory() as d:
        st, sb = make_state(Path(d))
        snap = E.export(st, sb, now)
    snap["synthetic"] = True
    return snap


def make() -> dict:
    return _export(synth.make_ibkr_state, NOW)


def alpaca_era() -> dict:
    return _export(synth.make_state, ALPACA_NOW)


if __name__ == "__main__":
    FIXTURE.write_text(json.dumps(make(), indent=1, sort_keys=True) + "\n")
    print(f"wrote {FIXTURE}")
