from uuid import uuid4
from langgraph.types import Command

from app.Orchestration.compliance_graph import compliance_graph

DOCUMENTS = {
    "DPDP": 29,
    "GDPR": 30,
    "ISO27001": 31,
    "SOC2": 32,
    "CERT-IN": 33,
}

print("PHASE 3 LANGGRAPH TEST")
for name, document_id in DOCUMENTS.items():
    thread_id = str(uuid4())

    try:
        result = compliance_graph.invoke(
            {
                "query": f"Assess organization compliance with {name}.",
                "document_id": document_id,
                "rule_number": 6,
            },
            config={"configurable": {"thread_id": thread_id}},
        )

        interrupted = bool(result.get("__interrupt__"))
        requirements = len(result.get("regulatory_requirements", []))
        mappings = len(result.get("requirement_policy_mappings", []))

        approved = compliance_graph.invoke(
            Command(resume={"action": "approve", "reason": "Phase 3 demo mappings approved"}),
            config={"configurable": {"thread_id": thread_id}},
        )

        findings = len(approved.get("evidence_findings", []))

        final_state = compliance_graph.invoke(
            Command(resume={"action": "approve", "reason": "Phase 3 demo findings approved"}),
            config={"configurable": {"thread_id": thread_id}},
        )

        print(name)
        print("  requirements=", requirements)
        print("  mappings=", mappings)
        print("  mapping_review=", interrupted)
        print("  findings=", findings)
        print("  findings_review=", bool(final_state.get("draft_report") or final_state.get("__interrupt__")))
        print("  final_report=", bool(final_state.get("draft_report")))
    except Exception as error:
        print(name)
        print("  ERROR=", str(error))
