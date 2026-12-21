"""Demonstration-grade retrieval evaluation for semantic, keyword, and hybrid RAG."""

from app.services.rag_service import (
    search_semantic,
    search_keyword,
    search_hybrid,
)


EVALUATION_CASES = [
    {
        "query": "Access Authorization NC-AC-002 approval before provisioning",
        "document_types": ["internal_policy"],
        "expected_source": "NC-POL-AC-Access_Control.md",
        "expected_control_id": "NC-AC-002",
    },
    {
        "query": "quarterly access review inactive accounts inappropriate privileges",
        "document_types": ["internal_policy"],
        "expected_source": "NC-POL-AC-Access_Control.md",
        "expected_control_id": "NC-AC-003",
    },
    {
        "query": "privileged accounts MFA individual identities NC-AC-004",
        "document_types": ["internal_policy"],
        "expected_source": "NC-POL-AC-Access_Control.md",
        "expected_control_id": "NC-AC-004",
    },
    {
        "query": "access revocation leaver notification four hours",
        "document_types": ["internal_policy"],
        "expected_source": "NC-POL-AC-Access_Control.md",
        "expected_control_id": "NC-AC-005",
    },
    {
        "query": "incident identification security incident response",
        "document_types": ["internal_policy"],
        "expected_source": "NC-POL-IR-Incident_Response.md",
        "expected_control_id": "NC-IR-001",
    },
    {
        "query": "encryption at rest customer personal data configuration",
        "document_types": ["internal_policy"],
        "expected_source": "NC-POL-ENC-Encryption.md",
        "expected_control_id": "NC-ENC-001",
    },
    {
        "query": "backup recovery restoration testing",
        "document_types": ["internal_policy"],
        "expected_source": "NC-POL-BAK-Backup_Recovery.md",
        "expected_control_id": "NC-BAK-001",
    },
    {
        "query": "access authorization evidence 2026-Q4 NC-AC-002",
        "document_types": ["audit_evidence", "risk_record", "unknown"],
        "expected_source": "access_authorization.csv",
        "expected_control_id": "NC-AC-002",
    },
    {
        "query": "quarterly access review evidence NC-AC-003 2026",
        "document_types": ["audit_evidence", "risk_record", "unknown"],
        "expected_source": "access_reviews.csv",
        "expected_control_id": "NC-AC-003",
    },
    {
        "query": "privileged access evidence monthly 2026-Q4 NC-AC-004",
        "document_types": ["audit_evidence", "risk_record", "unknown"],
        "expected_source": "privileged_access.csv",
        "expected_control_id": "NC-AC-004",
    },
]


def result_matches(case, result):
    source_match = case["expected_source"].lower() in str(result.get("source", "")).lower()
    control_match = str(result.get("control_id", "")).upper() == case["expected_control_id"]
    return source_match or control_match


def recall_at_k(results, case, k):
    return 1.0 if any(result_matches(case, result) for result in results[:k]) else 0.0


def reciprocal_rank(results, case):
    for rank, result in enumerate(results, start=1):
        if result_matches(case, result):
            return 1.0 / rank
    return 0.0


def evaluate(search_function, k=5):
    recall_scores = []
    reciprocal_ranks = []

    for case in EVALUATION_CASES:
        results = search_function(
            case["query"],
            top_k=k,
            document_types=case["document_types"],
        )
        recall_scores.append(recall_at_k(results, case, k))
        reciprocal_ranks.append(reciprocal_rank(results, case))

    count = len(EVALUATION_CASES)
    return {
        f"Recall@{k}": round(sum(recall_scores) / count, 4),
        "MRR": round(sum(reciprocal_ranks) / count, 4),
    }


if __name__ == "__main__":
    search_modes = {
        "Semantic": search_semantic,
        "Keyword": search_keyword,
        "Hybrid RRF": search_hybrid,
    }

    print("Hybrid RAG Retrieval Evaluation")
    print("=" * 36)
    for name, search_function in search_modes.items():
        print(f"{name}: {evaluate(search_function)}")
