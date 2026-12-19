
import os
import sqlite3
import psycopg

from dotenv import load_dotenv
from backend.settings import DATABASE_PATH

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing.")

def migrate_users():
    print("===================================")
    print(" TRINITY AI - USER MIGRATION")
    print("===================================")

    source = sqlite3.connect(DATABASE_PATH)
    source.row_factory = sqlite3.Row

    try:
        with psycopg.connect(DATABASE_URL) as target:
            with target.cursor() as cur:

                local_users = source.execute(
                    "SELECT id, email, password_hash, created_at FROM users"
                ).fetchall()

                migrated = 0
                skipped = 0

                for user in local_users:
                    cur.execute(
                        "SELECT id FROM users WHERE email = %s OR id = %s",
                        (user["email"], user["id"])
                    )

                    existing = cur.fetchone()

                    if existing:
                        if existing[0] != user["id"]:
                            raise RuntimeError(
                                f"ID conflict for {user['email']}"
                            )
                        skipped += 1
                        continue

                    cur.execute(
                        """
                        INSERT INTO users
                        (id, email, password_hash, created_at)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (
                            user["id"],
                            user["email"],
                            user["password_hash"],
                            user["created_at"]
                        )
                    )

                    migrated += 1

                cur.execute("""
                    SELECT setval(
                        pg_get_serial_sequence('users', 'id'),
                        COALESCE((SELECT MAX(id) FROM users), 1),
                        EXISTS(SELECT 1 FROM users)
                    )
                """)

                cur.execute("SELECT COUNT(*) FROM users")
                total = cur.fetchone()[0]

                if total != len(local_users):
                    raise RuntimeError("User count verification failed!")

                print(f"New users migrated: {migrated}")
                print(f"Existing users skipped: {skipped}")
                print(f"Total cloud users: {total}")

        print("\nUser migration completed successfully!")

    finally:
        source.close()


if __name__ == "__main__":
    migrate_users()
