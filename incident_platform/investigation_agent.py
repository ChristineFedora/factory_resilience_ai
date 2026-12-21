"""
Investigation Agent with Output Checker and Fallback System

Analyzes incidents and evidence to generate hypotheses and recommendations.
Includes robust error handling and mock data fallbacks when AI is unavailable.
"""

import json
import logging
from typing import Dict, List, Any, Optional, Tuple, Callable
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


class AIModelWrapper:
    """Wraps a function-based AI model to provide an object interface with analyze() method."""
    
    def __init__(self, ai_func: Callable):
        """
        Initialize wrapper with an AI function.
        
        Args:
            ai_func: A function that takes a context dict and returns a response
        """
        self.ai_func = ai_func
    
    def analyze(self, context_or_prompt):
        """
        Analyze using the wrapped AI function.
        
        Args:
            context_or_prompt: Either a dict context (for live_model) or string prompt
            
        Returns:
            Response from the AI function
        """
        if self.ai_func is None:
            raise ValueError("AI function is None")
        
        # If it's a string, build a context dict for live_model
        if isinstance(context_or_prompt, str):
            # For now, just pass the string and let live_model handle it
            # In production, you'd convert the prompt to a proper context dict
            context = {"prompt": context_or_prompt}
            return self.ai_func(context)
        else:
            # Assume it's already a dict context
            return self.ai_func(context_or_prompt)


@dataclass
class InvestigationResult:
    """Structured investigation result"""
    success: bool
    source: str  # 'live_ai', 'mock', 'rule_based'
    hypotheses: List[Dict[str, Any]]
    recommendations: List[str]
    ai_status: str
    decision_posture: str
    confidence: float
    errors: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class OutputChecker:
    """Validates AI output and ensures quality"""

    def __init__(self):
        self.min_hypotheses = 1
        self.max_hypotheses = 10
        self.min_recommendations = 1
        self.max_recommendations = 5
        self.required_bands = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]

    def validate_hypotheses(self, hypotheses: List[Dict]) -> Tuple[bool, List[str]]:
        """Validate hypothesis structure and content"""
        errors = []

        if not hypotheses:
            errors.append("No hypotheses provided")
            return False, errors

        if len(hypotheses) < self.min_hypotheses:
            errors.append(f"Too few hypotheses: {len(hypotheses)} (min: {self.min_hypotheses})")

        if len(hypotheses) > self.max_hypotheses:
            errors.append(f"Too many hypotheses: {len(hypotheses)} (max: {self.max_hypotheses})")

        for i, h in enumerate(hypotheses):
            # Check required fields
            if not isinstance(h, dict):
                errors.append(f"Hypothesis {i}: Not a dictionary")
                continue

            if "title" not in h or not h["title"]:
                errors.append(f"Hypothesis {i}: Missing or empty title")

            if "band" not in h or h["band"] not in self.required_bands:
                errors.append(f"Hypothesis {i}: Invalid or missing band")

            if "description" not in h or not h["description"]:
                errors.append(f"Hypothesis {i}: Missing or empty description")

            # Validate title length
            if isinstance(h.get("title"), str) and len(h["title"]) > 200:
                errors.append(f"Hypothesis {i}: Title too long (>200 chars)")

        return len(errors) == 0, errors

    def validate_recommendations(self, recommendations: List[str]) -> Tuple[bool, List[str]]:
        """Validate recommendations"""
        errors = []

        if not recommendations:
            errors.append("No recommendations provided")
            return False, errors

        if len(recommendations) < self.min_recommendations:
            errors.append(f"Too few recommendations: {len(recommendations)} (min: {self.min_recommendations})")

        if len(recommendations) > self.max_recommendations:
            errors.append(f"Too many recommendations: {len(recommendations)} (max: {self.max_recommendations})")

        for i, rec in enumerate(recommendations):
            if not isinstance(rec, str) or not rec.strip():
                errors.append(f"Recommendation {i}: Invalid or empty")

            if len(rec) > 500:
                errors.append(f"Recommendation {i}: Too long (>500 chars)")

        return len(errors) == 0, errors

    def validate_response(self, response: Dict) -> Tuple[bool, List[str]]:
        """Validate complete AI response"""
        errors = []

        # Check response structure
        if not isinstance(response, dict):
            errors.append("Response is not a dictionary")
            return False, errors

        # Validate hypotheses
        hyp_valid, hyp_errors = self.validate_hypotheses(response.get("hypotheses", []))
        errors.extend(hyp_errors)

        # Validate recommendations
        rec_valid, rec_errors = self.validate_recommendations(response.get("recommendations", []))
        errors.extend(rec_errors)

        # Validate decision posture
        if "decision_posture" not in response or not response["decision_posture"]:
            errors.append("Missing or empty decision_posture")

        return len(errors) == 0, errors


