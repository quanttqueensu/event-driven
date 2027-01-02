"""The twin's order phase and its read-only tools: send (and its dry form), epoch, probe, approve, cancel-open.

PAPER ONLY. The only caller of `IBKRClient.place_moc` in the repository is `_transmit` below, and
it is reached only after every gate here has passed. Nothing here re-implements the Alpaca books'
gates; it imports their pure pieces (`quantt.session.gate.gate_dry_run`, `gate_arming`,
`buying_power_needed`, the corporate-action check, the records writer) and adds what IBKR needs.

THE SEND, IN ORDER (contract §4.1-4.4)
  1. clock    Alpaca's clock and calendar (read-only), checked against the repo's NYSE calendar, as
              the books do; F is today. Outside the slot: IDLE (before it, or after the close) or
              REFUSED (from close - 15 min). `config.py` has the times; a 13:00 close moves them.
  2. done     DONE (a send finished) or, while DRY_RUN is not "0", DRY_DONE: IDLE. STARTED without
              DONE is a send that began and did not finish: REFUSED by rule 2, never resumed.
  3. plans    each book's saved plan for F (`books.py`); a book that did not decide, or whose own
              halt is set, HOLDS. The corporate-action gate runs for each book in its own mode on
              the twin's own holdings (`_ca_gate`); under `halt` a blocking event holds that book.
  4. IBKR     connect (read-only unless the send could transmit), prove the account, read
              positions, buying power, all-client open orders and today's executions. A Gateway
              that cannot be reached or is logged out is REFUSED [gateway]: a missed session that
              counts against the twin (contract §2 line 1).
  5. ledger   the twin's ledger must sum to IBKR's positions on every symbol (`ledger.py`), and
              every earlier session that STARTED must have been booked by verify.
  6. orders   combined target - IBKR position, one MOC order a symbol (`combine.py`).
  7. gates    DRY_RUN exactly "0"; not staging; armed (`<state>/AUTO_ARMED`, or `<F>/APPROVED` /
              `--approve` naming this plan_sha); no global or twin halt; rule 2 (`guard.py`);
              buying power (the openings within `bp_fit_fraction` of IBKR's buying power).
  8. record   STARTED, exclusively, BEFORE the first order, holding the whole plan; then plan.json.
  9. transmit one `place_moc` per order, an `intent` line fsynced before each and the result
              after; the batch stops at close - 12 min and at the first unacknowledged order, and
              never resends. A rejection skips that symbol and the rest go (team lead 2026-09-28).

`send --dry [--session D]` runs steps 3-7 for session D's saved plans against IBKR's positions NOW,
on a read-only connection, prints the orders and every gate's result, and transmits nothing
whatever DRY_RUN says (team lead 2026-11-25: the weekend check). It writes only runs/.

STAGING (team lead 2026-11-25: "staged on the VM from a local copy, and only then pushed once").
`QUANTT_TWIN_STAGING` set, to anything, is a refusal that no setting can lift: a staging install
runs a copy of an unreleased tree and must never transmit. Its units also force DRY_RUN=1.

EXIT CODES are the books' (`quantt.session.run.EXIT_NAMES`): 0 SENT, 3 NOTHING_TO_SEND, 5 IDLE,
10 DRY (only dry_run / arming / staging refused), 11 REFUSED, 20 FAIL.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Callable

from quantt.session import gate as gt
from quantt.session import records as rec
from quantt.session.run import (EXIT_DRY, EXIT_FAIL, EXIT_IDLE, EXIT_NAMES, EXIT_NOTHING, EXIT_REFUSED,
                                EXIT_SENT, asof_for)
from quantt.sleeves import ledger
from quantt.twin import announced, books, combine, config, guard, hold_one, quarantine, residues, status
from quantt.twin.books import LEGACY, TwinRefused

# The send's exit: a run refused only by these is DRY (10), any other refusal REFUSED (11). Unchanged.
DELIBERATE = frozenset({"dry_run", "arming", "staging"})
# Verify's "not sent by choice" (team lead via the coordinator, 2026-11-26): a refusal that is the HUMAN'S
# choice, not the twin's failure: DRY_RUN not "0", not armed, a staging install, and a halt (the twin's
# own HALT or a halt in either clone). Only these make a day a PASS; every other refusal is a FAIL that
# counts against the twin (compare's only_alpaca_against). A book's own disarm or halt never refuses the
# send: it holds that book (books.book_not_armed), so it is not a gate here.
BY_CHOICE = DELIBERATE | {"halt"}
EPOCH_FILE = "EPOCH.json"
CALENDAR_LOOKBACK_DAYS = 14


@dataclasses.dataclass
class Deps:
    """Everything a phase touches outside itself; tests pass fakes."""
    env: dict
    state: Path
    market: object                                  # market.MarketData
    ibkr: Callable[[str], object]                   # mode -> an unconnected IBKRClient
    utcnow: Callable[[], dt.datetime] = dataclasses.field(
        default=lambda: dt.datetime.now(dt.timezone.utc))
    out: object = dataclasses.field(default_factory=lambda: sys.stdout)
    cfg: config.TwinConfig = None
    memory: Callable[[], dict] = None
    own_clone: Path = config.REPO                    # the clone the twin runs from (its own halts)
    unit_env: Callable[[str], str] = None            # unit -> its loaded Environment (books' arming)
    firewall_status: Path = config.FIREWALL_STATUS   # root's record of the port filter (read only)
    sleep: Callable[[float], None] = time.sleep       # the pause between a send's attempts

    def __post_init__(self):
        if self.cfg is None:
            self.cfg = config.load()
        if self.memory is None:
            self.memory = host_memory
        if self.unit_env is None:
            self.unit_env = systemd_environment


def systemd_environment(unit: str) -> str:
    """`systemctl show <unit> -p Environment --value`: the LOADED environment, read-only (the
    loaded copy is what runs: quantt/deploy/install_vm.py). Raises when it cannot be read."""
    import subprocess
    r = subprocess.run(["systemctl", "show", unit, "-p", "Environment", "--value"],
                       capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        raise RuntimeError(f"systemctl show {unit} exited {r.returncode}")
    return r.stdout.strip()


def host_memory() -> dict:
    """The Gateway unit's MemoryPeak and the machine's MemAvailable, for status.json at every
    probe (review of the build, finding 7: the staging day measures them; no setting reads them).
    Each that cannot be read is UNMEASURED with why, never a number."""
    import subprocess
    out = {}
    try:
        r = subprocess.run(["systemctl", "show", "quantt-ibgw.service", "-p", "MemoryPeak", "--value"],
                           capture_output=True, text=True, timeout=10)
        v = r.stdout.strip()
        out["ibgw_memory_peak_bytes"] = int(v) if r.returncode == 0 and v.isdigit() else f"UNMEASURED ({v or r.returncode})"
    except (OSError, subprocess.TimeoutExpired) as e:
        out["ibgw_memory_peak_bytes"] = f"UNMEASURED ({type(e).__name__})"
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                out["mem_available_kb"] = int(line.split()[1])
        out.setdefault("mem_available_kb", "UNMEASURED (no MemAvailable line)")
    except OSError as e:
        out["mem_available_kb"] = f"UNMEASURED ({type(e).__name__})"
    return out


def twin_halts(deps, books_clone: Path) -> list:
    """ops/HALT.md (every book) and ops/HALT_twin.md, in the twin's own clone AND the books' clone
    (re-review N1): a halt a person wrote where the books run stops the twin too. And the person's stop file
    (config.PERSON_OFF), read here so that it wins at the send itself, whatever turned sending on. lstat, not
    exists: only "no such file" is a no, and a file that cannot be looked for raises, so nothing is sent."""
    try:
        config.PERSON_OFF.lstat()
        person = [f"a person says off: {config.PERSON_OFF} exists"]
    except FileNotFoundError:
        person = []
    return person + books.halts_in(deps.own_clone, "twin") + books.halts_in(books_clone, "twin")


def staging(env) -> bool:
    return bool(env.get(config.ENV_STAGING))


def _stamp(deps) -> str:
    return deps.utcnow().strftime("%Y%m%dT%H%M%SZ")


def setup(deps) -> Path:
    state = Path(deps.state)
    if not state.is_dir():
        raise rec.StateDirError(f"twin state directory {state} does not exist; create it deliberately")
    if state.name != config.STATE_DIR_NAME:
        raise rec.StateDirError(f"the twin's state directory must be named {config.STATE_DIR_NAME!r}; {state} "
                                "is not (a book's STARTED and plan.json would be read as the twin's)")
    return state


def session_for(market, day: dt.date) -> tuple:
    """(F's calendar row or None, the session before F). Alpaca's calendar and the repo's NYSE
    calendar must agree on whether F trades, or this refuses rather than pick one."""
    from ops.schedule.nyse_calendar import is_trading_day
    cal = market.calendar(day - dt.timedelta(days=CALENDAR_LOOKBACK_DAYS), day)
    rows = [r for r in cal if r["date"] == day]
    if len(rows) > 1:
        raise TwinRefused(f"Alpaca's calendar has {len(rows)} rows for {day}")
    if is_trading_day(day) != bool(rows):
        raise TwinRefused(f"calendars disagree on {day}: Alpaca rows={len(rows)}, nyse_calendar "
                          f"trading={is_trading_day(day)}; not choosing one")
    if not rows:
        return None, None
    try:
        want = config.expected_close(day)
    except LookupError as e:
        raise TwinRefused(str(e)) from None
    if rows[0]["close"] != want:
        raise TwinRefused(f"Alpaca's calendar closes {day} at {rows[0]['close']}; this repo expects {want} "
                          "(quantt/twin/config.expected_close); not choosing one")
    return rows[0], asof_for(day, cal)


def midnight_et(day: dt.date) -> dt.datetime:
    return dt.datetime.combine(day, dt.time(0, 0), tzinfo=gt.ET)


def events_min_usd(books_clone: Path) -> float:
    """The events book's own minimum net order (`min_order_usd`), from the events book file in the
    BOOKS' clone (the file the events book runs with), read by the events runner's own loader."""
    from quantt.sleeves import config as scfg
    return float(scfg.load(Path(books_clone) / "ops" / "sleeves" / "events_sleeves.json").min_order_usd)


def check_books_clone(clone: Path) -> dict:
    """Every book-file setting the send reads from the BOOKS' clone, read by the same readers
    (`events_min_usd`, `books.ca_mode`); raises as the send would.

    WHY (the ops tab, 2026-12-04): the twin and the books run from two clones at two releases, and
    the events runner's loader refuses a top-level key it does not know. A books release that adds
    one (the deal screen's `deal_screen`) while the twin's clone is older makes every twin send
    refuse, so no book trades at all. Both installers run this before they switch a clone
    (quantt/deploy/install_twin_vm.sh check_layout; quantt/deploy/install_vm.py
    `_refuse_if_twin_refuses_book_files`, which runs the same two readers from the installed twin's
    tree, so it works with twin releases older than this function).

    The twin's OWN settings (ops/twin/ibkr_twin.json, this tree's) are read with them (review of
    2026-12-24): a file its loader refuses fails every phase at its start, so the installer refuses it
    here, and the health board shows it as a line of its own. So is its file of announced distributions
    (quantt/twin/announced.py): one bad entry refuses every read once the switch is on."""
    clone = Path(clone)
    return {"twin_settings": dataclasses.asdict(config.load()), "announced_distributions": len(announced.load()),
            "events_min_order_usd": events_min_usd(clone),
            "ca_mode": {n: books.ca_mode(n, clone) for n in ("cef", "c4")}}


# ------------------------------------------------------------------ the ledger

def read_ledger(state: Path) -> tuple:
    """(ledger, epoch record). No EPOCH.json is a refusal: the twin starts only from a recorded
    epoch (`epoch`), which seeds the account's own positions under `legacy`."""
    ep = state / EPOCH_FILE
    if not ep.exists():
        raise TwinRefused(f"no {ep}: record the twin's epoch first (`python3 -m quantt.twin epoch`)")
    from quantt.sleeves.run import check_ledger
    p = state / "ledger.json"
    if not p.exists():
        raise TwinRefused(f"{ep} exists and {p} does not: the ledger was removed after the epoch")
    return check_ledger(json.loads(p.read_text()), str(p)), json.loads(ep.read_text())


def held_unaccounted(state: Path, F: dt.date, held_one: dict) -> list:
    """Why a name held apart refuses every book, one sentence each: the last session's orders in it could
    stand under its figure (`guard.unaccounted`). The send and the probe ask the same thing, so a probe
    cannot pass hours before a send that refuses."""
    if not held_one:
        return []
    return [f"{s} is held back at {held_one[s]['ibkr']} and {why}: a second or late fill cannot be told from a distribution"
            for s, why in guard.unaccounted(
                state, F, {s: h["ledger"] for s, h in held_one.items() if not h["quarantined"]},
                {s: h["announced_other"] for s, h in held_one.items() if "announced_other" in h},
                hold_one.whole_payments(held_one)).items()]


COMPARED = "probe_ledger"         # status.json: how the last probe's comparison ended, for the health board
NAMES_MAX = 20                    # names written there; the probe's own output has every one, with its figures
CANNOT_READ = (TwinRefused, ledger.LedgerError, quarantine.QuarantineError, residues.ResidueError, OSError, ValueError,
               KeyError, TypeError, AttributeError)


def not_current(state: Path, today: dt.date, led: dict, working: int, executions: int) -> tuple:
    """(why the ledger is not meant to equal IBKR's positions now, whether tonight's verify ends that);
    (None, False) when it is. The ledger is booked once a day, by the verify: from the moment a set goes until
    then, IBKR has fills the ledger does not, and every name traded would read as a difference."""
    left = unbooked(state, today + dt.timedelta(days=1))
    earlier = [d for d in left if d < today.isoformat()]
    if earlier:
        return f"the session(s) of {', '.join(earlier)} sent orders and the verify has not booked them", False
    if left:
        return f"today's orders went, and the verify has not booked {today} yet", True
    if working:
        return f"{working} order(s) are working at IBKR", False
    if executions and led["session"] != today.isoformat():
        return f"IBKR has {executions} execution(s) today, and the ledger is booked to {led['session']}", False
    return None, False


def compare_with_ledger(state: Path, today: dt.date, rows: list, pos: dict | None, apart: dict, working: int = 0,
                        executions: int = 0) -> dict:
    """Every position against the ledger, as the next send will compare them: {"lines": {name: one line},
    "recorded": those of them residues.json has an entry for, "why": why they could not be compared, or None,
    "tonight": `not_current`'s second answer}.

    WHY IN THE PROBE (2026-12-24). A name off by WHOLE shares passes the strict reader, so the 09:00 probe
    passed and the send refused every book at 15:30, with no time left to record it. THE VERDICT IS THE
    SEND'S OWN: the same residues, the same names left out (quarantined, or held apart in `apart`), the same
    `ledger.check_against_broker`. The lines only say which names and by how much.

    `pos` is None when the reader refused `rows`: then the lines are every name off the ledger, so a person
    has them all at once. With no current ledger only the names at a fraction are listed, which need none.

    IT READS AND REPORTS. The send does not read what it leaves behind, and keeps its own check."""
    from quantt.broker.ibkr import IBKRError
    out: dict = {"lines": {}, "recorded": [], "why": None, "tonight": False}
    q_held, totals, refused = {}, None, None
    try:
        q_held, led = quarantine.load(state), read_ledger(state)[0]
        out["why"], out["tonight"] = not_current(state, today, led, working, executions)
        if out["why"] is None:
            totals = ledger.totals(led)
            if pos is not None:
                Q = set(q_held) | set(apart)
                try:
                    rest, _ = residues.split(pos, residues.load())
                    ledger.check_against_broker(quarantine.without(led, Q), {s: q for s, q in rest.items() if s not in Q})
                    return out
                except (residues.ResidueError, ledger.LedgerError) as e:
                    refused = str(e)
    except CANNOT_READ as e:
        out["why"] = f"{type(e).__name__}: {e}"
    if pos is not None and refused is None:
        return out
    try:
        off = residues.off_the_ledger(rows, totals)
        for s, (line, gap) in off.items():
            # A quarantined name is off the send's comparison; at a fraction it still stops the strict reader.
            if s in apart or (s in q_held and (pos is not None or (gap is not None and gap == gap.to_integral_value()))):
                continue
            out["lines"][s] = line + (f"; in quarantine since {q_held[s]['since']}" if s in q_held else "")
        # A second entry is the mistake to prevent: the recorder refuses it, and typed by hand it hides the first.
        out["recorded"] = sorted(set(out["lines"]) & (set(residues.load()) | set(residues.load_stock_distributions())))
        for s in out["recorded"]:
            out["lines"][s] += (f"; {s} ALREADY HAS A RECORD in {residues.RESIDUES_FILE.name}: once this is explained, "
                                "correct that entry and add no new one")
        due = announced.due(state, today)()
        for s in out["lines"]:
            for p in due.get(s, []):
                other = off[s][1] is not None and not announced.matches(off[s][1], p)
                out["lines"][s] += f"; announced{', but not of this size' if other else ''}: {announced.in_words(p)}"
    except (*CANNOT_READ, IBKRError) as e:
        out["why"] = (f"{out['why']}; " if out["why"] else "") + f"the names cannot be listed ({type(e).__name__}: {e})"
    if refused and not out["lines"]:
        out["lines"]["the account"] = refused
    return out


def say_compared(deps, state: Path, got: dict, at: str) -> None:
    """The comparison in the probe's output, and its names for the morning health board (status.json: names and
    a reason, no figure)."""
    for line in got["lines"].values():
        print(f"PROBE OFF THE LEDGER {line}", file=deps.out)
    if got["why"]:
        print(f"PROBE CANNOT COMPARE with the ledger: {got['why']}", file=deps.out)
    names = sorted(got["lines"])
    status.update(state, COMPARED, {"names": names[:NAMES_MAX], "names_n": len(names), "recorded": got["recorded"][:NAMES_MAX],
                                    "why": got["why"] and got["why"][:300], "tonight": got["tonight"]}, at)


def unbooked(state: Path, before: dt.date) -> list:
    out = []
    for d in sorted(state.iterdir()):
        if d.is_dir() and guard._DAY.fullmatch(d.name) and d.name < before.isoformat() \
                and (d / "STARTED").exists():
            v = d / "verify.json"
            if not (v.exists() and json.loads(v.read_text()).get("ledger_applied")):
                out.append(d.name)
    return out


def slug_history(state: Path, slug: str) -> list:
    """The twin's own "closed orders" for one slug, in the shape the corporate-action gate reads
    (`corp_actions.held_since`: symbol, filled_qty, submitted_at): one per booking, fill or cross,
    stamped with that session's STARTED time. A crossed booking sets shares too, so it counts."""
    out = []
    for d in sorted(state.iterdir()):
        if not (d.is_dir() and guard._DAY.fullmatch(d.name)):
            continue
        v, st = d / "verify.json", d / "STARTED"
        if not (v.exists() and st.exists()):
            continue
        vd = json.loads(v.read_text())
        if not vd.get("ledger_applied"):
            continue
        at = json.loads(st.read_text())["written_utc"]
        for b in vd.get("bookings") or []:
            if b["slug"] == slug and b["shares"]:
                out.append({"client_order_id": f"twin-{d.name}-{b['symbol']}", "symbol": b["symbol"],
                            "filled_qty": str(abs(b["shares"])), "submitted_at": at})
    return out


def _ca_gate(deps, name: str, mode: str, held: dict, targets, asof: dt.date, F: dt.date,
             book_state: Path, state: Path) -> tuple:
    """The book's corporate-action gate, in ITS mode, on the TWIN's holdings of its slug
    (`quantt.session.corp_actions.check`, the books' own function). Any failure is UNMEASURED,
    never CLEAR; under `halt` that, or a blocking event, holds the book."""
    from quantt.session import corp_actions as cam
    from quantt.session.run import _read_ca_acks
    try:
        acks = _read_ca_acks(book_state / cam.ACKS_FILE, name)
        res = cam.check(deps.market.corporate_actions, slug_history(state, name), held, targets, asof, F,
                        mode, universe=sorted(set(held) | set(targets)), acks=acks)
    except Exception as e:  # noqa: BLE001 -- recorded as UNMEASURED, never swallowed
        res = cam.unmeasured_record(mode, asof, F, f"{type(e).__name__}: {e}")
    return res, (cam.refusal_text(res) if mode == cam.HALT else None)


def _prices(reads: dict) -> tuple:
    """({symbol: as-of close}, {symbol: {book: close}}). Where two plans price one symbol (the core
    from its yfinance panel, events from Alpaca's daily bar) the HIGHER is used, so the buying-power
    estimate errs high; both are recorded."""
    by = {}
    for name, r in reads.items():
        for s, p in r.closes.items():
            by.setdefault(s, {})[name] = p
    return {s: max(v.values()) for s, v in by.items()}, by


FX_STALE_SESSIONS = 3


def rate_used_text(summary: dict) -> str:
    """"USD rate used: ..." exactly as bp_check uses it: from `usd_per_base`, and "none" with the reason
    when that is None (follow-up of the release check, 2026-11-26: a rejected row's or a stale bar's number
    was printed as if it were used)."""
    fx = summary.get("fx") or {}
    if summary.get("base_currency") == "USD":
        return "USD rate used: 1 (the base is USD)"
    if summary.get("usd_per_base") is None:
        return f"USD rate used: none ({fx.get('why') or 'no rate'})"
    return (f"USD rate used: {1.0 / summary['usd_per_base']:.6g} {summary.get('base_currency')} per USD "
            f"({fx.get('source')}; bar date {fx.get('bar_date')}; direction {fx.get('direction_check')})")


def with_fx_bar(deps, client, summary: dict) -> dict:
    """The summary, with a USD rate from IBKR's own USD<base> MIDPOINT daily bar when IBKR sent no
    ExchangeRate row (an ExchangeRate row always takes precedence: quantt/broker/ibkr.py fx_from_rows).
    The VM's CAD paper account sends none (2026-11-26). The bar must be finite and positive and dated
    within the last FX_STALE_SESSIONS NYSE sessions up to today (New York; FX also trades on days the
    NYSE does not, so a newer bar is fine); otherwise the summary keeps no rate, with the reason, and
    whatever needs it refuses. USD = base / rate. Called by the send's read phase (dry included) and the
    probe only: a read inside the session already held."""
    from quantt.broker.ibkr import RequestTimedOut, UnexpectedReply
    fx = dict(summary.get("fx") or {})
    if summary.get("usd_per_base") is not None or summary["base_currency"] == "USD":
        return summary
    # What the ExchangeRate rows said, kept beside whatever the bar says (a ledger CONTRADICTS stays).
    fx["row_evidence"] = {"direction_check": fx.get("direction_check"), "why": fx.get("why")}
    try:
        bar = client.fx_daily_bar(summary["base_currency"])
    except (UnexpectedReply, RequestTimedOut) as e:
        # A slow or empty bar is FX UNMEASURED (the rate is refused), never a logged-out Gateway. The bar's
        # own bound (FX_BAR_TIMEOUT_S) is below REQUEST_TIMEOUT_S, so a slow bar normally returns empty
        # without dropping the session; this is read last, so no other read depends on the session after it.
        fx.update(why=f"FX UNMEASURED: {fx.get('why')}; and the USD{summary['base_currency']} bar: "
                      f"{type(e).__name__}: {e}", unanswered=True)
        return {**summary, "fx": fx}
    fx.update(source=bar["source"], bar_date=bar["bar_date"], bar_value=bar["value"])
    today = deps.market.clock()["timestamp"].astimezone(gt.ET).date()
    cal = deps.market.calendar(today - dt.timedelta(days=CALENDAR_LOOKBACK_DAYS), today)
    sessions = sorted(r["date"] for r in cal if r["date"] <= today)
    if len(sessions) < FX_STALE_SESSIONS:
        fx.update(why=f"the calendar gives {len(sessions)} session(s) up to {today}; the bar's age cannot be judged")
        return {**summary, "fx": fx}
    floor = sessions[-FX_STALE_SESSIONS]
    if dt.date.fromisoformat(bar["bar_date"]) < floor:
        fx.update(why=f"the {bar['source']} bar is dated {bar['bar_date']}, before {floor} (the last "
                      f"{FX_STALE_SESSIONS} sessions): stale")
        return {**summary, "fx": fx}
    v = bar["value"]
    if not (isinstance(v, float) and v > 0):
        fx.update(why=f"the {bar['source']} bar's close {v!r} is not positive")
        return {**summary, "fx": fx}
    fx.update(base_per_usd=v, direction_check="not needed: USD<base> is base per 1 USD by construction",
              why=None)
    return {**summary, "usd_per_base": 1.0 / v, "fx": fx}


OWN_SEND_UNIT = "quantt-twin-send.service"


def own_unit_refusal(deps) -> tuple:
    """(gate, detail, the read failed) when this machine's loaded send unit is not exactly DRY_RUN=0, else None.

    WHY. A process keeps the environment it started with. Since `send` waits and asks again, a person can
    set DRY_RUN=1 in the unit while a run is waiting: systemd then shows the halt, and the run would still
    send (release check, 2026-12-24). DRY_RUN=1 always wins (CLAUDE.md order-path rule 4), so the unit is
    read again on every attempt, and once more just before STARTED. It can only refuse, never arm: this
    process's own DRY_RUN is judged first, by `gate_dry_run`."""
    try:
        env = deps.unit_env(OWN_SEND_UNIT)
    except Exception as e:  # noqa: BLE001 -- refused by name; an unread setting is never taken as armed
        return "own_unit", f"{OWN_SEND_UNIT} could not be read ({type(e).__name__}: {e})", True
    dry = [w for w in str(env or "").split() if w.startswith("DRY_RUN=")]
    if dry == ["DRY_RUN=0"]:
        return None
    return "dry_run", f"{OWN_SEND_UNIT} is now loaded with {' '.join(dry) or 'no DRY_RUN'}; only exactly DRY_RUN=0 transmits", False


def bp_check(orders, positions: dict, summary: dict, fraction: float) -> tuple:
    """(record, refusal or None). The events book's rule (team lead 2026-11-25, "Keep 3% spare"):
    the openings' buying-power need (`gate.buying_power_needed`: shorts at 1.03x, reductions zero)
    against `fraction` x IBKR's BuyingPower in USD. Over it: refused, with the factor that would
    have fitted, because the scale-fit is not on main (a labelled difference from the books)."""
    need = gt.buying_power_needed(orders, positions, {o.symbol: o.est_price for o in orders})
    fx = summary.get("fx") or {}
    r = {"buying_power": summary["buying_power"], "base_currency": summary["base_currency"],
         "usd_per_base": summary["usd_per_base"], "fit_fraction": fraction, "need_usd": round(need, 2),
         "fx": {k: fx.get(k) for k in ("tag", "currency", "base_per_usd", "source", "bar_date", "direction_check",
                                       "why", "row_evidence")}}
    if summary["usd_per_base"] is None and need == 0:
        return r, None                           # reductions only: no buying power is asked for in any currency
    if summary["usd_per_base"] is None:
        return r, (f"buying power is in {summary['base_currency']} and IBKR gave no usable USD exchange rate "
                   f"({fx.get('why') or 'none'}); the "
                   "openings' need cannot be judged, so nothing is sent")
    bp_usd = summary["buying_power"] * summary["usd_per_base"]
    target = fraction * bp_usd
    factor = 1.0 if need <= target else target / need
    r.update(buying_power_usd=round(bp_usd, 2), target_usd=round(target, 2), factor_needed=round(factor, 6))
    if factor < 1.0:
        return r, (f"the openings need ${need:,.2f} of buying power, above {fraction} x IBKR's ${bp_usd:,.2f}; "
                   f"they would fit scaled by {factor:.4f}. The scale-fit (quantt/sleeves/fit.py) is not on "
                   "main, so the twin REFUSES where the Alpaca books would scale: a labelled difference")
    return r, None


# -------------------------------------------------------------------- the send

RETRY_PAUSE_S = 10.0         # between two attempts of one run: a Gateway that answered late is asked again at once
SLOT_JITTER = dt.timedelta(seconds=5)   # a timer's run whose clock reads just before its slot is that slot's
RETRY_STOP_S = 60.0          # no new attempt starts this close to the next slot, or to the refuse time


def send(deps, *, dry: bool = False, session: dt.date | None = None, approve: str | None = None) -> int:
    """One slot's send. A real send whose only trouble was an UNANSWERED READ, before any order, is run
    again from the top until just before the next slot (the last slot: before the refuse time).

    WHY. On 2026-12-07 the Gateway did not answer one startup request within 30 s. That ended the 15:30
    run, and four of the day's 112 orders were lost to the late backup (E-2026-12-07-01).

    WHY IT CANNOT SEND TWICE. A new attempt is the whole of `_send`: a fresh clock, fresh positions, and
    every gate, rule 2 among them. None starts once STARTED exists, which is written before the first
    order, and STARTED itself refuses an attempt that did start. Only `_retryable` causes repeat: a
    refusal that says something about the book, the account or a person's choice is final at once."""
    while True:
        ctx: dict = {}
        code = _guarded(lambda: _send(deps, dry=dry, session=session, approve=approve, ctx=ctx), deps,
                        "dry" if dry else "send", on_error=lambda e, c: _record_unfinished(deps, ctx, e, c))
        if dry or not _retryable(ctx) or not _time_to_retry(deps, ctx):
            return code
        print(f"  an unanswered read refused this attempt, before any order; trying again in "
              f"{RETRY_PAUSE_S:.0f} s", file=deps.out)
        deps.sleep(RETRY_PAUSE_S)


def _unanswered(e: BaseException) -> bool:
    """A request that got no answer, as opposed to an answer this send must refuse on."""
    from quantt.broker.alpaca import AlpacaHTTPError
    from quantt.broker.ibkr import NotConnected
    if isinstance(e, AlpacaHTTPError):
        return e.status is None or e.status == 429 or e.status >= 500
    return isinstance(e, (NotConnected, ConnectionError, TimeoutError))


def _retryable(ctx: dict) -> bool:
    """True only when nothing was started and EVERY refusal came from an unanswered read. One refusal of
    any other kind makes the attempt final: asking again would not change it."""
    record, F, state = ctx.get("record"), ctx.get("F"), ctx.get("state")
    if record is None or F is None or state is None or record.get("wrote_started") \
            or os.path.lexists(Path(state) / F.isoformat() / "STARTED"):
        return False
    gates = {r["gate"] for r in record["refusals"]}
    return bool(gates) and gates <= set(ctx.get("unanswered") or ())


def _time_to_retry(deps, ctx: dict) -> bool:
    """Is there room for another attempt in this run's own slot? The next slot's timer starts a fresh
    process, so a run gives way to it rather than holding it back until it is too late to send."""
    slots, refuse_from = ctx["record"].get("slots"), ctx["record"].get("refuse_from")
    began = ctx["record"]["clock"]
    if not slots:                                # the calendar did not answer: the repo's own close, for this alone
        try:
            close = config.close_et(ctx["F"], config.expected_close(ctx["F"]))
        except (LookupError, ValueError):
            return False
        if config.slot_state(began, close) != "slot":
            return False
        slots, refuse_from = config.times(close)["slots"], config.times(close)["refuse_from"]
    # The machine's clock corrected to Alpaca's, as the batch's own deadline is (`_transmit`).
    now = deps.utcnow() + ctx["skew"]
    ends = min([s for s in slots if s > began + SLOT_JITTER] + [refuse_from])
    return now + dt.timedelta(seconds=RETRY_PAUSE_S + RETRY_STOP_S) < ends


def _day_over(day: Path, env) -> bool:
    """The session needs no further run: its set went or there was nothing to send, or it ran dry and this
    run is dry too. The same two tests `_send` idles on."""
    return (day / "DONE").exists() or ((day / "DRY_DONE").exists() and env.get("DRY_RUN") != "0")


def _record_unfinished(deps, ctx: dict, e: BaseException, code: int) -> int | None:
    """A scheduled send that RAISED before STARTED (a refusal such as a calendar disagreement or an
    unreadable setting, or a failure) still leaves its send record, refused or failed with the reason,
    so verify reads it as REFUSED, never as a session no send ran for (follow-up of the release check,
    2026-11-26). Nothing is written for a dry run, for a run that wrote STARTED (its own send.json, or
    none, is the truth), or for one whose record was already finished. Returns the exit code, or None."""
    record, state, F = ctx.get("record"), ctx.get("state"), ctx.get("F")
    if record is None or state is None or F is None or record.get("mode") != "send" \
            or record.get("wrote_started") or record.get("finished") \
            or _day_over(rec.day_dir(state, F), deps.env):    # a finished day: a later slot's failed read changes nothing
        return None
    gate = "refused" if code == EXIT_REFUSED else "error"
    record["refusals"].append({"gate": gate, "detail": f"{type(e).__name__}: {e}"[:600]})
    if _unanswered(e):
        ctx["unanswered"].add(gate)
    return _finish(deps, state, rec.day_dir(state, F), record, code, scheduled=True)


def _guarded(fn, deps, mode: str, on_error=None) -> int:
    from quantt.broker.ibkr import IBKRError
    try:
        return fn()
    except (TwinRefused, rec.StateDirError, ledger.LedgerError, config.ConfigError, guard.GuardUnknown,
            guard.AlreadyTransmitting, IBKRError) as e:
        print(f"REFUSED {mode}: {type(e).__name__}: {e}", file=deps.out)
        code, err = EXIT_REFUSED, e              # `e` is unbound after its except block
    except Exception as e:  # noqa: BLE001 -- reported with its traceback, exit FAIL
        print(f"FAIL {mode}: {type(e).__name__}: {e}", file=deps.out)
        print(traceback.format_exc(), file=deps.out)
        code, err = EXIT_FAIL, e
    if on_error is not None:
        try:
            got = on_error(err, code)
        except Exception as e2:  # noqa: BLE001 -- printed: the record could not be written, never hidden
            print(f"  and its send record could not be written: {type(e2).__name__}: {e2}", file=deps.out)
            got = None
        if got is not None:
            return got
    print(f"exit {code} {EXIT_NAMES[code]}", file=deps.out)
    return code


def _finish(deps, state: Path, day: Path | None, record: dict, code: int, *, scheduled: bool) -> int:
    record["finished"] = True                    # a raise after this point writes no second record
    record["exit"] = {"code": code, "name": EXIT_NAMES[code]}
    stamp = _stamp(deps)
    where = (day if day is not None else state) / "runs"
    where.mkdir(exist_ok=True)
    rec.write_json_atomic(where / f"{stamp}-{record['mode']}.json", record)
    if scheduled and day is not None:
        marker = {EXIT_SENT: "DONE", EXIT_NOTHING: "DONE", EXIT_DRY: "DRY_DONE"}.get(code)
        if marker:
            (day / marker).write_text(f"{EXIT_NAMES[code]} at {stamp}\n")
        write_send_record(day, record)
    if record["mode"] in ("send", "dry"):
        summ = {"mode": record["mode"], "session_date": record.get("session_date"),
                "exit": EXIT_NAMES[code], "orders": len(record.get("orders") or []),
                "refusals": sorted({r["gate"] for r in record.get("refusals") or []}),
                "sent": record.get("sent"), "rejected": record.get("rejected")}
        status.update(state, "last_" + record["mode"], summ, deps.utcnow().isoformat())
        if code != EXIT_IDLE:
            # Release check 4: an IDLE run (outside a slot, or the day already DONE) overwrites
            # last_send every time; the last run that did anything is kept apart for orient and the page.
            status.update(state, "last_session_" + record["mode"], summ, deps.utcnow().isoformat())
    print(f"exit {code} {EXIT_NAMES[code]}", file=deps.out)
    return code


SEND_RECORD = "send.json"
_SEND_RUN_RE = re.compile(r"^send_\d{4}(?:_\d+)?\.json$")


def write_send_record(day: Path, record: dict) -> Path:
    """THE RUN THAT WROTE STARTED HAS THE ONE `send.json` (release check 2, 2026-11-26). It is created
    exclusively and never overwritten. Every other scheduled run (a backup that refused on STARTED, a
    refusal before any set, a dry run) gets its own `send_<HHMM>.json`, New York time of its clock, so a
    backup can never replace the record of a first send that stopped or was rejected (verify read the
    last record, and scored a part-sent batch PASS)."""
    if record.get("wrote_started"):
        if rec.create_exclusive(day / SEND_RECORD, record):
            return day / SEND_RECORD
        other = day / f"send_STARTED_conflict_{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%S%fZ}.json"
        rec.write_json_atomic(other, record)
        raise TwinRefused(f"{day / SEND_RECORD} already exists although this run wrote STARTED; this run's "
                          f"record is {other.name}. Read both before verify books anything")
    hhmm = record["clock"].astimezone(gt.ET).strftime("%H%M")
    for n in range(1000):
        p = day / (f"send_{hhmm}.json" if n == 0 else f"send_{hhmm}_{n}.json")
        if rec.create_exclusive(p, record):
            return p
    raise TwinRefused(f"{day}: a thousand send records for {hhmm}; not writing another")


def started_send_record(day: Path) -> dict | None:
    """The record of the run that wrote STARTED, or None (it never finished: a crash after STARTED)."""
    p = day / SEND_RECORD
    return json.loads(p.read_text()) if p.exists() else None


def latest_send_record(day: Path) -> dict | None:
    """With no STARTED: the newest run's own record (`send_<HHMM>.json`). A `send.json` without STARTED
    is a record in the format before 2026-11-26 (every run rewrote it); it is read when no newer one exists."""
    # By slot, then by number: a run that asks again can write more than ten, and "_9" sorts after "_10".
    runs = sorted((p.name for p in day.iterdir() if _SEND_RUN_RE.fullmatch(p.name)),
                  key=lambda n: [int(x) for x in re.findall(r"\d+", n)]) if day.exists() else []
    if runs:
        return json.loads((day / runs[-1]).read_text())
    return started_send_record(day)


def _gateway_down(deps, state, e) -> None:
    """Record a logged-out or unreachable Gateway for orient. A BUSY session lock (B10: another of
    this desk's processes, the feed, is connected) says nothing about the login, so it is not
    written as "logged out"; the phase still refuses, and its own record says why."""
    from quantt.broker.ibkr import GatewayBusy
    if isinstance(e, GatewayBusy):
        return
    status.update(state, "gateway", {"logged_in": False, "why": f"{type(e).__name__}: {e}"},
                  deps.utcnow().isoformat())


def _clock_unread(deps, ctx: dict, state: Path) -> None:
    """Alpaca's clock did not answer, so this run cannot know the session and will not send. Inside what
    this machine's clock and the repo's calendar call a send slot, the run still leaves its record, and
    `send` may ask again: before 2026-12-24 it left none and verify could say only that no send ran.
    The machine's clock is used for that record alone; no order is ever judged by it."""
    from ops.schedule.nyse_calendar import is_trading_day
    now = deps.utcnow().astimezone(gt.ET)
    F = now.date()
    if not is_trading_day(F):
        return
    try:
        close = config.close_et(F, config.expected_close(F))
    except LookupError:                          # no early-close list for this year: the send refuses by name
        return
    if config.slot_state(now, close) != "slot" or _day_over(state / F.isoformat(), deps.env):
        return
    t = config.times(close)
    rec.day_dir(state, F).mkdir(exist_ok=True)
    ctx.update(state=state, F=F, skew=dt.timedelta(0), unanswered=set(),
               record={"mode": "send", "session_date": F, "clock": now, "clock_source": "this machine's (Alpaca's "
                       "clock could not be read)", "staging": staging(deps.env), "refusals": [],
                       "slots": t["slots"], "refuse_from": t["refuse_from"]})


def _send(deps, *, dry: bool, session: dt.date | None, approve: str | None, ctx: dict | None = None) -> int:
    from quantt.broker.ibkr import IBKRError, NotConnected, OpenOrdersUnknown, UnexpectedReply, WrongAccount
    out, env = deps.out, deps.env
    ctx = {} if ctx is None else ctx
    state = setup(deps)
    ctx["state"] = state
    states = books.book_states(env)
    mode = "dry" if dry else "send"
    try:
        clk = deps.market.clock()
    except Exception:
        if not dry:
            _clock_unread(deps, ctx, state)
        raise
    now = clk["timestamp"].astimezone(gt.ET)
    F = session if (dry and session is not None) else now.date()
    if not dry and session is not None:
        raise TwinRefused("--session is for --dry only: a real send is always for today's session")
    record = {"mode": mode, "session_date": F, "clock": now, "staging": staging(env), "refusals": []}
    ctx.update(record=record, F=F,               # a raise from here on still leaves a send record
               skew=clk["timestamp"] - deps.utcnow(), unanswered=set())

    def refuse(gate: str, detail: str, e: BaseException) -> None:
        """Record a refusal, and whether it was an unanswered read (`send` asks those again)."""
        record["refusals"].append({"gate": gate, "detail": detail})
        if _unanswered(e):
            ctx["unanswered"].add(gate)
    row, asof = session_for(deps.market, F)
    if row is None:
        print(f"twin {mode}: {F} is not a trading day; nothing to send", file=out)
        return _finish(deps, state, None, record, EXIT_IDLE, scheduled=False)
    close = config.close_et(F, row["close"])
    t = config.times(close)
    record.update(asof=asof, close_et=close, slots=t["slots"], refuse_from=t["refuse_from"])
    day = None
    if not dry:
        where = config.slot_state(now, close)
        if where in ("early", "after_close"):
            print(f"twin send: {now:%Y-%m-%d %H:%M} ET is not a send slot for {F} (close {row['close']}; slots "
                  f"{', '.join(f'{s:%H:%M}' for s in t['slots'])}); nothing to do", file=out)
            return _finish(deps, state, None, record, EXIT_IDLE, scheduled=False)
        day = rec.day_dir(state, F)
        if (day / "DONE").exists():
            print(f"twin send: {F} is done ({(day / 'DONE').read_text().strip()})", file=out)
            return _finish(deps, state, None, record, EXIT_IDLE, scheduled=False)
        if (day / "DRY_DONE").exists() and env.get("DRY_RUN") != "0":
            print(f"twin send: {F} already ran dry ({(day / 'DRY_DONE').read_text().strip()})", file=out)
            return _finish(deps, state, None, record, EXIT_IDLE, scheduled=False)
        if where == "too_late":
            record["refusals"].append({"gate": "clock", "detail": f"{now:%H:%M:%S} ET is at or after the "
                                       f"refuse time {t['refuse_from']:%H:%M} ET ({F} closes {row['close']})"})
            print(f"  REFUSED [clock] {record['refusals'][-1]['detail']}", file=out)
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=True)

    # 3. the books' plans, their own arming and halts, and the twin's ledger
    bclone = books.books_clone(env)
    reads = books.read_books(states, F, asof)
    arming = {}
    for name in books.BOOK_NAMES:
        why = books.book_not_armed(name, states[name], deps.unit_env, (deps.own_clone, bclone))
        why = why or books.revert_barrier(name, states[name], F)
        arming[name] = why or "armed"
        if why and reads[name].status == "decided":
            reads[name] = books.hold(name, why)
    record["books_own_arming"] = arming
    epoch_simulated = False
    try:
        led, epoch_rec = read_ledger(state)
    except TwinRefused as e:
        if not dry:
            raise
        led, epoch_rec, epoch_simulated = None, None, True
        print(f"  NOTE (--dry): {e}; the epoch is SIMULATED from IBKR's positions under {LEGACY!r}", file=out)
    if not dry:
        ub = unbooked(state, F)
        if ub:
            raise TwinRefused(f"session(s) {ub} STARTED and are not booked; run verify for them first")

    # 4. IBKR
    can_transmit = (not dry) and env.get("DRY_RUN") == "0" and not staging(env)
    client = deps.ibkr("trade" if can_transmit else "read")
    try:
        client.connect()
    except (NotConnected, WrongAccount) as e:
        _gateway_down(deps, state, e)
        refuse("gateway", str(e), e)
        print(f"  REFUSED [gateway] {e}", file=out)
        return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=not dry)
    try:
        status.update(state, "gateway", {"logged_in": True, "why": f"{mode} connected"}, deps.utcnow().isoformat())
        try:
            # Raw rows, so that two rows under a QUARANTINED name (quantt/twin/quarantine.py) can be
            # set aside by name; two rows under any other name still refuse, as positions() did.
            # A distribution IBKR paid in shares comes off its name's row first (residues.positions_apart).
            # With `hold_one_name` on, one fraction nobody recorded is set aside too (hold_one.py).
            q_held = quarantine.load(state)
            pos, conflicts, extra, held_one = hold_one.read_rows(
                client.raw_positions(), hold_one.Rule(deps.cfg.hold_one_name, lambda: led, lambda: q_held,
                                                      hold_one.past_counts(state, F), announced.due(state, F)))
            bad = sorted(set(conflicts) - set(q_held))
            if bad:
                raise UnexpectedReply(f"two position rows for {bad[0]}")
            summary = client.account_summary()
        except quarantine.QuarantineError as e:
            record["refusals"].append({"gate": "quarantine", "detail": str(e)})
            print(f"  REFUSED [quarantine] {e}", file=out)
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=not dry)
        except residues.ResidueError as e:
            record["refusals"].append({"gate": "residues", "detail": str(e)})
            print(f"  REFUSED [residues] {e}", file=out)
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=not dry)
        except IBKRError as e:
            # Review finding 13: a failed read still leaves a send record saying why.
            refuse("ibkr_read", f"{type(e).__name__}: {e}", e)
            print(f"  REFUSED [ibkr_read] {type(e).__name__}: {e}", file=out)
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=not dry)
        try:
            try:
                open_o, open_err = client.open_orders(), None
            except OpenOrdersUnknown as e:
                open_o, open_err = None, str(e)
            try:
                execs, exec_err = client.executions_today(since=midnight_et(now.date())), None
            except (UnexpectedReply, ValueError) as e:
                execs, exec_err = None, f"{type(e).__name__}: {e}"
            summary = with_fx_bar(deps, client, summary)     # last: a slow bar is FX UNMEASURED only
        except IBKRError as e:
            # A hung Gateway (RequestTimedOut: the session is dropped, the lock released) or a lost
            # session: the send stops here and still writes its record (review finding 13).
            refuse("ibkr_read", f"{type(e).__name__}: {e}", e)
            print(f"  REFUSED [ibkr_read] {type(e).__name__}: {e}", file=out)
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=not dry)
        # CORPORATE-ACTION RESIDUES (quantt/twin/residues.py, 2026-12-02 PBT.ESC): out of IBKR's
        # positions before the ledger check and the orders, each at exactly its recorded quantity,
        # or the send refuses: no plan may trade one, and none may hide a change in one.
        try:
            pos, resid = residues.split(pos, residues.load())
        except residues.ResidueError as e:
            record["refusals"].append({"gate": "residues", "detail": str(e)})
            print(f"  REFUSED [residues] {e}", file=out)
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=not dry)
        record["residues"] = resid
        record["stock_distributions"] = extra
        # QUARANTINE (quantt/twin/quarantine.py; team lead 2026-12-03): a quarantined name is out of
        # IBKR's positions and the ledger's for the check below, and no order is sent in it. Every
        # other name is compared as strictly as before. So is the one name held back at a fraction of
        # a share (hold_one.py; `held_one` is empty while its switch is off).
        Q = set(q_held) | set(held_one)
        pos = {s: q for s, q in pos.items() if s not in Q}
        record["quarantine"] = {s: {"since": e["since"], "why": e.get("why")} for s, e in sorted(q_held.items())}
        if epoch_simulated:
            led = ledger.empty()
            if pos:
                led["sleeves"][LEGACY] = {"shares": dict(pos), "cash": 0.0, "stale_sessions": 0}
        record.update(positions_n=len(pos), account={k: summary[k] for k in ("base_currency",)},
                      epoch_simulated=epoch_simulated)
        try:
            ledger.check_against_broker(quarantine.without(led, Q), pos)
        except ledger.LedgerError as e:
            record["refusals"].append({"gate": "ledger", "detail": str(e)})
        # Rule 2's fifth source (quantt/twin/guard.py): the name held back is off the check above, so a
        # late or second fill of the last set could stand under its fraction. {} while nothing is held.
        record["refusals"] += [{"gate": "no_set_in_auction", "detail": x} for x in held_unaccounted(state, F, held_one)]

        # the corporate-action gate, each book in its own mode, on the twin's holdings
        shares = ledger.shares_of(led)
        ca = {}
        for name in ("cef", "c4"):
            m = books.ca_mode(name, bclone)
            if m is None:
                continue
            r = reads[name]
            held = shares.get(name, {})
            tg = sorted(r.book_targets) if r.status == "decided" else sorted(held)
            ca[name], refusal = _ca_gate(deps, name, m, held, tg, dt.date.fromisoformat(str(asof)), F,
                                         states[name], state)
            if refusal and r.status == "decided":
                reads[name] = books.hold(name, refusal)
        record["corporate_actions"] = ca
        # A book holding a quarantined name is held (quantt/twin/quarantine.py, WHAT A QUARANTINED
        # NAME MEANS; release check of f6c4a01): its equity values the name at a count IBKR no
        # longer shows. Its decide refuses too (quantt.session.switch.refuse_quarantined); holding it
        # here as well keeps a books' clone older than this twin from trading on that equity.
        try:
            q_books, q_orphans = quarantine.held_books(led, q_held)
        except quarantine.QuarantineError as e:
            record["refusals"].append({"gate": "quarantine", "detail": str(e)})
            print(f"  REFUSED [quarantine] {e}", file=out)
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=not dry)
        for name, syms in q_books.items():
            if reads[name].status == "decided":
                why = (f"the twin has quarantined {', '.join(q_orphans)}, which no slug holds, nor a party of "
                       "an action that explains it: which book it belongs to is unknown" if q_orphans else
                       f"the book holds the quarantined {', '.join(syms)}, or a party of the action that "
                       "explains it")
                reads[name] = books.hold(name, f"{why}; its equity is not measured while the name is held, "
                                         "so nothing it sized on that equity is sent (quantt/twin/quarantine.py)")
        record["quarantine_holds"] = q_books
        # The names held apart (quantt/twin/hold_one.py): a book whose equity they could TOGETHER put out
        # by more than the bound is held; any other book trades.
        apart = {s: h for s, h in held_one.items() if not h["quarantined"]}
        if apart:
            odd = [s for s, h in apart.items() if "announced" not in h]
            for sym, last in hold_one.last_orders(state, F, odd).items():
                apart[sym]["last_order"] = last
        planned = _prices(reads)[0] if apart else {}
        for sym, h in apart.items():
            h["close"] = planned.get(sym)
            # A name no slug holds, and no book traded last, charges no book: nothing to price.
            if h["close"] is None and (h["ledger"] or (h.get("last_order") or {}).get("books")):
                # A request that fails is no close: the books with the name are held, by `book_errors`, and
                # the send does not end for the others over a price only this judgement wanted.
                from quantt.broker.alpaca import AlpacaError
                from quantt.sleeves.prices import PriceError
                try:
                    h["close"] = deps.market.daily_closes([sym], asof, deps.utcnow()).get(sym)
                except (PriceError, AlpacaError, OSError) as e:      # requests' own errors are OSErrors
                    h["close_error"] = f"{type(e).__name__}: {e}"[:200]
                    print(f"  the price request for {sym} failed: {h['close_error']}", file=out)
        errors = hold_one.book_errors(apart, led["sleeves"], {s: h["close"] for s, h in apart.items()},
                                      {n: r.equity for n, r in reads.items()}) if apart else {}
        for sym, h in apart.items():
            h["books"] = errors[sym]
        for name, why in hold_one.books_out(apart).items():
            if reads[name].status == "decided":
                reads[name] = books.hold(name, f"it holds a name IBKR shows at a figure nobody has recorded, and {why}; "
                                         f"the bound is {hold_one.EQUITY_ERROR_MAX:.2%} over every such name "
                                         "(quantt/twin/hold_one.py)")
        if deps.cfg.hold_one_name:               # no key while the switch is off: the record is as it was
            record[hold_one.SECTION] = {"switch": "on", "held": held_one}
        hold_one.note(state, deps.cfg.hold_one_name, held_one, F.isoformat(), mode,
                      lambda: deps.utcnow().isoformat())

        # 6. the orders
        plans = quarantine.hold_targets(combine.slug_plans(reads, shares), led, set(held_one))
        prices, priced_by = _prices(reads)
        tgt_all = combine.combined(plans)
        need_px = sorted(s for s in set(tgt_all) | set(pos)
                         if s not in Q and tgt_all.get(s, 0) != pos.get(s, 0) and s not in prices)
        if need_px:
            got = deps.market.daily_closes(need_px, asof, deps.utcnow())
            for s, p in got.items():
                prices[s] = p
                priced_by.setdefault(s, {})["alpaca_daily_bar"] = p
        plans, small = combine.apply_events_minimum(plans, shares, prices, events_min_usd(bclone))
        record["events_below_minimum"] = small
        # A name with a recorded stock distribution is held too, its book is not (residues.py).
        plans = quarantine.hold_targets(plans, led, Q | set(extra))
        # A quarantined name's combined target is the ledger's holding, and IBKR's figure for it is
        # not used: for the order arithmetic only, it stands at that target, so no order is made.
        q_tgt = combine.combined(plans)
        orders, tgt = combine.make_orders(plans, {**pos, **{s: q_tgt.get(s, 0) for s in Q}}, F, prices)
        sha = combine.plan_sha(orders)
        # Review finding 3: every symbol resolved to one US stock BEFORE any gate is judged, on the
        # dry path too (`reqContractDetails` is a read). An unresolved one is a named refusal.
        try:
            client.qualify([o.symbol for o in orders])
        except IBKRError as e:
            refuse("contracts", f"{type(e).__name__}: {e}", e)
        record.update(books={n: r.record() for n, r in reads.items()},
                      slugs=[dataclasses.asdict(p) for p in plans], targets=tgt,
                      orders=[o.to_dict() for o in orders], plan_sha=sha,
                      prices_by_source={s: priced_by[s] for s in sorted({o.symbol for o in orders})})

        # 7. the gates
        bp_rec, bp_refusal = bp_check(orders, pos, summary, deps.cfg.bp_fit_fraction)
        record["buying_power"] = bp_rec
        if bp_refusal:
            record["refusals"].append({"gate": "buying_power", "detail": bp_refusal})
            if summary["usd_per_base"] is None and (summary.get("fx") or {}).get("unanswered"):
                ctx["unanswered"].add("buying_power")
        started = day is not None and (day / "STARTED").exists()
        pend = guard.pending_in_logs(state, deps.utcnow().astimezone(gt.ET))
        for g, d in guard.refusals(started=started, open_orders=open_o, open_orders_error=open_err,
                                   pending=pend, executions=execs, executions_error=exec_err):
            record["refusals"].append({"gate": g, "detail": d})
        for r in gt.gate_dry_run(env.get("DRY_RUN")):
            record["refusals"].append({"gate": r.gate, "detail": r.detail})
        own = own_unit_refusal(deps) if can_transmit else None
        if own:
            record["refusals"].append({"gate": own[0], "detail": own[1]})
            if own[2]:
                ctx["unanswered"].add(own[0])
        if staging(env):
            record["refusals"].append({"gate": "staging", "detail": f"{config.ENV_STAGING} is set: a staging "
                                       "install never transmits"})
        appr = approve
        if appr is None and day is not None and (day / "APPROVED").exists():
            a = json.loads((day / "APPROVED").read_text())
            if str(a.get("session_date")) != F.isoformat():
                record["refusals"].append({"gate": "arming", "detail": f"{day / 'APPROVED'} approves session "
                                           f"{a.get('session_date')}, not {F}"})
            else:
                appr = a["plan_sha"]
        for r in gt.gate_arming(appr, sha, (state / "AUTO_ARMED").exists()):
            record["refusals"].append({"gate": r.gate, "detail": r.detail})
        for h in twin_halts(deps, bclone):
            record["refusals"].append({"gate": "halt", "detail": h})
        if os.path.lexists(state / "HALT"):
            record["refusals"].append({"gate": "halt", "detail": f"{state / 'HALT'} exists"})

        # AN EMPTY LIST WITH A BOOK HELD IS NOT "NOTHING TO SEND". The send used to write DONE: a plan saved
        # before the backup slot was then never sent, and verify scored the day PASS without naming the book.
        # Refused instead, so a later slot looks again. Books a person disarmed or halted are a choice, and stay so;
        # so is a day the twin itself is dry or halted, which this must not turn into a failed one.
        unplanned = [f"{n}: {r.why}" for n, r in reads.items() if arming[n] == "armed" and r.status != "decided"]
        if not orders and unplanned and not BY_CHOICE & {r["gate"] for r in record["refusals"]}:
            record["refusals"].append({"gate": "no_plans", "detail": "there is no order to send, and an armed book "
                                       "has no plan this send can copy: " + "; ".join(unplanned)})

        _print_plan(out, F, now, reads, plans, orders, sha, record)
        if dry:
            print("DRY (--dry): nothing was transmitted, and nothing can be from this mode", file=out)
            return _finish(deps, state, None, record, EXIT_DRY, scheduled=False)
        gates = {r["gate"] for r in record["refusals"]}
        if not (day / "STARTED").exists():
            rec.write_json_atomic(day / "plan.json", {**record, "status": "refused" if gates else "decided"})
        if gates:
            code = EXIT_DRY if gates <= DELIBERATE else EXIT_REFUSED
            return _finish(deps, state, day, record, code, scheduled=True)
        if not orders:
            return _finish(deps, state, day, record, EXIT_NOTHING, scheduled=True)
        return _transmit(deps, client, state, day, F, close, t, orders, sha, record, epoch_rec, led, ctx)
    finally:
        client.disconnect()


