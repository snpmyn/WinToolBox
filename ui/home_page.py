from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QGridLayout,
    QFrame, QHBoxLayout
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
            ("网络", "IP 地址、MAC 地址、网络诊断"),
            ("系统", "CPU、内存、磁盘信息"),
            ("开发", "JSON、Base64、编码转换"),
            ("文件", "图片压缩、文件处理"),
            ("日常", "二维码、时间戳、实用计算"),
            ("其他", "更多实用功能"),
        ]

        for index, (name, desc) in enumerate(tools):
            card = create_card(name, desc)
            grid.addWidget(card, index // 3, index % 3)

        layout.addLayout(grid)
        layout.addStretch()

        # 作者信息卡片
        author_card = QFrame()
        author_card.setMinimumHeight(100)

        author_card.setStyleSheet("""
            QFrame#authorCard {
                background-color: #f0f5ff;
                border: 1px solid #dce7fb;
                border-radius: 10px;
            }
        """)
        author_card.setObjectName("authorCard")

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

        # 作者文字信息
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
            color: #64748b;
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
