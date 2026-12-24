"""Plain-language facts for the Investigate and Approve screens.
Python only (no AI): every sentence is built from rows in the database."""
from collections import Counter
from . import graph, ledger

RANK = {"High": 0, "Medium": 1, "Low": 2}

# kind: (decision needed, if approved, if delayed or rejected) in business terms
ACT = {
    "INSPECT": ("Authorise a technician inspection of {t} to confirm the root cause before repair money is spent.",
                "The root cause is confirmed at no production cost, so later repair spend is justified.",
                "Repair spend would rest on unconfirmed assumptions, risking wasted cost and a repeat failure."),
    "REPAIR": ("Authorise the repair{n} to remove the root cause at {t}.",
               "The fault is fixed for good. {line} is down during the work, so output pauses until restart.",
               "The defect stays, the shortfall on the customer order grows and the delivery commitment stays at risk."),
    "SPARE_TRANSFER": ("Authorise moving the needed spare part from another plant.",
                       "Avoids waiting on a new purchase order. The part is in transit for the time shown.",
                       "The repair may be blocked waiting for parts, which extends downtime."),
    "ALT_LINE": ("Authorise shifting production to the alternate line.",
                 "Protects part of the customer commitment while the failed line is out of service.",
                 "All output depends on the failed line, so the shortfall cannot be recovered in time."),
    "RESTART": ("Authorise restarting the repaired line.",
                "Production resumes and the first batch is quality-checked before release.",
                "Capacity sits idle after the repair, adding avoidable delay."),
    "TRIAL_ACCEPT": ("Authorise counting trial-run units toward the customer order.",
                     "Recovers units toward the commitment once quality signs off.",
                     "Those units stay out of the delivery, widening the shortfall."),
    "CUSTOMER_CHANGE": ("Authorise telling the customer the revised delivery position.",
                        "Expectations are reset early, which protects the relationship and avoids a surprise miss.",
                        "The customer still expects a full on-time delivery and hears about the miss late."),
    "CLOSE": ("Authorise closing the incident and returning to normal operations.",
              "The incident record is locked and the team is released to other work.",
              "The incident stays open and keeps taking up management and team attention."),
}
OTHER = ("Authorise this step.", "The step goes ahead.", "The step is not carried out.")


def ctx(db, cfg, g, inc):
    """Everything the screens need about one incident."""
    i = db.execute("select * from incident where id=?", (inc,)).fetchone()
    abn = [r["asset"] for r in db.execute(
        "select distinct asset from evidence where inc=? and source='TELEMETRY' "
        "and label='CONFIRMED' order by asset", (inc,))]
    com = graph.common(g, abn) if abn else []
    o = db.execute("select * from orders where id=?", (i["order_id"],)).fetchone() if i["order_id"] else None
    f = ledger.forecast(db, cfg, g, i["order_id"]) if o else {"accepted": 0, "gap": 0}
    top = None
    for h in db.execute("select name,band,calc,flag from hyp where inc=? and status='CURRENT' order by id", (inc,)):
        if top is None or RANK.get(h["calc"], 3) < RANK.get(top["calc"], 3):
            top = dict(h)
    held = db.execute("select coalesce(sum(units),0) u from batch where status='HELD'").fetchone()["u"]
    line = next((r["id"] for r in db.execute("select id from asset where kind='line'") if r["id"] in abn), None)
    past = [r["cause"] for r in db.execute(
        "select cause from history where asset in (%s)" % ",".join("?" * len(abn + com)), abn + com)] if abn else []
    return {"line": line, "past": past, "inc": inc, "abn": abn, "com": com, "order": dict(o) if o else None,
            "gap": f["gap"], "top": top, "held": held, "reopen": i["reopen"],
            "ev": [dict(r) for r in db.execute("select label,text from evidence where inc=?", (inc,))]}


