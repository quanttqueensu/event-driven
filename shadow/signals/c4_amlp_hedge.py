"""C4's own rule rebuilt from its sleeve: as it is (`rule_copy`), and with AMLP against the energy partnership funds and the ceiling applied before the band (`hedge_ceiling`), and that with a repeated fund value held, not sold (`hedge_ceiling_hold`)."""
from __future__ import annotations

import copy
import datetime as dt
import functools
import json

import numpy as np
import pandas as pd

from ops.schedule.nyse_calendar import is_trading_day, next_trading_day
from shadow import engine
from shadow.engine import REPO, ShadowError, Unmeasured
from shadow.signals.c4_hedge import LookaheadError, plan_weights
from src.deploy.sleeve import FLAT, MarketState
from src.deploy.sleeves.cef_discount import CEFDiscountSleeve

PLANS, CEF = "plans", "cef"                                # the book files' panel names; each book's own record is
OWN_HEDGE, OWN_COPY, OWN_HOLD = "own_hedge", "own_copy", "own_hold"              # named apart, as the scoreboard pairs on the names two books share
SPEC = REPO / "ops" / "specs" / "c4_families.frozen.json"
HEDGE = "AMLP"
PARTNERSHIP = ("EMO", "KYN", "NML", "NXG")                # the energy partnership funds among C4's 74, by mandate
NO_FUND_VALUE = (HEDGE,)
# THE NAMED EXCEPTION: AMLP is an ETF bought as a hedge, never judged on a discount, so it is decided on a close
# alone. It is the only name allowed that. Any other name without a fund value is refused or kept (`_late`).
HEDGE_STEP = 0.02                                          # of capital: AMLP trades only when further than this from its aim
HOLD_MAX = 5                                               # sessions in a row a fund with a repeated value is left alone
MAX_MOVE = 0.40                                            # as engine.SPLIT_GUARD: a larger move between decisions is not drift
HOLDS = "cef: not opened, book holds"                      # how the sleeve says "too few funds: keep the book"
# ALIGNMENT: the target for as-of A reads closes, volumes and fund values dated A or earlier (the sleeve's own rule;
# its z and volume windows end at A-1). The start of the day is the last ON-TIME decision before A, moved by the
# closes to A. The engine fills at the next session's close and earns the one after: the harness's shift(2).
# UNITS: the band and the ceiling work before the sizing multiplier, as in the sleeve; weights returned are after it.


@functools.lru_cache(maxsize=1)
def spec() -> dict:
    return json.loads(SPEC.read_text())


class _Target(CEFDiscountSleeve):
    """The live sleeve on frames in memory, with its ceiling and multiplier left to `trade`: its opening-session
    path gives the full target, which is the target before the band."""

    def __init__(self, raw: dict, px: pd.DataFrame, nav: pd.DataFrame):
        raw = copy.deepcopy(raw)
        for k in ("max_gross_stress", "sizing_multiplier"):
            raw["frozen"].pop(k)
        raw["frozen"].pop("partnership_hedge", None)        # live's own hedge: `trade` does it here, and the key needs the ceiling popped above
        super().__init__(raw, float(raw["capital_usd"]))
        self._frames = px, nav

    def _read_panel(self, asof):
        P, N = self._frames
        d = P.merge(N, on=["date", "ticker"], how="inner")
        if (d["date"] > pd.Timestamp(asof)).any():
            raise LookaheadError(f"the fund panel reaches past {asof}")
        d = d[(d["nav"] > 0.5) & (d["close"] > 0.5)]            # as CEFDiscountSleeve._read_panel
        w = lambda c: d.pivot_table(index="date", columns="ticker", values=c).sort_index()     # noqa: E731
        return w("close"), w("nav"), w("volume"), N


def _panel(asof: dt.date, cef: pd.DataFrame, uni: list) -> pd.DataFrame:
    d = cef.copy()
    d["date"] = pd.to_datetime(d["date"])
    if (d["date"] > pd.Timestamp(asof)).any():
        raise LookaheadError(f"the fund panel reaches past {asof}")
    if d.duplicated(["date", "symbol"]).any():
        raise ShadowError("the fund panel holds two rows for one (date, symbol)")
    stray = sorted(set(d["symbol"]) - set(uni) - set(NO_FUND_VALUE))
    if stray:
        raise ShadowError(f"the fund panel holds {stray}, neither C4's funds nor the hedge")
    return d


