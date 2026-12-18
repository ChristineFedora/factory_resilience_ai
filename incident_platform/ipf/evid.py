def add(db, cfg, inc, label, text, asset, source, t, who=None, verified_by=None):
    if label not in ("CONFIRMED", "SUSPECTED", "MISSING"):
        raise ValueError("bad label")
    if label == "CONFIRMED" and source not in cfg["trusted_sources"] and not verified_by:
        raise ValueError("CONFIRMED needs a trusted source or a verifier")
    d = db.execute("select id from evidence where inc=? and label=? and text=?", (inc, label, text)).fetchone()
    if d:
        return d["id"]
    c = db.execute("insert into evidence(inc,label,text,asset,source,who,verified_by,t) values (?,?,?,?,?,?,?,?)",
                   (inc, label, text, asset, source, who, verified_by, t))
    return c.lastrowid
