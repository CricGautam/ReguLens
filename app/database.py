import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).resolve().parent.parent / "regulens.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                document_type TEXT,
                file_path TEXT NOT NULL,
                processing_status TEXT NOT NULL DEFAULT 'uploaded',
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # New table for structured regulatory requirements
        connection.execute("""
            CREATE TABLE IF NOT EXISTS regulatory_requirements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                requirement_code TEXT UNIQUE NOT NULL,
                regulation_name TEXT NOT NULL,
                legal_reference TEXT NOT NULL,
                requirement_text TEXT NOT NULL,
                applicability TEXT,
                effective_date TEXT,
                expected_evidence TEXT,
                source_document TEXT,
                source_page INTEGER,
                parent_obligation TEXT,
                source_document_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.executescript("""
        CREATE TABLE IF NOT EXISTS regulations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            regulation_code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            jurisdiction TEXT,
            source_name TEXT,
            source_url TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS regulation_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            regulation_id INTEGER NOT NULL,
            document_id INTEGER,
            version_label TEXT NOT NULL,
            publication_date TEXT,
            effective_date TEXT,
            source_pdf_path TEXT,
            source_hash TEXT,
            status TEXT NOT NULL DEFAULT 'uploaded',
            processing_error TEXT,
            requirement_count INTEGER NOT NULL DEFAULT 0,
            parent_version_id INTEGER,
            processed_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (regulation_id) REFERENCES regulations(id),
            FOREIGN KEY (document_id) REFERENCES documents(id)
        );

        CREATE TABLE IF NOT EXISTS synthetic_requirements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            regulation_id TEXT NOT NULL,
            requirement_code TEXT UNIQUE NOT NULL,
            legal_reference TEXT,
            title TEXT,
            requirement_text TEXT NOT NULL,
            source_document TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (regulation_id) REFERENCES regulations(id)
        );

        CREATE TABLE IF NOT EXISTS synthetic_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mapping_id TEXT UNIQUE NOT NULL,
            regulation_id TEXT NOT NULL,
            legal_reference TEXT,
            requirement_code TEXT,
            control_id TEXT,
            control_name TEXT,
            policy_document TEXT,
            policy_status TEXT,
            expected_mapping_status TEXT,
            expected_evidence_status TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (regulation_id) REFERENCES regulations(id)
        );

        CREATE TABLE IF NOT EXISTS synthetic_evidence_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            control_id TEXT NOT NULL,
            control_name TEXT,
            evidence_document TEXT,
            required_period TEXT,
            required_frequency TEXT,
            expected_status TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS assessment_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            requirement_database_id INTEGER,
            requirement_code TEXT,
            legal_reference TEXT,
            mapping_status TEXT NOT NULL,
            confidence REAL,
            policy_matches TEXT,
            weak_matches TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS policy_drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            draft_id TEXT UNIQUE NOT NULL,
            thread_id TEXT NOT NULL,
            legal_reference TEXT,
            requirement_code TEXT,
            status TEXT NOT NULL DEFAULT 'PROPOSED_NOT_APPROVED',
            title TEXT,
            rationale TEXT,
            suggested_control_language TEXT,
            implementation_guidance TEXT,
            weak_matches TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            approved_at TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS evidence_findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            legal_reference TEXT,
            control_id TEXT,
            control_name TEXT,
            status TEXT,
            evidence_payload TEXT,
            source_type TEXT,
            source_document TEXT,
            source_page TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS remediation_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            legal_reference TEXT,
            control_id TEXT,
            action TEXT NOT NULL,
            owner TEXT,
            due_date TEXT,
            status TEXT NOT NULL DEFAULT 'OPEN',
            source_finding TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS risk_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            legal_reference TEXT,
            control_id TEXT,
            severity TEXT NOT NULL,
            score INTEGER NOT NULL,
            likelihood INTEGER NOT NULL,
            impact INTEGER NOT NULL,
            evidence_confidence REAL,
            policy_gap INTEGER NOT NULL DEFAULT 0,
            rationale TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS review_decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            review_type TEXT NOT NULL,
            action TEXT NOT NULL,
            reason TEXT,
            payload TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS report_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            status TEXT NOT NULL,
            report_payload TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS organization_profile (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            org_name TEXT NOT NULL,
            industry TEXT NOT NULL,
            jurisdictions TEXT NOT NULL,
            dpo_name TEXT NOT NULL,
            dpo_email TEXT NOT NULL,
            default_frameworks TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            role TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            password_hash TEXT,
            last_login_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            description TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        connection.execute("""
            INSERT OR IGNORE INTO organization_profile (
                id, org_name, industry, jurisdictions, dpo_name, dpo_email, default_frameworks
            ) VALUES (
                1,
                'NovaCart Technologies Pvt. Ltd.',
                'E-Commerce & Digital Payments',
                'India (DPDP / CERT-In), EU (GDPR), Global (ISO 27001 / SOC 2)',
                'Priya Nair',
                'dpo@novacart.example',
                'DPDP Rules 2025, GDPR Article 32, ISO/IEC 27001:2022, SOC 2, CERT-In 2022'
            )
        """)

        default_users = [
            ("Aarav Mehta", "aarav.mehta@novacart.example", "Admin", "ACTIVE"),
            ("Priya Nair", "priya.nair@novacart.example", "Compliance Officer", "ACTIVE"),
            ("Rohan Kulkarni", "rohan.kulkarni@novacart.example", "Reviewer", "ACTIVE"),
            ("Gowtham", "gowtham@novacart.example", "Reviewer", "ACTIVE"),
            ("Kavya Iyer", "kavya.iyer@novacart.example", "Auditor", "ACTIVE"),
        ]
        user_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(users)").fetchall()
        }
        if "password_hash" not in user_columns:
            connection.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
        if "last_login_at" not in user_columns:
            connection.execute("ALTER TABLE users ADD COLUMN last_login_at TIMESTAMP")

        draft_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(policy_drafts)").fetchall()
        }
        if "approved_by" not in draft_columns:
            connection.execute("ALTER TABLE policy_drafts ADD COLUMN approved_by TEXT")

        rem_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(remediation_actions)").fetchall()
        }
        if "updated_by" not in rem_columns:
            connection.execute("ALTER TABLE remediation_actions ADD COLUMN updated_by TEXT")

        rev_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(review_decisions)").fetchall()
        }
        if "actor_email" not in rev_columns:
            connection.execute("ALTER TABLE review_decisions ADD COLUMN actor_email TEXT")
        if "actor_role" not in rev_columns:
            connection.execute("ALTER TABLE review_decisions ADD COLUMN actor_role TEXT")

        req_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(regulatory_requirements)").fetchall()
        }
        if "source_document" not in req_columns:
            connection.execute("ALTER TABLE regulatory_requirements ADD COLUMN source_document TEXT")
        if "source_page" not in req_columns:
            connection.execute("ALTER TABLE regulatory_requirements ADD COLUMN source_page INTEGER")
        if "parent_obligation" not in req_columns:
            connection.execute("ALTER TABLE regulatory_requirements ADD COLUMN parent_obligation TEXT")
        if "source_document_id" not in req_columns:
            connection.execute("ALTER TABLE regulatory_requirements ADD COLUMN source_document_id INTEGER")

        reg_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(regulations)").fetchall()
        }
        if "is_active" not in reg_columns:
            connection.execute("ALTER TABLE regulations ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1")

        ver_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(regulation_versions)").fetchall()
        }
        if "requirement_count" not in ver_columns:
            connection.execute("ALTER TABLE regulation_versions ADD COLUMN requirement_count INTEGER NOT NULL DEFAULT 0")
        if "source_hash" not in ver_columns:
            connection.execute("ALTER TABLE regulation_versions ADD COLUMN source_hash TEXT")
        if "parent_version_id" not in ver_columns:
            connection.execute("ALTER TABLE regulation_versions ADD COLUMN parent_version_id INTEGER")
        if "processed_at" not in ver_columns:
            connection.execute("ALTER TABLE regulation_versions ADD COLUMN processed_at TIMESTAMP")

        snap_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(report_snapshots)").fetchall()
        }
        if "document_id" not in snap_columns:
            connection.execute("ALTER TABLE report_snapshots ADD COLUMN document_id INTEGER")
        if "regulation_name" not in snap_columns:
            connection.execute("ALTER TABLE report_snapshots ADD COLUMN regulation_name TEXT")
        if "total_gaps" not in snap_columns:
            connection.execute("ALTER TABLE report_snapshots ADD COLUMN total_gaps INTEGER DEFAULT 0")
        if "risky_gaps" not in snap_columns:
            connection.execute("ALTER TABLE report_snapshots ADD COLUMN risky_gaps INTEGER DEFAULT 0")
        if "responsible_actor" not in snap_columns:
            connection.execute("ALTER TABLE report_snapshots ADD COLUMN responsible_actor TEXT")
        if "responsible_role" not in snap_columns:
            connection.execute("ALTER TABLE report_snapshots ADD COLUMN responsible_role TEXT")

        import hashlib
        import secrets

        def _default_hash(pw: str = "regulens123") -> str:
            salt = secrets.token_hex(16)
            digest = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 100_000)
            return f"pbkdf2_sha256${salt}${digest.hex()}"

        for name, email, role, status in default_users:
            connection.execute("""
                INSERT OR IGNORE INTO users (name, email, role, status, password_hash)
                VALUES (?, ?, ?, ?, ?)
            """, (name, email, role, status, _default_hash()))
        connection.execute("""
            UPDATE users
            SET password_hash = ?
            WHERE password_hash IS NULL OR password_hash = ''
        """, (_default_hash(),))

        default_settings = [
            ("policy_match_threshold", "0.55", "Minimum hybrid RAG confidence for automatic policy mapping"),
            ("chunk_size", "900", "Character length per ChromaDB text chunk"),
            ("chunk_overlap", "120", "Character overlap between adjacent chunks"),
            ("ollama_model", "qwen3:4b", "Local Ollama model used for compliance Q&A"),
            ("pii_masking_enabled", "true", "Mask PERSON, EMAIL, and PHONE entities before indexing"),
        ]
        for key, value, description in default_settings:
            connection.execute("""
                INSERT OR IGNORE INTO app_settings (key, value, description)
                VALUES (?, ?, ?)
            """, (key, value, description))


