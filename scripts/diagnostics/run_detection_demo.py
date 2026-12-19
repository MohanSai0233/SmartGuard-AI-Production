from ultralytics import YOLO
from backend.settings import MODEL_PATH, PROJECT_ROOT

# Load SH17 pretrained model
model = YOLO(str(MODEL_PATH))

# Run object detection
results = model.predict(
    source=str(PROJECT_ROOT / "data" / "sample_images" / "images.jpg"),
    imgsz=640,
    conf=0.25,
    save=True
)

# Display detected objects
for result in results:
    print("\n===== DETECTION RESULTS =====")
    for box in result.boxes:
        class_id = int(box.cls[0])
        confidence = float(box.conf[0])
        class_name = model.names[class_id]
        print(f"Object: {class_name} | Confidence: {confidence:.2f}")

print("\nDetection completed!")