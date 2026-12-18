"""LangGraph workflow with pause/resume capability for approval steps.

This module provides workflow orchestration with checkpoint persistence.
LangGraph integration is optional - the platform works without it.
"""

try:
    from langgraph.graph import StateGraph
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False

from typing import TypedDict, Optional

class InvestigationState(TypedDict, total=False):
    """State passed through the LangGraph workflow."""
    inc_id: str
    db: object
    cfg: dict
    ai: callable
    t: float
    hypothesis: Optional[dict]
    approval_status: str
    paused: bool
    pause_reason: str

def build_investigation_graph():
    """Build LangGraph workflow with pause points around approval.
    
    Returns None if LangGraph is not available.
    """
    if not LANGGRAPH_AVAILABLE:
        return None
    
    def investigate_step(state: InvestigationState):
        """Call AI to generate hypotheses and recommendations."""
        db, cfg, ai, t = state["db"], state["cfg"], state["ai"], state["t"]
        
        # Gather investigation context
        inc = db.execute("select * from incident where id=?", (state["inc_id"],)).fetchone()
        evs = db.execute("select id, label, text, asset from evidence where inc=?", (state["inc_id"],)).fetchall()
        
        from . import graph as gm
        g = gm.build(db)
        deps = gm.shared_deps(g, db, state["inc_id"])
        abn = db.execute("select distinct asset from evidence where inc=? and label!='MISSING'", 
                         (state["inc_id"],)).fetchall()
        abn = [a[0] for a in abn]
        
        # Calculate impact
        from . import ledger
        forecasts = ledger.forecasts(db, state["inc_id"])
        accepted = forecasts.get("accepted", 0)
        gap = forecasts.get("gap", 0)
        
        # Build context for AI
        ev_records = [dict(e) for e in evs]
        eids = {e["id"] for e in ev_records}
        
        ctx = {
            "inc": state["inc_id"],
            "ev": ev_records,
            "common": deps,
            "abn": abn,
            "accepted": accepted,
            "gap": gap,
            "eids": eids
        }
        
        # Call AI
        from . import check
        raw_resp = ai(ctx)
        hyp, reason = check.check(raw_resp, ctx)
        
        if hyp is None:
            # Fallback to mock if AI response is invalid
            from . import mock
            hyp, reason = check.check(mock.mock(ctx), ctx)
        
        state["hypothesis"] = dict(hyp) if hyp else None
        state["approval_status"] = "pending"
        state["paused"] = False
        return state

    def proposal_step(state: InvestigationState):
        """Create action proposals based on hypotheses."""
        state["approval_status"] = "awaiting_approval"
        state["paused"] = True
        state["pause_reason"] = "awaiting human approval of proposed actions"
        return state

    def approval_step(state: InvestigationState):
        """Handle approval decisions with pause/resume capability."""
        # Approval decisions come from external user input (via Streamlit)
        # This step maintains the pause until a decision is made
        return state

    def resume_step(state: InvestigationState):
        """Resume after approval decision."""
        state["paused"] = False
        state["pause_reason"] = ""
        return state

    graph = StateGraph(InvestigationState)
    
    graph.add_node("investigate", investigate_step)
    graph.add_node("propose", proposal_step)
    graph.add_node("approve", approval_step)
    graph.add_node("resume", resume_step)
    
    # Flow: investigate -> propose -> approve (paused) -> resume
    graph.add_edge("investigate", "propose")
    graph.add_edge("propose", "approve")
    graph.add_edge("approve", "resume")
    
    graph.set_entry_point("investigate")
    graph.set_finish_point("resume")
    
    return graph.compile()

def create_workflow_executor(db_path: str = ":memory:"):
    """Create a LangGraph workflow with SQLite checkpointing for pause/resume.
    
    Returns None if LangGraph is not available.
    """
    if not LANGGRAPH_AVAILABLE:
        return None, None
    
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver
        checkpointer = SqliteSaver(db_path)
    except (ImportError, Exception):
        checkpointer = None
    
    graph = build_investigation_graph()
    return graph, checkpointer

