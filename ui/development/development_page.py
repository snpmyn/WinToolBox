from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QLabel,
    QStackedWidget,
    QFrame
)

from development.apk_install.apk_install_page import ApkInstallPage
from development.base64_tool.base64_tool_page import Base64ToolPage
from development.hash_tool.hash_tool_page import HashToolPage
from development.json_tool.json_tool_page import JsonToolPage
from development.regex_tool.regex_tool_page import RegexToolPage
from development.url_tool.url_tool_page import UrlToolPage
from development.xml_tool.xml_tool_page import XmlToolPage
from ui.development.android_build.android_build_page import AndroidBuildPage


class DevelopmentPage(QWidget):

    def __init__(self):
        super().__init__()

        self.tools = None
        self.stack = None
        self.sidebar = None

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

        self.nav_buttons = []

        self.setup_ui()

    def setup_ui(self):

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(14)

        # 左侧工具导航
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(190)

        self.sidebar.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }
        """)

        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(12, 16, 12, 16)
        sidebar_layout.setSpacing(5)

        self.stack = QStackedWidget()

        # 工具配置：图标、名称、页面
        self.tools = [
            ("📋", "JSON 格式化", JsonToolPage()),
            ("🔐", "Base64 编解码", Base64ToolPage()),
            ("🔑", "MD5 / SHA", HashToolPage()),
            ("🔄", "URL 编码", UrlToolPage()),
            ("📝", "XML 工具", XmlToolPage()),
            ("🧩", "正则表达式", RegexToolPage()),
            ("🤖", "Android 编译", AndroidBuildPage()),
            ("📦", "APK 安装管理", ApkInstallPage()),
        ]

        for index, (icon, name, page) in enumerate(self.tools):
            button = QPushButton(f"{icon}   {name}")
            button.setCheckable(True)
            button.setFixedHeight(42)

            button.clicked.connect(
                lambda checked=False, i=index: self.switch_tool(i)
            )

            sidebar_layout.addWidget(button)
            self.nav_buttons.append(button)

            self.stack.addWidget(page)

        sidebar_layout.addStretch()

        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(self.stack, 1)

        self.switch_tool(0)

    def switch_tool(self, index):

        self.stack.setCurrentIndex(index)

        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)

    @staticmethod
    def create_placeholder(name):

        page = QWidget()

        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon = QLabel("🛠️")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet("font-size: 42px;")

        title = QLabel(name)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("""
            font-size: 20px;
            font-weight: bold;
            color: #334155;
        """)

        desc = QLabel("该工具正在规划中，后续版本开放")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setStyleSheet("""
            font-size: 13px;
            color: #94a3b8;
            margin-top: 8px;
        """)

        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addWidget(desc)

        return page
