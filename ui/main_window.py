from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QStackedWidget,
    QLabel,
    QButtonGroup
)

# 开发工具页面
from ui.development.development_page import DevelopmentPage
from ui.home_page import HomePage
from ui.network.network_page import NetworkPage
from ui.placeholder_page import PlaceholderPage
from ui.system.resource_monitor_page import ResourceMonitorPage


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.stack = None
        self.version_label = None
        self.button_group = None
        self.menu_title = None
        self.toggle_button = None
        self.logo = None
        self.top_layout = None
        self.sidebar_layout = None
        self.sidebar = None

        self.setWindowTitle("WinToolBox")
        self.resize(1100, 720)

        # 导航栏是否收起
        self.sidebar_collapsed = False

        # 保存导航按钮
        self.nav_buttons = []

        # 保存导航按钮内部控件
        self.nav_button_widgets = []

        # 菜单数据：图标、名称
        self.menus = [
            ("🏠", "首页"),
            ("🌐", "网络工具"),
            ("🖥️", "系统工具"),
            ("💻", "开发工具"),
            ("📁", "文件工具"),
            ("🧰", "日常工具")
        ]

        self.setup_ui()

    # 初始化界面
    def setup_ui(self):

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.create_sidebar(main_layout)
        self.create_content(main_layout)

    # 创建左侧导航栏
    def create_sidebar(self, main_layout):

        self.sidebar = QWidget()
        self.sidebar.setFixedWidth(210)

        self.sidebar.setStyleSheet("""
            QWidget {
                background-color: #202b3c;
            }
        """)

        self.sidebar_layout = QVBoxLayout(self.sidebar)
        self.sidebar_layout.setContentsMargins(15, 20, 15, 20)
        self.sidebar_layout.setSpacing(8)

        # 顶部区域
        self.top_layout = QHBoxLayout()
        self.top_layout.setContentsMargins(0, 0, 0, 0)
        self.top_layout.setSpacing(0)

        self.logo = QLabel("WinToolBox")
        self.logo.setStyleSheet("""
            color: white;
            font-size: 21px;
            font-weight: bold;
            background: transparent;
        """)

        self.toggle_button = QPushButton("☰")
        self.toggle_button.setFixedSize(35, 35)
        self.toggle_button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.toggle_button.setStyleSheet("""
            QPushButton {
                color: white;
                background-color: transparent;
                border: none;
                font-size: 22px;
            }

            QPushButton:hover {
                background-color: #34445c;
                border-radius: 5px;
            }
        """)

        self.toggle_button.clicked.connect(self.toggle_sidebar)

        self.top_layout.addWidget(self.logo)
        self.top_layout.addStretch()
        self.top_layout.addWidget(self.toggle_button)

        self.sidebar_layout.addLayout(self.top_layout)
        self.sidebar_layout.addSpacing(30)

        # 菜单标题
        self.menu_title = QLabel("功能菜单")
        self.menu_title.setStyleSheet("""
            color: #8492a6;
            font-size: 12px;
            padding-left: 10px;
            background: transparent;
        """)

        self.sidebar_layout.addWidget(self.menu_title)
        self.sidebar_layout.addSpacing(10)

        # 导航按钮组
        self.button_group = QButtonGroup(self)
        self.button_group.setExclusive(True)

        for index, (icon, name) in enumerate(self.menus):
            button = QPushButton()
            button.setCheckable(True)
            button.setFixedHeight(44)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            # 按钮内部布局
            button_layout = QHBoxLayout(button)
            button_layout.setContentsMargins(12, 0, 10, 0)
            button_layout.setSpacing(12)

            # 图标
            icon_label = QLabel(icon)
            icon_label.setFixedWidth(24)
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

            icon_label.setStyleSheet("""
                color: white;
                font-size: 17px;
                background: transparent;
                border: none;
            """)

            # 菜单文字
            text_label = QLabel(name)

            text_label.setStyleSheet("""
                color: #c5cfdd;
                font-size: 14px;
                background: transparent;
                border: none;
            """)

            button_layout.addWidget(icon_label)
            button_layout.addWidget(text_label)
            button_layout.addStretch()

            # 保存按钮及其内部控件
            self.nav_button_widgets.append({
                "button": button,
                "icon": icon_label,
                "text": text_label
            })

            button.setStyleSheet("""
                QPushButton {
                    color: #c5cfdd;
                    background-color: transparent;
                    border: none;
                    border-radius: 6px;
                    text-align: left;
                }

                QPushButton:hover {
                    background-color: #34445c;
                }

                QPushButton:checked {
                    background-color: #3b82f6;
                }
            """)

            self.button_group.addButton(button, index)
            self.nav_buttons.append(button)

            self.sidebar_layout.addWidget(button)

            button.clicked.connect(
                lambda checked=False, i=index: self.switch_page(i)
            )

        self.sidebar_layout.addStretch()

        # 底部版本信息
        self.version_label = QLabel("Version 1.0.0")

        self.version_label.setStyleSheet("""
            color: #8492a6;
            font-size: 11px;
            padding-left: 8px;
            background: transparent;
        """)

        self.sidebar_layout.addWidget(self.version_label)

        main_layout.addWidget(self.sidebar)

    # 创建右侧内容区域
    def create_content(self, main_layout):

        self.stack = QStackedWidget()

        # 首页
        self.stack.addWidget(HomePage())

        # 网络工具
        self.stack.addWidget(NetworkPage())

        # 系统工具
        self.stack.addWidget(ResourceMonitorPage())

        # 开发工具
        self.stack.addWidget(DevelopmentPage())

        # 文件工具
        self.stack.addWidget(
            PlaceholderPage(
                "文件工具",
                "图片压缩、文件处理等实用工具"
            )
        )

        # 日常工具
        self.stack.addWidget(
            PlaceholderPage(
                "日常工具",
                "二维码、时间戳、单位转换等日常工具"
            )
        )

        main_layout.addWidget(self.stack)

        # 默认显示首页
        self.switch_page(0)

    # 切换页面
    def switch_page(self, index):

        self.stack.setCurrentIndex(index)

        self.nav_buttons[index].setChecked(True)

    # 清空顶部布局中的项
    def _clear_top_layout(self):
        while self.top_layout.count():
            item = self.top_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

    # 收起或展开导航栏
    def toggle_sidebar(self):

        self.sidebar_collapsed = not self.sidebar_collapsed

        if self.sidebar_collapsed:

            # 收起导航栏
            self.sidebar.setFixedWidth(70)

            self.sidebar_layout.setContentsMargins(
                8, 20, 8, 20
            )

            self.logo.hide()
            self.menu_title.hide()
            self.version_label.hide()

            self._clear_top_layout()
            self.top_layout.addStretch()
            self.top_layout.addWidget(self.toggle_button)
            self.top_layout.addStretch()

            for item in self.nav_button_widgets:
                button = item["button"]
                icon_label = item["icon"]
                text_label = item["text"]

                # 隐藏文字
                text_label.hide()

                # 调整按钮布局
                button.layout().setContentsMargins(
                    0, 0, 0, 0
                )

                button.layout().setSpacing(0)

                # 图标居中
                icon_label.setFixedWidth(54)

                button.setToolTip(text_label.text())

        else:

            # 展开导航栏
            self.sidebar.setFixedWidth(210)

            self.sidebar_layout.setContentsMargins(
                15, 20, 15, 20
            )

            self._clear_top_layout()
            self.logo.show()
            self.top_layout.addWidget(self.logo)
            self.top_layout.addStretch()
            self.top_layout.addWidget(self.toggle_button)

            self.menu_title.show()
            self.version_label.show()

            for item in self.nav_button_widgets:
                button = item["button"]
                icon_label = item["icon"]
                text_label = item["text"]

                # 显示文字
                text_label.show()

                # 恢复按钮布局
                button.layout().setContentsMargins(
                    12, 0, 10, 0
                )

                button.layout().setSpacing(12)

                # 恢复图标宽度
                icon_label.setFixedWidth(24)

                button.setToolTip("")
