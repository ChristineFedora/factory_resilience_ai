from typing import List, Literal
from pydantic import BaseModel, ConfigDict, ValidationError

class Cite(BaseModel):
    evidence_id: int
    why: str

class Hyp(BaseModel):
    name: str
    band: Literal["High", "Medium", "Low"]
    cites: List[Cite]

class Rec(BaseModel):
    action: str
    condition: str

class Resp(BaseModel):
    model_config = ConfigDict(extra="forbid")   # an unknown field such as "approved" is rejected
    incident_id: str
    accepted: float
    gap: float
    hyps: List[Hyp]
    gaps: List[str]
    recs: List[Rec]

def check(raw, ctx):
    """Returns (response, 'ok') or (None, reason). Structure by Pydantic, content by our own rules."""
    try:
        r = Resp(**raw)
    except (ValidationError, TypeError):
        return None, "structure"
    if r.incident_id != ctx["inc"]:
        return None, "wrong incident"
    if abs(r.accepted - ctx["accepted"]) > 0.01 or abs(r.gap - ctx["gap"]) > 0.01:
        return None, "number mismatch"
    for h in r.hyps:
        for c in h.cites:
            if c.evidence_id not in ctx["eids"]:
                return None, f"unknown evidence {c.evidence_id}"
            if not c.why.strip():
                return None, "citation has no reason"
    return r, "ok"
