"""
Backend API Server for Incident Platform - New Contract
Serves comprehensive incident data to match the new Streamlit frontend
Integrates LangGraph for pause/resume around approval steps.
"""

import json
import os
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS
import logging

from ipf import config, db, engine, live, gen, flow, score, gate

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
_current_user = None
_simulation_time = 0
_workflow_graph = None
_workflow_checkpointer = None


def init():
    """Initialize backend resources including LangGraph workflow."""
    global _db, _engine, _cfg, _initialized, _workflow_graph, _workflow_checkpointer
    if _initialized:
        return
    
    _db = db.connect(":memory:")
    gen.make(_db, seed=1)
    
    _cfg = config.load()
    _engine = engine.Eng(_db, _cfg, ai=live.live_model)
    
    # Initialize LangGraph workflow with SQLite checkpoint for pause/resume
    _workflow_graph, _workflow_checkpointer = flow.create_workflow_executor(":memory:")
    
    _initialized = True


@app.route("/api/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "timestamp": datetime.now().isoformat()
    }), 200


@app.route("/api/incident", methods=["GET"])
def get_incident():
    """
    Main endpoint returning complete incident data for the frontend.
    Returns everything needed to render the 4-step workflow.
    """
    init()
    
    # Try to get the current open incident, don't fall back to closed incidents
    inc = _engine.cur()
    
    if inc is None:
        return jsonify({
            "incident": None,
            "current_user": {"name": "analyst", "role": "analyst"},
            "approvals": [],
            "acting_users": [{"name": "analyst", "role": "analyst"}],
            "scenarios": get_scenarios(),
            "simulation": {"target_time": 100},
            "overview_description": "No incident loaded. Select a scenario to begin.",
            "hypotheses": [],
            "evidence": [],
            "audit": []
        }), 200
    
    inc_dict = dict(inc)
    
    # Get evidence from database
    evidence = []
    try:
        rows = _db.execute(
            "SELECT id, label, text, asset, source FROM evidence WHERE inc=? ORDER BY rowid",
            (inc_dict["id"],)
        ).fetchall()
        for r in rows:
            evidence.append({
                "id": r[0],
                "label": r[1],
                "value": r[2],
                "asset": r[3],
                "source": r[4]
            })
    except (TypeError, KeyError, IndexError) as e:
        logger.error(f"Error fetching evidence for {inc_dict.get('id', 'unknown')}: {e}")
        evidence = []
    
    # Get hypotheses from hyp table (not hypothesis)
    hypotheses = []
    try:
        inc_id = inc_dict.get("id")
        
        # Only get CURRENT status ones - include calc, flag, and band
        rows = _db.execute(
            "SELECT id, name, band, calc, flag FROM hyp WHERE inc=? AND status='CURRENT' ORDER BY rowid DESC",
            (inc_id,)
        ).fetchall()
        
        for i, row in enumerate(rows):
            hyp_id, name, ai_band, calc_band, flag = row[0], row[1], row[2], row[3], row[4]
            hypotheses.append({
                "id": hyp_id,
                "title": name,
                "band": ai_band,
                "calc": calc_band,
                "flag": bool(flag),
                "description": f"Hypothesis {i+1} (AI: {ai_band}, Calc: {calc_band})" + (" [FLAGGED]" if flag else "")
            })
    except Exception as e:
        logger.error(f"Error fetching hypotheses: {type(e).__name__}: {e}")
        hypotheses = []
    
    # Get audit trail
    audit = []
    try:
        inc_id = inc_dict.get("id")
        
        all_rows = _db.execute(
            "SELECT id, t, actor, kind, data FROM audit WHERE inc=? ORDER BY id DESC",
            (inc_id,)
        ).fetchall()
        
        for row in all_rows:
            audit.append({
                "id": row[0],
                "timestamp": row[1],
                "actor": row[2],
                "type": row[3],
                "details": row[4]
            })
    except Exception as e:
        logger.error(f"Error fetching audit: {type(e).__name__}: {e}")
        audit = []
    
    # Compute evidence score using Python scoring algorithm
    inc_id = inc_dict.get("id", "unknown")
    evidence_score_data = score.calculate_evidence_score(_db, inc_id, _cfg)
    
    # Get current user's role
    current_user = _current_user or "analyst"
    current_role = _cfg.get("users", {}).get(current_user, "analyst")
    
    # Build acting_users from config
    acting_users = []
    for user, role in _cfg.get("users", {}).items():
        acting_users.append({"name": user, "role": role})
    
    # Get approval actions from database
    approvals = []
    try:
        inc_id = inc_dict.get("id")
        rows = _db.execute(
            "SELECT id, kind, status, ver, note FROM action WHERE inc=? ORDER BY rowid DESC",
            (inc_id,)
        ).fetchall()
        
        for row in rows:
            action_id, kind, status, ver, note = row[0], row[1], row[2], row[3], row[4]
            
            # Get required roles for this action type
            required_roles = _cfg.get("approvals", {}).get(kind, [])
            
            # Check if current user can approve this action
            can_act = current_role in required_roles and status == "AWAITING_APPROVAL"
            
            # Get approval details
            approval_rows = _db.execute(
                "SELECT role, who, decision FROM approval WHERE action=? AND ver=? AND valid=1",
                (action_id, ver)
            ).fetchall()
            
            approved_by = None
            if approval_rows:
                approved_by = ", ".join([r[1] for r in approval_rows if r[2] == "APPROVE"])
            
            blocked_reason = None
            if not can_act:
                if status != "AWAITING_APPROVAL":
                    blocked_reason = f"Action is {status.lower()}"
                else:
                    blocked_reason = f"Requires {', '.join(required_roles)} role" if required_roles else "No role specified"
            
            approvals.append({
                "id": action_id,
                "action": kind,
                "detail": note or f"{kind} action for incident",
                "status": status,
                "version": ver,
                "required_role": ", ".join(required_roles) if required_roles else "none",
                "approved_by": approved_by,
                "can_act": can_act,
                "blocked_reason": blocked_reason
            })
    except Exception as e:
        logger.error(f"Error fetching approvals: {type(e).__name__}: {e}")
        approvals = []
    
    # Build comprehensive response
    return jsonify({
        "incident": {
            "id": inc_dict.get("id", "unknown"),
            "status": inc_dict.get("status", "OPEN"),
            "delivery_status": "ON_TRACK",
            "escalated": False,
            "reopened_count": 0,
            "simulated_time": _simulation_time,
            "guardrail_message": None
        },
        "current_user": {
            "name": current_user,
            "role": current_role
        },
        "acting_users": acting_users,
        "approvals": approvals,
        "scenarios": get_scenarios(),
        "simulation": {
            "target_time": 100
        },
        "scenario": {
            "hypothesis": inc_dict.get("note", "Incident under review")
        },
        "overview_description": f"Incident {inc_dict.get('id', 'unknown')} detected. {len(evidence)} evidence records found. {len(hypotheses)} hypotheses generated.",
        "overview_metrics": [
            {"label": "Total Evidence", "value": len(evidence), "note": "pieces of data"},
            {"label": "Hypotheses", "value": len(hypotheses), "note": "likely causes"},
            {"label": "Status", "value": inc_dict.get("status", "OPEN"), "note": "current state"},
            {"label": "Duration", "value": f"{_simulation_time}s", "note": "simulated time"}
        ],
        "hypotheses": hypotheses,
        "evidence": evidence,
        "graph": {
            "image_url": None,
            "caption": "Dependency graph",
            "nodes": [],
            "edges": []
        },
        "ledger": {
            "cards": [],
            "segments": []
        },
        "ai_status": "PENDING",
        "decision_posture": "Awaiting investigation results",
        "recommendations": ["Record evidence", "Generate hypotheses", "Review findings"],
        "report": {
            "title": "Incident Report",
            "status": inc_dict.get("status", "OPEN"),
            "fields": [
                {"label": "ID", "value": inc_dict.get("id", "unknown")},
                {"label": "Status", "value": inc_dict.get("status", "OPEN")},
                {"label": "Description", "value": inc_dict.get("note", "No description")},
                {"label": "Evidence Score", "value": f"{evidence_score_data['score']}/100 ({evidence_score_data['rating']})"},
                {"label": "Confirmed Evidence", "value": evidence_score_data['breakdown']['confirmed_count']},
                {"label": "Suspected Evidence", "value": evidence_score_data['breakdown']['suspected_count']}
            ]
        },
        "evidence_score": evidence_score_data,
        "audit": audit
    }), 200


