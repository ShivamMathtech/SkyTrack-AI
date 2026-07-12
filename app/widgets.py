from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QLabel

from .geometry import map_widget_rect_to_frame


class VideoCanvas(QLabel):
    roi_selected = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(720, 430)
        self.setMouseTracking(True)
        self.setText("Open a video file or start a camera")
        self.setObjectName("videoCanvas")
        self._drag_start: QPoint | None = None
        self._drag_end: QPoint | None = None
        self._frame_size = (0, 0)

    def set_frame_size(self, width: int, height: int) -> None:
        self._frame_size = (width, height)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._frame_size != (0, 0):
            self._drag_start = event.position().toPoint()
            self._drag_end = self._drag_start
            self.update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_start is not None:
            self._drag_end = event.position().toPoint()
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._drag_start is not None and self._drag_end is not None:
            self._drag_end = event.position().toPoint()
            drag = QRect(self._drag_start, self._drag_end).normalized()
            mapped = map_widget_rect_to_frame(
                (drag.left(), drag.top(), drag.right(), drag.bottom()),
                (self.width(), self.height()),
                self._frame_size,
            )
            if mapped is not None:
                self.roi_selected.emit(mapped)
        self._drag_start = None
        self._drag_end = None
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._drag_start is None or self._drag_end is None:
            return
        painter = QPainter(self)
        pen = QPen(Qt.GlobalColor.yellow, 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawRect(QRect(self._drag_start, self._drag_end).normalized())
