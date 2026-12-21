"""One-command Phase 4 demo readiness verification."""

import json
import sqlite3
from pathlib import Path

import chromadb

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "regulens.db"
CHROMA_PATH = ROOT / "data" / "chroma_db"
RISK_MODEL_PATH = ROOT / "models" / "risk_severity.joblib"

DEMO_REGULATIONS = {
    "DPDP-RULES-2025": "DPDP_Rules_2025_Rule_6.md",
    "GDPR-2016-679": "GDPR_Article_32.md",
    "ISO-27001-2022": "ISO27001_2022_Access_Control.md",
    "SOC2-TSC-2022": "SOC2_2022_Security.md",
    "CERT-IN-2022": "CERT_In_2022_Incident_Reporting.md",
}

checks = {
    "database": DB_PATH.is_file(),
    "chroma": CHROMA_PATH.is_dir(),
    "ml_risk_model": RISK_MODEL_PATH.is_file(),
}

regulation_status = {}

with sqlite3.connect(DB_PATH) as connection:
    connection.row_factory = sqlite3.Row

    for regulation_id, filename in DEMO_REGULATIONS.items():
        document = connection.execute("""
            SELECT id, filename, processing_status, document_type
            FROM documents
            WHERE filename = ?
            ORDER BY id DESC
            LIMIT 1
        """, (filename,)).fetchone()

        requirement_count = connection.execute("""
            SELECT COUNT(*) AS count
            FROM synthetic_requirements
            WHERE regulation_id = ?
        """, (regulation_id,)).fetchone()["count"]

        mapping_count = connection.execute("""
            SELECT COUNT(*) AS count
            FROM synthetic_mappings
            WHERE regulation_id = ?
        """, (regulation_id,)).fetchone()["count"]

        ready = bool(
            document
            and document["processing_status"] == "processed"
            and document["document_type"] == "regulation"
            and requirement_count > 0
        )

        regulation_status[regulation_id] = {
            "filename": filename,
            "document_id": document["id"] if document else None,
            "processing_status": document["processing_status"] if document else None,
            "requirements": requirement_count,
            "mappings": mapping_count,
            "ready": ready,
        }

try:
    chroma = chromadb.PersistentClient(path=str(CHROMA_PATH))
    collection = chroma.get_collection("novacart_policies")
    checks["chroma_collection"] = collection.count() > 0
    chunk_count = collection.count()
except Exception:
    checks["chroma_collection"] = False
    chunk_count = 0

checks["all_regulations_ready"] = all(
    item["ready"] for item in regulation_status.values()
)
checks["ready"] = all(checks.values())

print("PHASE 4 DEMO READINESS")
print(json.dumps(checks, indent=2))
print("chroma_chunks=", chunk_count)
print(json.dumps(regulation_status, indent=2))

raise SystemExit(0 if checks["ready"] else 1)
