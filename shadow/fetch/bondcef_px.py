"""Three years of daily closes and volumes, share counts and the universe, for the bond-CEF season books.

    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.bondcef_px

Writes three panels under <state>/panels/, read by shadow/signals/bondcef_taxloss.py:
  bondcef_v1_px.parquet      [date, symbol, close, volume, adj_close] for every municipal and
                             taxable-bond member of shadow/universes/bondcef_v1.csv, and IEF, from
                             Yahoo (yf_px.fetch, adjusted=True), HIST_DAYS calendar days, rows dated
                             after the last closed session dropped, refetched whole when fetched.
  bondcef_v1_shares.parquet  [date, symbol, shares, shares_asof]: the latest point of Yahoo's
                             shares-outstanding history (yfinance `get_shares_full`) dated on or
                             before the last closed session, one row per symbol per fetch, dated by
                             that session; `shares_asof` is the date Yahoo gives the point itself,
                             often months earlier. A fetch before the next close (the 07:20 run) is
                             in time for the fill, so its rows belong to the session it decides on. Rows are only ever added; the signal uses the
                             latest row dated on or before its decision date. Yahoo's quote field
                             `sharesOutstanding` is not used: it was empty for 35 of 195 members on
                             2026-12-05, while every member had a history.
  bondcef_v1_groups.parquet  [date, symbol, group]: the universe file's members, dated by its
                             `built` column. A rebuilt file adds rows under its own date.

WHY ONLY IN THE SEASON. The books hold nothing outside the season and read these panels only on
their decision rows (the signal's `season_of`). So the network is used only when the price panel
must reach a later session: on the PRE_SESSIONS sessions before the decision date D and on D
itself (the panel must reach that session), and after D until X-2 only while the panel has not
reached D (a missed fetch). A night outside that window prints that it fetched nothing and exits 0.
The very first run fetches whatever the date, so every panel exists from the first night and the
engine never finds a file missing.

WHAT A BAD NIGHT COSTS (independent review, 2026-12-24). The portfolio formed on D is never re-formed,
so a gap on that night would last the season:
  * share counts are fetched first, so a price failure does not lose them, and on every run up to D's
    fill the members still without one are asked for again;
  * a symbol with no bar on the session is asked for once more, then left out and printed: the signal
    has no close for it on D and it is not eligible, as a fund with no row on D is not in the research;
  * if IEF or more than MAX_LATE symbols have no bar, the panel is NOT written: the books refuse to
    decide that night and the next run asks again.
A symbol with no share count is printed; the signal refuses to decide (Unmeasured) if such a fund is
otherwise eligible.

Requests: one Yahoo chart request per symbol for prices (a second for a symbol that came back
empty) and one fundamentals-timeseries request per member for the share count
(query1/query2.finance.yahoo.com), plus yfinance's cookie and crumb requests. No key.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gc
import sys
import time

import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day, previous_trading_day
from shadow.signals import bondcef_taxloss as sig

from . import common, yf_px

UNIVERSE = "bondcef_v1"
HIST_DAYS = 1160              # calendar days: sig.WINDOW sessions with room for missing bars
PRE_SESSIONS = 5
MAX_LATE = 5                  # members that may lack the session's bar before the panel is refused (0 of 195 on 2026-12-23)
BATCH = 10                    # symbols per price download (price_history)
PX, SHARES, GROUPS = f"{UNIVERSE}_px.parquet", f"{UNIVERSE}_shares.parquet", f"{UNIVERSE}_groups.parquet"


def members(path=None) -> pd.DataFrame:
    """[date, symbol, group] of the universe file's municipal and taxable-bond rows."""
    p = path or common.engine.REPO / "shadow" / "universes" / f"{UNIVERSE}.csv"
    rows = [r for r in csv.DictReader(open(p)) if r["group"] in sig.GROUPS]
    if not rows:
        raise ValueError(f"{p}: no member in {sig.GROUPS}")
    df = pd.DataFrame({"date": pd.to_datetime([r["built"] for r in rows]),
                       "symbol": [r["symbol"] for r in rows], "group": [r["group"] for r in rows]})
    if df["symbol"].duplicated().any() or df["date"].nunique() != 1:
        raise ValueError(f"{p}: duplicate symbols or more than one build date")
    if sig.HEDGE in set(df["symbol"]):
        raise ValueError(f"{p}: {sig.HEDGE} is the hedge, not a member")
    return df


