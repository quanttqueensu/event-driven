"""The shadow runner's logs are root's (team lead 2026-11-26, "Yes, in Sunday's release").

systemd opens a unit's `append:` log as root and follows a symlink; the old log directory was in the
shadow user's own home, so a link planted there would have root append to any file. These tests fail
on the installer before this change (its LOGS was ${HOME_DIR}/logs, made by the shadow user).
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "shadow" / "deploy" / "install_shadow_vm.sh"
TEXT = SCRIPT.read_text()


def _fn(name: str) -> str:
    m = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", TEXT, flags=re.M | re.S)
    assert m, name
    return m.group(0)


def test_the_logs_are_root_owned_and_not_under_the_shadow_home():
    assert 'LOGS="/var/log/quantt-shadow"' in TEXT
    for ln in TEXT.splitlines():
        if ln.startswith(("StandardOutput=append:", "StandardError=append:")):
            assert ln.split("append:", 1)[1].startswith("${LOGS}/"), ln


def test_the_shadow_user_no_longer_makes_the_log_directory_and_main_makes_it_as_root():
    assert "${LOGS}" not in _fn("step_user")
    main = _fn("main")
    assert main.index("step_user") < main.index("step_logs") < main.index("step_units")


def test_step_logs_refuses_a_symlink_and_a_wrong_mode(tmp_path):
    victim = tmp_path / "victim"
    victim.mkdir()
    head = "\n".join(['set -euo pipefail', 'die() { echo "REFUSED: $*" >&2; exit 2; }', 'step() { :; }',
                      'SVC_USER="$(id -gn)"', _fn("is_log_dir"), _fn("step_logs")])
    os.symlink(victim, tmp_path / "logs")
    r = subprocess.run(["bash", "-c", head + f'\nLOGS="{tmp_path / "logs"}"\nstep_logs'],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "is a symlink" in r.stderr, r.stderr
    (tmp_path / "logs2").mkdir(mode=0o755)
    r = subprocess.run(["bash", "-c", head + f'\nLOGS="{tmp_path / "logs2"}"\nstep_logs'],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "never re-owns" in r.stderr, r.stderr


def test_the_state_chmod_goes_through_a_descriptor_that_refuses_a_link():
    body = _fn("step_user")
    assert 'chmod 700 "${STATE}"' not in body and "O_NOFOLLOW" in body
