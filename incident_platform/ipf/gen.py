import random

def make(db, seed=1, plants=2, lines=2, machines=3, hist=20):
    """Synthetic background data. Same seed -> same data."""
    r = random.Random(seed)
    ms = []
    for p in range(1, plants + 1):
        P = f"P{p}"
        db.execute("insert into asset values (?,?,?,?)", (P, P, "plant", P))
        for l in range(1, lines + 1):
            L, S, O = f"{P}-L{l}", f"{P}-L{l}-COOL", f"{P}-L{l}-ORD"
            for a, k in ((L, "line"), (S, "system"), (O, "order")):
                db.execute("insert into asset values (?,?,?,?)", (a, a, k, P))
            db.execute("insert into link values (?,?,?)", (L, O, "feeds"))
            db.execute("insert into orders values (?,?,?)", (O, r.randint(200, 800), 8.0))
            for m in range(1, machines + 1):
                M = f"{L}-M{m}"
                ms.append(M)
                db.execute("insert into asset values (?,?,?,?)", (M, M, "machine", P))
                db.execute("insert into link values (?,?,?)", (S, M, "feeds"))
                db.execute("insert into link values (?,?,?)", (M, L, "feeds"))
                db.execute("insert into metric values (?,?,?,?)", (M, "vibration", 0.0, round(r.uniform(2, 5), 1)))
        db.execute("insert into parts values (?,?,?,?)", ("PART-A", P, r.randint(0, 5), r.choice([2, 4, 6])))
        for k in range(3):
            db.execute("insert into tech values (?,?,?)", (f"{P}-T{k+1}", P, 0.0))
    causes = ["bearing wear", "coolant fault", "sensor drift", "power dip", "belt slip"]
    for i in range(hist):
        db.execute("insert into history values (?,?,?,?,?)", (f"H{i+1}", r.choice(ms), r.choice(causes), r.choice(["replace", "adjust", "clean"]), (i + 1) * 11))
    db.commit()
    return {"assets": db.execute("select count(*) c from asset").fetchone()["c"], "history": hist}
