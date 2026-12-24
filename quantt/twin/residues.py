"""Corporate-action residues: positions IBKR holds that no plan may trade and the ledger does not hold.

WHY (team lead 2026-12-02, "Fix tonight, trade if ready"). On 2026-12-02 IBKR paper processed the
reorganization of Permian Basin Royalty Trust (Alpaca corporate action e08d3698, effective
2026-12-01): each unit became one share of PBT Land and Minerals (same ticker, PBT) and one escrow
unit, PBT.ESC (IBKR conId 951657469). The events sleeve units_exdate_after was short 119 units, so
the account holds PBT.ESC -119. IBKR has no contract a client can resolve for it
(`reqContractDetails` finds none), so:
  * the ledger cannot hold it: the send trades every slug's holding toward its plan's target, and
    would order 119 PBT.ESC that it cannot resolve;
  * the send's ledger check (`check_against_broker`) and the verify's reconcile compare IBKR's
    positions with the ledger symbol by symbol, and would refuse every session on it.

A residue is recorded in ops/twin/residues.json by a person, from the corporate action's own record,
at the exact quantity IBKR shows. `split` takes it out of IBKR's positions BEFORE anything compares
them with the ledger or orders from them, and refuses unless IBKR holds exactly that quantity: a
residue that changes or vanishes is a new corporate-action event that a person must look at, never
something absorbed. Its value is not marked (an escrow unit has no print): the verify records the
residues beside the P&L, apart from it, and the record says so.

What this does NOT handle (stated, not hidden): two IBKR rows under one ticker (the old and the new
contract, as on the evening of 2026-12-02) still refuse in `quantt.broker.ibkr.IBKRClient.positions`;
IBKR had resolved that by the next morning.

A DISTRIBUTION PAID IN SHARES (`stock_distributions` in the same file; team lead 2026-12-23, "hold
back only TY, so the other names can trade"). Tri-Continental (TY) paid its 2026 capital gain in
shares by default. The twin held 17 TY on the record date, so on 2026-12-23 IBKR listed TY at
7.3443: the ledger's 6 plus 1.3443. `position_rows` refuses any fraction, so one name stopped the
probe and would have stopped the send for every book, that day and every day after. Unlike PBT.ESC
the extra sits INSIDE a name the ledger holds, so it cannot be left out by name:
`positions_apart` takes the recorded extra off that name's one IBKR row BEFORE the strict reader
sees it, and what is left must be whole shares; the send's ledger check and the verify's reconcile
then compare that remainder with the ledger as strictly as any other name. If IBKR changes the
extra (the fraction sold for cash, say) the remainder is not whole, or not the ledger's, and the
twin refuses as before. The amounts are decimal strings, never floats: 7.3443 - 1.3443 is 6 only in
decimal arithmetic.
  * NO ORDER GOES IN SUCH A NAME while it is recorded: the send sets every slug's target in it back
    to the slug's holding (`quarantine.hold_targets`). The book is NOT held, unlike a quarantine:
    the ledger's shares and the official close still belong together, so its equity is measured.
  * The extra is in no slug's P&L and is not marked: the ledger's P&L is price-only, so it carries
    no distribution, paid in cash or in shares.
  * Read here by the send, the verify, the probe and the Flex read. `flex-check`,
    `ops/rebuild_twin_read.py` and the one-time epoch still use the strict reader, so they refuse
    while an extra is held.
A fraction nobody has recorded here is quantt/twin/hold_one.py's subject, behind a switch that is off.
"""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from quantt.twin import config

RESIDUES_FILE = config.REPO / "ops" / "twin" / "residues.json"
REQUIRED = ("shares", "since", "slug", "corporate_action", "ruling")
STOCK_KEY = "stock_distributions"


class ResidueError(RuntimeError):
    """The residue file is malformed, or IBKR does not hold a residue at its recorded quantity."""


def load(path: Path | None = None) -> dict:
    """{symbol: entry} from the residue file. The file is part of the release: a missing or
    malformed one raises, naming what is wrong (no default: an empty dict would hide a residue)."""
    p = Path(path or RESIDUES_FILE)
    try:
        doc = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ResidueError(f"{p}: {type(e).__name__}: {e}") from None
    res = doc.get("residues") if isinstance(doc, dict) else None
    if not isinstance(res, dict):
        raise ResidueError(f"{p}: 'residues' is {res!r}, not an object")
    for s, r in res.items():
        if not isinstance(s, str) or not s or not isinstance(r, dict):
            raise ResidueError(f"{p}: residue {s!r} is {r!r}")
        missing = [k for k in REQUIRED if k not in r]
        if missing:
            raise ResidueError(f"{p}: residue {s} lacks {missing}")
        q = r["shares"]
        if type(q) is not int or q == 0:
            raise ResidueError(f"{p}: residue {s}: shares is {q!r}, not a non-zero whole number")
    return res


def split(pos: dict, res: dict) -> tuple:
    """(IBKR's positions without the residues, {symbol: shares} of the residues as IBKR holds them).

    Every residue must be held at exactly its recorded quantity. Any other quantity, zero among
    them, raises naming both: the twin neither trades nor books until a person has looked."""
    rest = dict(pos)
    held = {}
    for s, r in sorted(res.items()):
        got = rest.pop(s, 0)
        if got != r["shares"]:
            raise ResidueError(f"corporate-action residue {s}: IBKR holds {got:+d}, {RESIDUES_FILE.name} records "
                               f"{r['shares']:+d} (since {r['since']}; {r['corporate_action'][:120]}): a person "
                               "must look at it before the twin trades or books")
        held[s] = got
    return rest, held


