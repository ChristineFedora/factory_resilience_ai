"""
Evidence Score Calculator

Computes a confidence score (0-100) for incident evidence based on:
- Quality of evidence (CONFIRMED vs SUSPECTED)
- Evidence source trust levels
- Coverage of identified problem areas
- Hypothesis backing

Python-computed, not AI-generated. Used for validation and reporting.
"""


def calculate_hypothesis_confidence(db, inc_id, cfg):
    """
    Compute Python-derived confidence band for an incident's evidence.
    Returns "High", "Medium", or "Low" band.
    
    This is independent of AI assessment - purely based on evidence quality.
    """
    result = calculate_evidence_score(db, inc_id, cfg)
    return result["rating"]


def band_to_points(band):
    """Convert band to numeric level for comparison."""
    return {"High": 2, "Medium": 1, "Low": 0}.get(band, 0)


def points_to_band(points):
    """Convert numeric level back to band."""
    return {2: "High", 1: "Medium", 0: "Low"}.get(points, "Low")


def band_gap(ai_band, calc_band):
    """
    Compute gap between AI band and calculated band.
    Returns gap magnitude (0, 1, or 2+).
    """
    ai_pts = band_to_points(ai_band)
    calc_pts = band_to_points(calc_band)
    return abs(ai_pts - calc_pts)


def should_flag_hypothesis(ai_band, calc_band):
    """
    Determine if hypothesis should be flagged for human review.
    Flag if gap > 1 level (e.g., AI=High, Calc=Low).
    Returns True if gap > 1.
    """
    return band_gap(ai_band, calc_band) > 1


def calculate_evidence_score(db, inc_id, cfg):
    """
    Compute evidence quality score for an incident.
    
    Returns dict with:
    - score: 0-100 confidence level
    - breakdown: detailed scoring factors
    - rating: "High", "Medium", "Low"
    """
    
    # Get all evidence for this incident
    evidence_rows = db.execute(
        "SELECT id, label, source FROM evidence WHERE inc=?",
        (inc_id,)
    ).fetchall()
    
    if not evidence_rows:
        return {
            "score": 0,
            "rating": "Low",
            "breakdown": {
                "confirmed_count": 0,
                "suspected_count": 0,
                "trust_score": 0,
                "coverage_score": 0,
                "hypothesis_score": 0
            }
        }
    
    # 1. Evidence quality factor (40 points max)
    confirmed = sum(1 for e in evidence_rows if e[1] == "CONFIRMED")
    suspected = sum(1 for e in evidence_rows if e[1] == "SUSPECTED")
    total = confirmed + suspected
    
    # Ratio of confirmed to total (0-40 points)
    quality_factor = (confirmed / total * 40) if total > 0 else 0
    
    # 2. Source trust factor (30 points max)
    trusted_sources = cfg.get("trusted_sources", [])
    trust_score = 0
    
    for evidence in evidence_rows:
        source = evidence[2]
        if source in trusted_sources:
            trust_score += 2  # 2 points per trusted source
        else:
            trust_score += 1  # 1 point per other source
    
    # Cap at 30 points
    source_factor = min(trust_score / (total * 2.5) * 30, 30) if total > 0 else 0
    
    # 3. Coverage factor (20 points max)
    # How many distinct assets have evidence?
    assets = db.execute(
        "SELECT COUNT(DISTINCT asset) as cnt FROM evidence WHERE inc=?",
        (inc_id,)
    ).fetchone()
    asset_count = assets[0] if assets else 0
    
    # Arbitrary: good coverage is >= 2 distinct assets
    coverage_factor = min(asset_count / 2 * 20, 20)
    
    # 4. Hypothesis backing factor (10 points max)
    # Do hypotheses cite evidence?
    hyps = db.execute(
        "SELECT COUNT(*) as cnt FROM hyp WHERE inc=? AND status='CURRENT'",
        (inc_id,)
    ).fetchone()
    hyp_count = hyps[0] if hyps else 0
    
    # Hypotheses + evidence = better score (max 10 points)
    hypothesis_factor = min((hyp_count / 2) * 10, 10)
    
    # Total score
    total_score = quality_factor + source_factor + coverage_factor + hypothesis_factor
    
    # Determine rating band
    if total_score >= 75:
        rating = "High"
    elif total_score >= 50:
        rating = "Medium"
    else:
        rating = "Low"
    
    return {
        "score": round(total_score, 1),
        "rating": rating,
        "breakdown": {
            "confirmed_count": confirmed,
            "suspected_count": suspected,
            "total_evidence": total,
            "quality_factor": round(quality_factor, 1),
            "source_factor": round(source_factor, 1),
            "coverage_factor": round(coverage_factor, 1),
            "hypothesis_factor": round(hypothesis_factor, 1),
            "distinct_assets": asset_count,
            "trusted_source_ratio": round(confirmed / total * 100, 1) if total > 0 else 0
        }
    }


def validate_hypothesis_confidence(db, hyp_id):
    """
    Validate a hypothesis confidence level based on evidence backing.
    Returns (is_valid, reason).
    """
    hyp = db.execute(
        "SELECT inc, name, band FROM hyp WHERE id=?",
        (hyp_id,)
    ).fetchone()
    
    if not hyp:
        return False, "Hypothesis not found"
    
    inc_id = hyp[0]
    band = hyp[2]
    
    # Count evidence supporting this hypothesis
    # (This would be tracked in a hyp_evidence linking table in production)
    # For now, we validate that there's enough total evidence
    evidence_count = db.execute(
        "SELECT COUNT(*) as cnt FROM evidence WHERE inc=?",
        (inc_id,)
    ).fetchone()[0]
    
    if band == "High" and evidence_count < 2:
        return False, f"'High' confidence needs 2+ evidence items; found {evidence_count}"
    elif band == "Medium" and evidence_count < 1:
        return False, f"'Medium' confidence needs 1+ evidence items; found {evidence_count}"
    
    return True, "ok"


# ---- per-hypothesis score (plain points, easy to explain) ----
PTS = {"CONFIRMED": 2, "SUSPECTED": 1, "MISSING": -1}


def points(labels, cites):
    """labels = {evidence_id: label}. Each distinct cited item adds its points."""
    return sum(PTS.get(labels.get(i), 0) for i in set(cites))


def band(p):
    """High needs 5+ points, Medium 2-4, otherwise Low."""
    return "High" if p >= 5 else "Medium" if p >= 2 else "Low"
