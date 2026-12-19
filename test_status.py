#!/usr/bin/env python3
import json
import sys
sys.path.insert(0, '.')
from ipf import db, config, gen, engine, live

_db = db.connect(':memory:')
gen.make(_db, seed=1)
_cfg = config.load()
_engine = engine.Eng(_db, _cfg, ai=live.live_model)

with open('scenarios/golden.json') as f:
    scenario = json.load(f)
    print(f"Scenario has {len(scenario.get('events', []))} events")
    last_event = scenario['events'][-1]
    print(f"Last event: {last_event['id']} - {last_event['kind']}")

# Set up and process
for a in scenario.get("assets", []):
    _db.execute("insert or ignore into asset values (?,?,?,?)", (a[0], a[0], a[1], "P0"))
for src, dst in scenario.get("links", []):
    _db.execute("insert or ignore into link values (?,?,?)", (src, dst, "feeds"))

o = scenario.get("order", {})
if o:
    _db.execute("insert or ignore into orders values (?,?,?)", (o.get("id"), o.get("qty", 0), o.get("due", 0)))

for p in scenario.get("parts", []):
    _db.execute("insert or ignore into parts values (?,?,?,?)", tuple(p))

for b in scenario.get("batches", []):
    _db.execute("insert or ignore into batch values (?,?,?,?,?,?)", tuple(b))

_db.commit()

for ev in scenario.get("events", []):
    _engine.handle(ev)

# Check status
inc = _db.execute("SELECT id, status FROM incident").fetchone()
print(f"\nIncident {inc[0]}: {inc[1]}")
