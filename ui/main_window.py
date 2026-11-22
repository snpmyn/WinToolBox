from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout,
    QVBoxLayout, QPushButton, QStackedWidget,
    QLabel
)

from ui.home_page import HomePage


def create_nav_button(text):
    button = QPushButton(text)
    button.setFixedHeight(42)

    button.setStyleSheet("""
        QPushButton {
            color: white;
            background-color: transparent;
            border: none;
            border-radius: 6px;
            text-align: left;
            padding-left: 15px;
            font-size: 14px;
        }

        QPushButton:hover {
            background-color: #34445c;
        }
    """)

    return button


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.home_page = None
        self.stack = None
        self.setWindowTitle("WinToolBox")
        self.resize(1100, 720)

        self.setup_ui()

    def setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 左侧导航栏
        sidebar = QWidget()
        sidebar.setFixedWidth(210)
        sidebar.setStyleSheet("""
            background-color: #202b3c;
        """)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(15, 25, 15, 20)

        logo = QLabel("WinToolBox")
        logo.setStyleSheet("""
            color: white;
            font-size: 23px;
            font-weight: bold;
        """)

        sidebar_layout.addWidget(logo)
        sidebar_layout.addSpacing(30)

        self.stack = QStackedWidget()

        self.home_page = HomePage()
        self.stack.addWidget(self.home_page)

        home_button = create_nav_button("首页")
        home_button.clicked.connect(
            lambda: self.stack.setCurrentIndex(0)
        )

        sidebar_layout.addWidget(home_button)
        sidebar_layout.addStretch()

        # 右侧内容区域
        content = QWidget()
        content.setStyleSheet("""
            background-color: #f5f7fa;
        """)

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self.stack)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(content)
