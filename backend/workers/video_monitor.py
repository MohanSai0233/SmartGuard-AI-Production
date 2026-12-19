
import cv2
import time
import uuid

from pathlib import Path
from ultralytics import YOLO

from ai.zone_detection import (
    check_restricted_zone,
    draw_zone
)

from backend.alert_manager import (
    initialize_database,
    create_alert
)

from backend.alert_cooldown import AlertCooldown
from backend.settings import DEMO_VIDEO_PATH, MODEL_PATH, PROJECT_ROOT


# ==========================================
# 1. CONFIGURATION
# ==========================================

MODEL_PATH = str(MODEL_PATH)

VIDEO_PATH = str(DEMO_VIDEO_PATH)

OUTPUT_PATH = (
    str(PROJECT_ROOT / "outputs" / "video_monitoring" / "monitored_video.mp4")
)

CAMERA_ID = "CAM-01"

CONFIDENCE = 0.25

COOLDOWN_SECONDS = 10

FRAME_SKIP = 1


# ==========================================
# 2. INITIALIZE SMARTGUARD AI
# ==========================================

print("\n====================================")
print("       SMARTGUARD AI SYSTEM")
print("====================================")

print("\nLoading YOLO model...")

model = YOLO(MODEL_PATH)

print("YOLO model loaded successfully!")

print("\nInitializing alert database...")

initialize_database()

cooldown = AlertCooldown(
    cooldown_seconds=COOLDOWN_SECONDS
)

print("Alert management initialized!")


# ==========================================
# 3. OPEN VIDEO
# ==========================================

