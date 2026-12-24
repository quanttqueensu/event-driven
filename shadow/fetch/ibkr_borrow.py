"""IBKR's public stock-borrow file, kept every run, because IBKR keeps no history of it.

    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.ibkr_borrow             # the nightly refresh
    SHADOW_STATE_DIR=<dir> python3 -m shadow.fetch.ibkr_borrow --rebuild   # parse stored files that lack a panel file

WHY (team lead, 2026-12-02, CIO review): "Collect and report: a nightly fetcher of IBKR's
public borrow file; every book's shorts and every backtest get a separate, labelled 'net of
borrow' line; borrow is reported always but never rejects an idea." The file is a snapshot
that IBKR rewrites through the day and keeps no history of. The desk's own history of it
(data/cef/cef_borrow_history.parquet: FEERATE for 43 funds, 2021-09-13 to 2026-09-09) came
from a fetcher deleted at the 2026-09-28 clean slate, and nothing was kept between that day and
this module. A day not collected cannot be fetched later from anywhere. So this module does
one thing, collect, and never decides anything itself. The fee is reported beside gross and
never used to reject an idea. One shadow book family reads it to choose positions:
c4_fee_cut and c4_fee_cut_cefetf (2026-12-05) cut C4's shorts by the fee, through the small
panel shadow/fetch/c4_etf.py builds from the stamps stored here.

THE SOURCE (docs/REFERENCES.md, IBKR short-stock availability file). No key, public HTTPS:
URL below; IBKR also serves it by FTP (ftp2.interactivebrokers.com, user `shortstock`), which
this module does not use. The format as measured on 2026-12-02 [V: the file itself]:

    #BOF|2026.12.02|13:06:18
    #SYM|CUR|NAME|CON|ISIN|REBATERATE|FEERATE|AVAILABLE|FIGI|
    049323AB4|USD|CB ATLAS ...|557991763|XXXXXXX3AB46|3.6300|0.2500|300000|BBG017QTG7P1|
    ...                                        (20,092 rows, each ending in '|')
    #EOF|20092

The #EOF number is the count of rows between the two frame lines [V: 20,095 lines on
2026-12-02, less the three frame lines]. ISIN is masked by IBKR. FEERATE and REBATERATE are
annual rates in percent [S: IBKR's description of the file; the 43-fund history and
scripts/cef/band_frontier.borrow_charge read FEERATE the same way] or the string `NA`
(168 rows on 2026-12-02). AVAILABLE is a share count or `>10000000` (764 rows that day). The
#BOF time carries no time zone [U: IBKR does not state one]. On 2026-12-02 four stamps,
11:47:52, 13:06:18, 13:21:59 and 13:37:36, were each read within 17 minutes of that New York
wall-clock time, about every 15 minutes, which fits New York and not UTC. So `stamp` is stored
as written (naive), and `fetched_at` (UTC, our clock) sits beside it so the record settles it.
The values change between stamps (PCN's fee went from 0.2500 to 0.6859 between 13:21:59 and
13:37:36 that day), which is why every new stamp a run sees is kept.

WHAT IT REFUSES, by raising (the nightly run then prints REFRESH FAILED and exits 3; only
c4_fee_cut and c4_fee_cut_cefetf read what this module writes, through c4_etf's fee panel,
and they decide on the stamps already stored, or are UNMEASURED if none is recent enough):
  * a first line that is not `#BOF|YYYY.MM.DD|HH:MM:SS`, a last line that is not `#EOF|<n>`,
    or a header that is not exactly the one above (a moved column is a different file);
  * an #EOF count that differs from the rows between the frame lines (a truncated download);
  * fewer than MIN_ROWS rows;
  * a row with the wrong number of fields, an empty SYM, or a SYM listed twice;
  * a stamp already stored whose content differs from what IBKR serves under it now (the
    stored file is never overwritten).
  The download itself is bounded (DEADLINE_S, MAX_BYTES) so a stalled server cannot hold the
  nightly run, whose other books follow this one.

WHAT IT WRITES, under <state>/panels/:
  ibkr_borrow/usa_<YYYYMMDDTHHMMSS>.txt.gz    the body IBKR served, once per #BOF stamp. The
        gzip header's mtime is the fetch time (UTC), so this file alone says when we first
        held it: the parsed file below is a pure function of it (`--rebuild`).
  ibkr_borrow_panel/usa_<YYYYMMDDTHHMMSS>.parquet    the parsed rows of that stamp. Read
        them together with `read_panel`, or `pd.read_parquet(<dir>)`.
  ibkr_borrow_seen.parquet    [date]: the heartbeat, one row per as-of date on which a run
        found the current stamp stored and parsed. The `borrow_collect` book requires it.

WHY ONE PARSED FILE PER STAMP, NOT ONE GROWING PARQUET. The runner's unit is capped at
MemoryMax=450M for the whole run (shadow/deploy/install_shadow_vm.sh), parent and refresh
children together, and a cgroup out-of-memory kill can take the parent: the run that writes
the live events book's decision files. One panel re-read and rewritten each run grows by
about 20,000 rows a stamp; 250 stamps measured 639 MB in pandas for the narrow columns alone
(2026-12-02, the day's file replicated). A file per stamp keeps every run's memory flat and
every write append-only. On disk a stamp measured 0.72 MB raw (gzip) and 0.30 MB parsed (zstd)
on 2026-12-02 [V]; at up to 16 runs a week that is under 1 GB a year, which the VM's free disk
must be checked against [U: not measured from here].

THE PARSED COLUMNS. `stamp` (the #BOF time, naive), `first_seen` (the New York calendar date
of the run that first stored the stamp: a reader that wants no lookahead keys on this, never
on `stamp`), `fetched_at` (UTC), `sym`, `cur`, `feerate` and `rebaterate` (annual percent,
NA when the field is not a plain decimal), `available` (shares, NA unless the field is a plain
integer), `available_gt` (N when the field says `>N`: IBKR states a lower bound only, so the
count is never set to N), and `feerate_raw`, `rebaterate_raw`, `available_raw` (the field as
served whenever its number is NA, else null). NAME, CON (IBKR's contract id), FIGI and the
masked ISIN stay in the raw file only: carried here they doubled the parsed file, and a reader
that needs a symbol's identity across a ticker change can parse them from the raw files.

THE HEARTBEAT is dated `common.last_closed_date()` (today from 16:30 New York, else yesterday),
as the spin-off fetcher's is, so the evening runs beat for that evening's as-of date and the
07:20 run for the previous one.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import os
import re
import struct
import sys
import time
from collections import Counter
from pathlib import Path

import pandas as pd

from . import common

URL = "https://www.interactivebrokers.com/shortstock/usa.txt"
HEADER = ("#SYM", "CUR", "NAME", "CON", "ISIN", "REBATERATE", "FEERATE", "AVAILABLE", "FIGI")
RAW_DIR, PANEL_DIR, SEEN = "ibkr_borrow", "ibkr_borrow_panel", "ibkr_borrow_seen.parquet"
# 20,092 rows on 2026-12-02 [V]. Half of that is the floor: a file that small is a fault to look
# at by hand, not a market to store. The #EOF count catches truncation on its own.
MIN_ROWS = 10_000
CONNECT_S, READ_S = 15, 60          # per socket operation
DEADLINE_S = 180                    # the whole download; 1.8 MB on 2026-12-02
MAX_BYTES = 50 * 1024 * 1024        # about 28 times the 2026-12-02 file

_BOF = re.compile(r"#BOF\|(\d{4}\.\d{2}\.\d{2})\|(\d{2}:\d{2}:\d{2})")
_EOF = re.compile(r"#EOF\|(\d+)")
_DEC = re.compile(r"-?\d+(?:\.\d+)?")
_INT = re.compile(r"\d+")
_GT = re.compile(r">(\d+)")
COLS = ["stamp", "first_seen", "fetched_at", "sym", "cur", "feerate", "rebaterate",
        "available", "available_gt", "feerate_raw", "rebaterate_raw", "available_raw"]


class BorrowFileError(ValueError):
    """IBKR's file, or what is stored of it, is not what this module can keep honestly."""


