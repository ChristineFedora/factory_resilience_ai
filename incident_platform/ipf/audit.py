import json, hashlib

def log(db, inc, t, actor, kind, data=None):
    db.execute("insert into audit(inc,t,actor,kind,data) values (?,?,?,?,?)",
               (inc, t, actor, kind, json.dumps(data or {}, sort_keys=True)))

def digest(db):
    # fingerprint of the whole audit trail, used to prove two runs are identical
    h = hashlib.sha256()
    for r in db.execute("select inc,t,actor,kind,data from audit order by id"):
        h.update(repr(tuple(r)).encode())
    return h.hexdigest()[:16]
