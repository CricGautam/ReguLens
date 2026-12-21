from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4
import sqlite3


from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from app.pii_shield import mask_pii
from app.auth import (
    APPROVER_ROLES,
    OPERATOR_ROLES,
    ROLE_ADMIN,
    ROLE_MANAGER,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)

from pydantic import BaseModel, Field
from app.ML.query_router_service import route_query
from app.Orchestration.compliance_graph import compliance_graph
from langgraph.types import Command

from app.database import (
    initialize_database,
    register_document,
    update_document_status,
    update_document_type,
    get_document_by_id,
    get_dashboard_overview,
    get_documents,
    sync_policy_drafts_for_thread,
    list_policy_changes,
    update_policy_draft_status,
    sync_remediation_actions_for_thread,
    list_remediation_actions,
    get_remediation_action_by_id,
    update_remediation_action,
    get_organization_profile,
    update_organization_profile,
    list_users,
    create_user,
    update_user,
    get_app_settings,
    update_app_settings,
    get_user_by_email,
    update_user_last_login,
    update_user_password,
    record_review_decision,
    upsert_latest_regulation_report,
    list_latest_regulation_reports,
    get_latest_regulation_report,
    get_audit_trail,
)
from app.services.report_service import build_assessment_pdf
from app.services.llm_service import ask_regulens
from app.document_processor import (
    SUPPORTED_DOCUMENT_EXTENSIONS,
    extract_document_text,
)
from app.classifier import classify_document
from app.ML.document_classifier_service import predict_document_type
from app.services.rag_service import index_text

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"


print("ReguLens API is ready to accept requests.")
@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="ReguLens API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=6)


@app.post("/auth/login")
def login(request: LoginRequest):
    user = get_user_by_email(request.email)
    if not user or not verify_password(request.password, user.get("password_hash")):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if user.get("status") != "ACTIVE":
        raise HTTPException(status_code=403, detail="User account is inactive")

    update_user_last_login(user["id"])
    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
            "status": user["status"],
        },
    }


@app.get("/auth/demo-personas")
def demo_personas():
    users = list_users()
    return {
        "personas": [
            {
                "name": u["name"],
                "email": u["email"],
                "role": u["role"],
            }
            for u in users
            if u.get("status") == "ACTIVE"
        ]
    }


@app.get("/auth/me")
def auth_me(current_user: dict = Depends(get_current_user)):
    return {"user": current_user}


@app.post("/auth/change-password")
def change_password(
    request: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
):
    user = get_user_by_email(current_user["email"])
    if not user or not verify_password(request.current_password, user.get("password_hash")):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    update_user_password(user["id"], hash_password(request.new_password))
    return {"message": "Password updated successfully"}


@app.get("/")
def root():
    return {"message": "ReguLens API is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/dashboard/overview")
def dashboard_overview(_: dict = Depends(get_current_user)):
    return get_dashboard_overview()

@app.get("/dashboard/assessment-metrics")
def assessment_dashboard_metrics(_: dict = Depends(get_current_user)):
    return get_assessment_dashboard_metrics()


@app.get("/documents")
def list_documents(limit: int = 100, _: dict = Depends(get_current_user)):
    if limit < 1 or limit > 500:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 500"
        )

    return {
        "documents": get_documents(limit)
    }


class QueryRequest(BaseModel):
    query: str = Field(min_length=1)


@app.post("/queries/route")
def predict_query_route(request: QueryRequest, _: dict = Depends(get_current_user)):
    return route_query(request.query)


