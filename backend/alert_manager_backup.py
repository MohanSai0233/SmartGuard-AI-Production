
import sqlite3
from datetime import datetime

from backend.settings import DATABASE_PATH

DB_PATH = DATABASE_PATH


def initialize_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_key TEXT UNIQUE,
                timestamp TEXT,
                camera_id TEXT,
                person_id INTEGER,
                event_type TEXT,
                severity TEXT,
                description TEXT
            )
        """)

    print("Alert database initialized!")


def create_alert(
    camera_id,
    person_id,
    event_type,
    severity,
    description,
    event_key
):
    timestamp = datetime.now().isoformat(timespec="seconds")

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute("""
            INSERT OR IGNORE INTO alerts (
                event_key, timestamp, camera_id, person_id,
                event_type, severity, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            event_key,
            timestamp,
            camera_id,
            person_id,
            event_type,
            severity,
            description
        ))

        if cursor.rowcount == 0:
            print("Duplicate alert ignored.")
            return False

    print(f"ALERT CREATED: {event_type} | Person {person_id}")
    return True


def get_alerts():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM alerts ORDER BY id DESC"
        ).fetchall()

    return [dict(row) for row in rows]


if __name__ == "__main__":
    initialize_database()
    print("Total alerts:", len(get_alerts()))
