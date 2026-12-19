import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")
def project_path(environment_variable, default):
    configured = Path(os.getenv(environment_variable, str(default)))
    if configured.is_absolute():
        return configured
    return PROJECT_ROOT / configured


# Cloud PostgreSQL connection
DATABASE_URL = os.getenv("DATABASE_URL")

# Existing SQLite database (local fallback and migration source)
DATABASE_PATH = project_path(
    "SMARTGUARD_DB_PATH",
    Path("data") / "smartguard.db",
)

MODEL_PATH = project_path(
    "SMARTGUARD_MODEL_PATH",
    Path("ai") / "models" / "sh17_yolo8n.pt",
)

ONNX_MODEL_PATH = project_path(
    "SMARTGUARD_ONNX_MODEL_PATH",
    Path("ai") / "models" / "sh17_yolo8n.onnx",
)

DEMO_VIDEO_PATH = project_path(
    "SMARTGUARD_DEMO_VIDEO",
    Path("data") / "videos" / "factory_test.mp4",
)

UPLOAD_DIR = project_path(
    "SMARTGUARD_UPLOAD_DIR",
    Path("data") / "uploads",
)

WEB_OUTPUT_DIR = project_path(
    "SMARTGUARD_OUTPUT_DIR",
    Path("outputs") / "web",
)
