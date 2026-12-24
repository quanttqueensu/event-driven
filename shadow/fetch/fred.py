"""One FRED series as a point-in-time panel [date, value, first_seen] under <state>/panels/ (keyless CSV)."""
from __future__ import annotations

import argparse
import datetime as dt
import io
import re
import sys

import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day, previous_trading_day

from . import common

#     SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.fred DGS2      ->  <state>/panels/fred_DGS2.parquet
#
# WHY first_seen. FRED dates a value by the day it was observed and publishes it later (DGS2 for day D appeared
# at about 16:16 New York on D+1 on 2026-12-01; docs/REFERENCES.md 12fr), so a book that cut the panel on
# `date` could read a value it had not been given yet. The book cuts on `first_seen`, as the ex-date books do
# (shadow/fetch/exdates.py). The stamp is the SESSION a decision made at fetch time would carry: the nightly's
# own as-of rule (shadow/nightly.py asof_session), today's session from 16:30 New York, else the previous one.
# So the 18:50 run stamps what it decides on with that evening's session, and the 07:20 backstop with
# yesterday's, which it may use because it still writes before the fill. The first run stamps the whole
# history with its own session: those values were public long before, so the stamp is late, never early.
#
# Rows are only ever added. A value FRED changes for a date already held ("All data are subject to revision")
# is a NEW row with its own first_seen, and a reader takes the latest first_seen on or before its as-of date:
# what the desk knew then. "." or an empty field is a day H.15 did not publish: dropped, never filled.
# Every failure raises, naming it, and nothing is written; the book's staleness limit then refuses to decide.
# The parser is ported from scripts/gamma/fetch_fred.py (2026-10-11), not imported: that one writes a whole
# research file with no first_seen, and a nightly book should not change when a research script does.
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
USER_AGENT = "Mozilla/5.0 (compatible; fred-csv-fetch)"   # generic: no name of the desk leaves the machine
MISSING_MARKERS = {"", "."}
COLS = ["date", "value", "first_seen"]
TIMEOUT_S = 60


class FetchError(RuntimeError):
    """The source did not give something usable. Never answered with a default."""


def panel_name(sid: str) -> str:
    if not re.fullmatch(r"[A-Z0-9]+", sid):
        raise FetchError(f"series id {sid!r} must be FRED's upper-case letters and digits")
    return f"fred_{sid}.parquet"


def parse(sid: str, raw: str) -> pd.DataFrame:
    """FRED's CSV text as [date, value], sorted. "." and empty values are dropped, not filled; any other
    non-numeric value, a changed header, a duplicated date or no numeric row at all raises."""
    df = pd.read_csv(io.StringIO(raw), dtype=str, keep_default_na=False)
    if list(df.columns) not in (["observation_date", sid], ["DATE", sid]):
        raise FetchError(f"{sid}: unexpected header {list(df.columns)}; FRED changed the CSV schema. "
                         "Look at it before changing this parser.")
    vals = df[sid].str.strip()
    keep = ~vals.isin(MISSING_MARKERS)
    bad = vals[keep][pd.to_numeric(vals[keep], errors="coerce").isna()]
    if len(bad):
        raise FetchError(f"{sid}: {len(bad)} non-numeric value(s) that are not a missing marker, "
                         f"first {bad.iloc[0]!r} on {df.loc[bad.index[0], df.columns[0]]}")
    out = pd.DataFrame({
        "date": pd.to_datetime(df.loc[keep, df.columns[0]], format="%Y-%m-%d", errors="raise"),
        "value": pd.to_numeric(vals[keep], errors="raise").astype(float),
    }).sort_values("date").reset_index(drop=True)
    if out.empty:
        raise FetchError(f"{sid}: no numeric rows")
    if out["date"].duplicated().any():
        raise FetchError(f"{sid}: duplicated dates in the source, first {out.loc[out['date'].duplicated(), 'date'].iloc[0].date()}")
    return out


def download(sid: str, timeout: int = TIMEOUT_S) -> str:
    """The CSV text. Raises FetchError on any failure: a failed fetch is never an empty series."""
    if sid.startswith("BAML"):
        raise FetchError(f"{sid}: BAML* series truncate to about 3 years on the keyless endpoint "
                         "(docs/REFERENCES.md section 8); not fetched here")
    import urllib.request          # here, not at import: the tests import this module with no network
    url = URL.format(sid=sid)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="strict")
    except Exception as exc:       # noqa: BLE001 - re-raised, naming the URL; nothing is defaulted
        raise FetchError(f"{url} could not be fetched: {exc!r}") from exc


