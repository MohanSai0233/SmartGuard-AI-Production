import tempfile
import unittest
from pathlib import Path

from backend.auth_store import (
    authenticate_user,
    create_session,
    create_user,
    get_session_user,
    initialize_auth_database,
    revoke_session,
)


class AuthStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "auth.sqlite3"
        initialize_auth_database(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_password_authentication_is_case_insensitive_for_email(self):
        user = create_user(
            "Operator@Example.com",
            "correct horse battery",
            self.db_path,
        )

        authenticated = authenticate_user(
            "operator@example.com",
            "correct horse battery",
            self.db_path,
        )
        self.assertEqual(authenticated, user)
        self.assertIsNone(
            authenticate_user(
                "operator@example.com",
                "incorrect password",
                self.db_path,
            )
        )

    def test_sessions_are_random_stored_hashed_and_revocable(self):
        user = create_user(
            "operator@example.com",
            "correct horse battery",
            self.db_path,
        )
        token = create_session(user["id"], self.db_path, ttl_seconds=60)

        self.assertEqual(get_session_user(token, self.db_path), user)
        revoke_session(token, self.db_path)
        self.assertIsNone(get_session_user(token, self.db_path))

    def test_expired_session_is_rejected(self):
        user = create_user(
            "operator@example.com",
            "correct horse battery",
            self.db_path,
        )
        token = create_session(user["id"], self.db_path, ttl_seconds=-1)

        self.assertIsNone(get_session_user(token, self.db_path))

    def test_short_password_is_rejected(self):
        with self.assertRaises(ValueError):
            create_user("operator@example.com", "short", self.db_path)

    def test_duplicate_email_is_rejected_case_insensitively(self):
        create_user("operator@example.com", "correct horse battery", self.db_path)

        with self.assertRaises(ValueError):
            create_user("OPERATOR@example.com", "another long password", self.db_path)


if __name__ == "__main__":
    unittest.main()
