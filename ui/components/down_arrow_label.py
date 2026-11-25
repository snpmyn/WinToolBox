from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QLabel


class DownArrowLabel(QLabel):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedSize(24, 28)

        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        pen = QPen(QColor("#64748b"))

        pen.setWidthF(1.6)

        pen.setCapStyle(
            Qt.PenCapStyle.RoundCap
        )

        pen.setJoinStyle(
            Qt.PenJoinStyle.RoundJoin
        )

        painter.setPen(pen)

        center_x = self.width() / 2
        center_y = self.height() / 2

        painter.drawPolyline([
            QPointF(center_x - 4, center_y - 1),
            QPointF(center_x, center_y + 3),
            QPointF(center_x + 4, center_y - 1)
        ])

        painter.end()
