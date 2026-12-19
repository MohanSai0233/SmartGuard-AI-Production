import os
import re
import shutil
import sqlite3
import time
import uuid
from pathlib import Path
from threading import Event, Lock

import cv2
from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from ultralytics import YOLO

from ai.compliance import annotate_ppe_result, summarize_ppe_reports
from backend.auth_store import (
    SESSION_TTL_SECONDS,
    authenticate_user,
    create_session,
    get_session_user,
    initialize_auth_database,
    revoke_session,
)
from backend.settings import (
    DATABASE_PATH,
    MODEL_PATH,
    UPLOAD_DIR,
    WEB_OUTPUT_DIR,
)

app = FastAPI(title="SmartGuard-AI API")

APP_ENV = os.getenv("SMARTGUARD_ENV", "development").lower()
frontend_origins = os.getenv(
    "FRONTEND_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
ALLOWED_FRONTEND_ORIGINS = [
    origin.strip() for origin in frontend_origins.split(",") if origin.strip()
]
if APP_ENV == "production":
    if not os.getenv("FRONTEND_ORIGINS"):
        raise RuntimeError("Set FRONTEND_ORIGINS before running in production.")
    if any(not origin.startswith("https://") for origin in ALLOWED_FRONTEND_ORIGINS):
        raise RuntimeError("Production FRONTEND_ORIGINS must use HTTPS.")

AUTH_COOKIE_NAME = "smartguard_session"
AUTH_COOKIE_SECURE = os.getenv(
    "SMARTGUARD_COOKIE_SECURE",
    "true" if APP_ENV == "production" else "false",
).lower() in {"1", "true", "yes"}
AUTH_COOKIE_SAMESITE = os.getenv("SMARTGUARD_COOKIE_SAMESITE", "lax").lower()
AUTH_COOKIE_DOMAIN = os.getenv("SMARTGUARD_COOKIE_DOMAIN") or None
if AUTH_COOKIE_SAMESITE not in {"lax", "strict", "none"}:
    raise RuntimeError("SMARTGUARD_COOKIE_SAMESITE must be lax, strict, or none.")
if AUTH_COOKIE_SAMESITE == "none" and not AUTH_COOKIE_SECURE:
    raise RuntimeError("SameSite=None requires SMARTGUARD_COOKIE_SECURE=true.")
if APP_ENV == "production" and not AUTH_COOKIE_SECURE:
    raise RuntimeError("Secure session cookies are required in production.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OUTPUT_DIR = WEB_OUTPUT_DIR
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

initialize_auth_database()
model = YOLO(str(MODEL_PATH))

camera_lock = Lock()
active_camera_session = None
login_attempts_lock = Lock()
login_attempts = {}
MAX_LOGIN_FAILURES = 5
LOGIN_WINDOW_SECONDS = 15 * 60
OUTPUT_FILENAME_PATTERN = re.compile(r"detected_[0-9a-f]{32}\.mp4")


class CameraSession:
    def __init__(self):
        self.stop_event = Event()
        self.closed_event = Event()
        self.capture_lock = Lock()
        self.capture = None


class LoginPayload(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def require_trusted_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and origin not in ALLOWED_FRONTEND_ORIGINS:
        raise HTTPException(status_code=403, detail="Untrusted request origin.")
    if not origin and request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(status_code=403, detail="Untrusted request origin.")


def require_authenticated_user(
    session_token: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
):
    user = get_session_user(session_token, DATABASE_PATH)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user


def _login_rate_limit(client_ip):
    now = time.monotonic()
    with login_attempts_lock:
        recent = [
            attempt
            for attempt in login_attempts.get(client_ip, [])
            if now - attempt < LOGIN_WINDOW_SECONDS
        ]
        login_attempts[client_ip] = recent
        if len(recent) < MAX_LOGIN_FAILURES:
            return 0
        return max(1, int(LOGIN_WINDOW_SECONDS - (now - recent[0])))


def _record_login_failure(client_ip):
    with login_attempts_lock:
        login_attempts.setdefault(client_ip, []).append(time.monotonic())


@app.post("/api/auth/login")
def login(payload: LoginPayload, request: Request, response: Response):
    require_trusted_origin(request)
    client_ip = request.client.host if request.client else "unknown"
    retry_after = _login_rate_limit(client_ip)
    if retry_after:
        raise HTTPException(
            status_code=429,
            detail="Too many failed sign-in attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    user = authenticate_user(payload.email, payload.password, DATABASE_PATH)
    if user is None:
        _record_login_failure(client_ip)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    with login_attempts_lock:
        login_attempts.pop(client_ip, None)

    token = create_session(user["id"], DATABASE_PATH, SESSION_TTL_SECONDS)
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=AUTH_COOKIE_SECURE,
        samesite=AUTH_COOKIE_SAMESITE,
        domain=AUTH_COOKIE_DOMAIN,
        path="/",
    )
    return {"user": {"id": user["id"], "email": user["email"]}}


@app.get("/api/auth/me")
def current_user(user=Depends(require_authenticated_user)):
    return {"user": user}


@app.post("/api/auth/logout")
def logout(
    request: Request,
    response: Response,
    session_token: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
):
    require_trusted_origin(request)
    revoke_session(session_token, DATABASE_PATH)
    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        domain=AUTH_COOKIE_DOMAIN,
        path="/",
        secure=AUTH_COOKIE_SECURE,
        httponly=True,
        samesite=AUTH_COOKIE_SAMESITE,
    )
    return {"status": "logged_out"}


@app.get("/api/health")
def health():
    return {"status": "ok"}


def generate_camera_frames(session: CameraSession):
    global active_camera_session
    cap = None
    try:
        cap = cv2.VideoCapture(0)
        with session.capture_lock:
            session.capture = cap
        if not cap.isOpened():
            raise RuntimeError("Could not open camera 0")

        while not session.stop_event.is_set():
            with session.capture_lock:
                if session.capture is not cap:
                    break
                success, frame = cap.read()
            if not success or session.stop_event.is_set():
                break

            results = model(frame, conf=0.4, verbose=False)
            if session.stop_event.is_set():
                break

            annotated, _ = annotate_ppe_result(results[0])
            ret, buffer = cv2.imencode(".jpg", annotated)
            if not ret:
                continue

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n"
            )
    finally:
        try:
            with session.capture_lock:
                if cap is not None and session.capture is cap:
                    cap.release()
                    session.capture = None
        finally:
            session.closed_event.set()
            with camera_lock:
                if active_camera_session is session:
                    active_camera_session = None


@app.get(
    "/api/live-camera",
    dependencies=[Depends(require_authenticated_user)],
)
def live_camera(request: Request):
    require_trusted_origin(request)
    global active_camera_session
    with camera_lock:
        if active_camera_session is not None:
            raise HTTPException(
                status_code=409,
                detail="A live camera stream is already active",
            )
        session = CameraSession()
        active_camera_session = session

    return StreamingResponse(
        generate_camera_frames(session),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.post(
    "/api/stop-camera",
    dependencies=[Depends(require_authenticated_user)],
)
def stop_camera(request: Request):
    require_trusted_origin(request)
    with camera_lock:
        session = active_camera_session

    if session is None:
        return {"status": "already_stopped"}

    session.stop_event.set()
    with session.capture_lock:
        if session.capture is not None:
            session.capture.release()
            session.capture = None

    closed = session.closed_event.wait(timeout=2)
    return {"status": "stopped" if closed else "stopping"}


@app.post("/api/analyze-video")
async def analyze_video(
    request: Request,
    file: UploadFile = File(...),
    user=Depends(require_authenticated_user),
):
    require_trusted_origin(request)
    safe_name = Path((file.filename or "upload.mp4").replace("\\", "/")).name
    if safe_name in {"", ".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid video filename.")

    user_upload_dir = UPLOAD_DIR / str(user["id"])
    user_output_dir = OUTPUT_DIR / str(user["id"])
    user_upload_dir.mkdir(parents=True, exist_ok=True)
    user_output_dir.mkdir(parents=True, exist_ok=True)
    upload_id = uuid.uuid4().hex
    input_path = user_upload_dir / f"{upload_id}_{safe_name}"

    with open(input_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    out_name = f"detected_{upload_id}.mp4"
    out_path = user_output_dir / out_name

    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise HTTPException(status_code=400, detail="Could not open uploaded video")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # Prefer browser-friendly H.264 (avc1), fall back to mp4v if unavailable
    writer = cv2.VideoWriter(
        str(out_path),
        cv2.VideoWriter_fourcc(*"avc1"),
        fps,
        (width, height),
    )
    if not writer.isOpened():
        writer = cv2.VideoWriter(
            str(out_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )
    if not writer.isOpened():
        cap.release()
        raise HTTPException(
            status_code=500,
            detail="Could not create the processed video.",
        )

    class_counts = {}
    ppe_summary = summarize_ppe_reports([])
    frames = 0
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            results = model(frame, conf=0.4, verbose=False)
            result = results[0]
            if result.boxes is not None:
                for box in result.boxes:
                    cls_name = model.names[int(box.cls[0])]
                    class_counts[cls_name] = class_counts.get(cls_name, 0) + 1

            annotated, reports = annotate_ppe_result(result)
            frame_ppe_summary = summarize_ppe_reports(reports)
            for key, count in frame_ppe_summary.items():
                ppe_summary[key] += count

            writer.write(annotated)
            frames += 1
    finally:
        cap.release()
        writer.release()

    return {
        "filename": safe_name,
        "frames_processed": frames,
        "detections": class_counts,
        "ppe_summary": ppe_summary,
        "output_video_url": f"/outputs/{user['id']}/{out_name}",
    }


@app.get("/outputs/{user_id}/{filename}")
def get_processed_video(
    user_id: int,
    filename: str,
    user=Depends(require_authenticated_user),
):
    if (
        user_id != user["id"]
        or OUTPUT_FILENAME_PATTERN.fullmatch(filename) is None
    ):
        raise HTTPException(status_code=404, detail="Video not found.")

    video_path = OUTPUT_DIR / str(user_id) / filename
    if not video_path.is_file():
        raise HTTPException(status_code=404, detail="Video not found.")
    return FileResponse(video_path, media_type="video/mp4")


@app.get(
    "/api/alerts",
    dependencies=[Depends(require_authenticated_user)],
)
def get_alerts():
    if not DATABASE_PATH.exists():
        return {"alerts": []}

    conn = sqlite3.connect(DATABASE_PATH)
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        table_exists = cur.execute(
            "SELECT 1 FROM sqlite_master "
            "WHERE type='table' AND name='alerts' LIMIT 1;"
        ).fetchone()
        if not table_exists:
            return {"alerts": []}

        cur.execute("SELECT * FROM alerts ORDER BY rowid DESC LIMIT 20;")
        rows = [dict(r) for r in cur.fetchall()]
        return {"table": "alerts", "alerts": rows}
    finally:
        conn.close()