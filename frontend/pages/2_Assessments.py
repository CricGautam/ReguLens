import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import get_documents, run_assessment
from theme import apply_theme, render_sidebar

st.set_page_config(
    page_title="Assessments | ReguLens",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Apply the shared theme
apply_theme()
render_sidebar()

st.title("Compliance Assessment")
st.caption("Run regulatory-to-policy compliance assessments.")

st.divider()

session_documents = st.session_state.get("uploaded_documents", [])

try:
    database_documents = get_documents(limit=500)
except Exception:
    database_documents = []

all_documents = {}
for document in database_documents:
    if not isinstance(document, dict):
        continue
    document_id = document.get("id")
    if document_id is None:
        continue
    all_documents[str(document_id)] = {
        "document_id": document_id,
        "filename": document["filename"],
        "document_type": document["document_type"],
        "processing_status": document["processing_status"],
        "file_path": document.get("file_path", ""),
    }
for document in session_documents:
    if not isinstance(document, dict) or document.get("document_id") is None:
        continue
    all_documents[str(document["document_id"])] = document

# Only processed regulation documents can be selected for an assessment
regulations = [
    document for document in all_documents.values()
    if document.get("document_type") == "regulation"
    and document.get("processing_status") == "processed"
]

demo_filenames = {
    "DPDP_Rules_2025_Rule_6.md",
    "GDPR_Article_32.md",
    "ISO27001_2022_Access_Control.md",
    "SOC2_2022_Security.md",
    "CERT_In_2022_Incident_Reporting.md",
}
regulations = [
    document for document in regulations
    if document.get("filename") in demo_filenames
]

regulations = sorted(
    regulations,
    key=lambda document: (
        0 if "DPDP" in str(document.get("filename", "")).upper()
        else 1,
        str(document.get("filename", "")),
    ),
)

if not regulations:
    st.warning(
        "No processed regulation documents found. "
        "Upload a regulation first from the Documents page."
    )
    st.stop()

st.subheader("Assessment Configuration")

selected_document_id = st.session_state.get("selected_document_id")
selected_index = 0

if selected_document_id is not None:
    for index, document in enumerate(regulations):
        if str(document["document_id"]) == str(selected_document_id):
            selected_index = index
            break
else:
    for index, document in enumerate(regulations):
        if "DPDP" in str(document.get("filename", "")).upper():
            selected_document_id = document["document_id"]
            selected_index = index
            break

selected_document = st.selectbox(
    "Select Regulation",
    regulations,
    index=selected_index,
    format_func=lambda doc: (
        f"{doc['filename']} (ID: {doc['document_id']})"
    )
)

DEFAULT_QUERIES = {
    "DPDP_Rules_2025_Rule_6.md": "Assess the organization's compliance with DPDP Rules 2025 Rule 6.",
    "GDPR_Article_32.md": "Assess the organization's technical and organizational measures under GDPR Article 32.",
    "ISO27001_2022_Access_Control.md": "Assess the organization's access-control implementation against ISO/IEC 27001:2022 Annex A.",
    "SOC2_2022_Security.md": "Assess the organization's security controls against the SOC 2 Trust Services Criteria.",
    "CERT_In_2022_Incident_Reporting.md": "Assess the organization's incident reporting and log-preservation readiness under CERT-In 2022.",
}

selected_filename = str(selected_document["filename"])
query = st.text_area(
    "Assessment Query",
    value=DEFAULT_QUERIES.get(
        selected_filename,
        "Assess the organization's compliance with the selected regulation.",
    ),
    help="Describe the compliance assessment you want to perform.",
)

st.caption(
    f"Selected regulation: {selected_filename} · Document ID: {selected_document['document_id']}"
)

is_markdown_demo = str(selected_document["filename"]).lower().endswith(".md")

if is_markdown_demo:
    st.info(
        "DPDP demo mode: requirements are loaded from structured Markdown. "
        "Rule 6 is represented through its atomic synthetic requirements."
    )

rule_number = 6
if not is_markdown_demo:
    rule_number = int(st.number_input(
        "Regulatory Rule Number",
        min_value=1,
        value=6,
        step=1,
    ))

st.info(
    "The assessment will start the existing LangGraph workflow. "
    "It may pause for human review before completion."
)

if st.button("Run Compliance Assessment", type="primary"):
    with st.spinner("Running compliance assessment..."):
        try:
            result = run_assessment(
                query=query,
                document_id=selected_document["document_id"],
                rule_number=int(rule_number)
            )

            # Retain assessment results for the Human Review page
            if "assessments" not in st.session_state:
                st.session_state.assessments = []

            st.session_state.assessments.append(result)

            st.success("Assessment workflow started successfully.")

            st.subheader("Assessment Result")

            status = result.get("status", "UNKNOWN")
            st.write(f"**Workflow Status:** {status}")

            if result.get("thread_id"):
                st.code(result["thread_id"], language=None)

            if status == "AWAITING_HUMAN_REVIEW":
                st.warning(
                    "The workflow is waiting for human review. "
                    "Open Human Review to approve the mappings or evidence findings."
                )
                st.page_link(
                    "pages/3_Human_Review.py",
                    label="Continue to Human Review",
                    icon="✅",
                )
            elif status == "COMPLETED":
                st.success("Assessment workflow completed.")

            with st.expander("View complete assessment response"):
                st.json(result)

        except Exception as error:
            st.error(f"Assessment failed: {error}")

st.divider()

st.subheader("Assessment History")

previous_assessments = st.session_state.get("assessments", [])

if previous_assessments:
    for assessment in reversed(previous_assessments):
        with st.container(border=True):
            st.write(
                f"**Thread ID:** {assessment.get('thread_id', 'N/A')}"
            )
            st.write(
                f"**Status:** {assessment.get('status', 'UNKNOWN')}"
            )
else:
    st.info("No assessments have been run in this session.")
