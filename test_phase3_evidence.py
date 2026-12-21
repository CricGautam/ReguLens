from app.Agents.regulatory_agent import regulatory_agent
from app.Agents.evidence_agent import evidence_agent

DOCUMENTS = {
    "DPDP": 29,
    "GDPR": 30,
    "ISO27001": 31,
    "SOC2": 32,
    "CERT-IN": 33,
}

print("PHASE 3 EVIDENCE WORKFLOW TEST")
for name, document_id in DOCUMENTS.items():
    state = {
        "document_id": document_id,
        "rule_number": 6,
        "query": f"Assess {name} controls",
    }

    try:
        state.update(regulatory_agent(state))
        state.update(evidence_agent(state))
        findings = state.get("evidence_findings", [])
        statuses = [
            finding.get("evidence_assessment", {}).get("status", "UNKNOWN")
            for finding in findings
        ]
        print(name, "requirements=", len(state["regulatory_requirements"]), "findings=", len(findings), "statuses=", statuses)
    except Exception as error:
        print(name, "ERROR=", str(error))
