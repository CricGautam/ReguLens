def remediation_agent(state):
    decision = state.get("findings_review_decision", {})
    finding_control_id = decision.get("control_id", "")

    action = {
        "action": "Remediate identified evidence gap",
        "owner": decision.get("owner", "Unassigned"),
        "due_date": decision.get("due_date", "Not set"),
        "control_id": finding_control_id,
        "status": "OPEN",
        "source_finding": decision.get("reason", "Evidence gap requires remediation")
    }

    existing = list(state.get("remediation_actions", []))
    existing.append(action)

    return {
        "remediation_actions": existing,
        "findings_review_decision": {}
    }
