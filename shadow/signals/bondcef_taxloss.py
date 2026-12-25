"""Bond-CEF tax-loss season: from the last session on or before 24 December to January's last close, long the loss tercile by Grinblatt-Han capital-gain overhang (latest share count held constant) within municipal and within taxable bond CEFs, against the group's equal weight (`l_minus_all`) or against beta*IEF (`l_beta_ief`); flat otherwise."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day, next_trading_day, previous_trading_day
from shadow.engine import SPLIT_GUARD, ShadowError, Unmeasured

GROUPS = ("muni", "taxable_bond")
GROUP_WEIGHT = 0.5            # the two groups at equal weight
WINDOW = 756                  # sessions of price and volume in the reference price
MIN_ROWS = 252                # a fund needs this many rows in the window
ADV_SESSIONS, ADV_MIN_OBS = 21, 10
MIN_PRICE, ADV_FLOOR = 2.0, 250_000.0
TERCILES = 3
MIN_GROUP = 3 * TERCILES      # terciles are formed only with at least nine eligible funds
HEDGE = "IEF"
BETA_RETURNS, WEEK = 260, 5   # daily returns ending at D, compounded into 52 weekly blocks
# Moved from (12, 20) on 2026-12-24, after 2026's date under the old rule, 18 December, had passed: the books' record
# from the 2026 season counts as the new rule's, not the old one's.
DECISION_MONTH_DAY = (12, 24)
V_CAP = 1.0 - 1e-12
PX, SHARES, MEMBERS = "px", "shares", "groups"


class LookaheadError(AssertionError):
    """A row dated after the decision date reached the cross-section."""


# ------------------------------------------------------------------ calendar

def decision_date(year: int) -> dt.date:
    """The last exchange session on or before 24 December of `year`."""
    d = dt.date(year, *DECISION_MONTH_DAY)
    while not is_trading_day(d):
        d -= dt.timedelta(days=1)
    return d


def exit_date(year: int) -> dt.date:
    """The last exchange session of January of `year` + 1: the close the season is held through."""
    d = dt.date(year + 1, 1, 31)
    while not is_trading_day(d):
        d -= dt.timedelta(days=1)
    return d


def season_of(asof: dt.date):
    """(D, X) when `asof` is a decision row of a season, else None.

    ALIGNMENT: the engine fills a decision at the next close and earns from the session after,
    so weights decided on D .. X-2 earn D+2 .. X (the harness's shift(2)); the decision on X-1
    is flat and fills at X's close."""
    for y in (asof.year, asof.year - 1):
        D, X = decision_date(y), exit_date(y)
        if D <= asof <= previous_trading_day(previous_trading_day(X)):
            return D, X
    return None


def sessions_ending(day: dt.date, n: int) -> list:
    """The n exchange sessions ending at `day`, oldest first."""
    out = [day]
    while len(out) < n:
        out.append(previous_trading_day(out[-1]))
    return out[::-1]


# ------------------------------------------------------------------ the overhang

def overhang(close: np.ndarray, volume: np.ndarray, shares: float) -> float:
    """(P_D - RP_D) / P_D on one fund's rows ending at D (at most WINDOW of them), with
    RP = sum_s w_s P_s / sum_s w_s, w_s = V_s * prod_{u>s} (1 - V_u), V = volume / shares.
    A turnover that is missing, negative or above one carries no weight and does not decay."""
    if not (np.isfinite(shares) and shares > 0):
        raise ValueError(f"share count {shares!r} is not a positive number")
    q = np.asarray(close, float)
    if len(q) == 0 or len(q) > WINDOW or not np.isfinite(q).all() or (q <= 0).any():
        raise ValueError("closes must be 1..WINDOW positive numbers")
    v = np.asarray(volume, float) / shares
    v = np.where(np.isfinite(v) & (v >= 0) & (v <= 1), v, 0.0)
    c = np.cumsum(np.log1p(-np.minimum(v, V_CAP)))
    w = v * np.exp(c[-1] - c)
    den = w.sum()
    if not den > 0:
        return float("nan")
    return float((q[-1] - (w * q).sum() / den) / q[-1])


def one_basis(close: np.ndarray) -> bool:
    """Whether every one-session move in the window is within SPLIT_GUARD.

    WHY. Yahoo does not always re-base the whole of a fund's history when its shares split. DHY's 1-for-10 reverse
    split went ex on 2026-09-30 (Alpaca's corporate-actions feed), and Yahoo re-based its closes back to 2026-01-02
    only: the file has 2.00 on 2025-12-31 followed by 20.10 (read 2026-12-24; IGR shows the same fault,
    shadow/fetch/cef_exdate_hist.py). A reference price that mixes the two bases is not a price anybody paid, so
    such a fund is not ranked."""
    q = np.asarray(close, float)
    return bool(len(q) < 2 or (np.abs(q[1:] / q[:-1] - 1.0) <= SPLIT_GUARD).all())


def _need(df: pd.DataFrame, cols: set, name: str) -> None:
    if not cols <= set(df.columns):
        raise ShadowError(f"panel {name} needs columns {sorted(cols)}; it has {sorted(df.columns)}")


def _upto(df: pd.DataFrame, day: dt.date, name: str) -> pd.DataFrame:
    """Rows dated on or before `day`; dates as datetime.date."""
    d = df.copy()
    d["date"] = pd.to_datetime(d["date"]).dt.date
    d = d[d["date"] <= day]
    # ALIGNMENT: everything below is known at the close of the decision date.
    if len(d) and d["date"].max() > day:
        raise LookaheadError(f"panel {name} reaches {d['date'].max()}, after {day}")
    return d


def cross_section(D: dt.date, panels: dict) -> pd.DataFrame:
    """Every member of the latest universe build dated <= D: group, close, adv, rows, g, eligible.

    Eligible at D: a close on D of at least MIN_PRICE, mean dollar volume over the ADV_SESSIONS
    sessions ending D of at least ADV_FLOOR (at least ADV_MIN_OBS of them traded), at least
    MIN_ROWS rows, closes on one share basis (`one_basis`), and a defined overhang."""
    for name, cols in ((PX, {"date", "symbol", "close", "volume"}), (SHARES, {"date", "symbol", "shares"}),
                       (MEMBERS, {"date", "symbol", "group"})):
        if name not in panels:
            raise ShadowError(f"the book file must name a panel {name!r}")
        _need(panels[name], cols, name)
    px, sh, mb = _upto(panels[PX], D, PX), _upto(panels[SHARES], D, SHARES), _upto(panels[MEMBERS], D, MEMBERS)
    if px.empty or px["date"].max() != D:
        raise Unmeasured(f"the price panel ends {px['date'].max() if len(px) else None}, not on the decision date {D}")
    if mb.empty:
        raise Unmeasured(f"no universe build dated on or before {D}")
    mb = mb[mb["date"] == mb["date"].max()]
    mb = mb[mb["group"].isin(GROUPS)]
    if mb["symbol"].duplicated().any():
        raise ShadowError("a symbol has two groups in one universe build")
    if px.duplicated(["date", "symbol"]).any() or sh.duplicated(["date", "symbol"]).any():
        raise ShadowError("a panel holds two rows for one (date, symbol)")
    last_sh = sh.sort_values("date").groupby("symbol")["shares"].last()
    adv_days = sessions_ending(D, ADV_SESSIONS)
    by = {s: g.sort_values("date") for s, g in px.groupby("symbol")}
    rows, no_shares = {}, []
    for sym, grp in sorted(mb.set_index("symbol")["group"].items()):
        g = by.get(sym)
        r = {"group": grp, "close": np.nan, "adv": np.nan, "rows": 0, "g": np.nan, "eligible": False}
        if g is not None and g["date"].iloc[-1] == D:
            r["close"] = float(g["close"].iloc[-1])
            dv = (g.set_index("date")["close"] * g.set_index("date")["volume"]).reindex(adv_days)
            assert adv_days[-1] == D
            r["adv"] = float(dv.mean()) if dv.notna().sum() >= ADV_MIN_OBS else np.nan
            w = g.iloc[-WINDOW:]
            r["rows"] = len(w)
            if (r["close"] >= MIN_PRICE and r["adv"] >= ADV_FLOOR and r["rows"] >= MIN_ROWS
                    and one_basis(w["close"].to_numpy(float))):
                if sym not in last_sh.index:
                    no_shares.append(sym)
                else:
                    r["g"] = overhang(w["close"].to_numpy(float), w["volume"].to_numpy(float), float(last_sh[sym]))
                    r["eligible"] = bool(np.isfinite(r["g"]))
        rows[sym] = r
    if no_shares:
        raise Unmeasured(f"no share count dated on or before {D} for eligible {no_shares}")
    return pd.DataFrame.from_dict(rows, orient="index")


def terciles(cs: pd.DataFrame) -> pd.DataFrame:
    """Eligible funds with `q` (1 = largest loss) within each group; ties broken by symbol order."""
    out = []
    for grp in GROUPS:
        e = cs[(cs["group"] == grp) & cs["eligible"]].sort_index()
        if len(e) < MIN_GROUP:
            raise Unmeasured(f"{len(e)} eligible {grp} funds; terciles need {MIN_GROUP}")
        e = e.copy()
        e["q"] = np.ceil(e["g"].rank(method="first") / len(e) * TERCILES).astype(int)
        out.append(e)
    return pd.concat(out)


def _season(asof: dt.date, panels: dict):
    if not is_trading_day(asof):
        raise ValueError(f"{asof} is not a trading day; the engine decides on sessions only")
    s = season_of(asof)
    if s is None:
        return None
    D, _ = s
    return D, terciles(cross_section(D, panels))


def l_minus_all(asof: dt.date, panels: dict) -> pd.Series:
    """In each group: +GROUP_WEIGHT/n_L on the loss tercile, -GROUP_WEIGHT/n on every eligible fund."""
    s = _season(asof, panels)
    if s is None:
        return pd.Series(dtype=float)
    _, t = s
    w = pd.Series(0.0, index=t.index)
    for grp in GROUPS:
        e = t[t["group"] == grp]
        loss = e.index[e["q"] == 1]
        w.loc[e.index] -= GROUP_WEIGHT / len(e)
        w.loc[loss] += GROUP_WEIGHT / len(loss)
    return w


def beta(D: dt.date, px: pd.DataFrame, members: list) -> float:
    """OLS slope of the members' equal-weighted weekly return on IEF's, over the BETA_RETURNS daily
    returns ending at D (each fund's return from its own previous row, adjusted closes)."""
    _need(px, {"date", "symbol", "adj_close"}, PX)
    d = _upto(px, D, PX)
    days = sessions_ending(D, BETA_RETURNS)
    # ALIGNMENT: the window's last return is close(previous row) -> close(D); the fill is the next session.
    assert days[-1] == D < next_trading_day(D) and len(days) == BETA_RETURNS
    d = d[d["symbol"].isin([HEDGE, *members])].sort_values(["symbol", "date"])
    d["r"] = d.groupby("symbol")["adj_close"].pct_change(fill_method=None)
    r = d.pivot(index="date", columns="symbol", values="r").reindex(days)
    if HEDGE not in r.columns or r[HEDGE].isna().any():
        raise Unmeasured(f"{HEDGE} lacks an adjusted-close return on some of the {BETA_RETURNS} sessions to {D}")
    basket = r.reindex(columns=members).mean(axis=1)
    if basket.isna().any():
        raise Unmeasured(f"no member return on {basket.index[basket.isna()][0]} in the beta window to {D}")
    yb = np.prod(1.0 + basket.to_numpy().reshape(-1, WEEK), axis=1) - 1.0
    xe = np.prod(1.0 + r[HEDGE].to_numpy().reshape(-1, WEEK), axis=1) - 1.0
    xc = xe - xe.mean()
    vx = float((xc * xc).sum())
    if not vx > 0:
        raise Unmeasured(f"{HEDGE}'s weekly returns do not vary in the window to {D}")
    return float((xc * (yb - yb.mean())).sum() / vx)


def l_beta_ief(asof: dt.date, panels: dict) -> pd.Series:
    """In each group: +GROUP_WEIGHT/n_L on the loss tercile; IEF at -sum_g GROUP_WEIGHT * beta_g."""
    s = _season(asof, panels)
    if s is None:
        return pd.Series(dtype=float)
    D, t = s
    w, hedge = {}, 0.0
    for grp in GROUPS:
        loss = sorted(t.index[(t["group"] == grp) & (t["q"] == 1)])
        for sym in loss:
            w[sym] = w.get(sym, 0.0) + GROUP_WEIGHT / len(loss)
        hedge -= GROUP_WEIGHT * beta(D, panels[PX], loss)
    if HEDGE in w:
        raise ShadowError(f"{HEDGE} is the hedge; it cannot be a fund in the universe")
    w[HEDGE] = hedge
    return pd.Series(w)
