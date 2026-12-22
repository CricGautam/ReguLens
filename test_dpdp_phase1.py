from app.Agents.evidence_agent import evidence_agent
from app.Agents.policy_agent import policy_agent
from app.Agents.regulatory_agent import regulatory_agent
from app.database import get_connection


def _get_doc_id(filename: str) -> int:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM documents WHERE filename = ? ORDER BY id DESC LIMIT 1",
            (filename,),
        ).fetchone()
    if not row:
        raise RuntimeError(f"Seeded document not found: {filename}")
    return int(row["id"])


state = {
    "document_id": _get_doc_id("DPDP_Rules_2025_Rule_6.md"),
    "rule_number": 6,
}

state.update(regulatory_agent(state))
print("requirements=", len(state["regulatory_requirements"]))
print("codes=", [item["requirement_code"] for item in state["regulatory_requirements"]])

state.update(policy_agent(state))
print("policy_mappings=", len(state["requirement_policy_mappings"]))
print("mapped_statuses=", [item["mapping_status"] for item in state["requirement_policy_mappings"]])

state.update(evidence_agent(state))
print("evidence_findings=", len(state["evidence_findings"]))
print("finding_statuses=", [item["evidence_assessment"]["status"] for item in state["evidence_findings"]])
