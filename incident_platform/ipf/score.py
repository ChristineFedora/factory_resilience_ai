"""
Evidence Score Calculator

Computes a confidence score for incident evidence and hypotheses.
Uses a simple points system:
  - CONFIRMED evidence: +2 points
  - SUSPECTED evidence: +1 point
  - From trusted source: +1 point
  
Hypothesis band is determined by total points:
  - 5+ points: High
  - 2-4 points: Medium
  - <2 points: Low

Python-computed, not AI-generated. Used for validation and reporting.
"""


def calculate_hypothesis_confidence(db, inc_id, cfg):
    """
    Compute Python-derived confidence band for an incident's evidence.
    Returns "High", "Medium", or "Low" band.
    
    This is independent of AI assessment - purely based on evidence quality.
    Uses incident-wide evidence for the calculation.
    """
    result = calculate_evidence_score(db, inc_id, cfg)
    return result["rating"]


def calculate_hypothesis_per_asset_score(db, inc_id, asset, cfg):
    """
    Compute score for a specific asset's evidence.
    Used to score hypotheses that focus on particular assets.
    
    Returns dict with score, points, and rating.
    """
    evidence_rows = db.execute(
        "SELECT label, source FROM evidence WHERE inc=? AND asset=?",
        (inc_id, asset)
    ).fetchall()
    
    if not evidence_rows:
        return {"score": 0, "points": 0, "rating": "Low", "asset": asset}
    
    trusted_sources = cfg.get("trusted_sources", [])
    total_points = 0
    
    for label, source in evidence_rows:
        # Base points for evidence quality
        if label == "CONFIRMED":
            total_points += 2
        elif label == "SUSPECTED":
            total_points += 1
        
        # Bonus for trusted source
        if source in trusted_sources:
            total_points += 1
    
    # Convert to band
    if total_points >= 5:
        rating = "High"
    elif total_points >= 3:
        rating = "Medium"
    else:
        rating = "Low"
    
    return {
        "score": total_points,
        "points": total_points,
        "rating": rating,
        "asset": asset,
        "evidence_count": len(evidence_rows)
    }


def band_to_points(band):
    """Convert band to numeric level for comparison."""
    return {"High": 2, "Medium": 1, "Low": 0}.get(band, 0)


def points_to_band(points):
    """Convert numeric points to band. Points are 0-100 scale."""
    # Map 0-100 score to bands using threshold at 5+ points for High
    if points >= 5:
        return "High"
    elif points >= 2:
        return "Medium"
    else:
        return "Low"


def band_gap(ai_band, calc_band):
    """
    Compute gap between AI band and calculated band.
    Returns gap magnitude (0, 1, or 2).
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
    Uses simple point system: +2 for CONFIRMED, +1 for SUSPECTED.
    Bonus +1 if from trusted source.
    
    Returns dict with:
    - points: total points earned
    - rating: "High" (5+), "Medium" (2-4), or "Low" (<2)
    - breakdown: detailed scoring factors
    """
    
    # Get all evidence for this incident
    evidence_rows = db.execute(
        "SELECT id, label, source, asset FROM evidence WHERE inc=?",
        (inc_id,)
    ).fetchall()
    
    if not evidence_rows:
        return {
            "points": 0,
            "rating": "Low",
            "breakdown": {
                "confirmed_count": 0,
                "suspected_count": 0,
                "trusted_evidence_count": 0,
                "total_evidence": 0,
                "distinct_assets": 0
            }
        }
    
    trusted_sources = cfg.get("trusted_sources", [])
    total_points = 0
    confirmed_count = 0
    suspected_count = 0
    trusted_count = 0
    distinct_assets = set()
    
    for evidence_id, label, source, asset in evidence_rows:
        # Base points for evidence quality
        if label == "CONFIRMED":
            confirmed_count += 1
            total_points += 2
        elif label == "SUSPECTED":
            suspected_count += 1
            total_points += 1
        
        # Bonus for trusted source
        if source in trusted_sources:
            trusted_count += 1
            total_points += 1
        
        if asset:
            distinct_assets.add(asset)
    
    total_evidence = confirmed_count + suspected_count
    
    # Determine rating band based on points
    # High: 5+ points (3+ CONFIRMED or equivalent)
    # Medium: 3-4 points  
    # Low: <3 points (mostly SUSPECTED or single item)
    if total_points >= 5:
        rating = "High"
    elif total_points >= 3:
        rating = "Medium"
    else:
        rating = "Low"
    
    return {
        "points": total_points,
        "rating": rating,
        "breakdown": {
            "confirmed_count": confirmed_count,
            "suspected_count": suspected_count,
            "trusted_evidence_count": trusted_count,
            "total_evidence": total_evidence,
            "distinct_assets": len(distinct_assets),
            "points_calculation": f"{confirmed_count}*2 + {suspected_count}*1 + {trusted_count}*1 = {total_points}"
        }
    }


def score_hypothesis_per_asset(db, inc_id, hypothesis_name, cfg):
    """
    Score a hypothesis by analyzing which assets it mentions
    and computing confidence based on evidence for those assets.
    
    Returns the highest-scoring asset's band for the hypothesis.
    """
    # Extract assets from hypothesis name (e.g., "failure of M-17" -> ["M-17"])
    # This is a simple heuristic - could be improved with NLP
    all_assets = db.execute(
        "SELECT DISTINCT asset FROM evidence WHERE inc=?",
        (inc_id,)
    ).fetchall()
    
    best_score = None
    best_band = "Low"
    
    for (asset,) in all_assets:
        if asset and asset.upper() in hypothesis_name.upper():
            score_result = calculate_hypothesis_per_asset_score(db, inc_id, asset, cfg)
            if best_score is None or score_result["points"] > best_score:
                best_score = score_result["points"]
                best_band = score_result["rating"]
    
    return best_band if best_score is not None else "Low"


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
    evidence_count = db.execute(
        "SELECT COUNT(*) as cnt FROM evidence WHERE inc=?",
        (inc_id,)
    ).fetchone()[0]
    
    if band == "High" and evidence_count < 2:
        return False, f"'High' confidence needs 2+ evidence items; found {evidence_count}"
    elif band == "Medium" and evidence_count < 1:
        return False, f"'Medium' confidence needs 1+ evidence items; found {evidence_count}"
    
    return True, "ok"

