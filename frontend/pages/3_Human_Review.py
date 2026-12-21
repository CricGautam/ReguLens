import sys
import json
from pathlib import Path

import streamlit as st
from api_client import get_assessments, get_demo_personas, resume_assessment
from theme import apply_theme, render_sidebar

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

st.set_page_config(
    page_title="Human Review | ReguLens",
    page_icon="👤",
    layout="wide",
    initial_sidebar_state="expanded"
)

apply_theme()
render_sidebar()

st.title("Human Review")
st.caption("Review and resolve compliance assessment checkpoints.")

st.divider()

def submit_decision(thread_id, decision):
    """Resume the existing LangGraph workflow."""
    with st.spinner("Submitting review and resuming workflow..."):
        try:
            result = resume_assessment(thread_id, decision)

            # Update the latest assessment with the new workflow response
            st.session_state.latest_completed_response = result
            for index, item in enumerate(st.session_state.assessments):
                if item.get("thread_id") == thread_id:
                    st.session_state.assessments[index] = result
                    break

            st.success("Review submitted successfully.")
            st.rerun()

        except Exception as error:
            st.error(f"Review submission failed: {error}")


try:
    response = get_assessments()
    assessments = response.get("assessments", [])
    st.session_state.assessments = assessments
except Exception as error:
    st.error(f"Could not retrieve saved assessments: {error}")
    st.stop()

if not assessments:
    st.info("No assessment is available for review. Run an assessment first.")
    st.stop()

pending_assessments = [
    item for item in assessments
    if item.get("status") == "AWAITING_HUMAN_REVIEW"
]

if not pending_assessments:
    st.info("No pending human reviews found.")
    completed_assessments = [
        item for item in assessments
        if item.get("status") == "COMPLETED"
    ]
    if completed_assessments or st.session_state.get("latest_completed_response", {}).get("status") == "COMPLETED":
        st.success("A completed assessment report is ready to view.")
        st.page_link(
            "pages/4_Final_Report.py",
            label="Open Final Report",
            icon="📊",
        )
    st.stop()

assessment = pending_assessments[0]

thread_id = assessment.get("thread_id")
status = assessment.get("status")
review = assessment.get("review", {})

if status != "AWAITING_HUMAN_REVIEW" or not review:
    st.info(
        "There is no pending human review for the latest assessment."
    )
    st.write(f"**Latest workflow status:** {status}")
    st.stop()

review_type = review.get("review_type")

st.subheader("Pending Review")

st.write(f"**Review Type:** {review_type}")
st.write(f"**Thread ID:** {thread_id}")
st.info(review.get("message", "Review required."))


# --------------------------------------------------
# 1. MAPPING REVIEW
# --------------------------------------------------


