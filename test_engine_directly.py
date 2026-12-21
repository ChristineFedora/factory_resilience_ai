#!/usr/bin/env python3
"""Direct test of engine event handling."""

import sys
import os
import json

# Change to incident_platform directory
os.chdir(os.path.join(os.path.dirname(__file__), 'incident_platform'))
sys.path.insert(0, os.getcwd())

from ipf import db, gen, config, engine, live

print("\n" + "="*70)
print("DIRECT ENGINE TEST - Loading Scenario and Processing Events")
print("="*70)

# Initialize database and engine
print("\n[1] Initializing database and engine...")
_db = db.connect(":memory:")
gen.make(_db, seed=1)

_cfg = config.load()
_engine = engine.Eng(_db, _cfg, ai=live.live_model)

print("[OK] Database and engine initialized")

# Load golden scenario
print("\n[2] Loading golden scenario...")
with open('scenarios/golden.json') as f:
    scenario = json.load(f)

# Insert scenario data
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
print(f"[OK] Loaded {len(scenario.get('assets', []))} assets, {len(scenario.get('events', []))} events")

# Check if any incidents exist before processing events
print("\n[3] Checking database before events...")
count = _db.execute("SELECT COUNT(*) FROM incident").fetchone()[0]
print(f"Incidents before: {count}")

# Process first 5 events
print("\n[4] Processing first 5 events...")
events = scenario.get("events", [])
for i, event in enumerate(events[:5]):
    try:
        _engine.handle(event)
        print(f"  [{i+1}] {event.get('kind')} at t={event.get('t')} - OK")
    except Exception as e:
        print(f"  [{i+1}] {event.get('kind')} - ERROR: {e}")

# Check database after events
print("\n[5] Checking database after events...")
count = _db.execute("SELECT COUNT(*) FROM incident").fetchone()[0]
print(f"Incidents after: {count}")

if count > 0:
    rows = _db.execute("SELECT id, status FROM incident").fetchall()
    for row in rows:
        print(f"  - {row[0]}: {row[1]}")

# Check other tables
print("\n[6] Checking other tables...")
print(f"Evidence: {_db.execute('SELECT COUNT(*) FROM evidence').fetchone()[0]}")
print(f"Hypotheses: {_db.execute('SELECT COUNT(*) FROM hyp').fetchone()[0]}")
print(f"Approvals: {_db.execute('SELECT COUNT(*) FROM approval').fetchone()[0]}")
print(f"Work: {_db.execute('SELECT COUNT(*) FROM work').fetchone()[0]}")

# Check if _engine.cur() returns anything
print("\n[7] Checking _engine.cur()...")
inc = _engine.cur()
if inc:
    print(f"[OK] Current incident: {dict(inc)}")
else:
    print(f"[WARNING] _engine.cur() returned None")

# Try to get current incident directly from database
print("\n[8] Direct database query...")
rows = _db.execute("SELECT * FROM incident WHERE status NOT IN ('CLOSED', 'RESOLVED')").fetchall()
print(f"Open incidents: {len(rows)}")
for row in rows:
    print(f"  - {dict(row)}")

print("\n" + "="*70)
