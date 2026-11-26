from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPen, QPainterPath
from PySide6.QtWidgets import QWidget


class CenteredArrow(QWidget):
    """严格居中绘制的左右箭头组件"""

    def __init__(self, direction="left", parent=None):

        super().__init__(parent)

        self.direction = direction

        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.setStyleSheet("""
            background: transparent;
            border: none;
        """)

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        pen = QPen(
            Qt.GlobalColor.darkGray,
            2.5,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin
        )

        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        # 以组件几何中心作为箭头中心

        center_x = self.width() / 2
        center_y = self.height() / 2

        offset = 3.5

        path = QPainterPath()

        if self.direction == "left":

            path.moveTo(
                center_x + offset,
                center_y - offset
            )

            path.lineTo(
                center_x - offset,
                center_y
            )

            path.lineTo(
                center_x + offset,
                center_y + offset
            )

        else:

            path.moveTo(
                center_x - offset,
                center_y - offset
            )

            path.lineTo(
                center_x + offset,
                center_y
            )

            path.lineTo(
                center_x - offset,
                center_y + offset
            )

        painter.drawPath(path)

        painter.end()
