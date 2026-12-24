import json, pytest
from ipf import config, scen

CFG = config.load()
NAMES = ["golden", "cascade", "failure", "independent"]


@pytest.mark.parametrize("name", NAMES)
def test_scenario_runs_to_the_end(name):
    scen.run(f"scenarios/{name}.json", CFG)          # must not raise


def test_golden_closes_and_ai_is_not_flagged():
    e = scen.run("scenarios/golden.json", CFG)
    assert e.summary()["status"] == "CLOSED"
    flags = e.db.execute("select count(*) c from hyp where status='CURRENT' and flag=1").fetchone()["c"]
    assert flags == 0


def test_every_hypothesis_has_its_own_calc_band():
    e = scen.run("scenarios/golden.json", CFG)
    rows = e.db.execute("select band, calc from hyp where status='CURRENT'").fetchall()
    assert len({r["calc"] for r in rows}) > 1        # not one band copied to all
