from app.services.risk_service import score_unresolved_findings


def risk_agent(state):
    risk_scores = score_unresolved_findings(
        state.get("evidence_findings", []),
        state.get("requirement_policy_mappings", [])
    )
    return {"risk_scores": risk_scores}
