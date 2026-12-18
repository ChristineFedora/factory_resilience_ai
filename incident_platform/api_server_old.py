"""
Backend API Server for Incident Platform
Serves all data to frontend - frontend is completely data-driven from backend
"""

import json
import os
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS
import logging

from ipf import config, db, engine, live, gen

# Initialize Flask
app = Flask(__name__)
CORS(app)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global state
_db = None
_engine = None
_cfg = None
_initialized = False


def init():
    """Initialize backend resources."""
    global _db, _engine, _cfg, _initialized
    if _initialized:
        return
    
    _db = db.connect(":memory:")
    gen.make(_db, seed=1)
    
    _cfg = config.load()
    _engine = engine.Eng(_db, _cfg, ai=live.live_model)
    _initialized = True


@app.route("/api/health", methods=["GET"])
def health():
    """Health check."""
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()}), 200


@app.route("/api/test", methods=["GET"])
def test_route():
    """Test route to verify Flask reloads."""
    return jsonify({"test": "working", "debug_mode": True}), 200


@app.route("/api/incident", methods=["GET"])
def get_incident():
    """Get current incident with all metadata."""
    init()
    
    inc = _engine.last()  # Get latest incident (whether open or closed)
    
    # Debug logging
    total_incidents = _db.execute("SELECT COUNT(*) FROM incident").fetchone()[0]
    logger.info(f"get_incident: Found {total_incidents} total incidents, last={inc}")
    
    if inc is None:
        return jsonify({"error": "No incident found", "debug": f"total_incidents={total_incidents}"}), 404
    
    inc_dict = dict(inc)
    
    # Get evidence
    evidence = []
    rows = _db.execute(
        "SELECT id, label, text, asset, source FROM evidence WHERE inc=? ORDER BY rowid",
        (inc_dict["id"],)
    ).fetchall()
    for r in rows:
        evidence.append(dict(r))
    
    # Get hypotheses
    hypotheses = []
    hyp_row = _db.execute(
        "SELECT hyp FROM hypothesis WHERE inc=? ORDER BY rowid DESC LIMIT 1",
        (inc_dict["id"],)
    ).fetchone()
    
    if hyp_row and hyp_row[0]:
        try:
            hyp_data = json.loads(hyp_row[0])
            if "hypotheses" in hyp_data:
                hypotheses = [
                    {"title": h[0], "confidence": h[1], "reasoning": ""}
                    for h in hyp_data["hypotheses"]
                ]
        except:
            pass
    
    # Get audit trail
    audit = []
    rows = _db.execute(
        "SELECT type, detail, ts FROM audit WHERE inc=? ORDER BY rowid DESC LIMIT 50",
        (inc_dict["id"],)
    ).fetchall()
    for r in rows:
        audit.append({
            "type": r[0],
            "detail": r[1],
            "timestamp": r[2]
        })
    
    return jsonify({
        "incident": inc_dict,
        "evidence": evidence,
        "hypotheses": hypotheses,
        "audit": audit,
        "config": {
            "lines": _cfg.lines,
            "products": _cfg.products
        }
    }), 200


@app.route("/api/evidence", methods=["GET"])
def get_evidence():
    """Get all evidence for current incident."""
    init()
    
    inc = _engine.last()  # Get latest incident
    if inc is None:
        return jsonify({"error": "No incident found"}), 404
    
    evidence = []
    rows = _db.execute(
        "SELECT id, label, text, asset, source FROM evidence WHERE inc=? ORDER BY rowid",
        (inc["id"],)
    ).fetchall()
    for r in rows:
        evidence.append(dict(r))
    
    return jsonify({"evidence": evidence}), 200


@app.route("/api/hypotheses", methods=["GET"])
def get_hypotheses():
    """Get all hypotheses for current incident."""
    init()
    
    inc = _engine.last()  # Get latest incident
    if inc is None:
        return jsonify({"error": "No incident found"}), 404
    
    hypotheses = []
    hyp_row = _db.execute(
        "SELECT hyp FROM hypothesis WHERE inc=? ORDER BY rowid DESC LIMIT 1",
        (inc["id"],)
    ).fetchone()
    
    if hyp_row and hyp_row[0]:
        try:
            hyp_data = json.loads(hyp_row[0])
            if "hypotheses" in hyp_data:
                hypotheses = [
                    {
                        "title": h[0],
                        "confidence": h[1],
                        "id": f"hyp_{i}",
                        "details": f"Root cause: {h[0]}"
                    }
                    for i, h in enumerate(hyp_data["hypotheses"])
                ]
        except:
            pass
    
    return jsonify({"hypotheses": hypotheses}), 200


@app.route("/api/audit", methods=["GET"])
def get_audit():
    """Get audit trail."""
    init()
    
    inc = _engine.last()  # Get latest incident
    if inc is None:
        return jsonify({"error": "No incident found"}), 404
    
    audit = []
    rows = _db.execute(
        "SELECT type, detail, ts FROM audit WHERE inc=? ORDER BY rowid DESC",
        (inc["id"],)
    ).fetchall()
    for r in rows:
        audit.append({
            "type": r[0],
            "detail": r[1],
            "timestamp": r[2]
        })
    
    return jsonify({"audit": audit}), 200


