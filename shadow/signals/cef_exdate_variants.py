"""CEF after-ex short variants: a previous-year yield-tercile filter (uncapped and capped), and fixed risk per event."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day, next_trading_day, previous_trading_day
from shadow import engine
from shadow.engine import ShadowError, Unmeasured
from shadow.signals import cef_exdate as base

PX, EX = base.PX, base.EX            # the parent books' panels: 120 days of Yahoo closes; Alpaca ex-dates by first_seen
HIST, DIV = "hist", "divhist"        # shadow/fetch/cef_exdate_hist.py: Yahoo closes and dividends, ~800 days

# The yield filter.
TERCILE = 1 / 3                      # keep an event whose yield is above this quantile of last year's yields
MIN_CUT_EVENTS = 30                  # fewer eligible events last year: no cut is measured (Unmeasured)

# Risk per event: w_i = side * min(TAU_SCALE * m / sigma_i, NAME_CAP), each side at most SIDE_CAP.
NAME_CAP, SIDE_CAP = 0.10, 0.5
TAU_SCALE = 0.05
SIGMA_WINDOW, SIGMA_MIN_OBS = 60, 40  # sessions of residual returns; observations needed for a sigma
TAU_WINDOW = 252                     # decision sessions whose event name-days set tau
MIN_TAU_POOL = 30                    # event name-days needed to measure tau, else Unmeasured


# ------------------------------------------------------------------ shared

def _dates(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s).dt.date


def _no_row_after(df: pd.DataFrame, col: str, asof: dt.date, name: str) -> None:
    """ALIGNMENT: the engine already removed every row dated after `asof`; assert it at the point of use."""
    if len(df) and _dates(df[col]).max() > asof:
        raise ShadowError(f"panel {name} has a row dated after the as-of {asof}: lookahead")


def rowwise_eligible(panel: pd.DataFrame) -> pd.DataFrame:
    """`base.eligible` evaluated at every (date, symbol) row of a price panel: [date, symbol, close, eligible].

    For each symbol's rows in date order, eligible = at least MIN_ADV_DAYS non-missing dollar volumes among its
    last ADV_WINDOW rows, their mean at least MIN_ADV, and this row's close at least MIN_PRICE: exactly what
    `base.eligible(panel through d, d)` returns for a symbol that printed on d. Uses rows dated <= each row only."""
    need = {"date", "symbol", "close", "volume"}
    if not need <= set(panel.columns):
        raise ShadowError(f"a price panel needs columns {sorted(need)}; it has {sorted(panel.columns)}")
    p = panel[["date", "symbol", "close", "volume"]].copy()
    p["date"] = _dates(p["date"])
    if p.duplicated(["date", "symbol"]).any():
        raise ShadowError("a price panel holds two rows for one (date, symbol)")
    p = p.sort_values(["symbol", "date"]).reset_index(drop=True)
    p["dv"] = p["close"] * p["volume"]
    g = p.groupby("symbol", sort=False)["dv"]
    mean = g.rolling(base.ADV_WINDOW, min_periods=1).mean().reset_index(level=0, drop=True)
    count = g.rolling(base.ADV_WINDOW, min_periods=1).count().reset_index(level=0, drop=True)
    p["eligible"] = (count >= base.MIN_ADV_DAYS) & (mean >= base.MIN_ADV) & (p["close"] >= base.MIN_PRICE)
    return p[["date", "symbol", "close", "eligible"]]


def basis_breaks(panel: pd.DataFrame) -> pd.DataFrame:
    """[date, symbol] of every session on which a fund's close moved more than engine.SPLIT_GUARD from its
    previous row: the engine's own test for a move that may be a change of share basis, not a return.

    Yahoo can re-base part of a fund's history and not the rest (IGR's closes jump threefold on 2026-01-02 in a
    2026-12-05 pull, while its dividends are on one basis throughout), so across a break a close and an amount,
    or two closes, may be on different bases."""
    p = panel[["date", "symbol", "close"]].copy()
    p["date"] = _dates(p["date"])
    p = p.sort_values(["symbol", "date"])
    move = p.groupby("symbol")["close"].pct_change(fill_method=None).abs()
    return p.loc[move > engine.SPLIT_GUARD, ["date", "symbol"]].reset_index(drop=True)


def _share_basis_events(px: pd.DataFrame, hist: pd.DataFrame) -> pd.DataFrame:
    """[date, symbol]: the basis breaks of the price panel and the splits Yahoo records in the history panel."""
    if "split" not in hist.columns:
        raise ShadowError(f"panel {HIST} has no split column")
    h = hist[["date", "symbol", "split"]].copy()
    h["date"] = _dates(h["date"])
    sp = h["split"].astype(float)
    if sp.isna().any():
        raise ShadowError(f"panel {HIST} has rows with no split value (0 means none)")
    s = h.loc[sp != 0.0, ["date", "symbol"]]
    return pd.concat([basis_breaks(px), s], ignore_index=True)


def _hist_covers(asof: dt.date, eligible: set, hist: pd.DataFrame) -> None:
    """Refuse a partial cross-section: every fund eligible in the price panel on `asof` must have a history row
    that day with a close and an adjusted close. The history is refetched whole each night and a fund Yahoo
    returned nothing for is simply absent, so without this the cut and tau would be measured on the rest."""
    h = hist[_dates(hist["date"]) == asof]
    ok = np.isfinite(h["close"].astype(float)) & np.isfinite(h["adj_close"].astype(float))
    missing = sorted(set(eligible) - set(h.loc[ok, "symbol"]))
    if missing:
        raise Unmeasured(f"panel {HIST} has no row on {asof} for {len(missing)} eligible fund(s) {missing}: "
                         "no cut or tau on a partial cross-section")


def _window_events(ex: pd.DataFrame, asof: dt.date) -> pd.DataFrame:
    """[symbol, ex_date, amount] for each (fund, ex-date) in the after window on file by `asof`.

    An event's amount is the LARGEST row on file for its (fund, ex-date), never a sum: Alpaca can list a total beside its parts."""
    if ex.empty:
        return pd.DataFrame(columns=["symbol", "ex_date", "amount"])
    e = ex.copy()
    e["ex_date"] = _dates(e["ex_date"])
    e = e[e["ex_date"].isin(base.post_dates(asof))]
    bad = e[~(np.isfinite(e["amount"].astype(float)) & (e["amount"].astype(float) > 0))]
    if len(bad):
        raise Unmeasured(f"ex-date rows with no positive amount: {sorted(set(zip(bad['symbol'], bad['ex_date'])))}")
    return e.groupby(["symbol", "ex_date"], as_index=False)["amount"].max()


