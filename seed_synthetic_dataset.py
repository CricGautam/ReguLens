import csv
import json
import re
import sqlite3
from pathlib import Path

from app.database import DATABASE_PATH, initialize_database
from app.pii_shield import mask_pii
from app.services.rag_service import index_text


ROOT = Path(__file__).resolve().parent
PROTOTYPE = ROOT / "data" / "synthetic" / "prototype"
SYNTHETIC = ROOT / "data" / "synthetic"


def relative_path(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def ensure_document(connection, path: Path, document_type: str) -> int:
    file_path = relative_path(path)
    row = connection.execute(
        "SELECT id FROM documents WHERE file_path = ?",
        (file_path,),
    ).fetchone()
    if row:
        connection.execute(
            "UPDATE documents SET document_type = ?, processing_status = 'processed' WHERE id = ?",
            (document_type, row[0]),
        )
        return row[0]

    cursor = connection.execute("""
        INSERT INTO documents (
            filename, document_type, file_path, processing_status
        ) VALUES (?, ?, ?, 'processed')
    """, (path.name, document_type, file_path))
    return cursor.lastrowid


def index_synthetic_document(connection, path: Path, document_type: str) -> int:
    """Process and index one synthetic record through the common RAG pipeline."""
    document_id = ensure_document(connection, path, document_type)

    text = path.read_text(encoding="utf-8-sig")
    masked_text = mask_pii(text)

    processed_dir = ROOT / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    processed_path = processed_dir / f"{path.stem}_{document_id}.txt"
    processed_path.write_text(masked_text, encoding="utf-8")

    chunk_count = index_text(
        text=masked_text,
        document_id=document_id,
        document_type=document_type,
        source_name=path.name,
    )

    connection.execute(
        "UPDATE documents SET processing_status = 'processed' WHERE id = ?",
        (document_id,),
    )
    return chunk_count


def parse_requirements(path: Path, regulation_id: str):
    text = path.read_text(encoding="utf-8")
    legal_match = re.search(r"(?:Source|Official source):\*\*?\s*(.+)", text)
    legal_reference = legal_match.group(1).strip() if legal_match else None

    for match in re.finditer(
        r"^###\s+(REG-[A-Z0-9:-]+)\s*[—-]\s*([^\n]+)\n(.+?)(?=^###\s+|\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    ):
        code, title, body = match.groups()
        requirement_text = " ".join(
            line.strip()
            for line in body.splitlines()
            if line.strip() and not line.startswith("**")
        )
        yield code, title.strip(), legal_reference or title.strip(), requirement_text


def seed():
    initialize_database()

    manifest = json.loads((PROTOTYPE / "manifest.json").read_text(encoding="utf-8"))
    source_register = json.loads((PROTOTYPE / "source_register.json").read_text(encoding="utf-8"))
    sources = {item["regulation_id"]: item for item in source_register["sources"]}

    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.row_factory = sqlite3.Row

        for regulation in manifest["regulations"]:
            regulation_id = regulation["id"]
            source = sources.get(regulation_id, {})

            existing = connection.execute(
                "SELECT id FROM regulations WHERE regulation_code = ?",
                (regulation_id,),
            ).fetchone()

            if existing:
                connection.execute("""
                    UPDATE regulations SET
                        name = ?, jurisdiction = ?, source_name = ?, source_url = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (
                    regulation["name"], regulation["jurisdiction"],
                    source.get("source"), source.get("url"), existing["id"],
                ))
            else:
                connection.execute("""
                    INSERT INTO regulations (
                        regulation_code, name, jurisdiction,
                        source_name, source_url, is_active
                    ) VALUES (?, ?, ?, ?, ?, 1)
                """, (
                    regulation_id, regulation["name"], regulation["jurisdiction"],
                    source.get("source"), source.get("url"),
                ))

        regulation_files = {
            "DPDP-RULES-2025": PROTOTYPE / "regulations" / "DPDP_Rules_2025_Rule_6.md",
            "GDPR-2016-679": PROTOTYPE / "regulations" / "GDPR_Article_32.md",
            "ISO-27001-2022": PROTOTYPE / "regulations" / "ISO27001_2022_Access_Control.md",
            "SOC2-TSC-2022": PROTOTYPE / "regulations" / "SOC2_2022_Security.md",
            "CERT-IN-2022": PROTOTYPE / "regulations" / "CERT_In_2022_Incident_Reporting.md",
        }

        for regulation_id, path in regulation_files.items():
            if not path.is_file():
                continue

            document_id = ensure_document(connection, path, "regulation")
            index_synthetic_document(connection, path, "regulation")
            canonical = connection.execute(
                "SELECT id FROM regulations WHERE regulation_code = ?",
                (regulation_id,),
            ).fetchone()
            canonical_id = canonical["id"]

            version = connection.execute("""
                SELECT id FROM regulation_versions
                WHERE regulation_id = ? AND document_id = ?
            """, (canonical_id, document_id)).fetchone()
            if not version:
                connection.execute("""
                    INSERT INTO regulation_versions (
                        regulation_id, document_id, version_label,
                        status, source_pdf_path, requirement_count
                    ) VALUES (?, ?, 'Synthetic prototype', 'processed', ?, 0)
                """, (
                    canonical_id,
                    document_id,
                    relative_path(path),
                ))

            for code, title, legal_reference, requirement_text in parse_requirements(path, regulation_id):
                connection.execute("""
                    INSERT INTO synthetic_requirements (
                        regulation_id, requirement_code, legal_reference,
                        title, requirement_text, source_document
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(requirement_code) DO UPDATE SET
                        regulation_id = excluded.regulation_id,
                        legal_reference = excluded.legal_reference,
                        title = excluded.title,
                        requirement_text = excluded.requirement_text,
                        source_document = excluded.source_document
                """, (
                    regulation_id,
                    code,
                    legal_reference,
                    title,
                    requirement_text,
                    relative_path(path),
                ))

        mapping_path = PROTOTYPE / "mappings" / "requirement_policy_mapping.csv"
        with mapping_path.open("r", encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                connection.execute("""
                    INSERT INTO synthetic_mappings (
                        mapping_id, regulation_id, legal_reference, requirement_code,
                        control_id, control_name, policy_document, policy_status,
                        expected_mapping_status, expected_evidence_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(mapping_id) DO UPDATE SET
                        regulation_id = excluded.regulation_id,
                        legal_reference = excluded.legal_reference,
                        requirement_code = excluded.requirement_code,
                        control_id = excluded.control_id,
                        control_name = excluded.control_name,
                        policy_document = excluded.policy_document,
                        policy_status = excluded.policy_status,
                        expected_mapping_status = excluded.expected_mapping_status,
                        expected_evidence_status = excluded.expected_evidence_status
                """, (
                    row["mapping_id"], row["regulation_id"], row["legal_reference"],
                    row["requirement_code"], row["control_id"], row["control_name"],
                    row["policy_document"], row["policy_status"],
                    row["expected_mapping_status"], row["expected_evidence_status"],
                ))

        connection.execute("""
            UPDATE synthetic_mappings
            SET regulation_id = 'ISO-27001-2022'
            WHERE regulation_id IN ('ISO-27001:2022', 'ISO27001-2022')
        """)

        evidence_mapping_path = PROTOTYPE / "mappings" / "control_evidence_mapping.csv"
        with evidence_mapping_path.open("r", encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                connection.execute("""
                    INSERT INTO synthetic_evidence_records (
                        control_id, control_name, evidence_document,
                        required_period, required_frequency, expected_status
                    ) SELECT ?, ?, ?, ?, ?, ?
                    WHERE NOT EXISTS (
                        SELECT 1 FROM synthetic_evidence_records
                        WHERE control_id = ? AND evidence_document = ?
                    )
                """, (
                    row["control_id"], row["control_name"], row["evidence_document"],
                    row["required_period"], row["required_frequency"], row["expected_status"],
                    row["control_id"], row["evidence_document"],
                ))

        # Register NovaCart and prototype internal/evidence/audit documents.
        document_groups = {
            "policies": (SYNTHETIC / "prototype" / "policies", "internal_policy"),
            "evidence": (SYNTHETIC / "prototype" / "evidence", "audit_evidence"),
            "audit_reports": (SYNTHETIC / "prototype" / "audit_reports", "audit_evidence"),
            "novacart_policies": (SYNTHETIC / "novacart" / "policies", "internal_policy"),
            "novacart_evidence": (SYNTHETIC / "novacart" / "evidence", "audit_evidence"),
        }
        indexed_documents = 0
        for _, (directory, document_type) in document_groups.items():
            if directory.is_dir():
                for path in sorted(directory.iterdir()):
                    if path.is_file():
                        indexed_documents += index_synthetic_document(
                            connection, path, document_type
                        ) > 0

        print(f"Indexed synthetic document chunks: {indexed_documents}")

        connection.commit()


if __name__ == "__main__":
    seed()
    print("Synthetic dataset seeded into regulens.db")
