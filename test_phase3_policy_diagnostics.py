from app.Agents.regulatory_agent import regulatory_agent
from app.services.rag_service import search_hybrid

DOCUMENTS = {
    "DPDP": (29, "DPDP-RULES-2025"),
    "GDPR": (30, "GDPR-2016-679"),
    "ISO27001": (31, "ISO-27001-2022"),
    "SOC2": (32, "SOC2-TSC-2022"),
    "CERT-IN": (33, "CERT-IN-2022"),
}

print("PHASE 3 POLICY RETRIEVAL DIAGNOSTIC")
for name, (document_id, regulation_id) in DOCUMENTS.items():
    state = regulatory_agent({"document_id": document_id, "rule_number": 6})
    print("\n", name)
    for requirement in state["regulatory_requirements"][:3]:
        query = f"{requirement['legal_reference']} {requirement['requirement_text']}"
        matches = search_hybrid(
            query,
            top_k=2,
            document_types=["internal_policy"],
        )
        print(requirement["legal_reference"], "->", [match["source"] for match in matches])
