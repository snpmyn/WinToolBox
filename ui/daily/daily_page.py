from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QStackedWidget,
    QFrame
)

from ui.daily.holiday.holiday_page import HolidayPage


class DailyPage(QWidget):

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

    # ============================================================
    # 初始化界面
    # ============================================================

    def setup_ui(self):

        main_layout = QHBoxLayout(self)

        main_layout.setContentsMargins(
            16, 16, 16, 16
        )

        main_layout.setSpacing(14)

        # --------------------------------------------------------
        # 左侧工具导航
        # --------------------------------------------------------

        self.sidebar = QFrame()

        self.sidebar.setFixedWidth(190)

        self.sidebar.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }
        """)

        sidebar_layout = QVBoxLayout(
            self.sidebar
        )

        sidebar_layout.setContentsMargins(
            12, 16, 12, 16
        )

        sidebar_layout.setSpacing(5)

        self.stack = QStackedWidget()

        # --------------------------------------------------------
        # 工具配置：图标、名称、页面
        # --------------------------------------------------------

        self.tools = [
            ("📅", "节假日", HolidayPage()),
        ]

        for index, (icon, name, page) in enumerate(self.tools):
            button = QPushButton(
                f"{icon}   {name}"
            )

            button.setCheckable(True)

            button.setFixedHeight(42)

            button.clicked.connect(
                lambda checked=False, i=index: self.switch_tool(i)
            )

            sidebar_layout.addWidget(button)

            self.nav_buttons.append(button)

            self.stack.addWidget(page)

        sidebar_layout.addStretch()

        main_layout.addWidget(
            self.sidebar
        )

        main_layout.addWidget(
            self.stack,
            1
        )

        self.switch_tool(0)

    # ============================================================
    # 切换工具
    # ============================================================

    def switch_tool(self, index):

        self.stack.setCurrentIndex(index)

        for i, button in enumerate(self.nav_buttons):
            button.setChecked(
                i == index
            )
