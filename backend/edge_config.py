
from backend.settings import (
    DEMO_VIDEO_PATH,
    ONNX_MODEL_PATH,
    PROJECT_ROOT,
)

# =================================
# SMARTGUARD EDGE CONFIGURATION
# =================================

MODEL_PATH = ONNX_MODEL_PATH
VIDEO_PATH = DEMO_VIDEO_PATH

OUTPUT_DIR = PROJECT_ROOT / "outputs"

CAMERA_ID = "CAM-01"

CONFIDENCE = 0.25

IMAGE_SIZE = 640

FRAME_SKIP = 1

DEVICE = "CPU"

# Alert configuration
ALERTS_ENABLED = True

# Monitoring configuration
MONITORING_ENABLED = True

# Deployment mode
DEPLOYMENT_MODE = "EDGE"

# Validate model
if not MODEL_PATH.exists():
    raise FileNotFoundError(
        f"Model not found: {MODEL_PATH}"
    )

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

print("SmartGuard Edge Configuration Loaded!")
