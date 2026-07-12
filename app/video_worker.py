from __future__ import annotations

import time
import threading
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Optional, Union

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from .detector import HybridDetector
from .geometry import detection_is_in_roi, normalize_rect
from .models import Detection


class VideoWorker(QThread):
    frame_ready = Signal(object, object)       # QImage, analytics dict
    status_changed = Signal(str)
    error_occurred = Signal(str)
    source_finished = Signal()

    def __init__(
        self,
        source: Union[int, str],
        model_path: str,
        confidence: float,
        device: str = "auto",
        tracker: str = "bytetrack.yaml",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.source = source
        self.model_path = model_path
        self.confidence = confidence
        self.device = device
        self.tracker = tracker

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._state_lock = threading.Lock()
        self._roi: Optional[tuple[int, int, int, int]] = None
        self._record_path: Optional[str] = None
        self._record_requested = False
        self._writer: Optional[cv2.VideoWriter] = None

        self.detector: Optional[HybridDetector] = None
        self.frame_size = (0, 0)
        self.last_bgr: Optional[np.ndarray] = None

    def stop(self) -> None:
        self._stop_event.set()
        self._pause_event.clear()

    def toggle_pause(self) -> bool:
        if self._pause_event.is_set():
            self._pause_event.clear()
            return False
        self._pause_event.set()
        return True

    def set_roi(self, roi: Optional[tuple[int, int, int, int]]) -> None:
        with self._state_lock:
            self._roi = roi

    def set_confidence(self, value: float) -> None:
        with self._state_lock:
            self.confidence = float(value)

    def start_recording(self, output_path: str) -> None:
        with self._state_lock:
            self._record_path = output_path
            self._record_requested = True

    def stop_recording(self) -> None:
        with self._state_lock:
            self._record_requested = False
        self._release_writer()

    def _release_writer(self) -> None:
        if self._writer is not None:
            self._writer.release()
            self._writer = None

    def _open_capture(self) -> cv2.VideoCapture:
        if isinstance(self.source, int):
            cap = cv2.VideoCapture(self.source, cv2.CAP_DSHOW if hasattr(cv2, "CAP_DSHOW") else 0)
            if not cap.isOpened():
                cap.release()
                cap = cv2.VideoCapture(self.source)
        else:
            cap = cv2.VideoCapture(self.source)
        return cap

    def _prepare_writer(self, frame: np.ndarray, source_fps: float) -> None:
        with self._state_lock:
            requested = self._record_requested
            path = self._record_path
        if not requested or not path or self._writer is not None:
            return

        h, w = frame.shape[:2]
        fps = source_fps if 1 <= source_fps <= 120 else 30.0
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._writer = cv2.VideoWriter(path, fourcc, fps, (w, h))
        if not self._writer.isOpened():
            self._release_writer()
            self.error_occurred.emit("Unable to start video writer. Try another output path.")
            with self._state_lock:
                self._record_requested = False

    @staticmethod
    def _color_for_label(label: str) -> tuple[int, int, int]:
        palette = [
            (65, 210, 120),
            (255, 145, 55),
            (80, 165, 255),
            (220, 90, 245),
            (70, 225, 230),
            (245, 90, 95),
        ]
        return palette[abs(hash(label)) % len(palette)]

    def _annotate(
        self,
        frame: np.ndarray,
        detections: list[Detection],
        roi: Optional[tuple[int, int, int, int]],
    ) -> tuple[np.ndarray, list[Detection]]:
        output = frame.copy()
        roi_objects: list[Detection] = []

        for detection in detections:
            box = (detection.x1, detection.y1, detection.x2, detection.y2)
            in_roi = roi is not None and detection_is_in_roi(box, detection.center, roi)
            if in_roi:
                roi_objects.append(detection)

            color = (255, 220, 50) if in_roi else self._color_for_label(detection.label)
            cv2.rectangle(output, (detection.x1, detection.y1), (detection.x2, detection.y2), color, 2)
            track = f" #{detection.track_id}" if detection.track_id is not None else ""
            text = f"{detection.label}{track} {detection.confidence:.2f}"
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 1)
            y = max(th + 8, detection.y1)
            cv2.rectangle(output, (detection.x1, y - th - 8), (detection.x1 + tw + 8, y), color, -1)
            cv2.putText(
                output, text, (detection.x1 + 4, y - 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.52, (8, 15, 24), 1, cv2.LINE_AA
            )

        if roi is not None:
            x1, y1, x2, y2 = roi
            cv2.rectangle(output, (x1, y1), (x2, y2), (255, 235, 40), 3)
            cv2.putText(
                output, f"ROI-01 | {len(roi_objects)} object(s)", (x1, max(24, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 235, 40), 2, cv2.LINE_AA
            )
        return output, roi_objects

    def run(self) -> None:
        cap = self._open_capture()
        if not cap.isOpened():
            self.error_occurred.emit(f"Could not open source: {self.source}")
            self.source_finished.emit()
            return

        source_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self.status_changed.emit("Loading AI model…")

        self.detector = HybridDetector(
            model_path=self.model_path,
            device=self.device,
            tracker=self.tracker,
        )
        self.detector.reset()
        backend = self.detector.backend_name
        if self.detector.error:
            self.status_changed.emit(f"{backend} | YOLO unavailable")
        else:
            self.status_changed.emit(f"{backend} | Running")

        frame_index = 0
        previous_time = time.perf_counter()
        smoothed_fps = 0.0

        try:
            while not self._stop_event.is_set():
                if self._pause_event.is_set():
                    self.msleep(40)
                    continue

                ok, frame = cap.read()
                if not ok:
                    if isinstance(self.source, int):
                        self.msleep(30)
                        continue
                    break

                frame_index += 1
                h, w = frame.shape[:2]
                self.frame_size = (w, h)

                with self._state_lock:
                    confidence = self.confidence
                    roi = normalize_rect(self._roi, w, h) if self._roi else None
                    recording = self._record_requested

                detections = self.detector.track(frame, confidence)
                annotated, roi_objects = self._annotate(frame, detections, roi)
                self.last_bgr = annotated.copy()

                now = time.perf_counter()
                instant_fps = 1.0 / max(now - previous_time, 1e-6)
                previous_time = now
                smoothed_fps = instant_fps if smoothed_fps == 0 else 0.88 * smoothed_fps + 0.12 * instant_fps

                self._prepare_writer(annotated, source_fps)
                if recording and self._writer is not None:
                    self._writer.write(annotated)

                rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
                qimage = QImage(
                    rgb.data, w, h, rgb.strides[0], QImage.Format.Format_RGB888
                ).copy()

                counts = Counter(d.label for d in detections)
                roi_counts = Counter(d.label for d in roi_objects)
                analytics = {
                    "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                    "frame_index": frame_index,
                    "total_frames": total_frames,
                    "source_fps": source_fps,
                    "fps": smoothed_fps,
                    "frame_size": (w, h),
                    "backend": self.detector.backend_name,
                    "backend_error": self.detector.error,
                    "object_count": len(detections),
                    "counts": dict(counts),
                    "roi": roi,
                    "roi_count": len(roi_objects),
                    "roi_counts": dict(roi_counts),
                    "objects": [d.to_dict() for d in detections],
                    "roi_objects": [d.to_dict() for d in roi_objects],
                    "recording": recording and self._writer is not None,
                    "progress": (frame_index / total_frames) if total_frames > 0 else 0.0,
                }
                self.frame_ready.emit(qimage, analytics)

                if isinstance(self.source, str) and source_fps > 0:
                    delay_ms = max(1, int(1000 / source_fps) - 1)
                    self.msleep(min(delay_ms, 40))
        except Exception as exc:
            self.error_occurred.emit(f"{type(exc).__name__}: {exc}")
        finally:
            cap.release()
            self._release_writer()
            self.source_finished.emit()
