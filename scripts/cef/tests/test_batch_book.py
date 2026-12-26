"""The batch book against the authority's own target row and band on synthetic funds, and its timing."""
import numpy as np
import pandas as pd
import pytest

from scripts.cef import batch_book as bb
from scripts.cef import band_frontier as bf

DEP = dict(window=252, smooth=1, clip=4.0, shape="linear", level_share=1.0, min_adv=3e6, name_cap=None, vol_look=63, inv_vol=False, dead=0.0, band=0.048,
           thin="flatten", min_names=6)
KW = dict(capital=1e5, mult=1.3, cap=1.8, vol_target=0.06)


def panel(T=520, N=9, seed=0):
    g, ix = np.random.default_rng(seed), pd.bdate_range("2015-01-01", periods=T)
    r = 0.008 * (g.standard_normal((T, N)) + g.standard_normal((T, 1)))
    disc = np.cumsum(g.standard_normal((T, N)), 0) * 0.3
    adv = 3e6 * np.exp(0.6 * g.standard_normal((T, N)) + 0.4)
    return bb.Panel(ix, [f"F{i}" for i in range(N)], disc, adv, r, r + 1e-4, 10 * np.exp(np.cumsum(r, 0)), np.arange(N) % 2, np.full(N, 1.0))


def test_equals_the_authority_row_by_row():
    p = panel()
    z, ret = pd.DataFrame(p.z(252, 1), p.index, p.names).clip(-4, 4), pd.DataFrame(p.ret, p.index, p.names)
    T, thin = pd.DataFrame(0.0, p.index, p.names), []
    for i in range(len(p.index)):
        row = bf._eligible(z.iloc[i], pd.Series(p.adv[i], p.names), 3e6)
        thin.append(len(row) < 6)
        if thin[-1]:
            T.iloc[i] = T.iloc[i - 1] if i else 0.0
        else:
            T.iloc[i] = bf._target_row(row, ret, i).reindex(p.names).fillna(0.0)
    assert 20 < np.sum(thin[260:]) < 200
    H = np.zeros(T.shape)
    cur = np.zeros(len(p.names))
    for i, t in enumerate(T.to_numpy()):
        d = t - cur
        cur = np.where(np.abs(d) > 0.048, t - np.sign(d) * 0.048, cur) if not thin[i] else 0 * cur
        s = np.abs(cur).sum()
        cur = cur * min(1.0, 1.8 / 1.3 / s) if s > 0 else cur
        H[i] = 1.3 * cur
    assert max(bb.check_deployed(p, DEP, T, pd.DataFrame(H, p.index), **KW).values()) < 1e-12
    q = panel()
    q.total[:] = q.total * -7
    r = bb.run(q, [DEP], **KW)["gross"][:, 0]
    assert np.allclose(r[2:], (np.array(H)[:-2] * q.total[2:]).sum(1))          # the book decided on t earns t+2, whatever the return is
    with pytest.raises(ValueError, match="not the deployed book"):
        bb.check_deployed(p, {**DEP, "band": 0.05}, T, pd.DataFrame(H, p.index), **KW)


def test_a_version_does_not_depend_on_its_company():
    p, a, b = panel(), {**DEP, "shape": "rank", "level_share": 0.5}, {**DEP, "inv_vol": True, "name_cap": 0.15, "thin": "hold", "smooth": 3, "vol_look": 21}
    both, one = bb.run(p, [DEP, a, b], **KW), [bb.run(p, [r], **KW) for r in (DEP, a, b)]
    for k in ("gross", "fixed", "borrow"):
        assert np.allclose(both[k], np.column_stack([o[k][:, 0] for o in one]), atol=1e-13)


def test_decide_t_fill_t1_earn_t2_and_nothing_later_is_read():
    p, q, at = panel(), panel(), 400
    for x in (q.disc, q.adv, q.ret, q.px):
        x[at] *= 1.5                                           # change what is known at the close of row 400 only
    a, b = (bb.run(x, [{**DEP, "thin": "hold"}], keep=True, **KW) for x in (p, q))
    assert np.array_equal(a["T"][:at], b["T"][:at]) and not np.array_equal(a["T"][at], b["T"][at])
    diff = np.flatnonzero(np.abs(a["gross"] - b["gross"])[:, 0] > 0)
    assert diff[0] == at + 2                                   # earned two sessions later
    assert np.flatnonzero(np.abs(a["traded"] - b["traded"])[:, 0] > 0)[0] == at + 1
    c = bb.run(p.cut(p.index[at]), [{**DEP, "thin": "hold"}], keep=True, **KW)
    assert np.array_equal(c["T"], a["T"][:at + 1])


def test_commission_matches_the_published_schedule_order_by_order():
    px = np.array([15.0, 15.0, 15.0, 0.0])
    fixed, tiered = bb.commission(np.array([[0.0015, 0.15, -0.0001, 0.0]]), px, 1e5)
    # 10 shares: 1.00; 1,000 shares: 5.00; the third is under a share and is not sent; the fourth has no order
    assert fixed[0] * 1e5 == pytest.approx(6.0 + 1010 * 3e-6)
    assert tiered[0] * 1e5 == pytest.approx(0.35 + 3.5 + 1010 * (0.0012 + 3e-6))


def test_a_shuffled_signal_keeps_todays_eligibility():
    p = panel()
    src = np.roll(np.arange(len(p.index)), 100)[:, None]
    p.adv[450] = 1.0
    r = bb.run(p, [DEP], src=src, keep=True, **KW)
    assert (r["H"][450] == 0).all() and np.abs(r["H"][400]).sum() > 0


def test_a_copy_under_another_name_is_refused():
    with pytest.raises(ValueError, match="copy"):
        bb.run(panel(60), [{**DEP, "shape": "rank", "dead": 0.5}], **KW)


def test_missing_prices_and_missing_families_are_counted():
    p = panel()
    p.px[430:] = np.nan
    p.family[:] = np.arange(len(p.names))
    r = bb.run(p, [{**DEP, "level_share": 0.5}], **KW)
    assert r["unpriced"][430:].sum() > 0 == r["unpriced"][:430].sum() and r["unblended"][300:].any()


def test_every_setting_must_be_stated():
    r = dict(DEP)
    del r["band"]
    with pytest.raises(ValueError, match="missing"):
        bb.run(panel(60), [r], **KW)


def test_no_tilt_is_todays_book_and_a_tilt_is_held_and_earned_two_sessions_later():
    p, r = panel(), {**DEP, "thin": "hold", "min_names": 1}
    a, z = bb.run(p, [r], keep=True, **KW), np.zeros((len(p.index), 1, len(p.names)))
    b = bb.run(p, [r], tilt=z, keep=True, **KW)
    assert all(np.array_equal(a[k], b[k]) for k in ("gross", "fixed", "tiered", "borrow", "H"))
    z[400, 0, 3] = 0.5
    c = bb.run(p, [r], tilt=z, keep=True, **KW)
    assert np.flatnonzero(np.abs(c["H"] - a["H"]).sum((1, 2)))[0] == 400 and np.flatnonzero(c["gross"] != a["gross"])[0] == 402
    with pytest.raises(ValueError, match="tilt must be"):
        bb.run(p, [r], tilt=z[1:], **KW)