# ------------------------------------------------------------------ parse (pure)

def parse_frame(text: str) -> tuple[dt.datetime, list[list[str]]]:
    """(the #BOF stamp, the data rows split on '|'). Raises BorrowFileError on any frame fault."""
    lines = text.splitlines()
    if len(lines) < 3:
        raise BorrowFileError(f"{len(lines)} line(s): not IBKR's borrow file")
    m = _BOF.fullmatch(lines[0])
    if not m:
        raise BorrowFileError(f"first line {lines[0][:60]!r} is not '#BOF|YYYY.MM.DD|HH:MM:SS'")
    stamp = dt.datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y.%m.%d %H:%M:%S")
    head = lines[1].split("|")
    if head[-1] == "":
        head = head[:-1]
    if tuple(head) != HEADER:
        raise BorrowFileError(f"header {lines[1]!r} is not {'|'.join(HEADER)}|")
    e = _EOF.fullmatch(lines[-1])
    if not e:
        raise BorrowFileError(f"last line {lines[-1][:60]!r} is not '#EOF|<rows>': a truncated download")
    body = lines[2:-1]
    if int(e.group(1)) != len(body):
        raise BorrowFileError(f"#EOF says {e.group(1)} rows, the file holds {len(body)}: a truncated or altered download")
    if len(body) < MIN_ROWS:
        raise BorrowFileError(f"{len(body)} rows, fewer than {MIN_ROWS:,}: not stored (2026-12-02 had 20,092)")
    rows = []
    for k, line in enumerate(body, start=3):
        f = line.split("|")
        # every row ends in '|', so a well-formed row splits into the header's fields and one empty
        if len(f) != len(HEADER) + 1 or f[-1] != "":
            raise BorrowFileError(f"line {k} has {len(f)} '|'-fields, not {len(HEADER)} and a trailing '|': {line[:80]!r}")
        rows.append(f[:-1])
    return stamp, rows