class MockInvestigationData:
    """Provides mock investigation data for fallback"""

    @staticmethod
    def get_mock_investigation(evidence_count: int = 0) -> InvestigationResult:
        """Generate mock investigation based on evidence count"""

        # Scale hypotheses based on evidence
        if evidence_count >= 5:
            hypotheses = [
                {
                    "title": "Database connection pool exhausted",
                    "band": "CRITICAL",
                    "description": "Multiple failed database connections detected. Connection pool may be depleted.",
                    "cites": []
                },
                {
                    "title": "Memory leak in service process",
                    "band": "HIGH",
                    "description": "Gradual memory increase observed. Possible memory leak in application.",
                    "cites": []
                },
                {
                    "title": "Network connectivity issue",
                    "band": "MEDIUM",
                    "description": "Intermittent network timeouts. May indicate network degradation.",
                    "cites": []
                }
            ]
            recommendations = [
                "Restart affected database connection pools",
                "Analyze service memory consumption for leaks",
                "Check network connectivity and routing",
                "Scale up resources if under heavy load"
            ]
            posture = "Recommend immediate investigation of database and memory metrics"
        elif evidence_count >= 2:
            hypotheses = [
                {
                    "title": "Service degradation under load",
                    "band": "HIGH",
                    "description": "Performance metrics indicate service is struggling under current load.",
                    "cites": []
                },
                {
                    "title": "Resource exhaustion",
                    "band": "MEDIUM",
                    "description": "CPU or memory usage may be reaching limits.",
                    "cites": []
                }
            ]
            recommendations = [
                "Monitor resource usage (CPU, memory, disk)",
                "Consider scaling up capacity",
                "Optimize query performance"
            ]
            posture = "Recommend resource monitoring and optimization"
        else:
            hypotheses = [
                {
                    "title": "System under investigation",
                    "band": "LOW",
                    "description": "Incident detected and under investigation.",
                    "cites": []
                }
            ]
            recommendations = [
                "Gather additional evidence",
                "Monitor system metrics"
            ]
            posture = "Awaiting additional evidence for analysis"

        return InvestigationResult(
            success=True,
            source="mock",
            hypotheses=hypotheses,
            recommendations=recommendations,
            ai_status="PENDING",
            decision_posture=posture,
            confidence=0.5,
            errors=[]
        )

    @staticmethod
    def get_rule_based_investigation(evidence: List[Dict]) -> InvestigationResult:
        """Generate rule-based investigation (no AI required)"""

        hypotheses = []
        recommendations = set()

        # Rule 1: Check for database evidence
        db_evidence = [e for e in evidence if "database" in str(e).lower()]
        if db_evidence:
            hypotheses.append({
                "title": "Database performance issue",
                "band": "HIGH",
                "description": f"Database-related evidence detected ({len(db_evidence)} records)",
                "cites": [e.get("id") for e in db_evidence[:2]]
            })
            recommendations.add("Check database query performance")
            recommendations.add("Review database connection pool status")

        # Rule 2: Check for service evidence
        service_evidence = [e for e in evidence if "service" in str(e).lower()]
        if service_evidence:
            hypotheses.append({
                "title": "Service availability issue",
                "band": "HIGH",
                "description": f"Service-related evidence detected ({len(service_evidence)} records)",
                "cites": [e.get("id") for e in service_evidence[:2]]
            })
            recommendations.add("Restart affected services")
            recommendations.add("Check service dependencies")

        # Rule 3: Check for network evidence
        network_evidence = [e for e in evidence if "network" in str(e).lower() or "timeout" in str(e).lower()]
        if network_evidence:
            hypotheses.append({
                "title": "Network connectivity issue",
                "band": "MEDIUM",
                "description": f"Network-related evidence detected ({len(network_evidence)} records)",
                "cites": [e.get("id") for e in network_evidence[:2]]
            })
            recommendations.add("Verify network connectivity")
            recommendations.add("Check firewall rules")

        # Rule 4: Check for resource evidence
        resource_evidence = [e for e in evidence if any(x in str(e).lower() for x in ["cpu", "memory", "disk"])]
        if resource_evidence:
            hypotheses.append({
                "title": "Resource exhaustion",
                "band": "MEDIUM",
                "description": f"Resource-related evidence detected ({len(resource_evidence)} records)",
                "cites": [e.get("id") for e in resource_evidence[:2]]
            })
            recommendations.add("Monitor resource utilization")
            recommendations.add("Consider scaling resources")

        # Ensure at least one hypothesis
        if not hypotheses:
            hypotheses.append({
                "title": "Incident under investigation",
                "band": "LOW",
                "description": "Incident detected and evidence is being analyzed.",
                "cites": []
            })

        # Ensure at least one recommendation
        if not recommendations:
            recommendations.add("Continue monitoring system")

        return InvestigationResult(
            success=True,
            source="rule_based",
            hypotheses=hypotheses,
            recommendations=list(recommendations)[:5],
            ai_status="RULE_BASED",
            decision_posture="Analysis based on evidence patterns and rules (AI unavailable)",
            confidence=0.6,
            errors=[]
        )