@app.post("/documents/upload")
def upload_document(
    file: UploadFile = File(...),
    document_type_override: str | None = Form(default=None),
    _: dict = Depends(require_roles(*OPERATOR_ROLES)),
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required",
        )

    suffix = Path(file.filename).suffix.lower()
    if suffix not in SUPPORTED_DOCUMENT_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, Markdown (.md), and CSV (.csv) files are accepted",
        )

    document_id = None
    saved_raw_path = None
    saved_text_path = None

    try:
        # 1. Save the original file under data/raw
        unique_id = uuid4().hex
        saved_raw_path = RAW_DATA_DIR / f"{unique_id}{suffix}"

        with saved_raw_path.open("wb") as destination:
            while chunk := file.file.read(1024 * 1024):
                destination.write(chunk)

        # 2. Register the document metadata in SQLite
        document_id = register_document(
            filename=Path(file.filename).name,
            file_path=str(saved_raw_path.relative_to(PROJECT_ROOT).as_posix()),
            document_type=None,
        )

        update_document_status(document_id, "processing")

        # 3. Extract text from PDF, Markdown, or CSV
        extracted_text = extract_document_text(saved_raw_path)
        if not extracted_text.strip():
            raise ValueError("No extractable text found in the document.")

        # 4. Mask sensitive information
        masked_text = mask_pii(extracted_text)

        # 5. Classify the document (respect explicit override if provided)
        allowed_types = {"regulation", "internal_policy", "audit_evidence", "contract", "risk_record"}
        if document_type_override and document_type_override in allowed_types:
            document_type = document_type_override
            ml_prediction = predict_document_type(masked_text)
        else:
            document_type = classify_document(masked_text)
            ml_prediction = predict_document_type(masked_text)
            if document_type == "unknown" and ml_prediction and ml_prediction.get("predicted_type"):
                document_type = ml_prediction["predicted_type"]

        # 6. Save the masked text under data/processed
        saved_text_path = PROCESSED_DATA_DIR / f"{unique_id}.txt"
        saved_text_path.write_text(
            masked_text,
            encoding="utf-8",
        )

        # 7. Chunk and index in ChromaDB before marking processed
        chunk_count = index_text(
            masked_text,
            document_id=document_id,
            document_type=document_type,
            source_name=Path(file.filename).name,
        )
        if chunk_count <= 0:
            raise ValueError("Document indexing produced no chunks.")

        # 8. Save the classification and final status only after indexing succeeds
        update_document_type(document_id, document_type)
        update_document_status(document_id, "processed")

        return {
            "document_id": document_id,
            "filename": Path(file.filename).name,
            "document_type": document_type,
            "processing_status": "processed",
            "extracted_characters": len(extracted_text),
            "indexed_chunks": chunk_count,
            "processed_text_path": str(
                saved_text_path.relative_to(PROJECT_ROOT).as_posix(),
            ),
            "ml_prediction": ml_prediction,
            "message": "Document uploaded, extracted, masked, and indexed successfully"
        }

    except Exception as error:
        if document_id is not None:
            try:
                update_document_status(document_id, "failed")
            except Exception:
                pass

        if saved_text_path and saved_text_path.exists():
            saved_text_path.unlink()

        if document_id is None and saved_raw_path and saved_raw_path.exists():
            saved_raw_path.unlink()

        raise HTTPException(
            status_code=500,
            detail=f"Upload or document processing failed: {error}",
        ) from error

    finally:
        file.file.close()