if review_type == "MAPPING_REVIEW":

    st.subheader("Regulatory-to-Policy Mapping Review")

    mappings = review.get("requirement_policy_mappings", [])

    if not mappings:
        st.warning(
            "No requirement-level mappings were returned. "
            "Check the Policy Agent output."
        )
        st.stop()

    # Summary metrics
    total_requirements = len(mappings)
    total_matches = sum(
        len(item.get("policy_matches", []))
        for item in mappings
    )

    col1, col2 = st.columns(2)

    col1.metric("Regulatory Requirements", total_requirements)
    col2.metric("Retrieved Policy Matches", total_matches)

    st.divider()

    # Requirement-by-requirement mapping matrix
    st.subheader("Requirement Mapping Matrix")

    for index, mapping in enumerate(mappings, start=1):

        legal_reference = mapping.get(
            "legal_reference", "Reference unavailable"
        )

        requirement_text = mapping.get(
            "requirement_text", "Requirement text unavailable"
        )

        policy_matches = mapping.get("policy_matches", [])

        mapping_status = mapping.get("mapping_status", "UNKNOWN")
        mapping_confidence = mapping.get("mapping_confidence")

        with st.expander(
            f"{index}. {legal_reference} — "
            f"{len(policy_matches)} policy matches",
            expanded=index == 1
        ):

            if mapping_status == "MAPPED":
                st.success("Policy mapping: MAPPED" + (f" (confidence: {mapping_confidence:.2f})" if mapping_confidence is not None else ""))
            elif mapping_status == "LOW_CONFIDENCE":
                st.warning("Low-confidence policy mapping" + (f" (confidence: {mapping_confidence:.2f})" if mapping_confidence is not None else ""))
            else:
                st.error("Policy Gap detected — no sufficiently relevant policy match")

            if mapping.get("mapping_rationale"):
                src = mapping.get("rationale_source", "deterministic_fallback")
                badge = "AI Rationale (Ollama qwen3:4b)" if str(src).startswith("ollama") else "Borderline Review Note"
                st.info(f"**{badge}:** {mapping['mapping_rationale']}")

            st.markdown("**Regulatory obligation**")
            st.write(requirement_text)

            st.markdown("**Regulatory Source Traceability**")

            col1, col2 = st.columns(2)

            col1.write(
                f"**Requirement Code:** {mapping.get('requirement_code', 'Unavailable')}"
            )
            col2.write(
                f"**Database ID:** {mapping.get('database_id', 'Unavailable')}"
            )

            st.write(
                f"**Source Document:** {mapping.get('source_document', 'Unavailable')}"
            )
            st.write(
                f"**Document ID:** {mapping.get('source_document_id', 'Unavailable')}"
            )
            st.write(
                f"**Source Page:** {mapping.get('source_page', 'Unavailable')}"
            )

            policy_draft = mapping.get("policy_draft")
            if policy_draft:
                st.divider()
                st.markdown("**Proposed Policy Update — Not Approved**")
                st.write(policy_draft.get("title", "Policy update"))
                st.write(policy_draft.get("rationale", "Policy gap detected"))
                st.write(policy_draft.get("suggested_control_language", ""))
                st.caption(policy_draft.get("implementation_guidance", ""))

            st.divider()

            st.markdown("**Retrieved organizational policies**")

            if policy_matches:

                for match_index, match in enumerate(
                    policy_matches, start=1
                ):

                    source = match.get("source", "Source unavailable")
                    policy_text = match.get("text", "Text unavailable")

                    with st.container(border=True):

                        st.markdown(
                            f"**Policy Match {match_index}: {source}**"
                        )

                        st.write(policy_text)

                        # Display retrieval score only if provided
                        score = match.get("score")

                        if score is not None:
                            st.caption(
                                f"Retrieval score: {score}"
                            )

            else:
                st.warning(
                    "No relevant policy sections were retrieved "
                    "for this regulatory requirement."
                )

    st.divider()

    st.subheader("Analyst Decision")

    st.write(
        "Review the regulatory obligations and retrieved policy "
        "sections before approving or rejecting the mappings."
    )

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Approve Mappings",
            type="primary",
            use_container_width=True
        ):
            submit_decision(
                thread_id,
                {"action": "approve"}
            )

    with col2:
        if st.button(
            "Reject Mappings",
            use_container_width=True
        ):
            st.session_state.show_mapping_rejection = True

    if st.session_state.get("show_mapping_rejection", False):

        reason = st.text_area(
            "Reason for rejecting the mappings",
            key="mapping_rejection_reason"
        )

        if st.button("Submit Rejection"):

            if not reason.strip():
                st.error("A rejection reason is required.")

            else:
                st.session_state.show_mapping_rejection = False

                submit_decision(
                    thread_id,
                    {
                        "action": "reject",
                        "reason": reason.strip()
                    }
                )

# --------------------------------------------------
# 2. MAPPING CORRECTION
# --------------------------------------------------

