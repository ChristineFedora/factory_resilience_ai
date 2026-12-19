# Band Validation System Implementation

## Overview
Implemented a dual-confidence scoring system where:
1. **AI Band**: LLM-generated confidence (High/Medium/Low)
2. **Calc Band**: Python-computed confidence from evidence quality
3. **Flag**: Automated human review trigger when gap > 1 level

## Architecture

### Database Schema (db.py)
Updated `hyp` table with new columns:
```sql
CREATE TABLE hyp(
  id INTEGER PRIMARY KEY,
  inc TEXT,
  name TEXT,
  band TEXT,           -- AI-generated band
  calc TEXT,           -- Python-computed band (NEW)
  status TEXT,
  ver INT,
  flag INT DEFAULT 0   -- Flag for human review (NEW)
);
```

### Scoring Functions (score.py)

**calculate_hypothesis_confidence(db, inc_id, cfg)**
- Computes Python-derived confidence band for an incident
- Returns: "High", "Medium", or "Low"
- Based on evidence quality factors (not AI opinion)

**band_to_points(band) / points_to_band(points)**
- Conversion helpers: High=2, Medium=1, Low=0

**band_gap(ai_band, calc_band)**
- Measures difference between bands: 0, 1, or 2+

**should_flag_hypothesis(ai_band, calc_band)**
- Returns True if gap > 1 (needs human review)
- Example: AI=High, Calc=Low → Flag=True

### Engine Integration (engine.py)

In `investigate()` method after AI check passes:
```python
# Compute Python-derived band
calc_band = score.calculate_hypothesis_confidence(self.db, inc, self.cfg)

# For each AI hypothesis
for h in resp.hyps:
    flag = 1 if score.should_flag_hypothesis(h.band, calc_band) else 0
    # Store both bands and flag
    self.db.execute(
        "INSERT INTO hyp(...band, calc, flag) VALUES (...?, ?, ?)",
        (h.band, calc_band, flag)
    )
    # Log if flagged
    if flag:
        audit.log(self.db, inc, t, "system", "band_flag", 
                 {"hypothesis": h.name, "ai_band": h.band, "calc_band": calc_band})
```

### API Response (api_server.py)

Hypotheses in `/api/incident` now include:
```json
{
  "id": 21,
  "title": "shared dependency C-1 failing",
  "band": "High",           // AI band
  "calc": "High",           // Python band
  "flag": false,            // Flagged for review?
  "description": "Hypothesis 1 (AI: High, Calc: High)"
}
```

Flagged hypothesis example:
```json
{
  "id": 22,
  "title": "independent failure of L-07",
  "band": "Low",            // AI says Low
  "calc": "High",           // Python says High - DISCREPANCY
  "flag": true,             // FLAG FOR HUMAN REVIEW
  "description": "Hypothesis 2 (AI: Low, Calc: High) [FLAGGED]"
}
```

### Audit Trail

Flagged hypotheses logged as `band_flag` events:
```json
{
  "type": "band_flag",
  "actor": "system",
  "details": {
    "hypothesis": "independent failure of M-18",
    "ai_band": "Low",
    "calc_band": "High"
  }
}
```

## Test Coverage (tests/test_score.py)

**test_band_gap()**
- Verifies gap calculation (0, 1, or 2 levels)

**test_should_flag_hypothesis()**
- Validates flagging logic
- Same band → no flag
- 1 level diff → no flag
- 2 levels diff (High vs Low) → FLAG

**test_high_vs_low_flag()**
- Critical case: AI=High, Evidence=Low
- With SUSPECTED-only evidence, calc=Low
- Gap=2 → flag=True (requires human review)

**test_mixed_evidence()**
- Mixed CONFIRMED/SUSPECTED → Medium calc band
- Demonstrates normal operation

All tests pass: `python tests/test_score.py`

## Example Results (Golden Scenario)

**Flagged Hypotheses:**
```
1. independent failure of M-18
   AI: Low, Calc: High, Gap: 2 → FLAGGED

2. independent failure of M-17
   AI: Low, Calc: High, Gap: 2 → FLAGGED

3. independent failure of L-07
   AI: Low, Calc: High, Gap: 2 → FLAGGED
```

**Accepted Hypothesis:**
```
4. shared dependency C-1 failing
   AI: High, Calc: High, Gap: 0 → OK
```

The 3 flagged hypotheses represent cases where the AI is too pessimistic compared to the evidence quality, triggering human review.

## Known Limitation

The current evidence model tracks only evidence quality (CONFIRMED/SUSPECTED), not evidence polarity (FOR or AGAINST hypotheses). This means:
- Scoring is incident-wide, not hypothesis-specific
- Cannot apply "−2 for evidence against" rule yet
- Future enhancement: Add "side" column to evidence table to track polarity

## Files Changed

1. `ipf/db.py` - Added calc, flag columns to hyp table
2. `ipf/score.py` - Added band comparison functions
3. `ipf/engine.py` - Integrated calc/flag computation and audit logging
4. `api_server.py` - Return calc, flag in hypothesis response
5. `tests/test_score.py` - Comprehensive test suite (NEW)