def _rate(raw: str) -> tuple[float, str | None]:
    """(value, None) for a plain decimal; (NaN, the field) for anything else, 'NA' included."""
    return (float(raw), None) if _DEC.fullmatch(raw) else (float("nan"), raw)


def _available(raw: str) -> tuple[int | None, int | None, str | None]:
    """(shares, lower bound, raw). '>10000000' is a lower bound, never a count."""
    if _INT.fullmatch(raw):
        return int(raw), None, None
    g = _GT.fullmatch(raw)
    return (None, int(g.group(1)), raw) if g else (None, None, raw)


def parse_rows(rows: list[list[str]], *, stamp: dt.datetime, fetched_at: dt.datetime) -> pd.DataFrame:
    """The parsed panel for one stamp. `fetched_at` must be timezone-aware; `first_seen` is its
    New York date (the module docstring says why a reader keys on it)."""
    if fetched_at.tzinfo is None:
        raise BorrowFileError("fetched_at must be timezone-aware")
    syms = [r[0] for r in rows]
    if any(not s for s in syms):
        raise BorrowFileError("a row has an empty SYM")
    dup = sorted(s for s, k in Counter(syms).items() if k > 1)
    if dup:
        raise BorrowFileError(f"SYM listed more than once: {dup[:10]}")
    rec = {c: [] for c in COLS[3:]}
    for sym, cur, _name, _con, _isin, rebate, fee, avail, _figi in rows:
        fv, fr = _rate(fee)
        rv, rr = _rate(rebate)
        av, ag, ar = _available(avail)
        for c, v in (("sym", sym), ("cur", cur), ("feerate", fv),
                     ("rebaterate", rv), ("available", av), ("available_gt", ag), ("feerate_raw", fr),
                     ("rebaterate_raw", rr), ("available_raw", ar)):
            rec[c].append(v)
    n = len(rows)
    out = pd.DataFrame({
        "stamp": pd.Series([pd.Timestamp(stamp)] * n, dtype="datetime64[ns]"),
        "first_seen": pd.Series([pd.Timestamp(fetched_at.astimezone(common.NY).date())] * n, dtype="datetime64[ns]"),
        "fetched_at": pd.Series([pd.Timestamp(fetched_at).tz_convert("UTC")] * n, dtype="datetime64[ns, UTC]"),
        **{c: pd.Series(rec[c], dtype=object) for c in ("sym", "cur")},
        "feerate": pd.Series(rec["feerate"], dtype="float64"),
        "rebaterate": pd.Series(rec["rebaterate"], dtype="float64"),
        "available": pd.Series(rec["available"], dtype="Int64"),
        "available_gt": pd.Series(rec["available_gt"], dtype="Int64"),
        **{c: pd.Series(rec[c], dtype=object) for c in ("feerate_raw", "rebaterate_raw", "available_raw")},
    })
    return out[COLS]


