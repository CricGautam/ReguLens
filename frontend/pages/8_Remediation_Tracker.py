import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import get_remediations, update_remediation
from theme import apply_theme, get_current_user, render_sidebar

st.set_page_config(
    page_title="Remediation Tracker | ReguLens",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()
render_sidebar()

st.markdown("""
<div class="page-hero">
  <div class="page-hero-label">Compliance Operations</div>
  <h1>Remediation Tracker</h1>
  <p>Monitor assigned remediation actions from human reviews, track ownership, and update resolution status.</p>
</div>
""", unsafe_allow_html=True)

try:
    remediations = get_remediations().get("remediations", [])
except Exception as error:
    remediations = []
    st.error(f"Unable to load remediation actions: {error}")

open_count = sum(1 for r in remediations if r.get("status") == "OPEN")
in_progress_count = sum(1 for r in remediations if r.get("status") == "IN_PROGRESS")
closed_count = sum(1 for r in remediations if r.get("status") == "CLOSED")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Remediations", len(remediations))
c2.metric("Open", open_count)
c3.metric("In Progress", in_progress_count)
c4.metric("Closed", closed_count)

st.divider()

if not remediations:
    st.info("No remediation actions have been assigned yet. Assign remediation during Human Review to track actions here.")
    st.stop()

status_filter = st.selectbox("Filter by status", ["All", "OPEN", "IN_PROGRESS", "CLOSED"])
filtered = [
    item for item in remediations
    if status_filter == "All" or item.get("status") == status_filter
]

if not filtered:
    st.info("No remediation actions match the selected filter.")
    st.stop()

for item in filtered:
    status = item.get("status", "OPEN")
    with st.container(border=True):
        left, right = st.columns([3.5, 1])
        with left:
            st.markdown(f"### {item.get('control_id') or 'Control'} — {item.get('action', 'Remediation Action')}")
            st.caption(
                f"Action ID: {item.get('id')} · Owner: {item.get('owner') or 'Unassigned'} · "
                f"Due: {item.get('due_date') or 'Not set'} · Thread: {item.get('thread_id')}"
            )
        with right:
            if status == "CLOSED":
                st.success(status)
            elif status == "IN_PROGRESS":
                st.warning(status)
            else:
                st.error(status)

        if item.get("source_finding"):
            st.write(f"**Rationale:** {item['source_finding']}")

        user = get_current_user() or {}
        assigned_owner = (item.get("owner") or "").strip().lower()
        is_owner = bool(assigned_owner) and assigned_owner in {
            str(user.get("name", "")).strip().lower(),
            str(user.get("email", "")).strip().lower(),
        }
        is_admin = user.get("role") == "Admin"

        if is_owner or is_admin:
            col1, col2, col3 = st.columns([2, 1.5, 2.5])
            with col1:
                new_status = st.selectbox(
                    "Update Status",
                    ["OPEN", "IN_PROGRESS", "CLOSED"],
                    index=["OPEN", "IN_PROGRESS", "CLOSED"].index(status if status in {"OPEN", "IN_PROGRESS", "CLOSED"} else "OPEN"),
                    key=f"rem-status-{item['id']}",
                )
            with col2:
                st.write("")
                st.write("")
                if st.button("Save Status", key=f"rem-save-{item['id']}", type="primary"):
                    update_remediation(item["id"], new_status)
                    st.rerun()
            with col3:
                if item.get("resolved_at"):
                    st.caption(f"Resolved at: {item['resolved_at']}")
                elif item.get("updated_by"):
                    st.caption(f"Last updated by: {item['updated_by']}")
        else:
            st.caption(
                f"🔒 Read-only: Only the assigned owner ({item.get('owner') or 'Unassigned'}) "
                "or Admin can change status."
            )
            if item.get("resolved_at"):
                st.caption(f"Resolved at: {item['resolved_at']}")
