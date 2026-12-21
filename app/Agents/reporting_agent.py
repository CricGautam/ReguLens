from app.services.llm_service import generate_executive_narrative


def reporting_agent(state):
    requirements = state.get("regulatory_requirements", [])
    policies = state.get("policy_matches", [])
    mappings = state.get("requirement_policy_mappings", [])
    findings = state.get("evidence_findings", [])
    risk_scores = state.get("risk_scores", [])

    assessed_references = {
        finding["legal_reference"]
        for finding in findings
        if finding.get("legal_reference")
    }

    unassessed_references = [
        requirement["legal_reference"]
        for requirement in requirements
        if requirement.get("legal_reference")
        not in assessed_references
    ]

    policy_gaps = [
        mapping for mapping in mappings
        if mapping.get("mapping_status") in {"POLICY_GAP", "LOW_CONFIDENCE"}
    ]

    evidence_gaps_count = sum(
        1 for f in findings
        if f.get("evidence_assessment", {}).get("status") in {
            "POTENTIAL_EVIDENCE_GAP", "NO_EVIDENCE", "INSUFFICIENT_EVIDENCE"
        }
    )

    narrative_result = generate_executive_narrative({
        "assessment_query": state.get("query", ""),
        "total_requirements": len(requirements),
        "policy_gaps": len(policy_gaps),
        "evidence_assessments": len(findings),
        "evidence_gaps": evidence_gaps_count,
        "risk_scores": risk_scores,
        "remediation_count": len(state.get("remediation_actions", [])),
    })

    report = {
        "assessment_query": state.get("query", ""),

        "report_status": "DRAFT_REQUIRES_REVIEW",

        "executive_narrative": narrative_result["narrative"],
        "narrative_source": narrative_result["source"],

        "summary": {
            "total_requirements": len(requirements),
            "retrieved_policy_sections": len(policies),
            "evidence_assessments": len(findings),
            "policy_gaps": len(policy_gaps),
            "high_risk_items": len([risk for risk in risk_scores if risk.get("severity") == "HIGH"]),
            "unassessed_requirements": unassessed_references
        },

        "regulatory_requirements": requirements,

        "requirement_policy_mappings": mappings,

        "policy_matches": policies,

        "evidence_findings": findings,

        "policy_gaps": policy_gaps,

        "policy_drafts": [
            mapping["policy_draft"]
            for mapping in policy_gaps
            if mapping.get("policy_draft")
        ],

        "risk_scores": risk_scores,

        "remediation_actions": state.get("remediation_actions", []),

        "conclusion": (
            "This is a preliminary evidence assessment. "
            "Missing evidence does not establish noncompliance. "
            "Unassessed requirements require further investigation. "
            "Policy retrieval does not independently establish "
            "adequate policy coverage or implementation."
        )
    }

    return {"draft_report": report}
