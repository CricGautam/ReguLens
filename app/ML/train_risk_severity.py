from pathlib import Path
import joblib
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score


BASE_DIR = Path(__file__).resolve().parents[2]
DATASET_PATH = BASE_DIR / "data" / "Training" / "risk_severity_labels.csv"
MODEL_PATH = BASE_DIR / "models" / "risk_severity.joblib"

df = pd.read_csv(DATASET_PATH)

features = [
    "evidence_status",
    "mapping_status",
    "submitted_status",
    "policy_gap",
    "evidence_confidence",
    "text",
]

preprocessor = ColumnTransformer([
    ("evidence_status", OneHotEncoder(handle_unknown="ignore"), ["evidence_status"]),
    ("mapping_status", OneHotEncoder(handle_unknown="ignore"), ["mapping_status"]),
    ("submitted_status", OneHotEncoder(handle_unknown="ignore"), ["submitted_status"]),
    ("policy_gap", OneHotEncoder(handle_unknown="ignore"), ["policy_gap"]),
    ("evidence_confidence", "passthrough", ["evidence_confidence"]),
    ("text", TfidfVectorizer(lowercase=True, ngram_range=(1, 2), sublinear_tf=True), "text"),
])

pipeline = Pipeline([
    ("features", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000, C=2.0, class_weight="balanced", random_state=42)),
])

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
cv_f1 = cross_val_score(pipeline, df[features], df["label"], cv=cv, scoring="f1_macro").mean()

pipeline.fit(df[features], df["label"])

MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
joblib.dump(pipeline, MODEL_PATH)

print("ML Risk Severity model trained successfully")
print(f"Training samples: {len(df)} | 5-fold CV Macro-F1: {cv_f1:.4f}")
print("Classes:", list(pipeline.classes_))
print("Model saved to:", MODEL_PATH)