# ------------------------------------------------------------------ store

def _name(stamp: dt.datetime) -> str:
    return f"usa_{stamp:%Y%m%dT%H%M%S}"


def _atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _gz_fetched_at(gz: bytes) -> dt.datetime:
    """The fetch time stored in the gzip header (RFC 1952: MTIME, bytes 4-7, little-endian)."""
    secs = struct.unpack("<I", gz[4:8])[0]
    if secs == 0:
        raise BorrowFileError("the stored raw file carries no fetch time in its gzip header")
    return dt.datetime.fromtimestamp(secs, dt.timezone.utc)


def _parse_stored(raw: Path, out: Path) -> pd.DataFrame:
    gz = raw.read_bytes()
    stamp, rows = parse_frame(gzip.decompress(gz).decode("latin-1"))
    if _name(stamp) != raw.name.removesuffix(".txt.gz"):
        raise BorrowFileError(f"{raw.name} holds stamp {stamp}: a file stored under the wrong name")
    df = parse_rows(rows, stamp=stamp, fetched_at=_gz_fetched_at(gz))
    tmp = out.with_name(f".{out.name}.tmp")
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(tmp, index=False, compression="zstd")
    os.replace(tmp, out)
    return df


def store(body: bytes, panels: Path, *, fetched_at: dt.datetime) -> dict:
    """Keep one download. Returns {"status": STORED | ALREADY, "stamp", "rows", "raw", "panel"}.

    ORDER, so a crash at any point leaves nothing a reader can mistake: the raw file first
    (its gzip header holds `fetched_at`, so `first_seen` survives a crash), then the parsed
    file from the raw file, then nothing else. A rerun with the same stamp finds the raw file,
    checks that IBKR still serves the same bytes under it, and writes the parsed file only if
    it is missing."""
    # latin-1 maps every byte to one character and back: the parsed fields are ASCII, and the
    # raw file keeps the bytes exactly as served whatever NAME's encoding is.
    stamp, _rows = parse_frame(body.decode("latin-1"))
    name = _name(stamp)
    raw, out = panels / RAW_DIR / f"{name}.txt.gz", panels / PANEL_DIR / f"{name}.parquet"
    if raw.exists():
        if gzip.decompress(raw.read_bytes()) != body:
            raise BorrowFileError(f"{raw.name} is stored and IBKR now serves different bytes under the same "
                                  f"stamp {stamp}; the stored file is kept, this download is not")
        status = "ALREADY"
    else:
        _atomic(raw, gzip.compress(body, compresslevel=9, mtime=int(fetched_at.timestamp())))
        status = "STORED"
    if not out.exists():
        _parse_stored(raw, out)
    return {"status": status, "stamp": stamp, "rows": len(_rows), "raw": raw, "panel": out}


def unparsed(panels: Path) -> list[Path]:
    """Stored raw files with no parsed file beside them (a parse that failed on an earlier run)."""
    rd, pd_ = panels / RAW_DIR, panels / PANEL_DIR
    if not rd.exists():
        return []
    return [p for p in sorted(rd.glob("usa_*.txt.gz"))
            if not (pd_ / p.name.replace(".txt.gz", ".parquet")).exists()]


def heartbeat(panels: Path, day: dt.date) -> None:
    hp = panels / SEEN
    seen = pd.read_parquet(hp) if hp.exists() else pd.DataFrame({"date": pd.Series([], dtype="datetime64[ns]")})
    if pd.Timestamp(day) not in set(seen["date"]):
        seen = pd.concat([seen, pd.DataFrame({"date": [pd.Timestamp(day)]})], ignore_index=True)
        tmp = hp.with_name(f".{hp.name}.tmp")
        seen.to_parquet(tmp, index=False)
        os.replace(tmp, hp)


