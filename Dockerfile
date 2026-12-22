FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Download spaCy NER model and cache MiniLM embedding model offline
RUN python -m spacy download en_core_web_sm && \
    python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

# Copy application code and training/synthetic data
COPY app/ ./app/
COPY frontend/ ./frontend/
COPY data/ ./data/
COPY .streamlit/ ./.streamlit/
COPY seed_synthetic_dataset.py reset_demo.py evaluation_report.json ./

# Train the 3 ML models and seed SQLite + ChromaDB inside the image
RUN python app/ML/train_document_classifier.py && \
    python app/ML/train_query_router.py && \
    python app/ML/train_risk_severity.py && \
    python seed_synthetic_dataset.py

EXPOSE 8000 8501

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]