def _print_plan(out, F, now, reads, plans, orders, sha, record) -> None:
    print(f"twin {record['mode']} {F} (as-of {record['asof']}), clock {now:%Y-%m-%d %H:%M:%S} ET, close "
          f"{record['close_et']:%H:%M}", file=out)
    for name, r in reads.items():
        print(f"  {name:<7}{r.status:<9}{r.plan_sha or '':<16.16}{r.why}", file=out)
    for p in plans:
        print(f"    {p.slug:<34}{p.action:<9}{len(p.targets):>4} name(s){'  ' + p.why if p.why else ''}", file=out)
    print(combine.order_table(orders), file=out)
    for sym, h in hold_one.in_order((record.get(hold_one.SECTION) or {}).get("held") or {}):
        print(f"  HELD BACK {hold_one.in_words(sym, h, h.get('books') or {})}", file=out)
    print(f"plan_sha {sha}", file=out)
    b = record.get("buying_power") or {}
    print(f"  buying power: need ${b.get('need_usd', 0):,.2f}; IBKR {b.get('buying_power')} "
          f"{b.get('base_currency')} (USD {b.get('buying_power_usd')}); factor needed {b.get('factor_needed')}",
          file=out)
    for name, c in (record.get("corporate_actions") or {}).items():
        print(f"  corporate actions {name}: {c.get('mode')} {c.get('status')}", file=out)
    if not record["refusals"]:
        print("  every gate passed", file=out)
    for r in record["refusals"]:
        print(f"  REFUSED [{r['gate']}] {r['detail']}", file=out)


