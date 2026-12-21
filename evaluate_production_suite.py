"""Unified production evaluation suite for ReguLens (ML, Hybrid RAG, PII Shield, Parsing, Orchestration)."""

import json
import math
import sqlite3
import statistics
import time
from pathlib import Path
from uuid import uuid4

import joblib
import pandas as pd
from langgraph.types import Command
from sklearn.base import clone
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from app.Agents.evidence_agent import evidence_agent
from app.Agents.policy_agent import POLICY_MATCH_THRESHOLD, policy_agent
from app.Agents.regulatory_agent import regulatory_agent
from app.Agents.reporting_agent import reporting_agent
from app.Agents.risk_agent import risk_agent
from app.Orchestration.compliance_graph import compliance_graph
from app.document_processor import extract_document_text, extract_markdown_requirements
from app.pii_shield import detect_pii, mask_pii
from app.services.rag_service import search_hybrid, search_keyword, search_semantic

ROOT = Path(__file__).resolve().parent


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil((p / 100.0) * len(ordered))) - 1))
    return round(ordered[idx], 2)


# ---------------------------------------------------------------------------
# 1. ML MODELS EVALUATION
# ---------------------------------------------------------------------------

def _eval_sklearn_cv(name: str, csv_path: Path, model_path: Path, feature_cols: str | list[str], label_col: str = "label"):
    df = pd.read_csv(csv_path)
    pipeline = joblib.load(model_path)

    X = df[feature_cols]
    y = df[label_col]

    min_class_count = int(y.value_counts().min())
    n_splits = min(5, max(2, min_class_count))
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)

    preds = cross_val_predict(clone(pipeline), X, y, cv=cv)
    acc = accuracy_score(y, preds)
    macro_f1 = f1_score(y, preds, average="macro", zero_division=0)
    report = classification_report(y, preds, output_dict=True, zero_division=0)

    # Measure inference latency on full dataset
    t0 = time.perf_counter()
    for i in range(len(df)):
        sample = X.iloc[[i]] if isinstance(feature_cols, list) else [X.iloc[i]]
        pipeline.predict_proba(sample)
    elapsed_ms = ((time.perf_counter() - t0) * 1000.0) / max(len(df), 1)

    return {
        "model": name,
        "samples": int(len(df)),
        "classes": {str(k): int(v) for k, v in y.value_counts().to_dict().items()},
        "cv_folds": n_splits,
        "accuracy": round(float(acc), 4),
        "macro_f1": round(float(macro_f1), 4),
        "avg_inference_ms": round(elapsed_ms, 3),
        "per_class_f1": {
            str(cls): round(float(metrics["f1-score"]), 4)
            for cls, metrics in report.items()
            if cls not in {"accuracy", "macro avg", "weighted avg"}
        },
    }


