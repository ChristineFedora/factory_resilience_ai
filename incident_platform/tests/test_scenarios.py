import json, pytest
from ipf import config, gate, ledger, graph, scen
from ipf.engine import Eng, Illegal

CFG = config.load()
G = "scenarios/golden.json"

def run(until=None, **kw): return scen.run(G, CFG, until=until, **kw)
def fc(e): return ledger.forecast(e.db, CFG, e.graph(), "ORD-1")

def test_forecast_changes_at_each_checkpoint():
    assert fc(run(0.9))["accepted"] == 382.2 and fc(run(0.9))["gap"] == 217.8     # E1: L-07 only
    assert fc(run(1.0))["accepted"] == 505.05                                      # alternate line approved and planned
    assert fc(run(3.5))["accepted"] == 345.8 and fc(run(3.5))["gap"] == 254.2      # repair stop

def test_held_and_trial_units_never_counted():
    a = ledger.actual(run().db, run().graph(), "ORD-1")
    assert a == {"accepted": 346, "outstanding": 254, "held": 140, "trial": 35}

def test_full_lifecycle_end_state():
    s = run().summary()
    assert (s["status"], s["delivery"], s["reopened"]) == ("CLOSED", "PARTIAL", 1)
    assert s["hypotheses"][0] == ("shared dependency C-1 failing", "High")

def test_pause_changed_evidence_and_failed_validation_path():
    e = run()
    states = [json.loads(r["data"])["to"] for r in e.db.execute("select data from audit where kind='state' order by id")]
    assert "PAUSED_SAFETY" in states and "VALIDATION_FAILED" in states
    assert states.index("PAUSED_SAFETY") < states.index("VALIDATION_FAILED")
    assert states[-1] == "CLOSED"

def test_same_scenario_replays_identically_from_clean_state():
    assert run().summary()["audit_digest"] == run().summary()["audit_digest"]

def test_pending_repair_is_flagged_when_evidence_changes():
    e = run(1.5)
    assert "evidence changed" in e.db.execute("select note from action where id='A-P1'").fetchone()[0]

def test_returned_proposal_pauses_incident_until_verified_evidence_or_inspection():
    assert run(2.0).summary()["status"] == "PAUSED_SAFETY"
    assert run(2.25).summary()["status"] == "INVESTIGATING"

def test_duplicate_event_changes_nothing():
    e = run(0.5)
    n = e.db.execute("select count(*) from evidence").fetchone()[0]
    first = json.load(open(G))["events"][1]
    assert e.handle(first) == "duplicate"
    assert e.db.execute("select count(*) from evidence").fetchone()[0] == n

def test_illegal_actions_are_refused_and_leave_no_trace():
    e = run(0.5)
    with pytest.raises(Illegal): e.handle({"id": "x1", "t": 1, "kind": "propose", "data": {"action": "Z", "type": "CLOSE"}})
    with pytest.raises(gate.Denied): e.handle({"id": "x2", "t": 1, "kind": "plan", "data": {"line": "A-1", "t0": 1, "t1": 2, "rate": 1, "kind": "RUN", "needs": "A-ALT"}})
    assert e.db.execute("select count(*) from inbox where key in ('x1','x2')").fetchone()[0] == 0   # can be retried

def test_cannot_record_work_or_restart_for_unapproved_action():
    e = run(2.0)
    with pytest.raises(gate.Denied): e.handle({"id": "w", "t": 2, "kind": "work_done", "data": {"action": "A-P1"}})

def test_escalation_after_timeout_is_a_flag_not_an_approval():
    e = run(1.5)                                   # repair proposal A-P1 is still pending
    e.handle({"id": "tk", "t": 2.1, "kind": "tick", "data": {}})
    assert e.summary()["escalated"] is True
    assert e.db.execute("select status from action where id='A-P1'").fetchone()[0] == "AWAITING_APPROVAL"

def test_different_scenario_without_shared_dependency():
    s = scen.run("scenarios/independent.json", CFG).summary()
    assert s["status"] == "INVESTIGATING"
    names = [h[0] for h in s["hypotheses"]]
    assert not any("shared dependency" in n for n in names) and len(names) == 2
