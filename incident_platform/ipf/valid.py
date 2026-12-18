def run(db, cfg, inc, batch, pct, t):
    ok = pct <= cfg["validation_limit"]
    db.execute("insert into validation(inc,batch,pct,lim,result,t) values (?,?,?,?,?,?)",
               (inc, batch, pct, cfg["validation_limit"], "PASS" if ok else "FAIL", t))
    return ok

def last_ok(db, inc):
    r = db.execute("select result from validation where inc=? order by id desc limit 1", (inc,)).fetchone()
    return bool(r and r["result"] == "PASS")
