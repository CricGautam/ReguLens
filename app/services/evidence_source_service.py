from pathlib import Path

from app.database import get_connection
from app.services.rag_service import search_knowledge_base


class EvidenceSource:
    def search(self, query: str, control_id: str = None, top_k: int = 5):
        raise NotImplementedError


class SqliteEvidenceSource(EvidenceSource):
    def search(self, query: str, control_id: str = None, top_k: int = 5):
        results = []
        with get_connection() as connection:
            rows = connection.execute("""
                SELECT id, filename, document_type, file_path, processing_status
                FROM documents
                WHERE processing_status = 'processed'
                  AND document_type IN ('audit_evidence', 'risk_record', 'unknown')
                ORDER BY uploaded_at DESC
                LIMIT ?
            """, (top_k,)).fetchall()

        for row in rows:
            results.append({
                "source_type": "sqlite",
                "source_document_id": row["id"],
                "source_document": row["filename"],
                "source_path": row["file_path"],
                "control_id": control_id,
                "text": "Processed internal evidence document metadata",
                "confidence": 0.5
            })
        return results


class ChromaEvidenceSource(EvidenceSource):
    def search(self, query: str, control_id: str = None, top_k: int = 5):
        matches = search_knowledge_base(
            query,
            top_k=top_k,
            document_types=["audit_evidence", "risk_record", "unknown"],
        )
        return [{
            "source_type": "chroma",
            "source_document": match["source"],
            "control_id": match.get("control_id") or control_id,
            "text": match["text"],
            "distance": match.get("distance"),
            "confidence": max(0.0, 1.0 - float(match.get("distance", 1.0)))
        } for match in matches]


def search_evidence_sources(query: str, control_id: str = None, top_k: int = 5):
    sources = [SqliteEvidenceSource(), ChromaEvidenceSource()]
    results = []
    seen = set()

    for source in sources:
        for item in source.search(query, control_id, top_k):
            identity = (
                item.get("source_type"),
                item.get("source_document"),
                item.get("source_document_id")
            )
            if identity in seen:
                continue
            seen.add(identity)
            results.append(item)

    return results
