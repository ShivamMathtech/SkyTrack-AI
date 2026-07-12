import unittest

from app.geometry import (
    detection_is_in_roi,
    intersection_over_box,
    map_widget_rect_to_frame,
    normalize_rect,
    point_in_rect,
)


class GeometryTests(unittest.TestCase):
    def test_normalize_and_clamp(self):
        self.assertEqual(normalize_rect((90, 70, -5, -8), 100, 80), (0, 0, 90, 70))

    def test_reject_tiny_rectangle(self):
        self.assertIsNone(normalize_rect((2, 2, 4, 4), 100, 100))

    def test_point_inside(self):
        self.assertTrue(point_in_rect((15, 15), (10, 10, 20, 20)))
        self.assertFalse(point_in_rect((25, 15), (10, 10, 20, 20)))

    def test_intersection_fraction(self):
        self.assertAlmostEqual(intersection_over_box((0, 0, 10, 10), (0, 0, 5, 10)), 0.5)

    def test_detection_roi_logic(self):
        self.assertTrue(detection_is_in_roi((10, 10, 30, 30), (20, 20), (18, 18, 25, 25)))
        self.assertFalse(detection_is_in_roi((10, 10, 20, 20), (15, 15), (50, 50, 70, 70)))

    def test_widget_to_frame_mapping_letterbox(self):
        # 1920x1080 displayed in an 800x600 widget has 75px top/bottom bars.
        mapped = map_widget_rect_to_frame((0, 75, 800, 525), (800, 600), (1920, 1080))
        self.assertEqual(mapped, (0, 0, 1920, 1080))


if __name__ == "__main__":
    unittest.main()