def register_document(filename: str, file_path: str, document_type: str | None = None):
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO documents (filename, document_type, file_path)
            VALUES (?, ?, ?)
            """,
            (filename, document_type, file_path),
        )

        return cursor.lastrowid


def update_document_status(document_id: int, status: str):
    allowed_statuses = {
        "uploaded",
        "processing",
        "processed",
        "failed",
    }

    if status not in allowed_statuses:
        raise ValueError(f"Invalid processing status: {status}")

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE documents
            SET processing_status = ?
            WHERE id = ?
            """,
            (status, document_id),
        )

        if cursor.rowcount == 0:
            raise ValueError(f"Document ID {document_id} not found")


def update_document_type(document_id: int, document_type: str):
    allowed_types = {
        "regulation",
        "internal_policy",
        "contract",
        "audit_evidence",
        "risk_record",
        "unknown",
    }

    if document_type not in allowed_types:
        raise ValueError(f"Invalid document type: {document_type}")

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE documents
            SET document_type = ?
            WHERE id = ?
            """,
            (document_type, document_id),
        )

        if cursor.rowcount == 0:
            raise ValueError(f"Document ID {document_id} not found")

def create_regulatory_requirements_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS regulatory_requirements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            requirement_code TEXT UNIQUE NOT NULL,
            regulation_name TEXT NOT NULL,
            legal_reference TEXT NOT NULL,
            requirement_text TEXT NOT NULL,
            applicability TEXT,
            effective_date TEXT,
            expected_evidence TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()

def add_regulatory_requirement(
    requirement_code,
    regulation_name,
    legal_reference,
    requirement_text,
    applicability,
    effective_date,
    expected_evidence
):
    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO regulatory_requirements (
                requirement_code,
                regulation_name,
                legal_reference,
                requirement_text,
                applicability,
                effective_date,
                expected_evidence
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            requirement_code,
            regulation_name,
            legal_reference,
            requirement_text,
            applicability,
            effective_date,
            expected_evidence
        ))

        return cursor.lastrowid

def add_requirement_source_columns():
    with get_connection() as connection:
        existing_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(regulatory_requirements)"
            ).fetchall()
        }

        if "source_document" not in existing_columns:
            connection.execute("""
                ALTER TABLE regulatory_requirements
                ADD COLUMN source_document TEXT
            """)

        if "source_page" not in existing_columns:
            connection.execute("""
                ALTER TABLE regulatory_requirements
                ADD COLUMN source_page INTEGER
            """)



def save_regulatory_requirement(
    requirement_code,
    regulation_name,
    legal_reference,
    requirement_text,
    applicability,
    effective_date,
    expected_evidence,
    source_document,
    source_page,
    source_document_id=None
):
    with get_connection() as connection:

        # Check for an existing requirement from this same source document.
        if source_document_id is not None:
            existing = connection.execute("""
                SELECT id
                FROM regulatory_requirements
                WHERE source_document_id = ?
                  AND legal_reference = ?
            """, (
                source_document_id,
                legal_reference
            )).fetchone()
        else:
            existing = connection.execute("""
                SELECT id
                FROM regulatory_requirements
                WHERE regulation_name = ?
                  AND legal_reference = ?
            """, (
                regulation_name,
                legal_reference
            )).fetchone()

        if existing:
            return {
                "status": "already_exists",
                "id": existing["id"]
            }

        cursor = connection.execute("""
            INSERT INTO regulatory_requirements (
                requirement_code,
                regulation_name,
                legal_reference,
                requirement_text,
                applicability,
                effective_date,
                expected_evidence,
                source_document,
                source_page,
                source_document_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            requirement_code,
            regulation_name,
            legal_reference,
            requirement_text,
            applicability,
            effective_date,
            expected_evidence,
            source_document,
            source_page,
            source_document_id
        ))

        return {
            "status": "inserted",
            "id": cursor.lastrowid
        }

