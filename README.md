# Factory Resilience AI

Incident investigation and recovery platform. The AI only proposes hypotheses. A Python checker validates every AI answer, and people approve every action.

## Run it (Windows)

1. Install packages: `pip install -r incident_platform/requirements.txt streamlit pandas`
2. Optional: copy `incident_platform/.env.example` to `.env` and `frontend/.streamlit/secrets.toml.example` to `secrets.toml`. Without them the app runs with the rule-based model and no token.
3. Double-click `start_all.bat`. The backend opens on port 5000 and the app on http://localhost:8501.
4. Click **Start the demo**, then use the four steps: Detect, Investigate, Approve, Report.

## Tests

`cd incident_platform` then `python -m pytest -q tests` (39 tests).

## Scenarios

golden (full lifecycle to CLOSED), cascade, failure, independent. Each one runs to the end in the tests.

## Scoring

Each hypothesis gets points from the evidence it cites: CONFIRMED +2, SUSPECTED +1, MISSING -1. High is 5 or more, Medium 2 to 4, otherwise Low. If the AI's band is two levels away from this band, the hypothesis is flagged for a human.

## Security

Set `BACKEND_TOKEN` (backend) and `backend_token` (frontend) to the same value to require a token on every API call. The backend listens on 127.0.0.1 only.
