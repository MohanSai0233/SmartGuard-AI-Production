
import cv2
import time
import uuid

from pathlib import Path
from ultralytics import YOLO

from ai.compliance import check_ppe
from ai.zone_detection import (
    check_restricted_zone,
    draw_zone
)
from backend.alert_manager import (
    initialize_database,
    create_alert
)
from backend.alert_cooldown import AlertCooldown
from backend.settings import DEMO_VIDEO_PATH, ONNX_MODEL_PATH, PROJECT_ROOT


# ==========================================
# 1. CONFIGURATION
# ==========================================

MODEL_PATH = str(ONNX_MODEL_PATH)

VIDEO_PATH = str(DEMO_VIDEO_PATH)

OUTPUT_PATH = str(PROJECT_ROOT / "outputs" / "edge_monitoring" / "edge_output.mp4")

CAMERA_ID = "CAM-01"

CONFIDENCE = 0.25
IMAGE_SIZE = 640

PPE_CONFIDENCE = 0.35

FRAME_SKIP = 1

COOLDOWN_SECONDS = 10

# Restricted zone
ZONE_LEFT = 0.60
ZONE_TOP = 0.30
ZONE_RIGHT = 0.95
ZONE_BOTTOM = 0.95


# ==========================================
# 2. INITIALIZE SYSTEM
# ==========================================

print("\n========================================")
print("       SMARTGUARD AI EDGE ENGINE")
print("========================================")

if not Path(MODEL_PATH).exists():
    raise FileNotFoundError(
        f"Model not found: {MODEL_PATH}"
    )

if not Path(VIDEO_PATH).exists():
    raise FileNotFoundError(
        f"Video not found: {VIDEO_PATH}"
    )

print("\nLoading ONNX model...")

model = YOLO(
    MODEL_PATH,
    task="detect"
)

print("ONNX model loaded successfully!")

print("\nInitializing alert database...")

initialize_database()

cooldown = AlertCooldown(
    cooldown_seconds=COOLDOWN_SECONDS
)

# Track previous safety states.
previous_zone_state = {}
previous_ppe_state = {}

print("Alert management initialized!")


# ==========================================
# 3. OPEN VIDEO
# ==========================================

print("\nOpening video...")

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError(
        "Unable to open video!"
    )

source_fps = cap.get(cv2.CAP_PROP_FPS)

width = int(
    cap.get(cv2.CAP_PROP_FRAME_WIDTH)
)

height = int(
    cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
)

total_frames = int(
    cap.get(cv2.CAP_PROP_FRAME_COUNT)
)

if source_fps <= 0:
    source_fps = 25.0

print("\n========== VIDEO INFORMATION ==========")

print("Resolution:", width, "x", height)
print("Source FPS:", source_fps)
print("Total frames:", total_frames)
print("Camera ID:", CAMERA_ID)

print("=======================================")


# ==========================================
# 4. RESTRICTED ZONE
# ==========================================

zone_polygon = [
    (int(width * ZONE_LEFT), int(height * ZONE_TOP)),
    (int(width * ZONE_RIGHT), int(height * ZONE_TOP)),
    (int(width * ZONE_RIGHT), int(height * ZONE_BOTTOM)),
    (int(width * ZONE_LEFT), int(height * ZONE_BOTTOM))
]

print("\nRestricted zone configured!")


# ==========================================
# 5. VIDEO WRITER
# ==========================================

Path(OUTPUT_PATH).parent.mkdir(
    parents=True,
    exist_ok=True
)

writer = cv2.VideoWriter(
    OUTPUT_PATH,
    cv2.VideoWriter_fourcc(*"mp4v"),
    source_fps,
    (width, height)
)

if not writer.isOpened():
    cap.release()

    raise RuntimeError(
        "Unable to initialize video writer!"
    )


# ==========================================
# 6. PERFORMANCE VARIABLES
# ==========================================

frame_count = 0
processed_frames = 0

total_pipeline_time = 0.0
total_inference_time = 0.0

zone_alert_count = 0
ppe_alert_count = 0

print("\n========================================")
print("       EDGE MONITORING STARTED")
print("========================================")


# ==========================================
# 7. HELPER: GET TRACKED PERSON IDS
# ==========================================