@app.post("/documents/{document_id}/process")
def process_existing_document(
    document_id: int,
    _: dict = Depends(require_roles(*OPERATOR_ROLES)),
):
    """Process or re-index an already registered PDF, Markdown, or CSV document."""
    document = get_document_by_id(document_id)

    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    registered_path = (PROJECT_ROOT / document["file_path"]).resolve()
    raw_directory = RAW_DATA_DIR.resolve()
    synthetic_directory = (PROJECT_ROOT / "data" / "synthetic").resolve()

    is_allowed_location = (
        registered_path.is_relative_to(raw_directory)
        or registered_path.is_relative_to(synthetic_directory)
    )

    if (
        not is_allowed_location
        or registered_path.suffix.lower() not in SUPPORTED_DOCUMENT_EXTENSIONS
        or not registered_path.is_file()
    ):
        raise HTTPException(
            status_code=400,
            detail="Only registered PDF, Markdown, or CSV documents can be processed here",
        )

    try:
        update_document_status(document_id, "processing")

        extracted_text = extract_document_text(registered_path)
        if not extracted_text.strip():
            raise ValueError("No extractable text found in the document")

        masked_text = mask_pii(extracted_text)
        classified_type = classify_document(masked_text)
        ml_prediction = predict_document_type(masked_text)

        document_type = document.get("document_type") or classified_type
        if document_type == "unknown":
            if classified_type != "unknown":
                document_type = classified_type
            elif ml_prediction and ml_prediction.get("predicted_type"):
                document_type = ml_prediction["predicted_type"]

        processed_filename = (
            f"{registered_path.stem}.txt"
            if registered_path.is_relative_to(raw_directory)
            else f"{registered_path.stem}_{document_id}.txt"
        )
        saved_text_path = PROCESSED_DATA_DIR / processed_filename
        saved_text_path.write_text(masked_text, encoding="utf-8")

        chunk_count = index_text(
            text=masked_text,
            document_id=document_id,
            document_type=document_type,
            source_name=document["filename"],
        )
        if chunk_count <= 0:
            raise ValueError("Document indexing produced no chunks")

        update_document_type(document_id, document_type)
        update_document_status(document_id, "processed")

        return {
            "document_id": document_id,
            "filename": document["filename"],
            "document_type": document_type,
            "processing_status": "processed",
            "extracted_characters": len(extracted_text),
            "indexed_chunks": chunk_count,
            "processed_text_path": str(saved_text_path.relative_to(PROJECT_ROOT).as_posix()),
            "ml_prediction": ml_prediction,
            "message": "Existing document processed and indexed successfully",
        }

    except Exception as error:
        update_document_status(document_id, "failed")
        raise HTTPException(
            status_code=500,
            detail=f"Existing document processing failed: {error}",
        ) from error


def get_pending_interrupt(snapshot):
    for task in snapshot.tasks:
        if task.interrupts:
            return task.interrupts[0].value

    return None

def get_assessment_dashboard_metrics():
    checkpoint_db = PROJECT_ROOT / "regulens_checkpoints.db"

    with sqlite3.connect(checkpoint_db) as connection:
        thread_rows = connection.execute("""
            SELECT DISTINCT thread_id
            FROM checkpoints
        """).fetchall()

    metrics = {
        "total_assessments": 0,
        "pending_reviews": 0,
        "completed_assessments": 0,
        "in_progress_assessments": 0,
        "assessments_with_potential_gaps": 0
    }

    for row in thread_rows:
        thread_id = row[0]

        snapshot = compliance_graph.get_state({
            "configurable": {"thread_id": thread_id}
        })

        if not snapshot.values:
            continue

        metrics["total_assessments"] += 1

        review = get_pending_interrupt(snapshot)

        report = snapshot.values.get("draft_report")

        if review is not None:
            metrics["pending_reviews"] += 1

        elif report is not None:
            metrics["completed_assessments"] += 1

        else:
            metrics["in_progress_assessments"] += 1

        findings = snapshot.values.get("evidence_findings", [])

        has_potential_gap = any(
            finding.get("evidence_assessment", {}).get("status")
            in {"POTENTIAL_EVIDENCE_GAP", "INSUFFICIENT_EVIDENCE"}
            or finding.get("submitted_evidence_assessment", {}).get("status")
            == "INSUFFICIENT_EVIDENCE"
            for finding in findings
        )

        if has_potential_gap:
            metrics["assessments_with_potential_gaps"] += 1

    return metrics

def assessment_response(thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = compliance_graph.get_state(config)

    if not snapshot.values:
        raise HTTPException(
            status_code=404,
            detail="Assessment thread not found"
        )

    review = get_pending_interrupt(snapshot)

    if review is not None:
        return {
            "thread_id": thread_id,
            "status": "AWAITING_HUMAN_REVIEW",
            "review": review,
        }

    if snapshot.next:
        return {
            "thread_id": thread_id,
            "status": "IN_PROGRESS",
            "next_nodes": list(snapshot.next),
        }

    report = snapshot.values.get("draft_report")

    if report is not None:
        return {
            "thread_id": thread_id,
            "status": "COMPLETED",
            "report": report,
        }

    return {
        "thread_id": thread_id,
        "status": "INCOMPLETE",
    }


@app.get("/assessments")
def list_assessments(limit: int = 50, _: dict = Depends(get_current_user)):
    if limit < 1 or limit > 200:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 200"
        )

    checkpoint_db = PROJECT_ROOT / "regulens_checkpoints.db"

    with sqlite3.connect(checkpoint_db) as connection:
        rows = connection.execute("""
            SELECT thread_id
            FROM checkpoints
            GROUP BY thread_id
            ORDER BY MAX(rowid) DESC
            LIMIT ?
        """, (limit,)).fetchall()

    assessments = []

    for row in rows:
        thread_id = row[0]

        try:
            assessments.append(assessment_response(thread_id))
        except Exception as error:
            print(f"Could not recover assessment {thread_id}: {error}")

    return {"assessments": assessments}


