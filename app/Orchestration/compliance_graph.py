from langgraph.graph import StateGraph, START, END

from app.Orchestration.state import ComplianceState
from app.Agents.regulatory_agent import regulatory_agent
from app.Agents.policy_agent import policy_agent
from app.Agents.evidence_agent import evidence_agent
from app.Agents.reporting_agent import reporting_agent
from app.Agents.risk_agent import risk_agent
from app.Agents.remediation_agent import remediation_agent
import sqlite3
from pathlib import Path
from langgraph.checkpoint.sqlite import SqliteSaver


from app.Orchestration.hitl_review import (
    mapping_review,
    mapping_correction,
    findings_review,
    investigation_required
)

def route_mapping_review(state):
    decision = state["mapping_review_decision"]

    if decision["action"] == "approve":
        return "evidence_agent"

    return "mapping_correction"


def route_findings_review(state):
    decision = state["findings_review_decision"]

    if decision["action"] == "approve":
        return "risk_agent"

    if decision["action"] == "remediate":
        return "remediation_agent"

    return "investigation_required"

workflow = StateGraph(ComplianceState)

workflow.add_node("regulatory_agent", regulatory_agent)
workflow.add_node("policy_agent", policy_agent)
workflow.add_node("evidence_agent", evidence_agent)
workflow.add_node("reporting_agent", reporting_agent)
workflow.add_node("mapping_review", mapping_review)
workflow.add_node("findings_review", findings_review)
workflow.add_node("mapping_correction", mapping_correction)
workflow.add_node("investigation_required", investigation_required)
workflow.add_node("risk_agent", risk_agent)
workflow.add_node("remediation_agent", remediation_agent)

workflow.add_edge(START, "regulatory_agent")
workflow.add_edge("regulatory_agent", "policy_agent")
workflow.add_edge("policy_agent", "mapping_review")

workflow.add_edge("evidence_agent", "findings_review")

workflow.add_edge("reporting_agent", END)

workflow.add_conditional_edges(
    "mapping_review",
    route_mapping_review,
    {
        "evidence_agent": "evidence_agent",
        "mapping_correction": "mapping_correction"
    }
)

workflow.add_edge("mapping_correction", "mapping_review")

workflow.add_conditional_edges(
    "findings_review",
    route_findings_review,
    {
        "risk_agent": "risk_agent",
        "remediation_agent": "remediation_agent",
        "investigation_required": "investigation_required"
    }
)

workflow.add_edge("investigation_required", "evidence_agent")
workflow.add_edge("remediation_agent", "evidence_agent")
workflow.add_edge("risk_agent", "reporting_agent")

PROJECT_ROOT = Path(__file__).resolve().parents[2]

checkpoint_connection = sqlite3.connect(
    str(PROJECT_ROOT / "regulens_checkpoints.db"),
    check_same_thread=False
)

checkpointer = SqliteSaver(checkpoint_connection)

compliance_graph = workflow.compile(
    checkpointer=checkpointer
)