def last_session(now: dt.datetime | None = None) -> dt.date:
    """The latest closed exchange session (common.last_closed_date, moved back off a closed day)."""
    d = common.last_closed_date(now)
    while not is_trading_day(d):
        d = previous_trading_day(d)
    return d


def must_reach(session: dt.date) -> dt.date | None:
    """The session the price panel must reach when `session` is the latest closed one, or None
    outside the fetch window (module docstring)."""
    for y in (session.year, session.year - 1):
        D, X = sig.decision_date(y), sig.exit_date(y)
        first = sig.sessions_ending(D, PRE_SESSIONS + 1)[0]
        if first <= session <= D:
            return session
        if D < session <= previous_trading_day(previous_trading_day(X)):
            return D
    return None


def fetch_reason(have_last: dt.date | None, session: dt.date) -> str | None:
    """Why the price panel is fetched now, or None to leave it."""
    if have_last is None:
        return "no price panel yet"
    want = must_reach(session)
    if want is not None and have_last < want:
        return f"the price panel ends {have_last}; the season needs {want}"
    return None


def add_rows(old: pd.DataFrame | None, new: pd.DataFrame) -> pd.DataFrame:
    """Rows of `new` whose (date, symbol) is not in `old`, added to it. Never changes an old row."""
    if old is None or old.empty:
        return new.reset_index(drop=True)
    o = old.copy()
    key_o = set(zip(pd.to_datetime(o["date"]), o["symbol"]))
    keep = [(d, s) not in key_o for d, s in zip(pd.to_datetime(new["date"]), new["symbol"])]
    return pd.concat([o, new[keep]], ignore_index=True).sort_values(["date", "symbol"]).reset_index(drop=True)


def price_history(symbols: list, last: dt.date) -> pd.DataFrame:
    """yf_px.fetch over BATCH symbols at a time, joined and sorted as one download would be.

    WHY. The shadow job shares a small VM with the IBKR Gateway, and one frame of about 200 symbols, six fields
    and three years was the job's largest fetch. A batch in which Yahoo has nothing for any symbol raises, like
    an empty download, and nothing is written."""
    parts = []
    for i in range(0, len(symbols), BATCH):
        parts.append(yf_px.fetch(symbols[i:i + BATCH], HIST_DAYS, last, adjusted=True))
        gc.collect()        # yfinance's per-symbol objects refer to each other and otherwise pile up
    out = pd.concat(parts, ignore_index=True)
    parts.clear()
    return out.sort_values(["date", "symbol"], ignore_index=True)


def no_bar(px: pd.DataFrame, symbols: list, day: dt.date) -> list:
    """Symbols with no row dated `day`."""
    return sorted(set(symbols) - set(px.loc[pd.to_datetime(px["date"]).dt.date == day, "symbol"]))


def share_counts(symbols: list, since: dt.date, until: dt.date) -> pd.DataFrame:
    """[symbol, shares, shares_asof]: the latest positive point of each symbol's Yahoo shares
    history from `since` to `until`. A symbol with none is left out (and printed by the caller)."""
    import yfinance as yf
    out = []
    for s in symbols:
        try:
            h = yf.Ticker(s).get_shares_full(start=since.isoformat())
        except Exception as e:      # noqa: BLE001 - one symbol's failure is printed and that symbol left out
            print(f"  shares {s}: {type(e).__name__}")
            continue
        if h is None or not len(h):
            continue
        h = h[(h > 0) & (h.index.date <= until)].sort_index()
        if len(h):
            out.append({"symbol": s, "shares": float(h.iloc[-1]),
                        "shares_asof": pd.Timestamp(h.index[-1]).tz_localize(None).normalize()})
    return pd.DataFrame(out, columns=["symbol", "shares", "shares_asof"])


