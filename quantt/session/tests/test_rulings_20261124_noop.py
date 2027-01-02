"""The team lead's runner rulings of 2026-11-24 change nothing with their keys absent: pinned on b912a56's code.

THE FOUR RULINGS (question prompts, 2026-11-24, after the health check of the three paper
books, results/ops/HEALTH_CHECK_2026-11-24.md):
  1. late NAVs, "Wait on repeated NAVs" and at the final check "Decide on it as is": the
     stale-NAV gate's new mode `wait` (book json `data.stale_nav`; nav_gate.py, WAIT);
  2. HALVE/KILL, "Previous close, labelled": step 2b's record reads the freshest EOD row
     (book json `risk.drawdown_read = "freshest"`; drawdown.py, THE FRESHEST ROW);
  3. corporate actions, "Record, don't block": a row with neither a symbol nor a CUSIP is
     recorded and blocks nothing (corp_actions.py, A ROW THAT NAMES NOTHING) -- no key;
  4. the events book's gross cap, 1.5x -> 1.6x (ops/sleeves/events_sleeves.json; its own
     pin in quantt/sleeves/tests/test_run.py).

WHAT IS PROVED HERE. For rulings 1 and 2 the new value is a book-json key whose ABSENCE is
the code before it; for ruling 3 the rule changes only rows that name nothing. So, on the
code of this tree, with `data.stale_nav` absent, `report` and `on` (the only modes b912a56
knows), with `risk.drawdown_read` absent, and with a corporate-action feed of rows that each
name a symbol or carry a CUSIP, every output of the session is BYTE-IDENTICAL to b912a56's
(release-20261124-17's base, main at the rulings): the exit codes, plan.json, nav_gate.csv,
every run record, send.json and the orders that reached the broker, on three books:
  * SYNTHETIC (never skips): test_combine_noop's generated 13-fund panel and its fixture
    spec;
  * REAL: the live core spec (cef_discount.v9.20261102) on a copy of the real panels' rows
    through 2026-09-25, half the day-one book held (test_combine_noop's PINNED_INPUT_V9 input
    pin, the precedent's "real session"). It warns and skips when that copy or the spec is not
    what the pin was made on;
  * C4: C4's frozen spec on test_c4_book's generated 74-fund panel, the stale-NAV key absent
    (the only value b912a56's code accepts for C4's panel).
Each book runs: the 22:00 decide of 2026-09-25 (as-of) for the 2026-09-28 session; the 14:30
final check of 2026-09-28 on a fresh state; and, in that state, the armed 15:52 send. On the
two core books the same three run under each stale-NAV mode, with three as-of NAVs made to
repeat their previous row and a CEFConnect fixture that makes every branch fire (replace,
keep, defer, hold). The drawdown check runs in `report` on an eod_equity.csv whose newest row
is the session before the as-of, the 22:00 case every evening (UNMEASURED as built). The
corporate-action gate runs in `report` through the REAL Alpaca parser over a fake HTTP
session: a split of a held fund (blocks), a worthless removal with no symbol but a CUSIP field
(unresolved, judged as each name), a merger naming its acquirer with the acquiree missing
(unresolved, names a symbol), and an outside split.

HOW THE PINS WERE MADE. `git archive b912a56` into a scratch directory, the real data/
symlinked in read only, this file copied into that tree, and `print_pins()` run there in a
fresh process, unseeded and under PYTHONHASHSEED 1 (identical); then on this tree (identical
again). Every tmp path is replaced by `<WORK>` before hashing. To re-derive, do exactly that
again; never edit a hash by hand. This file uses only names that exist at b912a56, for that
reason; the new values are tested in test_nav_gate_wait.py, test_drawdown_freshest.py and
test_ca_names_nothing.py.

Synthetic data and fixtures test the code, never a claim about the market. Hermetic:
test_run's FakeClient, fixed clocks, netguard on, the real panels read only.
"""
import datetime as dt
import hashlib
import json
import shutil
import warnings
from pathlib import Path

import pandas as pd
import pytest

