import os
import tempfile
import unittest
from pathlib import Path

def load_test_dependencies():
    test_data = tempfile.TemporaryDirectory(prefix="smartguard-api-auth-")
    test_root = Path(test_data.name)
    environment_keys = (
        "DATABASE_URL",
        "SMARTGUARD_DB_PATH",
        "SMARTGUARD_UPLOAD_DIR",
        "SMARTGUARD_OUTPUT_DIR",
    )
    previous_environment = {
        key: os.environ.get(key)
        for key in environment_keys
    }
    os.environ["DATABASE_URL"] = ""
    os.environ["SMARTGUARD_DB_PATH"] = str(test_root / "smartguard.sqlite3")
    os.environ["SMARTGUARD_UPLOAD_DIR"] = str(test_root / "uploads")
    os.environ["SMARTGUARD_OUTPUT_DIR"] = str(test_root / "outputs")

    try:
        from fastapi.testclient import TestClient

        from backend.settings import DATABASE_PATH
        import backend.api as api
        from backend.auth_store import create_user
    finally:
        for key, value in previous_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    return test_data, TestClient, api, create_user, DATABASE_PATH


test_data, TestClient, api, create_user, database_path = load_test_dependencies()


class AuthApiTests(unittest.TestCase):
    def setUp(self):
        with api.login_attempts_lock:
            api.login_attempts.clear()
        self.user = create_user(
            f"operator-{os.urandom(4).hex()}@example.com",
            "correct horse battery",
            database_path,
        )
        self.client = TestClient(api.app)

    def test_root_api_launcher_keeps_legacy_import_path(self):
        import api as legacy_api

        self.assertIs(legacy_api.app, api.app)

    def test_session_check_rejects_missing_or_invalid_cookie(self):
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

        self.client.cookies.set("smartguard_session", "invalid-session-token")
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_protected_routes_require_login_and_logout_revokes_session(self):
        self.assertEqual(self.client.get("/api/alerts").status_code, 401)
        self.assertEqual(self.client.get("/api/live-camera").status_code, 401)

        response = self.client.post(
            "/api/auth/login",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": self.user["email"],
                "password": "correct horse battery",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("httponly", response.headers["set-cookie"].lower())
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        self.assertEqual(self.client.get("/api/alerts").status_code, 200)

        own_video_dir = api.OUTPUT_DIR / str(self.user["id"])
        own_video_dir.mkdir(parents=True, exist_ok=True)
        filename = f"detected_{'a' * 32}.mp4"
        (own_video_dir / filename).write_bytes(b"private video")
        own_video_response = self.client.get(
            f"/outputs/{self.user['id']}/{filename}"
        )
        self.assertEqual(own_video_response.status_code, 200)
        self.assertEqual(own_video_response.content, b"private video")

        other_user = create_user(
            f"other-{os.urandom(4).hex()}@example.com",
            "correct horse battery",
            database_path,
        )
        other_video_dir = api.OUTPUT_DIR / str(other_user["id"])
        other_video_dir.mkdir(parents=True, exist_ok=True)
        (other_video_dir / filename).write_bytes(b"other private video")
        other_video_response = self.client.get(
            f"/outputs/{other_user['id']}/{filename}"
        )
        self.assertEqual(other_video_response.status_code, 404)

        logout_response = self.client.post(
            "/api/auth/logout",
            headers={"Origin": "http://localhost:5173"},
        )
        self.assertEqual(logout_response.status_code, 200)
        self.assertEqual(self.client.get("/api/alerts").status_code, 401)

    def test_login_rejects_untrusted_origins_and_invalid_credentials(self):
        untrusted_response = self.client.post(
            "/api/auth/login",
            headers={"Origin": "https://untrusted.example"},
            json={
                "email": self.user["email"],
                "password": "correct horse battery",
            },
        )
        self.assertEqual(untrusted_response.status_code, 403)

        invalid_response = self.client.post(
            "/api/auth/login",
            headers={"Origin": "http://localhost:5173"},
            json={"email": self.user["email"], "password": "wrong password"},
        )
        self.assertEqual(invalid_response.status_code, 401)
        self.assertEqual(
            invalid_response.json()["detail"],
            "Invalid email or password.",
        )


if __name__ == "__main__":
    unittest.main()
