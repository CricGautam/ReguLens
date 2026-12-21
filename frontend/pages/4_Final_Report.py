import sys
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import download_assessment_report, get_assessments, get_audit_trail, get_latest_reports
from theme import apply_theme, render_sidebar


st.set_page_config(
    page_title="Final Report | ReguLens",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Apply the shared theme
apply_theme()
render_sidebar()


# --------------------------------------------------
# 1. RETRIEVE LATEST COMPLETED ASSESSMENT
# --------------------------------------------------

st.title("ReguLens | Compliance Intelligence")
st.caption("Latest completed assessment report per regulation.")

try:
    saved_reports = get_latest_reports().get("reports", [])
except Exception:
    saved_reports = []

if saved_reports:
    selected_tid = st.session_state.get("selected_report_thread_id")
    if selected_tid and not any(r.get("thread_id") == selected_tid for r in saved_reports):
        selected_tid = None
        st.session_state.pop("selected_report_thread_id", None)

    if not selected_tid:
        st.subheader("Saved Regulation Reports")
        for item in saved_reports:
            tid = item.get("thread_id")
            reg_name = item.get("regulation_name", "Regulation")
            gaps = int(item.get("total_gaps") or 0)
            risky = int(item.get("risky_gaps") or 0)
            actor = item.get("responsible_actor") or "System"
            role = item.get("responsible_role") or "Reviewer"
            created = item.get("created_at") or ""

            report_data = item.get("report") or {}
            summary_data = report_data.get("summary") or {}
            total_reqs = int(summary_data.get("total_requirements") or len(report_data.get("regulatory_requirements", [])))
            high_risks = int(
                summary_data.get("high_risk_items")
                or len([r for r in report_data.get("risk_scores", []) if r.get("severity") == "HIGH"])
            )

            if high_risks > 0 or risky >= 3:
                posture_badge = "🔴 Needs Attention"
            elif gaps > 0 or risky > 0:
                posture_badge = "🟠 Gaps Found"
            else:
                posture_badge = "🟢 No Gaps"

            with st.container(border=True):
                c_info, c_btn = st.columns([4.2, 1])
                with c_info:
                    st.markdown(
                        f"**{reg_name}** · {posture_badge} · `COMPLETED`  \n"
                        f"**Requirements:** {total_reqs} · **Gaps:** {gaps} · "
                        f"**Risky Gaps:** {risky} ({high_risks} High) · "
                        f"**Responsible:** {actor} ({role})"
                    )
                    st.caption(f"Thread: {tid} · Completed: {created}")
                with c_btn:
                    if st.button(
                        "Open Report",
                        key=f"open-report-{tid}",
                        type="primary",
                        use_container_width=True,
                    ):
                        st.session_state.selected_report_thread_id = tid
                        st.rerun()
        st.stop()

    selected_saved = next(r for r in saved_reports if r.get("thread_id") == selected_tid)
    if st.button("← Back to Saved Reports", key="back-to-saved-reports"):
        st.session_state.pop("selected_report_thread_id", None)
        st.rerun()

    assessment = {
        "thread_id": selected_saved["thread_id"],
        "status": "COMPLETED",
        "report": selected_saved["report"],
    }
    st.divider()
else:
    assessments = st.session_state.get("assessments", [])

    if not assessments:
        try:
            assessments = get_assessments().get("assessments", [])
            st.session_state.assessments = assessments
        except Exception:
            assessments = []

    if not assessments:
        st.info("No completed regulation reports saved yet. Run an assessment and complete Human Review to generate one.")
        st.page_link("pages/2_Assessments.py", label="Go to Impact Assessments", icon="📋")
        st.stop()

    completed_assessments = [
        item for item in assessments
        if item.get("status") == "COMPLETED"
    ]
    assessment = completed_assessments[-1] if completed_assessments else assessments[-1]

    latest_response = st.session_state.get(
        "latest_completed_response", {}
    )

    if latest_response.get("status") == "COMPLETED":
        assessment = latest_response

    if assessment.get("status") != "COMPLETED":
        st.warning("The latest assessment has not completed yet.")
        st.write("Workflow status:", assessment.get("status", "Unknown"))
        st.stop()


# --------------------------------------------------
# 2. RETRIEVE REPORT DATA
# --------------------------------------------------

report = assessment.get("report", {})

if "draft_report" in report:
    report = report["draft_report"]

if not report:
    st.error("No report returned by the Reporting Agent.")
    st.stop()

summary = report.get("summary", {
    "total_requirements": report.get("total_requirements", 0),
    "retrieved_policy_sections": report.get(
        "retrieved_policy_sections", 0
    ),
    "evidence_assessments": report.get("evidence_assessments", 0),
    "unassessed_requirements": report.get(
        "unassessed_requirements", []
    )
})

requirements = report.get("regulatory_requirements", [])
mappings = report.get("requirement_policy_mappings", [])
findings = report.get(
    "evidence_findings",
    report.get("findings", [])
)

policy_gaps = report.get("policy_gaps", [])
risk_scores = report.get("risk_scores", [])
remediation_actions = report.get("remediation_actions", [])

unassessed = summary.get("unassessed_requirements", [])

total_requirements = summary.get(
    "total_requirements", len(requirements)
)

if not total_requirements and requirements:
    total_requirements = len(requirements)

unassessed_count = len(unassessed)
assessed_count = max(total_requirements - unassessed_count, 0)


# --------------------------------------------------
# 3. EXECUTIVE DASHBOARD
# --------------------------------------------------

st.success("Assessment completed — draft report available.")

executive_narrative = report.get("executive_narrative")
if executive_narrative:
    narrative_source = report.get("narrative_source", "deterministic_fallback")
    badge = "AI-Generated (Ollama qwen3:4b)" if str(narrative_source).startswith("ollama") else "Deterministic Summary"
    with st.container(border=True):
        st.markdown(f"**Executive Narrative** · `{badge}`")
        st.write(executive_narrative)

col1, col2 = st.columns([3, 1])

with col1:
    st.markdown("### Assessment Overview")
    st.write(
        report.get("assessment_query", "Assessment query unavailable.")
    )

with col2:
    st.markdown("### Report Status")
    st.info(report.get("report_status", "Not provided"))

thread_id = assessment.get("thread_id")
if thread_id:
    dl_col1, dl_col2, _ = st.columns([1, 1, 4])
    with dl_col1:
        try:
            pdf_bytes = download_assessment_report(thread_id, "pdf")
            st.download_button(
                "Download PDF",
                data=pdf_bytes,
                file_name=f"regulens_report_{thread_id}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        except Exception:
            st.caption("PDF export unavailable")
    with dl_col2:
        try:
            json_bytes = download_assessment_report(thread_id, "json")
            st.download_button(
                "Download JSON",
                data=json_bytes,
                file_name=f"regulens_report_{thread_id}.json",
                mime="application/json",
                use_container_width=True,
            )
        except Exception:
            st.caption("JSON export unavailable")

st.divider()

st.subheader("Executive Summary")

metric1, metric2, metric3, metric4, metric5 = st.columns(5)

metric1.metric(
    "Regulatory Requirements",
    total_requirements
)

metric2.metric(
    "Policy Sections Retrieved",
    summary.get("retrieved_policy_sections", len(
        report.get("policy_matches", [])
    ))
)

metric3.metric(
    "Evidence Assessments",
    summary.get("evidence_assessments", len(findings))
)

metric4.metric(
    "Unassessed Requirements",
    unassessed_count
)

metric5.metric(
    "Policy Gaps Identified",
    len(policy_gaps)
)

st.divider()

# Requirement assessment overview
st.subheader("Requirement Assessment Overview")

if total_requirements > 0:

    chart_data = pd.DataFrame({
        "Assessment Status": ["Assessed", "Unassessed"],
        "Requirements": [assessed_count, unassessed_count]
    })

    chart_col, details_col = st.columns([2, 1])

    with chart_col:
        st.bar_chart(
            chart_data,
            x="Assessment Status",
            y="Requirements",
            color="#3182CE"
        )

    with details_col:
        st.markdown("**Assessment Breakdown**")
        st.write(f"Total requirements: **{total_requirements}**")
        st.write(f"Assessed: **{assessed_count}**")
        st.write(f"Unassessed: **{unassessed_count}**")

        st.caption(
            "Assessed means the requirement received an evidence "
            "assessment in this report. It does not mean compliant."
        )

    vis_col1, vis_col2 = st.columns(2)

    with vis_col1:
        if mappings:
            st.markdown("**Policy Mapping Confidence by Requirement**")
            mapping_rows = [
                {
                    "Requirement": str(m.get("legal_reference") or m.get("requirement_code") or "Unknown")[:42],
                    "Confidence": float(m.get("mapping_confidence") or 0.0),
                    "Status": str(m.get("mapping_status") or "POLICY_GAP"),
                }
                for m in mappings
            ]
            map_df = pd.DataFrame(mapping_rows)
            color_scale = alt.Scale(
                domain=["MAPPED", "LOW_CONFIDENCE", "POLICY_GAP"],
                range=["#16A34A", "#D97706", "#DC2626"],
            )
            bars = (
                alt.Chart(map_df)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(
                    x=alt.X("Confidence:Q", scale=alt.Scale(domain=[0, 1]), title="Retrieval Confidence"),
                    y=alt.Y("Requirement:N", sort="-x", title=None),
                    color=alt.Color("Status:N", scale=color_scale, legend=alt.Legend(orient="bottom", title=None)),
                    tooltip=["Requirement", "Status", alt.Tooltip("Confidence:Q", format=".2f")],
                )
            )
            threshold_rule = (
                alt.Chart(pd.DataFrame({"x": [0.55]}))
                .mark_rule(color="#14283F", strokeDash=[4, 4], strokeWidth=1.5)
                .encode(x="x:Q")
            )
            st.altair_chart((bars + threshold_rule).properties(height=max(180, len(map_df) * 32)), use_container_width=True)
            st.caption("Dashed line marks the 0.55 automatic policy-mapping threshold.")

    with vis_col2:
        if findings:
            st.markdown("**Evidence Findings Breakdown**")
            finding_counts = {}
            for f in findings:
                st_label = str(f.get("evidence_assessment", {}).get("status") or "NO_EVIDENCE")
                finding_counts[st_label] = finding_counts.get(st_label, 0) + 1
            ev_df = pd.DataFrame([
                {"Status": k.replace("_", " ").title(), "RawStatus": k, "Controls": v}
                for k, v in finding_counts.items()
            ])
            ev_scale = alt.Scale(
                domain=["NO_GAP_IDENTIFIED", "POTENTIAL_EVIDENCE_GAP", "NO_EVIDENCE", "INSUFFICIENT_EVIDENCE"],
                range=["#16A34A", "#D97706", "#DC2626", "#EA580C"],
            )
            ev_chart = (
                alt.Chart(ev_df)
                .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                .encode(
                    x=alt.X("Status:N", axis=alt.Axis(labelAngle=-15), title=None),
                    y=alt.Y("Controls:Q", title="Control Findings"),
                    color=alt.Color("RawStatus:N", scale=ev_scale, legend=None),
                    tooltip=["Status", "Controls"],
                )
                .properties(height=220)
            )
            st.altair_chart(ev_chart, use_container_width=True)
            st.caption("Shows how many assessed controls have complete evidence vs. gaps.")

else:
    st.info("Requirement assessment counts are unavailable.")

st.divider()


# --------------------------------------------------
# 4. REGULATORY REQUIREMENTS
# --------------------------------------------------

st.header("1. Regulatory Requirements")

if requirements:

    for index, requirement in enumerate(requirements, start=1):

        legal_reference = requirement.get(
            "legal_reference", "Reference unavailable"
        )

        requirement_text = requirement.get(
            "requirement_text", "Requirement text unavailable"
        )

        with st.expander(f"{index}. {legal_reference}"):

            st.markdown("**Regulatory Obligation**")
            st.write(requirement_text)

            st.markdown("**Source Details**")
            st.json(requirement)

else:
    st.info("No regulatory requirements were included in the report.")

st.divider()


# --------------------------------------------------
# 5. REQUIREMENT-TO-POLICY MAPPING
# --------------------------------------------------

st.header("2. Requirement-to-Policy Mapping")

st.caption(
    "Retrieved policy sections are supporting references, "
    "not independent proof of compliance."
)

if mappings:

    for index, mapping in enumerate(mappings, start=1):

        legal_reference = mapping.get(
            "legal_reference", "Reference unavailable"
        )

        requirement_text = mapping.get(
            "requirement_text", "Requirement text unavailable"
        )

        policy_matches = mapping.get("policy_matches", [])

        with st.expander(
            f"{index}. {legal_reference} — "
            f"{len(policy_matches)} policy sections"
        ):

            st.markdown("**Regulatory Obligation**")
            st.write(requirement_text)

            st.markdown("**Regulatory Source**")
            st.write(
                f"Document: {mapping.get('source_document', 'Unavailable')}"
            )
            st.write(
                f"Source Page: {mapping.get('source_page', 'Unavailable')}"
            )
            st.write(
                f"Document ID: {mapping.get('source_document_id', 'Unavailable')}"
            )

            if mapping.get("mapping_rationale"):
                src = mapping.get("rationale_source", "deterministic_fallback")
                badge = "AI Rationale (Ollama qwen3:4b)" if str(src).startswith("ollama") else "Borderline Review Note"
                st.info(f"**{badge}:** {mapping['mapping_rationale']}")

            if policy_matches:

                for match_index, match in enumerate(
                    policy_matches, start=1
                ):

                    with st.container(border=True):

                        retrieval_type = match.get("retrieval_type", "hybrid_rrf")
                        provenance_label = (
                            "Hybrid RAG (RRF)"
                            if retrieval_type == "hybrid_rrf"
                            else "Synthetic Mapping Fallback"
                            if retrieval_type == "synthetic_mapping_fallback"
                            else retrieval_type
                        )
                        conf_val = match.get("confidence")
                        conf_str = f" · Confidence: {float(conf_val):.2f}" if conf_val is not None else ""

                        st.markdown(
                            f"**Policy Match {match_index}: "
                            f"{match.get('source', 'Source unavailable')}** "
                            f"`{provenance_label}`"
                        )

                        st.write(
                            match.get("text", "Text unavailable")
                        )

                        st.caption(
                            f"Control: {match.get('control_id') or 'N/A'}{conf_str}"
                        )

            else:
                st.warning(
                    "No policy sections retrieved for this requirement."
                )

else:
    st.info("No requirement-specific policy mappings were returned.")

st.divider()


# --------------------------------------------------
# 6. EVIDENCE FINDINGS
# --------------------------------------------------

st.header("3. Evidence Assessment Findings")

if findings:

    for index, finding in enumerate(findings, start=1):

        legal_reference = finding.get(
            "legal_reference", "Reference unavailable"
        )

        control_id = finding.get(
            "control_id", "Control unavailable"
        )

        control_name = finding.get(
            "control_name", "Control name unavailable"
        )

        evidence = finding.get("evidence_assessment", {})

        evidence_status = evidence.get(
            "status", "Status unavailable"
        )

        missing_periods = evidence.get("missing_periods", [])

        finding_text = evidence.get(
            "finding",
            finding.get("finding", "No explanation provided.")
        )

        with st.expander(
            f"Finding {index}: {control_id} — {legal_reference}"
        ):

            col1, col2 = st.columns(2)

            col1.metric("Control ID", control_id)
            col2.metric(
                "Evidence Status",
                evidence_status.replace("_", " ").title()
            )

            st.markdown("**Control Name**")
            st.write(control_name)

            st.markdown("**Regulatory Reference**")
            st.write(legal_reference)

            st.markdown("**Regulatory Source**")
            st.write(
                f"Document: {finding.get('source_document', 'Unavailable')}"
            )
            st.write(
                f"Source Page: {finding.get('source_page', 'Unavailable')}"
            )
            st.write(
                f"Document ID: {finding.get('source_document_id', 'Unavailable')}"
            )

            st.markdown("**Finding Explanation**")
            st.write(finding_text)

            st.markdown("**Missing Evidence Periods**")

            if missing_periods:
                for period in missing_periods:
                    st.warning(f"Missing evidence: {period}")
            else:
                st.info("No missing periods were reported.")

            with st.expander("Inspect complete finding data"):
                st.json(finding)

else:
    st.info("No evidence findings were returned.")

st.divider()


# --------------------------------------------------
# 7. UNASSESSED REQUIREMENTS
# --------------------------------------------------

st.header("4. Unassessed Requirements")

if unassessed:

    st.warning(
        "These requirements did not receive an evidence assessment."
    )

    for reference in unassessed:
        st.write(f"- {reference}")

    st.caption(
        "Unassessed does not mean noncompliant."
    )

else:
    st.success("No unassessed requirements were listed.")

st.divider()


# --------------------------------------------------
# 8. ASSESSMENT CONCLUSION
# --------------------------------------------------

st.header("5. Assessment Conclusion")

st.info(
    report.get(
        "conclusion",
        "No conclusion was provided by the Reporting Agent."
    )
)

st.divider()


# --------------------------------------------------
# 9. COMPLETE REPORT DATA
# --------------------------------------------------

st.header("6. Report Traceability")

with st.expander("Inspect complete report JSON"):
    st.json(report)

st.caption(
    "ReguLens | Enterprise Regulatory Compliance Intelligence"
)

st.divider()

audit_tid = assessment.get("thread_id")
trail = {}
if audit_tid:
    try:
        trail = get_audit_trail(audit_tid)
    except Exception:
        trail = {}

closed_controls = {
    rem.get("control_id")
    for rem in trail.get("remediation_events", [])
    if rem.get("status") == "CLOSED" and rem.get("control_id")
}

st.subheader("Policy Coverage and Risk")

if risk_scores:
    st.markdown("**Inherent vs. Residual Risk Priority (Impact × Likelihood)**")
    risk_rows = []
    for r in risk_scores:
        ctrl = r.get("control_id", "N/A")
        inherent_score = int(r.get("score", 0))
        is_mitigated = ctrl in closed_controls
        residual_score = max(1, round(inherent_score * 0.4)) if is_mitigated else inherent_score
        residual_sev = (
            "LOW" if residual_score < 9 else
            "MEDIUM" if residual_score < 16 else
            "HIGH"
        )
        risk_rows.append({
            "Control": f"{ctrl} — {str(r.get('legal_reference', ''))[:28]}",
            "Inherent Score": inherent_score,
            "Residual Score": residual_score,
            "Severity": residual_sev if is_mitigated else str(r.get("severity", "MEDIUM")),
            "Likelihood": int(r.get("likelihood", 0)),
            "Impact": int(r.get("impact", 0)),
            "ML Severity": str(r.get("ml_severity", "N/A")),
            "Mitigated": "Yes (Remediation Closed)" if is_mitigated else "No",
            "Rationale": str(r.get("rationale", "")),
        })

    risk_df = pd.DataFrame(risk_rows)
    risk_scale = alt.Scale(
        domain=["HIGH", "MEDIUM", "LOW"],
        range=["#DC2626", "#D97706", "#16A34A"],
    )
    risk_chart = (
        alt.Chart(risk_df)
        .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
        .encode(
            x=alt.X("Residual Score:Q", scale=alt.Scale(domain=[0, 25]), title="Residual Risk Score (max 25)"),
            y=alt.Y("Control:N", sort="-x", title=None),
            color=alt.Color("Severity:N", scale=risk_scale, legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Control", "Severity", "Inherent Score", "Residual Score", "Mitigated", "ML Severity", "Rationale"],
        )
        .properties(height=max(140, len(risk_df) * 42))
    )
    st.altair_chart(risk_chart, use_container_width=True)

policy_col, risk_col = st.columns(2)

with policy_col:
    st.markdown("**Policy Gaps and Low-Confidence Mappings**")
    if policy_gaps:
        for gap in policy_gaps:
            with st.container(border=True):
                st.write(f"**{gap.get('legal_reference', 'Requirement unavailable')}**")
                st.warning(gap.get("mapping_status", "POLICY_GAP").replace("_", " ").title())
                draft = gap.get("policy_draft", {})
                if draft:
                    st.write(draft.get("suggested_control_language", "No policy draft available."))
                    st.caption("PROPOSED — NOT APPROVED POLICY DRAFT")
    else:
        st.success("No policy gaps or low-confidence mappings were detected.")

with risk_col:
    st.markdown("**Unresolved Risk Scores**")
    st.caption(
        "Preliminary synthetic assessment — not a legal or audit conclusion."
    )
    if risk_scores:
        for risk in risk_scores:
            ctrl = risk.get("control_id", "Control unavailable")
            inherent_score = int(risk.get("score", 0))
            is_mitigated = ctrl in closed_controls
            residual_score = max(1, round(inherent_score * 0.4)) if is_mitigated else inherent_score
            residual_sev = (
                "LOW" if residual_score < 9 else
                "MEDIUM" if residual_score < 16 else
                "HIGH"
            )
            display_sev = residual_sev if is_mitigated else risk.get("severity", "UNKNOWN")
            delta_text = f"-{inherent_score - residual_score} after remediation" if is_mitigated else None
            st.metric(
                f"{display_sev} — {ctrl}",
                residual_score,
                delta=delta_text,
                delta_color="normal" if is_mitigated else "off",
            )
            st.caption(
                f"Inherent: {inherent_score} ({risk.get('severity', 'UNKNOWN')}) · "
                f"{risk.get('rationale', 'Risk rationale unavailable')}"
            )
            ml_severity = risk.get("ml_severity")
            ml_confidence = risk.get("ml_confidence")
            if ml_severity:
                confidence_text = (
                    f"{float(ml_confidence):.1%}" if ml_confidence is not None
                    else "not available"
                )
                st.caption(
                    f"ML severity: {ml_severity} · Confidence: {confidence_text} · "
                    f"Model: {risk.get('risk_model', 'unknown')}"
                )
    else:
        st.info("No unresolved risk items were calculated.")

if remediation_actions:
    st.subheader("Remediation Actions")
    for remediation in remediation_actions:
        with st.container(border=True):
            st.write(f"**Owner:** {remediation.get('owner', 'Unassigned')}")
            st.write(f"**Due date:** {remediation.get('due_date', 'Not set')}")
            st.write(f"**Control:** {remediation.get('control_id', 'Unavailable')}")
            st.write(f"**Status:** {remediation.get('status', 'OPEN')}")

st.divider()

st.subheader("Reviewer Sign-Off & Audit Trail")
if audit_tid:
    decisions = trail.get("review_decisions", [])
    draft_events = trail.get("policy_draft_actions", [])
    rem_events = trail.get("remediation_events", [])

    if decisions:
        dec_df = pd.DataFrame([
            {
                "Checkpoint": d.get("review_type", "N/A"),
                "Action": str(d.get("action", "")).upper(),
                "Reviewer": d.get("actor_email") or "System",
                "Role": d.get("actor_role") or "N/A",
                "Rationale": d.get("reason") or "—",
                "Timestamp": d.get("created_at") or "",
            }
            for d in decisions
        ])
        st.dataframe(dec_df, use_container_width=True, hide_index=True)
    else:
        st.info("No human-review sign-off events recorded for this thread.")

    if draft_events:
        st.markdown("**Policy Draft Governance Events**")
        st.dataframe(pd.DataFrame(draft_events), use_container_width=True, hide_index=True)

    if rem_events:
        st.markdown("**Remediation Audit Events**")
        st.dataframe(pd.DataFrame(rem_events), use_container_width=True, hide_index=True)
else:
    st.info("Audit trail unavailable for this report.")