@app.route("/api/scenarios", methods=["GET"])
def get_scenarios():
    """Get available scenarios."""
    scenarios = [
        {"id": "golden", "name": "Golden Scenario", "description": "Complex factory with shared dependencies"},
        {"id": "independent", "name": "Independent Scenario", "description": "Simple independent failures"}
    ]
    return jsonify({"scenarios": scenarios}), 200


@app.route("/api/scenario/<scenario_id>", methods=["POST"])
def load_scenario(scenario_id):
    """Load a scenario."""
    global _db, _engine, _cfg, _initialized
    
    scenario_file = f"scenarios/{scenario_id}.json"
    if not os.path.exists(scenario_file):
        return jsonify({"error": f"Scenario not found: {scenario_id}"}), 404
    
    try:
        # Reinitialize database for clean slate
        _db = db.connect(":memory:")
        gen.make(_db, seed=1)
        
        _cfg = config.load()
        _engine = engine.Eng(_db, _cfg, ai=live.live_model)
        _initialized = True
        
        # Load scenario
        with open(scenario_file, 'r') as f:
            scenario = json.load(f)
        
        # Set up scenario assets, links, orders
        for a in scenario.get("assets", []):
            _db.execute("insert or ignore into asset values (?,?,?,?)", (a[0], a[0], a[1], "P0"))
        for src, dst in scenario.get("links", []):
            _db.execute("insert or ignore into link values (?,?,?)", (src, dst, "feeds"))
        o = scenario.get("order", {})
        if o.get("id"):
            _db.execute("insert into orders values (?,?,?)", (o["id"], o.get("qty", 100), o.get("due", 10000)))
        for b in scenario.get("batches", []):
            _db.execute("insert into batch values (?,?,?,?,?,?)", tuple(b))
        _db.commit()
        
        # Process events
        for event in sorted(scenario.get("events", []), key=lambda e: e.get("t", 0)):
            _engine.handle(event)
        
        return jsonify({"status": "ok", "scenario_id": scenario_id}), 200
    except Exception as e:
        logger.error(f"Error loading scenario: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route("/api/evidence/record", methods=["POST"])
def record_evidence():
    """Record new evidence."""
    init()
    
    inc = _engine.last()  # Get latest incident
    if inc is None:
        return jsonify({"error": "No incident found"}), 404
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    try:
        _engine.record({
            "type": "evidence",
            "asset": data.get("asset", ""),
            "label": data.get("label", "SUSPECTED"),
            "text": data.get("text", ""),
            "source": data.get("source", "manual")
        })
        
        return jsonify({"status": "ok"}), 200
    except Exception as e:
        logger.error(f"Error recording evidence: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/investigate", methods=["POST"])
def investigate():
    """Trigger investigation with AI."""
    init()
    
    inc = _engine.last()  # Get latest incident
    if inc is None:
        return jsonify({"error": "No incident found"}), 404
    
    try:
        hyp = _engine.investigate(inc)
        return jsonify({"status": "ok", "hypotheses": hyp}), 200
    except Exception as e:
        logger.error(f"Error during investigation: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Get platform statistics."""
    init()
    
    inc = _engine.last()  # Get latest incident
    if inc is None:
        return jsonify({"error": "No incident found"}), 404
    
    # Count evidence
    evidence_count = _db.execute(
        "SELECT COUNT(*) FROM evidence WHERE inc=?",
        (inc["id"],)
    ).fetchone()[0]
    
    # Get hypothesis count
    hyp_row = _db.execute(
        "SELECT hyp FROM hypothesis WHERE inc=? ORDER BY rowid DESC LIMIT 1",
        (inc["id"],)
    ).fetchone()
    
    hyp_count = 0
    if hyp_row and hyp_row[0]:
        try:
            hyp_data = json.loads(hyp_row[0])
            hyp_count = len(hyp_data.get("hypotheses", []))
        except:
            pass
    
    # Get audit count
    audit_count = _db.execute(
        "SELECT COUNT(*) FROM audit WHERE inc=?",
        (inc["id"],)
    ).fetchone()[0]
    
    return jsonify({
        "incident_id": inc["id"],
        "incident_status": inc["status"],
        "evidence_count": evidence_count,
        "hypotheses_count": hyp_count,
        "audit_count": audit_count,
        "timestamp": datetime.now().isoformat()
    }), 200


@app.route("/api/config", methods=["GET"])
def get_config():
    """Get platform configuration."""
    init()
    
    return jsonify({
        "lines": _cfg.lines,
        "products": _cfg.products,
        "ai_provider": os.getenv("LLM_PROVIDER", "mock"),
        "mock_enabled": True
    }), 200


if __name__ == "__main__":
    port = int(os.getenv("BACKEND_PORT", 5000))
    debug = os.getenv("DEBUG", "false").lower() == "true"
    
    logger.info(f"Starting Incident Platform API Server on port {port}")
    app.run(host="0.0.0.0", port=port, debug=debug)