def evaluate_ml_models():
    results = {
        "document_classifier": _eval_sklearn_cv(
            "document_classifier",
            ROOT / "data" / "Training" / "document_labels.csv",
            ROOT / "models" / "document_classifier.joblib",
            "text",
        ),
        "query_router": _eval_sklearn_cv(
            "query_router",
            ROOT / "data" / "Training" / "query_router_labels.csv",
            ROOT / "models" / "query_router.joblib",
            "query",
        ),
        "risk_severity": _eval_sklearn_cv(
            "risk_severity",
            ROOT / "data" / "Training" / "risk_severity_labels.csv",
            ROOT / "models" / "risk_severity.joblib",
            ["evidence_status", "mapping_status", "submitted_status", "policy_gap", "evidence_confidence", "text"],
        ),
    }

    # Real-world check: document_classifier on actual seeded documents in regulens.db
    doc_model = joblib.load(ROOT / "models" / "document_classifier.joblib")
    with sqlite3.connect(ROOT / "regulens.db") as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT id, filename, document_type, file_path
            FROM documents
            WHERE processing_status = 'processed'
              AND document_type IN ('regulation', 'internal_policy', 'audit_evidence')
              AND id >= 29
        """).fetchall()

    y_true, y_pred = [], []
    mismatches = []
    for row in rows:
        path = ROOT / row["file_path"]
        if not path.is_file():
            continue
        text = extract_document_text(path)
        pred = str(doc_model.predict([text])[0])
        y_true.append(row["document_type"])
        y_pred.append(pred)
        if pred != row["document_type"]:
            mismatches.append({"filename": row["filename"], "expected": row["document_type"], "predicted": pred})

    results["document_classifier_real_docs"] = {
        "tested_docs": len(y_true),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4) if y_true else 0.0,
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4) if y_true else 0.0,
        "mismatches": mismatches[:10],
    }
    return results


# ---------------------------------------------------------------------------
# 2. HYBRID RAG EVALUATION
# ---------------------------------------------------------------------------

RAG_BENCHMARK = [
    # Internal Policies (exact + paraphrased)
    {"query": "Access Authorization NC-AC-002 approval before provisioning", "document_types": ["internal_policy"], "expected_source": "NC-POL-AC-Access_Control.md", "expected_control_id": "NC-AC-002"},
    {"query": "quarterly access review inactive accounts inappropriate privileges", "document_types": ["internal_policy"], "expected_source": "NC-POL-AC-Access_Control.md", "expected_control_id": "NC-AC-003"},
    {"query": "How often does NovaCart review user access permissions?", "document_types": ["internal_policy"], "expected_source": "NC-POL-AC-Access_Control.md", "expected_control_id": "NC-AC-003"},
    {"query": "privileged accounts MFA individual identities NC-AC-004", "document_types": ["internal_policy"], "expected_source": "NC-POL-AC-Access_Control.md", "expected_control_id": "NC-AC-004"},
    {"query": "access revocation leaver notification four hours", "document_types": ["internal_policy"], "expected_source": "NC-POL-AC-Access_Control.md", "expected_control_id": "NC-AC-005"},
    {"query": "incident identification security incident response", "document_types": ["internal_policy"], "expected_source": "NC-POL-IR-Incident_Response.md", "expected_control_id": "NC-IR-001"},
    {"query": "encryption at rest customer personal data configuration", "document_types": ["internal_policy"], "expected_source": "NC-POL-ENC-Encryption.md", "expected_control_id": "NC-ENC-001"},
    {"query": "backup recovery restoration testing", "document_types": ["internal_policy"], "expected_source": "NC-POL-BAK-Backup_Recovery.md", "expected_control_id": "NC-BAK-001"},
    {"query": "data retention deletion personal data DPDP Rule 6", "document_types": ["internal_policy"], "expected_source": "NC-POL-DP-Data_Retention.md", "expected_control_id": "NC-DP-001"},
    {"query": "centralized logging monitoring retention 180 days CERT-In", "document_types": ["internal_policy"], "expected_source": "NC-POL-LOG-Logging_Monitoring.md", "expected_control_id": "NC-LOG-001"},
    {"query": "vendor third party risk assessment security review", "document_types": ["internal_policy"], "expected_source": "NC-POL-VEN-Vendor_Risk.md", "expected_control_id": "NC-VEN-001"},
    {"query": "vulnerability scanning patching remediation SLA", "document_types": ["internal_policy"], "expected_source": "NC-POL-VUL-Vulnerability.md", "expected_control_id": "NC-VUL-001"},
    {"query": "change management production deployment approval", "document_types": ["internal_policy"], "expected_source": "NC-POL-CHG-Change_Management.md", "expected_control_id": "NC-CHG-001"},
    {"query": "business continuity disaster recovery plan testing", "document_types": ["internal_policy"], "expected_source": "NC-POL-BCP-Business_Continuity.md", "expected_control_id": "NC-BCP-001"},
    {"query": "security awareness training annual completion", "document_types": ["internal_policy"], "expected_source": "NC-POL-TRN-Security_Awareness.md", "expected_control_id": "NC-TRN-001"},
    # Audit Evidence
    {"query": "access authorization evidence 2026-Q4 NC-AC-002", "document_types": ["audit_evidence"], "expected_source": "access_authorization.csv", "expected_control_id": "NC-AC-002"},
    {"query": "quarterly access review evidence NC-AC-003 2026", "document_types": ["audit_evidence"], "expected_source": "access_reviews.csv", "expected_control_id": "NC-AC-003"},
    {"query": "privileged access evidence monthly 2026-Q4 NC-AC-004", "document_types": ["audit_evidence"], "expected_source": "privileged_access.csv", "expected_control_id": "NC-AC-004"},
    {"query": "backup restoration test evidence 2026", "document_types": ["audit_evidence"], "expected_source": "backup_restoration.csv", "expected_control_id": "NC-BAK-001"},
    {"query": "security incident records response timeline", "document_types": ["audit_evidence"], "expected_source": "incident_records.csv", "expected_control_id": "NC-IR-001"},
    # Regulations
    {"query": "DPDP Rules 2025 Rule 6 reasonable security safeguards", "document_types": ["regulation"], "expected_source": "DPDP_Rules_2025_Rule_6.md", "expected_control_id": ""},
    {"query": "GDPR Article 32 security of processing encryption", "document_types": ["regulation"], "expected_source": "GDPR_Article_32.md", "expected_control_id": ""},
    {"query": "CERT-In 2022 6 hour incident reporting 180 day logs", "document_types": ["regulation"], "expected_source": "CERT_In_2022_Incident_Reporting.md", "expected_control_id": ""},
]

NEGATIVE_QUERIES = [
    {"query": "nuclear reactor cooling turbine inspection schedule", "document_types": ["internal_policy"]},
    {"query": "cafeteria lunch menu allergen pricing policy", "document_types": ["internal_policy"]},
    {"query": "aviation FAA pilot flight hour logbook requirements", "document_types": ["internal_policy"]},
]


def _match_source_or_control(case: dict, item: dict) -> bool:
    source_ok = case["expected_source"].lower() in str(item.get("source", "")).lower()
    ctrl = case["expected_control_id"]
    ctrl_ok = bool(ctrl) and str(item.get("control_id", "")).upper() == ctrl
    return source_ok or ctrl_ok


def _match_strict_control(case: dict, item: dict) -> bool:
    ctrl = case["expected_control_id"]
    if not ctrl:
        return case["expected_source"].lower() in str(item.get("source", "")).lower()
    return str(item.get("control_id", "")).upper() == ctrl


def _ndcg_at_k(results: list[dict], case: dict, k: int) -> float:
    rels = [1.0 if _match_source_or_control(case, item) else 0.0 for item in results[:k]]
    dcg = sum(rel / math.log2(rank + 1) for rank, rel in enumerate(rels, start=1) if rel > 0)
    ideal_hits = int(sum(rels))
    if ideal_hits == 0:
        return 0.0
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg


def evaluate_rag():
    modes = {
        "semantic": search_semantic,
        "keyword": search_keyword,
        "hybrid_rrf": search_hybrid,
    }
    summary = {}
    for mode_name, fn in modes.items():
        r1, r3, r5, strict3, mrrs, ndcgs, latencies = [], [], [], [], [], [], []
        for case in RAG_BENCHMARK:
            t0 = time.perf_counter()
            res = fn(case["query"], top_k=5, document_types=case["document_types"])
            latencies.append((time.perf_counter() - t0) * 1000.0)

            r1.append(1.0 if any(_match_source_or_control(case, x) for x in res[:1]) else 0.0)
            r3.append(1.0 if any(_match_source_or_control(case, x) for x in res[:3]) else 0.0)
            r5.append(1.0 if any(_match_source_or_control(case, x) for x in res[:5]) else 0.0)
            strict3.append(1.0 if any(_match_strict_control(case, x) for x in res[:3]) else 0.0)

            rr = 0.0
            for rank, item in enumerate(res, start=1):
                if _match_source_or_control(case, item):
                    rr = 1.0 / rank
                    break
            mrrs.append(rr)
            ndcgs.append(_ndcg_at_k(res, case, 5))

        n = len(RAG_BENCHMARK)
        summary[mode_name] = {
            "queries": n,
            "recall_at_1": round(sum(r1) / n, 4),
            "recall_at_3": round(sum(r3) / n, 4),
            "recall_at_5": round(sum(r5) / n, 4),
            "strict_control_at_3": round(sum(strict3) / n, 4),
            "mrr": round(sum(mrrs) / n, 4),
            "ndcg_at_5": round(sum(ndcgs) / n, 4),
            "avg_latency_ms": round(statistics.mean(latencies), 2),
            "p95_latency_ms": _percentile(latencies, 95),
        }

    # Threshold calibration on Hybrid RRF
    pos_confs = []
    for case in RAG_BENCHMARK:
        res = search_hybrid(case["query"], top_k=3, document_types=case["document_types"])
        pos_confs.append(max((float(x.get("confidence", 0.0)) for x in res), default=0.0))

    neg_confs = []
    for case in NEGATIVE_QUERIES:
        res = search_hybrid(case["query"], top_k=3, document_types=case["document_types"])
        neg_confs.append(max((float(x.get("confidence", 0.0)) for x in res), default=0.0))

    threshold_sweep = {}
    for th in (0.45, 0.50, 0.55, 0.60, 0.65):
        tpr = sum(1 for c in pos_confs if c >= th) / max(len(pos_confs), 1)
        fpr = sum(1 for c in neg_confs if c >= th) / max(len(neg_confs), 1)
        threshold_sweep[str(th)] = {"tpr": round(tpr, 4), "fpr": round(fpr, 4)}

    summary["threshold_calibration"] = {
        "current_threshold": POLICY_MATCH_THRESHOLD,
        "positive_min_conf": round(min(pos_confs), 4),
        "positive_avg_conf": round(statistics.mean(pos_confs), 4),
        "negative_max_conf": round(max(neg_confs), 4),
        "negative_avg_conf": round(statistics.mean(neg_confs), 4),
        "sweep": threshold_sweep,
    }
    return summary


# ---------------------------------------------------------------------------
# 3. PII SHIELD EVALUATION
# ---------------------------------------------------------------------------

PII_BENCHMARK = [
    {
        "text": "Approved by Priya Nair (priya.nair@novacart.example), phone +91 9876543210.",
        "expected": {("PERSON", "Priya Nair"), ("EMAIL", "priya.nair@novacart.example"), ("PHONE", "+91 9876543210")},
    },
    {
        "text": "Escalation contact: Rohan Kulkarni, rohan.k@vendor.co.in, mobile 9820112233.",
        "expected": {("PERSON", "Rohan Kulkarni"), ("EMAIL", "rohan.k@vendor.co.in"), ("PHONE", "9820112233")},
    },
    {
        "text": "NovaCart complies with DPDP Rules 2025 Rule 6 and GDPR Article 32 under ISO 27001.",
        "expected": set(),
    },
    {
        "text": "Control NC-AC-003 requires quarterly access reviews signed by Aarav Mehta.",
        "expected": {("PERSON", "Aarav Mehta")},
    },
]


def evaluate_pii_shield():
    tp = fp = fn = 0
    false_positives = []
    missed = []
    latencies = []

    for case in PII_BENCHMARK:
        t0 = time.perf_counter()
        detected = detect_pii(case["text"])
        _ = mask_pii(case["text"])
        latencies.append((time.perf_counter() - t0) * 1000.0)

        got = {(d["type"], d["value"]) for d in detected}
        exp = case["expected"]

        tp += len(got & exp)
        for item in got - exp:
            fp += 1
            false_positives.append(item)
        for item in exp - got:
            fn += 1
            missed.append(item)

    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    return {
        "samples": len(PII_BENCHMARK),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_positives": [list(x) for x in false_positives],
        "missed": [list(x) for x in missed],
        "avg_latency_ms": round(statistics.mean(latencies), 2),
    }


# ---------------------------------------------------------------------------
# 4. DOCUMENT PARSING & REQUIREMENT EXTRACTION
# ---------------------------------------------------------------------------

def evaluate_parsing():
    reg_docs = [
        (29, "DPDP_Rules_2025_Rule_6.md", 7),
        (30, "GDPR_Article_32.md", 5),
        (31, "ISO27001_2022_Access_Control.md", 5),
        (32, "SOC2_2022_Security.md", 5),
        (33, "CERT_In_2022_Incident_Reporting.md", 5),
    ]
    extracted_counts = {}
    for doc_id, fname, expected in reg_docs:
        path = ROOT / "data" / "synthetic" / "prototype" / "regulations" / fname
        reqs = extract_markdown_requirements(path, source_document_id=doc_id, source_document_name=fname)
        extracted_counts[fname] = {"extracted": len(reqs), "expected": expected, "exact_match": len(reqs) == expected}

    # Test PDF + CSV extraction yield
    csv_text = extract_document_text(ROOT / "data" / "synthetic" / "prototype" / "evidence" / "access_reviews.csv")
    pdf_files = list((ROOT / "data" / "raw").glob("*.pdf"))
    pdf_chars = len(extract_document_text(pdf_files[0])) if pdf_files else 0

    return {
        "regulations": extracted_counts,
        "all_5_exact": all(v["exact_match"] for v in extracted_counts.values()),
        "sample_csv_chars": len(csv_text),
        "sample_pdf_chars": pdf_chars,
    }


# ---------------------------------------------------------------------------
# 5. LANGGRAPH ORCHESTRATION LATENCY
# ---------------------------------------------------------------------------

def evaluate_orchestration():
    state = {"query": "Assess DPDP Rule 6 compliance.", "document_id": 29, "rule_number": 6}
    timings = {}

    for name, fn in (
        ("regulatory_agent", regulatory_agent),
        ("policy_agent", policy_agent),
        ("evidence_agent", evidence_agent),
        ("risk_agent", risk_agent),
        ("reporting_agent", reporting_agent),
    ):
        t0 = time.perf_counter()
        state.update(fn(state))
        timings[f"{name}_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

    # Full compiled graph HITL checkpoint timing (cleaned up immediately after)
    tid = f"eval-{uuid4()}"
    t0 = time.perf_counter()
    compliance_graph.invoke(
        {"query": "Eval DPDP Rule 6", "document_id": 29, "rule_number": 6},
        config={"configurable": {"thread_id": tid}},
    )
    compliance_graph.invoke(Command(resume={"action": "approve", "reason": "eval"}), config={"configurable": {"thread_id": tid}})
    res_end = compliance_graph.invoke(Command(resume={"action": "approve", "reason": "eval"}), config={"configurable": {"thread_id": tid}})
    timings["full_graph_with_2_hitl_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    timings["report_generated"] = bool(res_end.get("draft_report"))

    # Remove only the temporary evaluation thread from checkpoints
    with sqlite3.connect(ROOT / "regulens_checkpoints.db") as conn:
        conn.execute("DELETE FROM checkpoints WHERE thread_id = ?", (tid,))
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "checkpoint_writes" in tables:
            conn.execute("DELETE FROM checkpoint_writes WHERE thread_id = ?", (tid,))
        conn.commit()

    return timings


if __name__ == "__main__":
    print("Running ReguLens Production Evaluation Suite...")
    report = {
        "ml_models": evaluate_ml_models(),
        "rag": evaluate_rag(),
        "pii_shield": evaluate_pii_shield(),
        "parsing": evaluate_parsing(),
        "orchestration": evaluate_orchestration(),
    }
    out_path = ROOT / "evaluation_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"\nSaved full evaluation report to {out_path}")