class AssessmentRequest(BaseModel):
    query: str = Field(min_length=1)
    document_id: int = Field(gt=0)
    rule_number: int = Field(gt=0)


@app.post("/assessments/run")
def run_compliance_assessment(
    request: AssessmentRequest,
    _: dict = Depends(require_roles(*OPERATOR_ROLES)),
):

    # 1. Find the uploaded document in SQLite
    document = get_document_by_id(request.document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    # 2. Only processed regulations can be assessed
    if document["processing_status"] != "processed":
        raise HTTPException(
            status_code=400,
            detail="Document is not ready for assessment"
        )

    if document["document_type"] != "regulation":
        raise HTTPException(
            status_code=400,
            detail="Selected document is not classified as a regulation"
        )

    # 3. Resolve the registered file safely
    raw_directory = RAW_DATA_DIR.resolve()
    regulation_path = (
        PROJECT_ROOT / document["file_path"]
    ).resolve()

    allowed_directory = (
        raw_directory if document["file_path"].startswith("data/raw")
        else PROJECT_ROOT / "data"
    ).resolve()

    if (
        not regulation_path.is_relative_to(allowed_directory)
        or regulation_path.suffix.lower() not in {".pdf", ".md"}
        or not regulation_path.is_file()
    ):
        raise HTTPException(
            status_code=400,
            detail="Registered regulation file is invalid or unavailable"
        )

    
    # 4. Execute our existing LangGraph workflow
    thread_id = str(uuid4())

    compliance_graph.invoke(
        {
            "query": request.query,
            "document_id": request.document_id,
            "rule_number": request.rule_number
        },
        config={
            "configurable": {
                "thread_id": thread_id
            }
        }
    )

    snapshot = compliance_graph.get_state({"configurable": {"thread_id": thread_id}})
    sync_policy_drafts_for_thread(
        thread_id,
        snapshot.values.get("requirement_policy_mappings", []),
    )

    return assessment_response(thread_id)

class ReviewDecision(BaseModel):
    action: str | None = None
    reason: str | None = None
    policy_matches: list[dict] | None = None
    evidence_findings: list[dict] | None = None
    submitted_evidence_document_id: int | None = None
    submitted_evidence_control_id: str | None = None
    submitted_evidence_period: str | None = None
    remediation_owner: str | None = None
    remediation_due_date: str | None = None
    remediation_control_id: str | None = None



@app.post("/assessments/{thread_id}/resume")
def resume_compliance_assessment(
    thread_id: str,
    request: ReviewDecision,
    current_user: dict = Depends(require_roles(*OPERATOR_ROLES)),
):
    config = {"configurable": {"thread_id": thread_id}}

    snapshot = compliance_graph.get_state(config)

    if not snapshot.values:
        raise HTTPException(
            status_code=404,
            detail="Assessment thread not found"
        )

    review = get_pending_interrupt(snapshot)

    if not snapshot.next or review is None:
        raise HTTPException(
            status_code=409,
            detail="Assessment is not awaiting human input"
        )

    review_type = review.get("review_type")

    if review_type in {"MAPPING_REVIEW", "FINDINGS_REVIEW"}:
        allowed_actions = {"approve", "reject"} if review_type == "MAPPING_REVIEW" else {"approve", "reject", "remediate"}
        if request.action not in allowed_actions:
            raise HTTPException(status_code=400, detail="Invalid review action")

        if request.action in {"reject", "remediate"} and not (request.reason and request.reason.strip()):
            raise HTTPException(status_code=400, detail="A reason is required")

        decision = {"action": request.action, "reason": request.reason}

        if request.action == "remediate":
            if not all([request.remediation_owner, request.remediation_due_date, request.remediation_control_id]):
                raise HTTPException(status_code=400, detail="Remediation owner, due date, and control ID are required")
            decision.update({
                "owner": request.remediation_owner,
                "due_date": request.remediation_due_date,
                "control_id": request.remediation_control_id,
            })

    elif review_type == "MAPPING_CORRECTION":
        if request.policy_matches is None:
            raise HTTPException(
                status_code=400,
                detail="Corrected policy_matches are required"
            )

        decision = {
            "policy_matches": request.policy_matches
        }

    
    elif review_type == "FINDINGS_INVESTIGATION":
        if request.submitted_evidence_document_id is None:
            raise HTTPException(
                status_code=400,
                detail="Supporting evidence document ID is required"
            )

        if not request.submitted_evidence_control_id:
            raise HTTPException(
                status_code=400,
                detail="Control ID is required"
            )

        if not request.submitted_evidence_period:
            raise HTTPException(
                status_code=400,
                detail="Review period is required"
            )

        document = get_document_by_id(
            request.submitted_evidence_document_id
        )

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Supporting evidence document not found"
            )

        if document["processing_status"] != "processed":
            raise HTTPException(
                status_code=400,
                detail="Supporting evidence document is not processed"
            )

        decision = {
            "submitted_evidence_document_id": request.submitted_evidence_document_id,
            "submitted_evidence_control_id": request.submitted_evidence_control_id,
            "submitted_evidence_period": request.submitted_evidence_period
        }


    compliance_graph.invoke(
        Command(resume=decision),
        config=config,
    )

    record_review_decision(
        thread_id=thread_id,
        review_type=review_type or "UNKNOWN",
        action=request.action or review_type or "SUBMIT",
        reason=request.reason,
        payload=decision,
        actor_email=current_user["email"],
        actor_role=current_user["role"],
    )

    snapshot = compliance_graph.get_state(config)
    sync_policy_drafts_for_thread(
        thread_id,
        snapshot.values.get("requirement_policy_mappings", []),
    )
    sync_remediation_actions_for_thread(
        thread_id,
        snapshot.values.get("remediation_actions", []),
    )

    if not snapshot.next and snapshot.values.get("draft_report") is not None:
        doc_id = snapshot.values.get("document_id")
        doc = get_document_by_id(doc_id) if doc_id else None
        reg_name = (
            doc["filename"] if doc and doc.get("filename")
            else f"Regulation {doc_id or thread_id[:8]}"
        )
        upsert_latest_regulation_report(
            thread_id=thread_id,
            document_id=doc_id,
            regulation_name=reg_name,
            status="COMPLETED",
            report=snapshot.values["draft_report"],
            actor_email=current_user["email"],
            actor_role=current_user["role"],
        )

    print("NEXT NODES:", snapshot.next)

    for task in snapshot.tasks:
        print("TASK:", task.name)
        print("INTERRUPTS:", task.interrupts)

    return assessment_response(thread_id)