def add_parent_obligation_column():
    with get_connection() as connection:
        existing_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(regulatory_requirements)"
            ).fetchall()
        }

        if "parent_obligation" not in existing_columns:
            connection.execute("""
                ALTER TABLE regulatory_requirements
                ADD COLUMN parent_obligation TEXT
            """)
            print("parent_obligation column added")
        else:
            print("parent_obligation column already exists")

def update_requirement_parent_obligation(
    regulation_name,
    legal_reference,
    parent_obligation
):
    with get_connection() as connection:
        cursor = connection.execute("""
            UPDATE regulatory_requirements
            SET parent_obligation = ?
            WHERE regulation_name = ?
              AND legal_reference = ?
        """, (
            parent_obligation,
            regulation_name,
            legal_reference
        ))

        return cursor.rowcount


def get_document_by_id(document_id: int):
    with get_connection() as connection:
        document = connection.execute(
            """
            SELECT id, filename, document_type,
                   file_path, processing_status
            FROM documents
            WHERE id = ?
            """,
            (document_id,)
        ).fetchone()

        return dict(document) if document else None


def get_dashboard_overview():
    with get_connection() as connection:

        document_counts = connection.execute("""
            SELECT
                COUNT(*) AS total_documents,
                SUM(CASE WHEN processing_status = 'processed'
                    THEN 1 ELSE 0 END) AS processed_documents,
                SUM(CASE WHEN processing_status = 'processing'
                    THEN 1 ELSE 0 END) AS processing_documents,
                SUM(CASE WHEN processing_status = 'failed'
                    THEN 1 ELSE 0 END) AS failed_documents,
                SUM(CASE WHEN processing_status = 'uploaded'
                    THEN 1 ELSE 0 END) AS uploaded_documents
            FROM documents
        """).fetchone()

        document_types = connection.execute("""
            SELECT
                COALESCE(document_type, 'unclassified') AS document_type,
                COUNT(*) AS count
            FROM documents
            GROUP BY document_type
            ORDER BY count DESC
        """).fetchall()

        requirement_count = connection.execute("""
            SELECT COUNT(*) AS total_requirements
            FROM regulatory_requirements
        """).fetchone()

        recent_documents = connection.execute("""
            SELECT
                id,
                filename,
                document_type,
                processing_status,
                uploaded_at
            FROM documents
            ORDER BY uploaded_at DESC, id DESC
            LIMIT 5
        """).fetchall()

        return {
            "documents": dict(document_counts),
            "document_types": [
                dict(row) for row in document_types
            ],
            "total_regulatory_requirements":
                requirement_count["total_requirements"],
            "recent_documents": [
                dict(row) for row in recent_documents
            ]
        }


