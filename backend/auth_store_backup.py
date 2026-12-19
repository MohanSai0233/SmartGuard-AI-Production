import base64
from contextlib import contextmanager
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from pathlib import Path

from backend.settings import DATABASE_PATH

PASSWORD_ITERATIONS = 600_000
PASSWORD_MIN_LENGTH = 12
SESSION_TTL_SECONDS = 12 * 60 * 60
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@contextmanager
def _connect(db_path=DATABASE_PATH):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_auth_database(db_path=DATABASE_PATH):
    with _connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS auth_sessions_user_id "
            "ON auth_sessions(user_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS auth_sessions_expires_at "
            "ON auth_sessions(expires_at)"
        )


def normalize_email(email):
    if not isinstance(email, str):
        raise ValueError("Enter a valid email address.")
    normalized = email.strip().casefold()
    if len(normalized) > 254 or not EMAIL_PATTERN.fullmatch(normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


def hash_password(password):
    if not isinstance(password, str):
        raise ValueError("Password must be text.")
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters."
        )
    if len(password) > 128:
        raise ValueError("Password must be 128 characters or fewer.")

    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
        dklen=32,
    )
    salt_text = base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
    digest_text = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return (
        f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt_text}${digest_text}"
    )


def verify_password(password, encoded_hash):
    try:
        algorithm, iterations_text, salt_text, digest_text = encoded_hash.split("$")
        iterations = int(iterations_text)
        if algorithm != "pbkdf2_sha256" or not 100_000 <= iterations <= 1_000_000:
            return False

        salt = base64.urlsafe_b64decode(salt_text + "=" * (-len(salt_text) % 4))
        expected = base64.urlsafe_b64decode(
            digest_text + "=" * (-len(digest_text) % 4)
        )
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except (AttributeError, TypeError, ValueError):
        return False


_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def create_user(email, password, db_path=DATABASE_PATH):
    normalized_email = normalize_email(email)
    encoded_hash = hash_password(password)
    initialize_auth_database(db_path)

    try:
        with _connect(db_path) as connection:
            cursor = connection.execute(
                "INSERT INTO users (email, password_hash, created_at) "
                "VALUES (?, ?, ?)",
                (normalized_email, encoded_hash, int(time.time())),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError as error:
        raise ValueError("An account with this email already exists.") from error

    return {"id": user_id, "email": normalized_email}


def authenticate_user(email, password, db_path=DATABASE_PATH):
    try:
        normalized_email = normalize_email(email)
    except ValueError:
        normalized_email = ""

    initialize_auth_database(db_path)
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT id, email, password_hash FROM users WHERE email = ?",
            (normalized_email,),
        ).fetchone()

    encoded_hash = row["password_hash"] if row else _DUMMY_PASSWORD_HASH
    password_matches = verify_password(password, encoded_hash)
    if row is None or not password_matches:
        return None

    return {"id": row["id"], "email": row["email"]}


def create_session(
    user_id,
    db_path=DATABASE_PATH,
    ttl_seconds=SESSION_TTL_SECONDS,
):
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    now = int(time.time())
    expires_at = now + ttl_seconds
    initialize_auth_database(db_path)

    with _connect(db_path) as connection:
        connection.execute(
            "DELETE FROM auth_sessions WHERE expires_at <= ?",
            (now,),
        )
        connection.execute(
            "INSERT INTO auth_sessions (token_hash, user_id, expires_at, created_at) "
            "VALUES (?, ?, ?, ?)",
            (token_hash, user_id, expires_at, now),
        )

    return token


def get_session_user(token, db_path=DATABASE_PATH):
    if not isinstance(token, str) or not token or len(token) > 256:
        return None

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = int(time.time())
    with _connect(db_path) as connection:
        row = connection.execute(
            """
            SELECT users.id, users.email, auth_sessions.expires_at
            FROM auth_sessions
            JOIN users ON users.id = auth_sessions.user_id
            WHERE auth_sessions.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()

        if row is None:
            return None
        if row["expires_at"] <= now:
            connection.execute(
                "DELETE FROM auth_sessions WHERE token_hash = ?",
                (token_hash,),
            )
            return None

    return {"id": row["id"], "email": row["email"]}


def revoke_session(token, db_path=DATABASE_PATH):
    if not isinstance(token, str) or not token or len(token) > 256:
        return

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with _connect(db_path) as connection:
        connection.execute(
            "DELETE FROM auth_sessions WHERE token_hash = ?",
            (token_hash,),
        )