def recurrence(db, cfg, c):
    """Is this the first time, or has it happened before? Uses the history table."""
    assets = list(dict.fromkeys(c["abn"] + c["com"]))
    if not assets:
        return {}
    rows, reads = [], []
    for a in assets:
        for h in db.execute("select id,cause,fix,ago_d from history where asset=? order by ago_d", (a,)):
            rows.append({"asset": a, "cause": h["cause"], "fix": h["fix"], "days_ago": h["ago_d"]})
    for a in c["abn"]:
        for r in db.execute("select name,count(*) n,max(value) peak,min(t) t0 from metric "
                            "where asset=? group by name", (a,)):
            lim = cfg["thresholds"].get(r["name"])
            if lim is None:
                continue
            over = db.execute("select count(*) n from metric where asset=? and name=? and value>?",
                              (a, r["name"], lim)).fetchone()["n"]
            reads.append({"asset": a, "reading": r["name"], "peak": r["peak"], "limit": lim, "over_limit": over})
    rows.sort(key=lambda r: r["days_ago"])          # most recent first
    lines = []
    if rows:
        top, k = Counter(r["cause"] for r in rows).most_common(1)[0]
        lines.append(f"{len(rows)} earlier incident(s) on record for {', '.join(assets)}.")
        lines.append(f"Most common past cause: {top} ({k} time{'s' if k > 1 else ''})."
                     + (" The same fault keeps coming back." if k > 1 else ""))
        last = rows[0]
        lines.append(f"Most recent: {last['cause']} on {last['asset']}, fixed by {last['fix']}, "
                     f"{last['days_ago']:.0f} days ago.")
    else:
        lines.append(f"No earlier incident on record for {', '.join(assets)}.")
    for r in reads:
        lines.append(f"{r['asset']} {r['reading']} peaked at {r['peak']} against a limit of {r['limit']}.")
    if c["reopen"]:
        lines.append(f"This incident was reopened {c['reopen']} time(s) after a failed validation.")
    return {"verdict": "Recurring" if rows else "First occurrence", "lines": lines,
            "past": rows, "readings": reads}


def impact(c):
    o = c["order"]
    if not o:
        return {}
    return {"order": o["id"], "qty": o["qty"], "due": o["due"], "short": round(c["gap"]),
            "held": c["held"], "assets": c["abn"], "shared": c["com"]}


def for_action(db, cfg, c, kind, note):
    """Four business-language lines plus a confidence percentage for an approver."""
    t = (c["com"] or c["abn"] or ["the affected asset"])[0]
    decide, yes, no = ACT.get(kind, OTHER)
    n = f" ({note})" if note else ""
    top, o = c["top"], c["order"]
    cause = top["name"] if top else "still under investigation"
    issue = f"Likely root cause: {cause}."
    if o and c["gap"]:
        pc = round(100 * c["gap"] / o["qty"])
        issue = (f"Customer order {o['id']} ({o['qty']} units, due hour {o['due']:g}) is about "
                 f"{round(c['gap'])} units ({pc}%) short, which puts the delivery commitment at risk. ") + issue
    if c["held"]:
        issue += f" {c['held']} units are on quality hold."
    if c["past"]:
        k = Counter(c["past"]).most_common(1)[0]
        issue += f" This has happened {len(c['past'])} time(s) before on these assets (mostly {k[0]}), so every repeat adds cost."
    lines = [["Business issue", issue],
             ["Decision needed", decide.format(t=t, n=n)],
             ["If approved", yes.format(line=c["line"] or "The line")],
             ["If delayed or rejected", no]]
    nc = sum(1 for e in c["ev"] if e["label"] == "CONFIRMED")
    ns = sum(1 for e in c["ev"] if e["label"] == "SUSPECTED")
    nm = sum(1 for e in c["ev"] if e["label"] == "MISSING")
    gaps = [e["text"] for e in c["ev"] if e["label"] == "MISSING"][:2]
    n_all = nc + ns + nm
    pct = round(100 * (nc + 0.5 * ns) / n_all) if n_all else 0
    basis = "Score = verified findings divided by all findings (partly verified count half)."
    if top and top["flag"]:
        pct = max(pct - 15, 0)
        basis += " Reduced by 15 points because the AI and the scoring disagree."
    why = f"{nc} of {n_all} findings are verified." if n_all else "No findings are recorded yet."
    if kind == "CLOSE":
        v = db.execute("select pct,lim,result from validation where inc=? order by id desc limit 1", (c["inc"],)).fetchone()
        ok = bool(v and v["result"] == "PASS")
        pct = 100 if ok else 0
        why = (f"The quality check passed: {v['pct']:.1%} defects against {v['lim']:.1%} allowed." if ok
               else "There is no passing quality check yet.")
        basis = "Closing is a pass or fail gate on the quality check, so it is 100% or 0%."
    if gaps:
        why += " Open item: " + "; ".join(gaps) + "."
    advice = ("Recommended: approve." if pct >= 75 else
              "Recommended: approve once the open item is checked." if pct >= 50 else
              "Recommended: return for more evidence before approving.")
    level = "High" if pct >= 75 else "Medium" if pct >= 50 else "Low"
    return {"lines": lines, "confidence": {"pct": pct, "level": level, "text": f"{why} {advice}", "basis": basis}}
