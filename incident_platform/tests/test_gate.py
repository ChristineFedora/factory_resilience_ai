import pytest
from ipf import config, db as dbm, gate

CFG = config.load()

def fresh(kind="REPAIR"):
    db = dbm.connect()
    gate.add_action(db, "I1", "A1", kind, 0)
    return db

def status(db): return db.execute("select status from action where id='A1'").fetchone()[0]

def test_wrong_role_denied_and_plant_manager_cannot_approve_safety():
    db = fresh()
    with pytest.raises(gate.Denied): gate.decide(db, CFG, "A1", "quinn", "APPROVE", 0)
    with pytest.raises(gate.Denied): gate.decide(db, CFG, "A1", "pat", "APPROVE", 0)
    with pytest.raises(gate.Denied): gate.decide(db, CFG, "A1", "nobody", "APPROVE", 0)

def test_repair_needs_both_roles_and_backup_counts():
    db = fresh()
    gate.decide(db, CFG, "A1", "dee", "APPROVE", 0)          # dee is a backup safety user
    assert status(db) == "AWAITING_APPROVAL"
    gate.decide(db, CFG, "A1", "mia", "APPROVE", 0)
    assert status(db) == "APPROVED"

def test_duplicate_click_is_ignored():
    db = fresh("RESTART")
    assert gate.decide(db, CFG, "A1", "sam", "APPROVE", 0) == "APPROVE"
    assert gate.decide(db, CFG, "A1", "dee", "APPROVE", 0) == "duplicate"   # same role, same version
    assert db.execute("select count(*) from approval").fetchone()[0] == 1

def test_changed_proposal_does_not_inherit_old_approvals():
    db = fresh()
    gate.decide(db, CFG, "A1", "sam", "APPROVE", 0)
    gate.revise(db, "A1")
    assert not gate.is_approved(db, CFG, "A1")
    gate.decide(db, CFG, "A1", "sam", "APPROVE", 1)
    gate.decide(db, CFG, "A1", "mia", "APPROVE", 1)
    assert gate.is_approved(db, CFG, "A1")

def test_returned_action_cannot_be_approved_later():
    db = fresh()
    gate.decide(db, CFG, "A1", "sam", "RETURN", 0)
    assert status(db) == "RETURNED"
    with pytest.raises(gate.Denied): gate.decide(db, CFG, "A1", "mia", "APPROVE", 1)