def _late(asof: dt.date, d: pd.DataFrame, uni: list) -> dict:
    """{fund: reason} for each fund without a close and a fund value dated `asof`: it keeps its position, as live.
    A fund that never had a value is refused. The hedge is not a fund: only NO_FUND_VALUE is excused, by name."""
    has = d["nav"].notna()
    never = sorted(set(uni) - set(d.loc[has, "symbol"]))
    if never:
        raise ShadowError(f"{never} have no fund value at all; only {list(NO_FUND_VALUE)} may be held without one")
    valued = sorted(set(d.loc[has, "symbol"]) & set(NO_FUND_VALUE))
    if valued:
        raise ShadowError(f"{valued} carries a fund value; the exception is for a hedge that has none")
    today = d[(d["date"] == pd.Timestamp(asof)) & has & (d["close"] > 0)]
    late = sorted(set(uni) - set(today["symbol"]))
    if len(late) == len(uni):
        raise Unmeasured(f"no fund has a close and a fund value dated {asof}")
    return {t: f"no close and fund value dated {asof}" for t in late}


def _frames(d: pd.DataFrame) -> tuple:
    f = d[~d["symbol"].isin(NO_FUND_VALUE)].rename(columns={"symbol": "ticker"})
    return f.loc[f["close"].notna(), ["date", "ticker", "close", "volume"]], f.loc[f["nav"].notna(), ["date", "ticker", "nav"]]


def target(asof: dt.date, d: pd.DataFrame, late: dict) -> "pd.Series | None":
    """The sleeve's target before band, ceiling and multiplier; None on a day its rule keeps the whole book."""
    s = _Target(spec(), *_frames(d))
    ts = pd.Timestamp(asof)
    extras = {"opening_session": True, "sleeve_nav": 1.0}
    if late:
        extras["nav_hold"] = {"asof": ts, "names": late}
    out = s.target_positions(ts, MarketState(asof=ts, prices=pd.DataFrame(), extras=extras))
    if any(t.reason.startswith(HOLDS) for t in out):
        return None
    w = pd.Series({t.instrument: 0.0 if t.side == FLAT else float(t.weight) for t in out}, dtype=float)
    if not np.isfinite(w.to_numpy()).all():
        raise ShadowError(f"the sleeve's target for {asof} is not finite: {sorted(w.index[~np.isfinite(w)])}")
    return w


def repeated(asof: dt.date, d: pd.DataFrame, late: dict) -> set:
    """Funds whose value has equalled the one before it for 1 to HOLD_MAX sessions, `asof` included, and that clear
    the volume floor (its window ends the session before `asof`): `hedge_ceiling_hold` leaves them alone."""
    s = _Target(spec(), *_frames(d))
    px, nav, vol, N = s._read_panel(asof)
    ok = s._discount_masks(N, px, vol, asof)["nav_repeat_mask"] & ((px * vol).rolling(63, min_periods=21).mean().shift(1) >= s._min_adv)
    if ok.empty or ok.index[-1] != pd.Timestamp(asof):
        raise Unmeasured(f"the fund panel has no row dated {asof}")
    run = ok[::-1].cumprod().sum()                                      # sessions in a row, counted back from `asof`
    return set(run.index[(run >= 1) & (run <= HOLD_MAX)]) - set(late)


def held(asof: dt.date, plans: pd.DataFrame, own: pd.DataFrame, closes: pd.DataFrame, hedge: bool = True) -> pd.Series:
    """What the book holds at `asof`'s close, as weights after the multiplier: this book's last on-time decision,
    or before its first one C4's own plan, moved by each name's closes since. A rule without
    the hedge starts from C4's funds alone: the live plan may hold one."""
    w = None
    if len(own):
        o = own.assign(d=pd.to_datetime(own["asof"]).dt.date)
        if (o["d"] >= asof).any():
            raise LookaheadError(f"this book's own record reaches {asof} or later")
        ok = [k for k, g in o.groupby("d")
              if engine.on_time({"_written": pd.Timestamp(g["written_at"].iloc[0]).to_pydatetime()}, next_trading_day(k))]
        if ok:
            since = max(ok)
            g = o[(o["d"] == since) & (o["symbol"] != "")]
            w = pd.Series(g["weight"].to_numpy(float), index=g["symbol"].to_numpy(), dtype=float)
    if w is None:
        days = sorted(x for x in pd.to_datetime(plans["asof"]).dt.date.unique() if x < asof)
        if not days:
            raise Unmeasured(f"the C4 feed holds no plan before {asof} to start from")
        since = days[-1]
        w = plan_weights(since, plans)
        w = w if hedge else w[w.index != HEDGE]
    if w.empty:
        return w
    cl = closes.reindex(columns=w.index)
    a, b = cl.loc[:pd.Timestamp(since)].ffill().iloc[-1:], cl.ffill().iloc[-1]
    if a.empty or a.iloc[0].isna().any() or b.isna().any():
        raise Unmeasured(f"no close on or before {since} for some of {sorted(w.index)}")
    move = b / a.iloc[0]
    if ((move - 1).abs() > MAX_MOVE).any():
        raise Unmeasured(f"a close moved over {MAX_MOVE:.0%} since {since}: {sorted(move.index[(move - 1).abs() > MAX_MOVE])}")
    return w * move


