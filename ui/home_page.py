from functools import partial

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ui.components.status_dot import StatusDot

CARD_STYLE_CLICKABLE = """
    QFrame#toolCard {
        background-color: #ffffff;
        border: 1px solid #e5e8ef;
        border-radius: 12px;
    }
    QFrame#toolCard[hovered="true"] {
        background-color: #f8faff;
        border: 1px solid #93b4ed;
    }
"""

CARD_STYLE_DISABLED = """
    QFrame#toolCard {
        background-color: #fafbfd;
        border: 1px solid #eceff5;
        border-radius: 12px;
    }
"""

HINT_STYLE_NORMAL = """
    font-size: 11px;
    font-weight: bold;
    color: #7b9bc9;
    background: transparent;
    border: none;
"""

HINT_STYLE_HOVER = """
    font-size: 11px;
    font-weight: bold;
    color: #3b6ec2;
    background: transparent;
    border: none;
"""

HINT_STYLE_DISABLED = """
    font-size: 11px;
    font-weight: bold;
    color: #a4adbc;
    background: transparent;
    border: none;
"""

EMAIL_STYLE_DEFAULT = """
    font-size: 12px;
    color: #4b658b;
    background: transparent;
    border: none;
"""

EMAIL_STYLE_COPIED = """
    font-size: 12px;
    font-weight: bold;
    color: #2e7d32;
    background: transparent;
    border: none;
"""


class ClickableCard(QFrame):
    clicked = Signal()
    hover_changed = Signal(bool)

    def __init__(self, clickable: bool = True):
        super().__init__()
        self.clickable = clickable

        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        if self.clickable and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def enterEvent(self, event):
        if self.clickable:
            self.setProperty("hovered", True)
            self.style().unpolish(self)
            self.style().polish(self)
            self.hover_changed.emit(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.clickable:
            self.setProperty("hovered", False)
            self.style().unpolish(self)
            self.style().polish(self)
            self.hover_changed.emit(False)
        super().leaveEvent(event)


class CopyableEmailLabel(QLabel):
    def __init__(self, email: str, parent=None):
        super().__init__(email, parent)
        self._email = email
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("点击复制邮箱地址")
        self._reset_display()

    def _reset_display(self):
        self.setText(self._email)
        self.setStyleSheet(EMAIL_STYLE_DEFAULT)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            clipboard = QGuiApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(self._email)
            self.setText(f"{self._email} · 已复制")
            self.setStyleSheet(EMAIL_STYLE_COPIED)
            QTimer.singleShot(1500, self._reset_display)
        super().mousePressEvent(event)


def create_card(
        icon: str,
        name: str,
        desc: str,
        icon_bg: str,
        clickable: bool = True,
) -> ClickableCard:
    card = ClickableCard(clickable)
    card.setMinimumSize(200, 155)
    card.setObjectName("toolCard")
    card.setProperty("hovered", False)
    card.setStyleSheet(CARD_STYLE_CLICKABLE if clickable else CARD_STYLE_DISABLED)

    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 18, 20, 16)
    layout.setSpacing(12)

    # 顶部区域：图标 + 工具名称
    header_layout = QHBoxLayout()
    header_layout.setSpacing(12)
    header_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

    icon_label = QLabel(icon)
    icon_label.setFixedSize(44, 44)
    icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon_label.setStyleSheet(f"""
        background-color: {icon_bg};
        border-radius: 10px;
        font-size: 23px;
        border: none;
    """)

    title = QLabel(name)
    title.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
    title.setStyleSheet("""
        font-size: 17px;
        font-weight: bold;
        color: #273449;
        background: transparent;
        border: none;
    """)

    header_layout.addWidget(icon_label)
    header_layout.addWidget(title)
    header_layout.addStretch()

    layout.addLayout(header_layout)

    # 工具描述
    description = QLabel(desc)
    description.setWordWrap(True)
    description.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
    description.setStyleSheet("""
        font-size: 12px;
        color: #8992a2;
        background: transparent;
        border: none;
    """)

    layout.addWidget(description, stretch=1)

    # 底部提示
    footer_layout = QHBoxLayout()
    footer_layout.addStretch()
    footer_layout.setSpacing(5)

    if clickable:
        hint = QLabel("点击进入")
        hint.setStyleSheet(HINT_STYLE_NORMAL)
        dot = StatusDot()

        def on_hover(hovered: bool):
            hint.setStyleSheet(HINT_STYLE_HOVER if hovered else HINT_STYLE_NORMAL)

        card.hover_changed.connect(on_hover)
        footer_layout.addWidget(hint)
        footer_layout.addWidget(dot)
    else:
        hint = QLabel("即将上线")
        hint.setStyleSheet(HINT_STYLE_DISABLED)
        footer_layout.addWidget(hint)

    layout.addLayout(footer_layout)

    return card


