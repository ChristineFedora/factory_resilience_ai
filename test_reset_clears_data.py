#!/usr/bin/env python3
"""Test reset to verify data is cleared."""

import sys
sys.path.insert(0, 'D:\\ust\\code\\factory_resilience')

from incident_platform.ipf import db, gen, engine, config
import json

# Step 1: Create initial database with events processed
print("[1] Create database and process some events...")
database = db.connect(":memory:")
gen.make(database, seed=1)

scenario_data = json.load(open('D:\\ust\\code\\factory_resilience\\incident_platform\\scenarios\\golden.json'))

for a in scenario_data.get("assets", []):
    database.execute("insert or ignore into asset values (?,?,?,?)", (a[0], a[0], a[1], "P0"))

o = scenario_data.get("order", {})
if o:
    database.execute("insert or ignore into orders values (?,?,?)", (o.get("id"), o.get("qty", 0), o.get("due", 0)))

database.commit()

cfg = config.load()
eng = engine.Eng(database, cfg)

# Process ALL events to populate database
events = scenario_data.get("events", [])
for event in events:
    try:
        eng.handle(event)
    except:
        pass  # Ignore errors

# Check data
rows = database.execute("SELECT * FROM incident").fetchall()
print(f"    After processing: Incidents={len(rows)}")

rows = database.execute("SELECT * FROM action").fetchall()
print(f"    Actions={len(rows)}")

rows = database.execute("SELECT * FROM approval").fetchall()
print(f"    Approvals={len(rows)}")

# Step 2: Call reset
print("\n[2] Call engine.reset()...")
eng.reset()

# Check data again
rows = database.execute("SELECT * FROM incident").fetchall()
print(f"    After reset: Incidents={len(rows)}")

rows = database.execute("SELECT * FROM action").fetchall()
print(f"    Actions={len(rows)}")

rows = database.execute("SELECT * FROM approval").fetchall()
print(f"    Approvals={len(rows)}")

# Step 3: Reload assets but DON'T process events
print("\n[3] Reload assets but don't process events...")
for a in scenario_data.get("assets", []):
    database.execute("insert or ignore into asset values (?,?,?,?)", (a[0], a[0], a[1], "P0"))

database.commit()

# Check data
rows = database.execute("SELECT * FROM incident").fetchall()
print(f"    After reload: Incidents={len(rows)}")

rows = database.execute("SELECT * FROM action").fetchall()
print(f"    Actions={len(rows)}")

rows = database.execute("SELECT * FROM approval").fetchall()
print(f"    Approvals={len(rows)}")
