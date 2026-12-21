import csv
import re
from pathlib import Path
from datetime import date
import sqlite3

from app.database import get_connection

def assess_access_review_evidence(evidence_path, control_id):
    """Assess documented access-review evidence for a control."""

    evidence_path = Path(evidence_path)

    with evidence_path.open("r", encoding="utf-8-sig", newline="") as file:
        records = list(csv.DictReader(file))

    relevant_records = [
        record for record in records
        if record["control_id"] == control_id
    ]

    if not relevant_records:
        return {
            "control_id": control_id,
            "status": "NO_EVIDENCE",
            "finding": "No access-review records found."
        }

    missing_reviews = [
        record["review_period"]
        for record in relevant_records
        if record["status"].strip().lower() == "missing"
        or not record["evidence_reference"].strip()
    ]

    return {
        "control_id": control_id,
        "status": (
            "POTENTIAL_EVIDENCE_GAP"
            if missing_reviews else "NO_GAP_IDENTIFIED"
        ),
        "total_records": len(relevant_records),
        "missing_periods": missing_reviews,
        "finding": (
            f"Missing supporting evidence for: {', '.join(missing_reviews)}"
            if missing_reviews
            else "No missing evidence identified in supplied records."
        )
    }


def assess_regulatory_evidence(mapping_path, legal_reference):
    """Assess evidence using the regulatory-to-control mapping."""

    mapping_path = Path(mapping_path)

    with mapping_path.open("r", encoding="utf-8-sig", newline="") as file:
        mappings = list(csv.DictReader(file))

    relevant_mappings = [
        mapping for mapping in mappings
        if mapping["legal_reference"] == legal_reference
    ]

    results = []

    for mapping in relevant_mappings:
        evidence_path = (
            mapping_path.parent
            / "evidence"
            / mapping["evidence_document"]
        )

        assessment = assess_access_review_evidence(
            evidence_path,
            mapping["control_id"]
        )

        results.append({
            "legal_reference": legal_reference,
            "control_id": mapping["control_id"],
            "control_name": mapping["control_name"],
            "policy_document": mapping["policy_document"],
            "evidence_assessment": assessment
        })

    return results


def assess_submitted_access_review_evidence(
    processed_text_path,
    control_id,
    review_period
):
    """
    Validate submitted quarterly access-review evidence.
    A successful assessment means evidence is supported,
    pending human review. It does not establish legal compliance.
    """

    text_path = Path(processed_text_path)

    if not text_path.is_file():
        return {
            "control_id": control_id,
            "review_period": review_period,
            "status": "INSUFFICIENT_EVIDENCE",
            "finding": "Processed evidence document is unavailable.",
            "verified_checks": [],
            "missing_checks": ["Processed document"]
        }

    text = text_path.read_text(encoding="utf-8").lower()

    def extract_field(label):
        pattern = rf"(?im)^\s*{re.escape(label)}\s*:\s*(.+?)\s*$"
        match = re.search(pattern, text)
        return match.group(1).strip() if match else None

    verified_checks = []
    missing_checks = []

    # 1. Verify control ID.
    actual_control = extract_field("Control ID")

    if actual_control == control_id.lower():
        verified_checks.append("Control ID")
    else:
        missing_checks.append("Matching Control ID")

    # 2. Verify review period.
    actual_period = extract_field("Review Period")

    if actual_period == review_period.lower():
        verified_checks.append("Review period")
    else:
        missing_checks.append("Matching review period")

    # 3. Verify the existing NovaCart system name.
    actual_system = extract_field("System")

    if actual_system == "customer database":
        verified_checks.append("Customer Database system")
    else:
        missing_checks.append("Matching system")

    # 4. Verify review date falls within the specified quarter.
    actual_date = extract_field("Review Date")

    try:
        review_date = date.fromisoformat(actual_date)
        year, quarter = review_period.split("-Q")
        year = int(year)
        quarter = int(quarter)

        if quarter not in (1, 2, 3, 4):
            raise ValueError("Invalid quarter")

        quarter_start_month = (quarter - 1) * 3 + 1
        quarter_end_month = quarter_start_month + 2

        if (
            review_date.year == year
            and quarter_start_month <= review_date.month <= quarter_end_month
        ):
            verified_checks.append("Review date")
        else:
            missing_checks.append("Review date within specified quarter")

    except (ValueError, TypeError, AttributeError):
        missing_checks.append("Valid review date")

    # 5. Verify reviewer.
    reviewer = extract_field("Reviewer")

    if reviewer:
        verified_checks.append("Reviewer")
    else:
        missing_checks.append("Reviewer")

    # 6. Verify completion and approval.
    if extract_field("Review Status") == "completed":
        verified_checks.append("Review completion")
    else:
        missing_checks.append("Completed review status")

    if extract_field("Approval Status") == "approved":
        verified_checks.append("Review approval")
    else:
        missing_checks.append("Approved review")

    # 7. Verify each mandatory review activity explicitly.
    activities = {
        "Unnecessary Permissions Review":
            "Unnecessary permissions review",
        "Inactive Accounts Review":
            "Inactive accounts review",
        "Privileged Access Review":
            "Privileged access review"
    }

    for field, description in activities.items():
        if extract_field(field) == "completed":
            verified_checks.append(description)
        else:
            missing_checks.append(description)

    if missing_checks:
        status = "INSUFFICIENT_EVIDENCE"
        finding = (
            "Submitted evidence is incomplete or inconsistent. "
            "The original evidence gap remains unresolved."
        )
    else:
        status = "EVIDENCE_SUPPORTED_PENDING_REVIEW"
        finding = (
            "Submitted evidence contains the required access-review "
            "details. Awaiting human verification."
        )

    return {
        "control_id": control_id,
        "review_period": review_period,
        "status": status,
        "verified_checks": verified_checks,
        "missing_checks": missing_checks,
        "finding": finding,
        "source_document": text_path.name
    }


