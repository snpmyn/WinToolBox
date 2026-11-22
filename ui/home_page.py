from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QGridLayout,
    QFrame
)


def create_card(name, desc):
    card = QFrame()
    card.setMinimumHeight(130)

    card.setStyleSheet("""
        QFrame {
            background-color: white;
            border: 1px solid #e5e8ef;
            border-radius: 10px;
        }
    """)

    layout = QVBoxLayout(card)
    layout.setContentsMargins(18, 18, 18, 18)

    title = QLabel(name)
    title.setStyleSheet("""
        font-size: 17px;
        font-weight: bold;
        color: #273449;
        border: none;
    """)

    description = QLabel(desc)
    description.setStyleSheet("""
        font-size: 12px;
        color: #8992a2;
        border: none;
    """)

    layout.addWidget(title)
    layout.addWidget(description)
    layout.addStretch()

    return card


class HomePage(QWidget):

    def __init__(self):
        super().__init__()

        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(20)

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

        grid = QGridLayout()
        grid.setSpacing(18)

        tools = [
            ("网络工具", "IP 地址、MAC 地址、网络诊断"),
            ("系统工具", "CPU、内存、磁盘信息"),
            ("开发工具", "JSON、Base64、编码转换"),
            ("文件工具", "图片压缩、文件处理"),
            ("日常工具", "二维码、时间戳、实用计算"),
            ("其他工具", "更多实用功能"),
        ]

        for index, (name, desc) in enumerate(tools):
            card = create_card(name, desc)
            grid.addWidget(card, index // 3, index % 3)

        layout.addLayout(grid)
        layout.addStretch()