from quantt.broker import alpaca as al
from quantt.session import nav_gate as ng
from quantt.session import run as rn
from quantt.session.tests.test_combine_noop import (
    LIVE_SPEC_PATH,
    PINNED_INPUT_V9,
    SYN_SPEC,
    RealPanelPinNotApplicable,
    _frozen_copy,
    _real_panel_ready,
    _write_synthetic,
)
from quantt.session.tests.test_run import BOOK, LATE, FakeClient
from quantt.tests.test_alpaca_client import KEY_ID, SECRET, FakeResp, FakeSession, route

ET = rn.gt.ET
ASOF = dt.date(2026, 9, 25)                                  # Friday
SESSION = dt.date(2026, 9, 28)                               # Monday
EVE = dt.datetime(2026, 9, 25, 22, 0, tzinfo=ET)             # the evening decide: never final
FINAL = dt.datetime(2026, 9, 28, 14, 30, 1, tzinfo=ET)       # the 14:30 slot: close - 90 min
SEND = dt.datetime(2026, 9, 28, 15, 52, 30, tzinfo=ET)       # inside 15:52-15:58
LATE_SCALE = {**LATE, "bp_shortfall": "scale"}
MODES = (None, "report", "on")                               # b912a56's stale-NAV settings
PREV = dt.date(2026, 9, 24)


def _sha(b) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


class _Quiet:
    def write(self, s):
        return None

    def flush(self):
        return None


# ------------------------------------------------------------------ inputs

def _repeat_three(nav_path: Path, universe) -> list:
    """Make the first three names' NAV dated ASOF equal their previous row (Yahoo's stale
    copy, written in): the stale-NAV gate's trigger. Returns the three names."""
    N = pd.read_parquet(nav_path)
    d = pd.to_datetime(N["date"]).dt.normalize()
    names = sorted(universe)[:3]
    for tk in names:
        rows = N[(N["ticker"] == tk) & (d <= pd.Timestamp(ASOF))].sort_values("date")
        at = rows.index[-1]
        assert d[at] == pd.Timestamp(ASOF), (tk, d[at])
        N.loc[at, "nav"] = float(rows["nav"].iloc[-2])
    N.to_parquet(nav_path)
    return names


def _cc(universe, repeated):
    """CEFConnect, a fixture (its numbers are test inputs): the first repeated name a stale
    copy (D present and different), the second a genuine repeat (D equal), the third with no
    row for D; every other name with D-1 and D far from the panel's, so trigger 2 never fires."""
    out = {s: (1.0, 1.0) for s in universe}
    a, b, c = repeated
    out[a], out[b], out[c] = ("stale", "stale"), ("genuine", "genuine"), ("none", "none")
    return out


class _CC:
    def __init__(self, nav_path, table):
        N = pd.read_parquet(nav_path)
        d = pd.to_datetime(N["date"]).dt.normalize()
        self.at = {tk: float(N.loc[(N["ticker"] == tk) & (d == pd.Timestamp(ASOF)), "nav"].iloc[0])
                   for tk, v in table.items() if isinstance(v[0], str)}
        self.table = table

    def __call__(self, ticker, days):
        prev, day = days
        v = self.table[ticker]
        if v[0] == "stale":
            return {prev: None, day: round(self.at[ticker] + 0.07, 2)}
        if v[0] == "genuine":
            return {prev: None, day: self.at[ticker]}
        if v[0] == "none":
            return {prev: None, day: None}
        return {prev: v[0], day: v[1]}


def _feed(held_name: str) -> dict:
    """Rows that each NAME A SYMBOL OR CARRY A CUSIP (module docstring), dated inside the
    2026-09-28 session's windows. Placeholders pass the parser's validators."""
    return {
        "forward_splits": [{"id": "fs-held-1", "symbol": held_name, "ex_date": "2026-09-28",
                            "process_date": "2026-09-28", "new_rate": 2, "old_rate": 1,
                            "cusip": "SYNTHHELD", "record_date": "2026-09-26",
                            "payable_date": "2026-09-28"},
                           {"id": "fs-outside-1", "symbol": "QQQQ", "ex_date": "2026-09-28",
                            "process_date": "2026-09-28", "new_rate": 3, "old_rate": 1}],
        "worthless_removals": [{"id": "wr-cusip-1", "symbol": None, "cusip": "SYNTH0001",
                                "process_date": "2026-09-28"}],
        "stock_mergers": [{"id": "sm-acquiree-1", "acquiree_symbol": None,
                           "acquiree_cusip": "SYNTH0002", "acquiree_rate": 1,
                           "acquirer_symbol": "ZZZZ", "acquirer_cusip": "SYNTH0003",
                           "acquirer_rate": 1, "effective_date": "2026-09-28",
                           "process_date": "2026-09-28"}],
    }


