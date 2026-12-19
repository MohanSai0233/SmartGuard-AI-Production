
import cv2
import time

from pathlib import Path
from ultralytics import YOLO

from ai.zone_detection import (
    check_restricted_zone,
    draw_zone
)
from backend.settings import DEMO_VIDEO_PATH, ONNX_MODEL_PATH, PROJECT_ROOT


# ==================================
# CONFIGURATION
# ==================================

MODEL_PATH = str(ONNX_MODEL_PATH)

VIDEO_PATH = str(DEMO_VIDEO_PATH)

OUTPUT_PATH = (
    str(PROJECT_ROOT / "outputs" / "video_monitoring" / "onnx_test.mp4")
)

CONFIDENCE = 0.25

IMAGE_SIZE = 640

FRAME_SKIP = 1


# ==================================
# LOAD ONNX MODEL
# ==================================

print("\nLoading ONNX model...")

model = YOLO(
    MODEL_PATH,
    task="detect"
)

print("ONNX model loaded!")


# ==================================
# OPEN VIDEO
# ==================================

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError("Cannot open video!")


fps = cap.get(cv2.CAP_PROP_FPS)

width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

total_frames = int(
    cap.get(cv2.CAP_PROP_FRAME_COUNT)
)

if fps <= 0:
    fps = 25.0


# ==================================
# RESTRICTED ZONE
# ==================================

zone_polygon = [
    (int(width * 0.60), int(height * 0.30)),
    (int(width * 0.95), int(height * 0.30)),
    (int(width * 0.95), int(height * 0.95)),
    (int(width * 0.60), int(height * 0.95))
]


# ==================================
# OUTPUT VIDEO
# ==================================

Path(OUTPUT_PATH).parent.mkdir(
    parents=True,
    exist_ok=True
)

writer = cv2.VideoWriter(
    OUTPUT_PATH,
    cv2.VideoWriter_fourcc(*"mp4v"),
    fps,
    (width, height)
)

if not writer.isOpened():
    cap.release()
    raise RuntimeError("Cannot create output video!")


# ==================================
# MONITORING
# ==================================

frame_count = 0
processed_frames = 0

total_inference_time = 0.0
total_processing_time = 0.0

try:

    while True:

        success, frame = cap.read()

        if not success:
            break

        frame_count += 1

        if frame_count % FRAME_SKIP != 0:
            writer.write(frame)
            continue

        frame_start = time.perf_counter()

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

        annotated = result.plot()

        reports = check_restricted_zone(
            result,
            zone_polygon
        )

        annotated = draw_zone(
            annotated,
            zone_polygon
        )

        for report in reports:

            x, y = report["footpoint"]

            inside = report["inside_zone"]

            color = (
                (0, 0, 255)
                if inside
                else (0, 255, 0)
            )

            cv2.circle(
                annotated,
                (x, y),
                6,
                color,
                -1
            )

        frame_time = (
            time.perf_counter() - frame_start
        )

        total_inference_time += inference_time
        total_processing_time += frame_time

        processed_frames += 1

        processing_fps = 1.0 / max(frame_time, 0.000001)

        cv2.putText(
            annotated,
            f"ONNX FPS: {processing_fps:.2f}",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 0),
            2
        )

        writer.write(annotated)

        if frame_count % 30 == 0:

            print(
                f"Processed {frame_count}/{total_frames} "
                f"| FPS: {processing_fps:.2f}"
            )

finally:

    cap.release()
    writer.release()


# ==================================
# FINAL REPORT
# ==================================

print("\n===== ONNX VIDEO REPORT =====")

print("Total frames:", frame_count)
print("Processed frames:", processed_frames)

if processed_frames:

    avg_inference = (
        total_inference_time / processed_frames
    )

    avg_processing = (
        total_processing_time / processed_frames
    )

    print(
        f"Average inference latency: "
        f"{avg_inference * 1000:.2f} ms"
    )

    print(
        f"Average inference FPS: "
        f"{1 / avg_inference:.2f}"
    )

    print(
        f"Average pipeline latency: "
        f"{avg_processing * 1000:.2f} ms"
    )

    print(
        f"Average pipeline FPS: "
        f"{1 / avg_processing:.2f}"
    )

print("\nOutput:", OUTPUT_PATH)

print("ONNX video testing completed!")
