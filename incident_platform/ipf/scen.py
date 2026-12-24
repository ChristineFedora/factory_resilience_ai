import json
from . import db as dbm, gen
from .engine import Eng

def setup(db, s):
    """Adds the scenario's own assets, links, order, parts and batches on top of the background data."""
    for a in s["assets"]:
        db.execute("insert or ignore into asset values (?,?,?,?)", (a[0], a[0], a[1], "P0"))
    for src, dst in s["links"]:
        db.execute("insert or ignore into link values (?,?,?)", (src, dst, "feeds"))
    o = s["order"]
    db.execute("insert into orders values (?,?,?)", (o["id"], o["qty"], o["due"]))
    for p in s.get("parts", []):
        db.execute("insert into parts values (?,?,?,?)", tuple(p))
    for b in s.get("batches", []):
        db.execute("insert into batch values (?,?,?,?,?,?)", tuple(b))
    for h in s.get("history", []):
        db.execute("insert or ignore into history values (?,?,?,?,?)", tuple(h))
    db.commit()

def run(path, cfg, seed=1, dbpath=":memory:", until=None, ai=None, **gen_kw):
    """Always starts from a clean database, so the same scenario can be replayed any number of times."""
    db = dbm.connect(dbpath)
    gen.make(db, seed, **gen_kw)
    s = json.load(open(path))
    setup(db, s)
    eng = Eng(db, cfg, ai) if ai else Eng(db, cfg)
    for ev in sorted(s["events"], key=lambda e: e["t"]):     # stable: file order breaks ties
        if until is None or ev["t"] <= until:
            eng.handle(ev)
    return eng