# ------------------------------------------------------------------ the yield filter

def prior_year_cut(asof: dt.date, hist: pd.DataFrame, div: pd.DataFrame) -> tuple[float, int]:
    """(cut, n): the TERCILE quantile of amount / close(X-1) over the previous calendar year's events whose fund
    was eligible at X-1, from the history panels. An event whose X-1 is before its fund's last basis break
    (`basis_breaks`) is left out: its close and its amount may be on different share bases.

    ALIGNMENT: every input row is dated <= asof (asserted); the events used have ex-dates in asof.year - 1, so
    all are before the decision, and each yield's close is on X-1 < X. The cut is re-measured on every call."""
    _no_row_after(hist, "date", asof, HIST)
    _no_row_after(div, "ex_date", asof, DIV)
    year = asof.year - 1
    first = dt.date(year, 1, 1)
    while not is_trading_day(first):
        first = next_trading_day(first)
    need_from = first
    for _ in range(base.ADV_WINDOW):
        need_from = previous_trading_day(need_from)
    have_from = _dates(hist["date"]).min() if len(hist) else None
    if have_from is None or have_from > need_from:
        raise Unmeasured(f"panel {HIST} starts {have_from}; the {year} yield cut needs closes from {need_from}")
    d = div.copy()
    d["ex_date"] = _dates(d["ex_date"])
    d = d[pd.to_datetime(d["ex_date"]).dt.year == year]                  # the only rows the cut reads
    if d.duplicated(["symbol", "ex_date"]).any():
        raise ShadowError(f"panel {DIV} holds two {year} rows for one (symbol, ex-date)")
    d["xm1"] = d["ex_date"].map(previous_trading_day)
    last_break = basis_breaks(hist).groupby("symbol")["date"].max()
    d = d[~(d["xm1"] < d["symbol"].map(last_break).fillna(dt.date.min))]   # no break: nothing to leave out
    el = rowwise_eligible(hist).set_index(["date", "symbol"])
    j = d.join(el, on=["xm1", "symbol"], how="inner")
    j = j[j["eligible"].astype(bool)]
    y = (j["amount"].astype(float) / j["close"].astype(float)).to_numpy()
    y = y[np.isfinite(y)]
    if len(y) < MIN_CUT_EVENTS:
        raise Unmeasured(f"{len(y)} eligible {year} events in panel {DIV}: a cut needs {MIN_CUT_EVENTS}")
    return float(pd.Series(y).quantile(TERCILE)), int(len(y))


