
import cv2


def check_ppe(result, confidence_threshold=0.25):
    """
    Associate helmet and safety vest detections
    with detected workers using bounding boxes.
    """

    if result.boxes is None or len(result.boxes) == 0:
        return []

    detections = []

    for box in result.boxes:
        class_id = int(box.cls[0])
        confidence = float(box.conf[0])

        class_name = result.names[class_id].lower().strip()

        if confidence < confidence_threshold:
            continue

        coordinates = box.xyxy[0].tolist()

        detections.append({
            "name": class_name,
            "confidence": confidence,
            "box": coordinates
        })

    people = [
        d for d in detections
        if d["name"] == "person"
    ]

    helmets = [
        d for d in detections
        if "helmet" in d["name"]
    ]

    vests = [
        d for d in detections
        if "vest" in d["name"]
    ]

    reports = []

    for index, person in enumerate(people, start=1):

        x1, y1, x2, y2 = person["box"]

        height = y2 - y1

        def belongs_to_person(detection, top, bottom):

            px1, py1, px2, py2 = detection["box"]

            cx = (px1 + px2) / 2
            cy = (py1 + py2) / 2

            return (
                x1 <= cx <= x2
                and y1 + top * height <= cy <= y1 + bottom * height
            )

        has_helmet = any(
            belongs_to_person(h, 0.0, 0.45)
            for h in helmets
        )

        has_vest = any(
            belongs_to_person(v, 0.20, 0.90)
            for v in vests
        )

        reports.append({
            "person": index,
            "bbox": tuple(int(round(value)) for value in person["box"]),
            "helmet_detected": has_helmet,
            "vest_detected": has_vest,
            "status": (
                "PPE DETECTED"
                if has_helmet and has_vest
                else "CHECK REQUIRED"
            )
        })

    return reports


def summarize_ppe_reports(reports):
    return {
        "people_detected": len(reports),
        "compliant": sum(
            report["helmet_detected"] and report["vest_detected"]
            for report in reports
        ),
        "needs_check": sum(
            not (report["helmet_detected"] and report["vest_detected"])
            for report in reports
        ),
        "missing_helmet": sum(
            not report["helmet_detected"]
            for report in reports
        ),
        "missing_vest": sum(
            not report["vest_detected"]
            for report in reports
        ),
    }


def annotate_ppe_result(result, confidence_threshold=0.25):
    reports = check_ppe(result, confidence_threshold)
    annotated = result.plot()

    for report in reports:
        x1, y1, x2, y2 = report["bbox"]
        compliant = report["helmet_detected"] and report["vest_detected"]
        color = (0, 200, 0) if compliant else (0, 165, 255)
        label = "PPE COMPLIANT" if compliant else "PPE CHECK REQUIRED"
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        cv2.putText(
            annotated,
            label,
            (x1, max(y1 - 10, 20)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            2,
        )

    return annotated, reports
