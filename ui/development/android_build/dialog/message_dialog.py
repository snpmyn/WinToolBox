from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QDialog,
    QMessageBox,
)


class StyledMessageBox(QDialog):
    """自定义统一风格的消息弹框"""

    def __init__(
            self,
            parent,
            title,
            text,
            _icon_type,
            buttons=None,
            default_button=None,
            button_texts=None
    ):
        super().__init__(parent)

        self.result_button = QMessageBox.StandardButton.NoButton

        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.FramelessWindowHint
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(430)

        if buttons is None:
            buttons = QMessageBox.StandardButton.Ok

        if button_texts is None:
            button_texts = {}

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        content_widget = QWidget()
        content_widget.setObjectName("messageContent")

        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(22, 20, 22, 18)
        content_layout.setSpacing(0)

        main_layout.addWidget(content_widget)

        # 标题区域
        title_label = QLabel(title)
        title_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        title_label.setStyleSheet("""
            QLabel {
                color: #1e293b;
                font-size: 15px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)

        content_layout.addWidget(title_label)
        content_layout.addSpacing(18)

        # 内容区域
        content_label = QLabel(text)
        content_label.setWordWrap(True)
        content_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        content_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        content_label.setStyleSheet("""
            QLabel {
                color: #64748b;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)

        content_layout.addWidget(content_label)
        content_layout.addSpacing(24)

        # 分隔线
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("""
            QFrame {
                background-color: #edf0f4;
                border: none;
            }
        """)

        content_layout.addWidget(divider)
        content_layout.addSpacing(16)

        # 按钮区域
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        button_layout.addStretch()

        button_order = (
            QMessageBox.StandardButton.Ok,
            QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Cancel
        )

        self.buttons = {}

        default_texts = {
            QMessageBox.StandardButton.Ok: "确定",
            QMessageBox.StandardButton.Yes: "确定",
            QMessageBox.StandardButton.No: "取消",
            QMessageBox.StandardButton.Cancel: "取消",
        }

        for standard_button in button_order:

            if not buttons & standard_button:
                continue

            text_value = button_texts.get(
                standard_button,
                default_texts.get(
                    standard_button,
                    "确定"
                )
            )

            button = QPushButton(text_value)
            button.setFixedSize(88, 34)
            button.setStyleSheet(
                "text-align: center;"
            )

            is_primary = standard_button in (
                QMessageBox.StandardButton.Ok,
                QMessageBox.StandardButton.Yes
            )

            if is_primary:
                button.setObjectName("primaryButton")
            else:
                button.setObjectName("secondaryButton")

            button.clicked.connect(
                lambda checked=False, value=standard_button:
                self.finish(value)
            )

            self.buttons[standard_button] = button
            button_layout.addWidget(button)

        button_layout.addStretch()

        content_layout.addLayout(button_layout)

        # 默认按钮
        if default_button in self.buttons:
            self.buttons[default_button].setDefault(True)
            self.buttons[default_button].setFocus()

        elif self.buttons:
            first_button = next(iter(self.buttons.values()))
            first_button.setDefault(True)

        self.setStyleSheet("""
            QDialog {
                background: transparent;
                border: none;
                font-family: "Microsoft YaHei";
            }

            QWidget#messageContent {
                background-color: #ffffff;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }

            QPushButton {
                border-radius: 5px;
                font-family: "Microsoft YaHei";
                font-size: 12px;
                font-weight: 500;
                text-align: center;
            }

            QPushButton#primaryButton {
                background-color: #2563eb;
                color: #ffffff;
                border: 1px solid #2563eb;
            }

            QPushButton#primaryButton:hover {
                background-color: #1d4ed8;
                border-color: #1d4ed8;
            }

            QPushButton#primaryButton:pressed {
                background-color: #1e40af;
            }

            QPushButton#secondaryButton {
                background-color: #ffffff;
                color: #475569;
                border: 1px solid #dce3ec;
            }

            QPushButton#secondaryButton:hover {
                background-color: #f1f5f9;
                border-color: #cbd5e1;
            }

            QPushButton#secondaryButton:pressed {
                background-color: #e2e8f0;
            }
        """)

    def finish(self, button_result):

        self.result_button = button_result
        self.accept()

    def closeEvent(self, event):

        if self.result_button == QMessageBox.StandardButton.NoButton:
            self.result_button = QMessageBox.StandardButton.No

        super().closeEvent(event)

    @staticmethod
    def show_message(
            parent,
            title,
            text,
            icon,
            buttons=None,
            default_button=None,
            button_texts=None
    ):

        dialog = StyledMessageBox(
            parent,
            title,
            text,
            icon,
            buttons,
            default_button,
            button_texts
        )

        dialog.exec()

        return dialog.result_button

    @staticmethod
    def information(parent, title, text):

        return StyledMessageBox.show_message(
            parent,
            title,
            text,
            QMessageBox.Icon.Information
        )

    @staticmethod
    def warning(parent, title, text):

        return StyledMessageBox.show_message(
            parent,
            title,
            text,
            QMessageBox.Icon.Warning
        )

    @staticmethod
    def critical(parent, title, text):

        return StyledMessageBox.show_message(
            parent,
            title,
            text,
            QMessageBox.Icon.Critical
        )

    @staticmethod
    def question(
            parent,
            title,
            text,
            yes_text="确定",
            no_text="取消"
    ):

        return StyledMessageBox.show_message(
            parent,
            title,
            text,
            QMessageBox.Icon.Question,
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
            {
                QMessageBox.StandardButton.Yes: yes_text,
                QMessageBox.StandardButton.No: no_text
            }
        )
