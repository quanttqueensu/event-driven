"""C4's spec as it was before the hedge (v5.20261103), rebuilt from the live file by undoing the switch-on.

WHY. Many tests pin C4's book as it was before `partnership_hedge`: committed measures made on v5's exact bytes, and
sessions replayed against older code, which has no hedge to price. They keep testing that book. Rebuilding it from
the live file, and checking its hash, also proves the switch-on changed the key, the ids and nothing else."""
import hashlib
import json
import re
from pathlib import Path

SPEC = Path(__file__).resolve().parents[3] / "ops" / "specs" / "c4_families.frozen.json"
V5_SHA = "65c19a9e498fb917cf5d7ba4ca3cc87129d9ba4242ec3018455bce4ab55d1d10"      # the file at release-20261228-1


def v5_text() -> str:
    s = SPEC.read_text()
    for pat, new in ((r'"c4_families\.v6\.20261229"', '"c4_families.v5.20261103"'),
                     (r'"v6\.20261229 = .*? kept as written: v5\.20261103 = ', '"v5.20261103 = '),
                     (r',\n  "partnership_hedge": \{[^\n]*\},\n  "_partnership_hedge_note": "[^\n]*"\n', '\n'),
                     (r'"_supersedes": "c4_families\.v5\.20261103"', '"_supersedes": "c4_families.v4.20261102"')):
        s, n = re.subn(pat, lambda _: new, s, count=1)
        if n != 1:
            raise AssertionError(f"the live C4 spec has no {pat!r}")
    got = hashlib.sha256(s.encode()).hexdigest()
    if got != V5_SHA:
        raise AssertionError(f"the live C4 spec less the switch-on is sha256 {got}, not v5's: something else moved")
    return s


def v5_spec() -> dict:
    return json.loads(v5_text())


def v5_file(folder: Path) -> Path:
    p = Path(folder) / SPEC.name
    p.write_text(v5_text())
    return p
