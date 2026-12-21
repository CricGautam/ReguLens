from datetime import datetime, timezone
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)


def _text(value, fallback="Not provided"):
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def _safe(value):
    return _text(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_assessment_pdf(thread_id, report, audit_trail=None):
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title="ReguLens Compliance Assessment Report",
        author="ReguLens",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#17365D"),
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#17365D"),
        spaceBefore=10,
        spaceAfter=6,
    )
    subheading_style = ParagraphStyle(
        "SubHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#244A70"),
        spaceBefore=7,
        spaceAfter=4,
    )

    story = []
    story.append(Paragraph("ReguLens Compliance Assessment Report", title_style))
    story.append(Paragraph("Enterprise Regulatory Compliance Intelligence", styles["Normal"]))
    story.append(Spacer(1, 5 * mm))

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    summary = report.get("summary", {})
    requirements = report.get("regulatory_requirements", [])
    mappings = report.get("requirement_policy_mappings", [])
    findings = report.get("evidence_findings", report.get("findings", []))
    risks = report.get("risk_scores", [])
    remediations = report.get("remediation_actions", [])
    policy_gaps = report.get("policy_gaps", [])

    metadata = [
        ["Assessment thread", _safe(thread_id)],
        ["Generated at", generated_at],
        ["Report status", _safe(report.get("report_status", "Draft"))],
        ["Assessment query", _safe(report.get("assessment_query", ""))],
    ]
    metadata_table = Table(metadata, colWidths=[42 * mm, 126 * mm])
    metadata_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF1F8")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#243B53")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B8C7D9")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(metadata_table)

    story.append(Paragraph("1. Executive Summary", heading_style))
    executive_narrative = report.get("executive_narrative")
    if executive_narrative:
        story.append(Paragraph(_safe(executive_narrative), styles["Normal"]))
        narrative_src = report.get("narrative_source") or "deterministic_fallback"
        story.append(Paragraph(f"<i>Narrative source: {_safe(narrative_src)}</i>", styles["Normal"]))
        story.append(Spacer(1, 3 * mm))
    unassessed = summary.get("unassessed_requirements", [])
    if isinstance(unassessed, int):
        unassessed_count = unassessed
        unassessed = []
    else:
        unassessed_count = len(unassessed)

    metrics = [
        ["Regulatory requirements", str(summary.get("total_requirements", len(requirements)))],
        ["Policy sections retrieved", str(summary.get("retrieved_policy_sections", len(report.get("policy_matches", []))))],
        ["Evidence assessments", str(summary.get("evidence_assessments", len(findings)))],
        ["Policy gaps", str(summary.get("policy_gaps", len(policy_gaps)))],
        ["High-risk items", str(summary.get("high_risk_items", len([r for r in risks if r.get("severity") == "HIGH"])))],
        ["Unassessed requirements", str(unassessed_count)],
    ]
    metrics_table = Table(metrics, colWidths=[63 * mm, 105 * mm])
    metrics_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#C7D3DF")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F3F6FA")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(metrics_table)

    story.append(Paragraph("Assessment Scope and Conclusion", subheading_style))
    story.append(Paragraph(_safe(report.get("conclusion", "No conclusion was provided.")), styles["Normal"]))

    story.append(Paragraph("2. Regulatory Requirements and Source Traceability", heading_style))
    if requirements:
        for index, requirement in enumerate(requirements, 1):
            story.append(Paragraph(f"{index}. {_safe(requirement.get('legal_reference'))}", subheading_style))
            story.append(Paragraph(_safe(requirement.get("requirement_text")), styles["Normal"]))
            source_text = (
                f"Source document: {_safe(requirement.get('source_document'))}<br/>"
                f"Source page: {_safe(requirement.get('source_page'))}<br/>"
                f"Document ID: {_safe(requirement.get('source_document_id'))}<br/>"
                f"Requirement code: {_safe(requirement.get('requirement_code'))}"
            )
            story.append(Paragraph(source_text, styles["Normal"]))
    else:
        story.append(Paragraph("No regulatory requirements were included in the report.", styles["Normal"]))

    story.append(PageBreak())
    story.append(Paragraph("3. Policy Mapping Analysis", heading_style))
    if mappings:
        for index, mapping in enumerate(mappings, 1):
            story.append(Paragraph(f"{index}. {_safe(mapping.get('legal_reference'))}", subheading_style))
            story.append(Paragraph(_safe(mapping.get("requirement_text")), styles["Normal"]))
            mapping_status = _safe(mapping.get("mapping_status", "UNKNOWN"))
            confidence = mapping.get("mapping_confidence")
            confidence_text = "Not provided" if confidence is None else f"{float(confidence):.2f}"
            story.append(Paragraph(
                f"Mapping status: {mapping_status}<br/>Mapping confidence: {confidence_text}<br/>"
                f"Source document: {_safe(mapping.get('source_document'))}<br/>"
                f"Source page: {_safe(mapping.get('source_page'))}",
                styles["Normal"],
            ))

            policy_matches = mapping.get("policy_matches", [])
            if policy_matches:
                story.append(Paragraph("Retrieved policy sections", subheading_style))
                for match in policy_matches:
                    story.append(Paragraph(
                        f"Source: {_safe(match.get('source'))}<br/>"
                        f"{_safe(match.get('text'))}",
                        styles["Normal"],
                    ))
                    story.append(Spacer(1, 2 * mm))
            else:
                story.append(Paragraph("No sufficiently relevant policy section was retrieved.", styles["Normal"]))

            draft = mapping.get("policy_draft")
            if draft:
                story.append(Paragraph("Proposed Policy Draft — Not Approved", subheading_style))
                story.append(Paragraph(_safe(draft.get("title")), styles["Normal"]))
                story.append(Paragraph(_safe(draft.get("rationale")), styles["Normal"]))
                story.append(Paragraph(_safe(draft.get("suggested_control_language")), styles["Normal"]))
    else:
        story.append(Paragraph("No requirement-specific policy mappings were returned.", styles["Normal"]))

    story.append(PageBreak())
    story.append(Paragraph("4. Evidence Findings", heading_style))
    if findings:
        for index, finding in enumerate(findings, 1):
            evidence = finding.get("evidence_assessment", {})
            story.append(Paragraph(
                f"Finding {index}: {_safe(finding.get('control_id'))} — {_safe(finding.get('legal_reference'))}",
                subheading_style,
            ))
            finding_table = [
                ["Control", _safe(finding.get("control_name"))],
                ["Evidence status", _safe(evidence.get("status", "Status unavailable"))],
                ["Finding", _safe(evidence.get("finding", finding.get("finding")))],
                ["Missing periods", _safe(", ".join(evidence.get("missing_periods", [])) if evidence.get("missing_periods") else "None reported")],
                ["Evidence source", _safe(finding.get("source_document", "Not provided"))],
                ["Source page", _safe(finding.get("source_page", "Not provided"))],
            ]
            submitted = finding.get("submitted_evidence_assessment")
            if submitted:
                finding_table.extend([
                    ["Submitted evidence status", _safe(submitted.get("status"))],
                    ["Verified checks", _safe(", ".join(submitted.get("verified_checks", [])) if submitted.get("verified_checks") else "None")],
                    ["Missing checks", _safe(", ".join(submitted.get("missing_checks", [])) if submitted.get("missing_checks") else "None")],
                ])

            table = Table(finding_table, colWidths=[42 * mm, 126 * mm])
            table.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#C7D3DF")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F3F6FA")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(table)
            story.append(Spacer(1, 3 * mm))
    else:
        story.append(Paragraph("No evidence findings were returned.", styles["Normal"]))

    story.append(Paragraph("5. Risk Assessment", heading_style))
    if risks:
        risk_rows = [["Severity", "Score", "Control", "Legal Reference", "Rationale"]]
        for risk in risks:
            risk_rows.append([
                _safe(risk.get("severity")),
                str(risk.get("score", "Not provided")),
                _safe(risk.get("control_id")),
                _safe(risk.get("legal_reference")),
                _safe(risk.get("rationale")),
            ])
        risk_table = Table(risk_rows, colWidths=[20 * mm, 12 * mm, 26 * mm, 38 * mm, 72 * mm], repeatRows=1)
        risk_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#C7D3DF")),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(risk_table)
    else:
        story.append(Paragraph("No unresolved risk items were calculated.", styles["Normal"]))

    story.append(Paragraph("6. Remediation Actions", heading_style))
    if remediations:
        for remediation in remediations:
            story.append(Paragraph(
                f"Control {_safe(remediation.get('control_id'))} — {_safe(remediation.get('status', 'OPEN'))}",
                subheading_style,
            ))
            story.append(Paragraph(
                f"Owner: {_safe(remediation.get('owner'))}<br/>"
                f"Due date: {_safe(remediation.get('due_date'))}<br/>"
                f"Action: {_safe(remediation.get('action'))}<br/>"
                f"Source finding: {_safe(remediation.get('source_finding'))}",
                styles["Normal"],
            ))
    else:
        story.append(Paragraph("No remediation actions were recorded.", styles["Normal"]))

    if unassessed:
        story.append(Paragraph("7. Unassessed Requirements", heading_style))
        for reference in unassessed:
            story.append(Paragraph(f"• {_safe(reference)}", styles["Normal"]))

    decisions = (audit_trail or {}).get("review_decisions", [])
    story.append(Paragraph("8. Reviewer Sign-Off & Audit Trail", heading_style))
    if decisions:
        audit_rows = [[
            Paragraph("<b>Checkpoint</b>", styles["Normal"]),
            Paragraph("<b>Action</b>", styles["Normal"]),
            Paragraph("<b>Reviewer</b>", styles["Normal"]),
            Paragraph("<b>Role</b>", styles["Normal"]),
            Paragraph("<b>Timestamp</b>", styles["Normal"]),
            Paragraph("<b>Rationale</b>", styles["Normal"]),
        ]]
        for dec in decisions:
            audit_rows.append([
                Paragraph(_safe(dec.get("review_type")), styles["Normal"]),
                Paragraph(_safe(str(dec.get("action", "")).upper()), styles["Normal"]),
                Paragraph(_safe(dec.get("actor_email") or "System"), styles["Normal"]),
                Paragraph(_safe(dec.get("actor_role") or "N/A"), styles["Normal"]),
                Paragraph(_safe(dec.get("created_at")), styles["Normal"]),
                Paragraph(_safe(dec.get("reason") or "No rationale recorded"), styles["Normal"]),
            ])
        audit_table = Table(audit_rows, colWidths=[28 * mm, 20 * mm, 38 * mm, 24 * mm, 28 * mm, 40 * mm])
        audit_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#C7D3DF")),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(audit_table)
    else:
        story.append(Paragraph("No human review audit events recorded for this thread.", styles["Normal"]))

    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph(
        "Important disclaimer: This report is a preliminary, evidence-assisted assessment. "
        "It does not establish legal compliance, policy adequacy, or implementation effectiveness. "
        "Human review and independent validation remain required.",
        ParagraphStyle(
            "Disclaimer",
            parent=styles["Normal"],
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#64748B"),
            borderWidth=0.5,
            borderColor=colors.HexColor("#CBD5E1"),
            borderPadding=6,
        ),
    ))

    def add_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(16 * mm, 8 * mm, f"ReguLens | Thread {thread_id}")
        canvas.drawRightString(A4[0] - 16 * mm, 8 * mm, f"Page {document.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=add_footer, onLaterPages=add_footer)
    buffer.seek(0)
    return buffer.getvalue()
