"""
Backend API Server for Incident Platform - New Contract
Serves comprehensive incident data to match the new Streamlit frontend
Integrates LangGraph for pause/resume around approval steps.
"""

import json
import os
import sys
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS
import logging

# Ensure we're in the incident_platform directory
_script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(_script_dir)
sys.path.insert(0, _script_dir)

from ipf import config, db, engine, live, gen, flow, score, gate
from investigation_agent import get_investigation_agent, investigate_incident, AIModelWrapper

# Initialize Flask
app = Flask(__name__)

# Debug: Write to file immediately
try:
    with open('api_debug.log', 'w') as f:
        f.write("API Server started\n")
        f.flush()
except:
    pass  # Ignore if file can't be written

CORS(app)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global error handler
@app.errorhandler(Exception)
def handle_error(error):
    logger.error(f"[GLOBAL] Unhandled exception: {type(error).__name__}: {error}", exc_info=True)
    import traceback
    with open('api_debug.log', 'a') as f:
        f.write(f"\n[ERROR] {type(error).__name__}: {error}\n")
        f.write(traceback.format_exc())
    return jsonify({"error": str(error), "type": type(error).__name__}), 500

# Global state
_db = None
_engine = None
_cfg = None
_initialized = False
_current_user = None
_simulation_time = 0
_workflow_graph = None
_workflow_checkpointer = None
_scenario_events = []  # Store events from loaded scenario
_event_index = 0  # Track which event to process next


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


def build_dependency_graph(db, inc_id):
    """Build dependency graph from evidence and hypotheses."""
    try:
        # Get all assets mentioned in evidence for this incident
        assets = {}
        rows = db.execute(
            "SELECT DISTINCT asset FROM evidence WHERE inc=? AND asset IS NOT NULL",
            (inc_id,)
        ).fetchall()
        
        for row in rows:
            asset = row[0]
            if asset:
                assets[asset] = True
        
        # Build nodes from assets
        nodes = []
        for asset in assets.keys():
            nodes.append({
                "id": asset,
                "label": asset.replace("_", " ").title()
            })
        
        # Build edges based on typical dependencies
        edges = []
        asset_list = list(assets.keys())
        
        # Add some logical connections based on common patterns
        dependency_patterns = {
            "web_server": ["database", "cache"],
            "api": ["database", "message_queue"],
            "cache": ["database"],
            "message_queue": ["database"],
            "database": []
        }
        
        for source in asset_list:
            for target in asset_list:
                if source != target:
                    source_key = source.lower().replace(" ", "_")
                    target_key = target.lower().replace(" ", "_")
                    
                    # Check if there's a dependency pattern
                    for pattern, deps in dependency_patterns.items():
                        if pattern in source_key:
                            for dep in deps:
                                if dep in target_key:
                                    edges.append({
                                        "source": source,
                                        "target": target
                                    })
        
        return {
            "image_url": None,
            "caption": f"System dependency graph - {len(nodes)} components, {len(edges)} connections",
            "nodes": nodes,
            "edges": edges
        }
    except Exception as e:
        logger.error(f"Error building dependency graph: {e}")
        return {
            "image_url": None,
            "caption": "Dependency graph",
            "nodes": [],
            "edges": []
        }


def build_impact_ledger(db, evidence, inc_id):
    """Build impact ledger from evidence and incident data."""
    try:
        # Calculate impact metrics
        total_evidence = len(evidence)
        
        # Count evidence by source/type
        evidence_by_source = {}
        for e in evidence:
            source = e.get("source", "unknown")
            evidence_by_source[source] = evidence_by_source.get(source, 0) + 1
        
        # Build cards with metrics
        cards = []
        
        # Total impact estimate (based on evidence count)
        impact_severity = min(100, total_evidence * 15)
        cards.append({
            "label": "Impact Severity",
            "value": f"{impact_severity}%",
            "note": "Based on evidence accumulation"
        })
        
        # Customer impact estimate
        customer_impact = total_evidence * 50 if total_evidence > 0 else 0
        cards.append({
            "label": "Customers Affected",
            "value": customer_impact,
            "note": f"{total_evidence} evidence records"
        })
        
        # Service degradation
        degradation = min(99, total_evidence * 20)
        cards.append({
            "label": "Service Degradation",
            "value": f"{degradation}%",
            "note": "Estimated performance impact"
        })
        
        # Financial impact estimate ($1000 per evidence record)
        financial_impact = total_evidence * 1000
        cards.append({
            "label": "Financial Impact",
            "value": f"${financial_impact:,}",
            "note": "Estimated cost of downtime"
        })
        
        # Build segments by evidence source
        segments = []
        for source, count in sorted(evidence_by_source.items()):
            percentage = (count / total_evidence * 100) if total_evidence > 0 else 0
            segments.append({
                "segment": source or "Unknown",
                "value": count,
                "percentage": percentage
            })
        
        # If no segments, add a default one
        if not segments:
            segments = [{"segment": "No data", "value": 0, "percentage": 0}]
        
        return {
            "cards": cards,
            "segments": segments
        }
    except Exception as e:
        logger.error(f"Error building impact ledger: {e}")
        return {
            "cards": [],
            "segments": []
        }