def yield_sets(asof: dt.date, panels: dict) -> tuple[set, set]:
    """(longs, shorts) of the yield-filtered after rule.

    shorts  funds eligible on asof with an ex-date X in post_dates(asof) on file by asof, eligible at X-1, whose
            amount / close(X-1) is above prior_year_cut;
    longs   funds eligible on asof with NO ex-date on file in that window: an event below the cut, or one with
            no yield at X-1, is in neither side."""
    px, ex = panels[PX], panels[EX]
    _no_row_after(px, "date", asof, PX)
    el = set(base.eligible(px, asof))
    ev = _window_events(ex, asof)
    longs = el - set(ev["symbol"])
    ev = ev[ev["symbol"].isin(el)]
    if ev.empty:
        return longs, set()
    _hist_covers(asof, el, panels[HIST])
    cut, _ = prior_year_cut(asof, panels[HIST], panels[DIV])
    pel = rowwise_eligible(px).set_index(["date", "symbol"])
    odd = _share_basis_events(px, panels[HIST])
    shorts = set()
    for sym, x, amount in ev[["symbol", "ex_date", "amount"]].itertuples(index=False):
        xm1 = previous_trading_day(x)
        # ALIGNMENT: X <= next session after asof, so X-1 <= asof: the yield's close is on file at the decision.
        assert xm1 <= asof, (sym, x, asof)
        hit = odd[(odd["symbol"] == sym) & (odd["date"] > xm1)]
        if len(hit):
            # A split after X-1: Yahoo re-bases the close at X-1 on the next pull, while the amount on the ex-date
            # panel stays as declared; a break: the closes themselves are on two bases. No yield can be read.
            raise Unmeasured(f"{sym}: a split or a move beyond {engine.SPLIT_GUARD:.0%} on {sorted(hit['date'])}, "
                             f"after X-1 {xm1} of its ex-date {x}")
        if (xm1, sym) not in pel.index or not bool(pel.at[(xm1, sym), "eligible"]):
            continue
        if float(amount) / float(pel.at[(xm1, sym), "close"]) > cut:
            shorts.add(sym)
    return longs, shorts


def after_yield(asof: dt.date, panels: dict) -> pd.Series:
    """`cef_exdate.after`'s rule with only the events above last year's bottom yield tercile shorted (`_book`)."""
    longs, shorts = yield_sets(asof, panels)
    return base._book(longs, shorts)


