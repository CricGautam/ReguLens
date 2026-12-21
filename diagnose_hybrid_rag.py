from evaluate_hybrid_rag import EVALUATION_CASES, result_matches
from app.services.rag_service import search_semantic, search_keyword, search_hybrid

for case in EVALUATION_CASES:
    print("\nQUERY:", case["query"])
    print("EXPECTED:", case["expected_source"], case["expected_control_id"])
    for name, function in (
        ("semantic", search_semantic),
        ("keyword", search_keyword),
        ("hybrid", search_hybrid),
    ):
        results = function(case["query"], top_k=5, document_types=case["document_types"])
        print(name, [
            (
                result.get("source"),
                result.get("control_id"),
                result_matches(case, result),
            )
            for result in results
        ])
