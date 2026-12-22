import os
import requests
import streamlit as st

API_BASE_URL = os.environ.get("REGULENS_API_URL", "http://127.0.0.1:8000")


def _auth_headers() -> dict[str, str]:
    try:
        token = st.session_state.get("auth_token")
    except Exception:
        token = None
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def _request(method: str, url: str, **kwargs):
    headers = dict(kwargs.pop("headers", {}) or {})
    headers.update(_auth_headers())
    return requests.request(method, url, headers=headers, **kwargs)


def login_user(email: str, password: str):
    response = requests.post(
        f"{API_BASE_URL}/auth/login",
        json={"email": email, "password": password},
        timeout=15,
    )
    return _handle_response(response)


def get_demo_personas():
    response = requests.get(f"{API_BASE_URL}/auth/demo-personas", timeout=10)
    return _handle_response(response)


def get_current_user_profile():
    response = _request("GET", f"{API_BASE_URL}/auth/me", timeout=10)
    return _handle_response(response)


def _handle_response(response):
    try:
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text

        raise Exception(f"API Error ({response.status_code}): {detail}")


def health_check():
    response = _request("GET", 
        f"{API_BASE_URL}/health",
        timeout=10
    )
    return _handle_response(response)


def upload_document(uploaded_file, metadata=None):
    filename = uploaded_file.name
    lower_name = filename.lower()
    if lower_name.endswith(".md"):
        content_type = "text/markdown"
    elif lower_name.endswith(".csv"):
        content_type = "text/csv"
    else:
        content_type = "application/pdf"

    files = {
        "file": (
            filename,
            uploaded_file.getvalue(),
            content_type,
        )
    }

    response = _request("POST", 
        f"{API_BASE_URL}/documents/upload",
        files=files,
        data=metadata or {},
        timeout=120,
    )

    return _handle_response(response)


def run_assessment(query, document_id=None, rule_number=None, regulation_version_id=None):
    payload = {
        "query": query,
        "rule_number": rule_number,
    }

    if document_id is not None:
        payload["document_id"] = document_id
    if regulation_version_id is not None:
        payload["regulation_version_id"] = regulation_version_id

    response = _request("POST", 
        f"{API_BASE_URL}/assessments/run",
        json=payload,
        timeout=300
    )

    return _handle_response(response)


def resume_assessment(thread_id, decision):
    response = _request("POST", 
        f"{API_BASE_URL}/assessments/{thread_id}/resume",
        json=decision,
        timeout=300
    )

    return _handle_response(response)


def get_dashboard_overview():
    response = _request("GET", 
        f"{API_BASE_URL}/dashboard/overview",
        timeout=15
    )
    return _handle_response(response)

def get_assessment_dashboard_metrics():
    response = _request("GET", 
        f"{API_BASE_URL}/dashboard/assessment-metrics",
        timeout=30
    )
    return _handle_response(response)


def get_documents(limit=100):
    response = _request("GET", 
        f"{API_BASE_URL}/documents",
        params={"limit": limit},
        timeout=15
    )
    data = _handle_response(response)
    if isinstance(data, dict):
        return data.get("documents", [])
    return data

def get_assessments(limit=50):
    response = _request("GET", 
        f"{API_BASE_URL}/assessments",
        params={"limit": limit},
        timeout=30
    )
    return _handle_response(response)

def download_assessment_report(thread_id, export_format="pdf"):
    allowed_formats = {"pdf", "json"}
    if export_format not in allowed_formats:
        raise ValueError("export_format must be pdf or json")

    response = _request("GET", 
        f"{API_BASE_URL}/reports/{thread_id}/download.{export_format}",
        timeout=120,
    )
    response.raise_for_status()
    return response.content

def get_regulatory_library():
    response = _request("GET", 
        f"{API_BASE_URL}/regulations/library",
        timeout=15,
    )
    return _handle_response(response)


def get_regulatory_monitoring():
    response = _request("GET", 
        f"{API_BASE_URL}/regulations/monitoring",
        timeout=15,
    )
    return _handle_response(response)


def get_regulation_versions(regulation_id):
    response = _request("GET", 
        f"{API_BASE_URL}/regulations/{regulation_id}/versions",
        timeout=15,
    )
    return _handle_response(response)

def get_assessment_ready_regulations():
    response = _request("GET", 
        f"{API_BASE_URL}/regulations/assessment-ready",
        timeout=15,
    )
    return _handle_response(response)


def get_policy_changes():
    response = _request("GET", f"{API_BASE_URL}/policies/changes", timeout=15)
    return _handle_response(response)


def update_policy_draft_status(draft_id, status):
    response = _request("POST", 
        f"{API_BASE_URL}/policies/drafts/{draft_id}/status",
        json={"status": status},
        timeout=15,
    )
    return _handle_response(response)


def get_remediations(status=None, control_id=None):
    params = {}
    if status:
        params["status"] = status
    if control_id:
        params["control_id"] = control_id
    response = _request("GET", f"{API_BASE_URL}/remediations", params=params, timeout=15)
    return _handle_response(response)


def update_remediation(action_id, status, owner=None, due_date=None):
    payload = {"status": status}
    if owner is not None:
        payload["owner"] = owner
    if due_date is not None:
        payload["due_date"] = due_date
    response = _request("PATCH", 
        f"{API_BASE_URL}/remediations/{action_id}",
        json=payload,
        timeout=15,
    )
    return _handle_response(response)


def get_organization_profile():
    response = _request("GET", f"{API_BASE_URL}/admin/organization", timeout=15)
    return _handle_response(response)


def save_organization_profile(payload):
    response = _request("PUT", f"{API_BASE_URL}/admin/organization", json=payload, timeout=15)
    return _handle_response(response)


def get_users():
    response = _request("GET", f"{API_BASE_URL}/admin/users", timeout=15)
    return _handle_response(response)


def create_user(payload):
    response = _request("POST", f"{API_BASE_URL}/admin/users", json=payload, timeout=15)
    return _handle_response(response)


def update_user(user_id, payload):
    response = _request("PATCH", f"{API_BASE_URL}/admin/users/{user_id}", json=payload, timeout=15)
    return _handle_response(response)


def get_settings():
    response = _request("GET", f"{API_BASE_URL}/admin/settings", timeout=15)
    return _handle_response(response)


def save_settings(settings_dict):
    response = _request("PUT", 
        f"{API_BASE_URL}/admin/settings",
        json={"settings": settings_dict},
        timeout=15,
    )
    return _handle_response(response)


def reset_demo_state():
    response = _request("POST", f"{API_BASE_URL}/admin/demo-reset", timeout=15)
    return _handle_response(response)


def ask_chatbot(question, document_types=None, top_k=4, history=None):
    payload = {
        "question": question,
        "document_types": document_types,
        "top_k": top_k,
        "history": history or [],
    }
    response = _request("POST", f"{API_BASE_URL}/chat/ask", json=payload, timeout=130)
    return _handle_response(response)


def get_latest_reports():
    response = _request("GET", f"{API_BASE_URL}/reports/latest", timeout=15)
    return _handle_response(response)


def get_audit_trail(thread_id):
    response = _request("GET", f"{API_BASE_URL}/assessments/{thread_id}/audit-trail", timeout=15)
    return _handle_response(response)


def get_evaluation_metrics():
    response = _request("GET", f"{API_BASE_URL}/admin/evaluation-metrics", timeout=15)
    return _handle_response(response)

def process_document(document_id):
    response = _request("POST", 
        f"{API_BASE_URL}/documents/{document_id}/process",
        timeout=120,
    )
    return _handle_response(response)
