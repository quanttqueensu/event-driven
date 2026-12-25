"""Record, in `ops/twin/residues.json`, a distribution IBKR paid in shares (docs/RUNBOOK.md 9.7).

    python3 -m ops.record_stock_distribution --symbol XYZ --ibkr 50.1010 --ledger 40 --shares 10.1010 \\
        --held 100 --amount 1.20 --price 12.00 --since 2026-12-23 --slug events/cef_exdate_after \\
        --action "<the fund's notice, amount, dates, source>" --ruling "<who, when, what>"

WHY A TOOL. The entry is the EXTRA, and the figure in front of the person is the whole position. Typed
by hand, 7.3443 in place of 1.3443 passes the probe (nothing is left at a fraction) and every send then
refuses for every book at the ledger check, because the twin takes 7.3443 off and finds no TY where the
ledger has 6 (review of 2026-12-24). So the three figures are asked for separately and must agree:
IBKR's figure less the extra is the ledger's count, to the last decimal.

IS IT THE DISTRIBUTION? A notice seldom gives the price the shares were issued at, so the extra cannot be
worked out from it to the last decimal, and IBKR's own figure is what is recorded. What the notice does give
is a check: the shares held at the close before the ex-date (`--held`) x the amount (`--amount`) / the extra is
the price the shares were issued at, and that must be within PRICE_TOLERANCE (10%) of `--price`, the pricing
day's close, or the issue price itself once the fund has published it. A fund that pays whole shares and cash
for the fraction may have rounded up to one share away, which is allowed for. Further off than that, the extra is
something else as well (a second fill, another payment), and nothing is recorded until it is explained.

NO COUNT WE HOLD IS WRITTEN (`COUNTS`). This repository is public and the file is in it. The ledger's count stays out,
and so do the two figures that give a count exactly: IBKR's less the extra is the ledger's, and the extra x the
issue price / the amount is what was held at the ex-date. `shares` has to stay, because the twin takes it off,
and with the notice's amount and a close it still tells about how much was held at the ex-date. The twin reads
none of the others (`quantt/twin/residues.py` `REQUIRED`). They are the evidence for the entry all the same, so
they are printed, and the last line of the output (`KEEP`) says where a person copies them. This command writes
to no private path itself.

It writes the file of this tree and nothing else: no network, no broker, no state. The change reaches the
twin as any change does, in a release on the twin's clone. IBKR must show the extra first: an entry for a
name IBKR does not list yet refuses every book (`quantt/twin/residues.py` `positions_apart`). It replaces no
entry: a second extra in a name is a person's edit, with the first one's history in view."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from quantt.twin import residues


# Most notices price the shares at 95% to 100% of the market price. 10% leaves room for a price set over some
# days, and on a payment of under nine shares it still refuses one whole share too many.
PRICE_TOLERANCE = Decimal("0.10")
COUNTS = ("ibkr", "ledger", "issue_price")       # in the entry for the person who records it, never in the file
KEEP = ("COPY the RECORDED line above into the private record (desk/DECISIONS.md, the entry for this ruling): its "
        "figures are in no file, and are lost when this window closes.")


class RecordRefused(RuntimeError):
    """The figures do not agree, or the entry cannot be written."""


def _figure(name: str, text: str) -> Decimal:
    try:
        q = Decimal(text)
    except InvalidOperation:
        q = None
    if q is None or not q.is_finite():
        raise RecordRefused(f"{name} {text!r} is not a number")
    return q


def issue_price(extra: Decimal, held: Decimal, amount: Decimal, price: Decimal) -> str:
    """The issue price the extra implies, in words; RecordRefused when it is not the notice's payment."""
    if held != held.to_integral_value() or held == 0:
        raise RecordRefused(f"--held {held} is not a whole number of shares held at the close before the ex-date")
    if amount <= 0 or price <= 0:
        raise RecordRefused(f"--amount {amount} and --price {price} must both be above zero")
    if (extra > 0) != (held > 0):
        raise RecordRefused(f"--shares {extra} is on the other side from the {held} held at the ex-date: a payment in "
                            "shares adds to a holding")
    dollars, n = abs(held) * amount, abs(extra)
    top = dollars / n
    low = dollars / (n + 1) if n == n.to_integral_value() else top       # up to a share more, paid in cash
    if top < price * (1 - PRICE_TOLERANCE) or low > price * (1 + PRICE_TOLERANCE):
        raise RecordRefused(
            f"{abs(held)} held x ${amount} / {n} is an issue price of ${top:.2f}, {top / price - 1:+.1%} from --price "
            f"{price}, and at most {PRICE_TOLERANCE:.0%} either way is taken as the notice's payment (about "
            f"{dollars / price:.4f} shares at that price). Record nothing until it is explained; if the fund has published "
            "its issue price, give that as --price")
    return f"{top:.4f}"


