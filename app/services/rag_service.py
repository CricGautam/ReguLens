from pathlib import Path
import re
import math

import chromadb
from sentence_transformers import SentenceTransformer


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DB_PATH = "data/chroma_db"
COLLECTION_NAME = "novacart_policies"
CHUNK_SIZE = 900
CHUNK_OVERLAP = 120

model = SentenceTransformer(
    MODEL_NAME,
    local_files_only=True
)
client = chromadb.PersistentClient(path=DB_PATH)
collection = client.get_or_create_collection(
    name=COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"}
)


def chunk_text(text, document_id, document_type, source_name):
    """Create simple overlapping text chunks for vector indexing."""
    text = re.sub(r"\r\n?", "\n", text or "").strip()
    if not text:
        return []

    paragraphs = re.split(r"\n\s*\n", text)
    chunks = []
    current = ""

    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue

        if current and len(current) + len(paragraph) + 1 > CHUNK_SIZE:
            chunks.append(current.strip())
            current = current[-CHUNK_OVERLAP:].strip()

        current = f"{current}\n{paragraph}" if current else paragraph

        while len(current) > CHUNK_SIZE:
            split_at = current.rfind(" ", 0, CHUNK_SIZE)
            split_at = split_at if split_at > 0 else CHUNK_SIZE
            chunks.append(current[:split_at].strip())
            current = current[split_at - CHUNK_OVERLAP:].strip()

    if current.strip():
        chunks.append(current.strip())

    return [
        {
            "id": f"doc{document_id}_chunk{index + 1}",
            "text": chunk,
            "source": source_name,
            "document_id": document_id,
            "document_type": document_type,
            "control_id": next(iter(set(re.findall(r"NC-[A-Z]+-\d{3}", chunk))), ""),
        }
        for index, chunk in enumerate(chunks)
    ]


def delete_document_chunks(document_id):
    """Delete all indexed chunks for one document before re-indexing."""
    try:
        collection.delete(where={"document_id": document_id})
    except Exception:
        # Older collections may not contain the document_id metadata field.
        pass


def index_text(text, document_id, document_type, source_name):
    """Index extracted text and metadata for one processed document."""
    chunks = chunk_text(text, document_id, document_type, source_name)
    if not chunks:
        return 0

    delete_document_chunks(document_id)

    texts = [chunk["text"] for chunk in chunks]
    embeddings = model.encode(texts, show_progress_bar=False).tolist()

    collection.upsert(
        ids=[chunk["id"] for chunk in chunks],
        documents=texts,
        embeddings=embeddings,
        metadatas=[
            {
                "source": chunk["source"],
                "document_id": chunk["document_id"],
                "document_type": chunk["document_type"],
                "control_id": chunk["control_id"],
            }
            for chunk in chunks
        ],
    )
    return len(chunks)


def index_documents(file_path, document_id=None, document_type=None):
    """Index a Markdown, text, or CSV file for a registered document."""
    path = Path(file_path)
    if not path.is_file():
        return 0

    document_id = document_id or abs(hash(path.as_posix()))
    document_type = document_type or "unknown"
    text = path.read_text(encoding="utf-8-sig")
    return index_text(text, document_id, document_type, path.name)


def search_knowledge_base(query, top_k=3, document_types=None):
    """Compatibility API returning hybrid semantic + keyword retrieval results."""
    return search_hybrid(
        query=query,
        top_k=top_k,
        document_types=document_types,
    )


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "how", "in", "is", "it", "of", "on", "or", "that", "the", "this",
    "to", "was", "what", "when", "where", "which", "who", "with",
}


def _normalize_tokens(text):
    return [
        tok for tok in re.findall(r"[a-z0-9]+", (text or "").lower())
        if tok not in STOP_WORDS and len(tok) > 1
    ]