def short_history(px: pd.DataFrame, old: pd.DataFrame | None, symbols: list) -> list:
    """Members the signal's row rule will leave out, named, and any whose history this fetch
    shortened against the stored panel.

    WHY. On 2026-12-06 Yahoo returned ACP from 2026-11-27 only (6 rows); the fetch a day earlier
    had 798 rows from 2023-10-02. Whole-panel refetches then drop a liquid member from the
    cross-section by the 252-row rule with nothing said. The fetch keeps what Yahoo gives (no
    splice of an older fetch: a re-keyed history may be on a new basis); it names the loss."""
    n = px.groupby("symbol").size()
    out = []
    for s in symbols:
        k = int(n.get(s, 0))
        if k < sig.MIN_ROWS:
            first = px.loc[px["symbol"] == s, "date"].min()
            out.append(f"{s} {k} rows" + (f" from {pd.Timestamp(first).date()}" if k else "")
                       + f" (< {sig.MIN_ROWS}: not eligible)")
    if old is not None and len(old):
        # compare over the dates both fetches span: the window's start moves on between fetches
        start = pd.to_datetime(px["date"]).min()
        o = old[pd.to_datetime(old["date"]) >= start]
        n_old = o.groupby("symbol").size()
        for s in symbols:
            if int(n.get(s, 0)) < int(n_old.get(s, 0)) - PRE_SESSIONS:
                out.append(f"{s} SHORTER THAN STORED: {int(n.get(s, 0))} rows from {start.date()}, the "
                           f"stored panel had {int(n_old.get(s, 0))}")
    return out


def _read(name: str) -> pd.DataFrame | None:
    p = common.panels_dir() / name
    return pd.read_parquet(p) if p.exists() else None


def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args(argv)
    t0 = time.monotonic()
    mem = members()
    old_g = _read(GROUPS)
    new_g = add_rows(old_g, mem)
    if old_g is None or len(new_g) != len(old_g):
        common.write(new_g, GROUPS)
    session = last_session()
    old_px = _read(PX)
    have_last = pd.to_datetime(old_px["date"]).max().date() if old_px is not None and len(old_px) else None
    why = fetch_reason(have_last, session)
    names = sorted(mem["symbol"])
    old_sh = _read(SHARES)
    has = set() if old_sh is None else set(old_sh.loc[pd.to_datetime(old_sh["date"]).dt.date <= session, "symbol"])
    ask = names if why else [s for s in names if s not in has] if must_reach(session) == session else []
    if not ask:
        print(f"{PX}: nothing fetched (last session {session}, panel ends {have_last}, outside the fetch window "
              f"or already there)")
        return 0
    # Share counts first, dated by the last CLOSED session: a price failure tonight must not lose them, and a run
    # before the next close (the 07:20 backstop) still knows them in time for D's fill.
    sc = share_counts(ask, session - dt.timedelta(days=HIST_DAYS), session)
    sc.insert(0, "date", pd.Timestamp(session))
    common.write(add_rows(old_sh, sc), SHARES)
    no_sh = sorted(set(ask) - set(sc["symbol"]))
    age = (pd.Timestamp(session) - sc["shares_asof"]).dt.days if len(sc) else None
    print(f"{SHARES}: {len(sc)} of {len(ask)} share counts dated {session}"
          + (f", Yahoo's own dates {int(age.min())} to {int(age.max())} days old (median {int(age.median())})"
             if age is not None else "") + (f"; none for {no_sh}" if no_sh else ""))
    if why is None:
        return 0
    syms = names + [sig.HEDGE]
    last = common.last_closed_date()
    px = price_history(syms, last)
    late = no_bar(px, syms, session)
    if late:
        try:
            again = yf_px.fetch(late, HIST_DAYS, last, adjusted=True)
        except RuntimeError as e:       # Yahoo had nothing for any of them: they are named below
            print(f"{PX}: second request for {late}: {e}")
        else:
            px = pd.concat([px[~px["symbol"].isin(set(again["symbol"]))], again],
                           ignore_index=True).sort_values(["date", "symbol"], ignore_index=True)
        late = no_bar(px, syms, session)
    if sig.HEDGE in late or len(late) > MAX_LATE:
        raise RuntimeError(f"Yahoo has no {session} bar for {len(late)} of {len(syms)} symbols: {late}; "
                           "the panel is not written and the next run asks again")
    path = common.write(px, PX)
    said = (f"{path.name} ({why}): {len(px):,} rows, {px['date'].min().date()} .. {px['date'].max().date()}, "
            f"{px['symbol'].nunique()} of {len(syms)} symbols" + (f"; no {session} bar for {late}" if late else ""))
    broken = [s for s, g in px.sort_values("date").groupby("symbol") if not sig.one_basis(g["close"].to_numpy()[-sig.WINDOW:])]
    if broken:
        print(f"{PX}: a one-session move beyond {sig.SPLIT_GUARD:.0%}, not eligible: {broken}")
    short = short_history(px, old_px, names)
    print(said)
    if short:
        print(f"{PX}: short history: " + "; ".join(short))
    print(f"{PX}: {time.monotonic() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
