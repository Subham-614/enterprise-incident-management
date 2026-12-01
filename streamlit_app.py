"""
Enterprise Incident Management System — Streamlit Frontend

Communicates exclusively with the FastAPI backend via the api_client module.
Does NOT access the database directly.

Run: streamlit run streamlit_app.py
"""

import sys
import os
from datetime import datetime, timezone
from urllib.parse import urlparse

import streamlit as st

# Page configuration must be the first Streamlit command executed
st.set_page_config(
    page_title="Enterprise Incident Management",
    page_icon="🚨",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Ensure absolute paths for module imports
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
if FRONTEND_DIR not in sys.path:
    sys.path.insert(0, FRONTEND_DIR)

import api_client as api
import requests

# ─── Streamlit Cloud Auto-Backend Runner ─────────────────────────────────────────

@st.cache_resource(show_spinner=False)
def ensure_backend_running() -> bool:
    """
    Ensures the FastAPI backend is running.
    If deployed on Streamlit Community Cloud or started in standalone mode,
    automatically initializes the database, seeds sample data, and starts Uvicorn.
    """
    base_url = api.BASE_URL
    try:
        r = requests.get(f"{base_url}/health", timeout=1)
        if r.status_code == 200:
            return True
    except Exception:
        pass

    parsed = urlparse(base_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 8000
    if host not in ("127.0.0.1", "localhost", "0.0.0.0"):
        return False

    # Start FastAPI in background daemon thread
    import threading
    import time
    import uvicorn
    from app.main import app as fastapi_app
    from app.database import SessionLocal, init_db
    from seed_data import seed

    init_db()
    try:
        with SessionLocal() as session:
            seed(session)
    except Exception:
        pass

    def run_server():
        config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
        server = uvicorn.Server(config)
        server.run()

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    for _ in range(30):
        try:
            r = requests.get(f"{base_url}/health", timeout=1)
            if r.status_code == 200:
                return True
        except Exception:
            if not server_thread.is_alive():
                return False
            time.sleep(0.2)
    return False


ensure_backend_running()

# ─── Constants ───────────────────────────────────────────────────────────────────

PRIORITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
STATUSES = ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]
CATEGORIES = ["APPLICATION", "DATABASE", "NETWORK", "PAYMENT", "AUTHENTICATION", "PERFORMANCE", "OTHER"]

PRIORITY_ICONS = {"CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🟡", "LOW": "🟢"}
STATUS_ICONS = {"OPEN": "📬", "IN_PROGRESS": "⚙️", "RESOLVED": "✅", "CLOSED": "🔒"}


# ─── Utility Functions ───────────────────────────────────────────────────────────

def format_datetime(dt_str: str | None) -> str:
    """Format an ISO datetime string for display."""
    if not dt_str:
        return "—"
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y, %H:%M UTC")
    except Exception:
        return dt_str


def sla_status_text(sla_deadline: str, status: str) -> str:
    """Return a plain-text SLA status label."""
    if status in ("RESOLVED", "CLOSED"):
        return "N/A (Resolved)"
    try:
        deadline = datetime.fromisoformat(sla_deadline.replace("Z", "+00:00"))
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if now > deadline:
            return "⚠️ BREACHED"
        hours_left = (deadline - now).total_seconds() / 3600
        if hours_left < 2:
            return f"⏰ ON TRACK ({hours_left:.1f}h left)"
        return f"✅ ON TRACK ({hours_left:.1f}h left)"
    except Exception:
        return "Unknown"


# ─── Sidebar Navigation ──────────────────────────────────────────────────────────

st.sidebar.title("🚨 Incident Management")
st.sidebar.markdown("---")
page = st.sidebar.radio(
    "Navigate to",
    ["📊 Dashboard", "📋 Incident List", "➕ Create Incident", "🔍 Incident Details", "👷 Engineers"],
    key="nav",
)
st.sidebar.markdown("---")
st.sidebar.caption(f"FastAPI backend: {api.BASE_URL}")
st.sidebar.caption(f"API Docs: {api.BASE_URL}/docs")


# ════════════════════════════════════════════════════════════════════════════════
# PAGE: DASHBOARD
# ════════════════════════════════════════════════════════════════════════════════

if page == "📊 Dashboard":
    st.title("📊 Incident Management Dashboard")
    st.markdown("Real-time summary from the FastAPI backend.")

    ok, stats = api.get_dashboard()
    if not ok:
        st.error(f"⚠️ Could not load dashboard: {stats}")
        if st.button("🔄 Retry Connection"):
            ensure_backend_running.clear()
            st.rerun()
    else:
        # ── Metrics Row ──────────────────────────────────────────────────────────
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Total Incidents", stats["total_incidents"])
        col2.metric("Open", stats["open_incidents"])
        col3.metric("In Progress", stats["in_progress_incidents"])
        col4.metric("Critical", stats["critical_incidents"])
        col5.metric("SLA Breached", stats["sla_breached_incidents"], delta_color="inverse")

        st.markdown("---")

        # ── Secondary Metrics ────────────────────────────────────────────────────
        col6, col7, col8 = st.columns(3)
        col6.metric("Resolved", stats["resolved_incidents"])
        col7.metric("Closed", stats["closed_incidents"])
        col8.metric("High Priority", stats["high_priority_incidents"])

        st.markdown("---")

        # ── SLA Breached Incidents ───────────────────────────────────────────────────
        st.subheader("⚠️ SLA Breached Incidents")
        ok_sla, sla_data = api.get_sla_breached()
        if not ok_sla:
            st.error(f"Could not load SLA data: {sla_data}")
        elif not sla_data:
            st.success("No SLA breaches. All active incidents are within their SLA window.")
        else:
            rows = []
            for inc in sla_data:
                rows.append({
                    "Code": inc["incident_code"],
                    "Title": inc["title"],
                    "Priority": f"{PRIORITY_ICONS.get(inc['priority'], '')} {inc['priority']}",
                    "Status": inc["status"],
                    "SLA Deadline": format_datetime(inc["sla_deadline"]),
                    "Assigned To": inc.get("assigned_to") or "Unassigned",
                })
            st.dataframe(rows, use_container_width=True)

        # ── Recent Incidents Preview ─────────────────────────────────────────────────
        st.subheader("📋 Recent Incidents")
        ok_inc, incidents = api.get_incidents()
        if not ok_inc:
            st.error(f"Could not load incidents: {incidents}")
        elif not incidents:
            st.info("No incidents found. Create one to get started.")
        else:
            rows = []
            for inc in incidents[:10]:
                rows.append({
                    "Code": inc["incident_code"],
                    "Title": inc["title"][:60] + ("…" if len(inc["title"]) > 60 else ""),
                    "Priority": f"{PRIORITY_ICONS.get(inc['priority'], '')} {inc['priority']}",
                    "Category": inc["category"],
                    "Status": f"{STATUS_ICONS.get(inc['status'], '')} {inc['status']}",
                    "Assigned": inc["assigned_to"]["name"] if inc.get("assigned_to") else "Unassigned",
                    "SLA": sla_status_text(inc["sla_deadline"], inc["status"]),
                })
            st.dataframe(rows, use_container_width=True)
            if len(incidents) > 10:
                st.caption(f"Showing 10 of {len(incidents)} incidents. Go to Incident List for full view.")


# ════════════════════════════════════════════════════════════════════════════════
# PAGE: INCIDENT LIST
# ════════════════════════════════════════════════════════════════════════════════

elif page == "📋 Incident List":
    st.title("📋 Incident List")

    # ── Filters ──────────────────────────────────────────────────────────────────
    with st.expander("🔍 Filter Incidents", expanded=True):
        fc1, fc2, fc3, fc4 = st.columns(4)
        f_search = fc1.text_input("Search (title/description)", key="f_search")
        f_status = fc2.selectbox("Status", ["All"] + STATUSES, key="f_status")
        f_priority = fc3.selectbox("Priority", ["All"] + PRIORITIES, key="f_priority")
        f_category = fc4.selectbox("Category", ["All"] + CATEGORIES, key="f_category")

    ok, incidents = api.get_incidents(
        status=f_status if f_status != "All" else None,
        priority=f_priority if f_priority != "All" else None,
        category=f_category if f_category != "All" else None,
        search=f_search or None,
    )

    if not ok:
        st.error(f"Failed to load incidents: {incidents}")
    elif not incidents:
        st.info("No incidents match the current filters.")
    else:
        st.caption(f"{len(incidents)} incident(s) found.")
        rows = []
        for inc in incidents:
            rows.append({
                "ID": inc["id"],
                "Code": inc["incident_code"],
                "Title": inc["title"][:70] + ("…" if len(inc["title"]) > 70 else ""),
                "Priority": f"{PRIORITY_ICONS.get(inc['priority'], '')} {inc['priority']}",
                "Category": inc["category"],
                "Status": f"{STATUS_ICONS.get(inc['status'], '')} {inc['status']}",
                "Assigned": inc["assigned_to"]["name"] if inc.get("assigned_to") else "Unassigned",
                "SLA": sla_status_text(inc["sla_deadline"], inc["status"]),
                "Created": format_datetime(inc["created_at"]),
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)


# ════════════════════════════════════════════════════════════════════════════════
# PAGE: CREATE INCIDENT
# ════════════════════════════════════════════════════════════════════════════════

elif page == "➕ Create Incident":
    st.title("➕ Create New Incident")
    st.markdown("Fill in the details below. The SLA deadline will be calculated automatically.")

    with st.form("create_incident_form"):
        title = st.text_input("Title *", placeholder="Brief summary of the incident")
        description = st.text_area(
            "Description *",
            placeholder="Detailed description of the issue, impact, and any initial findings...",
            height=150,
        )
        col1, col2 = st.columns(2)
        priority = col1.selectbox("Priority *", PRIORITIES)
        category = col2.selectbox("Category *", CATEGORIES)
        reported_by = st.text_input("Reported By *", placeholder="Your name or email")

        submitted = st.form_submit_button("🚨 Create Incident", type="primary")

    if submitted:
        # Client-side validation before calling API
        errors = []
        if not title or len(title.strip()) < 5:
            errors.append("Title must be at least 5 characters.")
        if not description or len(description.strip()) < 10:
            errors.append("Description must be at least 10 characters.")
        if not reported_by or len(reported_by.strip()) < 2:
            errors.append("Reported By must be at least 2 characters.")

        if errors:
            for e in errors:
                st.error(e)
        else:
            ok, result = api.create_incident(
                title=title.strip(),
                description=description.strip(),
                priority=priority,
                category=category,
                reported_by=reported_by.strip(),
            )
            if ok:
                st.success(f"✅ Incident **{result['incident_code']}** created successfully.")
                st.info(f"SLA Deadline: {format_datetime(result['sla_deadline'])}")
                st.json(result)
            else:
                st.error(f"Failed to create incident: {result}")

    # SLA reference table
    with st.expander("📖 SLA Reference"):
        st.markdown("""
| Priority | SLA Duration |
|----------|-------------|
| CRITICAL | 4 hours     |
| HIGH     | 8 hours     |
| MEDIUM   | 24 hours    |
| LOW      | 72 hours    |
        """)


# ════════════════════════════════════════════════════════════════════════════════
# PAGE: INCIDENT DETAILS
# ════════════════════════════════════════════════════════════════════════════════

elif page == "🔍 Incident Details":
    st.title("🔍 Incident Details & Actions")

    # ── Incident Selector ─────────────────────────────────────────────────────────
    ok, incidents = api.get_incidents()
    if not ok:
        st.error(f"Could not load incidents: {incidents}")
        st.stop()

    if not incidents:
        st.info("No incidents exist yet. Create one first.")
        st.stop()

    options = {f"{i['incident_code']} — {i['title'][:50]}": i["id"] for i in incidents}
    selected_label = st.selectbox("Select Incident", list(options.keys()), key="detail_select")
    incident_id = options[selected_label]

    ok, inc = api.get_incident(incident_id)
    if not ok:
        st.error(f"Could not load incident: {inc}")
        st.stop()

    # ── Incident Overview ─────────────────────────────────────────────────────────
    st.markdown("---")
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader(f"{inc['incident_code']}: {inc['title']}")
        st.markdown(f"**Description:**\n\n{inc['description']}")

    with col2:
        st.markdown(f"**Priority:** {PRIORITY_ICONS.get(inc['priority'], '')} {inc['priority']}")
        st.markdown(f"**Category:** {inc['category']}")
        st.markdown(f"**Status:** {STATUS_ICONS.get(inc['status'], '')} {inc['status']}")
        st.markdown(f"**Reported By:** {inc['reported_by']}")
        assigned = inc.get("assigned_to")
        st.markdown(f"**Assigned To:** {assigned['name'] if assigned else 'Unassigned'}")
        st.markdown(f"**Created:** {format_datetime(inc['created_at'])}")
        st.markdown(f"**Updated:** {format_datetime(inc['updated_at'])}")
        st.markdown(f"**SLA Deadline:** {format_datetime(inc['sla_deadline'])}")
        st.markdown(f"**SLA Status:** {sla_status_text(inc['sla_deadline'], inc['status'])}")
        if inc.get("resolved_at"):
            st.markdown(f"**Resolved At:** {format_datetime(inc['resolved_at'])}")

    st.markdown("---")

    # ── Actions ──────────────────────────────────────────────────────────────────
    action_col1, action_col2, action_col3 = st.columns(3)

    # Action 1: Assign Engineer
    with action_col1:
        st.subheader("👷 Assign Engineer")
        ok_eng, engineers = api.get_engineers()
        if not ok_eng:
            st.warning(f"Could not load engineers: {engineers}")
        else:
            eng_options = {e["name"]: e["id"] for e in engineers}
            if eng_options:
                selected_eng = st.selectbox("Select Engineer", list(eng_options.keys()), key="assign_eng")
                if st.button("✅ Assign", key="btn_assign"):
                    ok_a, result = api.assign_incident(incident_id, eng_options[selected_eng])
                    if ok_a:
                        st.success(f"Assigned to {selected_eng}.")
                        st.rerun()
                    else:
                        st.error(f"Assignment failed: {result}")
            else:
                st.info("No engineers available. Create one first.")

    # Action 2: Change Status
    with action_col2:
        st.subheader("🔄 Change Status")
        new_status = st.selectbox("New Status", STATUSES, key="change_status_select")
        if st.button("🔄 Update Status", key="btn_status"):
            ok_s, result = api.change_status(incident_id, new_status)
            if ok_s:
                st.success(f"Status updated to {new_status}.")
                st.rerun()
            else:
                st.error(f"Status change failed: {result}")

    # Action 3: Resolve Incident
    with action_col3:
        st.subheader("✅ Resolve Incident")
        st.markdown("Moves the incident to **RESOLVED** status and records the resolution time.")
        if st.button("✅ Resolve Incident", key="btn_resolve", type="primary"):
            ok_r, result = api.resolve_incident(incident_id)
            if ok_r:
                st.success("Incident resolved successfully.")
                st.rerun()
            else:
                st.error(f"Could not resolve: {result}")

    st.markdown("---")

    # ── Delete Incident ──────────────────────────────────────────────────────────
    with st.expander("🗑️ Delete Incident"):
        st.warning("This action is permanent and cannot be undone.")
        if st.button("🗑️ Delete This Incident", key="btn_delete"):
            ok_d, msg = api.delete_incident(incident_id)
            if ok_d:
                st.success("Incident deleted.")
                st.rerun()
            else:
                st.error(f"Delete failed: {msg}")

    st.markdown("---")

    # ── Comments ─────────────────────────────────────────────────────────────────
    st.subheader("💬 Comments")

    # Add comment form
    with st.form("add_comment_form"):
        if ok_eng and engineers:
            eng_map2 = {e["name"]: e["id"] for e in engineers}
            commenter = st.selectbox("Engineer *", list(eng_map2.keys()), key="comment_eng")
        else:
            eng_map2 = {}
            commenter = None
            st.warning("No engineers found. Create an engineer first.")

        comment_text = st.text_area("Comment *", placeholder="Enter your comment or update...", height=100)
        submit_comment = st.form_submit_button("💬 Add Comment")

    if submit_comment:
        if not comment_text or not comment_text.strip():
            st.error("Comment cannot be empty.")
        elif not eng_map2:
            st.error("Please create an engineer first.")
        else:
            ok_c, result = api.add_comment(incident_id, eng_map2[commenter], comment_text.strip())
            if ok_c:
                st.success("Comment added.")
                st.rerun()
            else:
                st.error(f"Failed to add comment: {result}")

    # Display existing comments
    ok_cm, comments = api.get_comments(incident_id)
    if not ok_cm:
        st.warning(f"Could not load comments: {comments}")
    elif not comments:
        st.info("No comments yet.")
    else:
        for cm in comments:
            eng_name = cm["engineer"]["name"] if cm.get("engineer") else f"Engineer #{cm['engineer_id']}"
            st.markdown(f"**{eng_name}** — *{format_datetime(cm['created_at'])}*")
            st.markdown(f"> {cm['comment']}")
            st.markdown("---")


# ════════════════════════════════════════════════════════════════════════════════
# PAGE: ENGINEERS
# ════════════════════════════════════════════════════════════════════════════════

elif page == "👷 Engineers":
    st.title("👷 Engineer Management")

    # ── Create Engineer ───────────────────────────────────────────────────────────
    st.subheader("➕ Create New Engineer")
    with st.form("create_engineer_form"):
        e_col1, e_col2, e_col3 = st.columns(3)
        e_name = e_col1.text_input("Name *", placeholder="Full name")
        e_email = e_col2.text_input("Email *", placeholder="name@company.com")
        e_team = e_col3.text_input("Team *", placeholder="e.g. Platform Engineering")
        submit_eng = st.form_submit_button("👷 Create Engineer", type="primary")

    if submit_eng:
        errors = []
        if not e_name or len(e_name.strip()) < 2:
            errors.append("Name must be at least 2 characters.")
        if not e_email or "@" not in e_email:
            errors.append("Please enter a valid email address.")
        if not e_team or len(e_team.strip()) < 2:
            errors.append("Team must be at least 2 characters.")

        if errors:
            for e in errors:
                st.error(e)
        else:
            ok, result = api.create_engineer(
                name=e_name.strip(),
                email=e_email.strip(),
                team=e_team.strip(),
            )
            if ok:
                st.success(f"✅ Engineer **{result['name']}** created successfully (ID: {result['id']}).")
                st.rerun()
            else:
                st.error(f"Failed to create engineer: {result}")

    st.markdown("---")

    # ── Engineer List ─────────────────────────────────────────────────────────────
    st.subheader("👥 All Engineers")
    ok, engineers = api.get_engineers()
    if not ok:
        st.error(f"Could not load engineers: {engineers}")
    elif not engineers:
        st.info("No engineers registered yet.")
    else:
        rows = [{"ID": e["id"], "Name": e["name"], "Email": e["email"], "Team": e["team"]} for e in engineers]
        st.dataframe(rows, use_container_width=True, hide_index=True)
        st.caption(f"{len(engineers)} engineer(s) registered.")
