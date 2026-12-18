import argparse, json, os
from ipf import config, scen, live

p = argparse.ArgumentParser(description="Replay a scenario from a clean state")
p.add_argument("scenario", nargs="?", default="scenarios/golden.json")
p.add_argument("--seed", type=int, default=1)
p.add_argument("--db", default=":memory:", help="file path to keep the database for inspection")
p.add_argument("--repeat", action="store_true", help="run twice and confirm both runs are identical")
p.add_argument("--model", choices=["live", "mock"], default="live", help="use live model or mock (rule-based)")
a = p.parse_args()

if a.db != ":memory:" and os.path.exists(a.db):
    os.remove(a.db)                       # clean state every run
cfg = config.load()
ai = live.live_model if a.model == "live" else None  # None defaults to mock in Eng.__init__
e = scen.run(a.scenario, cfg, a.seed, a.db, ai=ai)
s = e.summary()
print(json.dumps(s, indent=1))
if a.repeat:
    s2 = scen.run(a.scenario, cfg, a.seed, ai=ai).summary()
    print("repeat identical:", s["audit_digest"] == s2["audit_digest"])
