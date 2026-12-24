"""One page for every shadow book, from each book's scores.csv. SIMULATED throughout.

WHY THE THRESHOLD: a Sharpe ratio or a correlation on a handful of days is noise that
reads like a result, so neither is printed below MIN_DAYS scored sessions; the cell
says how many days there are instead (CLAUDE.md: a stated gap, never a guess).

Aggregates only. Per-name weights stay in the state directory: the repository is public
(docs/SYSTEM.md section 5, 2026-11-03: "aggregates in repo, rows private").

TWO PAGES (team lead, 2026-11-25: "Keep them off the site"). SCOREBOARD.md, which the public
site copies, carries the books whose file does not say `"public": false`, and is otherwise
the page it always was. SCOREBOARD_ALL.md carries every book, with the stale-decision count
and the pairs; nothing copies it off the VM except the team lead's own daily page.
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import pandas as pd

from .book import Book

MIN_DAYS = 20
PERIODS = 252
SIZES_USD = (1_000_000, 5_000_000, 10_000_000)


def read_scores(state: Path, book: Book) -> pd.DataFrame:
    p = state / book.slug / "scores.csv"
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p, dtype={"detail": str, "decision_asof": str})
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


def stats(book: Book, df: pd.DataFrame) -> dict:
    """Per-book figures on the price-only line (the total-return line beside it)."""
    out = {"slug": book.slug, "started": book.started.isoformat(), "sessions": len(df),
           "scored": 0, "flat": 0, "unmeasured": 0}
    if df.empty:
        return out
    out["flat"] = int((df["status"] == "FLAT").sum())
    out["unmeasured"] = int((df["status"] == "UNMEASURED").sum())
    sc = df[df["status"] == "SCORED"]
    out["scored"] = len(sc)
    out["last"] = df["date"].max().isoformat()
    if sc.empty:
        return out
    r = sc["pnl_price_usd"].astype(float) / book.notional_usd
    out["pnl_price_usd"] = float(sc["pnl_price_usd"].astype(float).sum())
    tot = pd.to_numeric(sc["pnl_total_usd"], errors="coerce")
    # a total with a missing day is not the total
    out["pnl_total_usd"] = float(tot.sum()) if tot.notna().all() else None
    cum = r.cumsum()
    out["max_drawdown"] = float((cum - cum.cummax()).min())
    out["mean_gross"] = float(sc["gross"].astype(float).mean())
    turn = pd.to_numeric(df["turnover"], errors="coerce").dropna()
    out["turnover_per_year"] = float(turn.sum() / len(df) * PERIODS) if len(turn) else None
    if len(sc) >= MIN_DAYS and r.std() > 0:
        out["sharpe"] = float(r.mean() / r.std() * math.sqrt(PERIODS))
    return out


def stale_decisions(df: pd.DataFrame) -> int:
    """Sessions held on a decision older than the freshest that could have filled (the newer one missing or late)."""
    if df.empty:
        return 0
    d = df.sort_values("date").reset_index(drop=True)
    n = 0
    for k in range(1, len(d)):
        held, want = d.at[k, "decision_asof"], str(d.at[k - 1, "prev"])   # the freshest fills at this row's prev
        if isinstance(held, str) and held and held < want:
            n += 1
    return n


def _panels(state: Path, slug: str, asof: str):
    p = state / slug / "decisions" / f"{asof}.json"
    return json.loads(p.read_text()).get("panel_sha256") if p.exists() else None


def same_inputs(pa: dict | None, pb: dict | None) -> bool:
    """True when the panels BOTH decisions read have the same hashes.

    WHY THE SHARED PANELS (2026-12-02). A variant may read one panel more than the book it is
    compared to: specdiv_wait_beta reads specdiv_wait's three panels and a price history for its
    betas. Comparing the whole hash maps would call every such session "different panels" and the
    pair would never compare a session. What the pair must guarantee is that the two books saw the
    same data where they read the same data; the variant's own extra input is the variant. A pair
    with the same panel names (the C4 books) is compared exactly as before, and a missing decision
    file, or no shared panel at all, falls to the whole-map comparison it always had."""
    if pa is None or pb is None:
        return pa == pb
    shared = set(pa) & set(pb)
    if not shared:
        return pa == pb
    return all(pa[k] == pb[k] for k in shared)


def paired(state: Path, a: Book, b: Book) -> tuple[pd.DataFrame, dict]:
    """Sessions both books SCORED on the same decision as-of and the same hashes for the panels both
    read (`same_inputs`); and the rest, counted by reason."""
    fa, fb = read_scores(state, a), read_scores(state, b)
    why = {"not both scored": 0, "different decision": 0, "different panels": 0}
    # A BOOK WITH NO SCORES YET (2026-12-03). `read_scores` returns a frame with no columns for a
    # book that has not been marked, so merging it on "date" raised KeyError and took the whole
    # nightly run down after its decisions and marks: the four capped ex-date books and
    # specdiv_wait_beta, paired on their first night with originals that had scores, failed the
    # runs of 2026-12-02 18:50, 20:50 and 2026-12-03 07:20 (exit 1, SCOREBOARD_ALL.md not
    # rewritten). Every session of the other book is "not both scored", which is what the outer
    # merge would have counted.
    if fa.empty or fb.empty:
        why["not both scored"] = len(fa) + len(fb)
        return pd.DataFrame(), why
    m = fa.merge(fb, on="date", how="outer", suffixes=("_a", "_b")).sort_values("date")
    keep = []
    for _, r in m.iterrows():
        if r.get("status_a") != "SCORED" or r.get("status_b") != "SCORED":
            why["not both scored"] += 1
        elif r["decision_asof_a"] != r["decision_asof_b"]:
            why["different decision"] += 1
        elif not same_inputs(_panels(state, a.slug, r["decision_asof_a"]), _panels(state, b.slug, r["decision_asof_b"])):
            why["different panels"] += 1
        else:
            keep.append(r)
    return pd.DataFrame(keep), why


def _pairs_lines(books: list[Book], state: Path) -> list[str]:
    by = {b.slug: b for b in books}
    rows = []
    for b in books:
        if b.compare_to is None or b.compare_to not in by:
            continue
        pr, why = paired(state, b, by[b.compare_to])
        left = ", ".join(f"{k} {v}" for k, v in why.items())
        if pr.empty:
            rows.append(f"| {b.slug} | {b.compare_to} | 0 | {left} | none | none |")
            continue
        dp = float(pr["pnl_price_usd_a"].astype(float).sum() - pr["pnl_price_usd_b"].astype(float).sum())
        ta, tb = (pd.to_numeric(pr[c], errors="coerce") for c in ("pnl_total_usd_a", "pnl_total_usd_b"))
        dt_ = float(ta.sum() - tb.sum()) if ta.notna().all() and tb.notna().all() else None   # a gap is not a total
        rows.append(f"| {b.slug} | {b.compare_to} | {len(pr)} | {left} | {_fmt(dp, 'usd')} | {_fmt(dt_, 'usd')} |")
    if not rows:
        return []
    return ["", "## Pairs (SIMULATED)", "",
            "Only sessions both books SCORED, on the same decision as-of and the same panel files. Difference = "
            "the book minus the one it is compared to, on the price line and the total-return line.", "",
            "| book | against | paired sessions | left out | P&L price difference | P&L total return difference |",
            "|---|---|---|---|---|---|", *rows]


def correlations(books: list[Book], frames: dict) -> pd.DataFrame | None:
    cols = {}
    for b in books:
        df = frames[b.slug]
        if df.empty:
            continue
        sc = df[df["status"] == "SCORED"]
        if len(sc) >= MIN_DAYS:
            cols[b.slug] = sc.set_index("date")["pnl_price_usd"].astype(float)
    if len(cols) < 2:
        return None
    return pd.DataFrame(cols).corr(min_periods=MIN_DAYS)


def _fmt(v, kind="num") -> str:
    if v is None:
        return "UNMEASURED"
    if kind == "usd":
        return f"{v:+,.0f}"
    if kind == "pct":
        return f"{v:+.2%}"
    return f"{v:.2f}"


def render(books: list[Book], state: Path, *, late: dict, today: dt.date, private: bool = False) -> str:
    frames = {b.slug: read_scores(state, b) for b in books}
    title = "Shadow scoreboard, every book (PRIVATE: never copied to the site)" if private else "Shadow scoreboard"
    stale_h, stale_c = (" stale decisions |", "---|") if private else ("", "")
    lines = [f"# {title} — {today.isoformat()}", "",
             "**Every figure is SIMULATED**: decisions made on live data, filled at the next official close "
             "by assumption, with no cost, borrow or fill risk. It is not evidence of what trading earns "
             f"(`CLAUDE.md`). Sharpe and correlations need {MIN_DAYS} scored sessions. Notional per book is "
             "its own file's `notional_usd`; returns are on that constant notional.", "",
             "| book | started | last | scored | flat | unmeasured | late decisions |" + stale_h + " P&L price | "
             "P&L total return | Sharpe | max drawdown | mean gross | turnover / yr |",
             "|---|---|---|---|---|---|---|" + stale_c + "---|---|---|---|---|---|"]
    if private:
        lines[2:2] = ["A stale decision is a session held on an older decision because the newer one was missing "
                      "or late.", ""]
    for b in books:
        s = stats(b, frames[b.slug])
        sharpe = _fmt(s["sharpe"]) if "sharpe" in s else f"needs {MIN_DAYS} (has {s['scored']})"
        lines.append("| " + " | ".join([
            b.slug + ("" if b.enabled else " (off)"), s["started"], s.get("last", "none"), str(s["scored"]),
            str(s["flat"]), str(s["unmeasured"]), str(len(late.get(b.slug, []))),
            *([str(stale_decisions(frames[b.slug]))] if private else []),
            _fmt(s.get("pnl_price_usd"), "usd") if s["scored"] else "none",
            _fmt(s.get("pnl_total_usd"), "usd") if s["scored"] else "none", sharpe,
            _fmt(s.get("max_drawdown"), "pct") if s["scored"] else "none",
            _fmt(s.get("mean_gross")) if s["scored"] else "none",
            _fmt(s.get("turnover_per_year")) if s["scored"] else "none"]) + " |")
    corr = correlations(books, frames)
    lines += ["", "## Correlation of daily P&L (price line)", ""]
    if corr is None:
        lines.append(f"Not shown: fewer than two books have {MIN_DAYS} scored sessions.")
    else:
        lines.append("| | " + " | ".join(corr.columns) + " |")
        lines.append("|---|" + "---|" * len(corr.columns))
        for i in corr.index:
            lines.append(f"| {i} | " + " | ".join("n/a" if pd.isna(v) else f"{v:+.2f}" for v in corr.loc[i]) + " |")
    if private:
        lines += _pairs_lines(books, state)
    lines += ["", "## Capacity", "",
              "Position size against average daily volume at "
              + ", ".join(f"${s // 1_000_000}M" for s in SIZES_USD)
              + " is UNMEASURED here: the marks carry no volume yet. It is shown in each idea's Explore "
              "result until the marks do.", ""]
    return "\n".join(lines)
