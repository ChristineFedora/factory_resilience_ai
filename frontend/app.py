import json
import os
import time
from html import escape
from urllib.parse import quote
from urllib.request import Request, urlopen

import pandas as pd
import streamlit as st

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'incident_platform', '.env'))
except ImportError:
    pass

st.set_page_config(page_title="Incident Console", page_icon="◉", layout="wide")

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');
html,body,.stApp,h1,h2,h3,h4,button,input{font-family:'IBM Plex Sans',sans-serif}
.block-container{max-width:1240px;padding-top:4rem}
h3{letter-spacing:-.02em}
.head{background:#fff;border:1px solid #e3e8ef;border-top:5px solid #1746a2;border-radius:16px;padding:1.6rem 2rem;box-shadow:0 8px 24px rgba(16,35,63,.06)}
.eye{color:#5b6b82;font-size:.85rem}
.head .id{font:500 2rem 'IBM Plex Mono',monospace;color:#10233f}
.sum{font-size:1.1rem;margin:.3rem 0 0;color:#2b3c57}
.facts{display:flex;flex-wrap:wrap;gap:3rem;margin-top:1.2rem;border-top:1px solid #e3e8ef;padding-top:1rem}
.facts small{display:block;color:#5b6b82}.facts b{font-size:1.1rem}
.guard{border-left:4px solid #d99a11;background:#fff7e0;color:#5a4106;padding:.8rem 1rem;margin:1rem 0;border-radius:8px}
.chip{display:inline-block;padding:.15rem .7rem;border-radius:99px;font-size:.8rem;font-weight:600}
.green{background:#dcf2e5;color:#155c36}.amber{background:#ffefc2;color:#6b4a00}
.red{background:#fde0dc;color:#8c2416}.grey{background:#e9edf3;color:#44536b}
[data-testid="stMetric"]{background:#fff;border:1px solid #e3e8ef;border-radius:14px;padding:1.2rem}
[data-testid="stMetricValue"]{color:#1746a2;font-weight:700}
</style>""", unsafe_allow_html=True)

URL = os.getenv("BACKEND_URL", "").rstrip("/")
if not URL:
    try:
        URL = st.secrets.get("backend_url", "http://localhost:5000").rstrip("/")
    except Exception:
        URL = "http://localhost:5000"

TOKEN = os.getenv("BACKEND_TOKEN", "")
if not TOKEN:
    try:
        TOKEN = st.secrets.get("backend_token", "")
    except Exception:
        TOKEN = ""


def call(path, method="GET", body=None):
    """Talk to the backend. Returns (data, error)."""
    if not URL:
        return None, "BACKEND_URL is not set. Set environment variable: $env:BACKEND_URL='http://localhost:5000'"
    head = {"Accept": "application/json", "Content-Type": "application/json"}
    if TOKEN:
        head["Authorization"] = f"Bearer {TOKEN}"
    data = None if body is None else json.dumps(body).encode()
    try:
        req = Request(f"{URL}/{path}", data=data, headers=head, method=method)
        with urlopen(req, timeout=12) as res:
            return json.loads(res.read().decode() or "{}"), None
    except (OSError, ValueError) as e:
        error_str = str(e)
        # Provide more helpful error messages
        if "Cannot assign requested address" in error_str or "99" in error_str:
            return None, f"Backend unreachable at {URL}. Is it running? Try: python api_server.py"
        elif "Connection refused" in error_str:
            return None, f"Backend refused connection at {URL}:5000. Start it with: python api_server.py"
        elif "No address" in error_str or "Name or service not known" in error_str:
            return None, f"Cannot resolve {URL}. Check BACKEND_URL setting."
        else:
            return None, f"Backend error: {error_str}"


def get(obj, key, alt=""):
    """Safe lookup: a missing or null field gives the fallback."""
    res = obj.get(key) if isinstance(obj, dict) else None
    return alt if res is None else res


def post(path, body=None):
    """Send an action and remember the result for the next screen."""
    _, err = call(path, "POST", body)
    st.session_state.note = err
    return err is None


def chip(text):
    t = str(text or "Unknown")
    tones = {"green": ["FIRST OCCURRENCE", "ON_TRACK", "MET", "APPROVED", "RESOLVED", "CLOSED"],
             "red": ["MISSED", "PARTIAL", "REJECTED", "RECURRING"],
             "amber": ["PENDING", "PROPOSED", "OPEN", "RETURNED"]}
    tone = next((c for c, words in tones.items() if t.upper() in words), "grey")
    return f"<span class='chip {tone}'>{escape(t)}</span>"


def html(text):
    st.markdown(text, unsafe_allow_html=True)


def table(rows, empty):
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.info(empty)


def metrics(items):
    if not items:
        return
    for i, m in enumerate(items):
        if i % 4 == 0:
            cols = st.columns(4)
        with cols[i % 4]:
            st.metric(str(get(m, "label")), str(get(m, "value")))
            st.caption(str(get(m, "note")))


@st.dialog("Confirm action")
def confirm(text, path):
    st.write(text)
    if st.button("Confirm", type="primary", width="stretch"):
        post(path)
        # Clear session state if resetting simulation
        if "simulation/reset" in path:
            st.session_state.position_selected = False
            st.session_state.position = None
            if "completed_roles" in st.session_state:
                del st.session_state.completed_roles
            # Force complete state refresh
            st.session_state.reset_timestamp = time.time()
            # Clear all cached data to force fresh fetch
            st.cache_data.clear()
        st.rerun()


data, error = call("api/incident")
if data is None:
    st.title("Incident Console")
    st.error(f"Could not load the incident.\n\n{error}")
    
    # Show help for common issues
    with st.expander("Show troubleshooting steps"):
        st.markdown("""
### Common Fixes:

**1. Backend not running?**
```
cd incident_platform
python api_server.py
```

**2. BACKEND_URL not set?**
```powershell
$env:BACKEND_URL="http://localhost:5000"
cd frontend
python -m streamlit run app.py
```

**3. Use the startup script (easiest):**
```
double-click start_all.bat
```

**4. Port 5000 in use?**
```powershell
netstat -ano | findstr :5000
taskkill /PID <pid> /F
```

For more help, see: `TROUBLESHOOTING_GUIDE.md`
        """)
    
    if st.button("Retry connection"):
        st.rerun()
    st.stop()

inc = get(data, "incident", None)
me = get(data, "current_user", {})
name = get(me, "name")
approvals = get(data, "approvals", [])

if st.session_state.get("note"):
    st.error(f"The last action failed: {st.session_state.pop('note')}")


@st.dialog("Approve Position Change")
def approve_position_change(user_data):
    st.write(f"Switch to position: **{get(user_data, 'role')}**?")
    st.write(f"User: {get(user_data, 'name')}")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Approve", type="primary", width="stretch", key="approve_pos"):
            if post("api/session/acting-user", {"name": get(user_data, "name")}):
                st.session_state.position_selected = True
                st.rerun()
    with col2:
        if st.button("Decline", type="secondary", width="stretch", key="decline_pos"):
            st.session_state.position_selected = False
            st.rerun()


def switch_position():
    acting_users = get(data, "acting_users", [])
    selected_role = st.session_state.get("position")
    
    for user in acting_users:
        if get(user, "role") == selected_role:
            approve_position_change(user)
            break


def get_completed_roles(approvals):
    """Get roles that have completed all their required approvals."""
    # Group approvals by required role
    roles_by_action = {}
    for approval in approvals:
        required_role = get(approval, "required_role", "").strip()
        if required_role and required_role != "none":
            # Handle comma-separated roles
            for role in required_role.split(","):
                role = role.strip()
                if role not in roles_by_action:
                    roles_by_action[role] = []
                roles_by_action[role].append(approval)
    
    # Find roles where ALL their actions are APPROVED or REJECTED
    completed_roles = []
    for role, actions in roles_by_action.items():
        all_complete = all(
            get(a, "status") in ["APPROVED", "REJECTED", "CLOSED"]
            for a in actions
        )
        if all_complete and actions:  # Only mark as complete if there were actions
            completed_roles.append(role)
    
    return completed_roles


with st.sidebar:
    st.header("Incident Console")
    acting_users = get(data, "acting_users", [])
    approvals = get(data, "approvals", [])
    completed_roles = get_completed_roles(approvals)
    
    if acting_users:
        positions = [get(u, "role") for u in acting_users]
        current_role = get(me, "role", "")
        
        # Create position labels showing which are completed
        position_labels = []
        disabled_positions = []
        for pos in positions:
            if pos in completed_roles:
                position_labels.append(f"{pos} [Complete]")
                disabled_positions.append(pos)
            else:
                position_labels.append(pos)
        
        # Show info about completed roles
        if completed_roles:
            st.info(f"[OK] Completed: {', '.join(completed_roles)}")
        
        # Disable selectbox if current position is completed
        # (Note: Streamlit doesn't support per-option disabling in selectbox)
        st.selectbox("Acting as", positions, key="position", on_change=switch_position,
                     index=positions.index(current_role) if current_role in positions else None,
                     help="[NOTE] Switch roles only if approvals are needed. Some roles may be completed.")
        
        # Show which roles are complete
        if completed_roles:
            st.caption(f"[OK] {', '.join(completed_roles)} - All approvals complete")
    
    who = get(me, "role", "")
    st.caption(f"{name or 'No user'}" + (f", {who}" if who and who != name else ""))
    st.divider()

    st.subheader("Simulation")
    scens = get(data, "scenarios", [])
    is_position_selected = st.session_state.get("position_selected", False)
    
    if scens:
        pick = st.selectbox("Scenario", scens,
                            format_func=lambda s: get(s, "label", get(s, "name")),
                            disabled=is_position_selected)
        if st.button("Load scenario", width="stretch", disabled=is_position_selected):
            post("api/scenario/select", {"scenario_id": get(pick, "id")})
            st.rerun()
    if st.button("Next event", type="primary", width="stretch", disabled=is_position_selected):
        post("api/simulation/next")
        st.rerun()
    end = get(get(data, "simulation", {}), "target_time", None)
    if end is not None and int(end) > 0:
        t = st.slider("Run to time", 0, int(end), int(end), disabled=is_position_selected)
        if st.button("Run to selected time", width="stretch", disabled=is_position_selected):
            post("api/simulation/run-to", {"time": t})
            st.rerun()
    if st.button("Run all", width="stretch", disabled=is_position_selected):
        post("api/simulation/run-all")
        st.rerun()
    if st.button("Reset simulation", width="stretch", disabled=is_position_selected):
        confirm("Reset the simulation? Current progress will be lost.",
                "api/simulation/reset")

if not inc:
    st.markdown("## No incident yet")
    st.write("The platform is waiting for the first abnormal reading. "
             "Start the demo to replay the first events of the selected scenario.")
    if scens and st.button("Start the demo", type="primary"):
        post("api/scenario/select", {"scenario_id": get(pick, "id")})
        post("api/simulation/next")
        post("api/simulation/next")
        st.rerun()
    st.caption("Or use Load scenario and Next event in the sidebar.")
    st.stop()


def show(k):
    return escape(str(get(inc, k, "-")))


raised = get(inc, "escalated", "-")
if isinstance(raised, bool):
    raised = "Yes" if raised else "No"
waiting = [a for a in approvals if get(a, "can_act")]
summary = get(get(data, "scenario", {}), "hypothesis", "Incident under review")

html(f"""<div class='head'><div class='eye'>Incident</div>
<div class='id'>{show('id')}</div><p class='sum'>{escape(str(summary))}</p>
<div class='facts'>
<div><small>Status</small>{chip(get(inc, 'status'))}</div>
<div><small>Delivery</small>{chip(get(inc, 'delivery_status'))}</div>
<div><small>Escalated</small><b>{escape(str(raised))}</b></div>
<div><small>Reopened</small><b>{show('reopened_count')}</b></div>
<div><small>Simulated time</small><b>{show('simulated_time')}</b></div>
<div><small>Awaiting you</small><b>{len(waiting)}</b></div>
</div></div>""")
if get(inc, "guardrail_message"):
    html(f"<div class='guard'><b>Guardrail:</b> {show('guardrail_message')}</div>")

STEPS = ["1. Detect", "2. Investigate", "3. Approve", "4. Report"]
HELP = ["See what happened and how serious it is.",
        "Check the evidence behind the likely causes.",
        "Decide on the proposed actions.",
        "Review the record and share it."]


def go(n):
    st.session_state.step = STEPS[n]


st.write("")
step = st.segmented_control("Step", STEPS, key="step", default=STEPS[0],
                            label_visibility="collapsed", width="stretch")
now = STEPS.index(step) if step else 0
st.progress((now + 1) / 4, text=HELP[now])
if waiting and now != 2:
    st.button(f"Review {len(waiting)} pending decision(s)", type="primary",
              on_click=go, args=(2,))

if now == 0:
    st.write(get(data, "overview_description"))
    metrics(get(data, "overview_metrics", []))
    st.markdown("### Likely causes")
    hyps = get(data, "hypotheses", [])
    for h in hyps:
        with st.container(border=True):
            html(f"<b>{escape(str(get(h, 'title')))}</b> {chip(get(h, 'band'))}")
            st.write(get(h, "description"))
    if not hyps:
        st.info("No hypotheses yet.")

elif now == 1:
    rec, imp = get(data, "recurrence", {}), get(data, "impact", {})
    st.markdown("### New or recurring?")
    if rec:
        with st.container(border=True):
            html(chip(get(rec, "verdict")))
            for ln in get(rec, "lines", []):
                st.write(f"- {ln}")
        if get(rec, "past", []):
            st.caption("Earlier incidents on record")
            st.dataframe(pd.DataFrame(rec["past"]).rename(columns={"asset": "Asset", "cause": "Cause", "fix": "Fix", "days_ago": "Days ago"}),
                         hide_index=True, width="stretch")
        if get(rec, "readings", []):
            st.caption("Readings over their limit in this incident")
            st.dataframe(pd.DataFrame(rec["readings"]), hide_index=True, width="stretch")
    else:
        st.info("Not enough readings yet to compare with past incidents.")
    if imp:
        st.markdown("### What is affected")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Order", f"{get(imp, 'order')}", f"{get(imp, 'qty')} units")
        c2.metric("Units short", get(imp, "short"))
        c3.metric("Units on hold", get(imp, "held"))
        c4.metric("Due at hour", get(imp, "due"))
        st.caption(f"Abnormal assets: {', '.join(get(imp, 'assets', [])) or 'none'}. "
                   f"Shared dependency: {', '.join(get(imp, 'shared', [])) or 'none found'}.")
    st.markdown("### Dependency map")
    g = get(data, "graph", {})
    nodes = get(g, "nodes", [])
    if get(g, "image_url"):
        st.image(get(g, "image_url"), caption=get(g, "caption"))
    elif nodes:
        q = json.dumps  # quotes text safely for the graph language
        dot = ["digraph { rankdir=LR; bgcolor=transparent;",
               'node [shape=box style="rounded,filled" fillcolor=white];']
        for n in nodes:
            key = str(get(n, "id", n))
            dot.append(f"{q(key)} [label={q(str(get(n, 'label', key)))}];")
        for e in get(g, "edges", []):
            a = str(get(e, "source", get(e, "from")))
            b = str(get(e, "target", get(e, "to")))
            dot.append(f"{q(a)} -> {q(b)};")
        st.graphviz_chart("\n".join(dot + ["}"]))
    else:
        st.info("No dependency graph yet.")

    st.markdown("### Evidence")
    table(get(data, "evidence", []), "No evidence records yet.")
    st.markdown("### Impact ledger")
    led = get(data, "ledger", {})
    metrics(get(led, "cards", []))
    segs = get(led, "segments", [])
    if segs and "segment" in segs[0]:
        st.bar_chart(pd.DataFrame(segs).set_index("segment"), horizontal=True)
    else:
        table(segs, "No ledger segments yet.")

elif now == 2:
    left, right = st.columns([1, 2], gap="large")
    with left:
        st.markdown("### Recommendation")
        with st.container(border=True):
            html(chip(get(data, "ai_status")))
            st.write(get(data, "decision_posture", "Not supplied."))
            for i, r in enumerate(get(data, "recommendations", []), 1):
                st.write(f"{i}. {r}")
    with right:
        st.markdown("### Actions")
        todo = [x for x in approvals if get(x, "status") == "AWAITING_APPROVAL"]
        if todo and not any(get(x, "can_act") for x in todo):
            need = sorted({get(x, "required_role") for x in todo})
            st.info("These actions are waiting, but your current role cannot decide them. "
                    f"Switch Acting as to: {', '.join(need)}.")
        approvals = sorted(approvals, key=lambda x: get(x, "status") != "AWAITING_APPROVAL")
        for a in approvals:
            key = str(get(a, "id"))
            with st.container(border=True):
                html(f"<b>{escape(str(get(a, 'action')))}</b> {chip(get(a, 'status'))}")
                for lab, txt in get(a, "brief", []):
                    st.markdown(f"**{lab}:** {txt}")
                cf = get(a, "confidence", {})
                if cf:
                    pct = int(get(cf, "pct", 0))
                    tone = "green" if pct >= 75 else "amber" if pct >= 50 else "red"
                    html(f"<span class='chip {tone}'>{pct}% confidence</span> {escape(str(get(cf, 'text')))}")
                    st.progress(pct / 100)
                    st.caption(get(cf, "basis"))
                st.caption(f"{key}, version {get(a, 'version', '-')}. "
                           f"Needs: {get(a, 'required_role', '-')}. "
                           f"Approved by: {get(a, 'approved_by') or 'no one yet'}.")
                if get(a, "can_act"):
                    for col, act in zip(st.columns(3), ["Approve", "Return", "Reject"]):
                        kind = "primary" if act == "Approve" else "secondary"
                        if col.button(act, key=f"{key}-{act}", type=kind, width="stretch"):
                            confirm(f"{act}: {get(a, 'action')} ({key})?",
                                    f"api/approvals/{quote(key, safe='')}/{act.lower()}")
                elif get(a, "blocked_reason"):
                    st.caption(get(a, "blocked_reason"))
        if not approvals:
            st.info("No actions have been proposed yet. The platform proposes them as the "
                    "incident develops, so step the simulation forward.")
            if st.button("Advance to the next proposal", type="primary"):
                for _ in range(25):
                    post("api/simulation/next")
                    fresh, _err = call("api/incident")
                    if get(fresh, "approvals", []):
                        break
                st.rerun()

else:
    rep = get(data, "report", {})
    fields = get(rep, "fields", [])
    if fields:
        st.subheader(get(rep, "title", "Incident report"))
        html(chip(get(rep, "status")))
        for f in fields:
            with st.container(border=True):
                st.caption(get(f, "label"))
                st.write(get(f, "value"))
    else:
        st.info("The report has not been generated yet.")
    with st.expander("Audit trail"):
        log = pd.DataFrame(get(data, "audit", []))
        if "Type" in log:
            types = sorted(log["Type"].dropna().astype(str).unique())
            show = st.multiselect("Event types", types, default=types)
            log = log[log["Type"].astype(str).isin(show)]
        if len(log):
            st.dataframe(log, hide_index=True, width="stretch")
            st.download_button("Download audit CSV", log.to_csv(index=False),
                               "incident-audit.csv", "text/csv")
        else:
            st.info("No audit events to show.")

st.divider()
back, _, ahead = st.columns([1, 4, 1])
if now > 0:
    back.button("Back", on_click=go, args=(now - 1,), width="stretch")
if now < 3:
    ahead.button("Next step", on_click=go, args=(now + 1,), width="stretch")