# ------------------------------------------------------------------ read (for reports)

def read_panel(panels: Path, syms=None, columns=None) -> pd.DataFrame:
    """Every stored stamp's parsed rows, optionally for some symbols only (a filter pushed into
    the parquet read, so a reader's memory stays small). Raises if nothing is stored: an empty
    frame would read as 'no fees', which is a different statement."""
    import pyarrow.dataset as ds
    d = panels / PANEL_DIR
    files = sorted(d.glob("usa_*.parquet")) if d.exists() else []
    if not files:
        raise BorrowFileError(f"no parsed borrow file under {d}")
    dset = ds.dataset([str(f) for f in files], format="parquet")
    flt = ds.field("sym").isin(list(syms)) if syms is not None else None
    return dset.to_table(columns=columns, filter=flt).to_pandas()


def fee_frame(panel: pd.DataFrame) -> pd.DataFrame:
    """Annual fee in percent, one row per `first_seen` date, one column per symbol: the latest
    stamp first seen that day. A date with no collection has NO row, and a symbol IBKR listed as
    `NA` or did not list that day is NaN: a caller reindexing to its own sessions gets NaN for
    both, which `borrow_charge` reports as uncovered. Nothing is carried forward here."""
    if panel.empty:
        raise BorrowFileError("an empty borrow panel has no fees to report")
    last = panel.groupby("first_seen")["stamp"].transform("max")
    day = panel.loc[panel["stamp"] == last]
    out = day.pivot(index="first_seen", columns="sym", values="feerate").sort_index()
    out.index.name, out.columns.name = "date", None
    return out


# ------------------------------------------------------------------ fetch

def download(url: str = URL) -> bytes:
    """The body, or an exception. Bounded in time and size (module docstring)."""
    import requests     # imported here: shadow/tests import this module and open no socket
    t0, buf = time.monotonic(), bytearray()
    with requests.get(url, stream=True, timeout=(CONNECT_S, READ_S)) as r:
        r.raise_for_status()
        for chunk in r.iter_content(1 << 16):
            buf += chunk
            if len(buf) > MAX_BYTES:
                raise BorrowFileError(f"{url}: more than {MAX_BYTES:,} bytes; refused")
            if time.monotonic() - t0 > DEADLINE_S:
                raise BorrowFileError(f"{url}: not complete after {DEADLINE_S}s; refused")
    return bytes(buf)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m shadow.fetch.ibkr_borrow")
    ap.add_argument("--rebuild", action="store_true",
                    help="parse every stored raw file that has no parsed file; fetch nothing")
    a = ap.parse_args(argv)
    panels = common.panels_dir()
    if a.rebuild:
        todo = unparsed(panels)
        for raw in todo:
            df = _parse_stored(raw, panels / PANEL_DIR / raw.name.replace(".txt.gz", ".parquet"))
            print(f"{raw.name}: {len(df):,} rows parsed")
        print(f"rebuild: {len(todo)} file(s)")
        return 0
    fetched_at = dt.datetime.now(dt.timezone.utc)
    body = download()
    res = store(body, panels, fetched_at=fetched_at)
    left = [p.name for p in unparsed(panels)]
    heartbeat(panels, common.last_closed_date(fetched_at))
    df = pd.read_parquet(res["panel"])
    # a field in neither known form is kept as text and its number left NA; counted here so a
    # new form IBKR starts to use is seen the night it appears, not when a reader trips on it
    odd = int(sum(((df[c].notna()) & (df[c] != "NA")).sum() for c in ("feerate_raw", "rebaterate_raw"))
              + (df["available_raw"].notna() & df["available_gt"].isna()).sum())
    print(f"ibkr_borrow: stamp {res['stamp']:%Y-%m-%d %H:%M:%S} {res['status']}, {res['rows']:,} rows "
          f"(fee NA {int(df['feerate'].isna().sum())}, available '>N' {int(df['available_gt'].notna().sum())}, "
          f"fields in no known form {odd}), first seen {df['first_seen'].iloc[0]:%Y-%m-%d}, "
          f"fetched {fetched_at:%Y-%m-%dT%H:%M:%SZ}"
          + (f"; {len(left)} older stored file(s) unparsed, run --rebuild" if left else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
