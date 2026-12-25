"""Read-only: did any fund's discount jump more than 30 points in a day on the panels C4 and the core decide on?

    ssh quantt-vm 'sudo -n -u quantt /home/quantt/venv/bin/python -B -I - 2026-12-24' < scripts/ops/discount_jump_check.py

The date is the last session that traded. A person names it, so an old panel, or two that end on different days,
never reads as a check of the session wanted.

WHY (2026-12-24). The spike guard (scripts/cef/data_guards.py) stops C4 on a wrong price only once a later
bar has come back, so a wrong bar on the newest day reaches that evening's decision; a wrong NAV for one
day is caught by nothing, and the core runs no spike guard. Until the session itself refuses on such a
bar, this is read by hand before an order list is approved. The 30 points are the C4 thread's proposal of
the same day: its count, not re-read here, is six firings since 2013, all on bad bars, and 25 points for
the largest genuine move.

It needs nothing installed: python reads it from standard input, imports pandas only, and writes nothing.
A fund with a day in the window that has no usable close or NAV is named as NOT CHECKED, never passed over; a panel that is
not there or is behind the other fails the check. Exit 0 no jump, 1 a jump, 2 not measured.
"""
import datetime as dt
import sys
from pathlib import Path

import pandas as pd

LIMIT, SESSIONS = 0.30, 5            # five sessions back: a weekend or a holiday must not hide the last trading days
ROOT = Path("/home/quantt/prod/quantt-alpaca/data")


def check(folder: Path, session: str) -> tuple:
    """(exit code, lines) for one book's two panels (long: date, ticker, close / nav), which must end on `session`."""
    try:
        px, nav = pd.read_parquet(folder / "cef_prices.parquet"), pd.read_parquet(folder / "cef_nav.parquet")
        m = px[["date", "ticker", "close"]].merge(nav[["date", "ticker", "nav"]], on=["date", "ticker"], how="outer", validate="1:1")
    except (OSError, KeyError, ValueError) as e:
        return 2, [f"NOT MEASURED: {folder.name}: {type(e).__name__}"]
    m["date"] = pd.to_datetime(m["date"])
    ends = {n: m.loc[m[n].notna(), "date"].max() for n in ("close", "nav")}
    if m.empty or any(pd.isna(end) for end in ends.values()):
        return 2, [f"NOT MEASURED: {folder.name}: a panel with no close or no asset value at all"]
    if any(end != pd.Timestamp(session) for end in ends.values()):
        return 2, [f"NOT MEASURED: {folder.name}: closes end {ends['close']:%Y-%m-%d}, asset values {ends['nav']:%Y-%m-%d}, "
                   f"and the session asked for is {session}"]
    days = sorted(m.loc[m["close"].notna(), "date"].unique())[-SESSIONS:]
    if len(days) < 2:
        return 2, [f"NOT MEASURED: {folder.name}: fewer than two sessions of closes"]
    ok = m[(m["close"] > 0) & (m["nav"] > 0)].assign(discount=lambda x: x["close"] / x["nav"] - 1).sort_values(["ticker", "date"])
    ok["change"] = ok.groupby("ticker")["discount"].diff()
    live = m.loc[m["date"].isin(days), "ticker"].unique()          # a fund with no row in the window has left the panel
    # No change on the newest day: no close, no NAV, or nothing earlier to compare with.
    unread = sorted(set(live) - set(ok.loc[(ok["date"] == days[-1]) & ok["change"].notna(), "ticker"]))
    half = m[m["date"].isin(days[:-1]) & ~((m["close"] > 0) & (m["nav"] > 0))]
    hits = ok[ok["date"].isin(days) & (ok["change"].abs() > LIMIT)]
    out = [f"{folder.name}: {len(live)} funds, sessions {days[0]:%Y-%m-%d} to {days[-1]:%Y-%m-%d}, "
           f"largest move {ok.loc[ok['date'].isin(days), 'change'].abs().max() * 100:.1f} points"]
    out += [f"  JUMP {r.ticker} {r.date:%Y-%m-%d}: discount moved {r.change * 100:+.1f} points" for r in hits.itertuples()]
    if unread:
        out.append(f"  NOT CHECKED on {days[-1]:%Y-%m-%d} (no close, no NAV, or no earlier day): {', '.join(unread)}")
    out += [f"  NOT CHECKED {r.ticker} {r.date:%Y-%m-%d}: no close above zero, or no asset value above zero" for r in half.itertuples()]
    return (1 if len(hits) else 2 if unread or len(half) else 0), out


def main(session: str, root: Path = ROOT) -> int:
    results = [check(root / b, session) for b in ("cef_c4", "cef")]
    print("\n".join(x for _, lines in results for x in lines))
    codes = [c for c, _ in results]
    code = 1 if 1 in codes else max(codes)
    print({0: "RESULT: no jump", 1: "RESULT: JUMP FOUND, do not approve before it is explained",
           2: "RESULT: not fully measured, see the lines above"}[code])
    return code


if __name__ == "__main__":
    try:
        dt.datetime.strptime("".join(sys.argv[1:]), "%Y-%m-%d")
    except ValueError:                                   # exit 2: 1 is the word for a jump
        print("RESULT: not measured. Name the last session that traded, as YYYY-MM-DD")
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
