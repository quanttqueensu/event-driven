"""The crash budget with and without C4's energy hedge (a short in AMLP), which trades in C4's own ledger row: the short
gains in the March 2020 week, so it adds room, and a short the broker refused is not in the ledger and adds none.
The first test runs whole sessions on fixtures; the second uses the committed settings and table. On the code before
the budget both fail, because the key is refused."""
import pytest

from quantt.sleeves import config, crash_budget as cb
from quantt.sleeves.net import SleevePlan
from quantt.sleeves.run import REPO
from quantt.sleeves.tests.test_crash_budget import C4, TABLE, bbb, w, world  # noqa: F401  `w`: the world fixture

HEDGED = TABLE + "AMLP,c4,-0.4,\n"


@pytest.mark.parametrize("short, room, bought", [(0, 150, 10), (-20, 230, 15), (-60, 390, 20)])
def test_the_hedge_in_c4s_row_adds_its_gain_to_the_room(w, short, room, bought):  # noqa: F811
    world(w, c4={**C4, "AMLP": short}, key={"other_loss_usd": 400}, table=HEDGED, px={"AMLP": 10.0})
    q, p = bbb(w)                                            # each share short gains 10 x 0.4; b needs 300 for its 20
    r = p["crash_budget"]
    assert r["room_usd"] == pytest.approx(room) and q == bought and "refused" not in r


def test_the_committed_settings_cut_a_full_list_less_with_the_hedge_on():
    folder = REPO / "ops" / "sleeves"
    book = config.load(folder / "events_sleeves.json")
    cfg = book.crash_budget
    size = next(s.capital_usd for s in book.sleeves if s.slug == "uit_termination_big_sale")
    assert cfg.mode == "apply" and cfg.sleeves == ("uit_termination_big_sale",)      # the size never goes in without it
    want = {f"F{i}": int(size / 20) for i in range(20)}
    got = {}
    for hedge in (0, 7500, 20000):
        held = {"cef": {"PTY": 8000}, "c4": {"KYN": 15000, "AMLP": -hedge}}          # dollars, at a close of 1
        plans, rec = cb.run(cfg, [SleevePlan(cfg.sleeves[0], "decided", "", dict(want), 0)], {}, dict.fromkeys(want, 1.0),
                            folder, lambda: (held, {"PTY": 1.0, "KYN": 1.0, "AMLP": 1.0}))
        assert "refused" not in rec and rec["applied"]
        got[hedge] = (rec["room_usd"], sum(plans[0].targets.values()))
    ret = cb.read_table(folder / cfg.table)["AMLP"]["ret"]
    assert got[7500][0] - got[0][0] == pytest.approx(-ret * 7500) and got[20000][0] - got[0][0] == pytest.approx(-ret * 20000)
    assert 0 < got[0][1] < got[7500][1] <= got[20000][1] <= size