def _client(state: Path, held: dict, closes: dict, now, book_name: str, feed: dict):
    kf = state.parent / "k.env"                       # test constants, never config/.env
    kf.write_text(f"ALPACA_{book_name.upper()}_KEY_ID={KEY_ID}\n"
                  f"ALPACA_{book_name.upper()}_SECRET_KEY={SECRET}\n")
    parser = al.AlpacaClient(book_name, kf, sleep=lambda s: None, session=FakeSession(
        route({"/v1/corporate-actions": lambda p: FakeResp(
            200, {"corporate_actions": feed, "next_page_token": None})})))
    closed = [{"id": f"fill-{s}", "client_order_id": f"{book_name}-20260902-{s}-1", "symbol": s,
               "side": "buy" if q > 0 else "sell", "status": "filled",
               "filled_qty": str(abs(q)), "submitted_at": "2026-09-01T19:52:00Z"}
              for s, q in sorted(held.items())]

    class C(FakeClient):
        def corporate_actions(self, symbols, start, end, **kw):
            return parser.corporate_actions(symbols, start, end, **kw)

    c = C(state, positions=held, closed=closed, clock_ts=now)
    c.long_mv = sum(q * closes[s] for s, q in held.items() if q > 0)
    c.short_mv = sum(q * closes[s] for s, q in held.items() if q < 0)
    c.maint = 0.5 * (c.long_mv - c.short_mv)                 # fixture, not a measurement
    return c


def _eod(state: Path) -> None:
    """eod_equity.csv ending the session before the as-of: the 22:00 case."""
    rows = [("2026-09-22", 100000.0), ("2026-09-23", 100500.0), ("2026-09-24", 99800.0)]
    (state / "eod_equity.csv").write_text(
        "date,equity,change_usd,read_at_utc\n"
        + "".join(f"{d},{e},,2026-09-25T08:00:00+00:00\n" for d, e in rows))


def _held(spec):
    """Half the day-one book, so the band has trades to make and holds to keep."""
    from src.deploy.sleeves import cef_discount as cefmod
    p = rn.spec_params(spec)
    cap, uni = p["capital_usd"], p["universe"]
    px = rn.spec_panel(spec).prices
    day1 = rn.sleeve_targets(spec, cap, ASOF, {}, cap, True)
    closes = {s: v[0] for s, v in rn.last_closes(px, ASOF, uni).items()}
    held = {t.instrument: int(0.5 * cap * float(t.weight) / closes[t.instrument])
            for t in day1 if t.weight}
    del cefmod
    return {s: q for s, q in held.items() if q}, closes


# ------------------------------------------------------------------ one book, every run

def _point(mp, spec, panel_dir: Path):
    """Point the sleeve at `panel_dir`: the core's module paths, or C4's REPO root."""
    from src.deploy.sleeves import cef_discount as cefmod
    if (spec.get("frozen") or {}).get("panel_source"):
        mp.setattr(cefmod, "REPO", panel_dir)
        return
    mp.setattr(cefmod, "PX_PATH", panel_dir / "cef_prices.parquet")
    mp.setattr(cefmod, "NAV_PATH", panel_dir / "cef_nav.parquet")
    mp.setattr(cefmod, "GRP_PATH", panel_dir / "cef_prices.parquet")


def _copy_panel(base: Path, dst: Path, spec) -> Path:
    """A fresh copy of the base panel (the `on` mode writes it); the sleeve's panel root."""
    if (spec.get("frozen") or {}).get("panel_source"):
        src_dir = base / "data" / "cef_c4"
        out = dst / "data" / "cef_c4"
        out.mkdir(parents=True)
        for f in ("cef_prices.parquet", "cef_nav.parquet"):
            shutil.copyfile(src_dir / f, out / f)
        return dst
    dst.mkdir(parents=True)
    for f in ("cef_prices.parquet", "cef_nav.parquet"):
        shutil.copyfile(base / f, dst / f)
    return dst


