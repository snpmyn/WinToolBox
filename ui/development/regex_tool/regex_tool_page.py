import re
import time

from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QPainter, QPolygon, QColor
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QPlainTextEdit,
    QApplication,
    QComboBox,
    QLineEdit,
)


class ArrowComboBox(QComboBox):
    """带自定义向下箭头的下拉框"""

    def __init__(self, parent=None):
        super().__init__(parent)

        # 隐藏下拉列表右侧滚动条
        self.view().setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 绘制向下三角箭头
        center_x = self.width() - 15
        center_y = self.height() // 2

        arrow = QPolygon([
            QPoint(center_x - 5, center_y - 2),
            QPoint(center_x + 5, center_y - 2),
            QPoint(center_x, center_y + 4),
        ])

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#64748b"))
        painter.drawPolygon(arrow)

        painter.end()


class RegexToolPage(QWidget):

    def __init__(self):
        super().__init__()

        self.msg_label = None
        self.regex_input = None
        self.regex_pattern = None
        self.regex_output = None
        self.template_combo = None
        self.template_desc = None

        # =================================================
        # 常用正则表达式模板
        # =================================================

        self.regex_templates = {
            "手机号": (
                r"1[3-9]\d{9}",
                "匹配中国大陆 11 位手机号"
            ),
            "固定电话": (
                r"0\d{2,3}-?\d{7,8}",
                "匹配常见国内固定电话号码"
            ),
            "邮箱": (
                r"[\w.-]+@[\w.-]+\.\w+",
                "匹配常见邮箱地址"
            ),
            "身份证号": (
                r"\d{17}[\dXx]",
                "匹配 18 位身份证号码格式"
            ),
            "IP 地址": (
                r"(?:\d{1,3}\.){3}\d{1,3}",
                "匹配 IPv4 基本格式"
            ),
            "中文": (
                r"[\u4e00-\u9fa5]+",
                "提取连续的中文字符"
            ),
            "数字": (
                r"\d+",
                "提取连续的数字"
            ),
            "英文字母": (
                r"[a-zA-Z]+",
                "提取连续的英文字母"
            ),
            "URL": (
                r"https?://[^\s]+",
                "提取 HTTP / HTTPS 网址"
            ),
            "域名": (
                r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}",
                "匹配常见网站域名"
            ),
            "邮政编码": (
                r"\d{6}",
                "匹配 6 位数字邮政编码"
            ),
            "日期": (
                r"\d{4}[-年/]\d{1,2}[-月/]\d{1,2}日?",
                "匹配常见日期格式，例如 2026-11-23"
            ),
            "时间": (
                r"(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?",
                "匹配 24 小时时间格式，例如 14:30:25"
            ),
            "QQ 号": (
                r"[1-9]\d{4,10}",
                "匹配 5 到 11 位 QQ 号码"
            ),
            "MAC 地址": (
                r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}",
                "匹配常见 MAC 地址格式"
            ),
            "中文姓名": (
                r"[\u4e00-\u9fa5]{2,4}",
                "匹配 2 到 4 个汉字组成的常见姓名"
            ),
            "银行卡号": (
                r"(?<!\d)\d{16,19}(?!\d)",
                "匹配 16 到 19 位银行卡号格式"
            ),
            "车牌号": (
                r"[\u4e00-\u9fa5][A-Z][A-Z0-9]{5,6}",
                "匹配常见普通汽车及新能源车牌格式"
            ),
            "正整数": (
                r"(?<![\w.])[1-9]\d*(?![\w.])",
                "匹配不以 0 开头的正整数"
            ),
            "小数": (
                r"(?<![\w.])-?\d+\.\d+(?![\w.])",
                "匹配正数或负数小数"
            ),
            "金额": (
                r"(?<![\w.])(?:0|[1-9]\d*)(?:\.\d{1,2})?(?![\w.])",
                "匹配整数或最多保留两位小数的金额格式"
            ),
            "HTML 标签": (
                r"<\/?[A-Za-z][^>]*>",
                "匹配简单 HTML 开始标签和结束标签"
            ),
            "Android 包名": (
                r"\b(?:[a-zA-Z_]\w*\.)+[a-zA-Z_]\w*\b",
                "匹配常见 Java / Android 包名"
            ),
            "文件扩展名": (
                r"(?i)\.(?:apk|exe|dll|json|xml|txt|jpg|png|zip|pdf)\b",
                "匹配常见文件扩展名"
            ),
            "UUID": (
                r"\b[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\b",
                "匹配标准 UUID 格式"
            ),
        }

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

            QComboBox {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 6px 10px;
                padding-right: 30px;
                color: #475569;
                min-width: 120px;
            }

            QComboBox:hover {
                border-color: #93c5fd;
            }

            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                border: none;
                width: 25px;
            }

            QComboBox::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
            }

            QLineEdit {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 6px 10px;
                color: #475569;
            }

            QLineEdit:hover {
                border-color: #93c5fd;
            }

            QLineEdit:focus {
                border-color: #93c5fd;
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
            ("正则匹配", self.match_regex),
            ("查找替换", self.replace_regex),
            ("填入示例", self.fill_sample_regex),
        ]

        # noinspection DuplicatedCode
        for text, callback in buttons:
            button = QPushButton(text)
            button.clicked.connect(callback)
            toolbar_layout.addWidget(button)

        toolbar_layout.addStretch()

        copy_button = QPushButton("复制输出")
        copy_button.clicked.connect(self.copy_regex_output)
        toolbar_layout.addWidget(copy_button)

        clear_button = QPushButton("清空全部")
        clear_button.clicked.connect(self.clear_regex_boxes)
        toolbar_layout.addWidget(clear_button)

        main_layout.addWidget(toolbar)

        # =================================================
        # 正则表达式设置区域
        # =================================================

        pattern_card = QFrame()
        pattern_card.setObjectName("card")

        pattern_layout = QVBoxLayout(pattern_card)
        pattern_layout.setContentsMargins(12, 10, 12, 10)
        pattern_layout.setSpacing(8)

        # 常用模板

        template_title = QLabel(
            '常用模板 <span style="color: #10b981;">选择后自动填入正则表达式</span>'
        )
        template_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        pattern_layout.addWidget(template_title)

        # 使用自定义箭头下拉框
        self.template_combo = ArrowComboBox()
        self.template_combo.addItem("请选择常用模板")

        for name in self.regex_templates:
            self.template_combo.addItem(name)

        self.template_combo.currentTextChanged.connect(
            self.on_template_changed
        )

        pattern_layout.addWidget(self.template_combo)

        # 正则表达式

        pattern_title = QLabel(
            '正则表达式 <span style="color: #10b981;">匹配规则</span>'
        )
        pattern_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        pattern_layout.addWidget(pattern_title)

        self.regex_pattern = QLineEdit()
        self.regex_pattern.setPlaceholderText(
            r"例如：\d+  或  [a-zA-Z]+"
        )

        # 监听正则表达式输入变化
        self.regex_pattern.textChanged.connect(
            self.update_template_desc
        )

        pattern_layout.addWidget(self.regex_pattern)

        # 模板说明

        self.template_desc = QLabel(
            "提示：可以选择上方常用模板，也可以手动输入正则表达式。"
        )
        self.template_desc.setStyleSheet("""
            color: #64748b;
            background-color: transparent;
            border: none;
        """)

        pattern_layout.addWidget(self.template_desc)

        main_layout.addWidget(pattern_card)

        # =================================================
        # 输入区域
        # =================================================

        input_card = QFrame()
        input_card.setObjectName("card")

        input_layout = QVBoxLayout(input_card)
        input_layout.setContentsMargins(12, 10, 12, 10)
        input_layout.setSpacing(8)

        input_title = QLabel(
            '输入区 <span style="color: #10b981;">待匹配的原始文本</span>'
        )
        input_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        input_layout.addWidget(input_title)

        self.regex_input = QPlainTextEdit()
        self.regex_input.setPlaceholderText(
            "请输入需要进行正则匹配或替换的文本..."
        )

        # noinspection DuplicatedCode
        input_layout.addWidget(self.regex_input)

        main_layout.addWidget(input_card, 1)

        # =================================================
        # 输出区域
        # =================================================

        output_card = QFrame()
        output_card.setObjectName("card")

        output_layout = QVBoxLayout(output_card)
        output_layout.setContentsMargins(12, 10, 12, 10)
        output_layout.setSpacing(8)

        output_title = QLabel("正则处理结果")
        output_title.setStyleSheet("""
            font-weight: bold;
            background-color: transparent;
            border: none;
        """)

        output_layout.addWidget(output_title)

        self.regex_output = QPlainTextEdit()
        self.regex_output.setReadOnly(True)

        output_layout.addWidget(self.regex_output, 1)

        self.msg_label = QLabel(
            "提示：选择常用模板或输入正则表达式，再输入待匹配文本。"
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
    # 选择常用模板
    # =====================================================

    def on_template_changed(self, name):

        if name not in self.regex_templates:
            return

        pattern, description = self.regex_templates[name]

        self.regex_pattern.setText(pattern)

    # =====================================================
    # 监听正则表达式变化，更新模板说明
    # =====================================================

    def update_template_desc(self, pattern):

        for name, (template_pattern, description) in self.regex_templates.items():

            if pattern == template_pattern:
                self.template_desc.setText(
                    f"说明：{description}"
                )
                return

        # 手动输入的表达式不属于预置模板时，不显示说明
        self.template_desc.clear()

    # =====================================================
    # 正则匹配
    # =====================================================

    def match_regex(self):

        pattern = self.regex_pattern.text()
        raw = self.regex_input.toPlainText()

        if not pattern:
            self.msg_label.setText(
                "正则表达式为空 🔴 请输入匹配规则"
            )
            return

        if not raw:
            self.msg_label.setText(
                "输入为空 🔴 请输入需要匹配的文本"
            )
            return

        start_time = time.perf_counter()

        try:
            matches = list(re.finditer(pattern, raw))

            results = []

            for index, match in enumerate(matches, 1):

                results.append(
                    f"匹配 {index}：{match.group()}\n"
                    f"位置：{match.start()} - {match.end()}"
                )

                if match.groups():

                    group_results = []

                    for group_index, group_value in enumerate(
                            match.groups(), 1
                    ):
                        group_results.append(
                            f"分组 {group_index}：{group_value}"
                        )

                    results.append(
                        "\n".join(group_results)
                    )

            if matches:
                output = "\n\n".join(results)
            else:
                output = "没有找到匹配内容"

            self.regex_output.setPlainText(output)

            elapsed = (
                              time.perf_counter() - start_time
                      ) * 1000

            self.msg_label.setText(
                f"正则匹配完成 🟢 "
                f"共找到 {len(matches)} 组匹配，"
                f"耗时 {elapsed:.3f} ms"
            )

        except re.error as exc:

            self.msg_label.setText(
                f"正则表达式错误 🔴 {exc}"
            )

        except Exception as exc:

            self.msg_label.setText(
                f"正则匹配失败 🔴 {exc}"
            )

    # =====================================================
    # 查找替换
    # =====================================================

    def replace_regex(self):

        pattern = self.regex_pattern.text()
        raw = self.regex_input.toPlainText()

        if not pattern:
            self.msg_label.setText(
                "正则表达式为空 🔴 请输入匹配规则"
            )
            return

        if not raw:
            self.msg_label.setText(
                "输入为空 🔴 请输入需要处理的文本"
            )
            return

        start_time = time.perf_counter()

        try:
            output, count = re.subn(
                pattern,
                "",
                raw
            )

            self.regex_output.setPlainText(output)

            elapsed = (
                              time.perf_counter() - start_time
                      ) * 1000

            self.msg_label.setText(
                f"删除匹配内容完成 🟢 共删除 {count} 处，"
                f"耗时 {elapsed:.3f} ms"
            )

        except re.error as exc:

            self.msg_label.setText(
                f"正则表达式错误 🔴 {exc}"
            )

        except Exception as exc:

            self.msg_label.setText(
                f"正则处理失败 🔴 {exc}"
            )

    # =====================================================
    # 填入综合示例
    # =====================================================

    def fill_sample_regex(self):

        # 默认选择手机号模板
        self.template_combo.setCurrentText("手机号")

        # 综合测试数据，覆盖所有预置模板
        sample_text = (
            "姓名：张三\n"
            "姓名：李四\n"
            "姓名：欧阳明\n"
            "\n"
            "手机号：13812345678\n"
            "备用手机号：15987654321\n"
            "固定电话：029-87654321\n"
            "\n"
            "邮箱：zhangsan@example.com\n"
            "身份证号：610102199001011234\n"
            "银行卡号：6222021234567890\n"
            "\n"
            "IP 地址：192.168.1.100\n"
            "MAC 地址：A1:B2:C3:D4:E5:F6\n"
            "车牌号：陕A12345\n"
            "新能源车牌：陕AD12345\n"
            "\n"
            "中文内容：你好，欢迎使用正则表达式工具\n"
            "数字内容：123456789\n"
            "英文内容：Hello Python Android\n"
            "正整数：12345\n"
            "小数：-12.56 和 3.14159\n"
            "金额：128.50 元，100 元\n"
            "\n"
            "网站 URL：https://www.example.com/index.html\n"
            "域名：www.example.com\n"
            "Android 包名：com.example.app\n"
            "\n"
            "邮政编码：710000\n"
            "日期：2026-11-23\n"
            "其他日期：2026年11月23日\n"
            "时间：14:30:25\n"
            "\n"
            "QQ 号码：123456789\n"
            "HTML 标签：<div class=\"container\">Hello</div>\n"
            "文件名：app.apk config.json readme.txt image.png\n"
            "\n"
            "UUID：550e8400-e29b-41d4-a716-446655440000\n"
        )

        self.regex_input.setPlainText(sample_text)

        # 使用当前选中的模板执行匹配
        self.match_regex()

    # =====================================================
    # 清空输入和输出
    # =====================================================

    def clear_regex_boxes(self):

        self.template_combo.setCurrentIndex(0)
        self.regex_pattern.clear()
        self.regex_input.clear()
        self.regex_output.clear()

        self.template_desc.setText(
            "提示：可以选择上方常用模板，也可以手动输入正则表达式。"
        )

        self.msg_label.setText(
            "已清空正则表达式、输入区与输出区"
        )

    # =====================================================
    # 复制正则处理结果
    # =====================================================

    def copy_regex_output(self):

        output = self.regex_output.toPlainText()

        if not output:
            self.msg_label.setText("输出区当前没有可复制的内容")
            return

        QApplication.clipboard().setText(output)

        self.msg_label.setText(
            "已复制全部正则处理结果到剪贴板"
        )