@app.get("/regulations/library")
def regulatory_library(_: dict = Depends(get_current_user)):
    """Return the canonical five-regulation library from SQLite."""
    with sqlite3.connect(PROJECT_ROOT / "regulens.db") as connection:
        connection.row_factory = sqlite3.Row
        regulations = connection.execute("""
            SELECT id, regulation_code, name, jurisdiction,
                   source_name, source_url, is_active
            FROM regulations
            WHERE is_active = 1
            ORDER BY id
        """).fetchall()

        results = []
        for regulation in regulations:
            canonical_id = regulation["id"]
            synthetic_count = connection.execute("""
                SELECT COUNT(*) AS count
                FROM synthetic_requirements
                WHERE regulation_id = ?
            """, (regulation["regulation_code"],)).fetchone()["count"]

            versions = connection.execute("""
                SELECT rv.id, rv.document_id, rv.version_label,
                       rv.publication_date, rv.effective_date,
                       rv.source_pdf_path, rv.status,
                       rv.processing_error, rv.requirement_count,
                       rv.created_at,
                       d.filename, d.processing_status
                FROM regulation_versions rv
                LEFT JOIN documents d ON d.id = rv.document_id
                WHERE rv.regulation_id = ?
                ORDER BY rv.created_at DESC, rv.id DESC
            """, (canonical_id,)).fetchall()

            version_results = []
            processed_versions = 0
            latest_status = None
            latest_activity = None

            for version in versions:
                status = version["status"] or version["processing_status"] or "uploaded"
                if status == "processed":
                    processed_versions += 1
                if latest_status is None:
                    latest_status = status
                    latest_activity = str(version["created_at"])

                version_results.append({
                    "id": version["id"],
                    "document_id": version["document_id"],
                    "version_label": version["version_label"],
                    "publication_date": version["publication_date"],
                    "effective_date": version["effective_date"],
                    "source_pdf_path": version["source_pdf_path"] or (
                        version["filename"] if version["filename"] else None
                    ),
                    "status": status,
                    "processing_error": version["processing_error"],
                    "requirement_count": (
                        version["requirement_count"]
                        if version["requirement_count"] is not None
                        else synthetic_count
                        if len(version_results) == 0
                        else 0
                    ),
                })

            results.append({
                "id": regulation["regulation_code"],
                "name": regulation["name"],
                "regulation_code": regulation["regulation_code"],
                "jurisdiction": regulation["jurisdiction"] or "Not specified",
                "source_name": regulation["source_name"],
                "source_url": regulation["source_url"],
                "version_count": len(version_results),
                "processed_versions": processed_versions,
                "latest_status": latest_status,
                "latest_requirement_count": synthetic_count,
                "latest_activity": latest_activity,
                "versions": version_results,
            })

    return {"regulations": results}