def get_documents(limit: int = 100):
    with get_connection() as connection:

        documents = connection.execute("""
            SELECT
                id,
                filename,
                document_type,
                file_path,
                processing_status,
                uploaded_at
            FROM documents
            ORDER BY uploaded_at DESC, id DESC
            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(row) for row in documents]


def sync_policy_drafts_for_thread(thread_id: str, mappings: list[dict]):
    """Persist any generated policy drafts for an assessment thread."""
    import json

    with get_connection() as connection:
        for mapping in mappings or []:
            draft = mapping.get("policy_draft")
            if not isinstance(draft, dict) or not draft.get("draft_id"):
                continue

            connection.execute("""
                INSERT OR IGNORE INTO policy_drafts (
                    draft_id, thread_id, legal_reference, requirement_code,
                    status, title, rationale, suggested_control_language,
                    implementation_guidance, weak_matches
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                draft["draft_id"],
                thread_id,
                draft.get("legal_reference"),
                draft.get("requirement_code"),
                draft.get("status", "PROPOSED_NOT_APPROVED"),
                draft.get("title"),
                draft.get("rationale"),
                draft.get("suggested_control_language"),
                draft.get("implementation_guidance"),
                json.dumps(draft.get("weak_matches", [])),
            ))
        connection.commit()


