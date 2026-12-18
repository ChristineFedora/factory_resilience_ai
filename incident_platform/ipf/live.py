import os
import json
import re
from pathlib import Path

try:
    from dotenv import load_dotenv
    DOTENV_AVAILABLE = True
except ImportError:
    DOTENV_AVAILABLE = False

# Load .env file if available
if DOTENV_AVAILABLE:
    env_path = Path(__file__).parent.parent / '.env'
    if env_path.exists():
        load_dotenv(env_path)

def live_model(ctx, provider=None, timeout=30):
    """Live model using an LLM API (OpenAI-compatible or provider-specific).
    
    Falls back to mock if API is unavailable or returns invalid response.
    
    Args:
        ctx: Investigation context dict
        provider: LLM provider ('openai', 'anthropic', 'google', 'groq', 'local', 'lmstudio')
                 If None, uses LLM_PROVIDER env var or falls back to mock
        timeout: Request timeout in seconds (default: 30)
    """
    from . import mock, check
    
    # Determine which provider to use
    if provider is None:
        provider = os.getenv('LLM_PROVIDER', '').lower()
    
    # If no provider configured, use mock
    if not provider:
        return mock.mock(ctx)
    
    try:
        import requests
    except ImportError:
        return mock.mock(ctx)
    
    # Build a concise prompt for the LLM
    evidence_text = "\n".join([
        f"- {e['label']}: {e['text']}"
        for e in ctx["ev"]
    ])
    
    prompt = f"""You are an incident investigation expert. Analyze this manufacturing incident and return a JSON response.

Incident ID: {ctx['inc']}
Shared dependencies (may be root cause): {', '.join(ctx['common'])}
Abnormal assets (detected failures): {', '.join(ctx['abn'])}

Evidence:
{evidence_text}

Impact:
- Forecast accepted: {ctx['accepted']}
- Gap to target: {ctx['gap']}

Return ONLY valid JSON with this exact structure:
{{
  "incident_id": "{ctx['inc']}",
  "accepted": {ctx['accepted']},
  "gap": {ctx['gap']},
  "hyps": [
    {{"name": "hypothesis description", "band": "High|Medium|Low", "cites": [{{"evidence_id": 1, "why": "explanation"}}]}}
  ],
  "gaps": ["missing information or inspections needed"],
  "recs": [{{"action": "recommended action", "condition": "approval requirement"}}]
}}"""

    try:
        # Route to appropriate provider
        if provider == 'openai':
            return _call_openai(ctx, prompt, timeout, check, mock)
        elif provider == 'anthropic':
            return _call_anthropic(ctx, prompt, timeout, check, mock)
        elif provider == 'google':
            return _call_google(ctx, prompt, timeout, check, mock)
        elif provider == 'groq':
            return _call_groq(ctx, prompt, timeout, check, mock)
        elif provider in ['local', 'lmstudio']:
            return _call_local(ctx, prompt, timeout, check, mock, provider)
        elif provider == 'azure':
            return _call_azure(ctx, prompt, timeout, check, mock)
        else:
            return mock.mock(ctx)
            
    except Exception as e:
        # Any error → fall back to mock
        return mock.mock(ctx)

def _call_openai(ctx, prompt, timeout, check, mock):
    """Call OpenAI API."""
    import requests
    
    api_key = os.getenv('OPENAI_API_KEY')
    model = os.getenv('OPENAI_MODEL', 'gpt-3.5-turbo')
    url = os.getenv('OPENAI_URL', 'https://api.openai.com/v1/chat/completions')
    
    if not api_key:
        return mock.mock(ctx)
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an expert incident investigator. Return ONLY valid JSON, no other text."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 1000
    }
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    response.raise_for_status()
    
    data = response.json()
    raw_resp = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    
    return _parse_response(raw_resp, ctx, check, mock)