@app.get("/regulations/monitoring")
def regulatory_monitoring(_: dict = Depends(get_current_user)):
    library = regulatory_library()["regulations"]

    checkpoint_db = PROJECT_ROOT / "regulens_checkpoints.db"
    assessment_counts = {}
    if checkpoint_db.exists():
        with sqlite3.connect(checkpoint_db) as connection:
            for (thread_id,) in connection.execute(
                "SELECT DISTINCT thread_id FROM checkpoints"
            ).fetchall():
                snapshot = compliance_graph.get_state({
                    "configurable": {"thread_id": thread_id}
                })
                document_id = snapshot.values.get("document_id") if snapshot.values else None
                if document_id:
                    assessment_counts[document_id] = assessment_counts.get(document_id, 0) + 1

    regulations = []
    for regulation in library:
        regulations.append({
            "id": regulation["id"],
            "name": regulation["name"],
            "regulation_code": regulation["regulation_code"],
            "jurisdiction": regulation["jurisdiction"],
            "source_name": regulation["source_name"],
            "source_url": regulation["source_url"],
            "version_count": regulation["version_count"],
            "processed_versions": regulation["processed_versions"],
            "latest_status": regulation["latest_status"],
            "requirement_count": regulation["latest_requirement_count"],
            "assessment_count": sum(
                assessment_counts.get(version["document_id"], 0)
                for version in regulation["versions"]
            ),
            "latest_activity": regulation["latest_activity"],
        })

    return {"regulations": regulations}


@app.get("/regulations/{regulation_id}/versions")
def regulation_versions(regulation_id: str, _: dict = Depends(get_current_user)):
    for regulation in regulatory_library()["regulations"]:
        if regulation["id"] == regulation_id:
            return {"versions": regulation["versions"]}

    raise HTTPException(status_code=404, detail="Regulation not found")


@app.get("/regulations/assessment-ready")
def assessment_ready_regulations(_: dict = Depends(get_current_user)):
    library = regulatory_library()["regulations"]
    return {
        "regulations": [
            regulation for regulation in library
            if regulation["processed_versions"] > 0
        ]
    }


# --------------------------------------------------
# POLICY CHANGE TRACKER
# --------------------------------------------------


class PolicyDraftStatusRequest(BaseModel):
    status: str


@app.get("/policies/changes")
def get_policy_changes(_: dict = Depends(get_current_user)):
    return list_policy_changes()