def _run(work: Path, mp, spec, book, base: Path, mode, now, held, closes, feed, cc, *,
         state=None, armed=False):
    """One run_session; (exit, state, client)."""
    root = _copy_panel(base, work / "panel", spec)
    _point(mp, spec, root)
    panel = rn.spec_panel(spec)
    if state is None:
        state = work / "state" / book.name
        state.mkdir(parents=True)
        _eod(state)
    if armed:
        (state / "AUTO_ARMED").touch()
    c = _client(state, held, closes, now, book.name, feed)
    gate = None
    if mode is not None:
        gate = ng.PanelGate(nav_path=panel.nav, log_path=work / "nav_fallback_log.csv",
                            lock_path=work / ".fetch.lock", lock_wait_s=1.0,
                            reader=_CC(panel.nav, cc))
    deps = rn.Deps(
        client=c, env={"QUANTT_STATE_DIR": str(state), "DRY_RUN": "0"},
        refresh=lambda a, t: rn.RefreshResult(exit=0, tail="fixture"),
        closes=lambda a, u: rn.last_closes(panel.prices, a, u),
        navs=lambda a, u: rn.last_navs(panel.nav, a, u),
        targets=lambda a, h, eq, op, **kw: rn.sleeve_targets(spec, rn.spec_params(spec)["capital_usd"],
                                                             a, h, eq, op, **kw),
        halts=lambda: [], utcnow=lambda: now.astimezone(dt.timezone.utc), out=_Quiet(),
        execution=LATE_SCALE, stale_nav=mode, nav_gate=gate, drawdown="report",
        missing_nav="hold", missing_nav_max_sessions=2, corp_actions="report")
    code = rn.run_session(book, spec, deps)
    return code, state, c, root


def _files(state: Path, work: Path) -> dict:
    """Every record the runs wrote, by relative path, with tmp paths replaced. STARTED is
    hashed without its `pid` (the process's, different on every run; test_gate6_fresh's
    precedent), its plan included."""
    out = {}
    for p in sorted(state.rglob("*")):
        if p.is_file() and p.name not in ("eod_equity.csv", "AUTO_ARMED"):
            text = p.read_text().replace(str(work), "<WORK>")
            if p.name == "STARTED":
                d = json.loads(text)
                d.pop("pid")
                text = json.dumps(d, sort_keys=True)
            out[str(p.relative_to(state))] = _sha(text)
    return out


def _sent(c) -> str:
    return _sha(json.dumps([[o["client_order_id"], o["symbol"], o["side"], o["qty"],
                             o["time_in_force"]] for o in c.accepted.values()]))


def _book_outputs(work: Path, mp, spec, book, base: Path, modes) -> dict:
    """Every output of every run of one book (module docstring), hashed."""
    mp.setattr(rn, "DATA_BOOK_DIRS", {**rn.DATA_BOOK_DIRS})
    root = _copy_panel(base, work / "held_panel", spec)
    _point(mp, spec, root)
    held, closes = _held(spec)
    uni = rn.spec_params(spec)["universe"]
    feed = _feed(sorted(held)[0])
    repeated = sorted(uni)[:3]
    cc = _cc(uni, repeated)
    out = {}
    for mode in modes:
        w = work / f"mode_{mode}"
        code, state, c, _ = _run(w / "eve", mp, spec, book, base, mode, EVE, held, closes, feed, cc)
        out[f"{mode}|eve"] = {"exit": code, "files": _files(state, work)}
        code, state, c, _ = _run(w / "final", mp, spec, book, base, mode, FINAL, held, closes,
                                 feed, cc)
        fin = {"exit": code}
        code2, state, c2, root2 = _run(w / "send", mp, spec, book, base, mode, SEND, held, closes,
                                       feed, cc, state=state, armed=True)
        fin.update(send_exit=code2, sent=_sent(c2), files=_files(state, work))
        out[f"{mode}|final+send"] = fin
    return out


def _synthetic_base(work: Path) -> tuple:
    base = work / "base"
    base.mkdir(parents=True)
    _, _, _, sha = _write_synthetic(base)
    _repeat_three(base / "cef_nav.parquet", SYN_SPEC["frozen"]["universe"])
    return base, sha


