from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QStackedWidget,
    QLabel,
    QButtonGroup
)

from ui.daily.daily_page import DailyPage
# 开发工具页面
from ui.development.development_page import DevelopmentPage
# 文件工具页面
from ui.file.file_page import FilePage
from ui.home_page import HomePage
from ui.network.network_page import NetworkPage
from ui.system.resource_monitor.resource_monitor_page import ResourceMonitorPage


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.home_page = None
        self.stack = None
        self.version_label = None
        self.button_group = None
        self.toggle_button = None
        self.logo = None
        self.top_layout = None
        self.sidebar_layout = None
        self.sidebar = None
        self.nav_layout = None
        self.nav_container = None

        # SVG 图标目录
        self.icon_dir = (
                Path(__file__).resolve().parent.parent
                / "assets"
                / "icons"
        )

        self.setWindowTitle("WinToolBox")

        # 是否已经完成首次居中
        self._window_centered = False

        # 导航栏是否收起
        self.sidebar_collapsed = False

        # 保存导航按钮
        self.nav_buttons = []

        # 保存导航按钮内部控件
        self.nav_button_widgets = []

        # 菜单数据：图标文件、名称
        self.menus = [
            ("home.svg", "首页"),
            ("network.svg", "网络"),
            ("system.svg", "系统"),
            ("development.svg", "开发"),
            ("files.svg", "文件"),
            ("daily.svg", "日常")
        ]

        self.setup_ui()

        # 根据屏幕尺寸调整窗口大小
        self.resize_window()

    # 加载 SVG 图标
    def load_svg_icon(self, filename):

        icon_path = self.icon_dir / filename

        renderer = QSvgRenderer(str(icon_path))

        if not renderer.isValid():
            raise FileNotFoundError(
                f"SVG 图标加载失败：{icon_path}"
            )

        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()

        return pixmap

    # 根据屏幕尺寸调整窗口大小
    def resize_window(self):

        screen = QApplication.primaryScreen()

        # 获取整个屏幕尺寸，包含任务栏区域
        screen_geometry = screen.geometry()

        # 窗口宽度占屏幕宽度的 2/3
        window_width = int(screen_geometry.width() * 2 / 3)

        # 按照 16:9 比例计算窗口高度
        window_height = int(window_width * 9 / 16)

        self.resize(window_width, window_height)

    # 窗口居中
    def center_window(self):

        screen = self.screen()

        # 获取整个屏幕区域
        screen_geometry = screen.geometry()

        # 获取窗口实际边框区域
        window_geometry = self.frameGeometry()

        # 计算屏幕中心位置
        x = screen_geometry.x() + (
                screen_geometry.width() - window_geometry.width()
        ) // 2

        y = screen_geometry.y() + (
                screen_geometry.height() - window_geometry.height()
        ) // 2

        self.move(x, y)

    # 窗口显示事件
    def showEvent(self, event):

        super().showEvent(event)

        # 等窗口真正显示后再居中，避免边框尺寸计算不准确
        if not self._window_centered:
            self._window_centered = True
            QTimer.singleShot(0, self.center_window)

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
        self.sidebar_layout.setSpacing(0)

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

        # 顶部标题区域与第一个导航按钮之间的间距
        self.sidebar_layout.addSpacing(20)

        # 导航按钮容器
        self.nav_container = QWidget()
        self.nav_layout = QVBoxLayout(self.nav_container)
        self.nav_layout.setContentsMargins(0, 0, 0, 0)

        # 仅控制导航按钮之间的间距
        self.nav_layout.setSpacing(10)

        # 导航按钮组
        self.button_group = QButtonGroup(self)
        self.button_group.setExclusive(True)

        for index, (icon_file, name) in enumerate(self.menus):
            button = QPushButton()
            button.setCheckable(True)
            button.setFixedHeight(44)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            # 按钮内部布局
            button_layout = QHBoxLayout(button)
            button_layout.setContentsMargins(12, 0, 10, 0)
            button_layout.setSpacing(12)

            # 左侧弹性空间
            button_layout.addStretch()

            # SVG 图标
            icon_label = QLabel()
            icon_label.setFixedSize(24, 24)
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_label.setPixmap(self.load_svg_icon(icon_file))

            icon_label.setStyleSheet("""
                background: transparent;
                border: none;
            """)

            # 菜单文字
            text_label = QLabel(name)
            text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

            text_label.setStyleSheet("""
                color: #c5cfdd;
                font-size: 14px;
                background: transparent;
                border: none;
            """)

            button_layout.addWidget(icon_label)
            button_layout.addWidget(text_label)

            # 右侧弹性空间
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

            self.nav_layout.addWidget(button)

            button.clicked.connect(
                lambda checked=False, i=index: self.switch_page(i)
            )

        # 将导航按钮容器添加到侧边栏
        self.sidebar_layout.addWidget(self.nav_container)

        self.sidebar_layout.addStretch()

        # 底部版本信息
        self.version_label = QLabel("Version 1.0.0")
        self.version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.version_label.setStyleSheet("""
            color: #8492a6;
            font-size: 11px;
            background: transparent;
        """)

        self.sidebar_layout.addWidget(self.version_label)

        main_layout.addWidget(self.sidebar)

    # 创建右侧内容区域
    def create_content(self, main_layout):

        self.stack = QStackedWidget()

        # 首页
        self.home_page = HomePage()
        self.home_page.page_requested.connect(self.switch_page)
        self.stack.addWidget(self.home_page)

        # 网络工具
        self.stack.addWidget(NetworkPage())

        # 系统工具
        self.stack.addWidget(ResourceMonitorPage())

        # 开发工具
        self.stack.addWidget(DevelopmentPage())

        # 文件工具
        self.stack.addWidget(FilePage())

        # 日常工具
        self.stack.addWidget(DailyPage())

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
