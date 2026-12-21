"""Reset transient assessment state while preserving seeded documents and mappings."""

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATABASE_PATH = ROOT / "regulens.db"
CHECKPOINT_PATH = ROOT / "regulens_checkpoints.db"

ASSESSMENT_TABLES = (
    "assessment_mappings",
    "policy_drafts",
    "evidence_findings",
    "remediation_actions",
    "risk_scores",
    "review_decisions",
    "report_snapshots",
)

with sqlite3.connect(DATABASE_PATH) as connection:
    for table in ASSESSMENT_TABLES:
        connection.execute(f"DELETE FROM {table}")

if CHECKPOINT_PATH.exists():
    with sqlite3.connect(CHECKPOINT_PATH) as connection:
        connection.execute("DELETE FROM checkpoints")
        if "checkpoint_writes" in {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }:
            connection.execute("DELETE FROM checkpoint_writes")

print("Demo assessment state reset.")
print("Seeded documents and mappings were preserved.")
