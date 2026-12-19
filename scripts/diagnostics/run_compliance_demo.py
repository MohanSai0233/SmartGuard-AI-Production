
from ultralytics import YOLO
from ai.compliance import check_ppe
from pathlib import Path
import cv2
from backend.settings import MODEL_PATH, PROJECT_ROOT

model = YOLO(str(MODEL_PATH))

OUTPUT_DIR = PROJECT_ROOT / "outputs" / "compliance"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

results = model.predict(
    source=str(PROJECT_ROOT / "data" / "sample_images"),
    imgsz=640,
    conf=0.25,
    verbose=False
)

for result in results:
    print("\nImage:", result.path)

    reports = check_ppe(result)

    # Draw the model's detections
    annotated = result.plot()

    # Add compliance status above each person
    people = [
        box for box in result.boxes
        if result.names[int(box.cls[0])].lower() == "person"
    ]

    for person_box, report in zip(people, reports):
        x1, y1, x2, y2 = map(int, person_box.xyxy[0].tolist())

        status = report["status"]
        cv2.putText(
            annotated,
            status,
            (x1, max(y1 - 10, 20)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0) if status == "PPE DETECTED" else (0, 165, 255),
            2
        )

    output_path = OUTPUT_DIR / Path(result.path).name
    cv2.imwrite(str(output_path), annotated)

    print("Saved:", output_path)

print("\nVisual compliance testing completed!")