def _transmit(deps, client, state, day, F, close, t, orders, sha, record, epoch_rec, led, ctx) -> int:
    """Steps 8-9. Holds the transmit lock from before STARTED to the process's end."""
    out = deps.out
    with guard.transmit_lock(state):
        if (day / "STARTED").exists():
            record["refusals"].append({"gate": "no_set_in_auction", "detail": "STARTED appeared before the lock"})
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=True)
        client.qualify([o.symbol for o in orders])      # an unknown symbol refuses while nothing is sent
        clk = deps.market.clock()
        skew = clk["timestamp"] - deps.utcnow()
        from quantt.sleeves.run import ledger_sha
        own = own_unit_refusal(deps)                    # the last look before the set is on its way
        if own:
            record["refusals"].append({"gate": own[0], "detail": own[1]})
            if own[2]:                                  # not read: asked again, as at the gates; nothing has started
                ctx["unanswered"].add(own[0])
            return _finish(deps, state, day, record, EXIT_DRY if own[0] in DELIBERATE else EXIT_REFUSED, scheduled=True)
        started = {"plan_sha": sha, "session_date": F, "pid": os.getpid(), "written_utc": deps.utcnow(),
                   "ledger_sha": ledger_sha(led),
                   "order_refs": [o.order_ref for o in orders], "close_et": close,
                   "slugs": record["slugs"], "books": record["books"], "orders": record["orders"],
                   "epoch": epoch_rec}
        if not rec.create_exclusive(day / "STARTED", started):
            record["refusals"].append({"gate": "no_set_in_auction", "detail": "STARTED appeared between gate and record"})
            return _finish(deps, state, day, record, EXIT_REFUSED, scheduled=True)
        record["wrote_started"] = True                   # this run's record is THE send.json
        rec.write_json_atomic(day / "plan.json", {**record, "status": "decided"})
        log = day / "orders.jsonl"
        sent, rejected, stopped = [], [], None
        refused_close = set()
        flips = {o.symbol for o in orders if o.leg == 2}     # a change of side: its leg 1 is the closing leg
        for i, o in enumerate(orders):
            if o.leg == 2 and o.symbol in refused_close:
                rec.append_jsonl(log, {"event": "skipped_open_leg", "order_ref": o.order_ref, "symbol": o.symbol,
                                       "at": deps.utcnow()})
                continue
            now = (deps.utcnow() + skew).astimezone(gt.ET)
            if now >= t["place_by"]:
                # The session's own deadline (config.SEND_PLACE_MARGIN_S before the batch stop), never a
                # count from the run's start; the unit's kill 90 s later is the backstop.
                stopped = (f"cutoff: {now:%H:%M:%S} ET is at or after {t['place_by']:%H:%M:%S} ET "
                           f"(the batch stop {t['stop_batch']:%H:%M} less {config.SEND_PLACE_MARGIN_S} s)")
                for o2 in orders[i:]:
                    rec.append_jsonl(log, {"event": "cutoff", "order_ref": o2.order_ref, "symbol": o2.symbol,
                                           "at": deps.utcnow()})
                break
            rec.append_jsonl(log, {"event": "intent", "order_ref": o.order_ref, "symbol": o.symbol, "side": o.side,
                                   "qty": o.qty, "session_date": F, "close_et": close, "at": deps.utcnow()})
            try:
                # "submitted": the order's ids, fsynced the moment placeOrder returns (release check of
                # 6376a3a), so its fills are the twin's even if nothing after that comes back.
                res = client.place_moc(o.symbol, o.qty, o.side, o.order_ref,
                                       on_submitted=lambda ids: rec.append_jsonl(
                                           log, {"event": "submitted", **ids, "at": deps.utcnow()}),
                                       watch_s=watch_for(o, flips))
            except Exception as e:  # noqa: BLE001 -- recorded; the batch stops; never resent
                rec.append_jsonl(log, {"event": "error", "order_ref": o.order_ref, "symbol": o.symbol,
                                       "error": f"{type(e).__name__}: {e}", "at": deps.utcnow()})
                stopped = (f"{o.symbol}: place_moc raised {type(e).__name__}: {e} before it gave an answer; "
                           "whether IBKR has the order is unknown (a 'submitted' line, if any, has its ids); the "
                           "batch stopped, nothing resent")
                break
            rec.append_jsonl(log, {"event": "placed", **res, "at": deps.utcnow()})
            if res["accepted"] is True:
                sent.append(o.order_ref)
            elif res["accepted"] is False:
                rejected.append({"symbol": o.symbol, "order_ref": o.order_ref, "status": res["status"],
                                 "opens_short": o.opens_short, "leg": o.leg, "messages": res["messages"]})
                if o.leg == 1:
                    refused_close.add(o.symbol)
                print(f"  REJECTED {o.symbol} {o.side} {o.qty}: {res['status']} {res['messages']}", file=out)
            else:
                stopped = _ambiguous_stop(o.symbol, res)
                break
        record.update(sent=len(sent), rejected=rejected, stopped=stopped)
        print(f"  sent {len(sent)} of {len(orders)}; rejected {len(rejected)}"
              + (f"; STOPPED: {stopped}" if stopped else ""), file=out)
        return _finish(deps, state, day, record, EXIT_FAIL if stopped else EXIT_SENT, scheduled=True)



