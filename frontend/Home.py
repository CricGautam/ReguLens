import altair as alt
import pandas as pd
import streamlit as st

from api_client import (
    get_assessment_dashboard_metrics,
    get_assessments,
    get_dashboard_overview,
    get_latest_reports,
    get_policy_changes,
    get_regulatory_library,
    get_remediations,
)
from theme import apply_theme, get_current_user, render_sidebar

st.set_page_config(
    page_title="ReguLens | Compliance Intelligence",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()
render_sidebar()

user = get_current_user() or {}
user_name = user.get("name", "User")
user_email = user.get("email", "")
user_role = user.get("role", "Reviewer")

# Load live business data gracefully
try:
    dashboard_data = get_dashboard_overview()
except Exception:
    dashboard_data = None

try:
    assessment_metrics = get_assessment_dashboard_metrics()
except Exception:
    assessment_metrics = {}

try:
    saved_reports = get_latest_reports().get("reports", [])
except Exception:
    saved_reports = []

try:
    remediations = get_remediations().get("remediations", [])
except Exception:
    remediations = []

try:
    policy_changes = get_policy_changes()
    policy_drafts = policy_changes.get("drafts", [])
except Exception:
    policy_drafts = []

try:
    all_assessments = get_assessments(limit=20).get("assessments", [])
except Exception:
    all_assessments = []

try:
    library_regs = get_regulatory_library().get("regulations", [])
except Exception:
    library_regs = []

documents = (dashboard_data or {}).get("documents", {})
total_docs = int(documents.get("total_documents", 0))
processed_docs = int(documents.get("processed_documents", 0))
total_reqs = int((dashboard_data or {}).get("total_regulatory_requirements", 0))

pending_reviews_list = [a for a in all_assessments if a.get("status") == "AWAITING_HUMAN_REVIEW"]
pending_reviews = int(assessment_metrics.get("pending_reviews", len(pending_reviews_list)))
completed_assessments = int(assessment_metrics.get("completed_assessments", 0))

open_remediations = [r for r in remediations if r.get("status") in {"OPEN", "IN_PROGRESS"}]
my_open_remediations = [
    r for r in open_remediations
    if (r.get("owner") or "").strip().lower() in {user_name.strip().lower(), user_email.strip().lower()}
]
pending_drafts = [d for d in policy_drafts if d.get("status") == "PROPOSED_NOT_APPROVED"]

# ==================================================
# 1. EXECUTIVE HERO
# ==================================================

st.markdown(
    f"""
    <div class="page-hero">
        <div class="page-hero-label">Enterprise GRC Workspace</div>
        <h1>Welcome back, {user_name}</h1>
        <p>
            Monitor regulatory posture, resolve pending human reviews, track open remediations,
            and manage policy gaps across your organisation.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==================================================
# 2. TOP BUSINESS KPIs
# ==================================================

k1, k2, k3, k4 = st.columns(4)
k1.metric("Frameworks Assessed", f"{len(saved_reports)} / {len(library_regs) or 5}")
k2.metric("Pending Human Reviews", pending_reviews)
k3.metric(
    "Open Remediations",
    len(open_remediations),
    delta=f"{len(my_open_remediations)} assigned to you" if my_open_remediations else "0 assigned to you",
    delta_color="off",
)
k4.metric("Policy Drafts Awaiting Approval", len(pending_drafts))

st.divider()

# ==================================================
# 3. NEEDS YOUR ATTENTION (ACTION INBOX)
# ==================================================

st.markdown(
    """
    <div class="section-heading">
        <h2>Needs Your Attention</h2>
        <p>Active reviews, assigned remediations, and policy updates requiring action</p>
    </div>
    """,
    unsafe_allow_html=True,
)

inbox_left, inbox_right = st.columns(2)

with inbox_left:
    with st.container(border=True):
        st.markdown("#### Assigned & Open Remediations")
        if open_remediations:
            display_rems = my_open_remediations if my_open_remediations else open_remediations
            for rem in display_rems[:4]:
                is_mine = (rem.get("owner") or "").strip().lower() in {
                    user_name.strip().lower(),
                    user_email.strip().lower(),
                }
                owner_tag = "Assigned to you" if is_mine else f"Owner: {rem.get('owner') or 'Unassigned'}"
                st.markdown(
                    f"- **{rem.get('control_id') or 'Control'}** (`{rem.get('status')}`) · "
                    f"{owner_tag} · Due: {rem.get('due_date') or 'Not set'}"
                )
            st.page_link("pages/8_Remediation_Tracker.py", label="Open Remediation Tracker", icon="📝")
        else:
            st.success("No open remediation actions right now.")
            st.page_link("pages/8_Remediation_Tracker.py", label="View Remediation History", icon="📝")

with inbox_right:
    with st.container(border=True):
        st.markdown("#### Pending Reviews & Policy Drafts")
        if pending_reviews_list:
            for item in pending_reviews_list[:3]:
                review_type = (item.get("review") or {}).get("review_type", "HUMAN_REVIEW")
                st.warning(f"Awaiting `{review_type}` · Thread `{item.get('thread_id', '')[:12]}...`")
            st.page_link("pages/3_Human_Review.py", label="Open Human Reviews", icon="👤")
        elif pending_drafts:
            for draft in pending_drafts[:3]:
                st.info(f"Draft `{draft.get('draft_id')}` · {draft.get('legal_reference', 'Policy Update')}")
            st.page_link("pages/7_Policy_Change_Tracker.py", label="Review Policy Drafts", icon="🔄")
        else:
            st.success("All human reviews and policy drafts are up to date.")
            if user_role != "Auditor":
                st.page_link("pages/2_Assessments.py", label="Start New Assessment", icon="📋")

st.divider()

# ==================================================
# 4. FIVE-FRAMEWORK COMPLIANCE POSTURE
# ==================================================

st.markdown(
    """
    <div class="section-heading">
        <h2>Regulatory Compliance Posture</h2>
        <p>Latest completed assessment status across supported frameworks</p>
    </div>
    """,
    unsafe_allow_html=True,
)

FRAMEWORKS = [
    ("DPDP Rule 6", "DPDP_Rules_2025_Rule_6.md", "India Data Protection"),
    ("GDPR Art. 32", "GDPR_Article_32.md", "EU Security of Processing"),
    ("ISO 27001:2022", "ISO27001_2022_Access_Control.md", "Access Control Annex A"),
    ("SOC 2 Security", "SOC2_2022_Security.md", "AICPA Trust Services"),
    ("CERT-In 2022", "CERT_In_2022_Incident_Reporting.md", "6h Incident & 180d Logs"),
]

reports_by_name = {r.get("regulation_name"): r for r in saved_reports}
fw_cols = st.columns(5)

for idx, (label, filename, subtitle) in enumerate(FRAMEWORKS):
    saved = reports_by_name.get(filename)
    with fw_cols[idx]:
        with st.container(border=True):
            st.markdown(f"**{label}**")
            st.caption(subtitle)
            if saved:
                gaps = int(saved.get("total_gaps") or 0)
                risky = int(saved.get("risky_gaps") or 0)
                if risky >= 3:
                    st.error(f"Needs Attention · {gaps} gaps")
                elif gaps > 0:
                    st.warning(f"Gaps Found · {gaps} gaps")
                else:
                    st.success("No Gaps")
                st.page_link("pages/4_Final_Report.py", label="Open Report", icon="📑")
            else:
                st.info("Not Assessed Yet")
                if user_role != "Auditor":
                    st.page_link("pages/2_Assessments.py", label="Run Assessment", icon="📋")

st.divider()

# ==================================================
# 5. DOCUMENT & COMPLIANCE OPERATIONS OVERVIEW
# ==================================================

st.markdown(
    """
    <div class="section-heading">
        <h2>Document &amp; Compliance Operations</h2>
        <p>Processed evidence, policy inventory, and assessment activity</p>
    </div>
    """,
    unsafe_allow_html=True,
)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Documents", total_docs)
m2.metric("Processed & Indexed", processed_docs)
m3.metric("Regulatory Requirements", total_reqs)
m4.metric("Completed Assessments", completed_assessments)

if dashboard_data:
    left, right = st.columns([1, 1.45])

    with left:
        st.markdown("#### Document Classification")
        document_types = dashboard_data.get("document_types", [])
        if document_types:
            chart_data = pd.DataFrame(document_types).rename(
                columns={"document_type": "Category", "count": "Documents"}
            )
            chart = (
                alt.Chart(chart_data)
                .mark_bar(color="#3182CE", cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                .encode(
                    x=alt.X("Category:N", sort="-y", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Documents:Q"),
                    tooltip=["Category", "Documents"],
                )
                .properties(height=280, background="#FFFFFF")
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No document classifications available.")

    with right:
        st.markdown("#### Recent Document Activity")
        recent_documents = dashboard_data.get("recent_documents", [])
        if recent_documents:
            recent_df = pd.DataFrame(recent_documents).rename(
                columns={
                    "id": "ID",
                    "filename": "Filename",
                    "document_type": "Category",
                    "processing_status": "Status",
                    "uploaded_at": "Uploaded At",
                }
            )
            recent_df["Category"] = recent_df["Category"].fillna("Unclassified")
            st.dataframe(recent_df, use_container_width=True, hide_index=True)
        else:
            st.info("No recent documents available.")

    st.markdown("#### Document Processing Health")
    health_data = pd.DataFrame({
        "Processing Status": ["Processed", "Uploaded", "Processing", "Failed"],
        "Documents": [
            documents.get("processed_documents", 0),
            documents.get("uploaded_documents", 0),
            documents.get("processing_documents", 0),
            documents.get("failed_documents", 0),
        ],
    })
    health_chart = (
        alt.Chart(health_data)
        .mark_bar(color="#16A085", cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(
            x=alt.X("Processing Status:N", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Documents:Q"),
            tooltip=["Processing Status", "Documents"],
        )
        .properties(height=240, background="#FFFFFF")
    )
    st.altair_chart(health_chart, use_container_width=True)
else:
    st.info("Dashboard data is unavailable. Check the FastAPI backend connection.")

st.divider()
st.markdown('<div class="footer">ReguLens | Enterprise Regulatory Compliance Intelligence</div>', unsafe_allow_html=True)
