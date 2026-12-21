from app.Agents.regulatory_agent import regulatory_agent
from app.Agents.policy_agent import policy_agent

DOCUMENTS = {
    "DPDP_Rules_2025_Rule_6.md": 29,
    "GDPR_Article_32.md": 30,
    "ISO27001_2022_Access_Control.md": 31,
    "SOC2_2022_Security.md": 32,
    "CERT_In_2022_Incident_Reporting.md": 33,
}

print("PHASE 3 REGULATION WORKFLOW TEST")
for filename, document_id in DOCUMENTS.items():
    state = {
        "document_id": document_id,
        "rule_number": 6,
    }

    try:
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
    except Exception as error:
        print(filename)
        print("  ERROR=", str(error))