def watch_for(o, flips: set) -> float:
    """How long `place_moc` watches a listed order's status for a refusal (release check of 256e4b0; team
    lead 2026-11-30, "Rush a fix for today"). The full ACK_WAIT_S where a refusal changes what the twin
    does next: the closing leg of a change of side (refused, its opening leg is not sent; combine.py) and
    an opening short (a refused short is named). REFUSAL_WATCH_S for the rest, so a day's batch fits
    before place_by. Both are counted from placement (team lead 2026-11-30, "From placement"), so an
    order costs about the larger of its time to be listed (1.0 s, measured 2026-11-30) and its watch."""
    from quantt.broker.ibkr import ACK_WAIT_S, REFUSAL_WATCH_S
    return ACK_WAIT_S if (o.leg == 1 and o.symbol in flips) or o.opens_short else REFUSAL_WATCH_S


def _ambiguous_stop(symbol: str, res: dict) -> str:
    """The `stopped` line for an order `place_moc` could not settle (accepted None), saying only what
    is KNOWN (release check of 2ad5fa9). Three cases give None: the Gateway did not list the order at
    the deadline; the open-order look itself failed; an IBKR error came after placeOrder. Only the
    first is "not among the open orders"; in the other two IBKR may hold the order. Whoever triages a
    stopped batch reads this line, and re-placing on a wrong "absent" would double the order (rule 2),
    so the line never says absent unless the Gateway's own answer said so."""
    msgs = [str(m) for m in (res.get("messages") or [])]
    if res.get("error_after_submit"):
        known = "an IBKR error came after placeOrder, so IBKR may hold the order"
    elif any("open-order query failed" in m for m in msgs):
        known = "the Gateway's open orders could not be read, so IBKR may hold the order"
    elif res.get("requeries"):
        known = "the Gateway did not list it among its open orders at the deadline"
    else:
        known = "whether IBKR holds it is unknown"
    return (f"{symbol}: no acknowledgement within the wait (status {res.get('status')!r}); {known}; the batch "
            "stopped and nothing is resent (rule 2); check IBKR's open orders and executions before any new order")

