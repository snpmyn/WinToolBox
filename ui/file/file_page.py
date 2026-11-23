from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QStackedWidget,
    QLabel,
    QFrame
)

from ui.file.image_compress_page import ImageCompressPage


class FilePage(QWidget):

    def __init__(self):
        super().__init__()

        self.tools = None
        self.stack = None
        self.nav_buttons = []

        self.setup_ui()

    # 初始化界面
    def setup_ui(self):

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        # 左侧工具导航
        nav_card = QFrame()
        nav_card.setObjectName("card")
        nav_card.setFixedWidth(170)

        nav_card.setStyleSheet("""
            QFrame#card {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }
        """)

        nav_layout = QVBoxLayout(nav_card)
        nav_layout.setContentsMargins(12, 15, 12, 15)
        nav_layout.setSpacing(8)

        nav_title = QLabel("文件工具")
        nav_title.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
            color: #263445;
            padding: 5px;
        """)

        nav_layout.addWidget(nav_title)

        # 工具页面
        self.tools = [
            ("🖼️", "图片压缩", ImageCompressPage()),
        ]

        self.stack = QStackedWidget()

        for index, (icon, name, page) in enumerate(self.tools):
            button = QPushButton(f"{icon}  {name}")
            button.setFixedHeight(40)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            button.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: #475569;
                    border: none;
                    border-radius: 6px;
                    text-align: left;
                    padding-left: 10px;
                    font-size: 13px;
                }

                QPushButton:hover {
                    background-color: #eff6ff;
                    color: #2563eb;
                }

                QPushButton:checked {
                    background-color: #eff6ff;
                    color: #2563eb;
                    font-weight: bold;
                }
            """)

            button.clicked.connect(
                lambda checked=False, i=index: self.switch_tool(i)
            )

            self.nav_buttons.append(button)
            nav_layout.addWidget(button)

            self.stack.addWidget(page)

        nav_layout.addStretch()

        main_layout.addWidget(nav_card)
        main_layout.addWidget(self.stack, 1)

        self.switch_tool(0)

    # 切换工具
    def switch_tool(self, index):

        self.stack.setCurrentIndex(index)

        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)
