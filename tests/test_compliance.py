import unittest

import numpy as np

from ai.compliance import (
    annotate_ppe_result,
    check_ppe,
    summarize_ppe_reports,
)


class FakeBox:
    def __init__(self, class_id, confidence, coordinates):
        self.cls = [class_id]
        self.conf = [confidence]
        self.xyxy = [np.asarray(coordinates, dtype=float)]


class FakeResult:
    names = {
        0: "person",
        1: "helmet",
        2: "safety-vest",
    }

    def __init__(self, boxes):
        self.boxes = boxes

    def plot(self):
        return np.zeros((80, 80, 3), dtype=np.uint8)


class PpeComplianceTests(unittest.TestCase):
    def test_compliance_reports_and_summary_use_person_detections(self):
        result = FakeResult(
            [
                FakeBox(0, 0.95, (10, 10, 70, 70)),
                FakeBox(1, 0.90, (25, 12, 35, 25)),
                FakeBox(2, 0.92, (20, 28, 60, 55)),
            ]
        )

        reports = check_ppe(result)
        self.assertEqual(len(reports), 1)
        self.assertTrue(reports[0]["helmet_detected"])
        self.assertTrue(reports[0]["vest_detected"])
        self.assertEqual(
            summarize_ppe_reports(reports),
            {
                "people_detected": 1,
                "compliant": 1,
                "needs_check": 0,
                "missing_helmet": 0,
                "missing_vest": 0,
            },
        )

    def test_missing_ppe_is_annotated_and_counted(self):
        result = FakeResult([FakeBox(0, 0.95, (10, 10, 70, 70))])

        annotated, reports = annotate_ppe_result(result)

        self.assertEqual(annotated.shape, (80, 80, 3))
        self.assertEqual(reports[0]["status"], "CHECK REQUIRED")
        self.assertEqual(
            summarize_ppe_reports(reports)["needs_check"],
            1,
        )
        self.assertEqual(
            summarize_ppe_reports(reports)["missing_helmet"],
            1,
        )
        self.assertEqual(
            summarize_ppe_reports(reports)["missing_vest"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
