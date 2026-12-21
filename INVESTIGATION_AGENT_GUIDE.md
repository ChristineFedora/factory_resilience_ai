# Investigation Agent & Output Checker Documentation

## Overview

The Investigation Agent is a robust incident analysis system that:
- Analyzes incidents and evidence to generate hypotheses
- Produces actionable recommendations
- **Gracefully degrades** when AI is unavailable
- Validates all outputs for quality
- Provides mock and rule-based fallbacks

### Three-Tier Approach

```
Tier 1: Live AI Model
   ↓ (if available and valid)
Tier 2: Rule-Based Analysis
   ↓ (if AI fails)
Tier 3: Mock/Fallback Data
   ↓ (if everything else fails)
Result: Always produces useful information
```

---

## Components

### 1. InvestigationAgent

Main orchestration class that manages the investigation workflow.

**Features:**
- Attempts AI analysis first
- Falls back to rule-based if AI fails
- Falls back to mock data if rules fail
- Logs all failures and fallbacks
- Returns structured `InvestigationResult`

**Usage:**
```python
from investigation_agent import InvestigationAgent

agent = InvestigationAgent(ai_model=live.live_model)
result = agent.investigate(incident, evidence)

print(result.hypotheses)  # List of hypotheses
print(result.recommendations)  # List of recommendations
print(result.source)  # 'live_ai', 'rule_based', or 'mock'
print(result.errors)  # Any validation errors
```

---

### 2. OutputChecker

Validates AI output to ensure quality and consistency.

**What it checks:**
- Hypothesis structure and content
- Recommendation validity
- Complete response format
- Field lengths and content
- Required bands (CRITICAL, HIGH, MEDIUM, LOW)

**Example validation:**
```python
from investigation_agent import OutputChecker

checker = OutputChecker()

# Validate hypotheses
valid, errors = checker.validate_hypotheses([
    {
        "title": "Database issue",
        "band": "HIGH",
        "description": "Database connection failed"
    }
])

if valid:
    print("Hypotheses are valid")
else:
    print(f"Errors: {errors}")
```

**Validation rules:**
- Min 1, Max 10 hypotheses
- Min 1, Max 5 recommendations
- Title max 200 characters
- Recommendation max 500 characters
- Band must be in [CRITICAL, HIGH, MEDIUM, LOW]
- All fields must be non-empty

---

### 3. MockInvestigationData

Provides fallback data when AI is unavailable.

**Two strategies:**

#### A. Scale-based mock data
```python
# Returns mock data scaled to evidence count
result = MockInvestigationData.get_mock_investigation(evidence_count=5)
```

**Scaling:**
- 0-1 evidence: Generic hypotheses
- 2-4 evidence: Resource-focused analysis
- 5+ evidence: Detailed multi-layered analysis

#### B. Rule-based analysis
```python
# Returns hypotheses based on evidence patterns
result = MockInvestigationData.get_rule_based_investigation(evidence)
```

**Rules:**
- Database evidence → Database hypotheses
- Service evidence → Service hypotheses
- Network evidence → Network hypotheses
- Resource evidence → Resource hypotheses

---

## Fallback Flow Diagram

```
User requests investigation
       │
       ▼
┌──────────────────────────┐
│ Try AI Analysis          │
└──────────┬───────────────┘
           │
      ┌────┴─────┐
      │           │
   Success     Failure
      │           │
      ▼           ▼
   Return    ┌──────────────────────┐
   AI        │ Try Rule-Based       │
   Result    │ Analysis             │
             └──────────┬───────────┘
                        │
                   ┌────┴─────┐
                   │           │
                Success     Failure
                   │           │
                   ▼           ▼
                Return    ┌──────────────────┐
                Rules     │ Try Mock Data    │
                Result    │ (Last Resort)    │
                          └──────────┬───────┘
                                     │
                                     ▼
                               Return Mock
                               or Error
```

---

## Integration with API Server

### Automatic Investigation

When `/api/incident` is called:

