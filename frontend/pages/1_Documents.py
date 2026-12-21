import sys
from pathlib import Path

import streamlit as st

# Make the frontend folder available for imports
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import get_documents, process_document, upload_document
from theme import apply_theme, render_sidebar


st.set_page_config(
    page_title="Documents | ReguLens",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Apply the shared visual theme and sidebar
apply_theme()
render_sidebar()

st.title("Document Management")
st.caption("Upload and process regulatory and organizational documents.")

st.divider()

# Keep uploaded document records during this Streamlit session
if "uploaded_documents" not in st.session_state:
    st.session_state.uploaded_documents = []

upload_tab, existing_tab = st.tabs(["Upload New Document", "Select Existing Document"])

with upload_tab:
    st.subheader("Upload a document")

    uploaded_file = st.file_uploader(
        "Choose a PDF, Markdown, or CSV file",
        type=["pdf", "md", "csv"],
        help="Upload a regulation, policy, audit report, or evidence document.",
        key="document_ingestion_upload",
    )

    doc_type_choice = st.selectbox(
        "Document Category",
        ["Auto-detect", "internal_policy", "regulation", "audit_evidence", "contract", "risk_record"],
        help="Leave as Auto-detect or explicitly choose the document category.",
        key="upload_doc_type_choice",
    )

    if uploaded_file is not None:
        st.info(f"Selected file: {uploaded_file.name}")

        if st.button("Upload and Process", type="primary", key="upload_and_process"):
            with st.spinner("Uploading and processing document..."):
                try:
                    meta = (
                        {"document_type_override": doc_type_choice}
                        if doc_type_choice != "Auto-detect"
                        else None
                    )
                    result = upload_document(uploaded_file, metadata=meta)

                    st.session_state.uploaded_documents.append(result)
                    st.session_state.selected_document_id = result["document_id"]
                    st.session_state.selected_document_name = result["filename"]
                    st.session_state.selected_document_type = result["document_type"]

                    st.success("Document uploaded and processed successfully.")

                    col1, col2, col3 = st.columns(3)
                    col1.metric("Document ID", result["document_id"])
                    col2.metric("Document Type", result["document_type"])
                    col3.metric("Status", result["processing_status"])

                    if result["document_type"] == "regulation":
                        st.switch_page("pages/2_Assessments.py")
                    else:
                        st.info("Document processed. Select it later for a suitable compliance workflow.")

                    with st.expander("View processing details"):
                        st.json(result)

                except Exception as error:
                    st.error(f"Upload failed: {error}")

with existing_tab:
    st.subheader("Select from stored documents")

    try:
        stored_documents = get_documents(limit=500)
    except Exception as error:
        stored_documents = []
        st.error(f"Unable to load stored documents: {error}")

    stored_documents = [
        document for document in stored_documents
        if isinstance(document, dict) and document.get("id") is not None
    ]

    if not stored_documents:
        st.info("No stored documents are available.")
    else:
        selected_document = st.selectbox(
            "Stored Document",
            stored_documents,
            format_func=lambda document: (
                f"{document['filename']} — {document['document_type'] or 'unclassified'} "
                f"(ID {document['id']}, {document['processing_status']})"
            ),
            key="existing_document_selection",
        )

        col1, col2, col3 = st.columns(3)
        col1.write(f"**Document ID:** {selected_document['id']}")
        col2.write(f"**Type:** {selected_document['document_type'] or 'Unclassified'}")
        col3.write(f"**Status:** {selected_document['processing_status'].upper()}")

        action_label = (
            "Continue to Assessment"
            if selected_document["processing_status"] == "processed"
            else "Process and Continue"
        )

        if st.button(action_label, type="primary", key="existing_document_action"):
            result = selected_document

            if selected_document["processing_status"] != "processed":
                with st.spinner("Processing selected document..."):
                    try:
                        result = process_document(selected_document["id"])
                        st.success("Stored document processed successfully.")
                    except Exception as error:
                        st.error(f"Processing failed: {error}")
                        st.stop()

            if result.get("document_type") not in {"regulation", None}:
                st.warning("The selected document is not classified as a regulation.")

            st.session_state.selected_document_id = selected_document["id"]
            st.session_state.selected_document_name = selected_document["filename"]
            st.session_state.selected_document_type = result.get("document_type") or selected_document["document_type"]

            st.switch_page("pages/2_Assessments.py")

st.divider()

st.subheader("Uploaded Documents")
documents = st.session_state.uploaded_documents

if documents:
    for document in reversed(documents):
        with st.container(border=True):
            col1, col2 = st.columns([3, 1])

            with col1:
                st.markdown(f"**{document['filename']}**")
                st.caption(
                    f"Document ID: {document['document_id']} | "
                    f"Type: {document['document_type']}"
                )

            with col2:
                st.write(document["processing_status"].upper())
else:
    st.info("No documents uploaded in this session yet.")
