from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = BASE_DIR / "models" / "risk_severity.joblib"


@lru_cache(maxsize=1)
def load_risk_model():
    if not MODEL_PATH.exists():
        return None
    return joblib.load(MODEL_PATH)


def predict_risk_severity(
    evidence_status: str,
    mapping_status: str,
    submitted_status: str | None,
    policy_gap: bool,
    evidence_confidence: float,
    text: str,
) -> dict | None:
    model = load_risk_model()
    if model is None:
        return None

    row = pd.DataFrame([{
        "evidence_status": evidence_status or "NO_EVIDENCE",
        "mapping_status": mapping_status or "MAPPED",
        "submitted_status": submitted_status or "NONE",
        "policy_gap": bool(policy_gap),
        "evidence_confidence": float(evidence_confidence),
        "text": text or "Unresolved compliance evidence",
    }])

    probabilities = model.predict_proba(row)[0]
    best_index = probabilities.argmax()

    return {
        "ml_severity": str(model.classes_[best_index]),
        "ml_confidence": round(float(probabilities[best_index]), 4),
        "model": "tfidf_logistic_risk_severity",
    }
