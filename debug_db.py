#!/usr/bin/env python3
"""Debug: Check what's in DB after scenario load."""

import sys
sys.path.insert(0, 'D:\\ust\\code\\factory_resilience')

from incident_platform.ipf import db, gen, config, engine
import json

# Initialize fresh database
database = db.connect(":memory:")
gen.make(database, seed=1)

# Check if gen.make creates incidents
rows = database.execute("SELECT * FROM incident").fetchall()
print(f"Incidents after gen.make: {len(rows)}")
for r in rows:
    print(f"  {r}")

# Now load scenario assets
scenario_data = json.load(open('D:\\ust\\code\\factory_resilience\\incident_platform\\scenarios\\golden.json'))

for a in scenario_data.get("assets", []):
    database.execute("insert or ignore into asset values (?,?,?,?)", (a[0], a[0], a[1], "P0"))

o = scenario_data.get("order", {})
if o:
    database.execute("insert or ignore into orders values (?,?,?)", (o.get("id"), o.get("qty", 0), o.get("due", 0)))

database.commit()

# Check again
rows = database.execute("SELECT * FROM incident").fetchall()
print(f"\nIncidents after adding assets and order: {len(rows)}")
for r in rows:
    print(f"  {r}")

# Create engine and check
cfg = config.load()
eng = engine.Eng(database, cfg)
inc = eng.cur()
print(f"\nEngine.cur() returns: {inc}")
