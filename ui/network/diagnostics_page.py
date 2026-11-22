from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QFrame
)


class DiagnosticsPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)

        title = QLabel("Ping / TCP 端口检测")
        title.setStyleSheet("""
            font-size: 23px;
            font-weight: bold;
            color: #202938;
        """)

        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background: white;
                border: 1px solid #e5e8ef;
                border-radius: 10px;
            }
        """)

        card_layout = QVBoxLayout(card)

        tip = QLabel("下一阶段迁移原脚本中的 Ping 和 TCP 端口检测功能")
        tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tip.setStyleSheet("""
            color: #8992a2;
            font-size: 14px;
            border: none;
        """)

        card_layout.addWidget(tip)

        layout.addWidget(title)
        layout.addSpacing(15)
        layout.addWidget(card)
        layout.addStretch()
