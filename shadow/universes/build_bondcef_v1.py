"""Build `bondcef_v1.csv`: listed closed-end funds, each classed municipal, taxable bond or other.

    QUANTT_ENV_FILE=<env file> python3 -m shadow.universes.build_bondcef_v1

WHY A PUBLIC BUILD. The book `bondcef_taxloss_season` trades municipal and taxable bond CEFs.
The research classed them on CRSP, whose rows are licensed and stay out of this repository, so
the list is rebuilt here from public sources only, and committed (the VM holds no EDGAR contact,
like `build_uit_terminations_v1`). Nothing is typed by hand.

WHAT IS A LISTED CLOSED-END FUND HERE, all four true:
  1. its CIK filed a shareholder report, form N-CSR or N-CSRS, in the EDGAR quarterly form
     indexes of the last INDEX_QUARTERS quarters (a registered management investment company;
     a BDC files 10-K instead and is not one);
  2. it filed no open-end form (485APOS, 485BPOS, 485BXT, N-1A) in those quarters (that drops
     mutual funds and ETFs, which file N-CSR too);
  3. the SEC's ticker file (`company_tickers_exchange.json`) gives it a ticker of one to five
     letters on an exchange (not OTC, not blank);
  4. Nasdaq Trader's symbol directory lists that ticker today, not as an ETF and not as a test
     issue, under a security name that is the fund's common shares: a name with a coupon
     ("6.50%"), "Notes due", "Preferred Stock", "Preferred Shares" or "Term Preferred" is one of
     the fund's preferred or debt listings, which the SEC file maps to the same CIK.

THE CLASS, from the fund's SEC name and its distributions, the research's rules carried to
public names (CRSP's names are abbreviated; these are written out, so the name is first put in
capitals with punctuation turned into spaces, which lets "Tax-Free" meet "TAX FREE"):
  municipal     the name matches MUNI_RX and not NOT_MUNI_RX. The research also admitted a
                fund on its distributions' CRSP tax code; no public file carries that code per
                distribution, so the name is the whole rule here.
  taxable bond  not municipal; distributions on at least MONTHLY_MIN distinct ex-dates in the
                DIST_DAYS days before the build (more than half of the year's months: the
                research's "more than half of its distributions monthly"), from Alpaca's
                corporate-actions feed; and the name matches neither EQ_RX nor BDC_RX. The
                read-only facade returns no special or capital-gains flag, so every
                distribution's ex-date counts; a quarterly payer with two extra payments still
                has fewer than MONTHLY_MIN dates.
  other         everything else, written with its reason so the exclusion can be audited.
A fund Alpaca lists no distribution for is "other (no distribution on the feed)": absence on
the feed is not proof of none (the client's docstring), so those rows are printed for a check.

ONE CHANGE TO THE RESEARCH'S WORDS, found by reading names (no return was read): EQ_RX's
"MEDIA", meant for media-sector equity funds, is a substring of "INTERMEDIATE", which CRSP
abbreviates and a full name does not; it is written (?<!INTER)MEDIA here, so an intermediate-
duration bond or preferred fund is not taken for a media fund. Every other word is unchanged.
On full names the research's words also reach funds CRSP's abbreviations let through ("Real
Estate", "Allocation", "Total Return", "Premium", "Resources", "Energy Infrastructure"); those
funds are "other" here, as the words intend.

The file is a snapshot dated in its `built` column. The book's price, volume and share-count
floors are applied at decision time by the signal, not here.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "bondcef_v1.csv"
CACHE = Path.home() / "quantt_research" / "bondcef_v1" / "edgar_cache"
ARCHIVES = "https://www.sec.gov/Archives/"
TICKERS_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
NASDAQ_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/{}.txt"
NASDAQ_FILES = {"nasdaqlisted": "Symbol", "otherlisted": "ACT Symbol"}
INDEX_QUARTERS = 5
CURRENT_INDEX_MAX_AGE_S = 6 * 3600
TICKERS_MAX_AGE_S = 24 * 3600
DIST_DAYS = 365
MONTHLY_MIN = 7
REPORT_FORMS = ("N-CSR", "N-CSRS", "N-CSR/A", "N-CSRS/A")
OPEN_END_FORMS = ("485APOS", "485BPOS", "485BXT", "N-1A", "N-1A/A")
INDEX_ROW = re.compile(r"^(N-CSRS?(?:/A)?|485APOS|485BPOS|485BXT|N-1A(?:/A)?)\s+(.+?)\s+(\d+)\s+(\d{4}-\d\d-\d\d)\s+(edgar/\S+)\s*$")
SYMBOL = re.compile(r"[A-Z]{1,5}")
NOT_COMMON = re.compile(r"\d(?:\.\d+)?\s?%|\bNotes?\s+due\b|Preferred\s+(?:Stock|Shares)|Term\s+Preferred", re.I)
COLS = ["symbol", "group", "reason", "cik", "name", "security_name", "exchange", "n_dist", "built"]

# The research's regular expressions (desk research, rules fixed before any return was read),
# unchanged. They are matched against the normalised SEC name.
MUNI_RX = re.compile(r"MUN|\bMN\b|\bMU\b|TAX[ -]?FREE|TX[ -]?FR|\bTF\b|TAX[ -]?EXEMPT|TAX[ -]?EX\b|TX[ -]?EX")
NOT_MUNI_RX = re.compile(r"TAXABLE|TAX MUN BD|BUILD AMERICA|BLD AM|EQUITY|BALANCED|HEALTH SCI")
EQ_RX = re.compile(
    r"EQUITY|EQU\b|\bEQ\b|DIVIDEND|\bDIV\b|DIVD|DIVID|GROWTH|STOCK|REAL ESTATE|REAL EST|RLTY|"
    r"REALTY|REIT|REAL ASSET|ENERGY|ENGY|MLP|M L P|MIDSTREAM|UTIL|OPTION|BUY.?WR|BUYWRITE|PREMIUM|"
    r"HEALTH|HLTH|TECH|GOLD|NATURAL|NAT RES|INFRAST|INFRA|SMALL|CONVERT|CONV\b|\bCV\b|VALUE|"
    r"FOCUS|CHINA|JAPAN|KOREA|INDIA|ASIA|LATIN|\bEUR\b|EUROPE|RUSSIA|GERMAN|MEXICO|BRAZIL|ISRAEL|"
    r"THAI|TAIWAN|SINGAPORE|CHILE|TURKISH|IRISH|SWISS|ITALY|SPAIN|AUSTRALIA|TOTAL RETURN|"
    r"TOT RET|TAX ADV|TAX MNGD|TAX MANAGED|BALANCED|ALLOC|COVERED|CALL|PHARM|BANK|PETROLEUM|RESOURCES|"
    r"COMMODIT|SOCIAL|INNOV|SCIENCE|BIOTECH|(?<!INTER)MEDIA|TELECOM|WATER|ENVIRON|CLEAN|NEUTRAL|"
    r"ARBITRAGE|MERGER|EXPRESS|BLDR|BUILDER|ALTABA|ENGEX|SOURCE CAPITAL|CORNERSTONE|RL EST|REAL\b|SELECT INC")
BDC_RX = re.compile(
    r"CAPITAL CORP|CAP CORP|FINANCE CORP|FINANCE INC|FINL CORP|B D C|\bBDC\b|INVESTMENT CORP|"
    r"INVT CORP|LENDING|PHENIX|GLADSTONE|MAIN STREET|PROSPECT CAPITAL|SPECIALTY LENDING")


# ------------------------------------------------------------------ pure rules (tested)

def normalise(name: str) -> str:
    """Capitals, every character but letters, digits and '&' turned into a space, spaces collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9&]", " ", (name or "").upper())).strip()


