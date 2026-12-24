from ipf import config, scen, brief

CFG = config.load()


def run(name, until=None):
    e = scen.run(f"scenarios/{name}.json", CFG, until=until)
    return e, brief.ctx(e.db, CFG, e.graph(), e.cur()["id"] if e.cur() else e.last()["id"])


def test_golden_is_recurring_and_names_the_repeated_cause():
    e, c = run("golden", 1.0)
    r = brief.recurrence(e.db, CFG, c)
    assert r["verdict"] == "Recurring"
    assert any("coolant pressure drop" in ln for ln in r["lines"])


def test_scenario_without_history_is_first_occurrence():
    e, c = run("independent")
    assert brief.recurrence(e.db, CFG, c)["verdict"] == "First occurrence"


def test_action_brief_has_four_lines_and_a_confidence_line():
    e, c = run("golden", 1.0)
    out = brief.for_action(e.db, CFG, c, "REPAIR", "replace M-17 part")
    assert [x[0] for x in out["lines"]] == ["Business issue", "Decision needed", "If approved", "If delayed or rejected"]
    assert 0 <= out["confidence"]["pct"] <= 100 and out["confidence"]["text"] and out["confidence"]["basis"]


def test_close_brief_uses_the_validation_result():
    e, c = run("golden")
    out = brief.for_action(e.db, CFG, c, "CLOSE", "")
    assert out["confidence"]["pct"] == 100 and "quality check passed" in out["confidence"]["text"]
