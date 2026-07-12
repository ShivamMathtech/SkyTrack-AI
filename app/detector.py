from __future__ import annotations

import math
from collections import OrderedDict
from typing import Optional

import cv2
import numpy as np

from .models import Detection


class CentroidTracker:
    """Small dependency-free tracker used only by the OpenCV fallback detector."""

    def __init__(self, max_distance: float = 90.0, max_missing: int = 15) -> None:
        self.max_distance = max_distance
        self.max_missing = max_missing
        self._next_id = 1
        self._centers: OrderedDict[int, tuple[int, int]] = OrderedDict()
        self._missing: dict[int, int] = {}

    def reset(self) -> None:
        self._next_id = 1
        self._centers.clear()
        self._missing.clear()

    def update(self, detections: list[Detection]) -> list[Detection]:
        centers = [d.center for d in detections]

        if not centers:
            for track_id in list(self._centers):
                self._missing[track_id] = self._missing.get(track_id, 0) + 1
                if self._missing[track_id] > self.max_missing:
                    self._centers.pop(track_id, None)
                    self._missing.pop(track_id, None)
            return detections

        unmatched_ids = set(self._centers.keys())
        unmatched_indices = set(range(len(centers)))
        candidates: list[tuple[float, int, int]] = []

        for track_id, old_center in self._centers.items():
            for idx, center in enumerate(centers):
                distance = math.dist(old_center, center)
                if distance <= self.max_distance:
                    candidates.append((distance, track_id, idx))

        for _, track_id, idx in sorted(candidates):
            if track_id not in unmatched_ids or idx not in unmatched_indices:
                continue
            detections[idx].track_id = track_id
            self._centers[track_id] = centers[idx]
            self._missing[track_id] = 0
            unmatched_ids.remove(track_id)
            unmatched_indices.remove(idx)

        for track_id in unmatched_ids:
            self._missing[track_id] = self._missing.get(track_id, 0) + 1
            if self._missing[track_id] > self.max_missing:
                self._centers.pop(track_id, None)
                self._missing.pop(track_id, None)

        for idx in unmatched_indices:
            track_id = self._next_id
            self._next_id += 1
            detections[idx].track_id = track_id
            self._centers[track_id] = centers[idx]
            self._missing[track_id] = 0

        return detections


class MotionFallbackDetector:
    """
    Generic motion detector so the UI remains testable before a YOLO model is available.
    It does not identify semantic classes; every result is labelled 'motion'.
    """

    def __init__(self) -> None:
        self.subtractor = cv2.createBackgroundSubtractorMOG2(
            history=350, varThreshold=32, detectShadows=True
        )
        self.tracker = CentroidTracker()

    @property
    def backend_name(self) -> str:
        return "OpenCV Motion Fallback"

    def reset(self) -> None:
        self.subtractor = cv2.createBackgroundSubtractorMOG2(
            history=350, varThreshold=32, detectShadows=True
        )
        self.tracker.reset()

    def track(self, frame: np.ndarray, confidence: float = 0.25) -> list[Detection]:
        mask = self.subtractor.apply(frame)
        mask = cv2.threshold(mask, 220, 255, cv2.THRESH_BINARY)[1]
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        mask = cv2.dilate(mask, kernel, iterations=2)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        frame_area = frame.shape[0] * frame.shape[1]
        min_area = max(700, int(frame_area * 0.0012))

        detections: list[Detection] = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < min_area:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            if w < 18 or h < 18:
                continue
            score = min(0.99, max(0.30, area / max(min_area * 8, 1)))
            detections.append(Detection(x, y, x + w, y + h, "motion", score))

        detections.sort(key=lambda d: d.area, reverse=True)
        return self.tracker.update(detections[:40])


class YOLODetector:
    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        device: str = "auto",
        tracker: str = "bytetrack.yaml",
    ) -> None:
        from ultralytics import YOLO

        self.model_path = model_path
        self.device = None if device == "auto" else device
        self.tracker = tracker
        self.model = YOLO(model_path)
        self.names = self.model.names

    @property
    def backend_name(self) -> str:
        return f"Ultralytics YOLO ({self.model_path})"

    def reset(self) -> None:
        # Creating a fresh predictor prevents tracker state from leaking across sources.
        if hasattr(self.model, "predictor"):
            self.model.predictor = None

    def track(self, frame: np.ndarray, confidence: float = 0.25) -> list[Detection]:
        kwargs = dict(
            source=frame,
            persist=True,
            conf=float(confidence),
            iou=0.55,
            verbose=False,
            tracker=self.tracker,
        )
        if self.device is not None:
            kwargs["device"] = self.device

        results = self.model.track(**kwargs)
        detections: list[Detection] = []
        if not results:
            return detections

        result = results[0]
        boxes = getattr(result, "boxes", None)
        if boxes is None or boxes.xyxy is None:
            return detections

        xyxy = boxes.xyxy.detach().cpu().numpy()
        confs = boxes.conf.detach().cpu().numpy() if boxes.conf is not None else np.ones(len(xyxy))
        classes = boxes.cls.detach().cpu().numpy().astype(int) if boxes.cls is not None else np.zeros(len(xyxy), dtype=int)
        ids = (
            boxes.id.detach().cpu().numpy().astype(int)
            if boxes.id is not None
            else np.full(len(xyxy), -1, dtype=int)
        )

        for coords, score, class_id, track_id in zip(xyxy, confs, classes, ids):
            x1, y1, x2, y2 = (int(round(v)) for v in coords)
            label = str(self.names.get(int(class_id), class_id)) if isinstance(self.names, dict) else str(self.names[int(class_id)])
            detections.append(
                Detection(
                    x1=x1,
                    y1=y1,
                    x2=x2,
                    y2=y2,
                    label=label,
                    confidence=float(score),
                    track_id=None if int(track_id) < 0 else int(track_id),
                )
            )
        return detections


class HybridDetector:
    """Prefer YOLO, but fall back to OpenCV motion detection when loading fails."""

    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        device: str = "auto",
        tracker: str = "bytetrack.yaml",
    ) -> None:
        self.error: Optional[str] = None
        try:
            self.backend = YOLODetector(model_path=model_path, device=device, tracker=tracker)
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.backend = MotionFallbackDetector()

    @property
    def backend_name(self) -> str:
        return self.backend.backend_name

    def reset(self) -> None:
        self.backend.reset()

    def track(self, frame: np.ndarray, confidence: float = 0.25) -> list[Detection]:
        try:
            return self.backend.track(frame, confidence)
        except Exception as exc:
            if isinstance(self.backend, MotionFallbackDetector):
                raise
            self.error = f"YOLO runtime error; switched to fallback: {type(exc).__name__}: {exc}"
            self.backend = MotionFallbackDetector()
            return self.backend.track(frame, confidence)