def index_rows(text: str) -> list[dict]:
    """The report-form and open-end-form rows of one quarterly EDGAR form index."""
    out = []
    for ln in text.splitlines():
        m = INDEX_ROW.match(ln)
        if m:
            out.append({"form": m.group(1), "company": m.group(2).strip(), "cik": int(m.group(3)),
                        "filed": m.group(4)})
    return out


def quarters(last: dt.date, n: int) -> list[tuple[int, int]]:
    """The n calendar quarters ending with the one holding `last`, oldest first."""
    y, q = last.year, (last.month - 1) // 3 + 1
    out = []
    for _ in range(n):
        out.append((y, q))
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    return out[::-1]


def classify(name: str, n_dist: int | None) -> tuple[str, str]:
    """(group, reason) for one fund. `n_dist` is the number of distinct distribution ex-dates in
    the DIST_DAYS days before the build (None if the feed listed none)."""
    nm = normalise(name)
    if MUNI_RX.search(nm) and not NOT_MUNI_RX.search(nm):
        return "muni", "name"
    if EQ_RX.search(nm):
        return "other", "equity, real-asset or option word in the name"
    if BDC_RX.search(nm):
        return "other", "BDC word in the name"
    if n_dist is None:
        return "other", "no distribution on the feed"
    if n_dist < MONTHLY_MIN:
        return "other", f"{n_dist} distributions in {DIST_DAYS} days: not monthly"
    return "taxable_bond", "monthly, no equity word"


