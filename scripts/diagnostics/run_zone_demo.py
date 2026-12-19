import cv2
from ultralytics import YOLO

from ai.zone_detection import check_restricted_zone, draw_zone
from backend.alert_manager import initialize_database, create_alert
from backend.settings import MODEL_PATH, PROJECT_ROOT

model = YOLO(str(MODEL_PATH))

IMAGE_DIR = PROJECT_ROOT / "data" / "sample_images"
OUTPUT_DIR = PROJECT_ROOT / "outputs" / "zone_detection"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

initialize_database()

images = list(IMAGE_DIR.glob("*.jpg"))

for image_path in images:
    print("\n==============================")
    print("Image:", image_path.name)

    results = model.predict(
        source=str(image_path),
        imgsz=640,
        conf=0.25,
        verbose=False,
    )

    for result in results:
        image = result.orig_img.copy()
        height, width = image.shape[:2]

        zone_polygon = [
            (int(width * 0.60), int(height * 0.30)),
            (int(width * 0.95), int(height * 0.30)),
            (int(width * 0.95), int(height * 0.95)),
            (int(width * 0.60), int(height * 0.95)),
        ]

        reports = check_restricted_zone(result, zone_polygon)

        for report in reports:
            status = (
                "RESTRICTED ZONE ENTRY"
                if report["inside_zone"]
                else "OUTSIDE RESTRICTED ZONE"
            )
            print(f"Person {report['person']}: {status}")

            if report["inside_zone"]:
                create_alert(
                    camera_id="CAM-01",
                    person_id=report["person"],
                    event_type="RESTRICTED_ZONE_ENTRY",
                    severity="CRITICAL",
                    description="Person detected inside restricted zone",
                    event_key=f"{image_path.name}_{report['person']}_ZONE",
                )

        annotated_image = draw_zone(image, zone_polygon, reports)
        output_path = OUTPUT_DIR / image_path.name
        cv2.imwrite(str(output_path), annotated_image)
        print("Saved:", output_path)

print("\nRestricted-zone testing completed!")