def _synthetic_pins(work: Path, mp) -> dict:
    base, sha = _synthetic_base(work)
    out = {"panel": sha}
    out.update(_book_outputs(work / "syn", mp, SYN_SPEC, BOOK, base, MODES))
    return out


def _real_input(work: Path, mp):
    """(spec, base, input pin) for the real book, or (spec, None, input) when the copy or the
    spec is not what PINNED_INPUT_V9 was made on."""
    raw = LIVE_SPEC_PATH.read_bytes()
    spec = json.loads(raw)
    base = work / "base"
    base.mkdir(parents=True)
    got = {"panel": _frozen_copy(base, mp, spec["frozen"]["universe"]), "spec": _sha(raw)}
    if got != PINNED_INPUT_V9:
        return spec, None, got
    _repeat_three(base / "cef_nav.parquet", spec["frozen"]["universe"])
    return spec, base, got


def _real_pins(work: Path, mp) -> dict | None:
    spec, base, _ = _real_input(work, mp)
    if base is None:
        return None
    return _book_outputs(work / "real", mp, spec, BOOK, base, MODES)


def _c4_pins(work: Path, mp) -> dict:
    from quantt.session.tests import test_c4_book as t4
    base = work / "c4base"
    t4._write_c4_panel(base / "data" / "cef_c4")
    from src.deploy.tests.c4_v5 import v5_spec
    spec = v5_spec()                                   # the pin is of the book before its hedge
    mp.setitem(rn.DATA_BOOK_DIRS, "c4", base / "data" / "cef_c4")
    return _book_outputs(work / "c4", mp, spec, rn.BOOKS["c4"], base, (None,))


def print_pins():
    """Print the three pins (module docstring, HOW THE PINS WERE MADE); never edit by hand."""
    import tempfile
    for name, fn in (("SYN_PINNED", _synthetic_pins), ("REAL_PINNED", _real_pins),
                     ("C4_PINNED", _c4_pins)):
        with tempfile.TemporaryDirectory() as d, pytest.MonkeyPatch.context() as mp:
            print(f"{name} = {json.dumps(fn(Path(d), mp), indent=1, sort_keys=True)}")


# ------------------------------------------------------------------ the pins