@app.route("/api/incident", methods=["GET"])
def get_incident():
    """
    Main endpoint returning complete incident data for the frontend.
    Returns everything needed to render the 4-step workflow.
    """
    with open('api_debug.log', 'a') as f:
        f.write("\n[ROUTE] get_incident called\n")
        f.flush()
    
    try:
        with open('api_debug.log', 'a') as f:
            f.write("[DEBUG] Inside try block\n")
            f.flush()
        
        logger.info("[get_incident] Called")
        init()
        
        with open('api_debug.log', 'a') as f:
            f.write("[DEBUG] init() complete\n")
            f.flush()
        
        print(f">>> [get_incident] Checking for open incidents...")
        
        # Try to get the current open incident, don't fall back to closed incidents
        inc = _engine.cur()
        
        with open('api_debug.log', 'a') as f:
            f.write(f"[DEBUG] inc = {inc}\n")
            f.flush()
        
        if inc is None:
            print(f">>> [get_incident] No incident found - returning empty response")
            logger.info("[get_incident] No incident found - returning empty response")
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
        print(f">>> [get_incident] Found incident {inc_dict.get('id')} with status {inc_dict.get('status')}")
        logger.info(f"[get_incident] Found incident {inc_dict.get('id')} with status {inc_dict.get('status')}")
        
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
        try:
            evidence_score_data = score.calculate_evidence_score(_db, inc_id, _cfg)
        except Exception as e:
            logger.error(f"Error calculating score: {e}")
            evidence_score_data = {"points": 0, "rating": "Low", "breakdown": {"confirmed_count": 0, "suspected_count": 0}}
        
        # Run investigation agent for hypotheses and recommendations
        try:
            # Wrap the live_model function to provide an object interface
            ai_model_wrapper = None
            if hasattr(live, 'live_model'):
                ai_model_wrapper = AIModelWrapper(live.live_model)
            
            investigation_result = investigate_incident(
                incident=inc_dict,
                evidence=evidence,
                ai_model=ai_model_wrapper
            )
            
            # Use investigation results
            hypotheses_from_ai = investigation_result.hypotheses
            recommendations_from_ai = investigation_result.recommendations
            ai_status = investigation_result.ai_status
            decision_posture = investigation_result.decision_posture
            
            logger.info(f"Investigation source: {investigation_result.source}, confidence: {investigation_result.confidence}")
            if investigation_result.errors:
                logger.warning(f"Investigation errors: {investigation_result.errors}")
        except Exception as e:
            logger.error(f"Investigation agent error: {e}")
            hypotheses_from_ai = hypotheses  # Fallback to database hypotheses
            recommendations_from_ai = ["Record evidence", "Generate hypotheses", "Review findings"]
            ai_status = "ERROR"
            decision_posture = "Investigation unavailable"
        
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
            "overview_description": f"Incident {inc_dict.get('id', 'unknown')} detected. {len(evidence)} evidence records found. {len(hypotheses_from_ai)} hypotheses generated.",
            "overview_metrics": [
                {"label": "Total Evidence", "value": len(evidence), "note": "pieces of data"},
                {"label": "Hypotheses", "value": len(hypotheses_from_ai), "note": "likely causes"},
                {"label": "Status", "value": inc_dict.get("status", "OPEN"), "note": "current state"},
                {"label": "Duration", "value": f"{_simulation_time}s", "note": "simulated time"}
            ],
            "hypotheses": hypotheses_from_ai,
            "evidence": evidence,
            "graph": build_dependency_graph(_db, inc_dict.get("id")),
            "ledger": build_impact_ledger(_db, evidence, inc_dict.get("id")),
            "ai_status": ai_status,
            "decision_posture": decision_posture,
            "recommendations": recommendations_from_ai,
            "report": {
                "title": "Incident Report",
                "status": inc_dict.get("status", "OPEN"),
                "fields": [
                    {"label": "ID", "value": inc_dict.get("id", "unknown")},
                    {"label": "Status", "value": inc_dict.get("status", "OPEN")},
                    {"label": "Description", "value": inc_dict.get("note", "No description")},
                    {"label": "Evidence Score", "value": f"{evidence_score_data.get('points', 0)}/10 ({evidence_score_data.get('rating', 'Low')})"},
                    {"label": "Confirmed Evidence", "value": evidence_score_data.get('breakdown', {}).get('confirmed_count', 0)},
                    {"label": "Suspected Evidence", "value": evidence_score_data.get('breakdown', {}).get('suspected_count', 0)}
                ]
            },
            "evidence_score": evidence_score_data,
            "audit": audit
        }), 200
    
    except Exception as e:
        with open('api_debug.log', 'a') as f:
            f.write(f"\n[EXCEPTION] {type(e).__name__}: {e}\n")
            import traceback
            f.write(traceback.format_exc())
            f.flush()
        
        logger.error(f"[get_incident] Fatal error: {type(e).__name__}: {e}", exc_info=True)
        import traceback
        print(f"ERROR in get_incident: {traceback.format_exc()}")
        return jsonify({"error": str(e), "type": type(e).__name__}), 500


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
    global _db, _engine, _cfg, _simulation_time, _initialized, _scenario_events, _event_index
    
    import sys
    
    data = request.get_json() or {}
    scenario_id = data.get("scenario_id", "golden")
    
    scenario_file = f"scenarios/{scenario_id}.json"
    if not os.path.exists(scenario_file):
        return jsonify({"success": False, "error": f"Scenario not found: {scenario_id}"}), 404
    
    try:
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
        
        # Store events for processing via /api/simulation/next
        # Do NOT execute them automatically - let user control progression
        _scenario_events = scenario.get("events", [])
        _event_index = 0
        
        logger.info(f"Scenario loaded: {scenario_id} with {len(_scenario_events)} events ready to process")
        
    except Exception as e:
        logger.error(f"Failed to load scenario: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 400
    
    return jsonify({"success": True, "scenario": scenario_id}), 200


@app.route("/api/simulation/next", methods=["POST"])
def simulation_next():
    """Process next simulation event."""
    global _simulation_time, _engine, _scenario_events, _event_index
    
    if not _scenario_events or _event_index >= len(_scenario_events):
        return jsonify({"success": False, "error": "No more events to process"}), 400
    
    # Get next event and process it
    event = _scenario_events[_event_index]
    _event_index += 1
    
    try:
        _engine.handle(event)
        _simulation_time = event.get("t", _simulation_time + 1)
        logger.info(f"Processed event {_event_index}: {event.get('kind')} at t={_simulation_time}")
    except Exception as e:
        logger.error(f"Failed to process event: {e}")
        return jsonify({"success": False, "error": str(e)}), 400
    
    return jsonify({"success": True, "time": _simulation_time, "event_index": _event_index}), 200


@app.route("/api/simulation/run-to", methods=["POST"])
def simulation_run_to():
    """Run simulation to specified time."""
    global _simulation_time, _engine, _scenario_events, _event_index
    data = request.get_json() or {}
    target = data.get("time", 100)
    
    try:
        # Process all events up to target time
        while _event_index < len(_scenario_events):
            event = _scenario_events[_event_index]
            if event.get("t", 0) > target:
                break
            _engine.handle(event)
            _event_index += 1
            _simulation_time = event.get("t", _simulation_time + 1)
        logger.info(f"Simulation run to t={_simulation_time}, processed {_event_index} events")
    except Exception as e:
        logger.error(f"Failed to run simulation: {e}")
        return jsonify({"success": False, "error": str(e)}), 400
    
    return jsonify({"success": True, "time": _simulation_time, "event_index": _event_index}), 200


@app.route("/api/simulation/run-all", methods=["POST"])
def simulation_run_all():
    """Run entire simulation."""
    global _simulation_time, _engine, _scenario_events, _event_index
    
    logger.info(f"[run-all] Starting with {len(_scenario_events)} events, current index={_event_index}")
    
    try:
        # Process all remaining events
        while _event_index < len(_scenario_events):
            event = _scenario_events[_event_index]
            logger.info(f"[run-all] Processing event {_event_index}: {event.get('kind')}")
            _engine.handle(event)
            _event_index += 1
            _simulation_time = event.get("t", _simulation_time + 1)
        logger.info(f"[run-all] Simulation complete: t={_simulation_time}, processed {_event_index} total events")
    except Exception as e:
        logger.error(f"[run-all] Failed to run simulation: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 400
    
    return jsonify({"success": True, "time": _simulation_time, "event_index": _event_index}), 200


@app.route("/api/simulation/reset", methods=["POST"])
def simulation_reset():
    """Reset simulation."""
    global _simulation_time, _initialized, _engine, _current_user, _scenario_events, _event_index
    logger.info("[reset] Called")
    _simulation_time = 0
    _initialized = False
    _current_user = None  # Reset to default analyst
    _scenario_events = []  # Clear scenario events
    _event_index = 0  # Reset event counter
    
    # Reset the engine to clear all incidents and their data
    if _engine:
        try:
            _engine.reset()
            logger.info("[reset] Engine reset successfully")
        except Exception as e:
            logger.error(f"Error resetting engine: {e}")
    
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
        {"id": "cascade", "name": "cascade", "label": "Cascade Failure"},
        {"id": "independent", "name": "independent", "label": "Independent Failure"}
    ]


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