def seen_session(now: dt.datetime) -> dt.date:
    """The session a decision made at `now` would carry: today's from 16:30 New York, else the
    previous session (shadow/nightly.py `asof_session`, on the exchange calendar)."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    ny = now.astimezone(common.NY)
    if is_trading_day(ny.date()) and ny.time() >= common.SETTLE:
        return ny.date()
    return previous_trading_day(ny.date())


def merge(old: pd.DataFrame | None, obs: pd.DataFrame, stamp: dt.date) -> pd.DataFrame:
    """Add each observation not already held at the same value, stamped `stamp`. Never changes or drops an
    old row. Refuses a stamp earlier than one stored (first_seen only moves forward) and a source that no
    longer lists a date the panel holds (FRED's BAML* series silently cut themselves to three years on this
    endpoint, docs/REFERENCES.md section 8): look before storing anything.

    An observation dated after `stamp` is HELD BACK, not stored: stored with an earlier session's stamp it
    would be visible at an as-of date before its own date. A later run whose session reaches it stores it
    (yf_px's rule for a bar from a session not yet closed)."""
    ts = pd.Timestamp(stamp)
    ready = obs.loc[obs["date"] <= ts, ["date", "value"]]
    if old is None or old.empty:
        return ready.assign(first_seen=ts)[COLS].reset_index(drop=True)
    if list(old.columns) != COLS:
        raise FetchError(f"the stored panel has columns {list(old.columns)}, not {COLS}")
    old = old.copy()
    old["date"], old["first_seen"] = pd.to_datetime(old["date"]), pd.to_datetime(old["first_seen"])
    if ts < old["first_seen"].max():
        raise FetchError(f"stamp {stamp} is earlier than a stored first_seen {old['first_seen'].max().date()}: "
                         "first_seen only moves forward")
    vanished = sorted(set(old["date"]) - set(obs["date"]))
    if vanished:
        raise FetchError(f"the source no longer lists {len(vanished)} date(s) the panel holds, first "
                         f"{vanished[0].date()}, last {vanished[-1].date()}: truncated or revised away. "
                         "Look before storing anything")
    latest = old.sort_values(["date", "first_seen"]).groupby("date")[["value", "first_seen"]].last()
    prev = ready["date"].map(latest["value"])
    add = ready[prev.isna() | (prev.round(6) != ready["value"].round(6))]
    # A value changed within the session that first saw it (between the 18:50 and 20:50 runs) would be a second
    # row with the same first_seen, which no reader can order, and the signal refuses such a panel every night
    # after. So this run refuses instead, and the next session's run stores the change under its own stamp.
    same = add[add["date"].map(latest["first_seen"]) == ts]
    if len(same):
        raise FetchError(f"the source changed {len(same)} value(s) already first seen in session {stamp}, first "
                         f"{same['date'].iloc[0].date()}; stored by the next session's run")
    out = pd.concat([old[COLS], add.assign(first_seen=ts)[COLS]], ignore_index=True)
    return out.sort_values(["date", "first_seen"], kind="stable").reset_index(drop=True)


def main(argv=None, *, now: dt.datetime | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m shadow.fetch.fred")
    ap.add_argument("sid", help="the FRED series id, e.g. DGS2")
    a = ap.parse_args(argv)
    name = panel_name(a.sid)
    stamp = seen_session(now or dt.datetime.now(dt.timezone.utc))
    obs = parse(a.sid, download(a.sid))
    path = common.panels_dir() / name
    old = pd.read_parquet(path) if path.exists() else None
    out = merge(old, obs, stamp)
    common.write(out, name)
    n_new = len(out) - (0 if old is None else len(old))
    held = int((obs["date"] > pd.Timestamp(stamp)).sum())
    last = out.sort_values(["date", "first_seen"]).iloc[-1]
    print(f"{name}: {len(out):,} rows ({n_new} added, stamped {stamp}); {held} observation(s) dated after "
          f"{stamp} held back; latest {last['date'].date()} = {last['value']} first seen {last['first_seen'].date()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
