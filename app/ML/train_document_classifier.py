from pathlib import Path
import pandas as pd
import joblib

from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score

# Project paths
BASE_DIR = Path(__file__).resolve().parents[2]
DATASET_PATH = BASE_DIR / "data" / "Training" / "document_labels.csv"
MODEL_PATH = BASE_DIR / "models" / "document_classifier.joblib"

# Load training data
df = pd.read_csv(DATASET_PATH)

# Create ML pipeline
pipeline = Pipeline([
    ("tfidf", TfidfVectorizer(
        lowercase=True,
        ngram_range=(1, 2),
        sublinear_tf=True,
        max_features=8000,
    )),
    ("classifier", LogisticRegression(
        max_iter=1000,
        C=2.0,
        class_weight="balanced",
        random_state=42,
    ))
])

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
cv_f1 = cross_val_score(pipeline, df["text"], df["label"], cv=cv, scoring="f1_macro").mean()

# Train the classifier
pipeline.fit(df["text"], df["label"])

# Save the trained pipeline
MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
joblib.dump(pipeline, MODEL_PATH)

print("Document classifier trained successfully!")
print(f"Training examples: {len(df)} | 5-fold CV Macro-F1: {cv_f1:.4f}")
print(f"Classes: {list(pipeline.classes_)}")
print(f"Model saved to: {MODEL_PATH}")