def list_policy_changes():
    with get_connection() as connection:
        drafts = connection.execute("""
            SELECT
                id, draft_id, thread_id, legal_reference, requirement_code,
                status, title, rationale, suggested_control_language,
                implementation_guidance, approved_by, created_at, approved_at
            FROM policy_drafts
            ORDER BY created_at DESC, id DESC
        """).fetchall()

        policies = connection.execute("""
            SELECT id, filename, file_path, processing_status, uploaded_at
            FROM documents
            WHERE document_type = 'internal_policy'
            ORDER BY uploaded_at DESC, id DESC
        """).fetchall()

        return {
            "drafts": [dict(row) for row in drafts],
            "policies": [dict(row) for row in policies],
        }


def update_policy_draft_status(draft_id: str, status: str, actor_email: str | None = None):
    allowed = {"PROPOSED_NOT_APPROVED", "APPROVED", "REJECTED"}
    if status not in allowed:
        raise ValueError(f"Invalid draft status: {status}")

    with get_connection() as connection:
        if status == "APPROVED":
            cursor = connection.execute("""
                UPDATE policy_drafts
                SET status = ?, approved_by = ?, approved_at = CURRENT_TIMESTAMP
                WHERE draft_id = ?
            """, (status, actor_email, draft_id))
        else:
            cursor = connection.execute("""
                UPDATE policy_drafts
                SET status = ?, approved_by = ?, approved_at = NULL
                WHERE draft_id = ?
            """, (status, actor_email, draft_id))
        connection.commit()

        if cursor.rowcount == 0:
            return None

        row = connection.execute(
            "SELECT * FROM policy_drafts WHERE draft_id = ?",
            (draft_id,),
        ).fetchone()
        return dict(row) if row else None


