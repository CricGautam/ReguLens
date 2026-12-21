from app.ML.risk_severity_service import predict_risk_severity


def score_unresolved_findings(findings, requirement_mappings=None):
    mappings = {
        mapping.get("legal_reference"): mapping
        for mapping in (requirement_mappings or [])
    }
    scores = []

    for finding in findings:
        assessment = finding.get("evidence_assessment", {})
        status = assessment.get("status", "NO_EVIDENCE")
        if status not in {"POTENTIAL_EVIDENCE_GAP", "NO_EVIDENCE", "INSUFFICIENT_EVIDENCE"}:
            submitted = finding.get("submitted_evidence_assessment", {})
            if submitted.get("status") != "INSUFFICIENT_EVIDENCE":
                continue

        mapping = mappings.get(finding.get("legal_reference"), {})
        policy_gap = mapping.get("mapping_status") in {"POLICY_GAP", "LOW_CONFIDENCE"}

        impact = 4 if policy_gap else 3
        likelihood = 4 if status in {"NO_EVIDENCE", "INSUFFICIENT_EVIDENCE"} else 3
        evidence_confidence = 0.25 if status in {"NO_EVIDENCE", "INSUFFICIENT_EVIDENCE"} else 0.5
        score = impact * likelihood

        if score >= 16:
            severity = "HIGH"
        elif score >= 9:
            severity = "MEDIUM"
        else:
            severity = "LOW"

        ml_prediction = predict_risk_severity(
            evidence_status=status,
            mapping_status=mapping.get("mapping_status", "MAPPED"),
            submitted_status=finding.get("submitted_evidence_assessment", {}).get("status"),
            policy_gap=policy_gap,
            evidence_confidence=evidence_confidence,
            text=(
                f"{finding.get('control_name', '')} {finding.get('requirement_text', '')} "
                f"{finding.get('legal_reference', '')} {assessment.get('finding', '')}"
            ),
        )

        scores.append({
            "legal_reference": finding.get("legal_reference"),
            "control_id": finding.get("control_id"),
            "severity": severity,
            "score": score,
            "likelihood": likelihood,
            "impact": impact,
            "evidence_confidence": evidence_confidence,
            "policy_gap": policy_gap,
            "ml_severity": ml_prediction["ml_severity"] if ml_prediction else severity,
            "ml_confidence": ml_prediction["ml_confidence"] if ml_prediction else None,
            "risk_model": ml_prediction["model"] if ml_prediction else "rule_based_fallback",
            "rationale": (
                "High uncertainty due to missing evidence"
                if score >= 16 else
                "Moderate unresolved compliance evidence or policy coverage gap"
                if score >= 9 else
                "Limited unresolved compliance risk"
            )
        })

    return scores