def _call_anthropic(ctx, prompt, timeout, check, mock):
    """Call Anthropic Claude API."""
    import requests
    
    api_key = os.getenv('ANTHROPIC_API_KEY')
    model = os.getenv('ANTHROPIC_MODEL', 'claude-3-haiku-20240307')
    
    if not api_key:
        return mock.mock(ctx)
    
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "max_tokens": 1000,
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }
    
    response = requests.post(
        "https://api.anthropic.com/v1/messages",
        json=payload,
        headers=headers,
        timeout=timeout
    )
    response.raise_for_status()
    
    data = response.json()
    raw_resp = data.get("content", [{}])[0].get("text", "")
    
    return _parse_response(raw_resp, ctx, check, mock)

def _call_google(ctx, prompt, timeout, check, mock):
    """Call Google Gemini API."""
    import requests
    
    api_key = os.getenv('GOOGLE_API_KEY')
    model = os.getenv('GOOGLE_MODEL', 'gemini-1.5-flash')
    
    if not api_key:
        return mock.mock(ctx)
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    
    payload = {
        "contents": [{
            "parts": [{
                "text": f"You are an expert incident investigator. Return ONLY valid JSON, no other text.\n\n{prompt}"
            }]
        }],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 1000
        }
    }
    
    headers = {"Content-Type": "application/json"}
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    response.raise_for_status()
    
    data = response.json()
    raw_resp = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
    
    return _parse_response(raw_resp, ctx, check, mock)

def _call_groq(ctx, prompt, timeout, check, mock):
    """Call Groq API (OpenAI-compatible)."""
    import requests
    
    api_key = os.getenv('GROQ_API_KEY')
    model = os.getenv('GROQ_MODEL', 'mixtral-8x7b-32768')
    url = os.getenv('GROQ_URL', 'https://api.groq.com/openai/v1/chat/completions')
    
    if not api_key:
        return mock.mock(ctx)
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an expert incident investigator. Return ONLY valid JSON, no other text."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 1000
    }
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    response.raise_for_status()
    
    data = response.json()
    raw_resp = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    
    return _parse_response(raw_resp, ctx, check, mock)

def _call_local(ctx, prompt, timeout, check, mock, provider):
    """Call local LLM (Ollama or LM Studio)."""
    import requests
    
    if provider == 'lmstudio':
        url = os.getenv('LMSTUDIO_URL', 'http://localhost:1234/v1/chat/completions')
        model = os.getenv('LMSTUDIO_MODEL', 'local-model')
    else:  # ollama
        url = os.getenv('LOCAL_LLM_URL', 'http://localhost:11434/v1/chat/completions')
        model = os.getenv('LOCAL_LLM_MODEL', 'mistral')
    
    headers = {"Content-Type": "application/json"}
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an expert incident investigator. Return ONLY valid JSON, no other text."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "stream": False
    }
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    response.raise_for_status()
    
    data = response.json()
    raw_resp = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    
    return _parse_response(raw_resp, ctx, check, mock)

def _call_azure(ctx, prompt, timeout, check, mock):
    """Call Azure OpenAI API."""
    import requests
    
    api_key = os.getenv('AZURE_OPENAI_KEY')
    url = os.getenv('AZURE_OPENAI_URL')
    
    if not api_key or not url:
        return mock.mock(ctx)
    
    headers = {
        "api-key": api_key,
        "Content-Type": "application/json"
    }
    
    payload = {
        "messages": [
            {"role": "system", "content": "You are an expert incident investigator. Return ONLY valid JSON, no other text."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 1000
    }
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    response.raise_for_status()
    
    data = response.json()
    raw_resp = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    
    return _parse_response(raw_resp, ctx, check, mock)

def _parse_response(raw_resp, ctx, check, mock):
    """Parse JSON response with fallback to mock."""
    try:
        # Try direct parse first
        hyp_data = json.loads(raw_resp)
    except json.JSONDecodeError:
        # Try extracting JSON block if wrapped in text
        match = re.search(r'\{.*\}', raw_resp, re.DOTALL)
        if match:
            try:
                hyp_data = json.loads(match.group(0))
            except json.JSONDecodeError:
                return mock.mock(ctx)
        else:
            return mock.mock(ctx)
    
    # Validate response structure
    result, reason = check.check(hyp_data, ctx)
    if result:
        return dict(result)
    
    # Invalid response - fall back to mock
    return mock.mock(ctx)

