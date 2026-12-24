# ReguLens

### Enterprise Compound AI & Stateful Agentic GRC Platform

[![ReguLens CI](https://github.com/CricGautam/ReguLens/actions/workflows/ci.yml/badge.svg)](https://github.com/CricGautam/ReguLens/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-HITL%20Orchestration-1D4ED8)
![Docker](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?logo=docker&logoColor=white)

**ReguLens** is a Compound AI Regulatory Compliance (GRC) intelligence platform built around a synthetic enterprise (**NovaCart**) and 5 regulatory frameworks (**DPDP Rules 2025**, **GDPR Art. 32**, **ISO/IEC 27001:2022**, **SOC 2**, and **CERT-In 2022**). It combines **LangGraph stateful multi-agent orchestration**, **Hybrid RAG with Reciprocal Rank Fusion (RRF)**, **3 cross-validated `scikit-learn` ML pipelines**, **spaCy/regex PII masking**, **selective local LLM reasoning (`Ollama / qwen3:4b`)**, and **enterprise RBAC + Audit Trail**.

> **Video Walkthrough:** *(https://drive.google.com/file/d/13iZUh7sVUDCkshAK805qSPHI5SuxtR0W/view?usp=drive_link)*

---

## 1. System Architecture

```mermaid
flowchart LR
    UI["Streamlit UI<br/>(Multi-Page + Floating RAG Chat)"] -->|"Bearer Auth + RBAC"| API["FastAPI Gateway<br/>(app/main.py, app/auth.py)"]
    API --> ING["Ingestion & PII Shield<br/>(PDF / MD / CSV · spaCy + Regex)"]
    ING --> CHROMA[("ChromaDB<br/>all-MiniLM-L6-v2")]
    API --> LG["LangGraph StateGraph<br/>(SqliteSaver Checkpoints)"]

    subgraph Agents["Stateful Compliance Workflow + 2 HITL Gates"]
        REG["Regulatory Agent"] --> POL["Policy Agent<br/>(Hybrid RRF + Borderline LLM)"]
        POL --> G1{{"HITL #1:<br/>MAPPING_REVIEW"}}
        G1 -->|"reject"| COR["Mapping Correction"] --> G1
        G1 -->|"approve"| EV["Evidence Agent"]
        EV --> G2{{"HITL #2:<br/>FINDINGS_REVIEW"}}
        G2 -->|"remediate"| REM["Remediation Agent"] --> EV
        G2 -->|"reject"| INV["Investigation"] --> EV
        G2 -->|"approve"| RISK["Risk Agent<br/>(Rules + ML Severity)"]
        RISK --> REP["Reporting Agent<br/>(Exec Narrative + ReportLab PDF)"]
    end

    LG --> Agents
    POL <--> CHROMA
    EV <--> SQL[("SQLite<br/>regulens.db")]
    REP --> SQL
    API <--> OLLAMA["Local Ollama<br/>(qwen3:4b + Fallback)"]
```

---

## 2. Core Capabilities

- **Multi-Format Ingestion & PII Shield (`app/document_processor.py`, `app/pii_shield.py`):**
  Consistent ingestion for `.pdf`, `.md`, and `.csv` files. Masks `PERSON` (spaCy NER), `EMAIL`, and Indian `PHONE` entities before saving processed text or indexing into ChromaDB.
- **Calibrated Hybrid RAG (`app/services/rag_service.py`):**
  Fuses dense cosine similarity (`all-MiniLM-L6-v2` + ChromaDB HNSW) with stop-word-filtered lexical & control-ID matching via Reciprocal Rank Fusion (`k = 60`), calibrated at the `0.55` threshold (`95.65%` TPR, `0.00%` FPR).
- **Stateful LangGraph Workflow & HITL (`app/Orchestration/compliance_graph.py`):**
  Persists `ComplianceState` to `regulens_checkpoints.db` (`SqliteSaver`), pauses via `interrupt()` at `MAPPING_REVIEW` and `FINDINGS_REVIEW`, and supports cyclic rework loops for mapping corrections, investigations, and remediation assignments.
- **Custom ML Pipelines & Selective Local LLM (`app/ML/`, `app/services/llm_service.py`):**
  Three TF-IDF + Logistic Regression pipelines (`document_classifier`, `query_router`, `risk_severity`), paired with local Ollama (`qwen3:4b`) for the floating cross-tab assistant, borderline mapping rationales, and single-pass executive report narratives (each with automatic deterministic fallbacks).
- **Enterprise GRC Governance (`app/auth.py`, `frontend/pages/`):**
  - **4-Role RBAC:** `Admin`, `Compliance Officer`, `Reviewer` (Analyst), and `Auditor` (read-only) with PBKDF2-SHA256 passwords and HMAC-SHA256 Bearer tokens.
  - **Owner-Locked Remediations:** Only the assigned remediation owner (or `Admin`) can update status/close a remediation task.
  - **Inherent vs. Residual Risk & Audit Trail:** Closing remediations dynamically reduces Residual Risk; chronological `review_decisions` are displayed in the UI and exported inside **ReportLab PDF** and JSON reports.

---

## 3. Measured Evaluation Benchmarks

Run `python evaluate_production_suite.py` (results saved in [evaluation_report.json](evaluation_report.json)):

| Component | Metric | Measured Result |
|---|---|---|
| **Hybrid RAG (23 queries)** | Recall@3 / Recall@5 / MRR / NDCG@5 | **`0.9130`** / **`0.9565`** / **`0.8565`** / **`0.8487`** |
| **RAG Threshold (`0.55`)** | True Positive Rate / False Positive Rate | **`95.65%`** TPR / **`0.00%`** FPR (`15.15 ms` avg) |
| **Risk Severity ML** | 5-Fold CV Accuracy / Macro-F1 | **`95.00%`** / **`0.9521`** (`7.08 ms` inference) |
| **Query Router ML** | 5-Fold CV Accuracy / Macro-F1 | **`77.50%`** / **`0.7785`** (`0.49 ms` inference) |
| **Document Classifier ML** | 5-Fold CV / Real-Doc Accuracy (34 files) | **`74.19%`** CV / **`82.35%`** Real Docs |
| **PII Shield** | Precision / Recall / F1 | **`1.0000`** / **`0.8571`** / **`0.9231`** (`18.0 ms`) |
| **Requirement Parsing** | Exact Match Across All 5 Regulations | **`5 / 5`** (`DPDP: 7, GDPR: 5, ISO: 5, SOC2: 5, CERT-In: 5`) |
| **LangGraph 2-HITL Graph** | End-to-End Execution Latency | **`274.35 ms`** |

---

## 4. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend & Visualization** | Streamlit, Altair, Pandas, Custom CSS + Floating JS Assistant |
| **Backend API & Security** | FastAPI, Uvicorn, Pydantic, PBKDF2-HMAC-SHA256, HMAC-SHA256 Bearer RBAC |
| **Orchestration** | LangGraph (`StateGraph`, `SqliteSaver`, `interrupt()` HITL) |
| **RAG & Embeddings** | ChromaDB (HNSW cosine), `sentence-transformers/all-MiniLM-L6-v2`, Hybrid RRF |
| **ML & NLP** | Scikit-learn (TF-IDF + Logistic Regression), spaCy (`en_core_web_sm`) |
| **Local LLM & Reporting** | Ollama (`qwen3:4b`) with deterministic fallback, ReportLab PDF, PDFPlumber |
| **DevOps & CI/CD** | Docker, Docker Compose, Nginx reverse proxy (`Dockerfile.hf`), GitHub Actions CI |

---

## 5. Quick Start

### Option A — Run Locally (Python 3.12)
```powershell
git clone https://github.com/CricGautam/ReguLens.git
cd ReguLens

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm

# Optional: pull local LLM for live chatbot & narrative phrasing
ollama pull qwen3:4b

# Train ML models & seed SQLite + ChromaDB
python app/ML/train_document_classifier.py
python app/ML/train_query_router.py
python app/ML/train_risk_severity.py
python seed_synthetic_dataset.py
```

Start **Backend** (Terminal 1) and **Frontend** (Terminal 2):
```powershell
python -m uvicorn app.main:app --reload
python -m streamlit run frontend/Home.py
```
Open `http://localhost:8501` (API docs at `http://127.0.0.1:8000/docs`).

### Option B — Run with Docker Compose
```bash
docker compose up --build
```
- UI: `http://localhost:8501` · API Docs: `http://localhost:8000/docs`

### Demo Accounts (Password: `regulens123`)
| Persona | Email | Role | Capabilities |
|---|---|---|---|
| **Aarav Mehta** | `aarav.mehta@novacart.example` | `Admin` | Full access, User/Org/Settings management, Benchmarks, Demo Reset |
| **Priya Nair** | `priya.nair@novacart.example` | `Compliance Officer` | Assessments, Human Review, Approve/Reject Policy Drafts |
| **Rohan Kulkarni** | `rohan.kulkarni@novacart.example` | `Reviewer` | Upload docs, Run Assessments, Submit Human Reviews, Update own remediations |
| **Gowtham** | `gowtham@novacart.example` | `Reviewer` | Assigned owner for remediation demos (`NC-ENC-001`) |
| **Kavya Iyer** | `kavya.iyer@novacart.example` | `Auditor` | Read-only inspection across dashboards, trackers, reports, and PDFs |

---

## 6. Roadmap

- [x] Multi-format ingestion (`.pdf`, `.md`, `.csv`) with spaCy/regex PII masking
- [x] Hybrid RAG (Semantic + Lexical RRF) with calibrated `0.55` threshold
- [x] 5-framework regulatory library (`DPDP Rule 6`, `GDPR Art. 32`, `ISO 27001`, `SOC 2`, `CERT-In`)
- [x] LangGraph stateful workflow with 2 HITL checkpoints and cyclic feedback loops
- [x] Custom ML models (Document Classifier, Query Router, Risk Severity) + `evaluate_production_suite.py`
- [x] 4-role RBAC, owner-locked remediations, Audit Trail, Inherent vs. Residual Risk, and PDF exports
- [x] Floating cross-tab RAG assistant + selective Ollama (`qwen3:4b`) executive narrative & rationale
- [x] Docker, Docker Compose, Nginx single-port config, and GitHub Actions CI
- [ ] Enterprise Postgres (`pgvector`) + automated SaaS evidence connectors (Okta, AWS Config, Jira)
- [ ] Cloud Run / ECS deployment with SSO (SAML/OIDC)

---

## Disclaimer

ReguLens is an independent engineering prototype using synthetic NovaCart business data. Outputs assist compliance analysis only—missing evidence does not independently establish a legal violation or replace formal audit/legal sign-off.