def trade(cur: pd.Series, tgt: pd.Series, keep, *, hedge: bool, ceiling_first: bool, band: float, cap: float,
          step: float, dust: float, still=frozenset()) -> pd.Series:
    """Today's holdings and target to tonight's holdings, all before the multiplier. `keep`: funds that may not trade.
    `still`: funds the band leaves alone; the ceiling still scales and counts them.
    The order is: scale the target with its hedge under `cap`; the band; the hedge; all that may trade under `cap` again."""
    names = sorted((set(cur.index) | set(tgt.index)) - {HEDGE})
    x, c, h = tgt.reindex(names, fill_value=0.0), cur.reindex(names, fill_value=0.0), float(cur.get(HEDGE, 0.0))
    if h and not hedge:
        raise ShadowError(f"the book holds {HEDGE} and its rule has no hedge")
    mlp = [t for t in names if t in PARTNERSHIP]
    if ceiling_first:
        g = float(x.abs().sum()) + (abs(float(x[mlp].sum())) if hedge else 0.0)
        if g > cap:
            x = x * (cap / g)
    gap = x - c
    out = c.where(gap.abs() <= band, x - np.sign(gap) * band)
    if still and not (hedge and ceiling_first):
        raise ShadowError("a fund with a repeated value is held only in a book with the hedge and the ceiling first")
    q = [t for t in names if t in still]
    out[q] = c[q]
    k = [t for t in names if t in keep]
    out[k] = c[k]
    if hedge:
        aim = -float(out[mlp].sum())
        h = aim if abs(aim - h) > step else h
        out[HEDGE] = h
    move = out.index.difference(k)                                      # as live: a fund that may not trade is neither
    g = float(out[move].abs().sum())                                    # scaled nor counted, so it can sit on top of `cap`
    if g > cap:
        out[move] = out[move] * (cap / g)
    f = out[names]
    out[names] = f.where((f == c) | (f.abs() >= dust), 0.0)             # the sleeve closes a traded fund this small
    return out[out != 0.0]


def _decide(asof: dt.date, panels: dict, own: str, *, hedge: bool, ceiling_first: bool,
            hold: bool = False) -> pd.Series:
    if hold and not (hedge and ceiling_first):
        raise ShadowError("the hold may not run without the hedge and the ceiling first")
    if not is_trading_day(asof):
        raise ValueError(f"{asof} is not a trading day; the engine decides on sessions only")
    fz = spec()["frozen"]
    uni, m = list(fz["universe"]), float(fz["sizing_multiplier"])
    d = _panel(asof, panels[CEF], uni)
    closes = d.pivot(index="date", columns="symbol", values="close").sort_index()
    if hedge and not (HEDGE in closes and np.isfinite(closes[HEDGE].get(pd.Timestamp(asof), np.nan))):
        raise Unmeasured(f"{HEDGE} has no close dated {asof}")
    late = _late(asof, d, uni)
    cur = held(asof, panels[PLANS], panels[own], closes, hedge)
    stray = sorted(set(cur.index) - set(uni) - set(NO_FUND_VALUE))
    if stray:
        raise ShadowError(f"the book holds {stray}, neither C4's funds nor the hedge")
    tgt = target(asof, d, late)
    if tgt is None:
        return cur
    out = trade(cur / m, tgt, set(late), hedge=hedge, ceiling_first=ceiling_first, band=float(fz["band_width"]),
                cap=float(fz["max_gross_stress"]) / m, step=HEDGE_STEP / m, dust=float(fz["min_abs_weight"]),
                still=repeated(asof, d, late) if hold else frozenset())
    return (out * m).sort_index()


def hedge_ceiling(asof: dt.date, panels: dict) -> pd.Series:
    """C4's rule with the AMLP hedge, and the ceiling applied to the target before the band."""
    return _decide(asof, panels, OWN_HEDGE, hedge=True, ceiling_first=True)


def hedge_ceiling_hold(asof: dt.date, panels: dict) -> pd.Series:
    """`hedge_ceiling`, with a fund whose value repeats left alone for up to HOLD_MAX sessions."""
    return _decide(asof, panels, OWN_HOLD, hedge=True, ceiling_first=True, hold=True)


def rule_copy(asof: dt.date, panels: dict) -> pd.Series:
    """C4's rule as it is, on this module's data and path: what `hedge_ceiling` is compared with."""
    return _decide(asof, panels, OWN_COPY, hedge=False, ceiling_first=False)