# ------------------------------------------------------------- the read-only tools

def probe(deps) -> int:
    """Read the account: whether the Gateway is logged in, the account's base currency, NLV and
    buying power, and COUNTS of positions, open orders and today's executions. Read-only by
    construction: a read client (`IBKRClient` mode "read": no place, no cancel). The
    printed lines are aggregates; the full reading goes to `<state>/probe/<stamp>.json`. With
    `hold_one_name` on (quantt/twin/hold_one.py) a name the send would hold back is named, so the
    09:00 probe tells a person hours before the send; one the send would refuse on fails here too,
    the last session's orders in it included (`held_unaccounted`). Switch on or off, it then compares
    every position with the ledger as the send will (`compare_with_ledger`): exit 1 and a line for each
    name that differs. NOTHING READS THE PROBE'S RESULT TO DECIDE A SEND (checked 2026-12-24): its exit
    code marks its own systemd unit, status.json goes to orient, the daily page and the health board, and
    `<state>/probe/` has no reader; the send and its timers use none of them."""
    from quantt.broker.ibkr import (GatewayBusy, IBKRError, NotConnected, RequestTimedOut, UnexpectedReply,
                                    WrongAccount)
    state = setup(deps)
    client = deps.ibkr("read")
    at = deps.utcnow().isoformat()
    status.update(state, "firewall", firewall_record(deps.firewall_status, deps.utcnow()), at)
    try:
        client.connect()
    except GatewayBusy as e:
        print(f"PROBE gateway BUSY (not read): {e}", file=deps.out)
        return 2
    except (NotConnected, WrongAccount) as e:
        _gateway_down(deps, state, e)
        print(f"PROBE gateway LOGGED OUT or unreachable: {e}", file=deps.out)
        return 2
    listed, pos, held_one, today = None, None, {}, deps.utcnow().astimezone(gt.ET).date()
    try:
        s = client.account_summary()
        on = deps.cfg.hold_one_name
        listed = client.raw_positions()
        read, conflicts, extra, apart = hold_one.read_rows(listed, hold_one.Rule(
            on, lambda: read_ledger(state)[0], lambda: quarantine.load(state),
            hold_one.past_counts(state, today), announced.due(state, today)))
        if not set(conflicts) - set(quarantine.load(state) if conflicts else {}):      # as the send reads it
            pos, held_one = read, apart
        if conflicts:
            raise UnexpectedReply(f"two position rows for {sorted(conflicts)[0]}")
        stopped = held_unaccounted(state, today, held_one)
        oo = client.open_orders()
        ex = client.executions_today(since=midnight_et(deps.utcnow().astimezone(gt.ET).date()))
        st = client.server_time()
        s = with_fx_bar(deps, client, s)                  # last: a slow bar is FX UNMEASURED, not a logout
    except RequestTimedOut as e:
        # A Gateway that connects and then never answers is as good as down for the next send.
        status.update(state, "gateway", {"logged_in": False, "why": f"unresponsive: {e}"}, at)
        print(f"PROBE gateway UNRESPONSIVE: {e}", file=deps.out)
        return 1
    except (IBKRError, residues.ResidueError, quarantine.QuarantineError, TwinRefused, ledger.LedgerError,
            guard.GuardUnknown, json.JSONDecodeError) as e:             # the last: a ledger cut short on disk
        print(f"PROBE FAIL: {type(e).__name__}: {e}", file=deps.out)
        if listed is not None:
            say_compared(deps, state, compare_with_ledger(state, today, listed, pos, held_one), at)
        return 1
    finally:
        client.disconnect()
    skew = (st - deps.utcnow()).total_seconds()
    agg = {"logged_in": True, "why": "probe connected", "base_currency": s["base_currency"],
           "net_liquidation": s["net_liquidation"], "buying_power": s["buying_power"],
           "positions": len(pos), "gross_shares": sum(abs(q) for q in pos.values()),
           "open_orders": len(oo), "executions_today": len(ex), "server_skew_s": round(skew, 1),
           "fx": {k: (s.get("fx") or {}).get(k) for k in ("tag", "currency", "base_per_usd", "source", "direction_check",
                                                            "bar_date", "why", "row_evidence")},
           **deps.memory()}
    d = state / "probe"
    d.mkdir(exist_ok=True)
    rec.write_json_atomic(d / f"{_stamp(deps)}.json", {**agg, "positions_by_symbol": pos,
                                                       "stock_distributions": extra, "open_orders_rows": oo, "at": at,
                                                       **({hold_one.SECTION: held_one} if on else {})})
    status.update(state, "gateway", agg, at)
    hold_one.note(state, on, held_one, dt.datetime.fromisoformat(at).astimezone(gt.ET).date().isoformat(), "probe",
                  lambda: at)
    for sym, h in hold_one.in_order(held_one):
        print(f"PROBE HELD BACK {hold_one.in_words(sym, h, None)}", file=deps.out)
    for why in stopped:
        print(f"PROBE FAIL: the send would refuse every book: {why}", file=deps.out)
    print(f"PROBE gateway logged in; base {s['base_currency']}; net liquidation {s['net_liquidation']:,.2f}; "
          f"buying power {s['buying_power']:,.2f}; {len(pos)} position(s); {len(oo)} open order(s); "
          f"{len(ex)} execution(s) today; server clock {skew:+.1f}s from this machine's", file=deps.out)
    # Read-only evidence for the rate (staging, 2026-11-26): every ExchangeRate row seen, currency and
    # value only, never the account id.
    rows = (s.get("fx") or {}).get("rows") or []
    print("PROBE ExchangeRate rows: " + ("; ".join(f"{r['source']} {r['currency']} {r['value']}" for r in rows)
                                         or "none") + "; " + rate_used_text(s), file=deps.out)
    # Last, with the Gateway released and the reading already recorded: this can hold up nothing.
    got = compare_with_ledger(state, today, listed, pos, held_one, len(oo), len(ex))
    say_compared(deps, state, got, at)
    if got["lines"]:
        print(f"PROBE FAIL: {len(got['lines'])} name(s) are not at the ledger's count, and the send would refuse every "
              "book until they are explained (docs/RUNBOOK.md 9.7)", file=deps.out)
    return 1 if stopped or got["lines"] else 0


