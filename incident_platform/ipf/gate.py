import sqlite3

class Denied(Exception):
    pass

def need(cfg, kind):
    return cfg["approvals"][kind]

def add_action(db, inc, aid, kind, t, note=""):
    db.execute("insert into action(id,inc,kind,status,ver,note,t0) values (?,?,?,?,?,?,?)",
               (aid, inc, kind, "AWAITING_APPROVAL", 1, note, t))

def is_approved(db, cfg, aid):
    a = db.execute("select * from action where id=?", (aid,)).fetchone()
    if a is None:
        return False
    got = {r["role"] for r in db.execute(
        "select role from approval where action=? and ver=? and valid=1 and decision='APPROVE'", (aid, a["ver"]))}
    return set(need(cfg, a["kind"])) <= got

def decide(db, cfg, aid, user, decision, t):
    a = db.execute("select * from action where id=?", (aid,)).fetchone()
    if a is None:
        raise Denied("no such action")
    role = cfg["users"].get(user)
    if role not in need(cfg, a["kind"]):
        raise Denied(f"{user} ({role}) cannot decide {a['kind']}")
    if db.execute("select 1 from approval where action=? and ver=? and role=?", (aid, a["ver"], role)).fetchone():
        return "duplicate"                   # a repeated click is ignored, not an error
    if a["status"] != "AWAITING_APPROVAL":
        raise Denied(f"action is {a['status']}, not awaiting approval")
    try:
        db.execute("insert into approval(action,ver,role,who,decision,t) values (?,?,?,?,?,?)",
                   (aid, a["ver"], role, user, decision, t))
    except sqlite3.IntegrityError:
        return "duplicate"
    if decision == "RETURN":
        db.execute("update action set status='RETURNED' where id=?", (aid,))
    elif decision == "REJECT":
        db.execute("update action set status='REJECTED' where id=?", (aid,))
    elif is_approved(db, cfg, aid):
        db.execute("update action set status='APPROVED' where id=?", (aid,))
    return decision

def revise(db, aid):
    """A material change makes a new version. Old approvals stop counting."""
    db.execute("update approval set valid=0 where action=?", (aid,))
    db.execute("update action set ver=ver+1, status='AWAITING_APPROVAL' where id=?", (aid,))