def get_person_track_ids(result):

    person_ids = []

    if result.boxes is None:
        return person_ids

    for index, box in enumerate(result.boxes):

        class_id = int(box.cls[0])

        class_name = result.names[class_id].lower()

        if class_name != "person":
            continue

        track_id = None

        if box.id is not None:
            track_id = int(box.id[0])

        # Fallback if tracker has not assigned an ID.
        if track_id is None:
            track_id = -(index + 1)

        person_ids.append(track_id)

    return person_ids


# ==========================================
# 8. HELPER: DRAW ALERT PANEL
# ==========================================

def draw_alert_panel(frame, alerts):

    panel_x = 15
    panel_y = height - 130

    panel_width = min(570, width - 30)
    panel_height = 115

    cv2.rectangle(
        frame,
        (panel_x, panel_y),
        (panel_x + panel_width, panel_y + panel_height),
        (25, 25, 25),
        -1
    )

    cv2.putText(
        frame,
        "SMARTGUARD AI - LIVE WARNINGS",
        (panel_x + 12, panel_y + 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (0, 255, 255),
        2
    )

    if not alerts:

        cv2.putText(
            frame,
            "No active safety alerts",
            (panel_x + 12, panel_y + 58),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 255, 0),
            2
        )

    else:

        for index, alert in enumerate(alerts[:3]):

            cv2.putText(
                frame,
                alert[:65],
                (panel_x + 12, panel_y + 55 + index * 23),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (0, 0, 255),
                2
            )

    return frame


# ==========================================
# 9. MAIN MONITORING LOOP
# ==========================================

