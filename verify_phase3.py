import sqlite3

connection = sqlite3.connect("regulens.db")
connection.row_factory = sqlite3.Row

print("REGULATION DOCUMENTS")
for row in connection.execute("""
    SELECT id, filename, document_type, processing_status, file_path
    FROM documents
    WHERE document_type = 'regulation'
    ORDER BY id
"""):
    print(dict(row))

print("\nREQUIREMENT COUNTS")
for row in connection.execute("""
    SELECT regulation_id, COUNT(*) AS count
    FROM synthetic_requirements
    GROUP BY regulation_id
    ORDER BY regulation_id
"""):
    print(dict(row))

print("\nMAPPING COUNTS")
for row in connection.execute("""
    SELECT regulation_id, COUNT(*) AS count
    FROM synthetic_mappings
    GROUP BY regulation_id
    ORDER BY regulation_id
"""):
    print(dict(row))
