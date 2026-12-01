import time
from xml.dom import minidom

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


class XmlToolPage(QWidget):

    def __init__(self):
        super().__init__()

        self.msg_label = None
        self.xml_input = None
        self.xml_output = None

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
            ("XML 格式化", self.format_xml),
            ("XML 压缩", self.compress_xml),
            ("填入示例", self.fill_sample_xml),
        ]

        # noinspection DuplicatedCode
        for text, callback in buttons:
            button = QPushButton(text)
            button.clicked.connect(callback)
            toolbar_layout.addWidget(button)

        toolbar_layout.addStretch()

        copy_button = QPushButton("复制输出")
        copy_button.clicked.connect(self.copy_xml_output)
        toolbar_layout.addWidget(copy_button)

        clear_button = QPushButton("清空全部")
        clear_button.clicked.connect(self.clear_xml_boxes)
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
            '输入区 <span style="color: #10b981;">XML 原始内容</span>'
        )
        input_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        input_layout.addWidget(input_title)

        self.xml_input = QPlainTextEdit()
        self.xml_input.setPlaceholderText(
            "请输入需要格式化或压缩的 XML 内容..."
        )

        # noinspection DuplicatedCode
        input_layout.addWidget(self.xml_input)

        main_layout.addWidget(input_card, 1)

        # =================================================
        # 输出区域
        # =================================================

        output_card = QFrame()
        output_card.setObjectName("card")

        output_layout = QVBoxLayout(output_card)
        output_layout.setContentsMargins(12, 10, 12, 10)
        output_layout.setSpacing(8)

        output_title = QLabel("XML 处理结果")
        output_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        output_layout.addWidget(output_title)

        self.xml_output = QPlainTextEdit()
        self.xml_output.setReadOnly(True)

        output_layout.addWidget(self.xml_output, 1)

        self.msg_label = QLabel(
            "提示：输入 XML 内容后点击“XML 格式化”或“XML 压缩”"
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
    # XML 格式化
    # =====================================================

    def format_xml(self):

        raw = self.xml_input.toPlainText()

        if not raw.strip():
            self.msg_label.setText(
                "输入为空 🔴 请输入需要格式化的 XML 内容"
            )
            return

        start_time = time.perf_counter()

        try:
            dom = minidom.parseString(raw.encode("utf-8"))

            result = dom.toprettyxml(indent="    ", encoding=None)

            # 去除 XML 声明后多余的空行
            lines = [
                line for line in result.splitlines()
                if line.strip()
            ]

            output = "\n".join(lines)

            self.xml_output.setPlainText(output)

            elapsed = (
                              time.perf_counter() - start_time
                      ) * 1000

            self.msg_label.setText(
                f"XML 格式化成功 🟢 "
                f"输入 {len(raw)} 字符，"
                f"输出 {len(output)} 字符，"
                f"耗时 {elapsed:.3f} ms"
            )

        except Exception as exc:

            self.msg_label.setText(
                f"XML 格式化失败 🔴 {exc}"
            )

    # =====================================================
    # XML 压缩
    # =====================================================

    def compress_xml(self):

        raw = self.xml_input.toPlainText()

        if not raw.strip():
            self.msg_label.setText(
                "输入为空 🔴 请输入需要压缩的 XML 内容"
            )
            return

        start_time = time.perf_counter()

        try:
            dom = minidom.parseString(raw.encode("utf-8"))

            output = dom.toxml()

            self.xml_output.setPlainText(output)

            elapsed = (
                              time.perf_counter() - start_time
                      ) * 1000

            self.msg_label.setText(
                f"XML 压缩成功 🟢 "
                f"输入 {len(raw)} 字符，"
                f"输出 {len(output)} 字符，"
                f"耗时 {elapsed:.3f} ms"
            )

        except Exception as exc:

            self.msg_label.setText(
                f"XML 压缩失败 🔴 {exc}"
            )

    # =====================================================
    # 填入示例
    # =====================================================

    def fill_sample_xml(self):

        sample_text = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<root>\n'
            '    <user id="1001">\n'
            '        <name>张三</name>\n'
            '        <age>25</age>\n'
            '        <city>西安</city>\n'
            '    </user>\n'
            '    <user id="1002">\n'
            '        <name>李四</name>\n'
            '        <age>30</age>\n'
            '        <city>郑州</city>\n'
            '    </user>\n'
            '</root>'
        )

        self.xml_input.setPlainText(sample_text)

        self.format_xml()

    # =====================================================
    # 清空输入和输出
    # =====================================================

    def clear_xml_boxes(self):

        self.xml_input.clear()
        self.xml_output.clear()

        self.msg_label.setText(
            "已清空输入区与输出区"
        )

    # =====================================================
    # 复制 XML 处理结果
    # =====================================================

    def copy_xml_output(self):

        output = self.xml_output.toPlainText()

        if not output:
            self.msg_label.setText(
                "输出区当前没有可复制的内容"
            )
            return

        QApplication.clipboard().setText(output)

        self.msg_label.setText(
            "已复制全部 XML 处理结果到剪贴板"
        )
