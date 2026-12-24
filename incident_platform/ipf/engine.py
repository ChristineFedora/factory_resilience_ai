import sqlite3
from . import audit, check, evid, gate, graph, ledger, mock, score, track, valid

# Allowed incident status changes (guards are in the handlers below)
LEGAL = {
 "OPEN": ["INVESTIGATING"],
 "INVESTIGATING": ["ACTION_PROPOSED"],
 "ACTION_PROPOSED": ["AWAITING_APPROVAL"],
 "AWAITING_APPROVAL": ["PAUSED_SAFETY", "IN_PROGRESS", "INVESTIGATING"],
 "PAUSED_SAFETY": ["INVESTIGATING"],
 "IN_PROGRESS": ["VALIDATING"],
 "VALIDATING": ["VALIDATION_FAILED", "CLOSED"],
 "VALIDATION_FAILED": ["INVESTIGATING"],
 "CLOSED": [],
}

class Illegal(Exception):
    pass

class Eng:
    """Processes one event at a time. Every handler is plain code; the AI is only called in investigate()."""

    def __init__(self, db, cfg, ai=mock.mock):
        self.db, self.cfg, self.ai = db, cfg, ai

    def reset(self):
        """Clear all incidents and start fresh."""
        self.db.execute("DELETE FROM incident")
        self.db.execute("DELETE FROM evidence")
        self.db.execute("DELETE FROM hyp")
        self.db.execute("DELETE FROM action")
        self.db.execute("DELETE FROM approval")
        self.db.execute("DELETE FROM validation")
        self.db.execute("DELETE FROM audit")
        self.db.execute("DELETE FROM batch")
        self.db.execute("DELETE FROM inbox")
        self.db.commit()

    # ---- helpers
    def graph(self):
        return graph.build(self.db)

    def cur(self):
        return self.db.execute("select * from incident where status!='CLOSED' order by rowid desc limit 1").fetchone()

    def need(self):
        i = self.cur()
        if i is None:
            raise Illegal("no open incident")
        return i

    def last(self):
        return self.db.execute("select * from incident order by rowid desc limit 1").fetchone()

    def go(self, inc, new, t, why=""):
        old = self.db.execute("select status from incident where id=?", (inc,)).fetchone()["status"]
        if new not in LEGAL[old]:
            raise Illegal(f"{old} -> {new}")
        self.db.execute("update incident set status=? where id=?", (new, inc))
        audit.log(self.db, inc, t, "system", "state", {"from": old, "to": new, "why": why})

    def handle(self, ev):
        try:
            self.db.execute("insert into inbox values (?)", (ev["id"],))
        except sqlite3.IntegrityError:
            return "duplicate"            # same event id seen before: ignored
        try:
            out = getattr(self, "on_" + ev["kind"])(ev["t"], ev["data"])
            self.db.commit()
            return out or "ok"
        except Exception:
            self.db.rollback()            # a failed event leaves no trace and can be retried
            raise

    # ---- monitoring
    def on_reading(self, t, d):
        self.db.execute("insert into metric values (?,?,?,?)", (d["asset"], d["name"], t, d["value"]))
        lim = self.cfg["thresholds"].get(d["name"])
        if lim is None or d["value"] <= lim:
            return "normal"
        inc = self.cur()
        if inc is None:
            o = graph.orders_after(self.graph(), self.db, d["asset"])
            n = self.db.execute("select count(*) c from incident").fetchone()["c"] + 1
            iid = f"INC-{n}"
            self.db.execute("insert into incident(id,status,delivery,order_id,opened) values (?,?,?,?,?)",
                            (iid, "OPEN", "PENDING", o[0] if o else None, t))
            audit.log(self.db, iid, t, "system", "opened", {"asset": d["asset"]})
        else:
            iid = inc["id"]
        n0 = self.db.execute("select count(*) c from evidence where inc=?", (iid,)).fetchone()["c"]
        evid.add(self.db, self.cfg, iid, "CONFIRMED", f"{d['name']} {d['value']} on {d['asset']} above limit {lim}",
                 d["asset"], "TELEMETRY", t)
        n1 = self.db.execute("select count(*) c from evidence where inc=?", (iid,)).fetchone()["c"]
        if inc is None:
            self.go(iid, "INVESTIGATING", t, "first breach")
        if inc is None or n1 > n0:          # a new abnormal asset is a meaningful change: investigate again
            self.investigate(iid, t)
        return "breach"

    def on_evidence(self, t, d):
        i = self.need()["id"]
        evid.add(self.db, self.cfg, i, d["label"], d["text"], d.get("asset"), d["source"], t, d.get("who"), d.get("verified_by"))
        n = self.db.execute("update action set note=note||' [evidence changed]' where inc=? and kind='REPAIR' "
                            "and status='AWAITING_APPROVAL' and note not like '%evidence changed%'", (i,)).rowcount
        if n:
            audit.log(self.db, i, t, "system", "pending_repair_flagged", {})
        if d["label"] == "CONFIRMED" and self.need()["status"] == "PAUSED_SAFETY":
            self.go(i, "INVESTIGATING", t, "new verified evidence")
        self.investigate(i, t)

    def on_hold(self, t, d):
        i = self.need()["id"]
        b = self.db.execute("select * from batch where id=?", (d["batch"],)).fetchone()
        if b is None:
            raise Illegal("unknown batch")
        self.db.execute("update batch set status='HELD', owner=? where id=?", (d["owner"], d["batch"]))
        evid.add(self.db, self.cfg, i, "CONFIRMED", f"{b['units']} units on hold (batch {b['id']})", b["line"], "QMS", t)

    # ---- production plan and actuals
    def on_plan(self, t, d):
        if d.get("needs") and not gate.is_approved(self.db, self.cfg, d["needs"]):
            raise gate.Denied(f"plan needs approval of {d['needs']}")
        self.db.execute("insert into plan values (?,?,?,?,?)", (d["line"], d["t0"], d["t1"], d["rate"], d["kind"]))

    def on_plan_end(self, t, d):
        self.db.execute("update plan set t1=? where line=? and t1>?", (d["at"], d["line"], d["at"]))

    def on_output(self, t, d):
        self.db.execute("insert into production values (?,?,?,?,?,?)", (d["line"], d["t0"], d["t1"], d["out"], d["rej"], d["kind"]))

    # ---- actions and approvals
    def on_propose(self, t, d):
        inc = self.need(); i = inc["id"]; k = d["type"]
        if k == "REPAIR" and inc["status"] != "INVESTIGATING":
            raise Illegal("a repair can only be proposed while INVESTIGATING")
        if k == "CLOSE" and not (inc["status"] == "VALIDATING" and valid.last_ok(self.db, i)):
            raise Illegal("closing needs a passed validation")
        gate.add_action(self.db, i, d["action"], k, t, d.get("note", ""))
        audit.log(self.db, i, t, d.get("by", "system"), "proposed", {"action": d["action"], "type": k})
        if k == "REPAIR":
            self.go(i, "ACTION_PROPOSED", t, d["action"])
            self.go(i, "AWAITING_APPROVAL", t, d["action"])

    def on_revise(self, t, d):
        gate.revise(self.db, d["action"])
        audit.log(self.db, self.need()["id"], t, "system", "revised", {"action": d["action"]})

    def on_decide(self, t, d):
        res = gate.decide(self.db, self.cfg, d["action"], d["user"], d["decision"], t)
        a = self.db.execute("select * from action where id=?", (d["action"],)).fetchone()
        i = a["inc"]
        audit.log(self.db, i, t, d["user"], "decision", {"action": a["id"], "decision": res, "reason": d.get("reason", "")})
        if res == "duplicate":
            return "duplicate"
        st = self.db.execute("select status from incident where id=?", (i,)).fetchone()["status"]
        if a["status"] == "RETURNED" and a["kind"] == "REPAIR" and st == "AWAITING_APPROVAL":
            self.go(i, "PAUSED_SAFETY", t, "returned: " + d.get("reason", ""))
        if a["status"] == "REJECTED" and a["kind"] == "REPAIR" and st == "AWAITING_APPROVAL":
            self.go(i, "INVESTIGATING", t, "repair rejected")
        if a["status"] == "APPROVED":
            if a["kind"] == "REPAIR" and st == "AWAITING_APPROVAL":
                self.go(i, "IN_PROGRESS", t, a["id"])
            elif a["kind"] == "INSPECT" and st == "PAUSED_SAFETY":
                self.go(i, "INVESTIGATING", t, "inspection permitted")
            elif a["kind"] == "RESTART" and st == "IN_PROGRESS":
                self.go(i, "VALIDATING", t, a["id"])
            elif a["kind"] == "CLOSE" and st == "VALIDATING":
                self.go(i, "CLOSED", t, "authorised closure")
                self.db.execute("update incident set closed=? where id=?", (t, i))
        return res

    def on_work_done(self, t, d):
        track.done(self.db, d["action"])
        a = self.db.execute("select inc from action where id=?", (d["action"],)).fetchone()
        audit.log(self.db, a["inc"], t, d.get("by", "human"), "work_done", {"action": d["action"]})

    def on_validation(self, t, d):
        inc = self.need(); i = inc["id"]
        if inc["status"] != "VALIDATING":
            raise Illegal("validation needs status VALIDATING")
        ok = valid.run(self.db, self.cfg, i, d["batch"], d["pct"], t)
        audit.log(self.db, i, t, "system", "validation", {"pct": d["pct"], "ok": ok})
        if ok:
            return "PASS"
        self.go(i, "VALIDATION_FAILED", t, "validation failed")
        self.db.execute("update incident set reopen=reopen+1 where id=?", (i,))
        self.go(i, "INVESTIGATING", t, "reopened, findings kept")
        self.investigate(i, t)
        return "FAIL"

    def on_deadline(self, t, d):
        inc = self.db.execute("select * from incident where order_id=? order by rowid desc limit 1", (d["order"],)).fetchone()
        a = ledger.actual(self.db, self.graph(), d["order"])
        q = self.db.execute("select qty from orders where id=?", (d["order"],)).fetchone()["qty"]
        st = ledger.delivery(a["accepted"], q)
        if inc:
            self.db.execute("update incident set delivery=? where id=?", (st, inc["id"]))
            audit.log(self.db, inc["id"], t, "system", "deadline", {"delivery": st, **a})
        return st

    def on_tick(self, t, d):
        n = self.db.execute("select count(*) c from action where status='AWAITING_APPROVAL' and ?-t0>=?",
                            (t, self.cfg["escalate_after_h"])).fetchone()["c"]
        inc = self.cur()
        if n and inc and not inc["esc"]:
            self.db.execute("update incident set esc=1 where id=?", (inc["id"],))
            audit.log(self.db, inc["id"], t, "system", "escalated", {"pending_actions": n})   # a flag only: no approval is granted

    # ---- investigation (the only place the AI is used)
    def investigate(self, inc, t):
        i = self.db.execute("select * from incident where id=?", (inc,)).fetchone()
        g = self.graph()
        ev = [dict(r) for r in self.db.execute("select id,label,asset,text from evidence where inc=?", (inc,))]
        abn = [r["asset"] for r in self.db.execute(
            "select distinct asset from evidence where inc=? and source='TELEMETRY' and label='CONFIRMED' order by asset", (inc,))]
        f = ledger.forecast(self.db, self.cfg, g, i["order_id"]) if i["order_id"] else {"accepted": 0.0, "gap": 0.0}
        ctx = {"inc": inc, "abn": abn, "common": graph.common(g, abn), "ev": ev, "eids": {e["id"] for e in ev},
               "accepted": f["accepted"], "gap": f["gap"]}
        try:
            resp, why = check.check(self.ai(ctx), ctx)
        except Exception as e:
            resp, why = None, f"ai error: {type(e).__name__}"
        self.db.execute("update hyp set status='SUPERSEDED' where inc=?", (inc,))
        ver = (self.db.execute("select max(ver) m from hyp where inc=?", (inc,)).fetchone()["m"] or 0) + 1
        
        # Compute Python-derived confidence band for this incident
        labels = {x["id"]: x["label"] for x in ev}
        
        if resp is None:
            # fallback: still useful without the AI (graph facts only), clearly marked
            audit.log(self.db, inc, t, "system", "ai_fallback", {"why": why})
            names = [(f"possible shared dependency {d} (rule-based, AI unavailable)", "Low") for d in ctx["common"]] or \
                    [(f"independent failure of {a} (rule-based, AI unavailable)", "Low") for a in abn]
            for n, b in names:
                self.db.execute("insert into hyp(inc,name,band,calc,status,ver) values (?,?,?,?,?,?)", (inc, n, b, "Low", "CURRENT", ver))
            return
        
        # For each AI-generated hypothesis, compute calc band and flag if needed
        for h in resp.hyps:
            pts = score.points(labels, [c.evidence_id for c in h.cites])
            calc_band = score.band(pts)
            flag = 1 if score.should_flag_hypothesis(h.band, calc_band) else 0
            self.db.execute("insert into hyp(inc,name,band,calc,status,ver,flag) values (?,?,?,?,?,?,?)",
                            (inc, h.name, h.band, calc_band, "CURRENT", ver, flag))
            if flag:
                audit.log(self.db, inc, t, "system", "band_flag", 
                         {"hypothesis": h.name, "ai_band": h.band, "calc_band": calc_band, "points": pts})
        
        audit.log(self.db, inc, t, "ai", "investigated", {"top": [h.name for h in resp.hyps][:2], "gaps": resp.gaps,
                                                          "recs": [r.action for r in resp.recs]})

    def summary(self):
        i = self.last()
        if i is None:
            return {}
        o = i["order_id"]
        g = self.graph()
        return {"incident": i["id"], "status": i["status"], "delivery": i["delivery"], "reopened": i["reopen"],
                "escalated": bool(i["esc"]),
                "forecast": ledger.forecast(self.db, self.cfg, g, o) if o else None,
                "actual": ledger.actual(self.db, g, o) if o else None,
                "hypotheses": [(r["name"], r["band"]) for r in self.db.execute(
                    "select name,band from hyp where inc=? and status='CURRENT'", (i["id"],))],
                "audit_rows": self.db.execute("select count(*) c from audit").fetchone()["c"],
                "audit_digest": audit.digest(self.db)}
