import hashlib
import time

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


class HashToolPage(QWidget):

    def __init__(self):
        super().__init__()

        self.msg_label = None
        self.hash_input = None
        self.hash_output = None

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
            ("计算哈希", self.calculate_hash),
            ("填入示例", self.fill_sample_hash),
        ]

        # noinspection DuplicatedCode
        for text, callback in buttons:
            button = QPushButton(text)
            button.clicked.connect(callback)
            toolbar_layout.addWidget(button)

        toolbar_layout.addStretch()

        copy_button = QPushButton("复制输出")
        copy_button.clicked.connect(self.copy_hash_output)
        toolbar_layout.addWidget(copy_button)

        clear_button = QPushButton("清空全部")
        clear_button.clicked.connect(self.clear_hash_boxes)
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
            '输入区 <span style="color: #10b981;">待计算的原始文本</span>'
        )
        input_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        input_layout.addWidget(input_title)

        self.hash_input = QPlainTextEdit()
        self.hash_input.setPlaceholderText(
            "请输入需要计算 MD5 / SHA 哈希值的文本..."
        )

        # noinspection DuplicatedCode
        input_layout.addWidget(self.hash_input)

        main_layout.addWidget(input_card, 1)

        # =================================================
        # 输出区域
        # =================================================

        output_card = QFrame()
        output_card.setObjectName("card")

        output_layout = QVBoxLayout(output_card)
        output_layout.setContentsMargins(12, 10, 12, 10)
        output_layout.setSpacing(8)

        output_title = QLabel("哈希计算结果")
        output_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        output_layout.addWidget(output_title)

        self.hash_output = QPlainTextEdit()
        self.hash_output.setReadOnly(True)

        output_layout.addWidget(self.hash_output, 1)

        self.msg_label = QLabel(
            "提示：输入文本后点击“计算哈希”，"
            "将同时生成 MD5、SHA-1、SHA-256、SHA-384、SHA-512"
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
    # 计算哈希
    # =====================================================

    def calculate_hash(self):

        raw = self.hash_input.toPlainText()

        if not raw:
            self.msg_label.setText(
                "输入为空 🔴 请输入需要计算哈希值的文本"
            )
            return

        start_time = time.perf_counter()

        # UTF-8 编码
        data = raw.encode("utf-8")

        algorithms = [
            ("MD5", "md5"),
            ("SHA-1", "sha1"),
            ("SHA-256", "sha256"),
            ("SHA-384", "sha384"),
            ("SHA-512", "sha512"),
        ]

        results = []

        try:
            for title, algorithm in algorithms:
                digest = hashlib.new(
                    algorithm,
                    data
                ).hexdigest()

                results.append(
                    f"{title}:\n{digest}"
                )

            output = "\n\n".join(results)

            self.hash_output.setPlainText(output)

            elapsed = (
                              time.perf_counter() - start_time
                      ) * 1000

            self.msg_label.setText(
                f"计算成功 🟢 共生成 {len(algorithms)} 种哈希值，"
                f"输入 {len(raw)} 字符 / {len(data)} 字节，"
                f"耗时 {elapsed:.3f} ms"
            )

        except Exception as exc:

            self.msg_label.setText(
                f"哈希计算失败 🔴 {exc}"
            )

    # =====================================================
    # 填入示例
    # =====================================================

    def fill_sample_hash(self):

        sample_text = (
            "Windows 网络诊断工具 - MD5 / SHA 测试\n"
            "IP 地址：223.5.5.5\n"
            "域名：www.baidu.com\n"
            "中文测试：哈希计算功能"
        )

        self.hash_input.setPlainText(sample_text)

        self.calculate_hash()

        self.msg_label.setText(
            "已填入示例文本并完成哈希计算"
        )

    # =====================================================
    # 清空输入和输出
    # =====================================================

    def clear_hash_boxes(self):

        self.hash_input.clear()
        self.hash_output.clear()

        self.msg_label.setText(
            "已清空输入区与输出区"
        )

    # =====================================================
    # 复制哈希结果
    # =====================================================

    def copy_hash_output(self):

        output = self.hash_output.toPlainText()

        if not output:
            self.msg_label.setText(
                "输出区当前没有可复制的内容"
            )
            return

        QApplication.clipboard().setText(output)

        self.msg_label.setText(
            "已复制全部哈希计算结果到剪贴板"
        )
