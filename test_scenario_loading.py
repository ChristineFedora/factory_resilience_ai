#!/usr/bin/env python3
"""Test scenario loading and identify issues."""

import sys
import os
import json
import traceback

# Change to incident_platform directory
os.chdir(os.path.join(os.path.dirname(__file__), 'incident_platform'))
sys.path.insert(0, os.getcwd())

from ipf import db, gen, config, engine, live

def test_scenario_load(scenario_id):
    """Test loading a single scenario."""
    print(f"\n{'='*60}")
    print(f"Testing scenario: {scenario_id}")
    print(f"{'='*60}")
    
    scenario_file = f"scenarios/{scenario_id}.json"
    
    if not os.path.exists(scenario_file):
        print(f"[ERROR] File not found: {scenario_file}")
        return False
    
    try:
        # Load JSON
        with open(scenario_file, 'r') as f:
            scenario = json.load(f)
        print(f"[OK] JSON loaded successfully")
        print(f"    - Events: {len(scenario.get('events', []))}")
        print(f"    - Assets: {len(scenario.get('assets', []))}")
        print(f"    - Links: {len(scenario.get('links', []))}")
        print(f"    - Batches: {len(scenario.get('batches', []))}")
        print(f"    - Parts: {len(scenario.get('parts', []))}")
        
        # Initialize database
        _db = db.connect(":memory:")
        gen.make(_db, seed=1)
        print(f"[OK] Database initialized")
        
        # Load config and engine
        _cfg = config.load()
        _engine = engine.Eng(_db, _cfg, ai=live.live_model)
        print(f"[OK] Engine initialized")
        
        # Load scenario data into database
        for a in scenario.get("assets", []):
            try:
                _db.execute("insert or ignore into asset values (?,?,?,?)", (a[0], a[0], a[1], "P0"))
            except Exception as e:
                print(f"[ERROR] Failed to insert asset {a}: {e}")
                return False
        
        for src, dst in scenario.get("links", []):
            try:
                _db.execute("insert or ignore into link values (?,?,?)", (src, dst, "feeds"))
            except Exception as e:
                print(f"[ERROR] Failed to insert link {src}->{dst}: {e}")
                return False
        
        o = scenario.get("order", {})
        if o:
            try:
                _db.execute("insert or ignore into orders values (?,?,?)", (o.get("id"), o.get("qty", 0), o.get("due", 0)))
            except Exception as e:
                print(f"[ERROR] Failed to insert order: {e}")
                return False
        
        for p in scenario.get("parts", []):
            try:
                _db.execute("insert or ignore into parts values (?,?,?,?)", tuple(p))
            except Exception as e:
                print(f"[ERROR] Failed to insert part {p}: {e}")
                return False
        
        for b in scenario.get("batches", []):
            try:
                _db.execute("insert or ignore into batch values (?,?,?,?,?,?)", tuple(b))
            except Exception as e:
                print(f"[ERROR] Failed to insert batch {b}: {e}")
                return False
        
        _db.commit()
        print(f"[OK] All scenario data inserted into database")
        
        # Try processing first few events
        events = scenario.get("events", [])
        if events:
            for i, event in enumerate(events[:3]):
                try:
                    _engine.handle(event)
                    print(f"[OK] Event {i+1}: {event.get('kind')} at t={event.get('t')}")
                except Exception as e:
                    print(f"[ERROR] Failed to process event {i}: {e}")
                    traceback.print_exc()
                    return False
        
        print(f"\n[SUCCESS] Scenario '{scenario_id}' loads and processes correctly!")
        return True
        
    except Exception as e:
        print(f"[ERROR] Exception: {e}")
        traceback.print_exc()
        return False

def main():
    scenarios = ['golden', 'failure', 'cascade', 'independent']
    results = {}
    
    for scenario_id in scenarios:
        results[scenario_id] = test_scenario_load(scenario_id)
    
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    for scenario_id, success in results.items():
        status = "[OK]" if success else "[FAILED]"
        print(f"{status} {scenario_id}")
    
    all_pass = all(results.values())
    if all_pass:
        print("\n[SUCCESS] All scenarios load correctly!")
    else:
        print("\n[FAILED] Some scenarios have issues. See details above.")
        sys.exit(1)

if __name__ == "__main__":
    main()
