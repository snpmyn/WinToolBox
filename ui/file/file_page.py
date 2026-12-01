from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QStackedWidget,
    QFrame
)

from file.file_transfer.file_transfer_page import FileTransferPage
from file.image_compress.image_compress_page import ImageCompressPage
from file.image_info.image_info_page import ImageInfoPage


class FilePage(QWidget):

    def __init__(self):
        super().__init__()

        self.tools = None
        self.stack = None
        self.nav_buttons = []

        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                color: #263445;
                font-family: "Microsoft YaHei";
            }

            QPushButton {
                border: none;
                border-radius: 6px;
                padding: 10px;
                text-align: left;
                font-size: 14px;
                color: #475569;
                background: transparent;
            }

            QPushButton:hover {
                background-color: #edf2f8;
            }

            QPushButton:checked {
                color: #2563eb;
                background-color: #e8f0fe;
                font-weight: bold;
            }

            QStackedWidget {
                background-color: transparent;
                border: none;
            }
        """)

        self.setup_ui()

    # 初始化界面
    def setup_ui(self):

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(14)

        # 左侧工具导航
        nav_card = QFrame()
        nav_card.setFixedWidth(190)
        nav_card.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }
        """)

        nav_layout = QVBoxLayout(nav_card)
        nav_layout.setContentsMargins(12, 16, 12, 16)
        nav_layout.setSpacing(5)

        # 工具页面
        self.tools = [
            ("🖼️", "图片压缩", ImageCompressPage()),
            ("🔍", "图片信息", ImageInfoPage()),
            ("📁", "文件传输", FileTransferPage()),
        ]

        self.stack = QStackedWidget()

        for index, (icon, name, page) in enumerate(self.tools):
            button = QPushButton(f"{icon}   {name}")
            button.setFixedHeight(42)
            button.setCheckable(True)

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
