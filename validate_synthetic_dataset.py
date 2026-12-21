import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PROTOTYPE = ROOT / "data" / "synthetic" / "prototype"


def load_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def validate():
    errors = []

    manifest_path = PROTOTYPE / "manifest.json"
    scenarios_path = PROTOTYPE / "test_scenarios" / "scenarios.json"
    mapping_path = PROTOTYPE / "mappings" / "requirement_policy_mapping.csv"
    evidence_mapping_path = PROTOTYPE / "mappings" / "control_evidence_mapping.csv"

    for path in (manifest_path, scenarios_path, mapping_path, evidence_mapping_path):
        if not path.is_file():
            errors.append(f"Missing required file: {path}")

    if errors:
        return errors

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scenarios = json.loads(scenarios_path.read_text(encoding="utf-8"))
    policy_files = {path.name for path in (PROTOTYPE / "policies").glob("*.md")}
    evidence_files = {path.name for path in (PROTOTYPE / "evidence").glob("*.csv")}
    regulation_files = {path.name for path in (PROTOTYPE / "regulations").glob("*.md")}

    if len(manifest["regulations"]) != 5:
        errors.append("Manifest must reference exactly five regulations")

    if len(regulation_files) != 5:
        errors.append(f"Expected five synthetic regulation packages; found {len(regulation_files)}")

    policy_mappings = load_csv(mapping_path)
    evidence_mappings = load_csv(evidence_mapping_path)

    for row in policy_mappings:
        policy_document = row.get("policy_document", "")
        if policy_document and policy_document not in policy_files:
            errors.append(
                f"Policy mapping {row.get('mapping_id')} references missing policy: {policy_document}"
            )

    for row in evidence_mappings:
        evidence_document = row.get("evidence_document", "")
        if evidence_document and evidence_document not in evidence_files:
            errors.append(
                f"Evidence mapping for {row.get('control_id')} references missing evidence: {evidence_document}"
            )

    if len(scenarios) < 8:
        errors.append("At least eight test scenarios are required")

    return errors


if __name__ == "__main__":
    validation_errors = validate()
    if validation_errors:
        print("Synthetic dataset validation failed:")
        for error in validation_errors:
            print(f"- {error}")
        raise SystemExit(1)

    print("Synthetic dataset validation passed")
