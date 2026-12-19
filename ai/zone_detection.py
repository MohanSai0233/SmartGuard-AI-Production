import cv2
import numpy as np


def is_inside_zone(point, polygon):
    """
    Returns True if a point is inside or on the boundary
    of the restricted polygon.
    """
    polygon = np.array(polygon, dtype=np.int32)
    result = cv2.pointPolygonTest(polygon, (float(point[0]), float(point[1])), False)
    return result >= 0


def check_restricted_zone(result, zone_polygon):
    """
    Check whether detected people enter the restricted zone.
    Uses bottom-center of person bounding box as the approximate footpoint.
    """
    reports = []
    person_index = 0

    for box in result.boxes:
        class_id = int(box.cls[0])
        class_name = result.names[class_id].lower()

        if class_name != "person":
            continue

        person_index += 1
        index = person_index

        x1, y1, x2, y2 = map(int, box.xyxy[0])
        foot_x = int((x1 + x2) / 2)
        foot_y = int(y2)
        footpoint = (foot_x, foot_y)

        inside = is_inside_zone(footpoint, zone_polygon)

        reports.append({
            "person": index,
            "bbox": (x1, y1, x2, y2),
            "footpoint": footpoint,
            "inside_zone": inside,
        })

    return reports


def draw_zone(image, zone_polygon, reports=None):
    """
    Draw the restricted zone polygon and (if provided) each person's
    footpoint and zone status on the image.
    """
    overlay = image.copy()
    pts = np.array(zone_polygon, dtype=np.int32)

    # Semi-transparent red fill + solid red border
    cv2.fillPoly(overlay, [pts], (0, 0, 255))
    cv2.addWeighted(overlay, 0.25, image, 0.75, 0, image)
    cv2.polylines(image, [pts], isClosed=True, color=(0, 0, 255), thickness=2)

    # Label the restricted zone
    label_pos = (int(pts[0][0]), max(int(pts[0][1]) - 10, 20))
    cv2.putText(
        image,
        "RESTRICTED ZONE",
        label_pos,
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 0, 255),
        2,
    )

    if reports:
        for report in reports:
            fx, fy = report["footpoint"]
            inside = report["inside_zone"]
            color = (0, 0, 255) if inside else (0, 255, 0)
            status = "RESTRICTED ZONE ENTRY" if inside else "OUTSIDE RESTRICTED ZONE"

            cv2.circle(image, (fx, fy), 6, color, -1)
            cv2.putText(
                image,
                f"Person {report['person']}: {status}",
                (fx - 40, max(fy - 12, 20)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                2,
            )

    return image