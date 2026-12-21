#!/usr/bin/env python3
"""Test scenarios directly without the API."""

import sys
sys.path.insert(0, 'D:\\ust\\code\\factory_resilience')

from incident_platform.ipf import db, gen, config, engine
import json

print("[1] Create fresh database...")
database = db.connect(":memory:")
gen.make(database, seed=1)

# Check incidents
rows = database.execute("SELECT * FROM incident").fetchall()
print(f"    Incidents: {len(rows)}")

print("\n[2] Load scenario...")
scenario_data = json.load(open('D:\\ust\\code\\factory_resilience\\incident_platform\\scenarios\\golden.json'))

for a in scenario_data.get("assets", []):
    database.execute("insert or ignore into asset values (?,?,?,?)", (a[0], a[0], a[1], "P0"))

o = scenario_data.get("order", {})
if o:
    database.execute("insert or ignore into orders values (?,?,?)", (o.get("id"), o.get("qty", 0), o.get("due", 0)))

database.commit()

# Check incidents
rows = database.execute("SELECT * FROM incident").fetchall()
print(f"    Incidents after asset load: {len(rows)}")

print("\n[3] Create engine...")
cfg = config.load()
eng = engine.Eng(database, cfg)

inc = eng.cur()
print(f"    Engine.cur(): {inc}")

# Check approvals
approval_rows = database.execute("SELECT * FROM approval").fetchall()
print(f"    Approvals in DB: {len(approval_rows)}")

action_rows = database.execute("SELECT * FROM action").fetchall()
print(f"    Actions in DB: {len(action_rows)}")

print("\n[4] Process events manually (first 5)...")
events = scenario_data.get("events", [])
print(f"    Total events: {len(events)}")

for i, event in enumerate(events[:5]):
    try:
        eng.handle(event)
        print(f"    Event {i}: {event.get('kind')} at t={event.get('t')} - OK")
    except Exception as e:
        print(f"    Event {i}: {event.get('kind')} - ERROR: {e}")

print("\n[5] Check data after events...")
rows = database.execute("SELECT * FROM incident").fetchall()
print(f"    Incidents: {len(rows)}")
if rows:
    print(f"      First incident: {rows[0]}")

rows = database.execute("SELECT * FROM action").fetchall()
print(f"    Actions: {len(rows)}")

rows = database.execute("SELECT * FROM approval").fetchall()
print(f"    Approvals: {len(rows)}")

rows = database.execute("SELECT * FROM evidence").fetchall()
print(f"    Evidence: {len(rows)}")