def sync_remediation_actions_for_thread(thread_id: str, actions: list[dict]):
    """Persist remediation actions from an assessment thread without duplicating."""
    with get_connection() as connection:
        for item in actions or []:
            control_id = item.get("control_id", "")
            action_text = item.get("action", "Remediate identified evidence gap")
            owner = item.get("owner", "Unassigned")
            due_date = item.get("due_date", "Not set")
            source_finding = item.get("source_finding", "")
            status = item.get("status", "OPEN")

            exists = connection.execute("""
                SELECT id FROM remediation_actions
                WHERE thread_id = ? AND control_id = ? AND action = ? AND owner = ? AND due_date = ?
                LIMIT 1
            """, (thread_id, control_id, action_text, owner, due_date)).fetchone()

            if not exists:
                connection.execute("""
                    INSERT INTO remediation_actions (
                        thread_id, control_id, action, owner, due_date, status, source_finding
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (thread_id, control_id, action_text, owner, due_date, status, source_finding))
        connection.commit()


def list_remediation_actions(status: str | None = None, control_id: str | None = None):
    query = "SELECT * FROM remediation_actions WHERE 1=1"
    params = []
    if status:
        query += " AND status = ?"
        params.append(status)
    if control_id:
        query += " AND control_id = ?"
        params.append(control_id)
    query += " ORDER BY created_at DESC, id DESC"

    with get_connection() as connection:
        rows = connection.execute(query, tuple(params)).fetchall()
        return [dict(row) for row in rows]


def get_remediation_action_by_id(action_id: int):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM remediation_actions WHERE id = ?",
            (action_id,),
        ).fetchone()
        return dict(row) if row else None


def update_remediation_action(
    action_id: int,
    status: str,
    owner: str | None = None,
    due_date: str | None = None,
    actor_email: str | None = None,
):
    allowed = {"OPEN", "IN_PROGRESS", "CLOSED"}
    if status not in allowed:
        raise ValueError(f"Invalid remediation status: {status}")

    with get_connection() as connection:
        existing = connection.execute(
            "SELECT * FROM remediation_actions WHERE id = ?",
            (action_id,),
        ).fetchone()
        if not existing:
            return None

        new_owner = owner if owner is not None else existing["owner"]
        new_due = due_date if due_date is not None else existing["due_date"]

        if status == "CLOSED":
            connection.execute("""
                UPDATE remediation_actions
                SET status = ?, owner = ?, due_date = ?, updated_by = ?, resolved_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (status, new_owner, new_due, actor_email, action_id))
        else:
            connection.execute("""
                UPDATE remediation_actions
                SET status = ?, owner = ?, due_date = ?, updated_by = ?, resolved_at = NULL
                WHERE id = ?
            """, (status, new_owner, new_due, actor_email, action_id))
        connection.commit()

        row = connection.execute(
            "SELECT * FROM remediation_actions WHERE id = ?",
            (action_id,),
        ).fetchone()
        return dict(row) if row else None


def get_organization_profile():
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM organization_profile WHERE id = 1"
        ).fetchone()
        return dict(row) if row else {}


def update_organization_profile(
    org_name: str,
    industry: str,
    jurisdictions: str,
    dpo_name: str,
    dpo_email: str,
    default_frameworks: str,
):
    with get_connection() as connection:
        connection.execute("""
            UPDATE organization_profile
            SET org_name = ?, industry = ?, jurisdictions = ?,
                dpo_name = ?, dpo_email = ?, default_frameworks = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = 1
        """, (org_name, industry, jurisdictions, dpo_name, dpo_email, default_frameworks))
        connection.commit()
        return get_organization_profile()


def record_review_decision(
    thread_id: str,
    review_type: str,
    action: str,
    reason: str | None = None,
    payload: dict | None = None,
    actor_email: str | None = None,
    actor_role: str | None = None,
):
    import json

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO review_decisions (
                thread_id, review_type, action, reason, payload, actor_email, actor_role
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            thread_id,
            review_type,
            action,
            reason,
            json.dumps(payload or {}),
            actor_email,
            actor_role,
        ))
        connection.commit()


def list_users():
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT id, name, email, role, status, last_login_at, created_at FROM users ORDER BY id ASC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_user_by_email(email: str):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(?)",
            (email.strip(),),
        ).fetchone()
        return dict(row) if row else None


def get_user_by_id(user_id: int):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None


def update_user_last_login(user_id: int):
    with get_connection() as connection:
        connection.execute(
            "UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE id = ?",
            (user_id,),
        )
        connection.commit()


def update_user_password(user_id: int, password_hash: str):
    with get_connection() as connection:
        connection.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (password_hash, user_id),
        )
        connection.commit()


