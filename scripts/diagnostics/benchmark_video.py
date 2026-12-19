
import cv2
import time
import torch
import numpy as np

from ultralytics import YOLO
from backend.settings import DEMO_VIDEO_PATH, MODEL_PATH as DEFAULT_MODEL_PATH

MODEL_PATH = str(DEFAULT_MODEL_PATH)
VIDEO_PATH = str(DEMO_VIDEO_PATH)

IMAGE_SIZES = [320, 416, 640]

DEVICE = 0 if torch.cuda.is_available() else "cpu"

WARMUP_FRAMES = 10
TEST_FRAMES = 100

print("================================")
print("SMARTGUARD AI EDGE BENCHMARK")
print("================================")

print("Device:", DEVICE)

model = YOLO(MODEL_PATH)

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError("Cannot open test video")

results_summary = []

for image_size in IMAGE_SIZES:

    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    latencies = []

    print(f"\nTesting image size: {image_size}")

    # Warmup
    for _ in range(WARMUP_FRAMES):

        success, frame = cap.read()

        if not success:
            break

        model.predict(
            frame,
            imgsz=image_size,
            device=DEVICE,
            verbose=False
        )

    # Benchmark
    for _ in range(TEST_FRAMES):

        success, frame = cap.read()

        if not success:
            break

        if DEVICE != "cpu":
            torch.cuda.synchronize()

        start = time.perf_counter()

        model.predict(
            frame,
            imgsz=image_size,
            device=DEVICE,
            verbose=False
        )

        if DEVICE != "cpu":
            torch.cuda.synchronize()

        elapsed = time.perf_counter() - start

        latencies.append(elapsed)

    if not latencies:
        print("No frames processed!")
        continue

    average_latency = np.mean(latencies)

    average_fps = 1.0 / average_latency

    results_summary.append({
        "image_size": image_size,
        "latency_ms": average_latency * 1000,
        "fps": average_fps
    })

    print(
        f"Average latency: "
        f"{average_latency * 1000:.2f} ms"
    )

    print(
        f"Average FPS: {average_fps:.2f}"
    )

cap.release()

print("\n================================")
print("FINAL EDGE BENCHMARK RESULTS")
print("================================")

print(
    f"{'Image Size':<15}"
    f"{'Latency (ms)':<18}"
    f"{'FPS':<12}"
)

for result in results_summary:

    print(
        f"{result['image_size']:<15}"
        f"{result['latency_ms']:<18.2f}"
        f"{result['fps']:<12.2f}"
    )

print("\nBenchmark completed!")
