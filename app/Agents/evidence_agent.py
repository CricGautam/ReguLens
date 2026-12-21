from pathlib import Path

from app.database import get_document_by_id, get_connection
from app.services.evidence_service import (
    assess_regulatory_evidence,
    assess_submitted_access_review_evidence,
)
from app.services.evidence_source_service import search_evidence_sources

MAPPING_PATH = "data/synthetic/novacart/control_mapping.csv"

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = (PROJECT_ROOT / "data" / "raw").resolve()
PROCESSED_DATA_DIR = (PROJECT_ROOT / "data" / "processed").resolve()


def evidence_agent(state):
    requirements = state["regulatory_requirements"]
    findings = []

    for requirement in requirements:
        legal_reference = requirement["legal_reference"]

        results = assess_regulatory_evidence(
            MAPPING_PATH,
            legal_reference
        )

        # Demo fallback: use the synthetic SQLite mapping when the structured
        # Markdown requirement title differs from the CSV legal reference.
        if not results:
            requirement_code = requirement.get("requirement_code", "")
            with get_connection() as connection:
                mappings = connection.execute("""
                    SELECT control_id, control_name
                    FROM synthetic_mappings
                    WHERE requirement_code = ?
                """, (requirement_code,)).fetchall()

            for mapping in mappings:
                control_id = mapping["control_id"]
                with get_connection() as connection:
                    evidence_row = connection.execute("""
                        SELECT evidence_document, required_period, expected_status
                        FROM synthetic_evidence_records
                        WHERE control_id = ?
                        LIMIT 1
                    """, (control_id,)).fetchone()

                assessment_status = "NO_EVIDENCE"
                finding_text = "No synthetic evidence record was found."
                missing_periods = []

                if evidence_row:
                    expected_status = (evidence_row["expected_status"] or "").upper()
                    if expected_status in {"COMPLETE", "COMPLETED", "NO_GAP_IDENTIFIED"}:
                        assessment_status = "NO_GAP_IDENTIFIED"
                        finding_text = "Supporting synthetic evidence is complete."
                    elif expected_status in {"OUTDATED", "OUTDATED_OR_MISSING", "OUTDATED_EVIDENCE"}:
                        assessment_status = "POTENTIAL_EVIDENCE_GAP"
                        missing_periods = [evidence_row["required_period"]]
                        finding_text = "Evidence is outdated or incomplete."
                    else:
                        assessment_status = "POTENTIAL_EVIDENCE_GAP"
                        missing_periods = [evidence_row["required_period"]]
                        finding_text = "Required synthetic evidence is missing."

                results.append({
                    "legal_reference": legal_reference,
                    "control_id": control_id,
                    "control_name": mapping["control_name"],
                    "policy_document": "",
                    "evidence_assessment": {
                        "control_id": control_id,
                        "status": assessment_status,
                        "finding": finding_text,
                        "missing_periods": missing_periods,
                    },
                })

        for finding in results:
            internal_evidence = search_evidence_sources(
                query=f"{legal_reference} {finding.get('control_name', '')}",
                control_id=finding.get("control_id"),
                top_k=5
            )
            finding.update({
                "requirement_code": requirement.get("requirement_code"),
                "requirement_database_id": requirement.get("database_id"),
                "legal_reference": legal_reference,
                "requirement_text": requirement.get("requirement_text"),
                "source_document_id": requirement.get("source_document_id"),
                "source_document": requirement.get("source_document"),
                "source_page": requirement.get("source_page"),
                "internal_evidence_sources": internal_evidence
            })

        findings.extend(results)

    document_id = state.get("submitted_evidence_document_id")

    if document_id:
        control_id = state["submitted_evidence_control_id"]
        review_period = state["submitted_evidence_period"]

        matching_findings = [
            finding for finding in findings
            if finding["control_id"] == control_id
            and review_period in finding["evidence_assessment"].get(
                "missing_periods", []
            )
        ]

        if not matching_findings:
            raise ValueError(
                "Submitted evidence does not match a missing period "
                "for the specified control."
            )

        document = get_document_by_id(document_id)

        if not document or document["processing_status"] != "processed":
            raise ValueError("Submitted evidence document is unavailable.")

        raw_path = Path(document["file_path"]).resolve()

        if not raw_path.is_relative_to(RAW_DATA_DIR):
            raise ValueError("Invalid submitted document path.")

        if raw_path.suffix.lower() not in {".pdf", ".md", ".csv"}:
            raise ValueError("Submitted evidence must be a PDF, Markdown, or CSV file.")

        processed_path = (
            PROCESSED_DATA_DIR / f"{raw_path.stem}.txt"
        ).resolve()

        if not processed_path.is_relative_to(PROCESSED_DATA_DIR):
            raise ValueError("Invalid processed document path.")

        for finding in matching_findings:
            finding["submitted_evidence_assessment"] = (
                assess_submitted_access_review_evidence(
                    processed_path,
                    control_id,
                    review_period
                )
            )

    evidence_sources = search_evidence_sources(
        query="internal evidence audit risk record",
        top_k=5,
    )

    for finding in findings:
        finding["evidence_sources"] = evidence_sources

    return {"evidence_findings": findings}