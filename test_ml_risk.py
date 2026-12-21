from app.ML.risk_severity_service import predict_risk_severity

medium = predict_risk_severity(
    evidence_status="POTENTIAL_EVIDENCE_GAP",
    mapping_status="MAPPED",
    submitted_status=None,
    policy_gap=False,
    evidence_confidence=0.5,
    text="Missing quarterly access review evidence",
)

high = predict_risk_severity(
    evidence_status="NO_EVIDENCE",
    mapping_status="LOW_CONFIDENCE",
    submitted_status=None,
    policy_gap=True,
    evidence_confidence=0.25,
    text="Missing evidence and weak policy mapping",
)

print("medium=", medium)
print("high=", high)
