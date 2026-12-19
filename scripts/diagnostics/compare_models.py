
import time
from collections import Counter

from ultralytics import YOLO
from backend.settings import MODEL_PATH, ONNX_MODEL_PATH, PROJECT_ROOT


# =====================================
# CONFIGURATION
# =====================================

PT_MODEL = str(MODEL_PATH)
ONNX_MODEL = str(ONNX_MODEL_PATH)

IMAGE_DIR = PROJECT_ROOT / "data" / "sample_images"

IMAGE_SIZE = 640
CONFIDENCE = 0.25

WARMUP_RUNS = 3
TEST_RUNS = 10


# =====================================
# FIND TEST IMAGES
# =====================================

image_paths = sorted(
    list(IMAGE_DIR.glob("*.jpg")) +
    list(IMAGE_DIR.glob("*.jpeg")) +
    list(IMAGE_DIR.glob("*.png"))
)

if not image_paths:
    raise RuntimeError("No test images found!")


# =====================================
# LOAD MODELS
# =====================================

print("\nLoading PyTorch model...")

pt_model = YOLO(PT_MODEL)

print("PyTorch model loaded!")

print("\nLoading ONNX model...")

onnx_model = YOLO(ONNX_MODEL, task="detect")

print("ONNX model loaded!")


# =====================================
# INFERENCE TEST FUNCTION
# =====================================

def benchmark_model(model, image_path):

    # Warmup
    for _ in range(WARMUP_RUNS):

        model.predict(
            source=str(image_path),
            imgsz=IMAGE_SIZE,
            conf=CONFIDENCE,
            device="cpu",
            verbose=False
        )

    latencies = []
    final_result = None

    # Actual benchmark
    for _ in range(TEST_RUNS):

        start = time.perf_counter()

        results = model.predict(
            source=str(image_path),
            imgsz=IMAGE_SIZE,
            conf=CONFIDENCE,
            device="cpu",
            verbose=False
        )

        elapsed = time.perf_counter() - start

        latencies.append(elapsed)

        final_result = results[0]

    average_latency = sum(latencies) / len(latencies)

    average_fps = 1.0 / average_latency

    # Detection class counts
    detected_classes = []

    if final_result.boxes is not None:

        for class_id in final_result.boxes.cls.tolist():

            class_name = final_result.names[int(class_id)]

            detected_classes.append(class_name)

    class_counts = Counter(detected_classes)

    return {
        "latency": average_latency * 1000,
        "fps": average_fps,
        "counts": class_counts
    }


# =====================================
# RUN COMPARISON
# =====================================

all_results = []

for image_path in image_paths:

    print("\n=================================")
    print("Image:", image_path.name)
    print("=================================")

    print("\nTesting PyTorch...")

    pt_result = benchmark_model(
        pt_model,
        image_path
    )

    print("\nTesting ONNX...")

    onnx_result = benchmark_model(
        onnx_model,
        image_path
    )

    print("\nPYTORCH RESULTS")

    print(
        f"Latency: {pt_result['latency']:.2f} ms"
    )

    print(
        f"FPS: {pt_result['fps']:.2f}"
    )

    print(
        "Detections:",
        dict(pt_result["counts"])
    )

    print("\nONNX RESULTS")

    print(
        f"Latency: {onnx_result['latency']:.2f} ms"
    )

    print(
        f"FPS: {onnx_result['fps']:.2f}"
    )

    print(
        "Detections:",
        dict(onnx_result["counts"])
    )

    speed_change = (
        (pt_result["latency"] - onnx_result["latency"])
        / pt_result["latency"]
    ) * 100

    print(
        f"\nONNX latency improvement: "
        f"{speed_change:.2f}%"
    )

    all_results.append({
        "image": image_path.name,
        "pt": pt_result,
        "onnx": onnx_result
    })


# =====================================
# FINAL REPORT
# =====================================

if all_results:

    pt_avg = sum(
        item["pt"]["latency"]
        for item in all_results
    ) / len(all_results)

    onnx_avg = sum(
        item["onnx"]["latency"]
        for item in all_results
    ) / len(all_results)

    print("\n=================================")
    print("SMARTGUARD AI ONNX REPORT")
    print("=================================")

    print(f"Images tested: {len(all_results)}")

    print(f"PyTorch latency: {pt_avg:.2f} ms")

    print(f"ONNX latency: {onnx_avg:.2f} ms")

    print(f"PyTorch FPS: {1000 / pt_avg:.2f}")

    print(f"ONNX FPS: {1000 / onnx_avg:.2f}")

    print(
        "Overall latency improvement: "
        f"{((pt_avg - onnx_avg) / pt_avg) * 100:.2f}%"
    )

    print("\nTesting completed!")