FIREWALL_STALE = dt.timedelta(minutes=15)


def firewall_record(path: Path, now: dt.datetime) -> dict:
    """The port filter's state as the probe unit's root check wrote it (config.FIREWALL_STATUS, in root's
    own directory, by ibgw_check_firewall.sh --status just before this probe; final review 3), for
    status.json. Missing, unreadable or older than FIREWALL_STALE is UNMEASURED, never "in force"."""
    p = Path(path)
    FIREWALL_FILE = str(p)
    if not p.exists():
        return {"in_force": None, "detail": f"UNMEASURED: no {FIREWALL_FILE} (the probe unit's check did not run)"}
    try:
        d = json.loads(p.read_text())
        at = dt.datetime.fromisoformat(str(d["checked_utc"]).replace("Z", "+00:00"))
        in_force = d["in_force"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        return {"in_force": None, "detail": f"UNMEASURED: {FIREWALL_FILE} cannot be read ({type(e).__name__})"}
    if not isinstance(in_force, bool) or at.tzinfo is None:
        return {"in_force": None, "detail": f"UNMEASURED: {FIREWALL_FILE} is not in the check's form"}
    if now - at > FIREWALL_STALE:
        return {"in_force": None, "detail": f"UNMEASURED: the last check was {at.isoformat()}, stale", "checked_utc": at.isoformat()}
    return {"in_force": in_force, "detail": str(d.get("detail", ""))[:200], "checked_utc": at.isoformat()}


def epoch(deps) -> int:
    """ONCE: record the twin's epoch and seed its ledger (team lead 2026-11-25).

    The account may still hold the September positions (contract step 5). They are seeded under
    the slug `legacy`, which has no plan, so its target is zero and the first armed session's order
    list flattens them together with the books' openings: one list, one go. Refuses while any
    order rests (rule 2: a person cancels them, `cancel-open`), and refuses if the epoch exists."""
    from quantt.broker.ibkr import NotConnected, WrongAccount
    state = setup(deps)
    ep = state / EPOCH_FILE
    if ep.exists() or (state / "ledger.json").exists():
        print(f"REFUSED epoch: {ep if ep.exists() else state / 'ledger.json'} exists; the epoch is recorded "
              "once and never again", file=deps.out)
        return EXIT_REFUSED
    sent = sorted(d.name for d in state.iterdir() if d.is_dir() and (d / "STARTED").exists())
    if sent:
        print(f"REFUSED epoch: {sent} hold STARTED: a set has gone from this state directory, so an epoch "
              "now would seed the twin's own orders as legacy", file=deps.out)
        return EXIT_REFUSED
    client = deps.ibkr("read")
    try:
        client.connect()
    except (NotConnected, WrongAccount) as e:
        _gateway_down(deps, state, e)
        print(f"REFUSED epoch: {e}", file=deps.out)
        return EXIT_REFUSED
    try:
        oo = client.open_orders()
        pos = client.positions()
        s = client.account_summary()
    finally:
        client.disconnect()
    if oo:
        print(f"REFUSED epoch: {len(oo)} order(s) rest at IBKR; cancel them first (`cancel-open`)", file=deps.out)
        return EXIT_REFUSED
    led = ledger.empty()
    if pos:
        led["sleeves"][LEGACY] = {"shares": dict(pos), "cash": 0.0, "stale_sessions": 0}
    rec_ = {"written_utc": deps.utcnow(), "net_liquidation": s["net_liquidation"],
            "base_currency": s["base_currency"], "legacy_symbols": len(pos)}
    if not rec.create_exclusive(ep, rec_):
        print(f"REFUSED epoch: {ep} appeared meanwhile", file=deps.out)
        return EXIT_REFUSED
    rec.write_json_atomic(state / "ledger.json", led)
    print(f"EPOCH recorded: {len(pos)} position(s) seeded under {LEGACY!r} (flattened by the first session); "
          f"net liquidation {s['net_liquidation']:,.2f} {s['base_currency']}", file=deps.out)
    return 0


def approve(deps, *, session: dt.date, sha: str) -> int:
    """`<state>/<session>/APPROVED` naming the plan_sha the team lead read in `send --dry --session`
    (rule 1). The send for THAT session transmits only if it recomputes exactly this sha; no other
    session reads it. `session` is required, with no default (release check 3, 2026-11-26: the approval
    used to be written under today's date, so an approval read on Thursday for Friday armed nothing, and
    one written after midnight armed the wrong day). Refuses a past session and a day that does not
    trade. Sends nothing."""
    state = setup(deps)
    if not isinstance(session, dt.date):
        print("REFUSED approve: --session YYYY-MM-DD is required (the session the list is for)", file=deps.out)
        return EXIT_REFUSED
    today = deps.market.clock()["timestamp"].astimezone(gt.ET).date()
    if session < today:
        print(f"REFUSED approve: {session} is before today ({today}) in New York", file=deps.out)
        return EXIT_REFUSED
    row, _ = session_for(deps.market, session)
    if row is None:
        print(f"REFUSED approve: {session} is not a trading day", file=deps.out)
        return EXIT_REFUSED
    F = session
    day = rec.day_dir(state, F)
    if (day / "STARTED").exists():
        print(f"REFUSED approve: a set already STARTED for {F}", file=deps.out)
        return EXIT_REFUSED
    if not isinstance(sha, str) or len(sha) != 64:
        print("REFUSED approve: --sha must be the 64-character plan_sha that `send --dry` printed", file=deps.out)
        return EXIT_REFUSED
    rec.write_json_atomic(day / "APPROVED", {"plan_sha": sha, "session_date": F, "written_utc": deps.utcnow()})
    print(f"APPROVED {F} plan_sha {sha}: the send transmits only if it recomputes exactly this list", file=deps.out)
    return 0


def cancel_open(deps, *, confirm: int | None) -> int:
    """HUMAN-RUN (CLAUDE.md order-path rule 1: the team lead's go, the list shown first). Lists every
    open order on the account; with `--confirm N`, where N is the count just listed, cancels them all
    with `reqGlobalCancel()` (the archived lesson: `cancelOrder` fails across client ids, error
    10147; `reqGlobalCancel` cleared the 2026-07-31 stack). Refuses unless DRY_RUN is exactly "0",
    in staging, and from the freeze (close - 10 min) to the close, when NYSE cancels no MOC."""
    from quantt.broker.ibkr import NotConnected, WrongAccount
    env = deps.env
    state = setup(deps)
    act = confirm is not None
    if act:
        if env.get("DRY_RUN") != "0":
            print("REFUSED cancel-open: DRY_RUN is not exactly 0 (rule 4: it always wins)", file=deps.out)
            return EXIT_REFUSED
        if staging(env):
            print(f"REFUSED cancel-open: {config.ENV_STAGING} is set", file=deps.out)
            return EXIT_REFUSED
        now = deps.market.clock()["timestamp"].astimezone(gt.ET)
        row, _ = session_for(deps.market, now.date())
        if row is not None:
            t = config.times(config.close_et(now.date(), row["close"]))
            if t["freeze"] <= now < t["close"]:
                print(f"REFUSED cancel-open: {now:%H:%M} ET is inside the MOC freeze", file=deps.out)
                return EXIT_REFUSED
    client = deps.ibkr("trade" if act else "read")
    try:
        client.connect()
    except (NotConnected, WrongAccount) as e:
        print(f"REFUSED cancel-open: {e}", file=deps.out)
        return EXIT_REFUSED
    try:
        oo = client.open_orders()
        for o in oo:
            print(f"  open: {o['symbol']} {o['action']} {o['qty']:.0f} {o['order_type']} {o['status']} "
                  f"client {o['client_id']} permId {o['perm_id']}", file=deps.out)
        print(f"{len(oo)} open order(s)", file=deps.out)
        if not act:
            print("listed only; to cancel them all: DRY_RUN=0 ... cancel-open --confirm <that count>", file=deps.out)
            return 0
        if confirm != len(oo):
            print(f"REFUSED cancel-open: --confirm {confirm} is not the {len(oo)} listed now", file=deps.out)
            return EXIT_REFUSED
        if not oo:
            return 0
        client.global_cancel()
        rec.append_jsonl(state / "cancels.jsonl", {"at": deps.utcnow(), "cancelled": len(oo)})
        print(f"reqGlobalCancel sent for {len(oo)} order(s); run cancel-open again to see what remains",
              file=deps.out)
        return 0
    finally:
        client.disconnect()