elif review_type == "MAPPING_CORRECTION":

    st.subheader("Mapping Correction")

    st.warning(
        "The previous mapping was rejected. "
        "Submit the corrected policy matches to continue."
    )

    st.write("**Rejection reason:**")
    st.write(review.get("rejection_reason", "Not provided"))

    current_matches = review.get("current_policy_matches", [])

    st.write("**Current policy matches:**")
    st.json(current_matches)

    corrected_json = st.text_area(
        "Corrected policy matches (JSON list)",
        value=json.dumps(current_matches, indent=2),
        height=350
    )

    if st.button("Submit Corrected Mappings", type="primary"):
        try:
            corrected_matches = json.loads(corrected_json)

            if not isinstance(corrected_matches, list):
                st.error("The corrected policy matches must be a JSON list.")
            else:
                submit_decision(
                    thread_id,
                    {"policy_matches": corrected_matches}
                )

        except json.JSONDecodeError as error:
            st.error(f"Invalid JSON: {error}")


# --------------------------------------------------
# 3. FINDINGS REVIEW
# --------------------------------------------------


elif review_type == "FINDINGS_REVIEW":

    st.subheader("Evidence Assessment Workspace")

    policy_matches = review.get("policy_matches", [])
    evidence_findings = review.get("evidence_findings", [])

    if not evidence_findings:
        st.warning("No evidence findings were returned.")
        st.stop()

    st.caption(
        "Review supporting evidence, identify potential gaps, "
        "and validate the Evidence Agent's findings."
    )

    st.divider()

    # ---------------------------------------------
    # FINDING-BY-FINDING REVIEW
    # ---------------------------------------------

    for index, finding in enumerate(evidence_findings, start=1):

        legal_reference = finding.get(
            "legal_reference", "Reference unavailable"
        )

        control_id = finding.get(
            "control_id", "Control unavailable"
        )

        control_name = finding.get(
            "control_name", "Control name unavailable"
        )

        policy_document = finding.get(
            "policy_document", "Policy source unavailable"
        )

        evidence = finding.get("evidence_assessment", {})

        evidence_status = evidence.get(
            "status", "STATUS_UNAVAILABLE"
        )

        total_records = evidence.get("total_records", 0)

        missing_periods = evidence.get("missing_periods", [])

        finding_text = (
            evidence.get("finding")
            or finding.get("finding")
            or "Finding explanation unavailable."
        )

        st.markdown(f"### Finding {index}: {control_name}")

        # Finding status
        if evidence_status == "POTENTIAL_EVIDENCE_GAP":
            st.warning("Potential Evidence Gap")
        elif evidence_status:
            st.info(evidence_status.replace("_", " ").title())

        # Summary metrics
        col1, col2, col3 = st.columns(3)

        col1.metric("Control ID", control_id)
        col2.metric("Records Assessed", total_records)
        col3.metric("Missing Periods", len(missing_periods))

        # Regulatory and policy traceability
        with st.container(border=True):
            st.markdown("**Regulatory Reference**")
            st.write(legal_reference)

            st.markdown("**Regulatory Source Traceability**")

            st.write(f"Requirement Code: {finding.get('requirement_code', 'Unavailable')}")
            st.write(f"Source Document: {finding.get('source_document', 'Unavailable')}")
            st.write(f"Document ID: {finding.get('source_document_id', 'Unavailable')}")
            st.write(f"Source Page: {finding.get('source_page', 'Unavailable')}")

            st.markdown("**Associated Policy Document**")
            st.write(policy_document)

            st.markdown("**Control Name**")
            st.write(control_name)

        # Evidence timeline
        st.markdown("#### Evidence Period Review")

        if missing_periods:

            st.write(
                "The Evidence Agent identified the following "
                "periods without supporting evidence:"
            )

            for period in missing_periods:
                st.error(f"Missing evidence: {period}")

        else:
            st.success(
                "No missing review periods were reported "
                "by the Evidence Agent."
            )

        # Finding explanation
        st.markdown("#### System Finding")

        with st.container(border=True):
            st.write(finding_text)

        # Raw finding details
        with st.expander("Inspect complete evidence assessment"):
            st.json(finding)

        st.divider()

    # ---------------------------------------------
    # POLICY TRACEABILITY
    # ---------------------------------------------

    with st.expander("View policy mappings used in this assessment"):

        if policy_matches:
            for index, match in enumerate(policy_matches, start=1):

                with st.container(border=True):
                    st.markdown(
                        f"**Policy Match {index}: "
                        f"{match.get('source', 'Source unavailable')}**"
                    )
                    st.write(match.get("text", "Text unavailable"))
        else:
            st.info("No policy mappings were returned.")

    st.divider()

    # ---------------------------------------------
    # ANALYST DECISION
    # ---------------------------------------------

    st.subheader("Analyst Review Decision")

    st.write(
        "Validate whether the evidence findings accurately "
        "represent the available supporting records."
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button(
            "Approve Findings",
            type="primary",
            use_container_width=True
        ):
            submit_decision(
                thread_id,
                {"action": "approve"}
            )

    with col2:
        if st.button(
            "Reject & Request Investigation",
            use_container_width=True
        ):
            st.session_state.show_findings_rejection = True

    with col3:
        if st.button(
            "Assign Remediation",
            use_container_width=True
        ):
            st.session_state.show_remediation = True

    if st.session_state.get("show_remediation", False):
        try:
            personas = get_demo_personas().get("personas", [])
            owner_options = [p["name"] for p in personas if p.get("name")]
        except Exception:
            owner_options = []
        if owner_options:
            remediation_owner = st.selectbox("Remediation owner", owner_options)
        else:
            remediation_owner = st.text_input("Remediation owner")
        remediation_due_date = st.date_input("Due date")
        remediation_control_id = st.text_input(
            "Control ID",
            value=evidence_findings[0].get("control_id", "") if evidence_findings else ""
        )
        remediation_reason = st.text_area("Remediation rationale")

        if st.button("Submit Remediation", type="primary"):
            if not remediation_owner.strip() or not remediation_control_id.strip() or not remediation_reason.strip():
                st.error("Owner, control ID, and rationale are required.")
            else:
                submit_decision(thread_id, {
                    "action": "remediate",
                    "reason": remediation_reason.strip(),
                    "remediation_owner": remediation_owner.strip(),
                    "remediation_due_date": str(remediation_due_date),
                    "remediation_control_id": remediation_control_id.strip()
                })

    if st.session_state.get("show_findings_rejection", False):

        reason = st.text_area(
            "Explain why these findings should be investigated",
            key="findings_rejection_reason"
        )

        if st.button("Submit Rejection"):

            if not reason.strip():
                st.error("A rejection reason is required.")

            else:
                st.session_state.show_findings_rejection = False

                submit_decision(
                    thread_id,
                    {
                        "action": "reject",
                        "reason": reason.strip()
                    }
                )


# --------------------------------------------------
# 4. FINDINGS INVESTIGATION
# --------------------------------------------------

elif review_type == "FINDINGS_INVESTIGATION":

    st.subheader("Additional Evidence Submission")

    st.warning(
        "The previous evidence findings were rejected. "
        "Submit supporting evidence for independent reassessment."
    )

    st.write("**Rejection reason:**")
    st.write(review.get("rejection_reason", "Not provided"))

    with st.expander("Current evidence findings"):
        st.json(review.get("current_findings", []))

    evidence_document_id = st.number_input(
        "Supporting Evidence Document ID",
        min_value=1,
        step=1
    )

    control_id = st.text_input(
        "Control ID",
        placeholder="Example: NC-AC-003"
    )

    review_period = st.text_input(
        "Review Period",
        placeholder="Example: 2026-Q3"
    )

    if st.button("Submit Evidence for Investigation", type="primary"):
        if not control_id.strip() or not review_period.strip():
            st.error("Control ID and review period are required.")
        else:
            submit_decision(
                thread_id,
                {
                    "submitted_evidence_document_id": int(evidence_document_id),
                    "submitted_evidence_control_id": control_id.strip(),
                    "submitted_evidence_period": review_period.strip()
                }
            )


else:
    st.error(f"Unsupported review type: {review_type}")
