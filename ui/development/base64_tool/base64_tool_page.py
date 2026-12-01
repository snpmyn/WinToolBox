import base64
import re

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QPlainTextEdit
)


class Base64ToolPage(QWidget):

    def __init__(self):
        super().__init__()

        self.msg_label = None
        self.b64_output = None
        self.b64_input = None
        self.setStyleSheet("""
            QWidget {
                background-color: #f5f7fb;
                color: #334155;
                font-family: "Microsoft YaHei";
            }

            QFrame#card {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }

            QPushButton {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 7px 13px;
                color: #475569;
            }

            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }

            QPlainTextEdit {
                background-color: white;
                border: 1px solid #e2e8f0;
                border-radius: 5px;
                padding: 8px;
                font-family: Consolas;
                font-size: 10pt;
                color: #334155;
            }
        """)

        self.setup_ui()

    def setup_ui(self):

        # noinspection DuplicatedCode
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)

        # 操作区域
        toolbar = QFrame()
        toolbar.setObjectName("card")

        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(12, 10, 12, 10)
        toolbar_layout.setSpacing(8)

        buttons = [
            ("编码 → Base64", self.encode_base64),
            ("Base64 → 解码", self.decode_base64),
            ("上下互换", self.swap_base64_boxes),
            ("填入示例", self.fill_sample_base64),
        ]

        # noinspection DuplicatedCode
        for text, callback in buttons:
            button = QPushButton(text)
            button.clicked.connect(callback)
            toolbar_layout.addWidget(button)

        toolbar_layout.addStretch()

        copy_button = QPushButton("复制输出")
        copy_button.clicked.connect(self.copy_base64_output)
        toolbar_layout.addWidget(copy_button)

        clear_button = QPushButton("清空全部")
        clear_button.clicked.connect(self.clear_base64_boxes)
        toolbar_layout.addWidget(clear_button)

        main_layout.addWidget(toolbar)

        # 输入区域
        input_card = QFrame()
        input_card.setObjectName("card")

        input_layout = QVBoxLayout(input_card)
        input_layout.setContentsMargins(12, 10, 12, 10)

        input_title = QLabel(
            '输入区 <span style="color: #10b981;">纯文本或 Base64 字符串</span>'
        )
        input_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)
        input_layout.addWidget(input_title)

        self.b64_input = QPlainTextEdit()
        input_layout.addWidget(self.b64_input)

        main_layout.addWidget(input_card, 1)

        # 输出区域
        output_card = QFrame()
        output_card.setObjectName("card")

        output_layout = QVBoxLayout(output_card)
        output_layout.setContentsMargins(12, 10, 12, 10)

        output_title = QLabel("输出区")
        output_title.setStyleSheet("""
                   font-weight: bold;
                   background-color: transparent;
                   border: none;
               """)
        output_layout.addWidget(output_title)

        self.b64_output = QPlainTextEdit()
        output_layout.addWidget(self.b64_output, 1)

        self.msg_label = QLabel(
            "提示：输入文本点击“编码 → Base64”，"
            "或粘贴 Base64 点击“Base64 → 解码”"
        )

        self.msg_label.setStyleSheet("""
            color: #64748b;
            padding-top: 4px;
            background-color: transparent;
            border: none;
        """)

        output_layout.addWidget(self.msg_label)

        main_layout.addWidget(output_card, 1)

    def encode_base64(self):

        raw = self.b64_input.toPlainText()

        if not raw:
            self.msg_label.setText(
                "输入为空 🔴 请输入需要编码的文本"
            )
            return

        encoded = base64.b64encode(
            raw.encode("utf-8")
        ).decode("ascii")

        self.b64_output.setPlainText(encoded)

        self.msg_label.setText(
            f"编码成功 🟢 原文 {len(raw)} 字符 → "
            f"Base64 {len(encoded)} 字符"
        )

    def decode_base64(self):

        raw = self.b64_input.toPlainText().strip()

        if not raw:
            self.msg_label.setText(
                "输入为空 🔴 请输入 Base64 字符串"
            )
            return

        compact = re.sub(r"\s+", "", raw)

        remainder = len(compact) % 4

        if remainder == 1:
            self.msg_label.setText(
                "Base64 长度无效 🔴 无法解码"
            )
            return

        if remainder in (2, 3):
            compact += "=" * (4 - remainder)

        try:
            decoded_bytes = base64.b64decode(
                compact,
                validate=True
            )

            decoded_text = decoded_bytes.decode("utf-8")

            self.b64_output.setPlainText(decoded_text)

            self.msg_label.setText(
                f"解码成功 🟢 还原 {len(decoded_bytes)} 字节 / "
                f"{len(decoded_text)} 字符"
            )

        except UnicodeDecodeError:
            self.msg_label.setText(
                "Base64 已解码为二进制数据 🔴 但不是合法的 UTF-8 文本"
            )

        except Exception as exc:
            self.msg_label.setText(
                f"Base64 格式无效 🔴 {exc}"
            )

    def swap_base64_boxes(self):

        input_text = self.b64_input.toPlainText()
        output_text = self.b64_output.toPlainText()

        self.b64_input.setPlainText(output_text)
        self.b64_output.setPlainText(input_text)

        self.msg_label.setText(
            "已互换输入区与输出区内容"
        )

    def fill_sample_base64(self):

        sample_text = (
            "Windows 网络诊断工具 - Base64 测试 (223.5.5.5)"
        )

        encoded = base64.b64encode(
            sample_text.encode("utf-8")
        ).decode("ascii")

        self.b64_input.setPlainText(sample_text)
        self.b64_output.setPlainText(encoded)

        self.msg_label.setText(
            "已填入示例文本与对应 Base64 编码"
        )

    def clear_base64_boxes(self):

        self.b64_input.clear()
        self.b64_output.clear()

        self.msg_label.setText(
            "已清空输入区与输出区"
        )

    def copy_base64_output(self):

        output = self.b64_output.toPlainText()

        if not output:
            self.msg_label.setText(
                "输出区当前没有可复制的内容"
            )
            return

        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(output)

        self.msg_label.setText(
            "已复制输出区内容到剪贴板"
        )
