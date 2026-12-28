"""Record a distribution that was prepared before it arrived (docs/RUNBOOK.md 9.10: STK, RVT and RMT).

    python3 -m ops.record_prepared_distribution --symbol XYZ --read <file> --held 100 --ruling "<who, when, what>"

WHY (2026-12-24). An unrecorded fraction stops every book, and the record has to reach the twin in a release before
that day's send. So everything known beforehand is in `ops/twin/prepared_distributions.json`, and on the day the
command reads what only IBKR and the ledger can tell. `ops/record_stock_distribution.py` makes the checks, and writes
the entry in `ops/twin/residues.json`. One name a run: a name that has not arrived is simply not run, today or in a
later release.

IT READS THE FIGURES, NOBODY TYPES THEM (`figures`; operations review, 2026-12-24). `--read` is a file with two outputs
pasted whole, the probe's and that of the script in 9.10, which prints each evening's orders, executions and IBKR's
count. Typed, a last order given as 0 passed the check below, and so did a name that had never arrived. The file has
our counts, so it lives outside this repository. `--held` is still typed. It must be the count of one of two days, at the
close before the ex-date or on the record date (`paid_on`), because another evening's count could hide a share or two;
which of the two it was is printed.

THEY MUST BE TODAY'S, AND WHOLE. Neither the probe nor its log prints a date, so 9.10 prints one line above each
output, and a paste without it, or of another day, is refused (`of_today`): yesterday's had been accepted. A line of
the probe that was cut in the paste is refused as well: -133 was read out of a line that said -133.8445 (`shown`). So
is a probe that did not reach IBKR: whole shares in quarantine have no line of their own, and passed with it.

THE PUBLISHED PRICE, AND THEN TO THE SHARE (Project setup, 2026-12-24). Against the close of the pricing day the size
is checked within 10%, which lets a small order filled twice through. So two cases need the price the fund itself
published (`--price`) and where it is published (`--source`), or nothing is recorded: a name whose notice gives no
price (STK; its `price` in the prepared file is the range of two closes), and a name in which the orders that could
have filled again unseen (`late`, below) are more than a tenth of the payment. With that price nothing is allowed for:
IBKR's difference must be held x amount / price to the share (`to_the_share`). The price and its source are printed
for the private record and are in no file.

THE ONE EXCEPTION, for STK while its price cannot be read (Project setup, 2026-12-24; `without_a_price`). `--unpublished`
says where the price was looked for, so that a forgotten `--price` is not taken for it, and then all three must hold:
(a) IBKR held the ledger's count on an evening's read after the last order in the name, so that no fill of ours can be in the
difference; (b) the difference is what a price between the two closes makes, with nothing allowed for beyond them;
(c) two probes of the day, 30 minutes apart or more, show the same count. Each is printed with its evidence.

THE LAST ORDER. A difference of whole shares can also be the twin's last order in the name filled again, all or part
(order-path rule 2), and the size does not tell: an order of the right size passes as a payment.
So whole shares the same way as that order are refused when the order was at least as large, and any name
whose saved rows show more executed than was sent. And the difference must be what IBKR's count moved by with no
trade behind it: when the shares come on an evening on which the twin traded the name, the verify can hold those
executions back, and the difference from the ledger is then the payment and the order together. In 9.10 a refusal
ends the attempt: nothing is recorded, and the session is missed.

A SECOND FILL THAT IBKR REPORTS ONLY AFTER THE EVENING'S READ is in no saved row, and the independent check reads the
same rows. It can be of the orders in the name since the last count without the shares (`late`). The published price
excludes it, because an order is whole shares and one share off is refused. Without that price it is not excluded:
the command prints how large it can be, and the private entry has to state it as assumed (operations review and
Project setup, 2026-12-24).

ONE PAYMENT, AND ONLY WHILE ITS RULING HOLDS. The ruling on these names (desk/DECISIONS.md, 2026-12-24) covers one
payment each, until `ruling_until`. After that day in New York the command refuses. It also writes `recorded` beside
the terms it used, so a second payment is refused even once the first entry is gone from `residues.json`. What else
the ruling asks for on the day is in RUNBOOK 9.10, and this command cannot check it.

NO COUNT THAT WE HOLD IS WRITTEN (this repository is public; the recorder's `COUNTS`). They are printed, and a person
copies that line into the private record (`KEEP`)."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from ops import record_stock_distribution as rsd
from quantt.twin import residues

PREPARED_FILE = residues.RESIDUES_FILE.with_name("prepared_distributions.json")
TERMS = ("amount", "price", "record_date", "ex_date", "since", "slug", "corporate_action", "ruling_until")
DONE = "recorded"
TAKEN = re.compile(r"(PROBE|SCRIPT) OF (\d{4}-\d\d-\d\d) (\d\d:\d\d) New York")     # the line that 9.10 prints above each output


def closes(terms: dict) -> list:
    """The close of the pricing day, or the lowest and the highest that can be it when the notice gives no such day."""
    return [Decimal(x) for x in terms["price"].split(" to ")]


def load(path: Path | None = None) -> dict:
    """{symbol: terms}. Raises RecordRefused naming the entry that lacks one, or that carries a figure."""
    doc = json.loads(Path(path or PREPARED_FILE).read_text())
    out = {s: e for s, e in doc.items() if s != "_note"}
    for s, e in out.items():
        if not isinstance(e, dict) or set(e) - {DONE} != set(TERMS) or not all(isinstance(v, str) for v in e.values()):
            raise rsd.RecordRefused(f"prepared entry {s} must have exactly {', '.join(TERMS)}, each a string")
        if not re.fullmatch(r"\d+\.\d\d( to \d+\.\d\d)?", e["price"]) or not 0 < closes(e)[0] <= closes(e)[-1]:
            raise rsd.RecordRefused(f"prepared entry {s}: price {e['price']!r} is neither a close nor two, the lower first")
    return out


def of_today(text: str, today: dt.date) -> None:
    """Both outputs are there, each under its line from 9.10, all of them are of `today` in New York, and the probe reached
    IBKR; RecordRefused otherwise. Every run of the probe prints one line that begins as `head` does, so a second,
    undated run is seen."""
    if m := re.search(r"^PROBE gateway (?!logged in;).*$", text, re.M):
        raise rsd.RecordRefused(f"this probe did not read the account: {m[0][:90]!r}. Take it again (docs/RUNBOOK.md 9.10)")
    days: dict = {"PROBE": set(), "SCRIPT": set()}
    dated, head = False, re.compile(r"PROBE (?:gateway |FAIL: \w+: )")
    for line in text.splitlines():
        if m := TAKEN.fullmatch(line.strip()):
            days[m[1]].add(m[2])
            dated = dated or m[1] == "PROBE"
        elif head.match(line):
            if not dated:
                raise rsd.RecordRefused("a probe's output stands without its line 'PROBE OF <day> <time> New York' above it: nothing "
                                        "else in it says which day it is from. Take it again (docs/RUNBOOK.md 9.10, step 1)")
            dated = False
    for what, got in days.items():
        if got != {today.isoformat()}:
            raise rsd.RecordRefused(f"the {what.lower()}'s output has to be of today, {today}, and its line '{what} OF ...' says "
                                    f"{', '.join(sorted(got)) or 'nothing'}: take it again (docs/RUNBOOK.md 9.10)")


def shown(text: str, symbol: str) -> list:
    """[(IBKR's figure, the ledger's or None)] of the probe's lines for the name, each line read whole or refused.

    A figure is taken only when the line goes on after it as the probe writes it, and the difference it prints must be
    theirs. One form ends at the figure: with no current ledger (`CANNOT COMPARE`) the probe lists the fractions
    alone, so there, and only there, a fraction may end the line."""
    n, out = r"[+-]?\d+(?:\.\d+)?", []
    for line in re.findall(rf"^PROBE (?:HELD BACK \w+|OFF THE LEDGER) {re.escape(symbol)}: (.*)$", text, re.M):
        if re.match(rf"IBKR {n}, recorded ", line):
            raise rsd.RecordRefused(f"{symbol} already has a record: a second difference is a correction of it (docs/RUNBOOK.md 9.10)")
        whole = re.match(rf"IBKR (?:shows )?({n}), the ledger ({n})(?: \([^)]*\))?, (?:difference|and nothing in \S+ records the) "
                         rf"({n})(?![\d.])", line)
        alone = re.match(rf"IBKR shows ({n}), a fraction, ", line)
        if not alone and "PROBE CANNOT COMPARE with the ledger" in text:
            alone = re.fullmatch(rf"IBKR ({n})(?:; .*)?", line)
        if whole and Decimal(whole[1]) - Decimal(whole[2]) == Decimal(whole[3]):
            out.append((whole[1], whole[2]))
        elif alone and Decimal(alone[1]) != Decimal(alone[1]).to_integral_value():
            out.append((alone[1], None))
        else:
            raise rsd.RecordRefused(f"the probe's line for {symbol} is cut or changed, and is not read: {line[:80]!r}")
    return out


def figures(text: str, symbol: str) -> tuple:
    """(IBKR's count, the ledger's, the last order in the name, {evening: order} for the orders a late second fill could
    be of, the day of the last count without the shares, the evenings as (day, sent, executed, held)) from the two
    outputs, or RecordRefused.

    The ledger's count is the script's, with what was executed on the evenings after the day it is booked to: an
    arrival can leave its own evening unbooked, and the probe then has no count to compare with. IBKR's count is the
    probe's. Without a line for the name there, it is the last evening's: whole shares that reached the verify are in
    quarantine, and the probe passes over the name."""
    refuse, n, said = rsd.RecordRefused, r"[+-]?\d+(?:\.\d+)?", shown(text, symbol)
    # the strict reader's own refusal names the figure too, for the first name it met
    seen = {m[0] for m in said} | set(re.findall(rf"^PROBE FAIL: .*\bposition {re.escape(symbol)} = ({n})(?![\d.])", text, re.M))
    blocks = re.findall(rf"^{re.escape(symbol)} ledger (-?\d+) booked to (\d{{4}}-\d\d-\d\d)\n((?:   \d{{4}}-.*(?:\n|$))*)", text, re.M)
    if len(set(blocks)) != 1 or len({Decimal(x) for x in seen}) > 1:
        raise refuse(f"the file must have the script's lines for {symbol} once, and one IBKR figure; it has {len(set(blocks))} "
                     f"and {sorted(seen)}")
    ledger, booked, last, held = int(blocks[0][0]), blocks[0][1], Decimal(0), None
    rows, base, orders = [], [], []                    # `base`: each evening's count plus the trades after it, since the last gap in the rows
    if any(m[1] and Decimal(m[1]) != ledger for m in said):
        raise refuse(f"the probe has another ledger count for {symbol} than the script's {ledger}: take both again")
    for line in blocks[0][2].splitlines():
        m = re.fullmatch(rf"   (\S+) sent ({n}) (?:NO ROWS SAVED|executed ({n}) in \d+ order\(s\), IBKR held ({n}))", line)
        if not m or (m[3] is None and m[1] > booked):
            raise refuse(f"{symbol}: this evening cannot be read: {line.strip()!r}")
        sent, held = Decimal(m[2]), m[4]
        last = sent or last
        rows.append((m[1], sent, m[3] and Decimal(m[3]), held and Decimal(held)))
        if m[3] is None:
            base, orders = [], []
            continue
        done = Decimal(m[3])
        if done * sent < 0 or abs(done) > abs(sent):
            raise refuse(f"{symbol}: {m[1]} has {done} executed and {sent} sent, so an order may have filled twice")
        ledger += int(done) if m[1] > booked else 0
        base, orders = [b + done for b in base] + [Decimal(held)], orders + [(m[1], sent)]
    if not seen and "PROBE gateway logged in;" not in text:
        raise refuse(f"the probe has no line for {symbol} and none that says it was logged in, so nothing here is IBKR's count of today")
    ibkr = next(iter(seen)) if seen else held
    if ibkr is None or Decimal(ibkr) == ledger:
        raise refuse(f"nothing arrived in {symbol}: neither the probe nor the last evening shows a count other than the "
                     f"ledger's {ledger}")
    if ledger not in base:                             # one evening's count, and the trades after it, must give the ledger's
        moved = " or ".join(sorted({str(Decimal(ibkr) - b) for b in base})) or "an amount nobody can read"
        raise refuse(f"IBKR's count of {symbol} moved by {moved} with no trade behind it, and the difference from the ledger is "
                     f"{Decimal(ibkr) - ledger}: the ledger may lack an execution that the verify held back (docs/RUNBOOK.md 9.7)")
    late = max(i for i, b in enumerate(base) if b == ledger)              # the last count without the shares: a later fill is in no line
    return ibkr, ledger, last, {day: q for day, q in orders[late:] if q}, orders[late][0], rows


def paid_on(rows: list, terms: dict) -> dict:
    """{which day: the count} for the two days a payment can go by: the close before the ex-date, and the close of the
    record date. They differ only where due bills move the ex-date (STK). An evening whose rows were not saved and
    that had an order gives none."""
    before = after = None
    for day, sent, done, held in rows:
        if day < terms["ex_date"]:
            before = held if done is not None else None if sent else before
    for day, sent, done, held in rows:
        if day > terms["record_date"] and (sent or done is not None):
            after = None if done is None else held - done
            break
    days = {f"at the close before the ex-date, {terms['ex_date']}": before, f"on the record date, {terms['record_date']}": after}
    return {day: q for day, q in days.items() if q is not None}


def to_the_share(extra: Decimal, held: Decimal, amount: Decimal, price: Decimal) -> Decimal:
    """The payment the published price makes, held x amount / price, or RecordRefused when IBKR's is another.

    A FRACTION. The notice does not say what becomes of one, so either treatment is the payment: IBKR shows the
    fraction (TY's was) and is less than half a share from the exact count, or IBKR shows whole shares, the exact
    count without its fraction, which was then paid in cash. Orders are whole shares, so one share filled twice is a
    whole share off and is refused in both; that is also why whole shares rounded UP are. The price is published to
    the cent, and half a cent either way decides which whole number the exact count is above."""
    if price <= 0 or price.as_tuple().exponent > -2:
        raise rsd.RecordRefused(f"--price {price}: give the price as published, with its cents")
    dollars, half, n = abs(held) * amount, Decimal(1).scaleb(price.as_tuple().exponent) / 2, abs(extra)
    exact = dollars / price
    whole = n == n.to_integral_value()
    if not (dollars / (price + half) - 1 < n <= dollars / (price - half) if whole else abs(n - exact) < Decimal("0.5")):
        raise rsd.RecordRefused(f"{abs(held)} held x ${amount} / ${price} is {exact:.4f} shares, and IBKR's difference is {n}: with the "
                                "published price it has to agree to the share. Record nothing until it is explained "
                                "(docs/RUNBOOK.md 9.10)")
    return exact


def two_reads(text: str, symbol: str) -> list:
    """The times of the probes that show the name, each read whole and at one count by `figures`."""
    at, times = None, set()
    for line in text.splitlines():
        if m := TAKEN.fullmatch(line.strip()):
            at = m[3] if m[1] == "PROBE" else None
        elif at and re.match(rf"PROBE (?:HELD BACK \w+|OFF THE LEDGER) {re.escape(symbol)}: ", line):
            times.add(at)
    return sorted(times)


def without_a_price(text: str, symbol: str, extra: Decimal, held: Decimal, terms: dict, late: dict, clean: str, rows: list) -> tuple:
    """(the issue price that the difference makes, the three conditions with their evidence), or RecordRefused naming the
    one that does not hold. IBKR shows four decimals, and whole shares may have lost a fraction, as in `to_the_share`."""
    refuse = lambda c, why: rsd.RecordRefused(f"{symbol} without a published price, condition ({c}): {why}. Record nothing until the fund "
                                              "has published its price (docs/RUNBOOK.md 9.10)")
    if late:
        raise refuse("a", f"no evening's read after the last order in it ({', '.join(f'{q} on {day}' for day, q in late.items())}) shows IBKR at the ledger's count")
    (low, high), dollars, n = closes(terms), abs(held) * Decimal(terms["amount"]), abs(extra)
    least, most = dollars / high, dollars / low
    if not least - (n == n.to_integral_value()) - Decimal("0.0001") < n <= most + Decimal("0.0001"):
        raise refuse("b", f"{abs(held)} held x ${terms['amount']} is {least:.4f} to {most:.4f} shares at the closes ${high} and ${low}, and IBKR's difference is {n}")
    times = two_reads(text, symbol)
    minutes = [int(x[:2]) * 60 + int(x[3:]) for x in times]
    if not times or minutes[-1] - minutes[0] < 30:
        raise refuse("c", f"it needs two probes of today that show the name, 30 minutes apart or more, and has {' and '.join(times) or 'none'}")
    ordered = [(day, sent) for day, sent, _, _ in rows if sent]
    return str(min(max(dollars / n, low), high)), (
        f"(a) on {clean} IBKR held the ledger's count, and the last order in it was {'%s, on %s' % ordered[-1][::-1] if ordered else 'before these lines'}; "
        f"(b) {n} shares is within {least:.4f} to {most:.4f}{', less a fraction,' if n == n.to_integral_value() else ''} at the closes ${high} and ${low}; (c) the same count at {' and '.join(times)}")


def mark(symbol: str, since: str, path: Path | None = None) -> None:
    """The name has had its one payment."""
    p = Path(path or PREPARED_FILE)
    doc = json.loads(p.read_text())
    doc[symbol][DONE] = since
    p.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def main(argv: list | None = None, path: Path | None = None, prepared: Path | None = None,
         today: dt.date | None = None) -> int:
    ap = argparse.ArgumentParser(description="Record a prepared distribution, once IBKR shows it (docs/RUNBOOK.md 9.10).")
    for f, h in (("symbol", "a name in ops/twin/prepared_distributions.json"),
                 ("read", "a file outside this repository with the probe's output and the script's (docs/RUNBOOK.md 9.10)"),
                 ("held", "the shares the payment was figured on: the count at the close before the ex-date, or on the record date; negative on a short"),
                 ("ruling", "who ruled that it be recorded, and when")):
        ap.add_argument(f"--{f}", required=True, help=h)
    ap.add_argument("--since", help="the first session whose saved read shows it, if not the one prepared")
    ap.add_argument("--price", help="the issue price that the fund published, read from the fund or its filing, with its cents")
    ap.add_argument("--source", help="where that price is published: the page or the filing, and its date")
    ap.add_argument("--unpublished", help="for STK while the fund's price cannot be read: where it was looked for, and when")
    a = ap.parse_args(argv)
    try:
        ready = load(prepared)
        if a.symbol not in ready:
            raise rsd.RecordRefused(f"nothing is prepared for {a.symbol}, only for {', '.join(sorted(ready))}; "
                                    "ops.record_stock_distribution records any other name")
        t, today = ready[a.symbol], today or dt.datetime.now(ZoneInfo("America/New_York")).date()
        if DONE in t:
            raise rsd.RecordRefused(f"{a.symbol}'s one payment was recorded, first shown {t[DONE]}: another needs its own ruling")
        if today > dt.date.fromisoformat(t["ruling_until"]):
            raise rsd.RecordRefused(f"the ruling on {a.symbol} held until {t['ruling_until']}, and today is {today}")
        text = Path(a.read).read_text()
        of_today(text, today)
        ibkr, ledger, last, late, clean, rows = figures(text, a.symbol)
        extra = Decimal(ibkr) - ledger
        extra = extra.to_integral_value() if extra == extra.to_integral_value() else extra
        held, days = rsd._figure("--held", a.held), paid_on(rows, t)
        if held not in days.values():
            raise rsd.RecordRefused(f"--held {a.held} is not the count that the payment goes by. IBKR held "
                                    f"{', or '.join(f'{q} {day}' for day, q in days.items()) or 'nothing we can read on those days'}")
        if extra == extra.to_integral_value() and extra * last > 0 and abs(last) >= abs(extra):
            raise rsd.RecordRefused(f"the difference is whole shares, {extra}, and the twin's last order in {a.symbol} was "
                                    f"{last}: it may have filled twice, all or part. Read IBKR's own executions first "
                                    "(docs/RUNBOOK.md 9.10)")
        size, given = sum(map(abs, late.values())), bool((a.price or "").strip())
        if given != bool((a.source or "").strip()):
            raise rsd.RecordRefused("--price and --source go together: the price that the fund published, and where")
        # a tenth of what is left when that fill is in the figure, the smallest payment it can be
        ends, looked = closes(t), (a.unpublished or "").strip()
        if looked and (given or len(ends) == 1):
            raise rsd.RecordRefused("--unpublished is for a name whose notice gives no price, and stands in place of --price and --source")
        why = "" if looked else "its notice gives no price" if len(ends) == 2 else \
            f"{size} shares of orders in it could have filled again unseen, more than a tenth of the payment" if size * 10 > abs(extra) - size else ""
        if why and not given:
            raise rsd.RecordRefused(f"{a.symbol} is recorded only at the price that the fund published, with --price and --source, "
                                    f"because {why}. Without that price record nothing (docs/RUNBOOK.md 9.10)")
        if given:
            exact = to_the_share(extra, held, Decimal(t["amount"]), rsd._figure("--price", a.price))
        price, shown_by = without_a_price(text, a.symbol, extra, held, t, late, clean, rows) if looked else (a.price if given else t["price"], "")
        new = rsd.entry(a.symbol, ibkr, str(ledger), str(extra), a.held, t["amount"], price,
                        a.since or t["since"], t["slug"], t["corporate_action"], a.ruling)
        rsd.record(a.symbol, new, path)
        mark(a.symbol, new["since"], prepared)
    except (rsd.RecordRefused, residues.ResidueError, OSError) as e:
        print(f"REFUSED {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    checked = f"{exact:.4f} at the published ${a.price}, {a.source.strip()}" if given else \
        "NO PUBLISHED PRICE, see below" if looked else f"checked within 10% of ${t['price']}, the close"
    print(f"RECORDED {a.symbol}: extra {new['shares']} (IBKR {ibkr}, ledger {ledger}, last order {last}; {a.held} held x "
          f"${t['amount']}: {checked}), first shown {new['since']}. It reaches the twin in a release on its own clone.")
    print("IT WENT BY the count " + " and ".join(f"{day} ({q})" for day, q in days.items() if q == held)
          + "".join(f", and not by the count {day} ({q})" for day, q in days.items() if q != held) + ".")
    if looked:
        print(f"NO PUBLISHED PRICE, looked for: {looked}. {shown_by}. If the fund publishes its price later, compare this record with it once.")
    if not late:
        print(f"NOTHING ASSUMED about a late second fill: the last count without the shares is of an evening with no order in {a.symbol}.")
    elif given:
        print("NOTHING ASSUMED about a late second fill: with the published price, one share more or less would have been refused.")
    else:
        print(f"ASSUMED, NOT EXCLUDED: that no order in {a.symbol} filled a second time after the evening's read. Up to "
              f"{size} shares of this figure could be such a fill: the order of "
              f"{', of '.join(f'{day} ({q})' for day, q in late.items())}. The private entry has to state this size.")
    print(rsd.KEEP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