try:

    while True:

        success, frame = cap.read()

        if not success:
            break

        frame_count += 1

        if frame_count % FRAME_SKIP != 0:

            writer.write(frame)

            continue

        pipeline_start = time.perf_counter()

        current_alerts = []

        # ----------------------------------
        # ONNX + BYTETRACK INFERENCE
        # ----------------------------------

        inference_start = time.perf_counter()

        results = model.track(
            source=frame,
            imgsz=IMAGE_SIZE,
            conf=CONFIDENCE,
            persist=True,
            tracker="bytetrack.yaml",
            verbose=False,
            device="cpu"
        )

        inference_time = (
            time.perf_counter() - inference_start
        )

        result = results[0]

        # DEBUG: Inspect model detections
        if frame_count <= 5:

            print("\n========== DETECTION DEBUG ==========")

            if result.boxes is not None:

                for box in result.boxes:

                    class_id = int(box.cls[0])
                    confidence = float(box.conf[0])

                    class_name = result.names[class_id]

                    print(
                        f"Class: {class_name} | "
                        f"Confidence: {confidence:.3f}"
                    )

            print("====================================")

        total_inference_time += inference_time

        # ----------------------------------
        # DRAW DETECTIONS
        # ----------------------------------

        annotated = result.plot()

        # ----------------------------------
        # GET TRACKED WORKERS
        # ----------------------------------

        person_ids = get_person_track_ids(result)

        # ----------------------------------
        # PPE COMPLIANCE
        # ----------------------------------

        ppe_reports = check_ppe(
            result,
            confidence_threshold=PPE_CONFIDENCE
        )

        # ----------------------------------
        # RESTRICTED ZONE
        # ----------------------------------

        zone_reports = check_restricted_zone(
            result,
            zone_polygon
        )

        annotated = draw_zone(
            annotated,
            zone_polygon
        )

        # ----------------------------------
        # MAP REPORTS TO TRACKED WORKERS
        # ----------------------------------

        for index, track_id in enumerate(person_ids):

            if index >= len(ppe_reports):
                break

            ppe = ppe_reports[index]

            if index >= len(zone_reports):
                break

            zone = zone_reports[index]

            # ------------------------------
            # PPE ALERTS
            # ------------------------------

            if not ppe["helmet_detected"]:

                event_type = "MISSING_HELMET"

                if cooldown.should_alert(
                    track_id,
                    event_type
                ):

                    created = create_alert(
                        camera_id=CAMERA_ID,
                        person_id=track_id,
                        event_type=event_type,
                        severity="WARNING",
                        description=(
                            "Worker helmet not detected"
                        ),
                        event_key=str(uuid.uuid4())
                    )

                    if created:

                        ppe_alert_count += 1

                        current_alerts.append(
                            f"WARNING: Worker {track_id} missing helmet"
                        )

            if not ppe["vest_detected"]:

                event_type = "MISSING_SAFETY_VEST"

                if cooldown.should_alert(
                    track_id,
                    event_type
                ):

                    created = create_alert(
                        camera_id=CAMERA_ID,
                        person_id=track_id,
                        event_type=event_type,
                        severity="WARNING",
                        description=(
                            "Worker safety vest not detected"
                        ),
                        event_key=str(uuid.uuid4())
                    )

                    if created:

                        ppe_alert_count += 1

                        current_alerts.append(
                            f"WARNING: Worker {track_id} missing vest"
                        )

            # ----------------------------------
            # SMART RESTRICTED ZONE ALERT
            # ----------------------------------

            was_inside = previous_zone_state.get(
                track_id, False
            )

            is_inside = zone["inside_zone"]

            if is_inside and not was_inside:

                event_type = "RESTRICTED_ZONE_ENTRY"

                if cooldown.should_alert(track_id, event_type):

                    created = create_alert(
                        camera_id=CAMERA_ID,
                        person_id=track_id,
                        event_type=event_type,
                        severity="CRITICAL",
                        description="Worker entered restricted zone",
                        event_key=str(uuid.uuid4())
                    )

                    if created:

                        zone_alert_count += 1

                        current_alerts.append(
                            f"CRITICAL: Worker {track_id} entered restricted zone"
                        )

            previous_zone_state[track_id] = is_inside

            # ------------------------------
            # DRAW WORKER STATUS
            # ------------------------------

            x1, y1, x2, y2 = zone["bbox"]

            if zone["inside_zone"]:

                worker_color = (0, 0, 255)

                worker_status = "ZONE VIOLATION"

            elif not (
                ppe["helmet_detected"]
                and ppe["vest_detected"]
            ):

                worker_color = (0, 165, 255)

                worker_status = "PPE CHECK REQUIRED"

            else:

                worker_color = (0, 255, 0)

                worker_status = "COMPLIANT"

            cv2.rectangle(
                annotated,
                (x1, y1),
                (x2, y2),
                worker_color,
                2
            )

            cv2.putText(
                annotated,
                f"Worker {track_id}: {worker_status}",
                (x1, max(y1 - 10, 20)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                worker_color,
                2
            )

        # ----------------------------------
        # PERFORMANCE METRICS
        # ----------------------------------

        pipeline_time = (
            time.perf_counter() - pipeline_start
        )

        total_pipeline_time += pipeline_time

        processed_frames += 1

        processing_fps = (
            1.0 / max(pipeline_time, 0.000001)
        )

        cv2.putText(
            annotated,
            f"EDGE FPS: {processing_fps:.2f}",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 0),
            2
        )

        cv2.putText(
            annotated,
            f"Latency: {pipeline_time * 1000:.2f} ms",
            (20, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 0),
            2
        )

        cv2.putText(
            annotated,
            f"Camera: {CAMERA_ID}",
            (20, 105),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 0),
            2
        )

        # ----------------------------------
        # WARNING PANEL
        # ----------------------------------

        annotated = draw_alert_panel(
            annotated,
            current_alerts
        )

        writer.write(annotated)

        # ----------------------------------
        # PROGRESS
        # ----------------------------------

        if frame_count % 30 == 0:

            print(
                f"Processed: {frame_count}/{total_frames} "
                f"| FPS: {processing_fps:.2f} "
                f"| Latency: {pipeline_time * 1000:.2f} ms"
            )

except KeyboardInterrupt:

    print("\nMonitoring interrupted by user.")

finally:

    cap.release()
    writer.release()


# ==========================================
# 10. FINAL REPORT
# ==========================================

print("\n========================================")
print("       SMARTGUARD AI EDGE REPORT")
print("========================================")

print("Camera:", CAMERA_ID)

print("Total frames:", frame_count)

print("Processed frames:", processed_frames)

print("PPE alerts generated:", ppe_alert_count)

print("Zone alerts generated:", zone_alert_count)

if processed_frames > 0:

    avg_inference = (
        total_inference_time / processed_frames
    )

    avg_pipeline = (
        total_pipeline_time / processed_frames
    )

    print(
        f"Average inference latency: "
        f"{avg_inference * 1000:.2f} ms"
    )

    print(
        f"Average inference FPS: "
        f"{1 / max(avg_inference, 0.000001):.2f}"
    )

    print(
        f"Average pipeline latency: "
        f"{avg_pipeline * 1000:.2f} ms"
    )

    print(
        f"Average pipeline FPS: "
        f"{1 / max(avg_pipeline, 0.000001):.2f}"
    )

print("\nOutput video:", OUTPUT_PATH)

print("\nSmartGuard AI Edge Monitoring Completed!")

print("========================================")
