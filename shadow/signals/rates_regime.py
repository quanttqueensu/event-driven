"""Core rates hedge, v1 from Ryan's deck (unconfirmed by him): IEF at -1.0 while DGS2 is RISING, else flat."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day
from shadow.engine import ShadowError, Unmeasured

# v1 (team lead, 2026-12-02, at the CIO review: shadow it now). Ryan's code exists nowhere the desk can read,
# so these are the deck's description (slides 26-27) turned into a rule by the execution seat, UNCONFIRMED by
# Ryan: he confirms or replaces them. A change is a new book or a new `started`, never an edit under a record.
CHANGE_OBS = 126          # x = latest DGS2 observation minus the one 126 OBSERVATIONS earlier (~6 months). Not
                          # sessions: H.15 publishes nothing on Columbus and Veterans Day, when NYSE opens
REF_OBS = 1_260           # x is ranked against x on the 1,260 observations before the latest (~5 years), the latest
                          # excluded, so a threshold never contains the value it judges
UPPER_PCT = 67.0          # x > this percentile: RISING. Strict: equal to a threshold is FLAT
LOWER_PCT = 33.0          # x < this percentile: FALLING. FALLING and FLAT are both flat in v1; the deck names three
PCT_METHOD = "linear"     # numpy's default (Hyndman-Fan type 7), named so the rule does not hang on a default
MAX_AGE_SESSIONS = 5      # the latest observation first seen by D more than this many sessions before D: Unmeasured,
                          # naming it. A stale label is never carried forward
HEDGE_WEIGHT = -1.0       # IEF while RISING, else nothing
# THE P&L IS A UNIT IEF OVERLAY (SIMULATED, like every shadow figure): -1.0 x the notional in IEF on RISING days.
# What it does for the core book, combined with the core's P&L at the core's measured rate beta, is computed
# offline from the two records; nothing here reads the core book or sizes to it.
# ALIGNMENT: FRED dates a value by its observation day and publishes it later (shadow/fetch/fred.py), so the book
# cuts this panel on `first_seen`, not `date`. Every row the signal gets has first_seen <= D and date <=
# first_seen (vintage() asserts both); the reference window ends strictly before the latest observation
# (regime() asserts it). LookaheadError is not Unmeasured: nothing is decided and the nightly prints an error.

PANEL = "dgs2"            # the book file's panel name
SYMBOL = "IEF"
RISING, FALLING, FLAT = "RISING", "FALLING", "FLAT"


class LookaheadError(AssertionError):
    """A row the decision could not have known: first seen after D, or dated after it was seen."""


def vintage(panel: pd.DataFrame, asof: dt.date) -> pd.Series:
    """The value of each observation date as known at `asof`: the row with the latest first_seen.
    Indexed by observation date, oldest first. Asserts the ALIGNMENT above, whatever cut the caller made."""
    need = {"date", "value", "first_seen"}
    if not need <= set(panel.columns):
        raise ShadowError(f"the {PANEL} panel needs columns {sorted(need)}; got {sorted(panel.columns)}")
    d = pd.to_datetime(panel["date"]).dt.date
    fs = pd.to_datetime(panel["first_seen"]).dt.date
    late = fs > asof
    if late.any():
        raise LookaheadError(f"{int(late.sum())} {PANEL} row(s) first seen after {asof} reached the signal, "
                             f"first seen {fs[late].min()}: the panel must be cut on first_seen")
    early = d > fs
    if early.any():
        raise LookaheadError(f"{int(early.sum())} {PANEL} row(s) dated after the session they were first seen, "
                             f"first {d[early].min()}")
    p = pd.DataFrame({"date": d, "first_seen": fs, "value": pd.to_numeric(panel["value"], errors="raise").astype(float)})
    if p.duplicated(["date", "first_seen"]).any():
        raise ShadowError(f"the {PANEL} panel holds two values for one date first seen in one session")
    if not np.isfinite(p["value"]).all():
        raise ShadowError(f"the {PANEL} panel holds a non-finite value on {p.loc[~np.isfinite(p['value']), 'date'].min()}; "
                          "the fetcher drops missing values, so this is a broken panel")
    return p.sort_values(["date", "first_seen"]).groupby("date")["value"].last()


def sessions_after(last: dt.date, asof: dt.date) -> int:
    """Exchange sessions s with last < s <= asof: how many sessions the latest observation is behind."""
    days = pd.bdate_range(last + dt.timedelta(days=1), asof)
    return sum(1 for x in days if is_trading_day(x.date()))


def label(x: float, lower: float, upper: float) -> str:
    if x > upper:
        return RISING
    if x < lower:
        return FALLING
    return FLAT


def regime(asof: dt.date, panel: pd.DataFrame) -> dict:
    """The label at `asof` and every figure behind it. Unmeasured if the latest observation is stale or the
    history is shorter than CHANGE_OBS + REF_OBS + 1 observations; never a label on less."""
    if not is_trading_day(asof):
        raise ValueError(f"{asof} is not a trading day; the engine decides on sessions only")
    s = vintage(panel, asof)
    if s.empty:
        raise Unmeasured(f"no {PANEL} observation first seen on or before {asof}")
    last = s.index[-1]
    age = sessions_after(last, asof)
    if age > MAX_AGE_SESSIONS:
        raise Unmeasured(f"{PANEL} is stale: its latest observation first seen by {asof} is {last}, "
                         f"{age} sessions before it (more than {MAX_AGE_SESSIONS}); no label")
    need = CHANGE_OBS + REF_OBS + 1
    if len(s) < need:
        raise Unmeasured(f"{PANEL} holds {len(s)} observations by {asof}; the rule needs {need}")
    v = s.to_numpy(float)
    # x on observation i is v[i] - v[i - CHANGE_OBS]; xs is indexed by observation i's date
    xs = pd.Series(v[CHANGE_OBS:] - v[:-CHANGE_OBS], index=s.index[CHANGE_OBS:])
    x = float(xs.iloc[-1])
    ref = xs.iloc[-(REF_OBS + 1):-1]
    # ALIGNMENT: REF_OBS values of x, every one dated strictly before the observation it judges
    if len(ref) != REF_OBS or not ref.index.max() < xs.index[-1]:
        raise LookaheadError(f"the reference window for {last} has {len(ref)} values ending {ref.index.max()}")
    lower, upper = (float(q) for q in np.percentile(ref.to_numpy(float), [LOWER_PCT, UPPER_PCT], method=PCT_METHOD))
    rows = panel.assign(_d=pd.to_datetime(panel["date"]).dt.date, _f=pd.to_datetime(panel["first_seen"]).dt.date)
    seen = rows.loc[rows["_d"] == last, "_f"].max()
    return {"asof": asof.isoformat(), "label": label(x, lower, upper), "x": x, "lower": lower, "upper": upper,
            "latest_date": last.isoformat(), "latest_first_seen": seen.isoformat(), "latest_value": float(v[-1]),
            "base_date": s.index[-1 - CHANGE_OBS].isoformat(), "base_value": float(v[-1 - CHANGE_OBS]),
            "ref_from": ref.index[0].isoformat(), "ref_to": ref.index[-1].isoformat(),
            "age_sessions": age, "n_obs": len(s), "version": "v1 (deck description; unconfirmed by Ryan)"}


def signal(asof: dt.date, panels: dict) -> pd.Series:
    if regime(asof, panels[PANEL])["label"] == RISING:
        return pd.Series({SYMBOL: HEDGE_WEIGHT})
    return pd.Series(dtype=float)


def main(argv=None) -> int:
    """`python3 -m shadow.signals.rates_regime --asof D`: the label and every figure behind it, on the engine's
    own cut of the panel. Read-only. The decision file keeps only the weight, so the label is read here."""
    from shadow import book as book_mod
    from shadow import engine
    ap = argparse.ArgumentParser(prog="python3 -m shadow.signals.rates_regime")
    ap.add_argument("--asof", type=dt.date.fromisoformat, required=True)
    ap.add_argument("--book", default="core_rates_hedge")
    a = ap.parse_args(argv)
    b = book_mod.load(engine.REPO / "shadow" / "books" / f"{a.book}.json")
    frames, _ = engine.load_panels(b, engine.state_dir(), a.asof)
    print(json.dumps(regime(a.asof, frames[PANEL]), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
