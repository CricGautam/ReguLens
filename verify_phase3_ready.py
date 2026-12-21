import sqlite3
import chromadb

DEMO_DOCUMENTS = {
    "DPDP-RULES-2025": "DPDP_Rules_2025_Rule_6.md",
    "GDPR-2016-679": "GDPR_Article_32.md",
    "ISO-27001-2022": "ISO27001_2022_Access_Control.md",
    "SOC2-TSC-2022": "SOC2_2022_Security.md",
    "CERT-IN-2022": "CERT_In_2022_Incident_Reporting.md",
}

connection = sqlite3.connect("regulens.db")
connection.row_factory = sqlite3.Row

print("PHASE 3 DEMO READINESS")
ready = True
for regulation_id, filename in DEMO_DOCUMENTS.items():
    document = connection.execute("""
        SELECT id, filename, document_type, processing_status
        FROM documents
        WHERE filename = ?
        ORDER BY id DESC
        LIMIT 1
    """, (filename,)).fetchone()

    requirements = connection.execute("""
        SELECT COUNT(*) AS count
        FROM synthetic_requirements
        WHERE regulation_id = ?
    """, (regulation_id,)).fetchone()["count"]

    mappings = connection.execute("""
        SELECT COUNT(*) AS count
        FROM synthetic_mappings
        WHERE regulation_id = ?
    """, (regulation_id,)).fetchone()["count"]

    is_ready = bool(document and document["processing_status"] == "processed" and requirements > 0)
    ready = ready and is_ready

    print(regulation_id)
    print("  document=", dict(document) if document else None)
    print("  requirements=", requirements)
    print("  mappings=", mappings)
    print("  ready=", is_ready)

chroma = chromadb.PersistentClient(path="data/chroma_db")
collection = chroma.get_collection("novacart_policies")
print("chroma_chunks=", collection.count())
print("phase3_ready=", ready)
