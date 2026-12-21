import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import get_policy_changes, update_policy_draft_status
from theme import apply_theme, get_current_user, render_sidebar

st.set_page_config(
    page_title="Policy Change Tracker | ReguLens",
    page_icon="🔄",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()
render_sidebar()

st.markdown("""
<div class="page-hero">
  <div class="page-hero-label">Policy Management</div>
  <h1>Policy Change Tracker</h1>
  <p>Review proposed policy updates generated from compliance gaps and track internal policy documents.</p>
</div>
""", unsafe_allow_html=True)

try:
    data = get_policy_changes()
    drafts = data.get("drafts", [])
    policies = data.get("policies", [])
except Exception as error:
    drafts = []
    policies = []
    st.error(f"Unable to load policy changes: {error}")

pending_count = sum(1 for d in drafts if d.get("status") == "PROPOSED_NOT_APPROVED")
approved_count = sum(1 for d in drafts if d.get("status") == "APPROVED")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Internal Policies", len(policies))
c2.metric("Total Policy Drafts", len(drafts))
c3.metric("Pending Approval", pending_count)
c4.metric("Approved Drafts", approved_count)

st.divider()

drafts_tab, policies_tab = st.tabs(["Proposed Policy Updates", "Registered Internal Policies"])

with drafts_tab:
    if not drafts:
        st.info("No policy drafts have been generated yet. Run an assessment with policy gaps to generate drafts.")
    else:
        status_filter = st.selectbox(
            "Filter by status",
            ["All", "PROPOSED_NOT_APPROVED", "APPROVED", "REJECTED"],
        )
        filtered = [
            d for d in drafts
            if status_filter == "All" or d.get("status") == status_filter
        ]

        if not filtered:
            st.info("No drafts match the selected filter.")
        else:
            for draft in filtered:
                status = draft.get("status", "PROPOSED_NOT_APPROVED")
                with st.container(border=True):
                    left, right = st.columns([3.5, 1])
                    with left:
                        st.markdown(f"### {draft.get('title') or draft.get('legal_reference', 'Policy Draft')}")
                        st.caption(
                            f"Draft ID: {draft.get('draft_id')} · "
                            f"Requirement: {draft.get('requirement_code') or 'N/A'} · "
                            f"Thread: {draft.get('thread_id')}"
                        )
                    with right:
                        if status == "APPROVED":
                            st.success(status)
                        elif status == "REJECTED":
                            st.error(status)
                        else:
                            st.warning(status)

                    st.write(f"**Rationale:** {draft.get('rationale', 'N/A')}")
                    st.markdown("**Suggested Control Language:**")
                    st.info(draft.get("suggested_control_language", "N/A"))
                    if draft.get("implementation_guidance"):
                        st.caption(f"Guidance: {draft['implementation_guidance']}")

                    user = get_current_user() or {}
                    if user.get("role") in {"Admin", "Compliance Officer"}:
                        col1, col2, _ = st.columns([1, 1, 3])
                        with col1:
                            if st.button("Approve Draft", key=f"approve-{draft['draft_id']}", type="primary"):
                                update_policy_draft_status(draft["draft_id"], "APPROVED")
                                st.rerun()
                        with col2:
                            if st.button("Reject Draft", key=f"reject-{draft['draft_id']}"):
                                update_policy_draft_status(draft["draft_id"], "REJECTED")
                                st.rerun()
                    else:
                        st.caption("Read-only: Compliance Officer or Admin approval required.")

with policies_tab:
    if not policies:
        st.info("No internal policy documents registered.")
    else:
        for policy in policies:
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 1, 1.5])
                col1.write(f"**{policy.get('filename')}**")
                col2.write((policy.get("processing_status") or "unknown").upper())
                col3.caption(policy.get("uploaded_at") or "")
