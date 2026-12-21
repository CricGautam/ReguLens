from typing import Any, TypedDict


class ComplianceState(TypedDict, total=False):
    assessment_id: str
    query: str

    document_id: int

    submitted_evidence_path: str
    submitted_evidence_control_id: str
    submitted_evidence_period: str
    submitted_evidence_document_id: int

    regulation_path: str
    rule_number: int

    regulatory_requirements: list[dict[str, Any]]
    policy_matches: list[dict[str, Any]]
    requirement_policy_mappings: list[dict[str, Any]]
    evidence_findings: list[dict[str, Any]]
    policy_drafts: list[dict[str, Any]]
    remediation_actions: list[dict[str, Any]]
    risk_scores: list[dict[str, Any]]
    mapping_review_decision: dict[str, Any]
    findings_review_decision: dict[str, Any]

    draft_report: dict[str, Any]
    errors: list[str]