from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QFrame
)


class PlaceholderPage(QWidget):

    def __init__(self, title, description):
        super().__init__()

        self.setup_ui(title, description)

    def setup_ui(self, title, description):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(15)

        title_label = QLabel(title)
        title_label.setStyleSheet("""
            font-size: 26px;
            font-weight: bold;
            color: #202938;
        """)

        description_label = QLabel(description)
        description_label.setStyleSheet("""
            font-size: 14px;
            color: #8992a2;
        """)

        card = QFrame()
        card.setMinimumHeight(180)
        card.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #e5e8ef;
                border-radius: 10px;
            }
        """)

        card_layout = QVBoxLayout(card)

        tip = QLabel("功能开发中，敬请期待")
        tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tip.setStyleSheet("""
            font-size: 16px;
            color: #8992a2;
            border: none;
        """)

        card_layout.addWidget(tip)

        layout.addWidget(title_label)
        layout.addWidget(description_label)
        layout.addSpacing(15)
        layout.addWidget(card)
        layout.addStretch()
