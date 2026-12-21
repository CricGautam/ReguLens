import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import get_regulatory_monitoring
from theme import apply_theme, render_sidebar


st.set_page_config(
    page_title="Regulatory Monitor | ReguLens",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()
render_sidebar()

st.markdown("""
<div class="page-hero">
  <div class="page-hero-label">Regulatory Intelligence</div>
  <h1>Regulatory Monitoring</h1>
  <p>Track regulation versions, processing readiness, requirement coverage and assessment status from one operational view.</p>
</div>
""", unsafe_allow_html=True)

try:
    data = get_regulatory_monitoring()
    regulations = data.get("regulations", [])
except Exception as error:
    regulations = []
    st.error(f"Unable to load regulatory monitoring: {error}")

processed = sum(1 for item in regulations if item.get("processed_versions", 0) > 0)
awaiting = sum(1 for item in regulations if item.get("latest_status") in {None, "uploaded", "processing", "failed"})
requirement_count = sum(int(item.get("requirement_count") or 0) for item in regulations)

metric1, metric2, metric3, metric4 = st.columns(4)
metric1.metric("Registered Regulations", len(regulations))
metric2.metric("With Processed Versions", processed)
metric3.metric("Awaiting Processing", awaiting)
metric4.metric("Latest Requirements", requirement_count)

st.divider()

search = st.text_input("Search regulations", placeholder="Name, jurisdiction or regulation code")
jurisdictions = sorted({item.get("jurisdiction") or "Unspecified" for item in regulations})
jurisdiction = st.selectbox("Jurisdiction", ["All jurisdictions"] + jurisdictions)

filtered = regulations
if jurisdiction != "All jurisdictions":
    filtered = [item for item in filtered if (item.get("jurisdiction") or "Unspecified") == jurisdiction]
if search.strip():
    needle = search.strip().lower()
    filtered = [
        item for item in filtered
        if needle in str(item.get("name", "")).lower()
        or needle in str(item.get("regulation_code", "")).lower()
        or needle in str(item.get("jurisdiction", "")).lower()
    ]

if not filtered:
    st.info("No regulation records match the selected filters.")
    st.stop()

for item in filtered:
    status = (item.get("latest_status") or "uploaded").upper()
    processed_versions = int(item.get("processed_versions") or 0)
    version_count = int(item.get("version_count") or 0)

    with st.container(border=True):
        title_col, status_col = st.columns([4, 1.4])
        with title_col:
            st.markdown(f"### {item.get('name', 'Unnamed regulation')}")
            st.caption(f"{item.get('regulation_code', 'No code')} · {item.get('jurisdiction') or 'Jurisdiction unspecified'}")
        with status_col:
            if status == "PROCESSED":
                st.success(status)
            elif status == "FAILED":
                st.error(status)
            elif status == "PROCESSING":
                st.warning(status)
            else:
                st.info(status)

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Versions", version_count)
        col2.metric("Processed", processed_versions)
        col3.metric("Requirements", int(item.get("requirement_count") or 0))
        col4.metric("Assessments", int(item.get("assessment_count") or 0))

        st.write(f"**Source:** {item.get('source_name') or 'Not provided'}")
        if item.get("source_name"):
            source_url = item.get("source_url")
            if source_url:
                st.markdown(f"[Official source]({source_url})")

        st.caption(f"Latest activity: {item.get('latest_activity') or 'No version processed yet'}")
