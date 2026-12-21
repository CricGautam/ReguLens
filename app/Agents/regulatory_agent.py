from pathlib import Path
import re

from app.database import (
    get_document_by_id,
    save_regulatory_requirement
)
from app.document_processor import (
    extract_requirements_with_sources,
    extract_markdown_requirements,
)
from app.requirement_schema import RegulatoryRequirement


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = (PROJECT_ROOT / "data" / "raw").resolve()


def regulatory_agent(state):
    document_id = state["document_id"]
    rule_number = state["rule_number"]

    # Retrieve the uploaded document from SQLite
    document = get_document_by_id(document_id)

    if document is None:
        raise ValueError(f"Document {document_id} not found")

    if document["processing_status"] != "processed":
        raise ValueError("Document is not ready for assessment")

    if document["document_type"] != "regulation":
        raise ValueError("Selected document is not a regulation")

    # Resolve and validate the registered regulation path
    regulation_path = (PROJECT_ROOT / document["file_path"])
    regulation_path = regulation_path.resolve()

    allowed_directory = (
        RAW_DATA_DIR if document["file_path"].startswith("data/raw")
        else PROJECT_ROOT / "data"
    ).resolve()

    if (
        not regulation_path.is_relative_to(allowed_directory)
        or regulation_path.suffix.lower() not in {".pdf", ".md"}
        or not regulation_path.is_file()
    ):
        raise ValueError("Registered regulation file is invalid or unavailable")

    # Existing requirement extraction logic
    if regulation_path.suffix.lower() == ".md":
        requirements = extract_markdown_requirements(
            str(regulation_path),
            source_document_id=document_id,
            source_document_name=document["filename"]
        )
    else:
        requirements = extract_requirements_with_sources(
            str(regulation_path),
            rule_number,
            source_document_id=document_id,
            source_document_name=document["filename"]
        )

    validated_requirements = []

    for requirement in requirements:
        validated = RegulatoryRequirement(**requirement).model_dump()

        # Generate a stable, document-specific requirement code.
        reference_code = re.sub(
            r"[^A-Za-z0-9]+",
            "-",
            validated["legal_reference"]
        ).strip("-").upper()

        requirement_code = validated.get("requirement_code_hint") or f"DOC{document_id}-{reference_code}"

        # Use the uploaded filename as the provisional regulation label.
        regulation_name = Path(document["filename"]).stem

        result = save_regulatory_requirement(
            requirement_code=requirement_code,
            regulation_name=regulation_name,
            legal_reference=validated["legal_reference"],
            requirement_text=validated["requirement_text"],
            applicability=None,
            effective_date=None,
            expected_evidence=None,
            source_document=validated["source_document"],
            source_page=validated["source_page"],
            source_document_id=validated["source_document_id"]
        )

        validated["requirement_code"] = requirement_code
        validated["database_id"] = result["id"]
        validated["database_status"] = result["status"]

        validated_requirements.append(validated)

    return {"regulatory_requirements": validated_requirements}