def entry(symbol: str, ibkr: str, ledger: str, shares: str, held_then: str, amount: str, price: str, since: str,
          slug: str, action: str, ruling: str) -> dict:
    """The entry with the figures it was checked on (`COUNTS`), or RecordRefused naming what does not agree."""
    q, held, extra = _figure("--ibkr", ibkr), _figure("--ledger", ledger), _figure("--shares", shares)
    if held != held.to_integral_value():
        raise RecordRefused(f"--ledger {ledger} is not a whole number, and the ledger holds whole shares")
    if extra == 0:
        raise RecordRefused("--shares is 0: there is nothing to record")
    if extra == q and held:
        raise RecordRefused(f"--shares {shares} is the whole of IBKR's position. Record only the extra: IBKR's {ibkr} "
                            f"less the ledger's {ledger} is {q - held}")
    if q - extra != held:
        raise RecordRefused(f"IBKR's {ibkr} less --shares {shares} is {q - extra}, and the ledger has {ledger}: --shares is "
                            f"IBKR's figure less the ledger's, {q - held}")
    issued = issue_price(extra, _figure("--held", held_then), _figure("--amount", amount), _figure("--price", price))
    for name, text in (("--symbol", symbol), ("--slug", slug), ("--action", action), ("--ruling", ruling)):
        if not text.strip():
            raise RecordRefused(f"{name} is empty")
    try:
        dt.date.fromisoformat(since)
    except ValueError:
        raise RecordRefused(f"--since {since!r} is not a date (YYYY-MM-DD)") from None
    return {"shares": str(extra), "since": since, "slug": slug, "corporate_action": action, "ruling": ruling,
            "ibkr": str(q), "ledger": int(held), "issue_price": issued}


def record(symbol: str, new: dict, path: Path | None = None) -> None:
    """Add the entry, without its `COUNTS`, to the file and read it back by the twin's own loader; the file is
    unchanged when either refuses."""
    p = Path(path or residues.RESIDUES_FILE)
    have = residues.load_stock_distributions(p)
    if symbol in have or symbol in residues.load(p):
        raise RecordRefused(f"{p.name} already has an entry for {symbol}; a person edits it, or deletes it once IBKR "
                            "no longer holds the shares")
    doc = json.loads(p.read_text())
    doc.setdefault(residues.STOCK_KEY, {})[symbol] = {k: v for k, v in new.items() if k not in COUNTS}
    tmp = p.with_name(p.name + ".new")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    try:
        residues.load_stock_distributions(tmp)
    except residues.ResidueError:
        tmp.unlink()
        raise
    os.replace(tmp, p)


def main(argv: list | None = None, path: Path | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m ops.record_stock_distribution", description=__doc__.split("\n")[0])
    for f, h in (("symbol", "the ticker, as the probe prints it"), ("ibkr", "IBKR's figure, from the probe's line"),
                 ("ledger", "the ledger's count, from the same line"),
                 ("shares", "the extra: IBKR's figure less the ledger's; negative on a short"),
                 ("held", "the shares held at the close before the ex-date, not the count now; negative on a short"),
                 ("amount", "the distribution, dollars a share, from the notice"),
                 ("price", "the pricing day's close, or the issue price once the fund has published it"),
                 ("since", "the first session IBKR showed it"), ("slug", "the sleeve(s) that held it at the ex-date"),
                 ("action", "the notice: amount, ex-date, pay date, terms, source"), ("ruling", "who ruled it, and when")):
        ap.add_argument(f"--{f}", required=True, help=h)
    a = ap.parse_args(argv)
    try:
        new = entry(a.symbol, a.ibkr, a.ledger, a.shares, a.held, a.amount, a.price, a.since, a.slug, a.action, a.ruling)
        record(a.symbol, new, path)
    except (RecordRefused, residues.ResidueError) as e:
        print(f"REFUSED {a.symbol}: {e}", file=sys.stderr)
        return 2
    print(f"RECORDED {a.symbol}: extra {new['shares']} (IBKR {new['ibkr']}, ledger {new['ledger']}, issued at about "
          f"${new['issue_price']}: {a.held} held at the ex-date x ${a.amount}, checked against ${a.price}) in "
          f"{Path(path or residues.RESIDUES_FILE)}. It reaches the twin in a release on its own clone.")
    print(KEEP)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
