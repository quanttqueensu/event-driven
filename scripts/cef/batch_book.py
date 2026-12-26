"""Thousands of versions of a CEF discount book in one pass, for `scripts/research/montecarlo.py`.

WHY THIS FILE EXISTS (team lead, 2026-12-24: "monte carlo simulation level of breadth in shadow books"). `band_frontier.build_targets` plus
`band_gross_capped` is the authority on the book, and it builds one version at a time, row by row in pandas, too slow to look at thousands. This module
runs the SAME rule for every version at once. It is not a second definition of the book: `check_deployed` rebuilds the deployed settings
here and compares target and held book with the authority's own frames cell by cell, and gross with that book earned two sessions later, and a caller must run it before it believes any other row.

TIMING. A row decided on session t uses the discount, the z-score's window ending t-1, ADV ending t-1 and returns through t, exactly as
`band_frontier.build_panel` does. It fills at t+1's close and earns t+2 (`harness.EXEC_LAG`). `run` keeps the held books of the
last EXEC_LAG decisions and earns the oldest, so the lag has one name here too. Commission, fills and borrow are booked on the FILL session (t+1)
because that is when the cash leaves; the harness books turnover on the decision row, one session earlier, so daily series differ by a shift of one.

COSTS use IBKR's published schedule. Gross is always returned beside every cost line and no cost is netted in here.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from scripts.research.harness import BORROW_COLLATERAL_MARKUP, BORROW_DAY_COUNT, EXEC_LAG

MIN_PERIODS = 120                         # band_frontier.MIN_PERIODS: a z needs this many past discounts
VOL_FLOOR, VOL_CEIL = 0.2, 2.5            # band_frontier._target_row's clip on the vol scalar
THIN = ("flatten", "hold")

# Every setting a version must state. No defaults: a missing key raises.
KEYS = ("window", "smooth", "clip", "shape", "level_share", "min_adv", "name_cap", "vol_look", "inv_vol", "dead", "band", "thin", "min_names")


@dataclass
class Panel:
    """Date x fund arrays on one index, all as known at that row's close. `ret` is the price return the vol scalar reads; `total` is
    the return the book earns, distributions on the ex-date. `fee` is one annual borrow fee per fund in percent, NaN where none was measured."""
    index: pd.DatetimeIndex
    names: list
    disc: np.ndarray
    adv: np.ndarray
    ret: np.ndarray
    total: np.ndarray
    px: np.ndarray
    family: np.ndarray
    fee: np.ndarray
    _z: dict = field(default_factory=dict)

    def cut(self, end) -> "Panel":
        """The panel as it stood at `end`: later rows are not merely hidden from the score, they are gone before anything is computed."""
        k = self.index <= pd.Timestamp(end)
        return Panel(self.index[k], self.names, self.disc[k], self.adv[k], self.ret[k], self.total[k], self.px[k], self.family, self.fee)

    def z(self, window: int, smooth: int) -> np.ndarray:
        """Unclipped z of today's discount against its own past `window` sessions, that window ending yesterday. `smooth` > 1 replaces
        today's discount by the mean of the last `smooth` sessions, today included; the reference window is not smoothed."""
        if (window, smooth) not in self._z:
            d = pd.DataFrame(self.disc)
            past = d.rolling(window, min_periods=min(MIN_PERIODS, window))
            now = d if smooth == 1 else d.rolling(smooth, min_periods=smooth).mean()
            self._z[window, smooth] = ((now - past.mean().shift(1)) / past.std().shift(1).replace(0, np.nan)).to_numpy()
        return self._z[window, smooth]