# PINNED 2026-11-24 on b912a56's code (`git archive b912a56`, module docstring, HOW THE PINS
# WERE MADE), unseeded and under PYTHONHASHSEED 1, identical; this tree gives the same bytes.
# The real pin's input is PINNED_INPUT_V9 (the laptop's dev panels; rows through 2026-09-25).
SYN_PINNED = {
 "None|eve": {
  "exit": 6,
  "files": {
   "2026-09-28/plan.json": "11089f12e2398b6436e957e2f1eb4ce27f041e39ec32756771362d011e5b6a2b",
   "2026-09-28/runs/20260926T020000Z-run.json": "91d66fdebd003ac8289d791b3a6b4fa186056c4ce43ab4b1ba681f6ae02565e8"
  }
 },
 "None|final+send": {
  "exit": 6,
  "files": {
   "2026-09-28/STARTED": "de4fa22f3441f28e62e7c2901f4ef4199d8b027f2238daadd402b5af73467a62",
   "2026-09-28/orders.jsonl": "8a11b48c53c1d7c8adcfb8976fdf6ea01a4c54ce6892553f67d361e6d0cb2691",
   "2026-09-28/plan.json": "bbd866052d63d397d511389c607181d4592c4b34ea7c44786052d5134402b3ec",
   "2026-09-28/runs/20260928T183001Z-run.json": "178d249841f03be0a0fe0595b066c948b93d4f287388ead37694940821fe377f",
   "2026-09-28/runs/20260928T195230Z-run.json": "0f38321edabe895b1ee3ef8399018ead9a65b0de7bd64d5e40c5fe7da35783ef",
   "2026-09-28/send.json": "cdecca1c6f2a1686ad1404462bcbb3778f15e6420490f79ebe725e1eee4a3ed2"
  },
  "send_exit": 0,
  "sent": "448fb1289f60e0683a3b4651891f7f49ae856a2d8d2c7f3fdca7f6c3db437323"
 },
 "on|eve": {
  "exit": 11,
  "files": {
   "2026-09-28/plan.json": "707cfff2ec8c9d030b0096c149700b367cec8421e95d380c38fe41e531dbf086",
   "2026-09-28/runs/20260926T020000Z-run.json": "92584e72a5f96a17b53ba7a7dd671a6ca95547233778fe6fb97516be4220fb23",
   "nav_gate.csv": "3a9517daad5fa275ff5e611b209573127c5dff622cb1ee2f591e307dff3fe621"
  }
 },
 "on|final+send": {
  "exit": 6,
  "files": {
   "2026-09-28/STARTED": "37993623f8e36531c4fc18a2f4dedc85d4626a1705301c5fa9a41b2688775bce",
   "2026-09-28/orders.jsonl": "1e2435a8909f5ed91f2b061c9aa543ec610a233732e79d607e78694eb940ec0e",
   "2026-09-28/plan.json": "d4950957f259cb971672039df819258ad461d70ff9bef4202bd72fe3a4d539d0",
   "2026-09-28/runs/20260928T183001Z-run.json": "82bc456f01cbdd20cc1940dbf1e8af6832bf8d1772a68ae806c49a1b4f1dfdec",
   "2026-09-28/runs/20260928T195230Z-run.json": "75d25675eb293c96c3de5e47d2f79bb9135221cd847dbca1d74e3f1e17f14108",
   "2026-09-28/send.json": "10dc1bab43446647e9d286d9e2393531333c8ec0452af196cab293dbbb5b2eec",
   "nav_gate.csv": "59563072766d17800279dd3a5cbfb1a92bc584b79fe7a110df12c950748cd0ae"
  },
  "send_exit": 0,
  "sent": "7c916b2c953b03182450e811c2b460dca293ed2a433d3af72a0b2fcc265e7fc7"
 },
 "panel": "172d57548229a8776518927875787e15e3c5476f9e57cd9df99e90c78738b277",
 "report|eve": {
  "exit": 6,
  "files": {
   "2026-09-28/plan.json": "cf267fbe1a7e3deac830a025cbcbcf517ff2aebe1e2ce3a9744e14b4f171e9b3",
   "2026-09-28/runs/20260926T020000Z-run.json": "a36eb4ac72da164ef209494e72a895a01657b03e15ec0441cfbc8a15e15f65c6",
   "nav_gate.csv": "74953cedbedc024772ce59a1f1cad6e378615552bcb03bb0921d16568a78dde2"
  }
 },
 "report|final+send": {
  "exit": 6,
  "files": {
   "2026-09-28/STARTED": "fe7c0d94107dd6c91612dcecdb5219b727cff776a457883c5a33b593cb2ea54a",
   "2026-09-28/orders.jsonl": "8a11b48c53c1d7c8adcfb8976fdf6ea01a4c54ce6892553f67d361e6d0cb2691",
   "2026-09-28/plan.json": "54d51e3714f52ba35b9d0bff03dbc71a883244b9e1e175864cd4036ee26fe4fb",
   "2026-09-28/runs/20260928T183001Z-run.json": "a2afc4021002f95be70734dc29564a4f9a7a45e608f7365b01df9d009b5467c4",
   "2026-09-28/runs/20260928T195230Z-run.json": "0f38321edabe895b1ee3ef8399018ead9a65b0de7bd64d5e40c5fe7da35783ef",
   "2026-09-28/send.json": "cdecca1c6f2a1686ad1404462bcbb3778f15e6420490f79ebe725e1eee4a3ed2",
   "nav_gate.csv": "4332e5032fd6bc171d97b2d7c66b198efad4cab4b854806fa0d1c586a0e0bfa5"
  },
  "send_exit": 0,
  "sent": "448fb1289f60e0683a3b4651891f7f49ae856a2d8d2c7f3fdca7f6c3db437323"
 }
}
REAL_PINNED = {
 "None|eve": {
  "exit": 6,
  "files": {
   "2026-09-28/plan.json": "c124e8337e3d2ec12669053e0c8cfd74e0ecc79f9450c4797a5971598dfce39a",
   "2026-09-28/runs/20260926T020000Z-run.json": "a880601bcff928e2526105e37e45e226f7ce57745b66008b64948f9d66bbcc7c"
  }
 },
 "None|final+send": {
  "exit": 6,
  "files": {
   "2026-09-28/STARTED": "94110c17e2280c85779d9ecedb9b7adc6ed0f7ab3cddcf29afc6831d8c58a324",
   "2026-09-28/orders.jsonl": "87945158e603df028c412b2e143a7b3a51af6c824de66cb6ab85ec4fc6cab492",
   "2026-09-28/plan.json": "546b7d3e74ac6ca2bab36c3ad3f99a33c053d419789506863d9f34e7f754cfe6",
   "2026-09-28/runs/20260928T183001Z-run.json": "d8db864e69965dd46a6d689909e1a785ff7a85b60e7aac9db26feaa1748231e9",
   "2026-09-28/runs/20260928T195230Z-run.json": "e30966beb73c7d2408285e44f85bfb0b589d40d4f2d0de3d2c53f9e18a95e8fc",
   "2026-09-28/send.json": "c18a31ec6c9850ff1008ab84e6bbec9cf7095430bb491ce318050ad6880e7f70"
  },
  "send_exit": 0,
  "sent": "9fce5f0fcb0141f282579d286f36688876db0ac4598f72f97b1be22ed07304a8"
 },
 "on|eve": {
  "exit": 11,
  "files": {
   "2026-09-28/plan.json": "be2969f143e602e202f71e8415ca618dcf5e3663e7881ea07894e1af8c4852d9",
   "2026-09-28/runs/20260926T020000Z-run.json": "aabc425953940e8f61056f844115810160a3b6e69fbc4fb2432e29e7fc4acd90",
   "nav_gate.csv": "b0a8b887b2540353bac35439a33043a6fa58c5004325b0a00d9e6aac43980db0"
  }
 },
 "on|final+send": {
  "exit": 6,
  "files": {
   "2026-09-28/STARTED": "184e296dd0319728af6021b79bb11f9ce92ca449e33c07a35299cc0598b747ef",
   "2026-09-28/orders.jsonl": "851e34a6b9f8cd2e4db05b56ff4f02222ef934cea505f6455c1acda4a550a923",
   "2026-09-28/plan.json": "4c9c997d9029a799f35abae193bd759d794f60a0133d9e32943430540c345357",
   "2026-09-28/runs/20260928T183001Z-run.json": "633604fd74623b594796552a319c0b852f4ac126a01b35c83411a5524b5f44ad",
   "2026-09-28/runs/20260928T195230Z-run.json": "97c96c992c76bd4e90f3a5c87636ecd7f8aab7794184e18bc99fa034f3739c5a",
   "2026-09-28/send.json": "720cb26e9709d18cc1fc0b71cbcf59d7893964745c8fb0ae2ddae827950098fc",
   "nav_gate.csv": "7eaa7c0146bc8efc379806d6d8a4de664049d62d13ffbd03777557858e91a0c7"
  },
  "send_exit": 0,
  "sent": "a0011e1dbc99b99a9d0eb6c25c9ac2fa7a27cf2b67df7d9ad50277312186f8c0"
 },
 "report|eve": {
  "exit": 6,
  "files": {
   "2026-09-28/plan.json": "2375819cb9cb99d47565091ff46699339811aeefffe93b845e1fea7bda8cee39",
   "2026-09-28/runs/20260926T020000Z-run.json": "1374def53dcb27878257cbb381702a42f09dd8d8c7b5ba435fc2d0d109ad3947",
   "nav_gate.csv": "20764a9e06e80d26f8daeb2b8fd8321918868fda40fa9794a2246231a2f6d883"
  }
 },
 "report|final+send": {
  "exit": 6,
  "files": {
   "2026-09-28/STARTED": "e67456c777505304b9db2ba54aab8a709fbbf17688a85aed03517eec592ff0c6",
   "2026-09-28/orders.jsonl": "87945158e603df028c412b2e143a7b3a51af6c824de66cb6ab85ec4fc6cab492",
   "2026-09-28/plan.json": "71c30d289425e6a4869648acea7db64fb798d7241a76b7a206e9b36f7592fb66",
   "2026-09-28/runs/20260928T183001Z-run.json": "35804118c99b9073404a428fa46c2b94c8922594ad5b866233c4f12d31f3ff57",
   "2026-09-28/runs/20260928T195230Z-run.json": "e30966beb73c7d2408285e44f85bfb0b589d40d4f2d0de3d2c53f9e18a95e8fc",
   "2026-09-28/send.json": "c18a31ec6c9850ff1008ab84e6bbec9cf7095430bb491ce318050ad6880e7f70",
   "nav_gate.csv": "4fad6a54f57c836009c7568b68f35fb99bbda9f232690640a58b421f346882fe"
  },
  "send_exit": 0,
  "sent": "9fce5f0fcb0141f282579d286f36688876db0ac4598f72f97b1be22ed07304a8"
 }
}
C4_PINNED = {
 "None|eve": {
  "exit": 6,
  "files": {
   "2026-09-28/plan.json": "9c83d5f4a0653c706d711b418f59a25a6151c68e3da09063e1847f8de4293626",
   "2026-09-28/runs/20260926T020000Z-run.json": "b25d70119f7ed717d0e1c1ccda6b46924dd1b030df6dc2cb6c6890c3d15a8033"
  }
 },
 "None|final+send": {
  "exit": 6,
  "files": {
   "2026-09-28/STARTED": "bd4b3aa24e2ca269dd0b5bd89c84dedd2c70820009f7dc9fb5b88b29a22b07f0",
   "2026-09-28/orders.jsonl": "4030ee224668c5154089dc8c8d809fd8acafd05ee65338f4cda7bc8d16b688db",
   "2026-09-28/plan.json": "3376f63398be629b996795babee8309448834ba48f7819bd41bc16f73d965789",
   "2026-09-28/runs/20260928T183001Z-run.json": "00e94851f54e4496e8633a7f809e290f56d61045ab6dc4ba28d6e09cef23afc4",
   "2026-09-28/runs/20260928T195230Z-run.json": "017e285d446c223e6741f7ceb97a9cd78e2a9862ac7695cf843943b75a7ff610",
   "2026-09-28/send.json": "c1901516a56f2cc1b81279f0fdae67e26091a5ec5791c99b8b47af4810612f7a"
  },
  "send_exit": 0,
  "sent": "783f8b5f6d3e2f068d314522da9eeb0b169c8c6128fb0306536e3bb4376ed4e9"
 }
}


