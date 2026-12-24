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

from ipf import config, db, engine, live, gen, flow, score, gate, brief
from investigation_agent import investigate_incident, AIModelWrapper

# Initialize Flask
app = Flask(__name__)

# Optional shared secret: if BACKEND_TOKEN is set, every call must send it.
TOKEN = os.getenv("BACKEND_TOKEN", "")


@app.before_request
def need_token():
    if not TOKEN or request.method == "OPTIONS" or request.path.endswith("/health"):
        return None
    if request.headers.get("Authorization") != f"Bearer {TOKEN}":
        return jsonify({"error": "unauthorised"}), 401


CORS(app, origins=os.getenv("CORS_ORIGINS", "http://localhost:8501,http://127.0.0.1:8501").split(","))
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


def target_time():
    """Last event time of the loaded scenario, rounded up (used by the Run to time slider)."""
    return max(1, int(-(-max([e.get("t", 0) for e in _scenario_events] or [1]) // 1)))


@app.route("/api/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "timestamp": datetime.now().isoformat()
    }), 200


def build_dependency_graph(db, inc_id):
    """Real asset links for this scenario (plant P0 holds the scenario's own assets)."""
    ids = sorted(r[0] for r in db.execute("select id from asset where plant='P0'"))
    keep = set(ids)
    edges = [{"source": x, "target": y} for x, y in db.execute("select src,dst from link") if x in keep and y in keep]
    return {"image_url": None, "caption": f"{len(ids)} assets and {len(edges)} links from the plant model",
            "nodes": [{"id": i, "label": i} for i in ids], "edges": edges}


def build_impact_ledger(summ):
    """Delivery impact from the real ledger, never estimated from evidence counts."""
    a = (summ or {}).get("actual") or {}
    if not a:
        return {"cards": [], "segments": []}
    cards = [{"label": "Units accepted", "value": a["accepted"], "note": "counted toward the order"},
             {"label": "Units outstanding", "value": a["outstanding"], "note": "not yet delivered"},
             {"label": "Units on quality hold", "value": a["held"], "note": "never counted as accepted"},
             {"label": "Trial units", "value": a["trial"], "note": "counted only after quality sign-off"}]
    return {"cards": cards, "segments": [{"segment": c["label"], "units": c["value"]} for c in cards]}


@app.route("/api/incident", methods=["GET"])
def get_incident():
    """
    Main endpoint returning complete incident data for the frontend.
    Returns everything needed to render the 4-step workflow.
    """
    logger.info("[get_incident] Called")
    init()
    
    print(f">>> [get_incident] Checking for open incidents...")
    
    # Try to get the current open incident, don't fall back to closed incidents
    inc = None
    if _engine:
        inc = _engine.cur() or _engine.last()
    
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
    if _db:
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
    if _db:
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
    if _db:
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


    inc_id = inc_dict.get("id", "unknown")
    summ = {}
    if _engine:
        try:
            summ = _engine.summary()
        except Exception as e:
            logger.error(f"Error building summary: {e}")
            summ = {}
    try:
        evidence_score_data = score.calculate_evidence_score(_db, inc_id, _cfg)
    except Exception as e:
        logger.error(f"Error computing evidence score: {e}")
        evidence_score_data = {"score": 0, "rating": "n/a", "breakdown": {"confirmed_count": 0, "suspected_count": 0}}
    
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
    
    # Build hypothesis view with ordering
    order = {"High": 0, "Medium": 1, "Low": 2}
    hyp_view: list = []
    if hypotheses_from_ai and isinstance(hypotheses_from_ai, list):
        def get_sort_key(h):
            calc_val = h.get("calc") if isinstance(h, dict) else None
            return order.get(calc_val, 3) if isinstance(calc_val, str) else 3
        hyp_view = [{"title": h.get("title", "Unknown") if isinstance(h, dict) else "Unknown", 
                     "band": h.get("band") if isinstance(h, dict) else None, 
                     "calc": h.get("calc") if isinstance(h, dict) else None, 
                     "flag": h.get("flag") if isinstance(h, dict) else False,
                     "description": f"AI confidence: {str(h.get('band', 'Unknown') if isinstance(h, dict) else 'Unknown').title()}. Evidence check: {str(h.get('calc', 'Unknown') if isinstance(h, dict) else 'Unknown').title()}."
                                    + (" The two disagree, so a person should review the evidence." if (h.get("flag") if isinstance(h, dict) else False) else "")}
                    for h in sorted(hypotheses_from_ai, key=get_sort_key)]
    
    # Get current user's role
    current_user = _current_user or "analyst"
    current_role = _cfg.get("users", {}).get(current_user, "analyst") if _cfg else "analyst"
    
    # Build acting_users from config
    acting_users = []
    if _cfg:
        for user, role in _cfg.get("users", {}).items():
            acting_users.append({"name": user, "role": role})
    
    # Get approval actions from database
    approvals = []
    rec, imp = {}, {}
    if _db and _engine and _cfg:
        try:
            inc_id = inc_dict.get("id")
            c = brief.ctx(_db, _cfg, _engine.graph(), inc_id)
            rec, imp = brief.recurrence(_db, _cfg, c), brief.impact(c)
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
                    approvers = [r[1] for r in approval_rows if r[2] == "APPROVE"]
                    approved_by = ", ".join(approvers) if approvers else None
                
                blocked_reason = None
                if not can_act:
                    if status != "AWAITING_APPROVAL":
                        blocked_reason = f"Action is {status.lower()}"
                    else:
                        blocked_reason = f"Requires {', '.join(required_roles)} role" if required_roles else "No role specified"
                
                try:
                    extra = brief.for_action(_db, _cfg, c, kind, note)
                except Exception as e:
                    logger.error(f"Brief failed for {action_id}: {e}")
                    extra = {}
                approvals.append({
                    "brief": extra.get("lines", []),
                    "confidence": extra.get("confidence", {}),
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
            "delivery_status": summ.get("delivery") or "ON_TRACK",
            "escalated": bool(inc_dict.get("esc")),
            "reopened_count": inc_dict.get("reopen", 0),
            "simulated_time": _simulation_time,
            "guardrail_message": None
        },
        "current_user": {
            "name": current_user,
            "role": current_role
        },
        "acting_users": acting_users,
        "approvals": approvals,
        "recurrence": rec,
        "impact": imp,
        "scenarios": get_scenarios(),
        "simulation": {
            "target_time": target_time()
        },
        "scenario": {
            "hypothesis": inc_dict.get("note", "Incident under review")
        },
        "overview_description": f"Incident {inc_dict.get('id', 'unknown')} detected. {len(evidence)} evidence records found. {len(hypotheses_from_ai)} hypotheses generated.",
        "overview_metrics": [
            {"label": "Total Evidence", "value": len(evidence), "note": "pieces of data"},
            {"label": "Hypotheses", "value": len(hypotheses_from_ai), "note": "likely causes"},
            {"label": "Status", "value": inc_dict.get("status", "OPEN"), "note": "current state"},
            {"label": "Duration", "value": f"{_simulation_time:g} h", "note": "simulated time"}
        ],
        "hypotheses": hyp_view or hypotheses_from_ai,
        "evidence": evidence,
        "graph": build_dependency_graph(_db, inc_dict.get("id")),
        "ledger": build_impact_ledger(summ),
        "ai_status": ai_status,
        "decision_posture": decision_posture,
        "recommendations": recommendations_from_ai,
        "report": {
            "title": "Incident Report",
            "status": inc_dict.get("status", "OPEN"),
            "fields": [
                {"label": "ID", "value": inc_dict.get("id", "unknown")},
                {"label": "Status", "value": inc_dict.get("status", "OPEN")},
                {"label": "Delivery", "value": summ.get("delivery") or "n/a"},
                {"label": "Times reopened", "value": inc_dict.get("reopen", 0)},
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
    data = request.get_json(silent=True) or {}
    name = data.get("name", "analyst")
    init()
    if _cfg and name != "analyst" and name not in _cfg.get("users", {}):
        return jsonify({"success": False, "error": f"Unknown user: {name}"}), 400
    _current_user = name
    return jsonify({"success": True, "user": _current_user}), 200


@app.route("/api/scenario/select", methods=["POST"])
def select_scenario():
    """Load a scenario by ID."""
    global _db, _engine, _cfg, _simulation_time, _initialized, _scenario_events, _event_index
    
    data = request.get_json(silent=True) or {}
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
        
        for h in scenario.get("history", []):
            _db.execute("insert or ignore into history values (?,?,?,?,?)", tuple(h))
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
    global _simulation_time, _engine, _scenario_events, _event_index, _db
    
    if not _scenario_events or _event_index >= len(_scenario_events):
        return jsonify({"success": False, "error": "No more events to process"}), 400
    
    # Ensure engine is initialized
    if _engine is None:
        return jsonify({"success": False, "error": "Engine not initialized. Load a scenario first."}), 400
    
    # Get next event and process it
    event = _scenario_events[_event_index]
    _event_index += 1
    
    try:
        _engine.handle(event)
        _simulation_time = event.get("t", _simulation_time + 1)
        logger.info(f"Processed event {_event_index}: {event.get('kind')} at t={_simulation_time}")
        if _db:
            _db.commit()  # Ensure data is persisted
    except Exception as e:
        logger.error(f"Failed to process event: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 400
    
    return jsonify({"success": True, "time": _simulation_time, "event_index": _event_index}), 200


@app.route("/api/simulation/run-to", methods=["POST"])
def simulation_run_to():
    """Run simulation to specified time."""
    global _simulation_time, _engine, _scenario_events, _event_index, _db
    data = request.get_json(silent=True) or {}
    target = data.get("time", 100)
    
    if _engine is None:
        return jsonify({"success": False, "error": "Engine not initialized. Load a scenario first."}), 400
    
    try:
        # Process all events up to target time
        while _event_index < len(_scenario_events):
            event = _scenario_events[_event_index]
            if event.get("t", 0) > target:
                break
            _engine.handle(event)
            _event_index += 1
            _simulation_time = event.get("t", _simulation_time + 1)
        if _db:
            _db.commit()  # Ensure data is persisted
        logger.info(f"Simulation run to t={_simulation_time}, processed {_event_index} events")
    except Exception as e:
        logger.error(f"Failed to run simulation: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 400
    
    return jsonify({"success": True, "time": _simulation_time, "event_index": _event_index}), 200


@app.route("/api/simulation/run-all", methods=["POST"])
def simulation_run_all():
    """Run entire simulation."""
    global _simulation_time, _engine, _scenario_events, _event_index, _db
    
    if _engine is None:
        return jsonify({"success": False, "error": "Engine not initialized. Load a scenario first."}), 400
    
    logger.info(f"[run-all] Starting with {len(_scenario_events)} events, current index={_event_index}")
    
    try:
        # Process all remaining events
        while _event_index < len(_scenario_events):
            event = _scenario_events[_event_index]
            logger.info(f"[run-all] Processing event {_event_index}: {event.get('kind')}")
            _engine.handle(event)
            _event_index += 1
            _simulation_time = event.get("t", _simulation_time + 1)
        if _db:
            _db.commit()  # Ensure data is persisted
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
    global _simulation_time, _initialized, _engine, _current_user, _scenario_events, _event_index, _db
    logger.info("[reset] Called")
    _simulation_time = 0
    _initialized = False
    _current_user = None  # Reset to default analyst
    _scenario_events = []  # Clear scenario events
    _event_index = 0  # Reset event counter
    
    # The audit log is append-only, so reset means starting a fresh database
    _db = None
    _engine = None

    return jsonify({"success": True}), 200


@app.route("/api/approvals/<approval_id>/<action>", methods=["POST"])
def approve_action(approval_id, action):
    """Handle approval action (approve, return, reject)."""
    global _db, _engine, _cfg, _current_user
    init()
    
    if action.upper() not in ["APPROVE", "RETURN", "REJECT"]:
        return jsonify({"success": False, "error": f"Invalid action: {action}"}), 400
    
    if not _db or not _engine:
        return jsonify({"success": False, "error": "Database or engine not initialized"}), 500
    
    try:
        # Get the action details from database
        a = _db.execute("SELECT * FROM action WHERE id=?", (approval_id,)).fetchone()
        if a is None:
            return jsonify({"success": False, "error": "Action not found"}), 404
        
        # Get reason from request
        data = request.get_json(silent=True) or {}
        reason = data.get("reason", "")
        
        # Go through the engine so the incident state moves on, at simulated time
        who = _current_user or "analyst"
        result = _engine.on_decide(_simulation_time, {"action": approval_id, "user": who,
                                                       "decision": action.upper(), "reason": reason})
        if _db:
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
        
    except (gate.Denied, engine.Illegal) as e:
        return jsonify({"success": False, "error": str(e)}), 403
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
    port = int(os.environ.get("PORT", 5000))
    # Render sets RENDER and needs 0.0.0.0; on your own PC stay private on 127.0.0.1
    host = os.environ.get("HOST", "0.0.0.0" if os.environ.get("RENDER") else "127.0.0.1")
    app.run(host=host, port=port, debug=False)
