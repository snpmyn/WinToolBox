from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QLabel,
    QPushButton,
    QScrollArea,
    QDialog,
)

from development.android_build.value.constants import COMMANDS, CATEGORIES


class CommandPickerDialog(QDialog):
    """ADB 常用命令选择卡片"""

    def __init__(
            self,
            parent=None,
            initial_category=None,
            initial_scroll_value=0,
    ):
        super().__init__(parent)

        valid_categories = [c for c in CATEGORIES if c != "全部命令"]
        default_category = (
            "设备信息"
            if "设备信息" in valid_categories
            else (valid_categories[0] if valid_categories else "")
        )

        self.selected_command = ""
        self.current_category = (
            initial_category
            if initial_category in valid_categories
            else default_category
        )
        self.last_scroll_value = max(0, int(initial_scroll_value or 0))
        self._restored_initial_scroll = False

        self.setWindowTitle("选择常用命令")
        self.resize(820, 640)
        self.setMinimumSize(700, 500)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(12)

        title = QLabel("ADB 常用命令")
        title.setStyleSheet("""
            QLabel {
                color: #1e293b;
                font-size: 16px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        main_layout.addWidget(title)

        description = QLabel(
            "选择命令后将自动填入命令输入框，不会立即执行。"
        )
        description.setStyleSheet("""
            QLabel {
                color: #64748b;
                font-size: 11px;
                background: transparent;
                border: none;
            }
        """)
        main_layout.addWidget(description)

        # 分类区域
        category_scroll = QScrollArea()
        category_scroll.setWidgetResizable(True)
        category_scroll.setFixedHeight(54)
        category_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        category_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        category_frame = QFrame()
        category_frame.setStyleSheet("""
            QFrame {
                background-color: #f8fafc;
                border: 1px solid #e8edf3;
                border-radius: 7px;
            }
        """)

        category_layout = QHBoxLayout(category_frame)
        category_layout.setContentsMargins(9, 7, 9, 7)
        category_layout.setSpacing(6)

        self.category_group = None
        self.category_buttons = {}

        for category in CATEGORIES:

            # 去掉全部命令标签
            if category == "全部命令":
                continue

            button = QPushButton(category)
            button.setCheckable(True)
            button.setFixedHeight(32)

            button.setStyleSheet("""
                QPushButton {
                    background-color: white;
                    border: 1px solid #dce3ec;
                    border-radius: 5px;
                    padding: 5px 9px;
                    color: #475569;
                    font-size: 11px;
                }

                QPushButton:checked {
                    background-color: #2563eb;
                    border-color: #2563eb;
                    color: white;
                }

                QPushButton:hover {
                    border-color: #93c5fd;
                }
            """)

            self.category_buttons[category] = button

            button.clicked.connect(
                lambda checked=False, value=category:
                self.select_category(value)
            )

            category_layout.addWidget(button)

        category_layout.addStretch()

        # 选中上次或默认分类
        if self.current_category in self.category_buttons:
            self.category_buttons[self.current_category].setChecked(True)
        elif "设备信息" in self.category_buttons:
            self.current_category = "设备信息"
            self.category_buttons["设备信息"].setChecked(True)

        category_scroll.setWidget(category_frame)
        main_layout.addWidget(category_scroll)

        # 命令列表：两列网格布局
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.list_widget = QWidget()

        self.list_layout = QGridLayout(self.list_widget)
        self.list_layout.setContentsMargins(2, 2, 12, 2)
        self.list_layout.setHorizontalSpacing(10)
        self.list_layout.setVerticalSpacing(8)

        # 两列平均分配宽度
        self.list_layout.setColumnStretch(0, 1)
        self.list_layout.setColumnStretch(1, 1)

        self.scroll_area.setWidget(self.list_widget)
        main_layout.addWidget(self.scroll_area, 1)

        # 底部
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch()

        close_button = QPushButton("关闭")
        close_button.setFixedSize(90, 34)

        close_button.setStyleSheet("""
            QPushButton {
                text-align: center;
                padding: 0px;
            }
        """)

        close_button.clicked.connect(self.reject)

        bottom_layout.addWidget(close_button)
        main_layout.addLayout(bottom_layout)

        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                font-family: "Microsoft YaHei";
            }

            QScrollArea {
                background: transparent;
                border: none;
            }

            QScrollArea > QWidget > QWidget {
                background: transparent;
            }

            QPushButton {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 6px 12px;
                color: #475569;
            }

            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }

            QPushButton#primaryButton {
                background-color: #2563eb;
                color: white;
                border: 1px solid #2563eb;
            }

            QPushButton#primaryButton:hover {
                background-color: #1d4ed8;
                border-color: #1d4ed8;
                color: white;
            }
        """)

        self.render_commands()

    # --------------------------------------------------
    # 恢复与记录滚动位置
    # --------------------------------------------------

    def _restore_scroll_value(self, value):
        bar = self.scroll_area.verticalScrollBar()
        bar.setValue(min(value, bar.maximum()))

    def showEvent(self, event):
        super().showEvent(event)
        if not self._restored_initial_scroll and self.last_scroll_value > 0:
            self._restored_initial_scroll = True
            QTimer.singleShot(
                0,
                lambda v=self.last_scroll_value: self._restore_scroll_value(v)
            )

    def _capture_scroll_value(self):
        self.last_scroll_value = self.scroll_area.verticalScrollBar().value()

    def reject(self):
        self._capture_scroll_value()
        super().reject()

    def closeEvent(self, event):
        self._capture_scroll_value()
        super().closeEvent(event)

    # --------------------------------------------------
    # 分类选择
    # --------------------------------------------------

    def select_category(self, category):

        self.current_category = category

        for name, button in self.category_buttons.items():
            button.setChecked(name == category)

        self.render_commands()

        self.scroll_area.verticalScrollBar().setValue(0)

    # --------------------------------------------------
    # 清理命令列表
    # --------------------------------------------------

    def clear_command_list(self):

        while self.list_layout.count():

            item = self.list_layout.takeAt(0)

            if item is None:
                continue

            widget = item.widget()

            if widget is not None:
                widget.hide()
                widget.deleteLater()

    # --------------------------------------------------
    # 渲染命令列表
    # --------------------------------------------------

    def render_commands(self):

        self.clear_command_list()

        if self.current_category == "全部命令":
            commands = COMMANDS
        else:
            commands = [
                item for item in COMMANDS
                if item[0] == self.current_category
            ]

        for index, (
                category,
                name,
                command,
                description
        ) in enumerate(commands):
            card = QFrame()
            card.setObjectName("commandCard")

            card.setStyleSheet("""
                QFrame#commandCard {
                    background-color: white;
                    border: 1px solid #93c5fd;
                    border-radius: 7px;
                }
            """)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 10, 12, 10)
            card_layout.setSpacing(7)

            # 第一行：名称、分类、右上角选择按钮
            header_layout = QHBoxLayout()
            header_layout.setSpacing(8)

            name_label = QLabel(name)
            name_label.setStyleSheet("""
                QLabel {
                    color: #1e293b;
                    font-size: 12px;
                    font-weight: bold;
                    background: transparent;
                    border: none;
                }
            """)
            header_layout.addWidget(name_label)

            category_label = QLabel(category)
            category_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            category_label.setStyleSheet("""
                QLabel {
                    color: #c2410c;
                    background-color: #fff7ed;
                    border-radius: 4px;
                    padding: 0px 7px;
                    font-size: 10px;
                    font-weight: bold;
                }
            """)
            header_layout.addWidget(category_label)

            header_layout.addStretch()

            # 选择按钮放在卡片右上角
            select_button = QPushButton("选择")
            select_button.setObjectName("primaryButton")
            select_button.setFixedSize(65, 31)

            select_button.setStyleSheet("""
                QPushButton {
                    text-align: center;
                    padding: 0px;
                }
            """)

            select_button.clicked.connect(
                lambda checked=False, value=command:
                self.choose_command(value)
            )

            header_layout.addWidget(select_button)

            card_layout.addLayout(header_layout)

            # 第二行：命令内容
            command_label = QLabel(command)
            command_label.setTextFormat(
                Qt.TextFormat.PlainText
            )
            command_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            command_label.setWordWrap(True)
            command_label.setStyleSheet("""
                QLabel {
                    background-color: #f8fafc;
                    border: 1px solid #edf0f4;
                    border-radius: 4px;
                    padding: 7px 9px;
                    color: #334155;
                    font-family: Consolas;
                    font-size: 11px;
                }
            """)

            card_layout.addWidget(command_label)

            # 第三行：说明
            description_label = QLabel(description)
            description_label.setWordWrap(True)
            description_label.setStyleSheet("""
                QLabel {
                    color: #94a3b8;
                    font-size: 10px;
                    background: transparent;
                    border: none;
                }
            """)

            card_layout.addWidget(description_label)

            # 两列排列
            row = index // 2
            column = index % 2

            self.list_layout.addWidget(
                card,
                row,
                column
            )

    # --------------------------------------------------
    # 选择命令
    # --------------------------------------------------

    def choose_command(self, command):

        self._capture_scroll_value()
        self.selected_command = command
        self.accept()
