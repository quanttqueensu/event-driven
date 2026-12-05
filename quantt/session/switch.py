"""The switch: one book's `broker` setting, and everything a book that trades at IBKR reads instead of Alpaca.

WHY (team lead, 2026-11-25; results/ops/IBKR_PAPER_MOVE_2026-11-25.md §1, §4 and §7 step 11, on
branch ibkr-paper-plan-20261125; contract item B9). The three paper books move to one IBKR paper
account. The IBKR twin (`quantt/twin/`, contract B2, its own build) reads each book's saved
plan.json, nets the books per symbol, sends MOC to IBKR and books the fills to a ledger with ten
slugs: "cef", "c4" and "events/<sleeve-slug>" for the eight event sleeves. A book CUTS OVER after
one clean side-by-side session, on the team lead's ruling. From then on:
  * its DECIDE sizes from the twin's ledger, not from its Alpaca account: holdings are the
    ledger's shares for the book's slug(s), and equity is the book's capital plus its ledger
    P&L at the closes the decide already values on (`ledger.pnl`);
  * its Alpaca SEND refuses, naming why, and writes no STARTED: the twin sends;
  * its Alpaca VERIFY stands down and points at the twin's verify record;
  * its P&L of record (`<state>/eod_equity.csv`) is the ledger's value at the official close,
    from the twin's verify output, and the change of source is dated beside the file
    (SOURCES_FILE), so the series is never silently spliced.

THE SETTING (book json key `broker`; absent = Alpaca, every file byte for byte as before)
    "broker": {"name": "ibkr", "from": "YYYY-MM-DD", "_note": "..."}
  name         "ibkr", the only value built. Absent means Alpaca; there is no other spelling of
               Alpaca, so the REVERT is to delete the key.
  from         REQUIRED, an ISO date: the first SESSION the book trades at IBKR. The decide for
               that session (its evening before, or its morning backstop), its send, its verify
               and its EOD row are the first on IBKR; every earlier session runs exactly as
               without the key. NOT in the contract as written; it is here because the P&L of
               record must say on which date its source changed, and inferring that date from
               when a release happened to land would date the splice by accident (CLAUDE.md:
               no silent fallbacks). It also lets the key be set before the session it starts.
  capital_usd  REQUIRED for the events book, REFUSED for the core and C4. The core's and C4's
               capital is their frozen spec's `capital_usd`, the existing key that already sizes
               them (CLAUDE.md: the frozen spec is the only authority on a live parameter). The
               events book has no book-level capital key: each sleeve is sized from its own
               `capital_usd`, and the account's equity is only the base of `max_gross_x_equity`.
               Summing the sleeves' capitals (170,500 USD in the 2026-11-25 file) would RAISE
               that base above the account it replaces, so the team lead states the figure at
               the switch instead; there is no default.
  _...         notes, ignored.
Any other key or value raises, naming it.

WHAT A SWITCHED BOOK DOES NOT READ FROM ALPACA: its account (equity, buying power, margin,
shorting flag, account flags) and its positions, and, for the core and C4, its order history
and open orders. Those are Alpaca-account facts; the twin applies IBKR's at its own send
(buying power with 3% headroom, `reqAllOpenOrders`, the rule-2 guard; contract §4.1, §4.4).
What it still reads from Alpaca is MARKET DATA, which stays on Alpaca (contract §4.7): the clock,
the calendar, the asset flags (shortability can only drop a short, never add one), the events
book's daily bars, and corporate-action announcements.

THE TWIN'S RECORDS THIS MODULE READS, AND WHO OWNS THEM. The twin build owns every file in its
state directory. Holdings and cash are read ONLY through `quantt.twin.ledger_view`. Three
further facts come from the twin's per-session verify record, `<twin>/<D>/verify.json`, in the
format of the twin build's verify (branch ibkr-twin-build, read 2026-11-25): `session_date`,
`started`, `ledger_applied` (whether that session's fills are in the ledger), `slug_pnl` ({slug:
cash + shares x official close after booking, or null}) and `bookings` ([{slug, symbol, shares,
...}]), and `<twin>/<D>/STARTED`'s `written_utc`. The names the twin has quarantined are read
through `quantt.twin.quarantine.load` (`refuse_quarantined`). A field that is absent or of the wrong type
raises, naming the field and the file: if the twin build changes its format, a switched book
stops loudly, never sizes from a guess.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import math
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KEY = "broker"
IBKR = "ibkr"
NAMES = (IBKR,)
TWIN_STATE_ENV = "QUANTT_TWIN_STATE_DIR"
# The twin's own state directory is named `twin` (the twin build's config.STATE_DIR_NAME). Checked,
# because the events book's state directory holds a ledger.json in the SAME format: pointed there,
# a switched book would size from the events runner's own ledger without an error.
TWIN_STATE_DIR_NAME = "twin"
EVENTS_PREFIX = "events/"
BOOKS = ("cef", "c4", "events")
# Each book's settings file: the core's and C4's book json (quantt/session/run.py BOOKS, pinned by
# a test), and the events book's sleeves file (quantt/sleeves/run.py BOOK_PATH).
BOOK_FILES = {"cef": REPO / "ops" / "books" / "cef_discount_book.json",
              "c4": REPO / "ops" / "books" / "c4_families_book.json",
              "events": REPO / "ops" / "sleeves" / "events_sleeves.json"}
REFUSAL = "this book trades at IBKR"

# THE P&L OF RECORD'S SOURCES, beside eod_equity.csv (quantt/collect/collect.py step_eod_equity).
# The file's columns stay exactly the collector's EOD_COLUMNS, so every reader keeps working; which
# source each row came from, and the date each source began, are recorded here. Written only for a
# book that has switched at least once: for every other book the file does not exist.
SOURCES_FILE = "eod_equity_sources.json"
SOURCE_ALPACA = "alpaca_eod_history"
SOURCE_TWIN = "ibkr_twin_ledger"
LABELS = {
    SOURCE_ALPACA: "Alpaca end-of-day portfolio history of the book's paper account (equity, USD)",
    SOURCE_TWIN: ("the book's capital plus its IBKR twin ledger P&L at the primary exchange's official "
                  "close (the twin's verify.json slug_pnl for the book's slugs, USD); paper fills, "
                  "neither broker runs the auction"),
}
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class SwitchError(RuntimeError):
    """The switch's setting or a twin record cannot be used; the message names the file and field."""


