def mock(ctx):
    """Stand-in for the live model: rule-based, but same input and output shape."""
    ev, deps, abn = ctx["ev"], ctx["common"], ctx["abn"]
    ids = lambda assets: [e["id"] for e in ev if e["asset"] in assets and e["label"] != "MISSING"]
    hyps = []
    for d in deps:
        labels = {e["label"] for e in ev if e["asset"] == d}
        band = "High" if "CONFIRMED" in labels else "Medium" if "SUSPECTED" in labels else "Low"
        hyps.append({"name": f"shared dependency {d} failing", "band": band,
                     "cites": [{"evidence_id": i, "why": "abnormal asset or evidence on the shared dependency"} for i in ids(abn + [d])]})
    strong = any(h["band"] == "High" for h in hyps)
    for a in abn:
        hyps.append({"name": f"independent failure of {a}", "band": "Low" if strong else "Medium",
                     "cites": [{"evidence_id": i, "why": "abnormal reading on this asset"} for i in ids([a])]})
    gaps = [f"verified inspection of {d}" for d in deps
            if not any(e["asset"] == d and e["label"] == "CONFIRMED" for e in ev)]
    gaps += [e["text"] for e in ev if e["label"] == "MISSING"]
    recs = [{"action": f"inspect {d} before replacing parts", "condition": "needs safety approval"}
            for d in deps if f"verified inspection of {d}" in gaps]
    return {"incident_id": ctx["inc"], "accepted": ctx["accepted"], "gap": ctx["gap"],
            "hyps": hyps, "gaps": gaps, "recs": recs}
