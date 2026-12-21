import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import get_regulatory_library, get_regulation_versions
from theme import apply_theme, render_sidebar


st.set_page_config(
    page_title="Regulatory Library | ReguLens",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()
render_sidebar()

st.markdown("""
<div class="page-hero">
  <div class="page-hero-label">Regulatory Repository</div>
  <h1>Regulatory Library</h1>
  <p>Browse registered regulations, review their published versions and launch assessments only from processed documents.</p>
</div>
""", unsafe_allow_html=True)

try:
    regulations = get_regulatory_library().get("regulations", [])
except Exception as error:
    regulations = []
    st.error(f"Unable to load regulatory library: {error}")

c1, c2, c3 = st.columns(3)
c1.metric("Registered Regulations", len(regulations))
c2.metric("Saved Versions", sum(int(item.get("version_count") or 0) for item in regulations))
c3.metric("Assessment Ready", sum(int(item.get("processed_versions") or 0) for item in regulations))

st.divider()

search = st.text_input("Search library", placeholder="Search by regulation name or jurisdiction")
if search.strip():
    needle = search.strip().lower()
    regulations = [
        item for item in regulations
        if needle in str(item.get("name", "")).lower()
        or needle in str(item.get("jurisdiction", "")).lower()
        or needle in str(item.get("regulation_code", "")).lower()
    ]

if not regulations:
    st.info("No regulations match the selected search.")
    st.stop()

for regulation in regulations:
    with st.container(border=True):
        left, right = st.columns([3.2, 1])
        with left:
            st.markdown(f"### {regulation.get('name', 'Unnamed regulation')}")
            st.caption(
                f"{regulation.get('regulation_code', 'No code')} · "
                f"{regulation.get('jurisdiction') or 'Jurisdiction unspecified'}"
            )
        with right:
            processed_versions = int(regulation.get("processed_versions") or 0)
            if processed_versions:
                st.success(f"{processed_versions} processed")
            else:
                st.warning("No processed version")

        col1, col2, col3 = st.columns(3)
        col1.write(f"**Source:** {regulation.get('source_name') or 'Not provided'}")
        col2.write(f"**Versions:** {int(regulation.get('version_count') or 0)}")
        col3.write(f"**Latest requirements:** {int(regulation.get('latest_requirement_count') or 0)}")

        action_col1, action_col2 = st.columns(2)

        with action_col1:
            if st.button(
                "Upload/Process PDF",
                key=f"process-regulation-{regulation['id']}",
                use_container_width=True,
            ):
                st.session_state.ingest_regulation_id = regulation["id"]
                st.session_state.ingest_regulation_name = regulation["name"]
                st.success("Regulation selected for document ingestion.")
                st.page_link(
                    "pages/1_Documents.py",
                    label="Open Document Ingestion",
                    icon="📤",
                )

        with action_col2:
            if processed_versions:
                if st.button(
                    "Use for Assessment",
                    key=f"use-library-regulation-{regulation['id']}",
                    use_container_width=True,
                ):
                    versions = regulation.get("versions", [])
                    selected_version = next(
                        (
                            version for version in versions
                            if version.get("status") == "processed"
                            and version.get("document_id")
                        ),
                        None,
                    )
                    if selected_version:
                        st.session_state.selected_document_id = selected_version["document_id"]
                        st.session_state.selected_document_name = regulation["name"]
                        st.session_state.selected_document_type = "regulation"
                        st.session_state.selected_regulation_version_id = selected_version["id"]
                        st.session_state.selected_regulation_name = regulation["name"]
                        st.session_state.selected_regulation_version_label = selected_version.get("version_label")
                        st.switch_page("pages/2_Assessments.py")
                    else:
                        st.warning("No processed version available for assessment.")

        with st.expander("View version history"):
            try:
                versions = get_regulation_versions(regulation["id"]).get("versions", [])
            except Exception as error:
                st.error(f"Could not load version history: {error}")
                continue

            if not versions:
                st.info("No versions have been uploaded yet.")
                continue

            for index, version in enumerate(versions):
                status = (version.get("status") or "uploaded").upper()
                is_latest = index == 0

                st.markdown(
                    f"#### {'Current version' if is_latest else 'Previous version'}: "
                    f"{version.get('version_label', 'Unlabelled')}"
                )

                v1, v2, v3 = st.columns(3)
                v1.write(f"**Status:** {status}")
                v2.write(f"**Requirements:** {int(version.get('requirement_count') or 0)}")
                v3.write(f"**Document ID:** {version.get('document_id') or 'N/A'}")

                st.write(f"**Publication date:** {version.get('publication_date') or 'Not recorded'}")
                st.write(f"**Effective date:** {version.get('effective_date') or 'Not recorded'}")
                st.write(f"**Source:** {version.get('source_pdf_path') or 'Not recorded'}")

                if version.get("processing_error"):
                    st.error(version["processing_error"])

                if status == "PROCESSED" and version.get("document_id"):
                    st.caption("This processed document is eligible for compliance assessment.")

                    if st.button(
                        "Use this regulation for assessment",
                        key=f"use-regulation-{version['id']}",
                    ):
                        st.session_state.selected_regulation_version_id = version["id"]
                        st.session_state.selected_regulation_name = regulation["name"]
                        st.session_state.selected_regulation_version_label = version.get("version_label")
                        st.success("Regulation selected. Open Impact Assessments to continue.")
                        st.page_link(
                            "pages/2_Assessments.py",
                            label="Open Impact Assessment",
                            icon="📋",
                        )

                st.divider()
