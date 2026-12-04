"""BOOK FILES ACROSS TWO CLONES (install_vm.py; the ops tab, 2026-12-04).

The IBKR twin runs from its own clone but reads three book files from the books' clone, through the
events runner's loader, which refuses a top-level key it does not know. A books release that adds one
(the deal screen's `deal_screen`) while the installed twin is older would make every twin send refuse,
so no book would trade. The core's install, the one that checks the shared clone out, now runs the
installed twin's own python and tree on the TAG's copies of those files before the checkout, and
refuses on a refusal. The first test fails on 0cb9f4f, whose installer checks the release out.

Hermetic: test_install_vm's fake VM (local git, tmp dirs, a recording systemd). The one real process
is the twin's loader, run with this interpreter from this repository's tree, as the VM would run it
from the twin's clone; it reads three files and opens no socket.
"""
from __future__ import annotations

import json
import subprocess
import sys

from quantt.deploy import install_vm as iv
from quantt.deploy.tests.test_install_vm import REAL_REPO
from quantt.deploy.tests.test_install_vm import world  # noqa: F401  (the fixture)
from quantt.twin import books


def _release(extra_key=None):
    """The three files the twin reads, as released (less `broker`, as test_install_vm_switch does, so
    the switch to IBKR is not what is tested here), with `extra_key` added to the events book file."""
    def change(d):
        for rel in iv.TWIN_BOOK_FILES:
            doc = json.loads((REAL_REPO / rel).read_text())
            doc.pop("broker", None)
            if extra_key and rel.endswith("events_sleeves.json"):
                doc[extra_key] = {"mode": "off"}
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(json.dumps(doc, indent=1))
    return change


def _twin_loaded(world, exec_start=f"{sys.executable} -B -m quantt.twin send", tree=REAL_REPO):
    world.cmds.loaded[iv.TWIN_SEND_UNIT] = {"Service": [("WorkingDirectory", str(tree)), ("ExecStart", exec_start)]}


def _runs_the_twins_python(world):
    """run_cmd: the fake systemd, except that the twin's loader really runs."""
    ran = []

    def run(args):
        if args and args[0] == sys.executable:
            ran.append(args)
            return subprocess.run(args, capture_output=True, text=True)
        return world.cmds(args)
    return run, ran


def test_a_release_the_installed_twin_cannot_read_is_refused_before_the_checkout(world, capsys):
    world.commit_and_tag("v2", _release("deal_screen"))
    _twin_loaded(world)
    run, ran = _runs_the_twins_python(world)
    head = world.head()
    rc, out = world.run("--apply", tag="v2", run_cmd=run, capsys=capsys)
    assert rc == 2 and "refuses v2's book files" in out and "deal_screen" in out, out
    assert "no book would trade" in out and ran
    assert world.head() == head                       # the clone was not checked out


def test_a_release_the_installed_twin_reads_installs_and_says_so(world, capsys):
    world.commit_and_tag("v2", _release())
    _twin_loaded(world)
    run, ran = _runs_the_twins_python(world)
    rc, out = world.run("--apply", tag="v2", run_cmd=run, capsys=capsys)
    assert rc == 0, out
    assert f"the IBKR twin at {REAL_REPO} reads v2's book files: events minimum" in out and len(ran) == 1
    assert world.head() == world.tag_commit("v2")


def test_without_a_twin_nothing_is_run_and_the_plan_is_unchanged(world, capsys):
    world.commit_and_tag("v2", _release("deal_screen"))
    run, ran = _runs_the_twins_python(world)
    rc, out = world.run("--apply", tag="v2", run_cmd=run, capsys=capsys)
    assert rc == 0 and not ran and "book files" not in out, out


def test_a_twin_unit_of_another_shape_is_refused_by_name(world, capsys):
    world.commit_and_tag("v2", _release())
    _twin_loaded(world, exec_start="/bin/true")
    rc, out = world.run("--apply", tag="v2", capsys=capsys)
    assert rc == 2 and "cannot tell which tree and python quantt-twin-send.service runs" in out, out


def test_the_staging_form_of_the_twin_unit_names_its_python(world):
    _twin_loaded(world, exec_start=f"/usr/bin/env DRY_RUN=1 QUANTT_TWIN_STAGING=1 {sys.executable} -B -m quantt.twin send")
    assert iv.twin_tree_and_python(world.cmds) == (str(REAL_REPO), sys.executable)


def test_the_files_are_the_twins_own_list():
    assert iv.TWIN_BOOK_FILES == books.BOOKS_CLONE_FILES