class HomePage(QWidget):
    # 请求切换页面，参数为 QStackedWidget 页面索引。
    page_requested = Signal(int)

    def __init__(self):
        super().__init__()
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(20)

        # 页面标题
        title = QLabel("欢迎使用 WinKit")
        title.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            color: #202938;
        """)

        subtitle = QLabel("一个简单、实用的 Windows 工具箱")
        subtitle.setStyleSheet("""
            font-size: 14px;
            color: #7b8494;
        """)

        layout.addWidget(title)
        layout.addWidget(subtitle)

        # 工具卡片网格
        grid = QGridLayout()
        grid.setSpacing(18)
        for col in range(3):
            grid.setColumnStretch(col, 1)

        tools = [
            ("🌐", "网络", "实用网络工具与网络辅助功能", "#e8f2ff", 1),
            ("🖥️", "系统", "系统信息查看与系统辅助工具", "#e9f8ef", 2),
            ("💻", "开发", "开发辅助工具与常用编码处理", "#f1ebff", 3),
            ("📁", "文件", "文件管理与常用文件处理工具", "#fff3e5", 4),
            ("🧩", "日常", "日常使用工具与便捷辅助功能", "#ffeef0", 5),
        ]

        for index, (icon, name, desc, icon_bg, page_index) in enumerate(tools):
            clickable = page_index is not None
            card = create_card(icon, name, desc, icon_bg, clickable)

            if clickable:
                card.clicked.connect(partial(self.page_requested.emit, page_index))

            grid.addWidget(card, index // 3, index % 3)

        layout.addLayout(grid)
        layout.addStretch()

        # 作者信息卡片
        author_card = QFrame()
        author_card.setMinimumHeight(82)
        author_card.setObjectName("authorCard")
        author_card.setStyleSheet("""
            QFrame#authorCard {
                background-color: #f0f5ff;
                border: 1px solid #dce7fb;
                border-radius: 10px;
            }
        """)

        author_layout = QHBoxLayout(author_card)
        author_layout.setContentsMargins(20, 14, 20, 14)
        author_layout.setSpacing(14)

        author_icon = QLabel("🛠️")
        author_icon.setFixedSize(42, 42)
        author_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        author_icon.setStyleSheet("""
            font-size: 21px;
            background-color: #dce9ff;
            border-radius: 10px;
            border: none;
        """)

        info_widget = QWidget()
        info_widget.setFixedHeight(42)
        info_widget.setStyleSheet("background: transparent; border: none;")

        info_layout = QVBoxLayout(info_widget)
        info_layout.setSpacing(0)
        info_layout.setContentsMargins(0, 0, 0, 0)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_row.setContentsMargins(0, 0, 0, 0)
        name_row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        author_title = QLabel("作者")
        author_title.setStyleSheet("""
            font-size: 11px;
            font-weight: bold;
            color: #6480ad;
            background: #e1ecff;
            border-radius: 4px;
            padding: 1px 6px;
            border: none;
        """)

        author_name = QLabel("郑少鹏")
        author_name.setStyleSheet("""
            font-size: 14px;
            font-weight: bold;
            color: #273f65;
            background: transparent;
            border: none;
        """)

        name_row.addWidget(author_title)
        name_row.addWidget(author_name)

        author_email = CopyableEmailLabel("snpmyn@126.com")
        author_email.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)

        info_layout.addLayout(name_row)
        info_layout.addStretch()
        info_layout.addWidget(author_email)

        author_layout.addWidget(author_icon, 0, Qt.AlignmentFlag.AlignVCenter)
        author_layout.addWidget(info_widget, 0, Qt.AlignmentFlag.AlignVCenter)
        author_layout.addStretch()

        layout.addWidget(author_card)
