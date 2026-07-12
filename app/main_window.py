from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Union

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent, QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .styles import APP_STYLESHEET
from .video_worker import VideoWorker
from .widgets import VideoCanvas


class MetricCard(QFrame):
    def __init__(self, caption: str, value: str = "0", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 10)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("metricValue")
        self.caption_label = QLabel(caption)
        self.caption_label.setObjectName("metricCaption")
        layout.addWidget(self.value_label)
        layout.addWidget(self.caption_label)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SkyTrack AI — Video Analytics")
        self.resize(1580, 940)
        self.setMinimumSize(1200, 760)
        self.setStyleSheet(APP_STYLESHEET)

        self.worker: Optional[VideoWorker] = None
        self.current_source: Optional[Union[int, str]] = None
        self.latest_image: Optional[QImage] = None
        self.latest_analytics: dict = {}
        self.roi: Optional[tuple[int, int, int, int]] = None
        self.log_rows: list[dict] = []
        self._last_log_second = ""
        self._recording = False

        self._build_ui()
        self.statusBar().showMessage("Ready — choose a video or camera")

    def _section_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("sectionTitle")
        return label

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_topbar())
        body = QHBoxLayout()
        body.setContentsMargins(10, 10, 10, 10)
        body.setSpacing(10)
        body.addWidget(self._build_sidebar())
        body.addLayout(self._build_center(), 1)
        body.addWidget(self._build_right_panel())
        body_container = QWidget()
        body_container.setLayout(body)
        root.addWidget(body_container, 1)

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("topbar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 11, 20, 11)

        title_box = QVBoxLayout()
        title = QLabel("SKYTRACK AI")
        title.setObjectName("title")
        subtitle = QLabel("Video, camera, multi-object tracking and ROI inspection")
        subtitle.setObjectName("subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)
        layout.addStretch()

        self.backend_label = QLabel("● Model: not loaded")
        self.fps_label = QLabel("FPS: 0.0")
        self.source_label = QLabel("Source: none")
        layout.addWidget(self.source_label)
        layout.addSpacing(18)
        layout.addWidget(self.backend_label)
        layout.addSpacing(18)
        layout.addWidget(self.fps_label)
        return bar

    def _build_sidebar(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("sidebar")
        panel.setFixedWidth(195)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 16, 12, 16)

        for text in ("▦  Dashboard", "▣  Live Feed", "◎  Multi-Object Tracking", "⌗  ROI Inspector", "▥  Analytics", "⚙  Settings"):
            button = QPushButton(text)
            button.setObjectName("nav")
            layout.addWidget(button)

        layout.addStretch()
        layout.addWidget(self._section_label("INPUT & MODEL"))

        self.camera_index = QSpinBox()
        self.camera_index.setRange(0, 9)
        self.camera_index.setValue(0)
        self.camera_index.setPrefix("Camera ")
        layout.addWidget(self.camera_index)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems(["yolo11n.pt", "yolo11s.pt", "best.pt"])
        layout.addWidget(self.model_combo)

        self.confidence = QDoubleSpinBox()
        self.confidence.setRange(0.05, 0.95)
        self.confidence.setSingleStep(0.05)
        self.confidence.setValue(0.30)
        self.confidence.setPrefix("Confidence ")
        self.confidence.valueChanged.connect(self._confidence_changed)
        layout.addWidget(self.confidence)

        self.device_combo = QComboBox()
        self.device_combo.addItems(["auto", "cpu", "0"])
        self.device_combo.setToolTip("auto, cpu, or CUDA device number such as 0")
        layout.addWidget(self.device_combo)

        return panel

    def _build_center(self) -> QVBoxLayout:
        center = QVBoxLayout()
        center.setSpacing(10)

        video_panel = QFrame()
        video_panel.setObjectName("panel")
        video_layout = QVBoxLayout(video_panel)
        header = QHBoxLayout()
        header.addWidget(self._section_label("DRONE / CAMERA VIDEO FEED"))
        header.addStretch()
        hint = QLabel("Drag on the video to select an ROI")
        hint.setObjectName("subtitle")
        header.addWidget(hint)
        video_layout.addLayout(header)

        self.canvas = VideoCanvas()
        self.canvas.roi_selected.connect(self._roi_selected)
        video_layout.addWidget(self.canvas, 1)
        center.addWidget(video_panel, 1)

        metrics = QHBoxLayout()
        self.total_card = MetricCard("Objects in frame")
        self.roi_card = MetricCard("Objects inside ROI")
        self.track_card = MetricCard("Tracked IDs")
        self.class_card = MetricCard("Detected classes")
        self.conf_card = MetricCard("Confidence threshold", f"{self.confidence.value():.2f}")
        for card in (self.total_card, self.roi_card, self.track_card, self.class_card, self.conf_card):
            metrics.addWidget(card)
        center.addLayout(metrics)

        controls = QFrame()
        controls.setObjectName("panel")
        control_layout = QHBoxLayout(controls)
        self.open_video_btn = QPushButton("Open Video")
        self.open_video_btn.setObjectName("primary")
        self.open_video_btn.clicked.connect(self.open_video)
        self.camera_btn = QPushButton("Start Camera")
        self.camera_btn.setObjectName("primary")
        self.camera_btn.clicked.connect(self.start_camera)
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.clicked.connect(self.toggle_pause)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.clicked.connect(self.stop_source)
        self.snapshot_btn = QPushButton("Snapshot")
        self.snapshot_btn.clicked.connect(self.save_snapshot)
        self.record_btn = QPushButton("Start Recording")
        self.record_btn.setObjectName("danger")
        self.record_btn.clicked.connect(self.toggle_recording)
        self.export_btn = QPushButton("Export Results")
        self.export_btn.clicked.connect(self.export_results)

        for button in (
            self.open_video_btn, self.camera_btn, self.pause_btn, self.stop_btn,
            self.snapshot_btn, self.record_btn, self.export_btn
        ):
            control_layout.addWidget(button)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        control_layout.addWidget(self.progress, 1)
        center.addWidget(controls)

        return center

    def _build_right_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        panel.setFixedWidth(390)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 14, 12, 14)

        layout.addWidget(self._section_label("ROI INSPECTOR"))
        self.roi_status = QLabel("No ROI selected\n\nDrag over the video to inspect a region.")
        self.roi_status.setWordWrap(True)
        self.roi_status.setMinimumHeight(92)
        self.roi_status.setObjectName("subtitle")
        layout.addWidget(self.roi_status)

        roi_buttons = QHBoxLayout()
        clear_roi = QPushButton("Clear ROI")
        clear_roi.clicked.connect(self.clear_roi)
        save_roi = QPushButton("Save ROI Crop")
        save_roi.clicked.connect(self.save_roi_crop)
        roi_buttons.addWidget(clear_roi)
        roi_buttons.addWidget(save_roi)
        layout.addLayout(roi_buttons)

        layout.addSpacing(10)
        layout.addWidget(self._section_label("TRACKED OBJECTS"))
        self.object_table = QTableWidget(0, 4)
        self.object_table.setHorizontalHeaderLabels(["ID", "Class", "Conf.", "ROI"])
        self.object_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.object_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.object_table.setAlternatingRowColors(True)
        self.object_table.verticalHeader().setVisible(False)
        header = self.object_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.object_table, 1)

        layout.addWidget(self._section_label("CLASS DISTRIBUTION"))
        self.class_summary = QLabel("No detections")
        self.class_summary.setWordWrap(True)
        self.class_summary.setObjectName("subtitle")
        layout.addWidget(self.class_summary)

        layout.addWidget(self._section_label("SYSTEM STATUS"))
        self.system_status = QLabel("Idle")
        self.system_status.setWordWrap(True)
        self.system_status.setObjectName("subtitle")
        layout.addWidget(self.system_status)

        return panel

    def _model_path(self) -> str:
        value = self.model_combo.currentText().strip()
        return value or "yolo11n.pt"

    def open_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open video",
            "",
            "Video files (*.mp4 *.avi *.mov *.mkv *.m4v *.webm);;All files (*.*)",
        )
        if path:
            self._start_source(path)

    def start_camera(self) -> None:
        self._start_source(int(self.camera_index.value()))

    def _start_source(self, source: Union[int, str]) -> None:
        self.stop_source()
        self.current_source = source
        self.roi = None
        self.log_rows.clear()
        self._last_log_second = ""
        self.progress.setValue(0)

        self.worker = VideoWorker(
            source=source,
            model_path=self._model_path(),
            confidence=self.confidence.value(),
            device=self.device_combo.currentText(),
        )
        self.worker.frame_ready.connect(self._on_frame)
        self.worker.status_changed.connect(self._on_status)
        self.worker.error_occurred.connect(self._on_error)
        self.worker.source_finished.connect(self._on_finished)
        self.worker.start()

        display_source = f"Camera {source}" if isinstance(source, int) else Path(source).name
        self.source_label.setText(f"Source: {display_source}")
        self.statusBar().showMessage(f"Opening {display_source}…")
        self.camera_btn.setText("Restart Camera")

    def stop_source(self) -> None:
        if self.worker is not None:
            self.worker.stop()
            self.worker.wait(2500)
            self.worker.deleteLater()
            self.worker = None
        self._recording = False
        self.record_btn.setText("Start Recording")
        self.pause_btn.setText("Pause")

    def toggle_pause(self) -> None:
        if self.worker is None:
            return
        paused = self.worker.toggle_pause()
        self.pause_btn.setText("Resume" if paused else "Pause")
        self.statusBar().showMessage("Paused" if paused else "Running")

    def _confidence_changed(self, value: float) -> None:
        self.conf_card.value_label.setText(f"{value:.2f}")
        if self.worker is not None:
            self.worker.set_confidence(value)

    def _roi_selected(self, roi: tuple[int, int, int, int]) -> None:
        self.roi = roi
        if self.worker is not None:
            self.worker.set_roi(roi)
        x1, y1, x2, y2 = roi
        self.roi_status.setText(
            f"ROI-01 selected\nCoordinates: ({x1}, {y1}) → ({x2}, {y2})\n"
            "Objects intersecting this region are highlighted in yellow."
        )

    def clear_roi(self) -> None:
        self.roi = None
        if self.worker is not None:
            self.worker.set_roi(None)
        self.roi_status.setText("No ROI selected\n\nDrag over the video to inspect a region.")
        self.roi_card.value_label.setText("0")

    def _on_frame(self, image: QImage, analytics: dict) -> None:
        self.latest_image = image.copy()
        self.latest_analytics = analytics

        self.canvas.set_frame_size(*analytics["frame_size"])
        pixmap = QPixmap.fromImage(image)
        self.canvas.setPixmap(
            pixmap.scaled(
                self.canvas.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

        self.fps_label.setText(f"FPS: {analytics['fps']:.1f}")
        self.backend_label.setText(f"● {analytics['backend']}")
        self.total_card.value_label.setText(str(analytics["object_count"]))
        self.roi_card.value_label.setText(str(analytics["roi_count"]))
        tracked = sum(1 for obj in analytics["objects"] if obj["track_id"] is not None)
        self.track_card.value_label.setText(str(tracked))
        self.class_card.value_label.setText(str(len(analytics["counts"])))
        self.progress.setValue(int(analytics["progress"] * 1000))

        self._update_object_table(analytics)
        self._update_roi_panel(analytics)
        self._append_log_sample(analytics)

        error = analytics.get("backend_error")
        if error:
            self.system_status.setText(
                f"{analytics['backend']}\n\nYOLO message:\n{error}\n\n"
                "The application is still running with the OpenCV motion fallback."
            )
        else:
            self.system_status.setText(
                f"{analytics['backend']}\n"
                f"Resolution: {analytics['frame_size'][0]}×{analytics['frame_size'][1]}\n"
                f"Recording: {'ON' if analytics['recording'] else 'OFF'}"
            )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.latest_image is not None:
            pixmap = QPixmap.fromImage(self.latest_image)
            self.canvas.setPixmap(
                pixmap.scaled(
                    self.canvas.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def _update_object_table(self, analytics: dict) -> None:
        objects = analytics["objects"][:60]
        roi_ids = {
            (obj["track_id"], obj["label"], obj["x1"], obj["y1"])
            for obj in analytics["roi_objects"]
        }
        self.object_table.setRowCount(len(objects))
        for row, obj in enumerate(objects):
            marker = (obj["track_id"], obj["label"], obj["x1"], obj["y1"])
            values = [
                "—" if obj["track_id"] is None else f"#{obj['track_id']}",
                obj["label"],
                f"{obj['confidence']:.2f}",
                "Yes" if marker in roi_ids else "No",
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col in (0, 2, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.object_table.setItem(row, col, item)

        counts = analytics["counts"]
        self.class_summary.setText(
            "   •   ".join(f"{label}: {count}" for label, count in sorted(counts.items()))
            if counts else "No detections"
        )

    def _update_roi_panel(self, analytics: dict) -> None:
        if analytics["roi"] is None:
            return
        counts = analytics["roi_counts"]
        classes = ", ".join(f"{k} × {v}" for k, v in sorted(counts.items())) or "No recognised object"
        primary = "None"
        if analytics["roi_objects"]:
            best = max(analytics["roi_objects"], key=lambda obj: obj["confidence"])
            primary = f"{best['label']} ({best['confidence']:.2f})"
        x1, y1, x2, y2 = analytics["roi"]
        self.roi_status.setText(
            f"ROI-01 active: ({x1}, {y1}) → ({x2}, {y2})\n"
            f"Primary object: {primary}\nInside ROI: {classes}"
        )

    def _append_log_sample(self, analytics: dict) -> None:
        second = analytics["timestamp"][:19]
        if second == self._last_log_second:
            return
        self._last_log_second = second
        for obj in analytics["objects"]:
            self.log_rows.append(
                {
                    "timestamp": analytics["timestamp"],
                    "frame_index": analytics["frame_index"],
                    "track_id": obj["track_id"],
                    "class": obj["label"],
                    "confidence": round(obj["confidence"], 4),
                    "x1": obj["x1"],
                    "y1": obj["y1"],
                    "x2": obj["x2"],
                    "y2": obj["y2"],
                    "inside_roi": obj in analytics["roi_objects"],
                    "backend": analytics["backend"],
                }
            )

    def save_snapshot(self) -> None:
        if self.latest_image is None:
            QMessageBox.information(self, "Snapshot", "Start a video or camera first.")
            return
        default = f"snapshot_{datetime.now():%Y%m%d_%H%M%S}.png"
        path, _ = QFileDialog.getSaveFileName(self, "Save snapshot", default, "PNG image (*.png);;JPEG image (*.jpg)")
        if path and not self.latest_image.save(path):
            QMessageBox.warning(self, "Snapshot", "Could not save the image.")

    def save_roi_crop(self) -> None:
        if self.latest_image is None or self.roi is None:
            QMessageBox.information(self, "ROI crop", "Select an ROI on an active video first.")
            return
        frame_w, frame_h = self.latest_analytics.get("frame_size", (0, 0))
        if frame_w <= 0 or frame_h <= 0:
            return
        x1, y1, x2, y2 = self.roi
        crop = self.latest_image.copy(x1, y1, x2 - x1, y2 - y1)
        default = f"roi_{datetime.now():%Y%m%d_%H%M%S}.png"
        path, _ = QFileDialog.getSaveFileName(self, "Save ROI crop", default, "PNG image (*.png)")
        if path and not crop.save(path):
            QMessageBox.warning(self, "ROI crop", "Could not save the ROI crop.")

    def toggle_recording(self) -> None:
        if self.worker is None:
            QMessageBox.information(self, "Recording", "Start a video or camera first.")
            return
        if not self._recording:
            default = f"annotated_{datetime.now():%Y%m%d_%H%M%S}.mp4"
            path, _ = QFileDialog.getSaveFileName(self, "Record annotated video", default, "MP4 video (*.mp4)")
            if not path:
                return
            self.worker.start_recording(path)
            self._recording = True
            self.record_btn.setText("Stop Recording")
        else:
            self.worker.stop_recording()
            self._recording = False
            self.record_btn.setText("Start Recording")

    def export_results(self) -> None:
        if not self.log_rows:
            QMessageBox.information(self, "Export", "No sampled detection results are available yet.")
            return
        base, _ = QFileDialog.getSaveFileName(
            self, "Export detection results", "skytrack_detections.csv", "CSV file (*.csv);;JSON file (*.json)"
        )
        if not base:
            return
        path = Path(base)
        try:
            if path.suffix.lower() == ".json":
                path.write_text(json.dumps(self.log_rows, indent=2), encoding="utf-8")
            else:
                if path.suffix.lower() != ".csv":
                    path = path.with_suffix(".csv")
                with path.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(self.log_rows[0].keys()))
                    writer.writeheader()
                    writer.writerows(self.log_rows)
            self.statusBar().showMessage(f"Exported results to {path}")
        except OSError as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def _on_status(self, status: str) -> None:
        self.statusBar().showMessage(status)
        self.system_status.setText(status)

    def _on_error(self, message: str) -> None:
        self.statusBar().showMessage(message)
        QMessageBox.warning(self, "Video analytics", message)

    def _on_finished(self) -> None:
        self._recording = False
        self.record_btn.setText("Start Recording")
        self.pause_btn.setText("Pause")
        self.statusBar().showMessage("Source finished or stopped")

    def closeEvent(self, event: QCloseEvent) -> None:
        self.stop_source()
        event.accept()
