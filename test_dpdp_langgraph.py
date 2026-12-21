from uuid import uuid4

from app.Orchestration.compliance_graph import compliance_graph
from langgraph.types import Command

thread_id = str(uuid4())
result = compliance_graph.invoke(
    {
        "query": "Assess NovaCart compliance with DPDP Rules 2025 Rule 6.",
        "document_id": 29,
        "rule_number": 6,
    },
    config={"configurable": {"thread_id": thread_id}},
)

print("thread_id=", thread_id)
print("requirements=", len(result.get("regulatory_requirements", [])))
print("policy_mappings=", len(result.get("requirement_policy_mappings", [])))
print("evidence_findings=", len(result.get("evidence_findings", [])))
print("keys=", sorted(result.keys()))

resume = compliance_graph.invoke(
    Command(resume={"action": "approve", "reason": "Demo policy mappings approved"}),
    config={"configurable": {"thread_id": thread_id}},
)

print("resume_status_keys=", sorted(resume.keys()))
print("resume_evidence_findings=", len(resume.get("evidence_findings", [])))
interrupts = resume.get("__interrupt__", [])
if interrupts:
    print("resume_review=", interrupts[0].value.get("review_type"))

findings_resume = compliance_graph.invoke(
    Command(resume={"action": "approve", "reason": "Demo findings reviewed"}),
    config={"configurable": {"thread_id": thread_id}},
)

print("findings_evidence_findings=", len(findings_resume.get("evidence_findings", [])))
print("final_report=", bool(findings_resume.get("draft_report")))
print("risk_scores=", findings_resume.get("risk_scores", []))
interrupts = findings_resume.get("__interrupt__", [])
if interrupts:
    print("final_review=", interrupts[0].value.get("review_type"))