def create_user(
    name: str,
    email: str,
    role: str,
    status: str = "ACTIVE",
    password_hash: str | None = None,
):
    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO users (name, email, role, status, password_hash)
            VALUES (?, ?, ?, ?, ?)
        """, (name, email, role, status, password_hash))
        connection.commit()
        row = connection.execute(
            "SELECT id, name, email, role, status, last_login_at, created_at FROM users WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return dict(row)


def update_user(user_id: int, role: str | None = None, status: str | None = None):
    with get_connection() as connection:
        existing = connection.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not existing:
            return None

        new_role = role if role is not None else existing["role"]
        new_status = status if status is not None else existing["status"]
        connection.execute("""
            UPDATE users SET role = ?, status = ? WHERE id = ?
        """, (new_role, new_status, user_id))
        connection.commit()
        row = connection.execute(
            "SELECT id, name, email, role, status, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row)


def get_app_settings():
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT key, value, description, updated_at FROM app_settings ORDER BY key ASC"
        ).fetchall()
        return [dict(row) for row in rows]


def update_app_settings(updates: dict[str, str]):
    with get_connection() as connection:
        for key, value in updates.items():
            connection.execute("""
                UPDATE app_settings
                SET value = ?, updated_at = CURRENT_TIMESTAMP
                WHERE key = ?
            """, (str(value), key))
        connection.commit()
        return get_app_settings()


def upsert_latest_regulation_report(
    thread_id: str,
    document_id: int | None,
    regulation_name: str,
    status: str,
    report: dict,
    actor_email: str | None = None,
    actor_role: str | None = None,
):
    """Store only the most recent completed report for each regulation."""
    import json

    policy_gaps = len(report.get("policy_gaps", []))
    evidence_gaps = sum(
        1 for f in report.get("evidence_findings", [])
        if f.get("evidence_assessment", {}).get("status") in {
            "POTENTIAL_EVIDENCE_GAP", "NO_EVIDENCE", "INSUFFICIENT_EVIDENCE"
        }
    )
    total_gaps = policy_gaps + evidence_gaps
    risk_scores = report.get("risk_scores", [])
    risky_gaps = len(risk_scores)

    with get_connection() as connection:
        if document_id is not None:
            connection.execute(
                "DELETE FROM report_snapshots WHERE document_id = ? OR regulation_name = ?",
                (document_id, regulation_name),
            )
        else:
            connection.execute(
                "DELETE FROM report_snapshots WHERE regulation_name = ?",
                (regulation_name,),
            )

        connection.execute("""
            INSERT INTO report_snapshots (
                thread_id, document_id, regulation_name, status,
                total_gaps, risky_gaps, responsible_actor, responsible_role,
                report_payload, version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, (
            thread_id,
            document_id,
            regulation_name,
            status,
            total_gaps,
            risky_gaps,
            actor_email or "System",
            actor_role or "Reviewer",
            json.dumps(report),
        ))
        connection.commit()


def list_latest_regulation_reports():
    import json

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT id, thread_id, document_id, regulation_name, status,
                   total_gaps, risky_gaps, responsible_actor, responsible_role,
                   report_payload, created_at
            FROM report_snapshots
            ORDER BY created_at DESC, id DESC
        """).fetchall()

        results = []
        for row in rows:
            item = dict(row)
            try:
                item["report"] = json.loads(item.pop("report_payload"))
            except Exception:
                item["report"] = {}
                item.pop("report_payload", None)
            results.append(item)
        return results


def get_latest_regulation_report(thread_id: str):
    import json

    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM report_snapshots WHERE thread_id = ? LIMIT 1",
            (thread_id,),
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["report"] = json.loads(item.pop("report_payload"))
        return item


def get_audit_trail(thread_id: str) -> dict:
    """Return chronological human-review, policy-draft, and remediation audit events for a thread."""
    with get_connection() as connection:
        decisions = connection.execute("""
            SELECT id, thread_id, review_type, action, reason,
                   actor_email, actor_role, created_at
            FROM review_decisions
            WHERE thread_id = ?
            ORDER BY created_at ASC, id ASC
        """, (thread_id,)).fetchall()

        drafts = connection.execute("""
            SELECT draft_id, legal_reference, status, approved_by, created_at, approved_at
            FROM policy_drafts
            WHERE thread_id = ?
            ORDER BY created_at ASC, id ASC
        """, (thread_id,)).fetchall()

        remediations = connection.execute("""
            SELECT id, control_id, action, owner, due_date, status, updated_by, created_at, resolved_at
            FROM remediation_actions
            WHERE thread_id = ?
            ORDER BY created_at ASC, id ASC
        """, (thread_id,)).fetchall()

    return {
        "thread_id": thread_id,
        "review_decisions": [dict(row) for row in decisions],
        "policy_draft_actions": [dict(row) for row in drafts],
        "remediation_events": [dict(row) for row in remediations],
    }

