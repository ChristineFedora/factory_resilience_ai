from .gate import Denied

def done(db, aid):
    a = db.execute("select status from action where id=?", (aid,)).fetchone()
    if a is None or a["status"] != "APPROVED":
        raise Denied("work can only be recorded for an approved action")
    db.execute("update action set status='DONE' where id=?", (aid,))