def _params(rows: list[dict]) -> dict:
    for r in rows:
        if set(r) != set(KEYS):
            raise ValueError(f"a version must state exactly {KEYS}; missing {sorted(set(KEYS) - set(r))}, unknown {sorted(set(r) - set(KEYS))}")
        if r["shape"] not in ("linear", "rank") or r["thin"] not in THIN:
            raise ValueError(f"shape or thin not known: {r}")
        if r["shape"] == "rank" and r["dead"] > 0:
            raise ValueError("a rank has no dead zone: this version is a copy of the one with dead=0, and a copy must not be counted as a new idea")
    f = lambda k, t=float: np.array([t(r[k]) for r in rows])
    sig = sorted({(r["window"], r["smooth"]) for r in rows})
    return dict(sig=sig, s=np.array([sig.index((r["window"], r["smooth"])) for r in rows]), clip=f("clip"), rank=np.array([r["shape"] == "rank" for r in rows]),
                share=f("level_share"), adv=f("min_adv"), cap=np.array([np.inf if r["name_cap"] is None else r["name_cap"] for r in rows]),
                look=f("vol_look", int), iv=f("inv_vol", bool), dead=f("dead"), band=f("band"), hold=np.array([r["thin"] == "hold" for r in rows]),
                nmin=f("min_names", int))


def _unit(w):
    g = np.abs(w).sum(1, keepdims=True)
    return np.divide(w, g, out=np.zeros_like(w), where=g > 0)


def _vol(w, hist, look):
    """Annualised sd of today's weights on each version's last `look` sessions (`cef_discount._book_vol`)."""
    if len(hist) < 2:                               # the panel's first rows: no vol yet, so the scalar stays 1.0 as in the authority
        return np.zeros(len(w))
    p, out = w @ hist.T, np.empty(len(w))
    for k in np.unique(look):
        m = look == k
        out[m] = p[m][:, -k:].std(1, ddof=1) * np.sqrt(252)
    return out


def targets_row(p: Panel, a: dict, t: int, src: np.ndarray, vol_target: float, prev: np.ndarray, ret0: np.ndarray, G: np.ndarray):
    """(targets, thin, unblended) for every version on row t; `unblended` marks a version that asks for the level book on a row that has none, where
    the live sleeve raises and this one trades the z book, so a caller must look at the count. `src[v]` is the row whose SIGNAL version v reads: t itself, or another row for the
    shuffled-signal control, which must keep today's prices, eligibility by ADV and vol scalar and lose only the information."""
    V, N = len(src), len(p.names)
    zs = [p.z(*k) for k in a["sig"]]
    z = np.stack([zs[a["s"][v]][src[v]] for v in range(V)]) if (src != t).any() else np.stack([x[t] for x in zs])[a["s"]]
    el = np.isfinite(z) & (np.nan_to_num(p.adv[t], nan=-1.0)[None] >= a["adv"][:, None])
    n = el.sum(1)
    thin = n < a["nmin"]
    x = np.where(el, np.clip(np.nan_to_num(z), -a["clip"][:, None], a["clip"][:, None]), 0.0)
    if (a["dead"] > 0).any():                       # a z inside the dead zone asks for no position before the demeaning
        x = np.where(np.abs(x) < a["dead"][:, None], 0.0, x)
    if a["rank"].any():
        r = np.where(el, np.nan_to_num(z), np.inf).argsort(1, kind="stable").argsort(1).astype(float)
        x = np.where(a["rank"][:, None] & el, r, x)
    mean = np.divide(x.sum(1), n, out=np.zeros(V), where=n > 0)
    w = np.where(el, -(x - mean[:, None]), 0.0)
    hist = ret0[max(0, t + 1 - a["look"].max()):t + 1]
    if a["iv"].any():                               # weight by 1/vol, then remove the net it creates in proportion to gross
        sd = np.zeros((V, N))
        for k in np.unique(a["look"]) if len(hist) > 1 else ():        # each version's own look, never the longest one in the batch
            sd[a["look"] == k] = hist[-k:].std(0, ddof=1)
        q = np.where(sd > 0, 1.0 / np.where(sd > 0, sd, 1.0), 0.0)
        y = w * q
        up, dn = np.clip(y, 0, None).sum(1), np.clip(-y, 0, None).sum(1)
        k = np.divide(up, dn, out=np.ones(V), where=dn > 0)
        w = np.where(a["iv"][:, None], np.where(y < 0, y * k[:, None], y), w)
    w = _unit(w)
    lv, ok = a["share"] < 1.0, np.zeros(V, bool)
    if lv.any():                                    # the within-family level book, blended at equal risk (cef_discount._blend_unit_book)
        d = np.where(el, np.nan_to_num(p.disc[src] if (src != t).any() else np.broadcast_to(p.disc[t], (V, N))), 0.0)
        cnt = el.astype(float) @ G
        fm = np.divide(d @ G, cnt, out=np.zeros_like(cnt), where=cnt > 0)
        big = (cnt >= 2)[:, p.family]
        wl = _unit(np.where(el & big, -(d - fm[:, p.family]), 0.0))
        sz, sl = _vol(w, hist, a["look"]), _vol(wl, hist, a["look"])
        ok = lv & (sz > 0) & (sl > 0)
        mix = np.divide(a["share"], sz, out=np.zeros(V), where=ok)[:, None] * w + np.divide(1 - a["share"], sl, out=np.zeros(V), where=ok)[:, None] * wl
        w = np.where(ok[:, None], _unit(mix), w)
    if np.isfinite(a["cap"]).any():                 # one fund's share of the unit book; what is cut is not handed to the others
        w = np.clip(w, -a["cap"][:, None], a["cap"][:, None])
    s = _vol(w, hist, a["look"])
    w = w * np.where(s > 0, np.clip(np.divide(vol_target, s, out=np.ones(V), where=s > 0), VOL_FLOOR, VOL_CEIL), 1.0)[:, None]
    return np.where(thin[:, None], prev, w), thin, lv & ~ok & ~thin