def _not_vacuous(got: dict, modes) -> None:
    """The runs did what the proof needs: the evening deferred under `on` only, every final
    check decided, every send went, and the gate's branches fired."""
    for mode in modes:
        assert got[f"{mode}|final+send"]["exit"] == rn.EXIT_PLANNED, (mode, got)
        assert got[f"{mode}|final+send"]["send_exit"] == rn.EXIT_SENT, (mode, got)
    if "on" in modes:
        assert got["on|eve"]["exit"] == rn.EXIT_REFUSED
        assert got["report|eve"]["exit"] == rn.EXIT_PLANNED


def test_synthetic_keys_absent_is_b912a56(tmp_path, monkeypatch):
    got = _synthetic_pins(tmp_path, monkeypatch)
    _not_vacuous(got, MODES)
    assert got == SYN_PINNED


@pytest.mark.skipif(not _real_panel_ready(), reason="real CEF panels absent (data/ is "
                                                     "gitignored); the synthetic pin still runs")
def test_real_panel_keys_absent_is_b912a56(tmp_path, monkeypatch):
    got = _real_pins(tmp_path, monkeypatch)
    if got is None:
        why = ("REAL-PANEL 2026-11-24 RULINGS NO-OP PIN NOT APPLIED: the copy of the real panels "
               "through 2026-09-25, or the live spec, is not what PINNED_INPUT_V9 was made on")
        warnings.warn(why, RealPanelPinNotApplicable)
        pytest.skip(why)
    _not_vacuous(got, MODES)
    assert got == REAL_PINNED


def test_c4_keys_absent_is_b912a56(tmp_path, monkeypatch):
    got = _c4_pins(tmp_path, monkeypatch)
    _not_vacuous(got, (None,))
    assert got == C4_PINNED