```python
# Backend automatically runs investigation
investigation_result = investigate_incident(
    incident=incident_data,
    evidence=evidence_list,
    ai_model=live.live_model
)

# Results included in API response
{
    "hypotheses": investigation_result.hypotheses,
    "recommendations": investigation_result.recommendations,
    "ai_status": investigation_result.ai_status,
    "decision_posture": investigation_result.decision_posture,
    ...
}
```

### Response Structure

```json
{
    "hypotheses": [
        {
            "title": "Database connection pool exhausted",
            "band": "CRITICAL",
            "description": "Multiple failed database connections detected...",
            "cites": []
        }
    ],
    "recommendations": [
        "Restart affected database connection pools",
        "Analyze service memory consumption for leaks"
    ],
    "ai_status": "READY",
    "decision_posture": "Recommend immediate investigation...",
    "investigation_source": "live_ai"
}
```

---

## AI Status Values

| Status | Meaning | Action |
|--------|---------|--------|
| READY | AI successfully analyzed | Use recommendations |
| PENDING | Still waiting for AI | Waiting state |
| RULE_BASED | Using rule-based fallback | AI unavailable, rules active |
| INVALID_OUTPUT | AI response failed validation | Check logs, use fallback |
| PARSE_ERROR | Couldn't parse AI JSON | Check format |
| ERROR | General AI error | Check logs, use fallback |

---

## Error Handling

### Try-Catch Hierarchy

```python
try:
    # Try live AI
    result = agent._investigate_with_ai(incident, evidence)
except json.JSONDecodeError:
    # Catch JSON parsing errors
    logger.error("Invalid JSON from AI")
except Exception as e:
    # Catch all other errors
    logger.error(f"AI error: {e}")
finally:
    # Fallback to rules
    result = agent._investigate_rule_based(evidence)
```

### Logged Information

All failures are logged with:
- Error type (JSON, timeout, etc.)
- Error message
- Fallback strategy used
- Investigation source
- Confidence score

**Example log:**
```
ERROR: AI investigation error: Connection timeout
WARNING: AI investigation failed: [errors]
INFO: Investigation source: rule_based, confidence: 0.6
```

---

## Testing

### Mock Investigation

Test without AI:
```python
from investigation_agent import MockInvestigationData

# Get mock data for 5 pieces of evidence
result = MockInvestigationData.get_mock_investigation(5)
print(result.hypotheses)
print(result.recommendations)
```

### Rule-Based Investigation

Test with evidence patterns:
```python
evidence = [
    {"label": "Database error", "value": "Connection timeout"},
    {"label": "Service down", "value": "Web server crashed"}
]

result = MockInvestigationData.get_rule_based_investigation(evidence)
# Returns database + service hypotheses
```

### Output Validation

Test validation:
```python
from investigation_agent import OutputChecker

checker = OutputChecker()
response = {
    "hypotheses": [
        {"title": "Issue", "band": "HIGH", "description": "Desc"}
    ],
    "recommendations": ["Restart service"],
    "decision_posture": "Immediate action needed"
}

valid, errors = checker.validate_response(response)
```

---

## Configuration

### Environment Variables

```bash
# AI Model settings (optional)
AI_MODEL_TYPE=openai  # or anthropic, local, etc.
AI_MODEL_KEY=sk-...
AI_TIMEOUT=30  # seconds

# If not set, app uses rule-based/mock
```

### Disabling AI

To run without AI (always fallback):
```python
# In api_server.py
agent = InvestigationAgent(ai_model=None)
# Now always uses rule-based/mock
```

---

## Performance

### Speed
- **AI Analysis:** 1-5 seconds (depending on model)
- **Rule-Based:** <100ms
- **Mock Data:** <10ms

### Quality
- **AI:** Confidence 0.8+ (high quality)
- **Rule-Based:** Confidence 0.6 (medium quality)
- **Mock:** Confidence 0.5 (basic quality)

---

## Example Scenarios

### Scenario 1: AI Working

