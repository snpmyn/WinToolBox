from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor, QLinearGradient
from PySide6.QtWidgets import QWidget


class StatusDot(QWidget):
    """绿色立体状态圆点"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedSize(12, 12)

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        # 底部阴影
        painter.setPen(
            Qt.PenStyle.NoPen
        )

        painter.setBrush(
            QColor(0, 0, 0, 35)
        )

        painter.drawEllipse(
            QRectF(1.5, 2.0, 9, 9)
        )

        # 主体渐变
        gradient = QLinearGradient(2, 1, 9, 10)

        gradient.setColorAt(
            0.0,
            QColor("#86efac")
        )

        gradient.setColorAt(
            0.45,
            QColor("#22c55e")
        )

        gradient.setColorAt(
            1.0,
            QColor("#15803d")
        )

        painter.setBrush(gradient)

        painter.drawEllipse(
            QRectF(1, 1, 9, 9)
        )

        # 左上角高光
        painter.setBrush(
            QColor(255, 255, 255, 110)
        )

        painter.drawEllipse(
            QRectF(3, 2, 3, 2)
        )

        painter.end()
