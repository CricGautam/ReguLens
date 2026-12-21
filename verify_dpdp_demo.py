import sqlite3

connection = sqlite3.connect("regulens.db")
connection.row_factory = sqlite3.Row

print("DPDP DOCUMENTS")
for row in connection.execute("""
    SELECT id, filename, document_type, processing_status, file_path
    FROM documents
    WHERE filename LIKE '%DPDP%'
       OR file_path LIKE '%DPDP%'
"""):
    print(dict(row))

print("DPDP REQUIREMENTS")
for row in connection.execute("""
    SELECT requirement_code, legal_reference, title, source_document
    FROM synthetic_requirements
    WHERE regulation_id = 'DPDP-RULES-2025'
    ORDER BY requirement_code
"""):
    print(dict(row))

print("DPDP POLICY/EVIDENCE MAPPINGS")
for row in connection.execute("""
    SELECT mapping_id, requirement_code, control_id, control_name,
           policy_document, expected_mapping_status, expected_evidence_status
    FROM synthetic_mappings
    WHERE regulation_id = 'DPDP-RULES-2025'
    ORDER BY mapping_id
"""):
    print(dict(row))
