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

        pen = QPen(QColor("#718096"))
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        painter.setPen(pen)

        center_x = self.width() / 2
        center_y = self.height() / 2 + 1

        painter.drawPolyline([
            QPointF(center_x - 4.5, center_y - 1.5),
            QPointF(center_x, center_y + 2.5),
            QPointF(center_x + 4.5, center_y - 1.5)
        ])

        painter.end()