def listed_funds(index: list[dict], tickers: list[list], directory: dict) -> list[dict]:
    """Rules 1-4 of the docstring. `tickers` is the SEC file's `data` ([cik, name, ticker,
    exchange]); `directory` is {symbol: (security name, etf flag)} of non-test listings."""
    report = {r["cik"] for r in index if r["form"] in REPORT_FORMS}
    open_end = {r["cik"] for r in index if r["form"] in OPEN_END_FORMS}
    out = []
    for cik, name, sym, exch in tickers:
        if (cik in report and cik not in open_end and isinstance(sym, str) and SYMBOL.fullmatch(sym)
                and exch not in (None, "", "OTC") and sym in directory and directory[sym][1] == "N"
                and not NOT_COMMON.search(directory[sym][0])):
            out.append({"symbol": sym, "cik": int(cik), "name": name, "security_name": directory[sym][0],
                        "exchange": exch})
    syms = [r["symbol"] for r in out]
    if len(set(syms)) != len(syms):
        raise RuntimeError("the SEC ticker file gives one symbol to two CIKs")
    ciks = [r["cik"] for r in out]
    two = sorted({r["symbol"] for r in out if ciks.count(r["cik"]) > 1})
    if two:
        raise RuntimeError(f"one CIK keeps two common listings after the security-name rule: {two}")
    return sorted(out, key=lambda r: r["symbol"])


def count_exdates(events: list, first: dt.date, last: dt.date) -> dict:
    """{symbol: number of distinct distribution ex-dates in [first, last]}. Two payments on one
    ex-date (an ordinary and a capital-gains one) are one date."""
    seen: dict = {}
    for e in events:
        if first <= e["ex_date"] <= last:
            seen.setdefault(e["symbol"], set()).add(e["ex_date"])
    return {s: len(v) for s, v in seen.items()}


# ------------------------------------------------------------------ network (laptop only)

def _directory() -> dict:
    out = {}
    for f, col in NASDAQ_FILES.items():
        req = urllib.request.Request(NASDAQ_URL.format(f), headers={"User-Agent": "python-urllib"})
        with urllib.request.urlopen(req, timeout=60) as r:          # noqa: S310 (fixed https URL)
            text = r.read().decode("utf-8")
        got = [x for x in csv.DictReader(io.StringIO(text), delimiter="|") if x.get("Security Name")]
        if len(got) < 1000:
            raise RuntimeError(f"{f}: {len(got)} rows; the directory looks truncated")
        for x in got:
            if x.get("Test Issue") != "Y":
                out[x[col]] = (x["Security Name"], x.get("ETF", ""))
    return out


def main(argv=None) -> int:
    from scripts.data.edgar_client import EdgarClient
    from shadow.sources import ReadOnlyData
    today = dt.date.today()
    c = EdgarClient(cache=CACHE)
    index = []
    for y, q in quarters(today, INDEX_QUARTERS):
        current = (y, q) == (today.year, (today.month - 1) // 3 + 1)
        index += index_rows(c.get_text(f"{ARCHIVES}edgar/full-index/{y}/QTR{q}/form.gz",
                                       CURRENT_INDEX_MAX_AGE_S if current else None))
    tickers = c.get_json(TICKERS_URL, TICKERS_MAX_AGE_S)
    if tickers.get("fields") != ["cik", "name", "ticker", "exchange"]:
        raise RuntimeError(f"the SEC ticker file's fields changed: {tickers.get('fields')}")
    funds = listed_funds(index, tickers["data"], _directory())
    if len(funds) < 200:
        raise RuntimeError(f"only {len(funds)} listed closed-end funds found; refusing to write a list this thin")
    data = ReadOnlyData("cef")
    first = today - dt.timedelta(days=DIST_DAYS)
    events = []
    syms = [f["symbol"] for f in funds]
    for i in range(0, len(syms), 50):
        events += data.distributions(syms[i:i + 50], first, today)
    n = count_exdates(events, first, today)
    rows = []
    for f in funds:
        g, why = classify(f["name"], n.get(f["symbol"]))
        rows.append({**f, "group": g, "reason": why, "n_dist": n.get(f["symbol"], ""), "built": today.isoformat()})
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows({k: r[k] for k in COLS} for r in rows)
    by = {g: sum(r["group"] == g for r in rows) for g in ("muni", "taxable_bond", "other")}
    none = [r["symbol"] for r in rows if r["reason"] == "no distribution on the feed"]
    print(f"report filers {len({r['cik'] for r in index if r['form'] in REPORT_FORMS})} | listed closed-end funds "
          f"{len(funds)} | muni {by['muni']} | taxable bond {by['taxable_bond']} | other {by['other']} | "
          f"EDGAR requests {c.n_requests}, cache hits {c.n_cache_hits} | wrote {OUT.name} ({today})")
    if none:
        print(f"no distribution on Alpaca's feed for {len(none)}: {none}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
