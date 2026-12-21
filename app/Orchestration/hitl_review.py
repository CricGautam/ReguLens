from langgraph.types import interrupt


def mapping_review(state):
    decision = interrupt({
        "review_type": "MAPPING_REVIEW",
        "message": "Review regulatory requirements and policy mappings.",
        "regulatory_requirements": state.get("regulatory_requirements", []),
        "policy_matches": state.get("policy_matches", []),
        "requirement_policy_mappings": state.get(
        "requirement_policy_mappings", []
        )
    })

    if not isinstance(decision, dict):
        raise ValueError("Invalid analyst decision")

    if decision.get("action") not in {"approve", "reject"}:
        raise ValueError("Action must be approve or reject")

    if decision["action"]== "reject" and not str(decision.get("reason","")).strip():
        raise ValueError("Rejection requires a reason")

    return {"mapping_review_decision": decision}

def mapping_correction(state):
    correction = interrupt({
        "review_type": "MAPPING_CORRECTION",
        "message": "Provide corrected policy mappings for the rejected assessment.",
        "rejection_reason": state["mapping_review_decision"]["reason"],
        "current_policy_matches": state.get("policy_matches", []),
        "current_requirement_policy_mappings": state.get(
            "requirement_policy_mappings", []
        )
    })

    if not isinstance(correction, dict):
        raise ValueError("Correction must be an object")

    if not isinstance(correction.get("policy_matches"), list):
        raise ValueError("Corrected policy_matches must be a list")

    return {
        "policy_matches": correction["policy_matches"],
        "requirement_policy_mappings": state.get(
            "requirement_policy_mappings", []
        ),
        "mapping_review_decision": {}
    }

def findings_review(state):
    decision = interrupt({
        "review_type": "FINDINGS_REVIEW",
        "message": "Review evidence findings before generating the report.",
        "policy_matches": state.get("policy_matches", []),
        "evidence_findings": state.get("evidence_findings", [])
    })

    if not isinstance(decision, dict):
        raise ValueError("Invalid analyst decision")

    if decision.get("action") not in {"approve", "reject", "remediate"}:
        raise ValueError("Action must be approve, reject, or remediate")

    if decision["action"] in {"reject", "remediate"} and not str(decision.get("reason", "")).strip():
        raise ValueError("A reason is required")

    if decision["action"] == "remediate":
        required = {"owner", "due_date", "control_id"}
        if not required.issubset(decision):
            raise ValueError("Remediation requires owner, due date, and control ID")

    return {"findings_review_decision": decision}


def investigation_required(state):
    resolution = interrupt({
        "review_type": "FINDINGS_INVESTIGATION",
        "message": "Submit supporting evidence for independent reassessment.",
        "rejection_reason": state["findings_review_decision"]["reason"],
        "current_findings": state.get("evidence_findings", [])
    })

    if not isinstance(resolution, dict):
        raise ValueError("Invalid investigation submission")

    document_id = resolution.get("submitted_evidence_document_id")
    control_id = resolution.get("submitted_evidence_control_id")
    review_period = resolution.get("submitted_evidence_period")

    if not isinstance(document_id, int) or document_id <= 0:
        raise ValueError("A valid submitted evidence document ID is required")

    if not isinstance(control_id, str) or not control_id.strip():
        raise ValueError("A valid control ID is required")

    if not isinstance(review_period, str) or not review_period.strip():
        raise ValueError("A valid review period is required")

    return {
        "submitted_evidence_document_id": document_id,
        "submitted_evidence_control_id": control_id.strip(),
        "submitted_evidence_period": review_period.strip(),
        "findings_review_decision": {}
    }
