
import os
import sqlite3
import psycopg

from dotenv import load_dotenv
from backend.settings import DATABASE_PATH

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing.")

TABLES = {
    "users": [
        "id", "email", "password_hash", "created_at"
    ],
    "auth_sessions": [
        "token_hash", "user_id", "expires_at", "created_at"
    ],
    "alerts": [
        "id", "event_key", "timestamp", "camera_id",
        "person_id", "event_type", "severity", "description"
    ],
}


def migrate():
    print("===================================")
    print(" TRINITY AI DATABASE MIGRATION")
    print("===================================")

    source = sqlite3.connect(DATABASE_PATH)
    source.row_factory = sqlite3.Row

    try:
        with psycopg.connect(DATABASE_URL) as target:
            with target.cursor() as cur:

                # Avoid accidentally merging into existing cloud data.
                for table in TABLES:
                    cur.execute(
                        f"SELECT COUNT(*) FROM {table}"
                    )
                    existing = cur.fetchone()[0]

                    if existing != 0:
                        raise RuntimeError(
                            f"Cloud table '{table}' already contains "
                            f"{existing} records. Migration stopped."
                        )

                for table, columns in TABLES.items():
                    rows = source.execute(
                        f"SELECT * FROM {table}"
                    ).fetchall()

                    column_sql = ", ".join(columns)
                    placeholders = ", ".join(
                        ["%s"] * len(columns)
                    )

                    query = (
                        f"INSERT INTO {table} "
                        f"({column_sql}) VALUES ({placeholders})"
                    )

                    values = [
                        tuple(row[column] for column in columns)
                        for row in rows
                    ]

                    if values:
                        cur.executemany(query, values)

                    print(f"{table}: {len(values)} records copied")

                # Synchronize identity sequences for future inserts.
                for table in ("users", "alerts"):
                    cur.execute(
                        f"SELECT MAX(id) FROM {table}"
                    )
                    max_id = cur.fetchone()[0]

                    if max_id is not None:
                        cur.execute(
                            """
                            SELECT setval(
                                pg_get_serial_sequence(%s, 'id'),
                                %s,
                                true
                            )
                            """,
                            (table, max_id),
                        )

                # Verify destination record counts.
                print("\nVerifying cloud records...")

                for table in TABLES:
                    source_count = source.execute(
                        f"SELECT COUNT(*) FROM {table}"
                    ).fetchone()[0]

                    cur.execute(
                        f"SELECT COUNT(*) FROM {table}"
                    )
                    cloud_count = cur.fetchone()[0]

                    print(
                        f"{table}: local={source_count}, "
                        f"cloud={cloud_count}"
                    )

                    if source_count != cloud_count:
                        raise RuntimeError(
                            f"Count mismatch in {table}"
                        )

            # Transaction commits only if all operations succeed.

        print("\nMigration completed successfully!")
        print("Local SQLite database remains unchanged.")

    finally:
        source.close()


if __name__ == "__main__":
    migrate()
