"""`ops/sleeves/events_sleeves.json`: which shadow books trade on paper, with how much, inside which limits.

Every key is REQUIRED and checked. A missing or mistyped key raises, naming it: a default
here would be a limit nobody chose (CLAUDE.md, no silent fallbacks). Keys starting with `_`
are notes and are ignored.

  book                 the Alpaca paper account's name: keys ALPACA_<BOOK>_KEY_ID / _SECRET_KEY,
                       client order ids `<book>-<YYYYMMDD>-<SYMBOL>-1`.
  sleeves              [{slug, family, full_capital_usd, backtest_vol_annual, capital_usd,
                       enabled}, and optionally modelled_fill_cost_bp]. `slug` is a
                       shadow book's; its weights are fractions of `capital_usd` here (the
                       shadow file's own notional is ignored). `enabled: false` with shares
                       still in the ledger means FLATTEN that sleeve; to stop it without
                       trading, halt the book.
                       `capital_usd` is what the runner TRADES: the sleeve's current stage on
                       the ladder. `full_capital_usd` is its full size and `family` the idea
                       it is a variant of (team lead, 2026-11-18: equal risk per family, a
                       family's variants splitting its share). The runner sizes nothing from
                       those two; they are here so the file says by itself which stage a
                       sleeve is at, and `quantt/sleeves/promote.py` (read-only) checks that
                       `capital_usd` is `full_capital_usd` x a ladder stage. Until 2026-11-18
                       the full sizes lived only in the prose of `_note_sleeves`, where no
                       program could check a stage against them.
                       `backtest_vol_annual` is the sleeve's gross backtest volatility a year,
                       as a fraction (0.042 = 4.2%): the sigma of the ladder's 60-session test
                       (team lead, 2026-11-18, "Each sleeve's backtest vol"). REQUIRED.
                       `modelled_fill_cost_bp` is the ONE OPTIONAL KEY in this file: the fill
                       cost the model assumes, in basis points per dollar traded, for the
                       ladder's 20-session test ("Paper within 2x modelled gap"). It is
                       optional because no such figure exists yet: the shadow engine fills at
                       the close at no cost, and the team lead sets each one. Absent means
                       "not set", and promote.py then reports that test UNMEASURED; it is
                       never read as zero. The runner reads neither key.
                       `promotion_waived` is the other optional key, and may only be `true`:
                       the team lead has waived the ten-clean-session promotion rule for this
                       sleeve (2026-11-19, for the seven sleeves then listed). promote.py then
                       says so in place of the edit `enabled: false`. Absent means the rule
                       applies; `false` is refused, so a waiver is never withdrawn by a value
                       that reads like a default. The runner does not read it: it trades
                       every enabled sleeve at `capital_usd`, waiver or not.
  min_order_usd        a net order smaller than this is not sent (re-sizing noise).
  max_gross_x_equity   the book's gross after the plan, as a multiple of account equity;
                       above it every sleeve's target is scaled by one factor.
  max_name_usd         the largest net position in one symbol; above it the plan is refused,
                       naming the symbol.
  max_stale_sessions   a sleeve with no usable decision holds its shares for this many
                       sessions, then is flattened.
  max_orders           the most orders one session may send; above it the plan is refused
                       (the send window fits about a hundred; docs/RUNNER.md).
  execution            {mode: "late_market", window_minutes_before_close: [a, b]}: the paper
                       exception of 2026-09-29 (CLAUDE.md order-path rule 3). No other mode is
                       built here. Optionally `bp_shortfall`, the core book's key of the same
                       name (team lead 2026-10-07 for the core; 2026-11-25 for this book, "1.8x
                       + send scales to buying power"): ABSENT or "refuse" is the send as before
                       (a set short of Alpaca's buying power is refused whole); "scale" fits the
                       day's OPENING orders to the buying power read at SEND and sends the
                       closing ones in full (`quantt/sleeves/fit.py`). Any other value, or any
                       other key in the block, raises.
                       `bp_fit_fraction`, REQUIRED with "scale" (team lead 2026-11-25, "Keep 3%
                       spare": 0.97): the share of the live buying power the fit sizes the
                       openings to, 0 < x <= 1. There is no default: a spare nobody chose is a
                       limit nobody chose. With "refuse" or no `bp_shortfall` it is not read,
                       so reverting by deleting `bp_shortfall` alone is safe.
  broker               OPTIONAL, the one key that is (contract B9): {"name": "ibkr", "from":
                       "YYYY-MM-DD", "capital_usd": dollars, "_note": ...}. ABSENT = Alpaca, the
                       runner exactly as before. From `from` the book trades at IBKR: PLAN sizes
                       from the twin's ledger, SEND and VERIFY stand down. Checked by
                       quantt/session/switch.py `parse` (OPTIONAL below), not here.
  crash_budget         OPTIONAL: {mode, sleeves, limit_frac, book_usd, other_loss_usd, sleeve_loss, table}, every
                       key required, none defaulted (quantt/sleeves/crash_budget.py says what each means). ABSENT =
                       no budget, the runner exactly as before. mode "record" writes the figures to plan.json and
                       changes no order; "apply" cuts the named sleeves' new buys.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

REQUIRED = ("book", "sleeves", "min_order_usd", "max_gross_x_equity", "max_name_usd",
            "max_stale_sessions", "max_orders", "execution")
# `broker` (contract B9, the switch to IBKR): the ONE optional top-level key. Absent = Alpaca,
# the runner exactly as before. It is accepted here and CHECKED by quantt/session/switch.py
# `parse`, which the runner (quantt/sleeves/run.py `_broker`) and the collector call on this same
# file: this module may import nothing but the standard library (test_promote's AST test), and
# one parser for the key keeps the three readers from disagreeing. Not a field of `Config`: no
# number here sizes from it, and promote.py never reads it.
OPTIONAL = ("broker", "crash_budget")
CRASH_BUDGET_KEYS = ("mode", "sleeves", "limit_frac", "book_usd", "other_loss_usd", "sleeve_loss", "table")
CRASH_BUDGET_MODES = ("record", "apply")
SLEEVE_KEYS = ("slug", "family", "full_capital_usd", "backtest_vol_annual", "capital_usd", "enabled")
OPTIONAL_SLEEVE_KEYS = ("modelled_fill_cost_bp", "promotion_waived")   # absent = not set; see the docstring
# execution.bp_shortfall, as the core book's json spells it (quantt/session/run.py execution_for).
BP_SHORTFALL = ("refuse", "scale")


class ConfigError(ValueError):
    """The sleeves book file cannot be used; the message names the file and the key."""


def _waived(path, i: int, s: dict) -> bool:
    """`promotion_waived`: absent -> False; present -> must be exactly true."""
    if "promotion_waived" not in s:
        return False
    if s["promotion_waived"] is not True:
        raise ConfigError(f"{path}: sleeves[{i}].promotion_waived is {s['promotion_waived']!r}; it may only be "
                          f"true (the team lead's waiver of the ten-session rule). Delete the key to apply the rule")
    return True


@dataclass(frozen=True)
class Sleeve:
    slug: str
    capital_usd: float        # what the runner trades: the current ladder stage
    enabled: bool
    full_capital_usd: float   # the sleeve's full size; read by promote.py, never by the runner
    family: str               # the idea this sleeve is a variant of; read by reports only
    backtest_vol_annual: float            # a fraction a year; the ladder's sigma; reports only
    modelled_fill_cost_bp: float | None   # None = the key is absent (not set); reports only
    promotion_waived: bool = False        # True only when the key is present and true; reports only


@dataclass(frozen=True)
class CrashBudget:
    mode: str                 # "record": write the figures only; "apply": cut the buys
    sleeves: tuple            # the slugs whose new buys are cut
    limit_frac: float         # the largest loss allowed in the week, as a fraction of book_usd
    book_usd: float           # the whole paper book: Core, C4 and this one
    other_loss_usd: float     # what this book's other sleeves lose in the week
    sleeve_loss: float        # what a dollar of the budgeted sleeves loses in the week
    table: str                # a file beside the book file: each Core and C4 fund's return in the week


@dataclass(frozen=True)
class Config:
    book: str
    sleeves: tuple            # of Sleeve, in file order
    min_order_usd: float
    max_gross_x_equity: float
    max_name_usd: float
    max_stale_sessions: int
    max_orders: int
    window_minutes_before_close: tuple   # (first, last), e.g. (8, 2)
    bp_shortfall: str = "refuse"         # execution.bp_shortfall; absent = "refuse", today's send
    bp_fit_fraction: float | None = None  # execution.bp_fit_fraction; required with "scale"
    crash_budget: CrashBudget | None = None    # absent = no budget

    def sleeve(self, slug: str) -> Sleeve:
        for s in self.sleeves:
            if s.slug == slug:
                return s
        raise ConfigError(f"sleeve {slug!r} is not in the book file")

    @property
    def slugs(self) -> tuple:
        return tuple(s.slug for s in self.sleeves)


def _num(path, key, v, *, positive=True) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or (v <= 0 if positive else v < 0):
        raise ConfigError(f"{path}: {key} must be a finite number {'> 0' if positive else '>= 0'}, got {v!r}")
    return float(v)


def _int(path, key, v) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
        raise ConfigError(f"{path}: {key} must be a positive whole number, got {v!r}")
    return v


def _crash_budget(path, raw: dict, slugs: set) -> CrashBudget | None:
    """The `crash_budget` block, or None when the key is absent. Raises on a missing or unknown key."""
    if "crash_budget" not in raw:
        return None
    b = raw["crash_budget"]
    keys = {k for k in b if not k.startswith("_")} if isinstance(b, dict) else None
    if keys != set(CRASH_BUDGET_KEYS):
        raise ConfigError(f"{path}: crash_budget must have exactly the keys {list(CRASH_BUDGET_KEYS)}, or the key be deleted")
    if b["mode"] not in CRASH_BUDGET_MODES:
        raise ConfigError(f"{path}: crash_budget.mode {b['mode']!r} is not one of {list(CRASH_BUDGET_MODES)}")
    sl = b["sleeves"]
    if not isinstance(sl, list) or not sl or len(set(map(str, sl))) != len(sl) or not all(x in slugs for x in sl):
        raise ConfigError(f"{path}: crash_budget.sleeves {sl!r} must name sleeves of this file, once each")
    for k in ("limit_frac", "sleeve_loss"):
        if _num(path, f"crash_budget.{k}", b[k]) >= 1:
            raise ConfigError(f"{path}: crash_budget.{k} is a fraction below 1, got {b[k]!r}")
    if not isinstance(b["table"], str) or not re.fullmatch(r"[a-z0-9_-]+\.csv", b["table"]):
        raise ConfigError(f"{path}: crash_budget.table {b['table']!r} must be a csv file name beside this file")
    return CrashBudget(b["mode"], tuple(sl), float(b["limit_frac"]), _num(path, "crash_budget.book_usd", b["book_usd"]),
                       _num(path, "crash_budget.other_loss_usd", b["other_loss_usd"], positive=False),
                       float(b["sleeve_loss"]), b["table"])


def load(path: Path) -> Config:
    raw = json.loads(Path(path).read_text())
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: the file must hold one object")
    missing = [k for k in REQUIRED if k not in raw]
    if missing:
        raise ConfigError(f"{path}: missing key(s) {missing}")
    unknown = [k for k in raw if k not in REQUIRED + OPTIONAL and not k.startswith("_")]
    if unknown:
        raise ConfigError(f"{path}: unknown key(s) {unknown}; a note key starts with '_'")
    book = raw["book"]
    if not isinstance(book, str) or not re.fullmatch(r"[a-z][a-z0-9]*", book):
        raise ConfigError(f"{path}: book {book!r} must be lowercase letters and digits")
    if book in ("cef", "c4", "b6"):
        raise ConfigError(f"{path}: book {book!r} is another book's account; the sleeves need their own")
    if not isinstance(raw["sleeves"], list) or not raw["sleeves"]:
        raise ConfigError(f"{path}: sleeves must be a non-empty list")
    sleeves, seen = [], set()
    for i, s in enumerate(raw["sleeves"]):
        keys = {k for k in s if not k.startswith("_")} if isinstance(s, dict) else None
        if keys is None or not set(SLEEVE_KEYS) <= keys or not keys <= set(SLEEVE_KEYS + OPTIONAL_SLEEVE_KEYS):
            raise ConfigError(f"{path}: sleeves[{i}] must have exactly the keys {list(SLEEVE_KEYS)} "
                              f"(and may have {list(OPTIONAL_SLEEVE_KEYS)})")
        slug = s["slug"]
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9_]+", slug):
            raise ConfigError(f"{path}: sleeves[{i}].slug {slug!r} must be lowercase letters, digits and underscores")
        if slug in seen:
            raise ConfigError(f"{path}: sleeve {slug!r} is listed twice")
        seen.add(slug)
        if not isinstance(s["enabled"], bool):
            raise ConfigError(f"{path}: sleeves[{i}].enabled must be true or false")
        family = s["family"]
        if not isinstance(family, str) or not re.fullmatch(r"[a-z0-9_]+", family):
            raise ConfigError(f"{path}: sleeves[{i}].family {family!r} must be lowercase letters, digits and underscores")
        sleeves.append(Sleeve(slug, _num(path, f"sleeves[{i}].capital_usd", s["capital_usd"]), s["enabled"],
                              _num(path, f"sleeves[{i}].full_capital_usd", s["full_capital_usd"]), family,
                              _num(path, f"sleeves[{i}].backtest_vol_annual", s["backtest_vol_annual"]),
                              (_num(path, f"sleeves[{i}].modelled_fill_cost_bp", s["modelled_fill_cost_bp"], positive=False)
                               if "modelled_fill_cost_bp" in s else None),
                              _waived(path, i, s)))
    ex = raw["execution"]
    if not isinstance(ex, dict) or ex.get("mode") != "late_market":
        raise ConfigError(f"{path}: execution.mode must be 'late_market' (the only mode built; paper only)")
    w = ex.get("window_minutes_before_close")
    if (not isinstance(w, list) or len(w) != 2 or any(isinstance(x, bool) or not isinstance(x, int) for x in w)
            or not w[0] > w[1] > 0):
        raise ConfigError(f"{path}: execution.window_minutes_before_close must be [first, last] whole minutes, first > last > 0")
    extra = sorted(k for k in ex if not k.startswith("_")
                   and k not in ("mode", "window_minutes_before_close", "bp_shortfall", "bp_fit_fraction"))
    if extra:
        raise ConfigError(f"{path}: unknown key(s) {extra} in execution; a typo here would leave a "
                          "setting off without saying so")
    short = ex.get("bp_shortfall", "refuse")
    if short not in BP_SHORTFALL:
        raise ConfigError(f"{path}: execution.bp_shortfall {short!r} is not one of {list(BP_SHORTFALL)} "
                          "(absent: refuse)")
    frac = ex.get("bp_fit_fraction")
    if short == "scale" and frac is None:
        raise ConfigError(f"{path}: execution.bp_shortfall is 'scale' and execution.bp_fit_fraction is "
                          "missing; the share of buying power the fit sizes to has no default")
    if frac is not None and (isinstance(frac, bool) or not isinstance(frac, (int, float))
                             or not math.isfinite(frac) or not 0 < frac <= 1):
        raise ConfigError(f"{path}: execution.bp_fit_fraction must be a number in (0, 1], got {frac!r}")
    return Config(book=book, sleeves=tuple(sleeves),
                  min_order_usd=_num(path, "min_order_usd", raw["min_order_usd"], positive=False),
                  max_gross_x_equity=_num(path, "max_gross_x_equity", raw["max_gross_x_equity"]),
                  max_name_usd=_num(path, "max_name_usd", raw["max_name_usd"]),
                  max_stale_sessions=_int(path, "max_stale_sessions", raw["max_stale_sessions"]),
                  max_orders=_int(path, "max_orders", raw["max_orders"]),
                  window_minutes_before_close=(w[0], w[1]), bp_shortfall=short,
                  bp_fit_fraction=None if frac is None else float(frac),
                  crash_budget=_crash_budget(path, raw, seen))
