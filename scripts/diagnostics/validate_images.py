
from ultralytics import YOLO
import time
from backend.settings import MODEL_PATH, PROJECT_ROOT

MODEL_PATH = str(MODEL_PATH)
IMAGE_DIR = PROJECT_ROOT / "data" / "sample_images"

model = YOLO(MODEL_PATH)

images = list(IMAGE_DIR.glob("*.jpg")) + list(
    IMAGE_DIR.glob("*.png")
)

if not images:
    raise RuntimeError("No sample images found!")

total_time = 0

for image in images:

    start = time.perf_counter()

    results = model.predict(
        source=str(image),
        imgsz=640,
        conf=0.25,
        verbose=False
    )

    elapsed = time.perf_counter() - start
    total_time += elapsed

    print(f"\nImage: {image.name}")
    print(f"Inference time: {elapsed*1000:.2f} ms")

    for result in results:
        for box in result.boxes:
            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            print(
                f"{model.names[class_id]}: "
                f"{confidence:.2f}"
            )

print("\n===== SUMMARY =====")
print("Images tested:", len(images))
print("Average inference time (s):",
      total_time / len(images))
print("Average FPS:",
      len(images) / total_time)
