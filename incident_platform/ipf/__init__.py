"""Incident Platform Framework (IPF) - main modules."""

__version__ = "0.2.0"

# Core modules
from . import (
    audit,      # Append-only audit log
    check,      # Output validation for AI responses
    config,     # Configuration loader
    db,         # Database connection and schema
    engine,     # Main incident engine
    evid,       # Evidence ledger
    flow,       # LangGraph workflow with pause/resume
    gate,       # Approval gate
    gen,        # Synthetic data generator
    graph,      # Dependency graph builder
    ledger,     # Impact calculator (forecast vs actual)
    live,       # Live model with LLM API
    mock,       # Mock AI (rule-based fallback)
    scen,       # Scenario loader and player
    track,      # Action tracker
    valid,      # Validation engine
)

__all__ = [
    "audit", "check", "config", "db", "engine", "evid", "flow", "gate",
    "gen", "graph", "ledger", "live", "mock", "scen", "track", "valid"
]