def load_stock_distributions(path: Path | None = None) -> dict:
    """{symbol: entry with `shares` as a Decimal} for the distributions IBKR paid in shares.

    An absent key records none, and that is not a hidden default: with nothing recorded the strict
    reader refuses the fraction itself. A malformed entry raises, and so does a name that is also a
    residue (which of the two records would take it out cannot be told)."""
    p = Path(path or RESIDUES_FILE)
    res = load(p)
    out = json.loads(p.read_text()).get(STOCK_KEY, {})
    if not isinstance(out, dict):
        raise ResidueError(f"{p}: {STOCK_KEY!r} is {out!r}, not an object")
    parsed = {}
    for s, r in out.items():
        if not s or not isinstance(r, dict):
            raise ResidueError(f"{p}: stock distribution {s!r} is {r!r}")
        missing = [k for k in REQUIRED if k not in r]
        if missing:
            raise ResidueError(f"{p}: stock distribution {s} lacks {missing}")
        if s in res:
            raise ResidueError(f"{p}: {s} is both a residue and a stock distribution")
        try:
            q = Decimal(r["shares"]) if isinstance(r["shares"], str) else None
        except InvalidOperation:
            q = None
        if q is None or not q.is_finite() or q == 0:
            raise ResidueError(f"{p}: stock distribution {s}: shares is {r['shares']!r}, not a non-zero "
                               "decimal in a string")
        parsed[s] = {**r, "shares": q}
    return parsed


def less_extras(rows: list, extras: dict | None = None) -> tuple:
    """(rows with each recorded stock distribution taken off its name's row, {symbol: extra shares as
    a string}). `rows` is not changed: the verify saves it as IBKR sent it.

    Raises ResidueError when a recorded name is not on exactly one row, or when what is left is not
    whole shares: the extra changed, and a person must look."""
    from quantt.broker.ibkr import from_ib_symbol
    extras = load_stock_distributions() if extras is None else extras
    rows = [dict(r) for r in rows]
    held = {}
    for s, e in sorted(extras.items()):
        mine = [r for r in rows if from_ib_symbol(r.get("local_symbol") or r.get("symbol") or "") == s]
        what = (f"{RESIDUES_FILE.name} records {e['shares']:+} from a distribution paid in shares (since "
                f"{e['since']}): a person must look at it before the twin trades or books")
        if len(mine) != 1:
            raise ResidueError(f"stock distribution {s}: IBKR lists it on {len(mine)} rows, not one; {what}")
        try:
            left = Decimal(str(mine[0].get("position"))) - e["shares"]
        except InvalidOperation:
            raise ResidueError(f"stock distribution {s}: IBKR's position is {mine[0].get('position')!r}, not a "
                               f"number; {what}") from None
        if not left.is_finite() or left != left.to_integral_value():
            raise ResidueError(f"stock distribution {s}: IBKR holds {mine[0].get('position')}, which leaves {left}, "
                               f"not whole shares; {what}")
        mine[0]["position"] = float(left)
        held[s] = str(e["shares"])
    return rows, held


def off_the_ledger(rows: list, totals: dict | None) -> dict:
    """{name: (one line, the difference as a Decimal or None)} for EVERY name whose figure at IBKR, less what this
    file records, is not the ledger's count (`totals`; None when there is no ledger to compare with, and then
    only the fractions). For a person, after a read was refused: the refusal names the first one it met, and a
    person who records that one and releases it would meet the next only then, with the day's send gone (review
    of 2026-12-24). It decides nothing, so a figure that is no number is listed as it came."""
    from quantt.broker.ibkr import from_ib_symbol
    take = {s: e["shares"] for s, e in load_stock_distributions().items()}
    take.update({s: Decimal(e["shares"]) for s, e in load().items()})
    got: dict = {}
    for r in rows:
        s = from_ib_symbol(r.get("local_symbol") or r.get("symbol") or "")
        got.setdefault(s, []).append(r.get("position"))
    out = {}
    for s in sorted(set(got) | set(totals or {}) | set(take)):
        shown, count, less = got.get(s, [0]), (totals or {}).get(s, 0), take.get(s, Decimal(0))
        try:
            q = sum((Decimal(str(x)) for x in shown), Decimal(0)) - less
            fine = q.is_finite() and (q == count if totals is not None else q == q.to_integral_value())
        except InvalidOperation:
            q, fine = None, False
        if fine and len(shown) == 1:
            continue
        gap = None if q is None or not q.is_finite() or totals is None else q - count
        out[s] = (f"{s}: IBKR {' and '.join(str(x) for x in shown)}" + (f", recorded {less:+}" if less else "")
                  + ("" if totals is None else f", the ledger {count:+d}")
                  + ("" if gap is None else f", difference {gap:+}"), gap)
    return out


def positions_apart(rows: list, extras: dict | None = None) -> tuple:
    """(positions, conflicts, {symbol: extra shares as a string}) from `IBKRClient.raw_positions`
    rows: `quantt.broker.ibkr.position_rows` over `less_extras` (module docstring). Every fraction
    no entry records still raises UnexpectedReply, naming the name."""
    from quantt.broker.ibkr import position_rows
    rows, held = less_extras(rows, extras)
    pos, conflicts = position_rows(rows)
    return pos, conflicts, held