@app.post("/policies/drafts/{draft_id}/status")
def set_policy_draft_status(
    draft_id: str,
    request: PolicyDraftStatusRequest,
    current_user: dict = Depends(require_roles(*APPROVER_ROLES)),
):
    try:
        updated = update_policy_draft_status(
            draft_id,
            request.status,
            actor_email=current_user["email"],
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    if updated is None:
        raise HTTPException(status_code=404, detail="Policy draft not found")
    return {"draft": updated}


# --------------------------------------------------
# REMEDIATION TRACKER
# --------------------------------------------------


class RemediationUpdateRequest(BaseModel):
    status: str
    owner: str | None = None
    due_date: str | None = None


@app.get("/remediations")
def get_remediations(
    status: str | None = None,
    control_id: str | None = None,
    _: dict = Depends(get_current_user),
):
    return {"remediations": list_remediation_actions(status=status, control_id=control_id)}


@app.patch("/remediations/{action_id}")
def patch_remediation(
    action_id: int,
    request: RemediationUpdateRequest,
    current_user: dict = Depends(require_roles(*OPERATOR_ROLES)),
):
    existing = get_remediation_action_by_id(action_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Remediation action not found")

    assigned_owner = (existing.get("owner") or "").strip().lower()
    is_owner = bool(assigned_owner) and assigned_owner in {
        current_user["name"].strip().lower(),
        current_user["email"].strip().lower(),
    }
    is_admin = current_user["role"] == ROLE_ADMIN
    is_manager = current_user["role"] == ROLE_MANAGER

    if request.status != existing.get("status") and not (is_owner or is_admin):
        raise HTTPException(
            status_code=403,
            detail=f"Only the assigned owner ({existing.get('owner') or 'Unassigned'}) or an Admin can update remediation status",
        )

    if (request.owner is not None or request.due_date is not None) and not (is_admin or is_manager):
        raise HTTPException(
            status_code=403,
            detail="Only Admin or Compliance Officer can reassign remediation owner or due date",
        )

    try:
        updated = update_remediation_action(
            action_id=action_id,
            status=request.status,
            owner=request.owner,
            due_date=request.due_date,
            actor_email=current_user["email"],
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return {"remediation": updated}


# --------------------------------------------------
# REPORT DOWNLOADS (PDF / JSON)
# --------------------------------------------------


@app.get("/assessments/{thread_id}/audit-trail")
def assessment_audit_trail(thread_id: str, _: dict = Depends(get_current_user)):
    return get_audit_trail(thread_id)


@app.get("/reports/latest")
def get_latest_reports(_: dict = Depends(get_current_user)):
    return {"reports": list_latest_regulation_reports()}


@app.get("/reports/{thread_id}/download.{export_format}")
def download_report(
    thread_id: str,
    export_format: str,
    _: dict = Depends(get_current_user),
):
    if export_format not in {"pdf", "json"}:
        raise HTTPException(status_code=400, detail="Unsupported export format")

    snapshot = compliance_graph.get_state({"configurable": {"thread_id": thread_id}})
    report = snapshot.values.get("draft_report") if snapshot.values else None
    if not report:
        saved = get_latest_regulation_report(thread_id)
        report = saved.get("report") if saved else None
    if not report:
        raise HTTPException(status_code=404, detail="Assessment report not found")

    if export_format == "json":
        import json

        return Response(
            content=json.dumps(report, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="regulens_report_{thread_id}.json"'},
        )

    pdf_bytes = build_assessment_pdf(thread_id, report, audit_trail=get_audit_trail(thread_id))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="regulens_report_{thread_id}.pdf"'},
    )


# --------------------------------------------------
# ADMINISTRATION (ORG PROFILE, USERS, SETTINGS)
# --------------------------------------------------


class OrganizationProfileRequest(BaseModel):
    org_name: str = Field(min_length=1)
    industry: str = Field(min_length=1)
    jurisdictions: str = Field(min_length=1)
    dpo_name: str = Field(min_length=1)
    dpo_email: str = Field(min_length=1)
    default_frameworks: str = Field(min_length=1)


@app.get("/admin/organization")
def get_admin_organization(_: dict = Depends(require_roles(ROLE_ADMIN))):
    return {"organization": get_organization_profile()}


@app.put("/admin/organization")
def put_admin_organization(
    request: OrganizationProfileRequest,
    _: dict = Depends(require_roles(ROLE_ADMIN)),
):
    updated = update_organization_profile(
        org_name=request.org_name,
        industry=request.industry,
        jurisdictions=request.jurisdictions,
        dpo_name=request.dpo_name,
        dpo_email=request.dpo_email,
        default_frameworks=request.default_frameworks,
    )
    return {"organization": updated}


class CreateUserRequest(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(min_length=3)
    role: str = Field(min_length=1)
    status: str = "ACTIVE"
    password: str = Field(default="regulens123", min_length=6)


class UpdateUserRequest(BaseModel):
    role: str | None = None
    status: str | None = None


@app.get("/admin/users")
def get_admin_users(_: dict = Depends(require_roles(ROLE_ADMIN))):
    return {"users": list_users()}


@app.post("/admin/users")
def post_admin_user(
    request: CreateUserRequest,
    _: dict = Depends(require_roles(ROLE_ADMIN)),
):
    try:
        user = create_user(
            name=request.name.strip(),
            email=request.email.strip(),
            role=request.role.strip(),
            status=request.status.strip(),
            password_hash=hash_password(request.password),
        )
        return {"user": user}
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=409, detail="A user with that email already exists") from error


@app.patch("/admin/users/{user_id}")
def patch_admin_user(
    user_id: int,
    request: UpdateUserRequest,
    _: dict = Depends(require_roles(ROLE_ADMIN)),
):
    updated = update_user(user_id, role=request.role, status=request.status)
    if updated is None:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": updated}


class SettingsUpdateRequest(BaseModel):
    settings: dict[str, str]


@app.get("/admin/settings")
def get_admin_settings(_: dict = Depends(require_roles(ROLE_ADMIN))):
    return {"settings": get_app_settings()}


@app.put("/admin/settings")
def put_admin_settings(
    request: SettingsUpdateRequest,
    _: dict = Depends(require_roles(ROLE_ADMIN)),
):
    return {"settings": update_app_settings(request.settings)}


@app.get("/admin/evaluation-metrics")
def get_admin_evaluation_metrics(_: dict = Depends(require_roles(ROLE_ADMIN))):
    import json

    report_path = PROJECT_ROOT / "evaluation_report.json"
    if not report_path.is_file():
        return {"available": False, "metrics": {}}
    return {"available": True, "metrics": json.loads(report_path.read_text(encoding="utf-8"))}


@app.post("/admin/demo-reset")
def admin_demo_reset(_: dict = Depends(require_roles(ROLE_ADMIN))):
    tables = (
        "assessment_mappings",
        "policy_drafts",
        "evidence_findings",
        "remediation_actions",
        "risk_scores",
        "review_decisions",
        "report_snapshots",
    )
    with sqlite3.connect(PROJECT_ROOT / "regulens.db") as connection:
        for table in tables:
            connection.execute(f"DELETE FROM {table}")
        connection.commit()

    checkpoint_db = PROJECT_ROOT / "regulens_checkpoints.db"
    if checkpoint_db.exists():
        with sqlite3.connect(checkpoint_db) as connection:
            connection.execute("DELETE FROM checkpoints")
            existing_tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if "checkpoint_writes" in existing_tables:
                connection.execute("DELETE FROM checkpoint_writes")
            connection.commit()

    return {"status": "reset", "message": "Transient assessment and checkpoint state cleared."}


# --------------------------------------------------
# COMPANY DOCS CHATBOT
# --------------------------------------------------


class ChatAskRequest(BaseModel):
    question: str = Field(min_length=1)
    document_types: list[str] | None = None
    top_k: int = Field(default=4, ge=1, le=10)
    history: list[dict[str, str]] | None = None


@app.post("/chat/ask")
def chat_ask(request: ChatAskRequest, _: dict = Depends(get_current_user)):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    try:
        query_route = route_query(question)
    except Exception:
        query_route = None

    result = ask_regulens(
        question=question,
        document_types=request.document_types,
        top_k=request.top_k,
        history=request.history,
    )
    result["query_route"] = query_route
    return result




