"""C4's decided plan with every short whose IBKR fee is 10% or more, or unknown, moved to an ETF: best-fitting (fee_cut) or CEF (fee_cut_cefetf)."""
from __future__ import annotations

import datetime as dt
import json

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day
from shadow.engine import REPO, ShadowError, Unmeasured
from shadow.signals.c4_hedge import LookaheadError, plan_weights, sessions_to

PLANS, PX, FEES = "plans", "etf_px", "fees"         # the book files' panel names; only `plans` is c4_mirror's too
CUTOFF_PCT = 10.0             # a short whose fee is at or above this (% a year) is cut
FEE_MAX_AGE = 5               # sessions: a fee older than this is unknown
WINDOW, LAGS, MIN_OBS = 252, 1, 200
CANDIDATES = ("HYG", "JNK", "LQD", "MUB", "BKLN", "PFF", "IEF", "TLT", "EMB",      # the core study's nine, in its order
              "SPY", "QQQ", "EFA", "XLU", "XLV", "XLK", "XLF", "XLE", "AMLP", "VNQ")  # equity: C4's equity families
OWN_HEDGE = "AMLP"            # C4's own hedge leg, in its plan from 2027-01-06: never cut, and a proxy leg in it is netted
CEF_TAXABLE = "PCEF"
CEF_ETFS = (CEF_TAXABLE,)
# No muni CEF ETF is held: XMPT, the muni one, lists on Cboe BZX (Alpaca's asset table, 2026-12-06), which the marks
# step cannot price (shadow/sources.py EXTRA_EXCHANGE_SIP_NAME); a held XMPT would stop every book's marks.
C4_SPEC = REPO / "ops" / "specs" / "c4_families.frozen.json"
# ALIGNMENT, the fee: a decision for as-of A reads, per symbol, the latest numeric FEERATE among the stamps the
# collector FIRST SAW on a New York date strictly before A and no earlier than the FEE_MAX_AGE-th session before A
# (the research's "last bar dated strictly before t, at most 5 sessions old"). Every such stamp was fetched before
# A's evening, so before this book's morning decision. A symbol with no such fee is unknown, and cut. No stamp at
# all in that window is a collector fault, not a fee: Unmeasured.
# UNLISTED: a symbol absent from the NEWEST stamp in the window has nothing to lend there, so it is cut; an older
# fee is never carried past its absence.
# ALIGNMENT, the ETF: one Dimson lag, OLS with a constant, on the WINDOW sessions strictly before A, of the fund's
# adjusted-close return on each candidate's; the ETF is the best R^2 among candidates with MIN_OBS joint rows
# (fee_cut: all of CANDIDATES; fee_cut_cefetf: the fund's one CEF ETF), the hedge ratio its summed slope, used as
# fitted. A's own return is never read.
# ALIGNMENT, the fill: the engine fills the decision for A at the next session's close, as c4_mirror's.


def fee_known(asof: dt.date, fees: pd.DataFrame, symbols: list) -> pd.Series:
    """The fee (% a year) each symbol's short is judged on at `asof`; NaN where none is known."""
    first = pd.to_datetime(fees["first_seen"]).dt.date
    if (first > asof).any():
        raise LookaheadError(f"the fee panel reaches past {asof}")
    lo = sessions_to(asof, FEE_MAX_AGE + 1)[0]
    win = fees.loc[(first >= lo) & (first < asof)]
    seen = pd.to_datetime(win["fetched_at"], utc=True).dt.tz_convert("America/New_York").dt.date
    if (seen >= asof).any():
        raise LookaheadError(f"a borrow stamp used for {asof} was fetched on or after it")
    if win.empty:
        raise Unmeasured(f"no IBKR borrow stamp first seen in the {FEE_MAX_AGE} sessions before {asof} (from {lo})")
    newest = win[win["stamp"] == win["stamp"].max()]
    listed_now = set(newest.loc[newest["listed"].astype(bool), "sym"])
    num = win[np.isfinite(win["feerate"].astype(float))].sort_values("stamp")
    last = num.drop_duplicates("sym", keep="last").set_index("sym")["feerate"].astype(float)
    out = last.reindex(list(symbols))
    return out.where(out.index.isin(list(listed_now)))


def _returns(asof: dt.date, px: pd.DataFrame, symbols: list) -> pd.DataFrame:
    idx = pd.DatetimeIndex([pd.Timestamp(d) for d in sessions_to(asof, WINDOW + LAGS + 2)])
    d = px[["date", "symbol", "adj_close"]].copy()
    d["date"] = pd.to_datetime(d["date"])
    if (d["date"] > pd.Timestamp(asof)).any():
        raise LookaheadError(f"the price panel reaches past {asof}")
    if d.duplicated(["date", "symbol"]).any():
        raise ShadowError("the price panel holds two rows for one (date, symbol)")
    adj = d.pivot(index="date", columns="symbol", values="adj_close").reindex(index=idx, columns=symbols)
    if (adj <= 0).any().any():
        raise Unmeasured(f"non-positive adjusted close for {sorted(adj.columns[(adj <= 0).any()])}")
    # a missing bar is masked pair by pair in proxy_fit (MIN_OBS joint rows), as the research's fit does
    v = adj.to_numpy(float)
    r = np.full_like(v, np.nan)
    r[1:] = v[1:] / v[:-1] - 1.0          # a missing close leaves its returns missing; nothing is filled
    return pd.DataFrame(r, index=idx, columns=symbols)