def after_cap_yield(asof: dt.date, panels: dict) -> pd.Series:
    """The same sets as `after_yield`, sized by `cef_exdate._capped_book`."""
    longs, shorts = yield_sets(asof, panels)
    return base._capped_book(longs, shorts)


# ------------------------------------------------------------------ risk per event

def _sessions(first: dt.date, last: dt.date) -> list:
    out, d = [], first
    while not is_trading_day(d):
        d = next_trading_day(d)
    while d <= last:
        out.append(d)
        d = next_trading_day(d)
    return out


def residual_sigma(asof: dt.date, hist: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(sigma, eligible), sessions x symbols, from the history panel through asof.

    r[u, i]     adj_close[u] / adj_close[u-1] - 1 on consecutive exchange sessions; a missing close is never
                filled, so it removes the two returns that touch it; the return on a basis break is removed.
    basket[u]   the mean of r[u, j] over the funds eligible on u-1 (eligibility as `rowwise_eligible`).
    sigma[u, i] the standard deviation of r[., i] - basket[.] over the SIGMA_WINDOW sessions ending at u,
                with at least SIGMA_MIN_OBS of them present.
    ALIGNMENT: row u uses closes dated <= u only (rolling windows end at u); rows after asof are refused."""
    _no_row_after(hist, "date", asof, HIST)
    need = {"date", "symbol", "adj_close"}
    if not need <= set(hist.columns):
        raise ShadowError(f"panel {HIST} needs columns {sorted(need)}; it has {sorted(hist.columns)}")
    h = hist.copy()
    h["date"] = _dates(h["date"])
    sessions = _sessions(h["date"].min(), asof)
    adj = h.pivot(index="date", columns="symbol", values="adj_close").reindex(sessions).astype(float)
    # The rows any sigma READ can reach: tau reads sigma[u] for the TAU_WINDOW sessions before asof and the
    # decision reads sigma[asof]; sigma[u] uses the closes of sessions u - SIGMA_WINDOW .. u (its own fund's and,
    # through the basket, every fund's). Earlier closes are set aside, never checked: a bad old print cannot stop
    # the book, and cannot reach a value it reads either (an inf would linger in a rolling sum).
    first = max(0, len(sessions) - 1 - TAU_WINDOW - SIGMA_WINDOW)
    adj.iloc[:first] = np.nan
    bad = adj.iloc[first:].stack()
    bad = bad[bad <= 0]
    if len(bad):
        raise Unmeasured(f"non-positive adjusted close in panel {HIST}: {[(str(d), s) for d, s in bad.index[:5]]}")
    el = (rowwise_eligible(h).pivot(index="date", columns="symbol", values="eligible")
          .reindex(index=sessions, columns=adj.columns).eq(True))    # a fund with no row on a session did not print: not eligible
    r = adj / adj.shift(1) - 1.0
    # a basis break is not a return: removed from the fund's own sigma AND from the basket every fund is measured
    # against (one threefold jump in an 80-fund mean moves every residual that day by several percent)
    for day, sym in basis_breaks(h).itertuples(index=False):
        if day in r.index and sym in r.columns:
            r.at[day, sym] = np.nan
    basket = r.where(el.shift(1, fill_value=False)).mean(axis=1)
    resid = r.sub(basket, axis=0)
    sigma = resid.rolling(SIGMA_WINDOW, min_periods=SIGMA_MIN_OBS).std()
    return sigma, el


def tau(asof: dt.date, sigma: pd.DataFrame, el: pd.DataFrame, div: pd.DataFrame) -> tuple[float, int]:
    """(tau, pool size): TAU_SCALE times the median sigma over the event name-days of the TAU_WINDOW decision
    sessions before asof. An event name-day is (u, i) with i eligible on u and an ex-date of i in
    {u-1, u, u+1} (the after window of a decision at u).

    ALIGNMENT: u runs over the TAU_WINDOW sessions ending the session BEFORE asof, so every ex-date in the pool
    is <= asof, dated in panel DIV by its ex-date and on file at the decision; sigma[u] uses closes <= u."""
    _no_row_after(div, "ex_date", asof, DIV)
    sessions = list(sigma.index)
    if not sessions or sessions[-1] != asof:
        raise Unmeasured(f"panel {HIST} does not reach {asof}")
    t = len(sessions) - 1
    lo = t - TAU_WINDOW
    if lo - SIGMA_WINDOW - base.ADV_WINDOW < 0:
        raise Unmeasured(f"panel {HIST} starts {sessions[0]}: tau needs {TAU_WINDOW + SIGMA_WINDOW + base.ADV_WINDOW} "
                         f"sessions before {asof}")
    window = sessions[lo:t]
    pos = {s: k for k, s in enumerate(sessions)}
    d = div.copy()
    d["ex_date"] = _dates(d["ex_date"])
    # the only ex-dates whose {X-1, X, X+1} can meet the window
    d = d[(d["ex_date"] >= previous_trading_day(window[0])) & (d["ex_date"] <= next_trading_day(window[-1]))]
    off = [x for x in set(d["ex_date"]) if not is_trading_day(x)]
    if off:
        raise ShadowError(f"panel {DIV} has ex-dates that are not exchange sessions: {sorted(off)[:5]}")
    wset = set(window)
    pairs = set()
    for sym, x in d[["symbol", "ex_date"]].itertuples(index=False):
        for u in (previous_trading_day(x), x, next_trading_day(x)):
            if u in wset and sym in sigma.columns:
                pairs.add((pos[u], sym))
    S, E = sigma.to_numpy(), el.to_numpy()
    col = {s: k for k, s in enumerate(sigma.columns)}
    vals = [S[i, col[s]] for i, s in pairs if E[i, col[s]] and np.isfinite(S[i, col[s]]) and S[i, col[s]] > 0]
    if len(vals) < MIN_TAU_POOL:
        raise Unmeasured(f"{len(vals)} event name-days with a sigma in the {TAU_WINDOW} sessions before {asof}: "
                         f"tau needs {MIN_TAU_POOL}")
    return TAU_SCALE * float(np.median(vals)), len(vals)


def after_cap_risk(asof: dt.date, panels: dict) -> pd.Series:
    """`cef_exdate.after`'s shorts and longs; each short at min(tau / sigma_i, NAME_CAP), the short side at most
    SIDE_CAP; the long side every other eligible fund equally, summing to the short side, each at most NAME_CAP
    (both sides scaled down together when it binds). A side with no fund: flat."""
    px, ex = panels[PX], panels[EX]
    _no_row_after(px, "date", asof, PX)
    el = set(base.eligible(px, asof))
    shorts = sorted(base._funds_with_ex_on(ex, base.post_dates(asof)) & el)
    longs = sorted(el - set(shorts))
    if not shorts or not longs:
        return pd.Series(dtype=float)
    _hist_covers(asof, el, panels[HIST])
    sigma, elw = residual_sigma(asof, panels[HIST])
    tau_, _ = tau(asof, sigma, elw, panels[DIV])
    missing = [s for s in shorts if s not in sigma.columns or not np.isfinite(sigma.at[asof, s]) or sigma.at[asof, s] <= 0]
    if missing:
        raise Unmeasured(f"no residual sigma on {asof} for short {missing}")
    w = np.minimum(tau_ / sigma.loc[asof, shorts].to_numpy(float), NAME_CAP)
    if w.sum() > SIDE_CAP:
        w = w * (SIDE_CAP / w.sum())
    h = w.sum() / len(longs)
    if h > NAME_CAP:
        w = w * (NAME_CAP / h)
        h = NAME_CAP
    out = {s: h for s in longs}
    out.update({s: -float(v) for s, v in zip(shorts, w)})
    return pd.Series(out, dtype=float)