print("\nOpening video...")

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError(
        f"Unable to open video: {VIDEO_PATH}"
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

print("Total Frames:", total_frames)

print("=======================================")


# ==========================================
# 4. DEFINE RESTRICTED ZONE
# ==========================================

zone_polygon = [
    (int(width * 0.60), int(height * 0.30)),
    (int(width * 0.95), int(height * 0.30)),
    (int(width * 0.95), int(height * 0.95)),
    (int(width * 0.60), int(height * 0.95))
]

print("\nRestricted zone configured!")


# ==========================================
# 5. CREATE VIDEO OUTPUT
# ==========================================

Path(OUTPUT_PATH).parent.mkdir(
    parents=True,
    exist_ok=True
)

fourcc = cv2.VideoWriter_fourcc(
    *"mp4v"
)

writer = cv2.VideoWriter(
    OUTPUT_PATH,
    fourcc,
    source_fps,
    (width, height)
)

if not writer.isOpened():

    cap.release()

    raise RuntimeError(
        "Unable to create output video!"
    )


# ==========================================
# 6. PERFORMANCE VARIABLES
# ==========================================

frame_count = 0

processed_frames = 0

total_inference_time = 0.0

zone_alert_count = 0

active_workers = set()

# Track zone state to detect entry transitions.
previous_zone_state = {}

# ==========================================
# 7. START VIDEO MONITORING
# ==========================================

print("\n====================================")
print("      VIDEO MONITORING STARTED")
print("====================================\n")


try:

    while True:

        success, frame = cap.read()

        if not success:
            break

        frame_count += 1

        # ----------------------------------
        # FRAME SKIPPING
        # ----------------------------------

        if frame_count % FRAME_SKIP != 0:

            writer.write(frame)

            continue

        # ----------------------------------
        # YOLO + BYTETRACK INFERENCE
        # ----------------------------------

        start_time = time.perf_counter()

        results = model.track(
            source=frame,
            imgsz=640,
            conf=CONFIDENCE,
            persist=True,
            tracker="bytetrack.yaml",
            verbose=False
        )

        result = results[0]

        inference_time = (
            time.perf_counter() - start_time
        )

        total_inference_time += inference_time

        processed_frames += 1

        # ----------------------------------
        # DRAW YOLO DETECTIONS
        # ----------------------------------

        annotated = result.plot()

        # ----------------------------------
        # RESTRICTED ZONE DETECTION
        # ----------------------------------

        reports = check_restricted_zone(
            result,
            zone_polygon
        )

        annotated = draw_zone(
            annotated,
            zone_polygon
        )

        # ----------------------------------
        # WORKER TRACKING
        # ----------------------------------

        current_workers = set()

        if result.boxes is not None:

            boxes = result.boxes

            if boxes.id is not None:

                track_ids = (
                    boxes.id.int().cpu().tolist()
                )

                person_boxes = []

                for box, track_id in zip(
                    boxes,
                    track_ids
                ):

                    class_id = int(box.cls[0])

                    class_name = (
                        result.names[class_id].lower()
                    )

                    if class_name != "person":
                        continue

                    person_boxes.append(
                        (box, track_id)
                    )

                # Reports are generated in person order.
                for (box, track_id), report in zip(
                    person_boxes,
                    reports
                ):

                    current_workers.add(track_id)

                    x1, y1, x2, y2 = map(
                        int,
                        box.xyxy[0].tolist()
                    )

                    foot_x, foot_y = report["footpoint"]

                    inside_zone = report["inside_zone"]

                    color = (
                        (0, 0, 255)
                        if inside_zone
                        else (0, 255, 0)
                    )

                    # ----------------------------------
                    # ZONE ENTRY TRANSITION
                    # ----------------------------------

                    was_inside = previous_zone_state.get(
                        track_id,
                        False
                    )

                    entered_zone = (
                        inside_zone and not was_inside
                    )

                    previous_zone_state[
                        track_id
                    ] = inside_zone

                    # ----------------------------------
                    # GENERATE ZONE ALERT
                    # ----------------------------------

                    if entered_zone:

                        if cooldown.should_alert(
                            track_id,
                            "ZONE_ENTRY"
                        ):

                            event_created = create_alert(
                                camera_id=CAMERA_ID,
                                person_id=track_id,
                                event_type="RESTRICTED_ZONE_ENTRY",
                                severity="CRITICAL",
                                description=(
                                    "Tracked worker entered "
                                    "restricted zone"
                                ),
                                event_key=uuid.uuid4().hex
                            )

                            if event_created:

                                zone_alert_count += 1

                    # ----------------------------------
                    # DISPLAY TRACKING INFORMATION
                    # ----------------------------------

                    label = (
                        f"Worker ID: {track_id}"
                    )

                    if inside_zone:

                        label += " | ZONE ALERT"

                    cv2.putText(
                        annotated,
                        label,
                        (x1, max(y1 - 10, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        color,
                        2
                    )

                    cv2.circle(
                        annotated,
                        (foot_x, foot_y),
                        6,
                        color,
                        -1
                    )

        # ----------------------------------
        # CLEAN UP LOST TRACKS
        # ----------------------------------

        lost_workers = (
            active_workers - current_workers
        )

        for worker_id in lost_workers:

            previous_zone_state.pop(
                worker_id,
                None
            )

        active_workers = current_workers

        # ----------------------------------
        # PERFORMANCE CALCULATION
        # ----------------------------------

        processing_fps = (
            1.0 / max(inference_time, 0.000001)
        )

        latency_ms = inference_time * 1000

        cv2.putText(
            annotated,
            f"Inference FPS: {processing_fps:.2f}",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 0),
            2
        )

        cv2.putText(
            annotated,
            f"Latency: {latency_ms:.2f} ms",
            (20, 65),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 0),
            2
        )

        # ----------------------------------
        # SAVE ANNOTATED FRAME
        # ----------------------------------

        writer.write(annotated)

        # ----------------------------------
        # TERMINAL PROGRESS
        # ----------------------------------

        if frame_count % 30 == 0:

            print(
                f"Processed: {frame_count}/{total_frames} "
                f"| FPS: {processing_fps:.2f} "
                f"| Latency: {latency_ms:.2f} ms"
            )


finally:

    cap.release()

    writer.release()


# ==========================================
# 8. FINAL PERFORMANCE REPORT
# ==========================================

print("\n====================================")
print("       SMARTGUARD AI REPORT")
print("====================================")

print("Total Frames:", frame_count)

print("Processed Frames:", processed_frames)

print("Zone Alerts Generated:", zone_alert_count)

if processed_frames > 0:

    average_latency = (
        total_inference_time / processed_frames
    )

    average_fps = (
        processed_frames / total_inference_time
    )

    print(
        f"Average Inference Latency: "
        f"{average_latency * 1000:.2f} ms"
    )

    print(
        f"Average Inference FPS: "
        f"{average_fps:.2f}"
    )

print("\nOutput Video:", OUTPUT_PATH)

print("\nVideo Monitoring Completed Successfully!")

print("====================================")