def proxy_fit(asof: dt.date, px: pd.DataFrame, funds: list, candidates=CANDIDATES) -> tuple[pd.Series, pd.Series]:
    """(ETF, hedge ratio) per fund at `asof`, the best R^2 among `candidates`; a fund with no fit is Unmeasured."""
    funds = list(funds)
    R = _returns(asof, px, sorted(set(funds) | set(candidates)))
    fit = R.index[-(WINDOW + 1):-1]
    if len(fit) != WINDOW or not fit.max() < pd.Timestamp(asof):
        raise LookaheadError(f"the proxy window for {asof} does not end strictly before it")
    pos = R.index.get_indexer(fit)
    proxy, beta = {}, {}
    for f in funds:
        y = R[f].to_numpy()[pos]
        best = (-np.inf, None, np.nan)
        for e in candidates:
            x0, x1 = R[e].to_numpy()[pos], R[e].to_numpy()[pos - 1]
            ok = np.isfinite(y) & np.isfinite(x0) & np.isfinite(x1)
            if ok.sum() < MIN_OBS:
                continue
            X = np.column_stack([np.ones(ok.sum()), x0[ok], x1[ok]])
            if np.linalg.matrix_rank(X) < 3:
                continue
            b, *_ = np.linalg.lstsq(X, y[ok], rcond=None)
            sst = float(((y[ok] - y[ok].mean()) ** 2).sum())
            if not sst > 0:
                continue
            r2 = 1.0 - float(((y[ok] - X @ b) ** 2).sum()) / sst
            if r2 > best[0]:                     # strict: on a tie the earlier candidate keeps it
                best = (r2, e, float(b[1] + b[2]))
        if best[1] is None:
            raise Unmeasured(f"{f}: no ETF in {list(candidates)} has {MIN_OBS} joint returns with it in the "
                             f"{WINDOW} sessions before {asof}")
        proxy[f], beta[f] = best[1], best[2]
    return pd.Series(proxy, dtype=object), pd.Series(beta, dtype=float)


def cef_etf_of(funds: list) -> dict:
    """Fund -> PCEF; a fund in a muni family of C4's frozen spec (its ETF would be XMPT) is Unmeasured, named."""
    fam = json.loads(C4_SPEC.read_text())["frozen"]["level_signal"]["family_of"]
    out = sorted(set(funds) - set(fam))
    if out:
        raise ShadowError(f"{out} have no family in {C4_SPEC.name}; their CEF ETF is not defined")
    muni = sorted(f for f in funds if "muni" in fam[f])
    if muni:
        raise Unmeasured(f"{muni} would map to XMPT, which lists on Cboe BZX and the marks cannot price; not held")
    return {f: CEF_TAXABLE for f in funds}


def _cut(asof: dt.date, panels: dict, held_etfs, fit) -> pd.Series:
    if not is_trading_day(asof):
        raise ValueError(f"{asof} is not a trading day; the engine decides on sessions only")
    w = plan_weights(asof, panels[PLANS])
    own = w[w.index == OWN_HEDGE]
    w = w.drop(own.index)
    clash = sorted(set(w.index) & set(held_etfs))
    if clash:
        raise ShadowError(f"C4's plan with as-of {asof} holds {clash}; the ETF leg would net into it")
    shorts = w[w < 0]
    if shorts.empty:
        return pd.concat([w, own])
    fee = fee_known(asof, panels[FEES], list(shorts.index))
    cut = sorted(fee.index[fee.isna() | (fee >= CUTOFF_PCT)])
    if not cut:
        return pd.concat([w, own])
    proxy, beta = fit(asof, panels[PX], cut)
    etf = (w[cut] * beta[cut]).groupby(proxy[cut]).sum()
    out = pd.concat([w.drop(cut), etf, own]).astype(float)
    return out.groupby(level=0).sum().sort_index()


def fee_cut(asof: dt.date, panels: dict) -> pd.Series:
    """Each cut short replaced by w x beta of its best-fitting ETF among CANDIDATES."""
    return _cut(asof, panels, CANDIDATES, proxy_fit)


def _cef_fit(asof, px, funds):
    mp = cef_etf_of(funds)
    parts = [proxy_fit(asof, px, [f for f in funds if mp[f] == e], (e,)) for e in CEF_ETFS if e in mp.values()]
    return pd.concat([p for p, _ in parts]), pd.concat([b for _, b in parts])


def fee_cut_cefetf(asof: dt.date, panels: dict) -> pd.Series:
    """Each cut short replaced by w x beta of its CEF ETF (cef_etf_of)."""
    return _cut(asof, panels, CEF_ETFS, _cef_fit)