@app.route("/api/session/acting-user", methods=["POST"])
def set_acting_user():
    """Set the current acting user."""
    global _current_user
    data = request.get_json() or {}
    _current_user = data.get("name", "analyst")
    return jsonify({"success": True, "user": _current_user}), 200


@app.route("/api/scenario/select", methods=["POST"])
def select_scenario():
    """Load a scenario by ID."""
    global _db, _engine, _cfg, _simulation_time, _initialized
    data = request.get_json() or {}
    scenario_id = data.get("scenario_id", "golden")
    
    scenario_file = f"scenarios/{scenario_id}.json"
    if not os.path.exists(scenario_file):
        return jsonify({"success": False, "error": f"Scenario not found: {scenario_id}"}), 404
    
    try:
        # Reinitialize database for clean slate
        _db = db.connect(":memory:")
        gen.make(_db, seed=1)
        
        _cfg = config.load()
        _engine = engine.Eng(_db, _cfg, ai=live.live_model)
        _initialized = True
        _simulation_time = 0
        
        # Load scenario
        with open(scenario_file, 'r') as f:
            scenario = json.load(f)
        
        # Set up scenario assets, links, orders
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
        
        # Process events to populate incident
        event_count = 0
        for ev in scenario.get("events", []):
            try:
                result = _engine.handle(ev)
                event_count += 1
                logger.info(f"Event {event_count}: {ev.get('kind', 'unknown')} - {result}")
            except Exception as e:
                logger.error(f"Error processing event {event_count}: {e}")
        
        logger.info(f"Processed {event_count} events from scenario")
        
    except Exception as e:
        logger.error(f"Failed to load scenario: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 400
    
    return jsonify({"success": True, "scenario": scenario_id}), 200


@app.route("/api/simulation/next", methods=["POST"])
def simulation_next():
    """Process next simulation event."""
    global _simulation_time
    _simulation_time += 1
    return jsonify({"success": True, "time": _simulation_time}), 200


@app.route("/api/simulation/run-to", methods=["POST"])
def simulation_run_to():
    """Run simulation to specified time."""
    global _simulation_time
    data = request.get_json() or {}
    target = data.get("time", 100)
    _simulation_time = target
    return jsonify({"success": True, "time": _simulation_time}), 200


@app.route("/api/simulation/run-all", methods=["POST"])
def simulation_run_all():
    """Run entire simulation."""
    global _simulation_time
    _simulation_time = 100
    return jsonify({"success": True, "time": _simulation_time}), 200


@app.route("/api/simulation/reset", methods=["POST"])
def simulation_reset():
    """Reset simulation."""
    global _simulation_time, _initialized
    _simulation_time = 0
    _initialized = False
    return jsonify({"success": True}), 200


@app.route("/api/approvals/<approval_id>/<action>", methods=["POST"])
def approve_action(approval_id, action):
    """Handle approval action (approve, return, reject)."""
    global _db, _engine, _cfg, _current_user
    init()
    
    if action.upper() not in ["APPROVE", "RETURN", "REJECT"]:
        return jsonify({"success": False, "error": f"Invalid action: {action}"}), 400
    
    try:
        # Get the action details from database
        a = _db.execute("SELECT * FROM action WHERE id=?", (approval_id,)).fetchone()
        if a is None:
            return jsonify({"success": False, "error": "Action not found"}), 404
        
        # Get reason from request
        data = request.get_json() or {}
        reason = data.get("reason", "")
        
        # Process the decision using gate.decide
        result = gate.decide(_db, _cfg, approval_id, _current_user or "analyst", action.upper(), 
                           datetime.now().timestamp())
        
        # Log the decision with reason if provided
        if result != "duplicate" and reason:
            from ipf import audit
            inc_id = a["inc"]
            audit.log(_db, inc_id, datetime.now().timestamp(), _current_user or "analyst", "decision_reason", reason)
        _db.commit()
        
        if result == "duplicate":
            return jsonify({"success": False, "error": "This decision has already been recorded"}), 400
        
        return jsonify({
            "success": True,
            "approval_id": approval_id,
            "action": action.upper(),
            "decision": result,
            "user": _current_user
        }), 200
        
    except Exception as e:
        logger.error(f"Error processing approval: {type(e).__name__}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


def get_scenarios():
    """Return available scenarios."""
    return [
        {"id": "golden", "name": "golden", "label": "Golden Path"},
        {"id": "failure", "name": "failure", "label": "Component Failure"},
        {"id": "cascade", "name": "cascade", "label": "Cascade Failure"}
    ]


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
