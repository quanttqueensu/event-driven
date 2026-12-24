"""A minimum order that cannot push the book over its gross limit.

WHY THIS EXISTS. The sleeve scales the whole book to `max_gross_stress` first
(cef_discount.py `_cap_gross`), and `decide.decide` skips small orders second. Skipping is
symmetric: the small REDUCTIONS the cap asked for are skipped too, while the large additions go.
The plan then ends above the cap and adds gross, which `gate.stress_breach` refuses, so the book
misses the session. On Alpaca `run.fit_to_buying_power` would have scaled such a plan to fit. A
book switched to IBKR has no such fit (its buying power is the twin's to check), so there the
refusal stands. With `rebalance.min_trade_usd` at 0, the value both specs ship, no order is
skipped and none of this can happen: `decide_capped` then returns `decide`'s own decision object.

WHAT IT DOES. The names whose orders are skipped keep the shares they hold. The names that do
trade share the room that is left under the cap: their weight targets are scaled by ONE factor,
so their sizes relative to each other stay where the signal put them, and the plan is decided
again. A scaled order can itself fall under the minimum; its name then joins the kept ones and the
rest is solved again. The kept set only grows, so this ends within one pass per name.

THE TWIN TRADES THE TARGETS, NOT THE ORDERS. quantt/twin/books.py copies `targets[sym]["target"]`
for the core and C4, so an order `decide` skipped for size would be sent by the twin all the same:
a minimum in the spec would save nothing at IBKR. So a skipped name's target is written as the
shares it holds. The twin then has no change to make in it for this book, and the sleeve's own
wish stays in the plan as `below_minimum`.

A FULL CLOSE IS ALWAYS SENT, whatever its size. A name the sleeve wants flat has no later order
to be rolled into, so a skipped close would stay in the book until the name is traded again.

OVER THE CAP, NOT ONLY "REFUSED". A book whose prices moved it past the cap is brought back by
those same small reductions, and gate 8 passes a plan that adds no gross however far over it
stays. Left skipped they would accumulate towards the Reg T limit (2.0x), which refuses even a plan
that adds nothing. So the test here is where the plan ENDS, stricter than the gate's.

The factor applies to the name's target, not to its order, so on a tight day a name the signal
adds to can be trimmed instead, as `_cap_gross` itself does. NOT COVERED: the combined book
(combine.py) and the events book call `decide.decide` with their own minimum.

WHEN IT CANNOT FIT (nothing large enough trades, the kept names alone fill the cap, or a name that
must be scaled is share-sized and not weight-sized), the plan with NO minimum is returned: the
plan these books send today. It is named in the notes, never silent, and the gate judges it like any other.
"""
from __future__ import annotations

import dataclasses
import math

from . import decide as dec
from . import gate as gt

NOTE = "minimum order"
SKIPPED = "no trade: |delta|"            # decide.decide's note for an order under the minimum


def _gross(shares: dict, closes: dict) -> float:
    return sum(abs(q) * closes[s] for s, q in shares.items() if q)


def _priced(symbols, closes: dict) -> bool:
    return all(isinstance(closes.get(s), (int, float)) and math.isfinite(closes[s])
               and closes[s] > 0 for s in symbols)


def _noted(decision, line: str):
    return dataclasses.replace(
        decision, notes={**decision.notes, "*": [*decision.notes.get("*", []), line]})


def _targets_held(decision):
    """Each name whose order the minimum skipped, with its target written as the shares it holds
    and the sleeve's own wish kept beside it (`below_minimum`). WHY: THE TWIN TRADES THE TARGETS
    (module docstring)."""
    tgt = {}
    for sym, t in decision.targets.items():
        skipped = any(str(n).startswith(SKIPPED) for n in decision.notes.get(sym, []))
        tgt[sym] = {**t, "target": t["current"], "below_minimum": t["target"]} if skipped else t
    return dataclasses.replace(decision, targets=tgt)


def decide_capped(targets, positions: dict, equity: float, closes: dict, shortable: dict, *,
                  min_trade_usd: float, max_gross_stress: float | None, **kw):
    """`decide.decide`, with a minimum order that respects `max_gross_stress`. `equity` is the
    equity the plan is sized on; `kw` goes to `decide.decide` unchanged."""
    def decide(tg, floor):
        return dec.decide(tg, positions, equity, closes, shortable, min_trade_usd=floor,
                          always_close=True, **kw)

    first = decide(targets, min_trade_usd)
    if min_trade_usd == 0:
        return first
    if max_gross_stress is None:
        return _targets_held(first)
    held_names = [s for s, q in positions.items() if q]
    if not _priced({*held_names, *(o.symbol for o in first.orders)}, closes):
        return _targets_held(first)     # gate 8 refuses it, naming the unpriced name
    cap = max_gross_stress * equity

    def ends(d):
        after = gt.projected_positions(d.orders, positions)
        return after, _gross(after, closes) > cap

    after, over = ends(first)
    if not over:
        return _targets_held(first)
    tg = {t.instrument: t for t in targets}
    decision, kept, scale = first, set(), 1.0
    for _ in range(len(tg) + 1):
        traded = {o.symbol for o in decision.orders} - kept
        kept = set(after) - traded
        scaled = [s for s in traded if after.get(s, 0)]
        room = cap - _gross({s: after[s] for s in kept}, closes)
        # What the scaled names are asked to hold, in dollars, before whole-share truncation.
        want = sum(abs(tg[s].weight) * equity for s in scaled if tg[s].weight is not None)
        if room <= 0 or want <= 0 or any(tg[s].weight is None for s in scaled):
            break
        f = min(1.0, room / want)
        scale *= f
        for s in scaled:
            tg[s] = dataclasses.replace(tg[s], weight=tg[s].weight * f)
        decision = decide([tg[t.instrument] for t in targets], min_trade_usd)
        after, over = ends(decision)
        if not over:
            return _noted(_targets_held(decision), f"{NOTE} {min_trade_usd:g}: the names that trade scaled "
          f"x{scale:.4f} to stay under max_gross_stress "
          f"{max_gross_stress:g}")
    return _noted(decide(targets, 0.0),
                  f"{NOTE} {min_trade_usd:g} NOT applied: no plan with it stays under "
                  f"max_gross_stress {max_gross_stress:g}; decided with no minimum")
