
import sqlite3
from backend.settings import DATABASE_PATH

print("===================================")
print(" TRINITY AI - SQLITE INSPECTION")
print("===================================")

conn = sqlite3.connect(DATABASE_PATH)
conn.row_factory = sqlite3.Row

tables = ["users", "auth_sessions", "alerts"]

for table in tables:
    exists = conn.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type='table' AND name=?",
        (table,)
    ).fetchone()

    if not exists:
        print(f"\n{table}: TABLE NOT FOUND")
        continue

    count = conn.execute(
        f'SELECT COUNT(*) FROM "{table}"'
    ).fetchone()[0]

    columns = conn.execute(
        f'PRAGMA table_info("{table}")'
    ).fetchall()

    print(f"\nTable: {table}")
    print(f"Records: {count}")
    print("Columns:", [column["name"] for column in columns])

print("\nDatabase integrity:")
print(conn.execute("PRAGMA integrity_check").fetchone()[0])

conn.close()

print("\nInspection completed!")
