from __future__ import annotations

from typing import Iterable, Optional, Sequence, Tuple

Rect = Tuple[int, int, int, int]


def normalize_rect(rect: Sequence[int], frame_width: int, frame_height: int) -> Optional[Rect]:
    """Normalize, clamp, and validate an x1,y1,x2,y2 rectangle."""
    if len(rect) != 4 or frame_width <= 0 or frame_height <= 0:
        return None

    x1, y1, x2, y2 = (int(v) for v in rect)
    left, right = sorted((x1, x2))
    top, bottom = sorted((y1, y2))

    left = max(0, min(left, frame_width - 1))
    right = max(0, min(right, frame_width))
    top = max(0, min(top, frame_height - 1))
    bottom = max(0, min(bottom, frame_height))

    if right - left < 4 or bottom - top < 4:
        return None
    return left, top, right, bottom


def point_in_rect(point: tuple[int, int], rect: Rect) -> bool:
    x, y = point
    x1, y1, x2, y2 = rect
    return x1 <= x <= x2 and y1 <= y <= y2


def intersection_over_box(box: Rect, roi: Rect) -> float:
    """Return the fraction of the detection box covered by the ROI."""
    bx1, by1, bx2, by2 = box
    rx1, ry1, rx2, ry2 = roi

    ix1, iy1 = max(bx1, rx1), max(by1, ry1)
    ix2, iy2 = min(bx2, rx2), min(by2, ry2)
    iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
    intersection = iw * ih
    box_area = max(1, (bx2 - bx1) * (by2 - by1))
    return intersection / box_area


def detection_is_in_roi(box: Rect, center: tuple[int, int], roi: Rect, threshold: float = 0.15) -> bool:
    return point_in_rect(center, roi) or intersection_over_box(box, roi) >= threshold


def map_widget_rect_to_frame(
    widget_rect: Sequence[int],
    widget_size: tuple[int, int],
    frame_size: tuple[int, int],
) -> Optional[Rect]:
    """
    Map a drag rectangle from an aspect-ratio-preserving video widget to frame coordinates.
    Empty letterbox regions are excluded.
    """
    ww, wh = widget_size
    fw, fh = frame_size
    if min(ww, wh, fw, fh) <= 0:
        return None

    scale = min(ww / fw, wh / fh)
    draw_w, draw_h = fw * scale, fh * scale
    offset_x = (ww - draw_w) / 2
    offset_y = (wh - draw_h) / 2

    x1, y1, x2, y2 = widget_rect
    x1 = (x1 - offset_x) / scale
    x2 = (x2 - offset_x) / scale
    y1 = (y1 - offset_y) / scale
    y2 = (y2 - offset_y) / scale

    return normalize_rect((x1, y1, x2, y2), fw, fh)
