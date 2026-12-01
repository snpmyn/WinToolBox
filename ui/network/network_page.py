from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QStackedWidget
)

from network.diagnostics.diagnostics_page import DiagnosticsPage
from network.lan_scan.lan_scan_page import LanScanPage
from network.overview.overview_page import OverviewPage


class NetworkPage(QWidget):

    def __init__(self):
        super().__init__()

        self.stack = None
        self.buttons = []

        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 顶部子页面导航
        nav_widget = QWidget()
        nav_widget.setStyleSheet("""
            QWidget {
                background-color: white;
                border-bottom: 1px solid #e5e8ef;
            }
        """)

        nav_layout = QHBoxLayout(nav_widget)
        nav_layout.setContentsMargins(25, 12, 25, 12)
        nav_layout.setSpacing(10)

        menu_names = [
            "🌐 网络与系统总览",
            "📡 Ping / TCP 端口检测",
            "🎯 局域网设备扫描"
        ]

        for index, name in enumerate(menu_names):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(38)

            button.setStyleSheet("""
                QPushButton {
                    color: #64748b;
                    background-color: #f5f7fa;
                    border: none;
                    border-radius: 6px;
                    padding: 0 15px;
                    font-size: 13px;
                }

                QPushButton:hover {
                    background-color: #eaf1fc;
                    color: #2563eb;
                }

                QPushButton:checked {
                    color: white;
                    background-color: #3b82f6;
                    font-weight: bold;
                }
            """)

            button.clicked.connect(
                lambda checked=False, i=index: self.switch_page(i)
            )

            self.buttons.append(button)
            nav_layout.addWidget(button)

        nav_layout.addStretch()

        layout.addWidget(nav_widget)

        # 页面容器
        self.stack = QStackedWidget()

        self.stack.addWidget(OverviewPage())
        self.stack.addWidget(DiagnosticsPage())
        self.stack.addWidget(LanScanPage())

        layout.addWidget(self.stack)

        self.switch_page(0)

    def switch_page(self, index):
        self.stack.setCurrentIndex(index)

        for i, button in enumerate(self.buttons):
            button.setChecked(i == index)