def commission(dw, px, capital, *, close_fee=0.0010):
    """(fixed, tiered) commission a version pays on one session's orders, as fractions of capital (IBKR Pro, US stocks, first 300,000 shares a
    month; published schedule read 2026-12-24). Every order is charged NYSE's closing-auction fee on the tiered plan. An order under one share is not sent, and one with no price costs nothing here:
    the callers count those as `unpriced`. The sale charge needs the sign."""
    val = np.abs(dw) * capital
    sh = np.floor(np.divide(val, px[None], out=np.zeros_like(val), where=px[None] > 0) + 1e-9)
    on, val = sh >= 1, sh * np.nan_to_num(px)[None]
    reg = 0.000003 * sh + np.where(dw < 0, 0.0000206 * val, 0.0)
    fixed = np.where(on, np.minimum(np.maximum(1.00, 0.005 * sh), 0.01 * val) + reg, 0.0)
    tier = np.where(on, np.minimum(np.maximum(0.35, 0.0035 * sh), 0.01 * val) + (close_fee + 0.0002) * sh + reg, 0.0)
    return fixed.sum(1) / capital, tier.sum(1) / capital


def run(p: Panel, rows: list[dict], *, capital: float, mult: float, cap: float, vol_target: float, start=None, src=None, tilt=None, keep=False) -> dict:
    """Every version from the panel's first row; output from `start`. Arrays are (sessions, versions), fractions of capital, costs positive.

    gross     total return of the held book
    fixed, tiered, traded   commission and dollars traded, on the fill session
    borrow    the short book at `fee`, calendar days; `uncovered` is the short weight with no measured fee, never charged as zero silently
    largest   the biggest single position, as a fraction of capital
    unpriced  weight ordered on a session with no price, which carries no commission here; `unblended` see `targets_row`
    `tilt` (sessions, versions, funds) is a weight added to each version's target on the row it was decided, before the band, zero on a thin session;
    None is today's book exactly. It is how an input that passed `signal_test` is tried inside the real book.
    `src` (sessions, versions) names the row each version's signal is read from; None is its own row. `keep` also returns T and H."""
    a, V, (Tn, N) = _params(rows), len(rows), p.disc.shape
    if tilt is not None and (np.shape(tilt) != (Tn, V, N) or not np.isfinite(tilt).all()):
        raise ValueError(f"tilt must be a finite ({Tn}, {V}, {N}) array, one row per session of the panel")
    ret0, tot, px = np.nan_to_num(p.ret), p.total, p.px
    G = np.eye(p.family.max() + 1)[p.family]
    fee, nofee = np.nan_to_num(p.fee) / 100.0, ~np.isfinite(p.fee)
    days = np.r_[0, np.diff(p.index.values).astype("timedelta64[D]").astype(float)]
    first = 0 if start is None else p.index.searchsorted(pd.Timestamp(start))
    out = {k: np.zeros((Tn, V)) for k in ("gross", "fixed", "tiered", "traded", "borrow", "uncovered", "short", "largest", "unpriced", "unblended")}
    held = [np.zeros((V, N)) for _ in range(EXEC_LAG + 1)]          # held[k] = the book decided k sessions ago, once shifted
    prevT, cur, ucap = np.zeros((V, N)), np.zeros((V, N)), cap / mult
    KT, KH = [], []
    for t in range(Tn):
        # session t earns the book decided EXEC_LAG sessions ago; its fill happened at t-1's close
        h = held[EXEC_LAG - 1]
        gap = ~np.isfinite(tot[t])
        out["gross"][t] = h @ np.nan_to_num(tot[t])
        if gap.any() and np.abs(h[:, gap]).max() > 0 and t >= first:
            out.setdefault("gaps", []).append((t, int((np.abs(h[:, gap]) > 0).any(0).sum())))
        sh = np.clip(-h, 0, None)
        out["borrow"][t] = sh @ fee * BORROW_COLLATERAL_MARKUP * days[t] / BORROW_DAY_COUNT
        out["uncovered"][t], out["short"][t], out["largest"][t] = sh[:, nofee].sum(1), sh.sum(1), np.abs(h).max(1)
        # the order decided at t-1 fills at t's close
        dw = held[0] - held[1]
        out["traded"][t], out["unpriced"][t] = np.abs(dw).sum(1), np.abs(dw[:, ~(px[t] > 0)]).sum(1)
        out["fixed"][t], out["tiered"][t] = commission(dw, px[t], capital)
        # decide on t
        T, thin, out["unblended"][t] = targets_row(p, a, t, np.full(V, t) if src is None else src[t], vol_target, prevT, ret0, G)
        prevT = T
        if tilt is not None:
            T = T + np.where(thin[:, None], 0.0, tilt[t])
        g = T - cur
        mv = np.abs(g) > a["band"][:, None]
        cur = np.where(mv, T - np.sign(g) * a["band"][:, None], cur)
        cur = np.where((thin & ~a["hold"])[:, None], 0.0, cur)      # the live core sells to flat on a thin session
        gr = np.abs(cur).sum(1)
        cur = cur * np.where(gr > ucap, ucap / np.where(gr > 0, gr, 1.0), 1.0)[:, None]
        held = [mult * cur] + held[:-1]
        if keep:
            KT.append(T.copy()), KH.append(mult * cur)
    r = {k: (v[first:] if k != "gaps" else v) for k, v in out.items()}
    r["index"] = p.index[first:]
    if keep:
        r["T"], r["H"] = np.stack(KT), np.stack(KH)
    return r