def search_semantic(query, top_k=10, document_types=None):
    """Dense vector retrieval using sentence embeddings."""
    query_embedding = model.encode([query], show_progress_bar=False).tolist()
    query_options = {
        "query_embeddings": query_embedding,
        "n_results": top_k,
        "include": ["documents", "metadatas", "distances"],
    }
    if document_types:
        query_options["where"] = {"document_type": {"$in": document_types}}

    results = collection.query(**query_options)
    matches = []

    for rank, (chunk_id, document, metadata, distance) in enumerate(zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ), start=1):
        matches.append({
            "id": chunk_id,
            "text": document,
            "source": metadata.get("source", ""),
            "document_id": metadata.get("document_id"),
            "document_type": metadata.get("document_type"),
            "control_id": metadata.get("control_id", ""),
            "distance": distance,
            "semantic_rank": rank,
        })

    return matches


def search_keyword(query, top_k=10, document_types=None):
    """Simple local lexical retrieval: exact terms, token overlap, and control IDs."""
    get_options = {"include": ["documents", "metadatas"]}
    if document_types:
        get_options["where"] = {"document_type": {"$in": document_types}}

    records = collection.get(**get_options)
    query_tokens = _normalize_tokens(query)
    query_set = set(query_tokens)

    ranked = []
    for chunk_id, document, metadata in zip(
        records["ids"],
        records["documents"],
        records["metadatas"],
    ):
        document_tokens = _normalize_tokens(document)
        document_set = set(document_tokens)

        exact_token_matches = len(query_set & document_set)
        coverage = exact_token_matches / max(len(query_set), 1)

        lower_query = (query or "").lower()
        lower_document = (document or "").lower()
        exact_phrase_bonus = 0.25 if len(lower_query.strip()) >= 4 and lower_query in lower_document else 0.0

        control_id = str(metadata.get("control_id", ""))
        control_bonus = 0.35 if control_id and control_id.lower() in lower_query else 0.0

        lexical_score = coverage + exact_phrase_bonus + control_bonus
        if lexical_score > 0:
            ranked.append((
                lexical_score,
                {
                    "id": chunk_id,
                    "text": document,
                    "source": metadata.get("source", ""),
                    "document_id": metadata.get("document_id"),
                    "document_type": metadata.get("document_type"),
                    "control_id": control_id,
                    "lexical_score": round(lexical_score, 4),
                },
            ))

    ranked.sort(key=lambda item: item[0], reverse=True)
    matches = []
    for rank, (_, match) in enumerate(ranked[:top_k], start=1):
        match["keyword_rank"] = rank
        matches.append(match)

    return matches


def search_hybrid(query, top_k=3, document_types=None, candidate_k=15):
    """Combine dense semantic and lexical keyword rankings using RRF."""
    semantic_matches = search_semantic(query, top_k=candidate_k, document_types=document_types)
    keyword_matches = search_keyword(query, top_k=candidate_k, document_types=document_types)

    fused = {}
    rrf_k = 60

    for match in semantic_matches:
        score = 1.0 / (rrf_k + match["semantic_rank"])
        fused.setdefault(match["id"], {"match": match, "score": 0.0})
        fused[match["id"]]["score"] += score

    for match in keyword_matches:
        score = 1.0 / (rrf_k + match["keyword_rank"])
        record = fused.setdefault(match["id"], {"match": match, "score": 0.0})
        record["score"] += score

        existing = record["match"]
        existing["keyword_rank"] = match["keyword_rank"]
        existing["lexical_score"] = match.get("lexical_score")

    ranked = sorted(fused.values(), key=lambda record: record["score"], reverse=True)

    matches = []
    for record in ranked[:top_k]:
        match = record["match"]
        match["hybrid_score"] = round(record["score"], 6)
        match["retrieval_type"] = "hybrid_rrf"

        if "distance" in match:
            semantic_conf = max(0.0, 1.0 - float(match["distance"]))
            lexical_bonus = min(0.12, float(match.get("lexical_score") or 0.0) * 0.22)
            confidence = min(0.99, semantic_conf + lexical_bonus)
        elif match.get("lexical_score") is not None:
            lex = float(match["lexical_score"])
            control_id = str(match.get("control_id", ""))
            if control_id and control_id.lower() in (query or "").lower():
                confidence = min(0.95, 0.58 + lex * 0.25)
            else:
                confidence = min(0.52, 0.25 + lex * 0.30)
        else:
            confidence = 0.45

        match["distance"] = match.get("distance", 1.0)
        match["confidence"] = round(confidence, 4)
        matches.append(match)

    return matches
