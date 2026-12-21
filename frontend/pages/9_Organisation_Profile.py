import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import get_organization_profile, save_organization_profile
from theme import apply_theme, render_sidebar, require_role

st.set_page_config(
    page_title="Organisation Profile | ReguLens",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()
render_sidebar()
require_role("Admin")

st.markdown("""
<div class="page-hero">
  <div class="page-hero-label">Administration</div>
  <h1>Organisation Profile</h1>
  <p>Manage entity details, applicable jurisdictions, Data Protection Officer contact, and active compliance frameworks.</p>
</div>
""", unsafe_allow_html=True)

try:
    org = get_organization_profile().get("organization", {})
except Exception as error:
    org = {}
    st.error(f"Unable to load organisation profile: {error}")

with st.form("org_profile_form"):
    org_name = st.text_input("Organisation Name", value=org.get("org_name", ""))
    industry = st.text_input("Industry", value=org.get("industry", ""))
    jurisdictions = st.text_area("Applicable Jurisdictions", value=org.get("jurisdictions", ""))
    col1, col2 = st.columns(2)
    with col1:
        dpo_name = st.text_input("Data Protection Officer / Compliance Lead", value=org.get("dpo_name", ""))
    with col2:
        dpo_email = st.text_input("Contact Email", value=org.get("dpo_email", ""))
    default_frameworks = st.text_area("Default Compliance Frameworks", value=org.get("default_frameworks", ""))

    submitted = st.form_submit_button("Save Organisation Profile", type="primary")
    if submitted:
        try:
            save_organization_profile({
                "org_name": org_name.strip(),
                "industry": industry.strip(),
                "jurisdictions": jurisdictions.strip(),
                "dpo_name": dpo_name.strip(),
                "dpo_email": dpo_email.strip(),
                "default_frameworks": default_frameworks.strip(),
            })
            st.success("Organisation profile updated.")
            st.rerun()
        except Exception as error:
            st.error(f"Failed to update profile: {error}")

if org.get("updated_at"):
    st.caption(f"Last updated: {org['updated_at']}")