def check_deployed(p: Panel, row: dict, T: pd.DataFrame, H: pd.DataFrame, *, since=None, tol=1e-9, **kw) -> dict:
    """Refuse to go on unless the deployed settings, run here, equal the authority's target and held book cell by cell. `since` skips the
    first rows of a panel that was cut at its start, where the authority still saw older discounts; the band can carry a gap in the held book for years, so the date is found, not assumed."""
    r = run(p, [row], keep=True, **kw)
    thin = np.abs(H.to_numpy()).sum(1) == 0 if row["thin"] == "flatten" else np.zeros(len(H), bool)      # a flat row's target is never traded
    k = np.ones(len(H), bool) if since is None else np.asarray(H.index >= pd.Timestamp(since))
    dT, dH = np.abs(r["T"][:, 0] - T.to_numpy())[k & ~thin].max(), np.abs(r["H"][:, 0] - H.to_numpy())[k].max()
    if not (dT <= tol and dH <= tol):
        raise ValueError(f"the batch book is not the deployed book: largest gap in the target {dT:.2e}, in the held book {dH:.2e}")
    g = (np.vstack([np.zeros((EXEC_LAG, H.shape[1])), H.to_numpy()[:-EXEC_LAG]]) * np.nan_to_num(p.total)).sum(1)
    dG = np.abs(r["gross"][:, 0] - g)[k].max() if since is None else np.abs(r["gross"][:, 0] - g)[k][EXEC_LAG:].max()
    if not dG <= tol:
        raise ValueError(f"the batch book does not earn what the deployed book earns two sessions later: largest gap {dG:.2e}")
    return dict(target=float(dT), held=float(dH), gross=float(dG))
