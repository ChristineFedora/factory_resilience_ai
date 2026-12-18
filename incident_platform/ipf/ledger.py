from . import graph

def _in(xs):
    return ",".join("?" * len(xs))

def forecast(db, cfg, g, order):
    """Fractional forecast of accepted units by the due time, from planned RUN segments."""
    o = db.execute("select qty,due from orders where id=?", (order,)).fetchone()
    lines = graph.lines_for(g, db, order)
    raw = 0.0
    if lines:
        for p in db.execute(f"select * from plan where kind='RUN' and line in ({_in(lines)})", lines):
            a, b = max(p["t0"], 0), min(p["t1"], o["due"])
            if b > a:
                raw += p["rate"] * (b - a)
    acc = raw * (1 - cfg["reject_rate"])
    return {"raw": round(raw, 2), "accepted": round(acc, 2), "gap": round(o["qty"] - acc, 2)}

def actual(db, g, order):
    """Whole-unit counts by the due time. Held and trial units are never accepted."""
    o = db.execute("select qty,due from orders where id=?", (order,)).fetchone()
    lines = graph.lines_for(g, db, order)
    one = lambda sql, args: db.execute(sql, args).fetchone()[0] or 0
    ph = _in(lines)
    out = one(f"select sum(out) from production where kind='RUN' and t1<=? and line in ({ph})", [o["due"]] + lines)
    rej = one(f"select sum(rej) from production where kind='RUN' and t1<=? and line in ({ph})", [o["due"]] + lines)
    held = one(f"select sum(units) from batch where status='HELD' and line in ({ph})", lines)
    trial = one(f"select sum(out) from production where kind='TRIAL' and line in ({ph})", lines)
    acc = out - rej
    return {"accepted": acc, "outstanding": o["qty"] - acc, "held": held, "trial": trial}

def delivery(accepted, qty):
    return "MET" if accepted >= qty else "PARTIAL" if accepted > 0 else "MISSED"