class InvestigationAgent:
    """Main investigation agent with AI, fallback, and error handling"""

    def __init__(self, ai_model=None):
        self.ai_model = ai_model
        self.checker = OutputChecker()
        self.mock_data = MockInvestigationData()
        self.logger = logging.getLogger(__name__)

    def investigate(self, incident: Dict, evidence: List[Dict]) -> InvestigationResult:
        """
        Investigate incident using AI, with fallback to rules and mock data

        Returns:
            InvestigationResult with hypotheses and recommendations
        """

        # Try live AI first
        if self.ai_model:
            try:
                result = self._investigate_with_ai(incident, evidence)
                if result.success:
                    return result
                else:
                    self.logger.warning(f"AI investigation failed: {result.errors}")
            except Exception as e:
                self.logger.error(f"AI investigation error: {e}")

        # Fall back to rule-based
        try:
            return self._investigate_rule_based(evidence)
        except Exception as e:
            self.logger.error(f"Rule-based investigation failed: {e}")

        # Fall back to mock
        try:
            return self._investigate_mock(evidence)
        except Exception as e:
            self.logger.error(f"Mock investigation failed: {e}")
            # Return empty result
            return InvestigationResult(
                success=False,
                source="error",
                hypotheses=[],
                recommendations=[],
                ai_status="ERROR",
                decision_posture="Investigation system unavailable",
                confidence=0.0,
                errors=[str(e)]
            )

    def _investigate_with_ai(self, incident: Dict, evidence: List[Dict]) -> InvestigationResult:
        """Investigate using live AI model"""

        try:
            # Build context dict for AI model (as expected by live_model)
            # Map evidence to context format
            evidence_list = []
            for ev in evidence:
                evidence_list.append({
                    "id": ev.get("id", ""),
                    "label": ev.get("kind", "unknown"),
                    "text": ev.get("note", ""),
                    "asset": ev.get("asset", "unknown")
                })
            
            # Build the investigation context for live_model
            context = {
                "inc": incident.get("id", "UNKNOWN"),
                "abn": incident.get("abn", []),  # Abnormal assets
                "common": incident.get("common", []),  # Common dependencies
                "ev": evidence_list,  # Evidence
                "accepted": incident.get("accepted", 0),  # Forecast accepted
                "gap": incident.get("gap", 0)  # Gap to target
            }

            self.logger.info(f"Investigation context: inc={context['inc']}, abn={context['abn']}, common={context['common']}, ev_count={len(evidence_list)}")

            # Call AI model with context
            response = self.ai_model.analyze(context)

            self.logger.info(f"AI response: {json.dumps(response, indent=2)[:500]}")

            # Parse response
            if isinstance(response, str):
                response = json.loads(response)
            
            # Transform live_model response format to investigation format
            # live_model returns: hyps, gaps, recs
            # We need: hypotheses, recommendations, decision_posture
            if "hyps" in response and "hypotheses" not in response:
                hypotheses = []
                for hyp in response.get("hyps", []):
                    hypotheses.append({
                        "title": hyp.get("name", "Unknown"),
                        "band": hyp.get("band", "LOW").upper(),
                        "description": hyp.get("name", "Unknown"),
                        "cites": hyp.get("cites", [])
                    })
                response["hypotheses"] = hypotheses
                self.logger.info(f"Transformed {len(hypotheses)} hypotheses from hyps")
            
            if "recs" in response and "recommendations" not in response:
                recommendations = []
                for rec in response.get("recs", []):
                    if isinstance(rec, dict):
                        recommendations.append(rec.get("action", ""))
                    else:
                        recommendations.append(str(rec))
                response["recommendations"] = [r for r in recommendations if r]
                self.logger.info(f"Transformed {len(response['recommendations'])} recommendations from recs")
            
            if "gaps" in response and "decision_posture" not in response:
                gaps = response.get("gaps", [])
                response["decision_posture"] = f"Gaps to investigate: {'; '.join(gaps[:3])}" if gaps else "Analysis complete"

            # Validate response
            is_valid, errors = self.checker.validate_response(response)

            if not is_valid:
                self.logger.warning(f"Response validation failed: {errors}")
                return InvestigationResult(
                    success=False,
                    source="live_ai",
                    hypotheses=response.get("hypotheses", []),
                    recommendations=response.get("recommendations", []),
                    ai_status="INVALID_OUTPUT",
                    decision_posture=response.get("decision_posture", "Invalid output from AI"),
                    confidence=0.3,
                    errors=errors
                )

            return InvestigationResult(
                success=True,
                source="live_ai",
                hypotheses=response.get("hypotheses", []),
                recommendations=response.get("recommendations", []),
                ai_status="READY",
                decision_posture=response.get("decision_posture", ""),
                confidence=response.get("confidence", 0.8),
                errors=[]
            )

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse AI response: {e}")
            return InvestigationResult(
                success=False,
                source="live_ai",
                hypotheses=[],
                recommendations=[],
                ai_status="PARSE_ERROR",
                decision_posture="Failed to parse AI response",
                confidence=0.0,
                errors=[f"JSON parse error: {str(e)}"]
            )
        except Exception as e:
            self.logger.error(f"AI investigation error: {e}")
            return InvestigationResult(
                success=False,
                source="live_ai",
                hypotheses=[],
                recommendations=[],
                ai_status="ERROR",
                decision_posture="AI analysis failed",
                confidence=0.0,
                errors=[str(e)]
            )

    def _investigate_rule_based(self, evidence: List[Dict]) -> InvestigationResult:
        """Investigate using rule-based system (no AI)"""

        try:
            return self.mock_data.get_rule_based_investigation(evidence)
        except Exception as e:
            self.logger.error(f"Rule-based investigation error: {e}")
            raise

    def _investigate_mock(self, evidence: List[Dict]) -> InvestigationResult:
        """Fallback to mock investigation data"""

        try:
            return self.mock_data.get_mock_investigation(len(evidence))
        except Exception as e:
            self.logger.error(f"Mock investigation error: {e}")
            raise

    def _build_prompt(self, incident: Dict, evidence: List[Dict]) -> str:
        """Build prompt for AI analysis"""

        evidence_text = "\n".join([
            f"- {e.get('label', 'Unknown')}: {e.get('value', '')}"
            for e in evidence[:10]  # Limit to 10 pieces
        ])

        prompt = f"""
Analyze this incident and provide investigation results:

Incident ID: {incident.get('id', 'unknown')}
Status: {incident.get('status', 'unknown')}

Evidence ({len(evidence)} total):
{evidence_text}

Provide:
1. List of hypotheses (1-3) with band (CRITICAL/HIGH/MEDIUM/LOW)
2. 2-4 specific recommendations
3. Decision posture

Format as JSON with keys: hypotheses (list), recommendations (list), decision_posture (str)
"""
        return prompt

    def set_ai_model(self, model):
        """Update AI model at runtime"""
        self.ai_model = model


# Create global agent instance
_investigation_agent = None


def get_investigation_agent(ai_model=None):
    """Get or create investigation agent"""
    global _investigation_agent
    if _investigation_agent is None:
        _investigation_agent = InvestigationAgent(ai_model)
    return _investigation_agent


def investigate_incident(incident: Dict, evidence: List[Dict], ai_model=None) -> InvestigationResult:
    """
    Convenience function to investigate an incident

    Args:
        incident: Incident data
        evidence: List of evidence records
        ai_model: Optional AI model to use

    Returns:
        InvestigationResult with hypotheses and recommendations
    """
    agent = get_investigation_agent(ai_model)
    return agent.investigate(incident, evidence)
