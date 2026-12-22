from app.Agents.policy_agent import policy_agent
from app.Agents.regulatory_agent import regulatory_agent
from app.database import get_connection

FILENAMES = [
    "DPDP_Rules_2025_Rule_6.md",
    "GDPR_Article_32.md",
    "ISO27001_2022_Access_Control.md",
    "SOC2_2022_Security.md",
    "CERT_In_2022_Incident_Reporting.md",
]


def _get_doc_id(filename: str) -> int:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM documents WHERE filename = ? ORDER BY id DESC LIMIT 1",
            (filename,),
        ).fetchone()
    if not row:
        raise RuntimeError(f"Seeded document not found: {filename}")
    return int(row["id"])


print("PHASE 3 REGULATION WORKFLOW TEST")
for filename in FILENAMES:
    state = {
        "document_id": _get_doc_id(filename),
        "rule_number": 6,
    }

    state.update(regulatory_agent(state))
    state.update(policy_agent(state))

    requirements = state.get("regulatory_requirements", [])
    mappings = state.get("requirement_policy_mappings", [])
    mapped = sum(
        1 for item in mappings
        if item.get("mapping_status") == "MAPPED"
    )

    print(filename)
    print("  requirements=", len(requirements))
    print("  mappings=", len(mappings))
    print("  mapped=", mapped)
    assert len(requirements) > 0, f"No requirements extracted for {filename}"