@dataclasses.dataclass(frozen=True)
class Setting:
    name: str                       # "ibkr"
    start: dt.date                  # the key's `from`: the first session at IBKR
    capital_usd: float | None       # the events book's stated capital; None for the core and C4


# ------------------------------------------------------------------ the setting

def _date(v, what: str) -> dt.date:
    if not isinstance(v, str) or not _DAY.fullmatch(v):
        raise SwitchError(f"{what} is {v!r}, not an ISO date YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(v)
    except ValueError:
        raise SwitchError(f"{what} is {v!r}, not a calendar date") from None


def parse(doc: dict, *, book: str, where) -> Setting | None:
    """The book's `broker` setting from its parsed settings file `doc`, or None when the key is
    ABSENT (module docstring). Raises SwitchError naming the file and the key otherwise."""
    if not isinstance(doc, dict):
        raise SwitchError(f"{where}: the settings file is not one JSON object")
    if KEY not in doc:
        return None
    b = doc[KEY]
    if book not in BOOKS:
        raise SwitchError(f"{where}: {KEY} is set for book {book!r}, which has no twin slug; the "
                          f"switch is built for {list(BOOKS)}")
    if not isinstance(b, dict):
        raise SwitchError(f"{where}: {KEY} is {b!r}; it must be an object such as "
                          f'{{"name": "ibkr", "from": "YYYY-MM-DD"}}, or the key must be deleted '
                          f"(absent = Alpaca)")
    allowed = ("name", "from", "capital_usd")
    extra = sorted(k for k in b if not k.startswith("_") and k not in allowed)
    if extra:
        raise SwitchError(f"{where}: unknown key(s) {extra} in {KEY}; a typo here would leave a "
                          "setting off without saying so")
    if b.get("name") not in NAMES:
        raise SwitchError(f"{where}: {KEY}.name is {b.get('name')!r}; the only value built is "
                          f"{IBKR!r} (absent = Alpaca: delete the key to trade there)")
    if "from" not in b:
        raise SwitchError(f"{where}: {KEY}.from is missing: the first session at IBKR has no "
                          "default (the P&L of record must say when its source changed)")
    start = _date(b["from"], f"{where}: {KEY}.from")
    # The first session at IBKR must be a session (the installers refuse the same; RUNBOOK 8.16).
    # ops/schedule/nyse_calendar.py, the rule-based calendar the runner's asof_for already checks
    # against Alpaca's.
    from ops.schedule.nyse_calendar import is_trading_day
    if not is_trading_day(start):
        raise SwitchError(f"{where}: {KEY}.from {start} is not an NYSE trading session "
                          "(ops/schedule/nyse_calendar.py): the first session at IBKR must be one")
    cap = b.get("capital_usd")
    if book == "events":
        if cap is None:
            raise SwitchError(f"{where}: {KEY}.capital_usd is missing: the events book has no "
                              "book-level capital key, and its equity for sizing is that capital "
                              "plus its ledger P&L; the team lead states it at the switch")
        if isinstance(cap, bool) or not isinstance(cap, (int, float)) or not math.isfinite(cap) \
                or cap <= 0:
            raise SwitchError(f"{where}: {KEY}.capital_usd {cap!r} is not a finite number > 0")
        cap = float(cap)
    elif "capital_usd" in b:
        raise SwitchError(f"{where}: {KEY}.capital_usd is set for book {book!r}, whose capital is "
                          "its frozen spec's capital_usd; one number has one authority")
    return Setting(name=IBKR, start=start, capital_usd=cap)


def setting_for(book: str, path=None) -> Setting | None:
    """`parse` of the book's settings file (BOOK_FILES[book], or `path`)."""
    p = Path(path) if path is not None else BOOK_FILES[book]
    try:
        doc = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise SwitchError(f"{p} could not be read: {type(e).__name__}: {e}") from None
    return parse(doc, book=book, where=p)


def active(setting: Setting | None, session_date: dt.date) -> bool:
    """Whether `session_date` is a session the book trades at IBKR."""
    return setting is not None and session_date >= setting.start


def record(setting: Setting, session_date: dt.date) -> dict:
    """The setting as plan.json, send.json and the run records carry it."""
    out = {"name": setting.name, "from": setting.start, "session_date": session_date,
           "note": f"{REFUSAL}: the IBKR twin (quantt/twin) sends this book's orders, as MOC, from "
                   f"its saved plan; nothing is sent from Alpaca for it"}
    if setting.capital_usd is not None:
        out["capital_usd"] = setting.capital_usd
    return out


def twin_state_dir(env) -> Path:
    """QUANTT_TWIN_STATE_DIR: required, an existing directory named `twin`, no default."""
    v = env.get(TWIN_STATE_ENV, "")
    if not v:
        raise SwitchError(f"{TWIN_STATE_ENV} is not set: a book that trades at IBKR reads the "
                          "twin's state directory, and there is no default")
    p = Path(v).expanduser()
    if not p.is_dir():
        raise SwitchError(f"{TWIN_STATE_ENV}={v} is not an existing directory")
    if p.name != TWIN_STATE_DIR_NAME:
        raise SwitchError(f"{TWIN_STATE_ENV}={v}: the twin's state directory is named "
                          f"{TWIN_STATE_DIR_NAME!r} (a book's own state directory can hold a "
                          "ledger.json in the same format, which is not the twin's)")
    return p


# ------------------------------------------------------------------ the ledger

def is_book_slug(book: str, slug: str) -> bool:
    if book in ("cef", "c4"):
        return slug == book
    if book == "events":
        return slug.startswith(EVENTS_PREFIX) and len(slug) > len(EVENTS_PREFIX)
    raise SwitchError(f"book {book!r} has no twin slug")


def book_view(view: dict, book: str) -> dict:
    """The book's own rows of `quantt.twin.ledger_view(...)`. Raises when it has none: the twin has
    never booked the book, and a book switches only after a side-by-side session."""
    mine = {s: r for s, r in sorted(view.items()) if is_book_slug(book, s)}
    if not mine:
        raise SwitchError(f"the twin's ledger has no row for book {book!r} (slugs {sorted(view)}): "
                          "it has never booked this book, so there is nothing to size from")
    return mine


def holdings(bview: dict) -> dict:
    """{symbol: signed whole shares}: the sum of the book's slugs, zeros left out."""
    tot: dict = {}
    for r in bview.values():
        for s, q in r["shares"].items():
            tot[s] = tot.get(s, 0) + q
    return {s: q for s, q in sorted(tot.items()) if q}


def sleeve_shares(bview: dict) -> dict:
    """{events sleeve slug (no prefix): {symbol: shares}}, for the events runner's own tables."""
    return {s[len(EVENTS_PREFIX):]: dict(r["shares"]) for s, r in bview.items()}


def refuse_quarantined(twin_state: Path, book: str, view: dict) -> None:
    """Raises (SwitchError), naming the names, when the book answers for a name the twin has
    quarantined (`<twin>/quarantine.json`, read through `quantt.twin.quarantine.load`): one of its
    slugs in `view` (the whole `quantt.twin.ledger_view`) holds the name, or another party of the
    corporate action that explains it, or no slug answers for the name at all
    (`quantt.twin.quarantine.affected`).

    WHY (release checks of f6c4a01 and bdf576c, 2026-12-04). The twin books a session around a
    quarantined name and leaves the ledger as it was in that name. After a split or a merger ratio
    the ledger's count is not what IBKR holds; after a spin-off the parent's close has dropped by
    the child's value and the child is in no slug. Either way `ledger_equity` is wrong, and every
    other target of the book would be sized on it, every session until a person settles the name.
    Before the quarantine the session stayed unbooked and `booked_through` refused for every
    book; now only the books that answer for the name refuse, and the twin's send holds them too
    (quantt/twin/run.py). A quarantine file that cannot be read refuses, as the twin's send does."""
    from quantt.twin import quarantine
    try:
        q = quarantine.load(twin_state)
        by_slug, orphans = quarantine.affected(view, q)
    except quarantine.QuarantineError as e:
        raise SwitchError(f"the twin's quarantine file cannot be read ({e}): this book is not decided "
                          "until it can") from None
    if orphans:
        raise SwitchError(f"the twin has quarantined {', '.join(orphans)}, which no slug of its ledger holds, "
                          "nor a party of a corporate action that explains it: which book it belongs to is "
                          f"unknown, so book {book!r} is not sized on the ledger until the name is released or "
                          "a person settles it (docs/RUNBOOK.md 9.7)")
    mine = {}
    for slug, names in by_slug.items():
        if is_book_slug(book, slug):
            for n in names:
                mine.setdefault(n, []).append(slug)
    if mine:
        names = "; ".join(f"{n} (since {q[n]['since']}, through {', '.join(v)})" for n, v in sorted(mine.items()))
        raise SwitchError(f"book {book!r} holds a name the twin has quarantined, or a party of the corporate "
                          f"action that explains it: {names}. The ledger values it on counts and closes "
                          "that no longer belong together, so this book is not sized on it until the name is "
                          "released or a person settles it (docs/RUNBOOK.md 9.7)")


def ledger_equity(capital: float, bview: dict, marks: dict) -> dict:
    """The book's equity for sizing: `capital` plus its slugs' ledger P&L at `marks`
    (`quantt.sleeves.ledger.pnl`: cash + shares x mark). Raises, naming the symbol, when a held
    name has no mark. `marks` are the closes the decide already values the book on."""
    from quantt.sleeves import ledger
    if isinstance(capital, bool) or not isinstance(capital, (int, float)) or not math.isfinite(capital) \
            or capital <= 0:
        raise SwitchError(f"the book's capital {capital!r} is not a finite number > 0")
    by = ledger.pnl({"sleeves": bview}, marks)
    pnl = sum(by.values())
    return {"equity": float(capital) + pnl, "capital_usd": float(capital), "ledger_pnl_usd": pnl,
            "by_slug": by}


# ------------------------------------------------------------------ the twin's verify records

def verify_path(twin_state: Path, day: dt.date) -> Path:
    return Path(twin_state) / day.isoformat() / "verify.json"


def read_verify(twin_state: Path, day: dt.date) -> dict | None:
    """The twin's verify record for `day`, or None when it is not written. Raises when it exists
    and cannot be read, or is another session's."""
    p = verify_path(twin_state, day)
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise SwitchError(f"{p} could not be read: {type(e).__name__}: {e}") from None
    if not isinstance(d, dict):
        raise SwitchError(f"{p} is not a JSON object")
    if d.get("session_date") != day.isoformat():
        raise SwitchError(f"{p} is for session {d.get('session_date')!r}, not {day}")
    return d


def _flag(d: dict, key: str, p) -> bool:
    if type(d.get(key)) is not bool:
        raise SwitchError(f"{p}: {key} is {d.get(key)!r}, not true or false")
    return d[key]


def booked_through(twin_state: Path, asof: dt.date) -> dict:
    """Refuses (SwitchError) unless the twin's ledger holds every fill of every session up to and
    including the as-of.

    The decide for session F sizes on the as-of D's holdings. The twin books a session at its
    verify (17:45 ET on that day). So:
      * D's own record must exist and say either that D's set was booked (`ledger_applied`) or
        that no set went (`started` false: nothing to book);
      * EVERY earlier session in which a set went (`<twin>/<d>/STARTED` exists, d <= D) must be
        booked too (`ledger_applied` in its record). One that went and was not booked, D-1 say,
        leaves its fills out of the ledger even when D's own record reads booked: the events
        runner's `_unbooked_sessions` rule, applied to the twin's sessions (independent review,
        2026-11-26). The scan covers the twin's whole history, every book's sessions, because the
        ledger's invariant is account-wide.
    Any other state means the ledger may lack fills: a plan sized on it would be sized on shares
    the book may not hold. The next slot retries; a person repairs a failed booking (the twin's
    runbook)."""
    root = Path(twin_state)
    p = verify_path(root, asof)
    d = read_verify(root, asof)
    if d is None:
        raise SwitchError(f"the twin's verify record for the as-of session {asof} is not at {p}: "
                          "its ledger may not hold that session's fills, so this book is not "
                          "decided on it (the twin verifies at 17:45 ET; a later slot retries)")
    unbooked = []
    for x in sorted(y for y in root.iterdir() if y.is_dir() and _DAY.fullmatch(y.name)
                    and y.name <= asof.isoformat() and (y / "STARTED").exists()):
        day = dt.date.fromisoformat(x.name)
        v = read_verify(root, day)
        if v is None or not _flag(v, "ledger_applied", verify_path(root, day)):
            unbooked.append(x.name)
    if unbooked:
        raise SwitchError(f"the twin sent a set on {unbooked} and its ledger does not hold it (no "
                          f"verify record, or one that did not book): the ledger lacks those "
                          f"sessions' fills, so this book is not decided on it until the twin's "
                          f"ledger is repaired")
    if _flag(d, "ledger_applied", p):
        return {"asof": asof, "record": str(p), "state": "booked"}
    if not _flag(d, "started", p):
        return {"asof": asof, "record": str(p), "state": "no set went: nothing to book"}
    raise SwitchError(f"{p}: a set went for {asof} and the twin did NOT book it "
                      f"({str(d.get('reason'))[:300]!r}); the ledger lacks that session's fills, so "
                      "this book is not decided on it until the twin's ledger is repaired")


def closed_orders(twin_state: Path, book: str) -> list:
    """The twin's bookings of the book's slugs, in the shape of a closed-order history
    (`corp_actions.held_since` reads symbol, filled_qty, submitted_at), one row per booking,
    stamped with that session's STARTED time. The twin build's own `slug_history` does the same
    for its send; this is the decide's copy, from the same records (module docstring)."""
    out = []
    root = Path(twin_state)
    for d in sorted(x for x in root.iterdir() if x.is_dir() and _DAY.fullmatch(x.name)):
        day = dt.date.fromisoformat(d.name)
        v = read_verify(root, day)
        if v is None or not _flag(v, "ledger_applied", verify_path(root, day)):
            continue
        st = d / "STARTED"
        if not st.exists():
            raise SwitchError(f"{verify_path(root, day)} says its set was booked and {st} is missing")
        at = json.loads(st.read_text()).get("written_utc")
        if not isinstance(at, str):
            raise SwitchError(f"{st}: written_utc is {at!r}")
        books = v.get("bookings")
        if not isinstance(books, list):
            raise SwitchError(f"{verify_path(root, day)}: bookings is {books!r}, not a list")
        for b in books:
            if not isinstance(b, dict) or not isinstance(b.get("slug"), str) \
                    or not isinstance(b.get("symbol"), str) or type(b.get("shares")) is not int:
                raise SwitchError(f"{verify_path(root, day)}: booking {b!r} is not slug/symbol/shares")
            if is_book_slug(book, b["slug"]) and b["shares"]:
                out.append({"client_order_id": f"twin-{d.name}-{b['symbol']}", "symbol": b["symbol"],
                            "filled_qty": str(abs(b["shares"])), "submitted_at": at})
    return out


def slug_pnl(v: dict, book: str, where) -> dict:
    """{slug: P&L} for the book's slugs in a twin verify record's `slug_pnl`. Raises when the
    field is absent or a value is not a finite number (null: a held symbol had no close)."""
    sp = v.get("slug_pnl")
    if not isinstance(sp, dict):
        raise SwitchError(f"{where}: slug_pnl is {sp!r}; the twin records the ledger's value at "
                          "the official close only there")
    out = {}
    for s, x in sorted(sp.items()):
        if not is_book_slug(book, s):
            continue
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
            raise SwitchError(f"{where}: slug_pnl[{s!r}] is {x!r}: a held symbol had no official "
                              "close, so the slug's value that day is not known")
        out[s] = float(x)
    return out


def eod_point(twin_state: Path, day: dt.date, book: str, capital: float) -> dict:
    """The book's EOD equity on `day` from the twin's verify: capital + the book's slug_pnl.
    Raises SwitchError naming what is missing (no record yet, no slug_pnl, no row for the book)."""
    p = verify_path(twin_state, day)
    v = read_verify(twin_state, day)
    if v is None:
        raise SwitchError(f"the twin's verify record for {day} is not at {p} yet")
    pnl = slug_pnl(v, book, p)
    if not pnl:
        raise SwitchError(f"{p}: slug_pnl has no slug of book {book!r}")
    return {"equity": float(capital) + sum(pnl.values()), "pnl": sum(pnl.values()),
            "slugs": sorted(pnl), "record": str(p)}


# ------------------------------------------------------------------ the sources of the record

def sources_path(state: Path) -> Path:
    return Path(state) / SOURCES_FILE


def read_sources(state: Path) -> list | None:
    """The segments of `<state>/eod_equity_sources.json`, oldest first, or None when the file is
    absent (the book has never switched). Each is {source, label, first, last}; `last` None is
    the open segment, which only the newest may be. Raises on anything else."""
    p = sources_path(state)
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise SwitchError(f"{p} could not be read: {type(e).__name__}: {e}") from None
    segs = d.get("segments") if isinstance(d, dict) else None
    if not isinstance(segs, list) or not segs:
        raise SwitchError(f"{p} has no segments list")
    out, prev_last = [], None
    for i, s in enumerate(segs):
        if not isinstance(s, dict) or s.get("source") not in LABELS:
            raise SwitchError(f"{p}: segment {i} has source {s.get('source') if isinstance(s, dict) else s!r}")
        first = _date(s.get("first"), f"{p}: segment {i} first")
        last = None if s.get("last") is None else _date(s.get("last"), f"{p}: segment {i} last")
        if last is not None and last < first:
            raise SwitchError(f"{p}: segment {i} ends {last}, before it starts {first}")
        if last is None and i != len(segs) - 1:
            raise SwitchError(f"{p}: segment {i} is open and is not the newest")
        if prev_last is not None and first <= prev_last:
            raise SwitchError(f"{p}: segment {i} starts {first}, not after the last one's end {prev_last}")
        if i and out[-1]["last"] is None:
            raise SwitchError(f"{p}: segment {i - 1} is open and another follows it")
        out.append({**s, "first": first, "last": last})
        prev_last = last
    return out


def write_sources(state: Path, segments: list, *, note: str) -> None:
    """The whole file, atomically (quantt.session.records.write_json_atomic)."""
    from quantt.session import records as rec
    rec.write_json_atomic(sources_path(state), {
        "file": "eod_equity.csv", "segments": segments,
        "_note": note})


def book_traded(v: dict, book: str, where) -> bool:
    """Whether the twin's verify record `v` booked any share for the book's slugs: a session the
    book traded at IBKR (the twin's `bookings`, fill or cross). False when no set went or nothing
    of the book's was booked; raises on a record that booked and carries no bookings list."""
    if not (v.get("ledger_applied") is True):
        return False
    books = v.get("bookings")
    if not isinstance(books, list):
        raise SwitchError(f"{where}: bookings is {books!r}, not a list")
    return any(isinstance(b, dict) and isinstance(b.get("slug"), str) and is_book_slug(book, b["slug"])
               and type(b.get("shares")) is int and b["shares"] != 0 for b in books)


def at_ibkr_since(state: Path) -> dt.date | None:
    """The first date of the OPEN ledger segment of `<state>/eod_equity_sources.json`: the
    session from which this book's record is the twin's, read from the record itself (the
    collector wrote it). None when the book never switched or is back on Alpaca. For the report
    readers (scripts/ops/risk_daily.py, scripts/ops/pnl_report.py), which must not read the
    book's Alpaca account as the book's after it."""
    segs = read_sources(state)
    if not segs or segs[-1]["source"] != SOURCE_TWIN or segs[-1]["last"] is not None:
        return None
    return segs[-1]["first"]


def revert_barrier(state: Path, session_date: dt.date) -> str | None:
    """Why an Alpaca SEND must not go for this book, read from its OWN record, or None.

    THE REVERT BARRIER (independent review, 2026-11-26). The Alpaca send of a switched book stands
    down because its key is set. A release WITHOUT the key reaching a book that still trades at
    IBKR (a mistaken release, or a revert landed before the twin let the book go) would decide on
    Alpaca and send there, while the twin also trades it: the book twice, across two brokers
    (CLAUDE.md order-path rule 2). So both runners' Alpaca sends also refuse while the book's state
    shows an OPEN ledger segment in eod_equity_sources.json (`at_ibkr_since`), whatever key the
    running code carries. The collector closes that segment on the first data day it runs without
    the key ONLY when the team lead's revert record says so (REVERT_FILE, `write_revert`), and
    the barrier lifts for a session after the record's last IBKR session, never by itself: a
    release without the key and without the record leaves the book refused at Alpaca for as long
    as it takes a person to notice (the final check of 2026-11-26: a barrier the collector lifted
    on its own protected one session at most). A sources file or a revert record that cannot be
    read refuses too, naming why: an unreadable record is not one that says Alpaca. None, and
    nothing changes, for every book that never switched (no file)."""
    try:
        since = at_ibkr_since(state)
        rv = read_revert(state, since) if since is not None else None
    except SwitchError as e:
        return (f"the book's record of where it trades cannot be read ({e}); nothing is sent from "
                f"Alpaca until it can")
    if since is None:
        return None
    if rv is not None and session_date > rv["last_ibkr_session"]:
        return None                       # the team lead's revert: the book is back on Alpaca
    return (f"the book's own record says it trades at IBKR since {since} ({sources_path(state)}: an "
            f"open ledger segment), whatever this code's book settings say; nothing is sent from "
            f"Alpaca for {session_date} until the team lead's revert record "
            f"({Path(state) / REVERT_FILE}) names a last IBKR session before it "
            f"(python3 -m quantt.session.switch revert; docs/RUNBOOK.md 8.16)")


# THE REVERT RECORD (the final check, 2026-11-26). An open ledger segment is closed only by this
# record, which the team lead writes with the human-run helper below; the collector never closes
# one by itself, and the Alpaca sends refuse until it exists (`revert_barrier`).
REVERT_FILE = "REVERT_FROM_IBKR.json"


def read_revert(state: Path, segment_first: dt.date) -> dict | None:
    """The revert record for the ledger segment that began `segment_first`, or None when there is
    none. A record for another segment (an earlier switch) is None, not this one's. Raises on a
    record that cannot be read. Its fields: book, segment_first, last_ibkr_session, reason,
    written_utc."""
    p = Path(state) / REVERT_FILE
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise SwitchError(f"{p} could not be read: {type(e).__name__}: {e}") from None
    if not isinstance(d, dict):
        raise SwitchError(f"{p} is not a JSON object")
    first = _date(d.get("segment_first"), f"{p}: segment_first")
    if first != segment_first:
        return None
    last = _date(d.get("last_ibkr_session"), f"{p}: last_ibkr_session")
    if last < first:
        raise SwitchError(f"{p}: last_ibkr_session {last} is before the segment began {first}")
    if not isinstance(d.get("reason"), str) or not d["reason"].strip():
        raise SwitchError(f"{p}: no reason")
    return {**d, "segment_first": first, "last_ibkr_session": last}


def write_revert(state: Path, twin_state: Path, book: str, last: dt.date, reason: str,
                 now_utc: dt.datetime) -> dict:
    """HUMAN-RUN (the team lead's, docs/RUNBOOK.md 8.16): record that `book` is back on Alpaca
    after its last IBKR session `last`. Refuses, writing nothing, unless every one holds:
      * the book's state shows an open ledger segment that began on or before `last`;
      * `last` is an NYSE trading session;
      * the twin's ledger holds NO share for the book's slugs (the twin has let the book go: an
        Alpaca send beside a twin still holding it is the book twice across two brokers);
      * the twin has no STARTED for a session after `last` (no set went for it at IBKR after it);
      * no record for this segment exists already, and `reason` is not empty.
    Writes `<state>/REVERT_FROM_IBKR.json`, exclusively. It reads the twin's files and writes
    nothing else; it sends nothing."""
    from ops.schedule.nyse_calendar import is_trading_day
    from quantt.session import records as rec
    from quantt.twin import ledger_view
    tw = Path(twin_state)
    # The same guard as twin_state_dir: a book's own state directory can hold a ledger.json in the
    # same format (the events book's does, with unprefixed slugs), so a wrong --twin would pass the
    # holdings check below vacuously (review of 660b62f).
    if not tw.is_dir() or tw.name != TWIN_STATE_DIR_NAME:
        raise SwitchError(f"--twin {twin_state}: the twin's state directory is an existing directory "
                          f"named {TWIN_STATE_DIR_NAME!r}")
    since = at_ibkr_since(state)
    if since is None:
        raise SwitchError(f"{sources_path(state)} shows no open ledger segment: the book is not at IBKR")
    if not is_trading_day(last):
        raise SwitchError(f"{last} is not an NYSE trading session")
    if last < since:
        raise SwitchError(f"{last} is before the ledger segment began, {since}")
    if read_revert(state, since) is not None:
        raise SwitchError(f"{Path(state) / REVERT_FILE} already records this segment's revert")
    if not reason or not reason.strip():
        raise SwitchError("a reason is required")
    held = sorted(s for s, r in ledger_view(twin_state).items() if is_book_slug(book, s) and r["shares"])
    if held:
        raise SwitchError(f"the twin's ledger still holds shares for {held}: flatten the "
                          f"book at IBKR (the twin's procedure) before it goes back to Alpaca")
    later = sorted(x.name for x in Path(twin_state).iterdir() if x.is_dir() and _DAY.fullmatch(x.name)
                   and x.name > last.isoformat() and (x / "STARTED").exists())
    if later:
        raise SwitchError(f"the twin sent a set on {later}, after {last}: the last IBKR session is "
                          f"not {last}")
    out = {"book": book, "segment_first": since, "last_ibkr_session": last, "reason": reason.strip(),
           "written_utc": now_utc}
    if not rec.create_exclusive(Path(state) / REVERT_FILE, out):
        raise SwitchError(f"{Path(state) / REVERT_FILE} appeared while this ran")
    return out


def main(argv=None) -> int:
    """`python3 -m quantt.session.switch revert --book B --state DIR --twin DIR --last YYYY-MM-DD
    --reason TEXT`: the team lead's revert record (write_revert). Exit 0 written, 2 refused."""
    import argparse
    import sys
    ap = argparse.ArgumentParser(prog="python3 -m quantt.session.switch",
                                 description="Record that a book switched to IBKR is back on Alpaca.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("revert", help="write <state>/REVERT_FROM_IBKR.json (human-run)")
    r.add_argument("--book", required=True, choices=BOOKS)
    r.add_argument("--state", required=True, type=Path, help="the book's state directory")
    r.add_argument("--twin", required=True, type=Path, help="the twin's state directory")
    r.add_argument("--last", required=True, type=dt.date.fromisoformat, help="the last IBKR session")
    r.add_argument("--reason", required=True)
    a = ap.parse_args(argv)
    try:
        out = write_revert(a.state, a.twin, a.book, a.last, a.reason, dt.datetime.now(dt.timezone.utc))
    except (SwitchError, FileNotFoundError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    print(f"written {a.state / REVERT_FILE}: {out['book']} back on Alpaca after {out['last_ibkr_session']}")
    return 0


def twin_traded_sessions(state: Path, asof: dt.date) -> list:
    """The sessions on or before `asof` the book traded at IBKR, as the collector recorded them in
    every ledger segment (`traded_sessions`). Raises on a ledger segment without the list."""
    out = []
    for s in read_sources(state) or []:
        if s["source"] != SOURCE_TWIN:
            continue
        t = s.get("traded_sessions")
        if not isinstance(t, list):
            raise SwitchError(f"{sources_path(state)}: the ledger segment from {s['first']} has no "
                              "traded_sessions list")
        out += [x for x in t if isinstance(x, str) and x <= asof.isoformat()]
    return sorted(out)


def segment_of(segments: list, d: dt.date) -> dict | None:
    """The segment whose dates include `d`, or None when `d` is in none of them."""
    for s in segments:
        if s["first"] <= d and (s["last"] is None or d <= s["last"]):
            return s
    return None


if __name__ == "__main__":
    raise SystemExit(main())
