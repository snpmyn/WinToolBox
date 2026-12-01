import time
from urllib.parse import quote, unquote

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QPlainTextEdit,
    QApplication,
)


class UrlToolPage(QWidget):

    def __init__(self):
        super().__init__()

        self.msg_label = None
        self.url_input = None
        self.url_output = None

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

        # =================================================
        # 操作区域
        # =================================================

        toolbar = QFrame()
        toolbar.setObjectName("card")

        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(12, 10, 12, 10)
        toolbar_layout.setSpacing(8)

        buttons = [
            ("URL 编码", self.encode_url),
            ("URL 解码", self.decode_url),
            ("填入示例", self.fill_sample_url),
        ]

        # noinspection DuplicatedCode
        for text, callback in buttons:
            button = QPushButton(text)
            button.clicked.connect(callback)
            toolbar_layout.addWidget(button)

        toolbar_layout.addStretch()

        copy_button = QPushButton("复制输出")
        copy_button.clicked.connect(self.copy_url_output)
        toolbar_layout.addWidget(copy_button)

        clear_button = QPushButton("清空全部")
        clear_button.clicked.connect(self.clear_url_boxes)
        toolbar_layout.addWidget(clear_button)

        main_layout.addWidget(toolbar)

        # =================================================
        # 输入区域
        # =================================================

        input_card = QFrame()
        input_card.setObjectName("card")

        input_layout = QVBoxLayout(input_card)
        input_layout.setContentsMargins(12, 10, 12, 10)
        input_layout.setSpacing(8)

        input_title = QLabel(
            '输入区 <span style="color: #10b981;">原始文本或 URL 编码字符串</span>'
        )
        input_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        input_layout.addWidget(input_title)

        self.url_input = QPlainTextEdit()
        self.url_input.setPlaceholderText(
            "请输入需要进行 URL 编码或解码的内容..."
        )

        # noinspection DuplicatedCode
        input_layout.addWidget(self.url_input)

        main_layout.addWidget(input_card, 1)

        # =================================================
        # 输出区域
        # =================================================

        output_card = QFrame()
        output_card.setObjectName("card")

        output_layout = QVBoxLayout(output_card)
        output_layout.setContentsMargins(12, 10, 12, 10)
        output_layout.setSpacing(8)

        output_title = QLabel("URL 处理结果")
        output_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        output_layout.addWidget(output_title)

        self.url_output = QPlainTextEdit()
        self.url_output.setReadOnly(True)

        output_layout.addWidget(self.url_output, 1)

        self.msg_label = QLabel(
            "提示：输入文本后点击“URL 编码”或“URL 解码”，"
            "使用 UTF-8 编码方式进行处理。"
        )

        self.msg_label.setStyleSheet("""
            color: #64748b;
            padding-top: 4px;
            background-color: transparent;
            border: none;
        """)

        output_layout.addWidget(self.msg_label)

        main_layout.addWidget(output_card, 1)

    # =====================================================
    # URL 编码
    # =====================================================

    def encode_url(self):

        raw = self.url_input.toPlainText()

        if not raw:
            self.msg_label.setText(
                "输入为空 🔴 请输入需要进行 URL 编码的文本"
            )
            return

        start_time = time.perf_counter()

        try:
            result = quote(
                raw,
                safe="",
                encoding="utf-8"
            )

            self.url_output.setPlainText(result)

            elapsed = (
                              time.perf_counter() - start_time
                      ) * 1000

            self.msg_label.setText(
                f"URL 编码成功 🟢 "
                f"输入 {len(raw)} 字符，"
                f"输出 {len(result)} 字符，"
                f"耗时 {elapsed:.3f} ms"
            )

        except Exception as exc:

            self.msg_label.setText(
                f"URL 编码失败 🔴 {exc}"
            )

    # =====================================================
    # URL 解码
    # =====================================================

    def decode_url(self):

        raw = self.url_input.toPlainText()

        if not raw:
            self.msg_label.setText(
                "输入为空 🔴 请输入需要进行 URL 解码的字符串"
            )
            return

        start_time = time.perf_counter()

        try:
            result = unquote(
                raw,
                encoding="utf-8",
                errors="strict"
            )

            self.url_output.setPlainText(result)

            elapsed = (
                              time.perf_counter() - start_time
                      ) * 1000

            self.msg_label.setText(
                f"URL 解码成功 🟢 "
                f"输入 {len(raw)} 字符，"
                f"输出 {len(result)} 字符，"
                f"耗时 {elapsed:.3f} ms"
            )

        except Exception as exc:

            self.msg_label.setText(
                f"URL 解码失败 🔴 {exc}"
            )

    # =====================================================
    # 填入示例
    # =====================================================

    def fill_sample_url(self):

        sample_text = (
            "https://www.baidu.com/s?wd=你好世界&from=测试\n"
            "用户名：张三\n"
            "搜索内容：Android 开发"
        )

        self.url_input.setPlainText(sample_text)

        self.encode_url()

    # =====================================================
    # 清空输入和输出
    # =====================================================

    def clear_url_boxes(self):

        self.url_input.clear()
        self.url_output.clear()

        self.msg_label.setText(
            "已清空输入区与输出区"
        )

    # =====================================================
    # 复制 URL 处理结果
    # =====================================================

    def copy_url_output(self):

        output = self.url_output.toPlainText()

        if not output:
            self.msg_label.setText(
                "输出区当前没有可复制的内容"
            )
            return

        QApplication.clipboard().setText(output)

        self.msg_label.setText(
            "已复制全部 URL 处理结果到剪贴板"
        )
