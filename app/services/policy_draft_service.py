from datetime import datetime, timezone


def draft_policy_update(mapping):
    """Create a proposed policy update. Drafts are never effective policies."""
    legal_reference = mapping.get("legal_reference", "Unspecified requirement")
    requirement_text = mapping.get("requirement_text", "Requirement text unavailable")

    control_language = (
        "The organization shall maintain and periodically review documented controls "
        "that ensure the following obligation is met: "
        f"{requirement_text}"
    )

    return {
        "draft_id": f"POLICY-DRAFT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
        "status": "PROPOSED_NOT_APPROVED",
        "legal_reference": legal_reference,
        "requirement_code": mapping.get("requirement_code"),
        "title": f"Policy update for {legal_reference}",
        "rationale": (
            "No sufficiently relevant approved policy section was retrieved for this "
            "regulatory requirement. A policy owner should review the proposed wording."
        ),
        "suggested_control_language": control_language,
        "implementation_guidance": (
            "Assign a policy owner, define a review frequency, identify required evidence, "
            "and approve the update through the organization's normal policy-change process."
        ),
        "weak_matches": mapping.get("weak_matches", []),
        "source_requirement": {
            "database_id": mapping.get("database_id"),
            "source_document": mapping.get("source_document"),
            "source_document_id": mapping.get("source_document_id"),
            "source_page": mapping.get("source_page")
        }
    }