```
User runs simulation with 5 evidence records

1. Agent tries AI
   → AI responds with valid JSON
   → OutputChecker validates: OK
   → Returns AI hypotheses/recommendations
   → ai_status: "READY"
   → Source: "live_ai"
   → Confidence: 0.85
```

### Scenario 2: AI Timeout

```
User runs simulation

1. Agent tries AI
   → Timeout after 30 seconds
   → Catches Exception
   → Falls back to rules

2. Agent runs rule-based
   → Analyzes evidence patterns
   → Finds "database" and "service" evidence
   → Returns rule-based hypotheses
   → ai_status: "RULE_BASED"
   → Source: "rule_based"
   → Confidence: 0.6
```

### Scenario 3: AI Invalid Output

```
User runs simulation

1. Agent tries AI
   → AI responds with malformed JSON
   → JSONDecodeError caught
   → Falls back to rules

2. Agent runs rule-based
   → Successfully analyzes evidence
   → Returns hypotheses
   → ai_status: "PARSE_ERROR"
   → Source: "rule_based"
   → Confidence: 0.6
   → Errors: ["JSON parse error: ..."]
```

### Scenario 4: Everything Fails

```
User runs simulation

1. AI fails (timeout/error)
2. Rules fail (exception)
3. Mock fails (exception)
   → Returns empty result
   → ai_status: "ERROR"
   → Source: "error"
   → Confidence: 0.0
   → Errors: ["Error message"]
   → App still works, shows empty state
```

---

## Monitoring & Debugging

### Check Investigation Source

Frontend shows investigation source:
```
Step 1 (Detect):
  - View hypotheses source
  - Check confidence score

Step 3 (Approve):
  - See AI status badge
  - View recommendations source
```

### View Backend Logs

```bash
# Start backend with verbose logging
python incident_platform/api_server.py

# Look for lines like:
# INFO: Investigation source: live_ai, confidence: 0.85
# WARNING: Investigation errors: [list of errors]
# ERROR: AI investigation error: Connection timeout
```

### Test Investigation Endpoint

```bash
# After running simulation with events
curl http://localhost:5000/api/incident | grep -A 10 hypotheses
curl http://localhost:5000/api/incident | grep ai_status
```

---

## Best Practices

### For Users

1. **Monitor AI Status**
   - Check "ai_status" in Step 1 and 3
   - If "READY" → AI working
   - If "RULE_BASED" → Using fallback (still helpful)

2. **Review Quality Indicators**
   - Confidence score shows analysis quality
   - 0.8+ = high confidence (AI)
   - 0.6-0.8 = medium confidence (rules)
   - <0.6 = low confidence (mock)

3. **Watch for Errors**
   - If recommendations seem wrong
   - Check if AI was available
   - Look at investigation source

### For Developers

1. **Custom Rules**
   - Add patterns to `get_rule_based_investigation()`
   - Base rules on evidence keywords
   - Test thoroughly

2. **Mock Data**
   - Update mock data when scenarios change
   - Keep fallback data realistic
   - Test all evidence counts

3. **Validation**
   - Add custom validation to `OutputChecker`
   - Validate hypothesis bands
   - Check recommendation format

4. **Error Logging**
   - Log all failures
   - Include context (incident ID, evidence count)
   - Track fallback usage

---

## Future Enhancements

- [ ] Cache AI responses for identical incident patterns
- [ ] Learn from user corrections to improve rules
- [ ] Support multiple AI models simultaneously
- [ ] Add confidence weighting based on evidence quality
- [ ] Real-time streaming of AI analysis
- [ ] Hypothesis ranking and explanation

---

## Summary

The Investigation Agent provides:

✅ **Robust Analysis**
- AI when available
- Rules when AI fails
- Mock when rules fail

✅ **Quality Assurance**
- Output validation
- Error tracking
- Confidence scoring

✅ **Graceful Degradation**
- Never crashes
- Always provides useful info
- Clear status indicators

✅ **Production Ready**
- Comprehensive error handling
- Detailed logging
- Multiple fallback strategies
- Zero data loss

The system ensures the application is **always useful**, even when AI is unavailable!
