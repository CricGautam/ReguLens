import sqlite3
import chromadb
from app.services.rag_service import search_knowledge_base

connection = sqlite3.connect("regulens.db")
print("processed_documents=", connection.execute(
    "SELECT COUNT(*) FROM documents WHERE processing_status = 'processed'"
).fetchone()[0])
print("document_types=", connection.execute(
    "SELECT document_type, COUNT(*) FROM documents GROUP BY document_type ORDER BY document_type"
).fetchall())
print("five_regulations=", connection.execute(
    "SELECT regulation_code, name FROM regulations ORDER BY id"
).fetchall())
print("processed_regulation_documents=", connection.execute(
    "SELECT COUNT(*) FROM documents WHERE document_type = 'regulation' AND processing_status = 'processed'"
).fetchone()[0])

chroma = chromadb.PersistentClient(path="data/chroma_db")
collection = chroma.get_collection("novacart_policies")
records = collection.get(include=["metadatas"])
print("chroma_chunks=", collection.count())
print("chunk_types=", sorted(set(
    metadata.get("document_type")
    for metadata in records["metadatas"]
    if metadata.get("document_type")
)))
print("sample_metadata=", records["metadatas"][:5])

# RAG verification - filtered retrieval checks
# (Add any specific RAG verification code here if needed)

policy_matches = search_knowledge_base(
    "access control authorization privileged access",
    top_k=3,
    document_types=["internal_policy"],
)
print("policy_matches=", [
    (match["source"], match["document_type"])
    for match in policy_matches
])

evidence_matches = search_knowledge_base(
    "access review evidence quarterly approval",
    top_k=3,
    document_types=["audit_evidence", "risk_record", "unknown"],
)
print("evidence_matches=", [
    (match["source"], match["document_type"])
    for match in evidence_matches
])
