from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QPainter, QColor, QLinearGradient
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QGridLayout,
    QFrame, QHBoxLayout
)


class ClickableCard(QFrame):
    clicked = Signal()

    def __init__(self, clickable=True):
        super().__init__()

        self.clickable = clickable

        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        if self.clickable and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

        super().mousePressEvent(event)


# 绿色立体状态圆点
class StatusDot(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(12, 12)

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        # 底部阴影
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 35))

        painter.drawEllipse(
            QRectF(1.5, 2.0, 9, 9)
        )

        # 主体渐变
        gradient = QLinearGradient(2, 1, 9, 10)

        gradient.setColorAt(
            0.0,
            QColor("#86efac")
        )

        gradient.setColorAt(
            0.45,
            QColor("#22c55e")
        )

        gradient.setColorAt(
            1.0,
            QColor("#15803d")
        )

        painter.setBrush(gradient)

        painter.drawEllipse(
            QRectF(1, 1, 9, 9)
        )

        # 左上角高光
        painter.setBrush(
            QColor(255, 255, 255, 110)
        )

        painter.drawEllipse(
            QRectF(3, 2, 3, 2)
        )

        painter.end()


def create_card(icon, name, desc, icon_bg, clickable=True):
    card = ClickableCard(clickable)
    card.setMinimumHeight(155)
    card.setObjectName("toolCard")

    card.setStyleSheet("""
        QFrame#toolCard {
            background-color: white;
            border: 1px solid #e5e8ef;
            border-radius: 12px;
        }

        QFrame#toolCard:hover {
            background-color: #f8faff;
            border: 1px solid #93b4ed;
        }
    """ if clickable else """
        QFrame#toolCard {
            background-color: white;
            border: 1px solid #e5e8ef;
            border-radius: 12px;
        }
    """)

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

    # 工具名称
    title = QLabel(name)
    title.setAlignment(
        Qt.AlignmentFlag.AlignVCenter |
        Qt.AlignmentFlag.AlignLeft
    )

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
    description.setStyleSheet("""
        font-size: 12px;
        color: #8992a2;
        background: transparent;
        border: none;
    """)

    layout.addWidget(description)

    # 底部提示
    footer_layout = QHBoxLayout()
    footer_layout.addStretch()
    footer_layout.setSpacing(5)

    if clickable:
        hint = QLabel("点击进入")
        hint.setStyleSheet("""
            font-size: 11px;
            font-weight: bold;
            color: #7b9bc9;
            background: transparent;
            border: none;
        """)

        dot = StatusDot()

        footer_layout.addWidget(hint)
        footer_layout.addWidget(dot)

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
        title = QLabel("欢迎使用 WinToolBox")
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

        # 工具卡片
        grid = QGridLayout()
        grid.setSpacing(18)

        tools = [
            ("🌐", "网络", "实用网络工具与网络辅助功能",
             "#e8f2ff", 1),

            ("🖥️", "系统", "系统信息查看与系统辅助工具",
             "#e9f8ef", 2),

            ("💻", "开发", "开发辅助工具与常用编码处理",
             "#f1ebff", 3),

            ("📁", "文件", "文件管理与常用文件处理工具",
             "#fff3e5", 4),

            ("🧰", "日常", "日常使用工具与便捷辅助功能",
             "#ffeef0", 5),
        ]

        for index, (icon, name, desc, icon_bg, page_index) in enumerate(tools):

            clickable = page_index is not None

            card = create_card(
                icon,
                name,
                desc,
                icon_bg,
                clickable
            )

            if clickable:
                card.clicked.connect(
                    lambda i=page_index: self.page_requested.emit(i)
                )

            grid.addWidget(card, index // 3, index % 3)

        layout.addLayout(grid)
        layout.addStretch()

        # 作者信息卡片
        author_card = QFrame()
        author_card.setMinimumHeight(100)
        author_card.setObjectName("authorCard")

        author_card.setStyleSheet("""
            QFrame#authorCard {
                background-color: #f0f5ff;
                border: 1px solid #dce7fb;
                border-radius: 10px;
            }
        """)

        author_layout = QHBoxLayout(author_card)
        author_layout.setContentsMargins(22, 16, 22, 16)
        author_layout.setSpacing(18)

        # 作者图标
        author_icon = QLabel("👨‍💻")
        author_icon.setStyleSheet("""
            font-size: 32px;
            background: transparent;
            border: none;
        """)

        # 作者信息
        info_layout = QVBoxLayout()
        info_layout.setSpacing(7)

        author_title = QLabel("作者")
        author_title.setStyleSheet("""
            font-size: 13px;
            font-weight: bold;
            color: #6480ad;
            background: transparent;
            border: none;
        """)

        author_name = QLabel("郑少鹏")
        author_name.setStyleSheet("""
            font-size: 13px;
            color: #273f65;
            background: transparent;
            border: none;
        """)

        author_email = QLabel("snpmyn@126.com")
        author_email.setStyleSheet("""
            font-size: 13px;
            color: #273f65;
            background: transparent;
            border: none;
        """)

        info_layout.addWidget(author_title)
        info_layout.addWidget(author_name)
        info_layout.addWidget(author_email)

        author_layout.addWidget(author_icon)
        author_layout.addLayout(info_layout)
        author_layout.addStretch()

        layout.addWidget(author_card)
