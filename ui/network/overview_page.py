import json
import re
import socket
import subprocess
import urllib.error
import urllib.request

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QComboBox, QFrame
)


class NetworkWorker(QThread):
    """后台获取网络信息，避免阻塞界面"""

    result_ready = Signal(dict)

    def run(self):
        result = {
            "active_ip": self.get_active_ip(),
            "adapters": self.parse_ipconfig(),
            "public_ip": "获取失败",
            "public_location": "未知"
        }

        public_ip, public_location = self.get_public_info()
        result["public_ip"] = public_ip
        result["public_location"] = public_location

        self.result_ready.emit(result)

    @staticmethod
    def get_active_ip():
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect(("223.5.5.5", 80))
                return sock.getsockname()[0]
        except OSError:
            return "未检测到活跃路由"

    @staticmethod
    def parse_ipconfig():
        adapters = {}

        try:
            startupinfo = None
            creation_flags = 0

            if hasattr(subprocess, "STARTUPINFO"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            if hasattr(subprocess, "CREATE_NO_WINDOW"):
                creation_flags = subprocess.CREATE_NO_WINDOW

            process = subprocess.run(
                ["ipconfig", "/all"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                startupinfo=startupinfo,
                creationflags=creation_flags,
                timeout=10
            )

            try:
                output = process.stdout.decode("gbk")
            except UnicodeDecodeError:
                output = process.stdout.decode("utf-8", errors="ignore")

        except (
                subprocess.SubprocessError,
                OSError,
                UnicodeDecodeError
        ):
            return adapters

        current_adapter = None
        reading_dns = False
        reading_ipv6 = False

        for line in output.splitlines():

            # 识别网卡名称
            if line and not line.startswith(" ") and line.endswith(":"):
                current_adapter = line[:-1].strip()

                adapters[current_adapter] = {
                    "status": "已连接",
                    "mac": "无",
                    "ipv4": "未分配",
                    "ipv6_list": [],
                    "subnet": "无",
                    "gateway": "无",
                    "dns_list": [],
                    "dhcp": "未知",
                    "dhcp_server": "无"
                }

                reading_dns = False
                reading_ipv6 = False
                continue

            if not current_adapter:
                continue

            stripped = line.strip()

            if not stripped:
                reading_dns = False
                reading_ipv6 = False
                continue

            info = adapters[current_adapter]

            # DNS 可能存在多行
            if reading_dns and ":" not in stripped:
                match = re.search(
                    r"([0-9a-fA-F:.]+)",
                    stripped
                )
                if match:
                    info["dns_list"].append(match.group(1))
                continue

            # IPv6 可能存在多行
            if reading_ipv6 and ":" not in stripped:
                ipv6_val = re.sub(r"\(.*?\)", "", stripped).strip()
                if ipv6_val:
                    info["ipv6_list"].append(ipv6_val)
                continue

            reading_dns = False
            reading_ipv6 = False

            if ":" not in stripped:
                continue

            key, value = stripped.split(":", 1)

            key = key.replace(".", "").strip().lower()
            value = value.strip()

            if "媒体状态" in key or "media state" in key:
                info["status"] = value

            elif "物理地址" in key or "physical address" in key:
                info["mac"] = value

            elif "ipv4 地址" in key or "ipv4 address" in key:
                info["ipv4"] = re.sub(
                    r"\(.*?\)", "", value
                ).strip()

            elif "ipv6 地址" in key or "ipv6 address" in key or "本地链接 ipv6 地址" in key or "link-local ipv6 address" in key:
                ipv6_val = re.sub(r"\(.*?\)", "", value).strip()
                if ipv6_val and ipv6_val not in info["ipv6_list"]:
                    info["ipv6_list"].append(ipv6_val)
                reading_ipv6 = True

            elif "子网掩码" in key or "subnet mask" in key:
                info["subnet"] = value

            elif "默认网关" in key or "default gateway" in key:
                if value:
                    info["gateway"] = value

            elif "dns 服务器" in key or "dns servers" in key:
                if value:
                    info["dns_list"].append(value)
                reading_dns = True

            elif "dhcp 已启用" in key or "dhcp enabled" in key:
                info["dhcp"] = value

            elif "dhcp 服务器" in key or "dhcp server" in key:
                if value:
                    info["dhcp_server"] = value

        for info in adapters.values():
            info["dns"] = (
                ", ".join(info["dns_list"])
                if info["dns_list"] else "无"
            )
            info["ipv6"] = (
                ", ".join(info["ipv6_list"])
                if info["ipv6_list"] else "无"
            )
            del info["dns_list"]
            del info["ipv6_list"]

        return adapters

    @staticmethod
    def get_public_info():
        apis = [
            (
                "https://ipinfo.io/json",
                "ip",
                ["city", "region", "country", "org"]
            ),
            (
                "https://ip-api.com/json/?lang=zh-CN",
                "query",
                ["country", "regionName", "city", "isp"]
            ),
            (
                "https://api.ipify.org?format=json",
                "ip",
                []
            )
        ]

        for url, ip_key, location_keys in apis:
            try:
                request = urllib.request.Request(
                    url,
                    headers={"User-Agent": "Mozilla/5.0"}
                )

                with urllib.request.urlopen(
                        request, timeout=5
                ) as response:
                    data = json.loads(
                        response.read().decode("utf-8")
                    )

                if ip_key in data:
                    ip = str(data[ip_key])

                    location_parts = [
                        str(data[key])
                        for key in location_keys
                        if data.get(key)
                    ]

                    location = (
                        " / ".join(location_parts)
                        if location_parts
                        else "已获取 IP，无归属地详情"
                    )

                    return ip, location

            except (
                    urllib.error.URLError,
                    TimeoutError,
                    OSError,
                    json.JSONDecodeError,
                    UnicodeDecodeError
            ):
                continue

        return "获取失败（请检查外网连接）", "未知"


def create_field(name, value_widget):
    container = QWidget()

    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(7)

    name_label = QLabel(name)
    name_label.setStyleSheet("""
        font-size: 12px;
        color: #8992a2;
        border: none;
    """)

    layout.addWidget(name_label)
    layout.addWidget(value_widget)

    return container


class OverviewPage(QWidget):

    def __init__(self):
        super().__init__()

        self.copy_public_button = None
        self.copy_adapter_button = None
        self.hostname_value = None
        self.field_values = None
        self.field_labels = None
        self.adapter_combo = None
        self.public_location_value = None
        self.public_ip_value = None
        self.copy_button = None
        self.refresh_button = None
        self.status_label = None
        self.adapters_data = {}
        self.worker = None

        self.setup_ui()
        self.refresh_all()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 22, 25, 22)
        main_layout.setSpacing(18)

        # 页面标题
        title = QLabel("网络与系统总览")
        title.setStyleSheet("""
            font-size: 24px;
            font-weight: bold;
            color: #202938;
        """)

        subtitle = QLabel("查看公网出口、本机网络适配器及网络配置")
        subtitle.setStyleSheet("""
            font-size: 13px;
            color: #8992a2;
        """)

        main_layout.addWidget(title)
        main_layout.addWidget(subtitle)

        # 顶部操作栏
        action_layout = QHBoxLayout()

        self.status_label = QLabel("等待获取网络信息")
        self.status_label.setStyleSheet("""
            color: #8992a2;
            font-size: 12px;
        """)

        self.copy_button = QPushButton("一键复制报告")
        self.refresh_button = QPushButton("刷新全部信息")

        self.copy_button.clicked.connect(self.copy_report)
        self.refresh_button.clicked.connect(self.refresh_all)

        self.refresh_button.setStyleSheet(self.primary_button_style())
        self.copy_button.setStyleSheet(self.secondary_button_style())

        action_layout.addWidget(self.status_label)
        action_layout.addStretch()
        action_layout.addWidget(self.copy_button)
        action_layout.addWidget(self.refresh_button)

        main_layout.addLayout(action_layout)

        # 主体左右布局
        content_layout = QHBoxLayout()
        content_layout.setSpacing(16)

        left_layout = QVBoxLayout()
        left_layout.setSpacing(16)

        right_layout = QVBoxLayout()
        right_layout.setSpacing(16)

        # 公网信息卡片
        public_card = self.create_card()
        public_layout = QVBoxLayout(public_card)
        public_layout.setContentsMargins(20, 18, 20, 18)
        public_layout.setSpacing(15)

        public_header = QHBoxLayout()
        public_title = QLabel("🌐  公网出口信息")
        public_title.setStyleSheet(self.section_title_style())

        self.copy_public_button = self.create_small_copy_button(
            "复制公网", self.copy_public_info
        )

        public_header.addWidget(public_title)
        public_header.addStretch()
        public_header.addWidget(self.copy_public_button)
        public_layout.addLayout(public_header)

        self.public_ip_value = self.create_value_label(19)
        self.public_location_value = self.create_value_label(13)

        public_layout.addWidget(
            create_field("公网 IP 地址", self.public_ip_value)
        )
        public_layout.addWidget(
            create_field("归属地 / ISP", self.public_location_value)
        )

        left_layout.addWidget(public_card)

        # 网卡配置卡片
        adapter_card = self.create_card()
        adapter_layout = QVBoxLayout(adapter_card)
        adapter_layout.setContentsMargins(20, 18, 20, 18)
        adapter_layout.setSpacing(15)

        adapter_header = QHBoxLayout()
        adapter_title = QLabel("🔌  本机网络适配器")
        adapter_title.setStyleSheet(self.section_title_style())

        self.copy_adapter_button = self.create_small_copy_button(
            "复制网卡", self.copy_adapter_info
        )

        adapter_header.addWidget(adapter_title)
        adapter_header.addStretch()
        adapter_header.addWidget(self.copy_adapter_button)
        adapter_layout.addLayout(adapter_header)

        # 下拉框外层容器，负责绘制边框
        combo_container = QFrame()
        combo_container.setFixedHeight(38)
        combo_container.setStyleSheet("""
            QFrame {
                background-color: #f7f9fc;
                border: 1px solid #e5e8ef;
                border-radius: 6px;
            }
        """)

        # 外层布局：四周留出 4px
        combo_layout = QHBoxLayout(combo_container)
        combo_layout.setContentsMargins(4, 4, 4, 4)
        combo_layout.setSpacing(0)

        # 网卡下拉框
        self.adapter_combo = QComboBox()
        self.adapter_combo.setMinimumHeight(26)

        self.adapter_combo.currentTextChanged.connect(
            self.on_adapter_change
        )

        # 保留 Qt 原生箭头，不自定义 drop-down
        self.adapter_combo.setStyleSheet("""
            QComboBox {
                background: transparent;
                border: none;
                padding: 2px 6px;
                color: #273449;
                font-size: 13px;
            }
        """)

        combo_layout.addWidget(self.adapter_combo)
        adapter_layout.addWidget(combo_container)

        # 网卡信息双列布局
        grid = QGridLayout()
        grid.setHorizontalSpacing(22)
        grid.setVerticalSpacing(17)

        self.field_labels = {
            "active_ip": "活跃内网 IP",
            "status": "网卡状态",
            "mac": "物理地址",
            "ipv4": "IPv4 地址",
            "ipv6": "IPv6 地址",
            "subnet": "子网掩码",
            "gateway": "默认网关",
            "dns": "DNS 服务器",
            "dhcp": "DHCP 状态",
            "dhcp_server": "DHCP 服务器"
        }

        self.field_values = {}

        fields = [
            ("active_ip", 0, 0),
            ("status", 0, 1),
            ("mac", 1, 0),
            ("ipv4", 1, 1),
            ("ipv6", 2, 0),
            ("subnet", 2, 1),
            ("gateway", 3, 0),
            ("dns", 3, 1),
            ("dhcp", 4, 0),
            ("dhcp_server", 4, 1)
        ]

        for key, row, column in fields:
            value = self.create_value_label(12)
            self.field_values[key] = value

            grid.addWidget(
                create_field(
                    self.field_labels[key],
                    value
                ),
                row,
                column
            )

        adapter_layout.addLayout(grid)
        left_layout.addWidget(adapter_card)
        left_layout.addStretch()

        # 右侧网络状态说明：无边框样式
        tip_widget = QWidget()

        tip_layout = QVBoxLayout(tip_widget)
        tip_layout.setContentsMargins(4, 8, 4, 8)
        tip_layout.setSpacing(16)

        tip_title = QLabel("📡  网络状态说明")
        tip_title.setStyleSheet("""
            QLabel {
                font-size: 15px;
                font-weight: bold;
                color: #273449;
                border: none;
                background: transparent;
            }
        """)

        tip_layout.addWidget(tip_title)

        tips = [
            ("公网 IP", "当前网络对外访问时使用的出口 IP"),
            ("活跃内网 IP", "系统当前选择的网络出口地址"),
            ("默认网关", "本机访问其他网络时使用的下一跳地址"),
            ("DNS", "负责将域名解析为 IP 地址的服务器"),
            ("DHCP", "用于自动分配 IP 等网络参数")
        ]

        for name, description in tips:
            item_layout = QHBoxLayout()
            item_layout.setSpacing(10)

            # 蓝色圆点
            dot = QLabel("●")
            dot.setFixedWidth(10)
            dot.setStyleSheet("""
                color: #3b82f6;
                font-size: 9px;
                border: none;
                background: transparent;
            """)

            # 说明文字：上下两段文本之间添加边距
            text_box = QWidget()
            text_box_layout = QVBoxLayout(text_box)
            text_box_layout.setContentsMargins(0, 0, 0, 0)
            text_box_layout.setSpacing(6)

            name_label = QLabel(name)
            name_label.setWordWrap(True)
            name_label.setStyleSheet("""
                QLabel {
                    color: #273449;
                    font-size: 12px;
                    font-weight: 600;
                    border: none;
                    background: transparent;
                }
            """)

            desc_label = QLabel(description)
            desc_label.setWordWrap(True)
            desc_label.setStyleSheet("""
                QLabel {
                    color: #8992a2;
                    font-size: 12px;
                    border: none;
                    background: transparent;
                }
            """)

            text_box_layout.addWidget(name_label)
            text_box_layout.addWidget(desc_label)

            item_layout.addWidget(dot, 0, Qt.AlignmentFlag.AlignCenter)
            item_layout.addWidget(text_box, 1)

            tip_layout.addLayout(item_layout)

        right_layout.addWidget(tip_widget)

        # 当前计算机信息
        computer_card = self.create_card()
        computer_layout = QVBoxLayout(computer_card)
        computer_layout.setContentsMargins(20, 18, 20, 18)
        computer_layout.setSpacing(12)

        computer_title = QLabel("💻  计算机信息")
        computer_title.setStyleSheet(self.section_title_style())
        computer_layout.addWidget(computer_title)

        self.hostname_value = self.create_value_label(13)
        computer_layout.addWidget(
            create_field("计算机名称", self.hostname_value)
        )

        right_layout.addWidget(computer_card)
        right_layout.addStretch()

        content_layout.addLayout(left_layout, 3)
        content_layout.addLayout(right_layout, 2)

        main_layout.addLayout(content_layout, 1)

    # 创建卡片
    @staticmethod
    def create_card():
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #e5e8ef;
                border-radius: 10px;
            }
        """)
        return card

    # 创建卡片右上角小复制按钮
    @staticmethod
    def create_small_copy_button(text, callback):
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(callback)
        button.setStyleSheet("""
            QPushButton {
                background-color: #f7f9fc;
                color: #475569;
                border: 1px solid #e5e8ef;
                border-radius: 5px;
                padding: 4px 10px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #eef2f7;
            }
        """)
        return button

    # 创建标题样式
    @staticmethod
    def section_title_style():
        return """
            font-size: 15px;
            font-weight: bold;
            color: #273449;
            border: none;
        """

    # 创建信息值控件
    @staticmethod
    def create_value_label(font_size=13):
        label = QLabel("--")
        label.setWordWrap(True)
        label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        label.setStyleSheet(f"""
            font-size: {font_size}px;
            font-weight: bold;
            color: #273449;
            border: none;
        """)
        return label

    # 创建按钮样式
    @staticmethod
    def primary_button_style():
        return """
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #2563eb;
            }
            QPushButton:disabled {
                background-color: #aabbd5;
            }
        """

    @staticmethod
    def secondary_button_style():
        return """
            QPushButton {
                background-color: white;
                color: #475569;
                border: 1px solid #dce2eb;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #f1f5f9;
            }
        """

    # 刷新全部信息
    def refresh_all(self):
        if self.worker and self.worker.isRunning():
            return

        self.refresh_button.setEnabled(False)
        self.refresh_button.setText("正在刷新...")
        self.status_label.setText("正在获取网络信息...")

        self.worker = NetworkWorker()
        self.worker.result_ready.connect(self.update_ui)
        self.worker.finished.connect(self.on_refresh_finished)
        self.worker.start()

    # 后台任务完成后更新界面
    def update_ui(self, result):
        self.adapters_data = result["adapters"]

        self.public_ip_value.setText(result["public_ip"])
        self.public_location_value.setText(
            result["public_location"]
        )

        self.field_values["active_ip"].setText(
            result["active_ip"]
        )

        self.hostname_value.setText(socket.gethostname())

        current_selection = self.adapter_combo.currentText()

        self.adapter_combo.blockSignals(True)
        self.adapter_combo.clear()
        self.adapter_combo.addItems(list(self.adapters_data.keys()))

        # 优先选择包含当前活跃 IP 的网卡
        selected_adapter = None

        for name, info in self.adapters_data.items():
            if (
                    result["active_ip"]
                    and result["active_ip"] in info["ipv4"]
            ):
                selected_adapter = name
                break

        if (
                selected_adapter is None
                and current_selection in self.adapters_data
        ):
            selected_adapter = current_selection

        if selected_adapter:
            self.adapter_combo.setCurrentText(selected_adapter)
        elif self.adapter_combo.count() > 0:
            self.adapter_combo.setCurrentIndex(0)

        self.adapter_combo.blockSignals(False)

        self.on_adapter_change()

        self.status_label.setText("网络信息已更新")

    # 切换网卡
    def on_adapter_change(self, name=None):
        selected = name or self.adapter_combo.currentText()
        info = self.adapters_data.get(selected)

        if not info:
            for key in (
                    "status", "mac", "ipv4", "ipv6", "subnet",
                    "gateway", "dns", "dhcp", "dhcp_server"
            ):
                self.field_values[key].setText("--")
            return

        for key in (
                "status", "mac", "ipv4", "ipv6", "subnet",
                "gateway", "dns", "dhcp", "dhcp_server"
        ):
            self.field_values[key].setText(
                info.get(key, "--")
            )

    # 刷新完成
    def on_refresh_finished(self):
        self.refresh_button.setEnabled(True)
        self.refresh_button.setText("刷新全部信息")

    # 复制公网出口信息
    def copy_public_info(self):
        lines = [
            "[公网出口信息]",
            f"公网 IP：{self.public_ip_value.text()}",
            f"归属地 / ISP：{self.public_location_value.text()}"
        ]

        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText("\n".join(lines))

        self.status_label.setText("公网出口信息已复制到剪贴板")

    # 复制当前选中网卡信息
    def copy_adapter_info(self):
        lines = [f"[本机网卡：{self.adapter_combo.currentText()}]"]
        for key, label in self.field_labels.items():
            lines.append(f"{label}：{self.field_values[key].text()}")

        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText("\n".join(lines))

        self.status_label.setText("当前网卡信息已复制到剪贴板")

    # 一键复制报告
    def copy_report(self):
        lines = [
            "========== 网络信息报告 ==========",
            "",
            "[公网出口信息]",
            f"公网 IP：{self.public_ip_value.text()}",
            f"归属地 / ISP：{self.public_location_value.text()}",
            "",
            f"[本机网卡：{self.adapter_combo.currentText()}]",
        ]

        for key, label in self.field_labels.items():
            lines.append(
                f"{label}：{self.field_values[key].text()}"
            )

        lines.extend([
            "",
            "[计算机信息]",
            f"计算机名称：{self.hostname_value.text()}"
        ])

        report = "\n".join(lines)

        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(report)

        self.status_label.setText("网络报告已复制到剪贴板")
