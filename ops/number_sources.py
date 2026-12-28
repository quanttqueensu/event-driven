"""Every number the live books run on, and where it came from: `ops/number_sources.csv`.

WHY. The team lead asked on 2026-12-24 that "every number is backed by something". A list made
once goes stale the first time somebody adds a constant, so this module reads the settings files
and the live modules again on every run and compares them with the list. A number nobody has
classed fails the test (ops/tests/test_number_sources.py); so does a row whose number is gone.

The list holds each number's NAME, never its value: the value lives in one place, the file named
in `file`, and a copy here would drift (CLAUDE.md: "never write the literal").

CLASSES
  evidence     a measurement, a test or a calculation backs it; `source` names the file
  fact         a rule of an exchange, a broker or a margin schedule
  ruling       the team lead chose it; `source` names the record
  unsupported  no reason was found, or the reason given no longer holds; `note` says which
  plumbing     a timeout, a page size, a tolerance: it cannot change what the book holds, only
               whether a job finishes. Its reason is the comment beside it.
A source starting `private:` names a report in the team lead's private store (docs/SYSTEM.md
section 5, 2026-11-24): this repository is public, so the list says a check was made, not what it showed.
`stale` = yes marks a number whose reason was sound once and has since been overtaken.

LIMITS. Settings files are read whole, except notes and the `evidence` record. Modules are read by
their top-level assignments, so a literal inside a function is not found by itself: the ones known
to matter in the core sleeve are listed by hand with the exact text in `key`, after `text:`, and
the check is that the text is still in the file.

    python3 -m ops.number_sources          # counts by class, and the unsupported ones by name
"""
from __future__ import annotations

import ast
import csv
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REGISTER = REPO / "ops" / "number_sources.csv"
FIELDS = ("file", "key", "class", "stale", "source", "note")
CLASSES = ("evidence", "fact", "ruling", "unsupported", "plumbing")
SETTINGS = ("ops/specs/cef_discount.frozen.json", "ops/specs/c4_families.frozen.json",
            "ops/books/cef_discount_book.json", "ops/books/c4_families_book.json",
            "ops/sleeves/events_sleeves.json", "ops/twin/ibkr_twin.json")
MODULES = ("shadow/signals/specdiv.py", "shadow/signals/uit_termination.py", "shadow/signals/cef_exdate.py",
           "shadow/signals/pead.py", "quantt/twin/config.py", "quantt/twin/quarantine.py",
           "quantt/twin/hold_one.py", "quantt/twin/announced.py",
           "quantt/session/gate.py", "quantt/sleeves/promote.py", "quantt/sleeves/run.py",
           "quantt/broker/ibkr.py")
TEXT = "text:"
PRIVATE = "private:"           # research written since 2026-11-24 is not in this public repository


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def settings_keys(node, prefix: str = "") -> set[str]:
    """Dotted names of the numeric leaves. A list of objects is `name[]`, so ten sleeves are one row
    a field. Keys starting with `_` are notes; `evidence` is a record of old results, read by no order."""
    if isinstance(node, dict):
        out: set[str] = set()
        for k, v in node.items():
            if not k.startswith("_") and k != "evidence":
                out |= settings_keys(v, f"{prefix}.{k}" if prefix else k)
        return out
    if isinstance(node, list):
        if any(isinstance(x, dict) for x in node):
            return set().union(*(settings_keys(x, prefix + "[]") for x in node))
        return {prefix} if any(_is_number(x) for x in node) else set()
    return {prefix} if _is_number(node) else set()


def _is_decimal(n) -> bool:
    """`Decimal("0.35")`: the number is inside a string, so the constants alone miss it."""
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "Decimal"


def module_names(source: str) -> set[str]:
    """Top-level CAPITALS assigned from an expression with a number written in it. A subscript is
    skipped (`parents[1]` is a path, not a setting)."""
    out: set[str] = set()
    for n in ast.parse(source).body:
        if isinstance(n, ast.Assign):
            targets, value = n.targets, n.value
        elif isinstance(n, ast.AnnAssign) and n.value is not None:
            targets, value = [n.target], n.value
        else:
            continue
        inner = list(ast.walk(value))
        if any(isinstance(x, ast.Subscript) for x in inner) or \
                not any(_is_decimal(x) or (isinstance(x, ast.Constant) and _is_number(x.value)) for x in inner):
            continue
        for t in targets:
            for x in ast.walk(t):
                if isinstance(x, ast.Name) and x.id.lstrip("_").isupper():
                    out.add(x.id)
    return out


def found(repo: Path = REPO) -> set[tuple[str, str]]:
    """Every (file, name) the live books read today."""
    out = {(f, k) for f in SETTINGS for k in settings_keys(json.loads((repo / f).read_text()))}
    return out | {(f, k) for f in MODULES for k in module_names((repo / f).read_text())}


def read_register(path: Path = REGISTER) -> list[dict]:
    with open(path, newline="") as f:
        r = csv.DictReader(f)
        if tuple(r.fieldnames or ()) != FIELDS:
            raise ValueError(f"{path.name}: columns are {r.fieldnames}, expected {FIELDS}")
        return list(r)


def problems(rows: list[dict], have: set[tuple[str, str]], repo: Path = REPO) -> list[str]:
    """What is wrong with the list, one line each. Empty means every number is classed and sourced."""
    out: list[str] = []
    seen = Counter((r["file"], r["key"]) for r in rows)
    out += [f"listed {n} times: {f} {k}" for (f, k), n in seen.items() if n > 1]
    by_hand = {(r["file"], r["key"]) for r in rows if r["key"].startswith(TEXT)}
    out += [f"not in ops/number_sources.csv: {f} {k}" for f, k in sorted(have - set(seen))]
    out += [f"no longer in the file: {f} {k}" for f, k in sorted(set(seen) - have - by_hand)]
    for f, k in sorted(by_hand):
        if not (repo / f).is_file() or k[len(TEXT):] not in (repo / f).read_text():
            out.append(f"text no longer in the file: {f} {k}")
    for r in rows:
        who = f"{r['file']} {r['key']}"
        if r["class"] not in CLASSES:
            out.append(f"{who}: class {r['class']!r} is not one of {CLASSES}")
        if r["stale"] not in ("", "yes"):
            out.append(f"{who}: stale is {r['stale']!r}; it must be empty or yes")
        if r["class"] == "unsupported":
            if not r["note"]:
                out.append(f"{who}: unsupported, and the note does not say why")
        elif not r["source"]:
            out.append(f"{who}: class {r['class']} names no source")
        if r["source"] and not r["source"].startswith(PRIVATE) and not (repo / r["source"]).exists():
            out.append(f"{who}: source {r['source']} does not exist")
    return out


def main() -> int:
    rows = read_register()
    bad = problems(rows, found())
    n = Counter(r["class"] for r in rows)
    print(f"{len(rows)} numbers: " + ", ".join(f"{n[c]} {c}" for c in CLASSES) + f"; {sum(r['stale'] == 'yes' for r in rows)} stale")
    for r in rows:
        if r["class"] == "unsupported" or r["stale"]:
            print(f"  {'stale' if r['stale'] else 'unsupported':<12}{r['file']}  {r['key']}: {r['note']}")
    for b in bad:
        print("PROBLEM", b)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
