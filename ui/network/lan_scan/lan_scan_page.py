import ipaddress
import platform
import re
import socket
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import psutil
from PySide6.QtCore import (
    Qt,
    QThread,
    Signal,
    QTimer,
    QPropertyAnimation,
    QEasingCurve
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QFrame,
    QPushButton,
    QComboBox,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView
)


# 获取本机可用网卡
def get_network_interfaces():
    interfaces = []

    addresses = psutil.net_if_addrs()
    stats = psutil.net_if_stats()

    for name, address_list in addresses.items():

        interface_stats = stats.get(name)

        if not interface_stats or not interface_stats.isup:
            continue

        for address in address_list:

            if address.family != socket.AF_INET:
                continue

            ip = address.address
            mask = address.netmask

            if not ip or not mask:
                continue

            if ip.startswith("127.") or ip.startswith("169.254."):
                continue

            try:
                network = ipaddress.ip_network(
                    f"{ip}/{mask}",
                    strict=False
                )
            except ValueError:
                continue

            interfaces.append({
                "name": name,
                "ip": ip,
                "mask": mask,
                "network": str(network)
            })

    return interfaces


# 网卡刷新工作线程
class InterfaceRefreshWorker(QThread):
    refresh_finished = Signal(list, str)

    def run(self):

        try:
            interfaces = get_network_interfaces()

            self.refresh_finished.emit(
                interfaces,
                ""
            )

        except Exception as e:

            self.refresh_finished.emit(
                [],
                str(e)
            )


# 扫描工作线程
class LanScanWorker(QThread):
    progress_changed = Signal(int, int)
    device_found = Signal(dict)
    scan_finished = Signal(int, bool)

    def __init__(self, network, local_ip):
        super().__init__()

        self.network = ipaddress.ip_network(network)
        self.local_ip = local_ip

        self.stop_event = threading.Event()

    # 停止扫描
    def stop(self):

        self.stop_event.set()

    # Ping 单个 IP
    @staticmethod
    def ping_host(ip):

        system = platform.system().lower()

        if system == "windows":
            command = [
                "ping",
                "-n", "1",
                "-w", "700",
                ip
            ]
        else:
            command = [
                "ping",
                "-c", "1",
                "-W", "1",
                ip
            ]

        try:
            result = subprocess.run(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
                creationflags=(
                    subprocess.CREATE_NO_WINDOW
                    if system == "windows" else 0
                )
            )

            return result.returncode == 0

        except (subprocess.SubprocessError, OSError):
            return False

    # 获取 ARP 缓存
    @staticmethod
    def get_arp_table():

        arp_table = {}

        try:
            result = subprocess.run(
                ["arp", "-a"],
                capture_output=True,
                text=True,
                encoding="gbk",
                errors="ignore",
                timeout=5
            )

            pattern = re.compile(
                r"(\d+\.\d+\.\d+\.\d+)\s+"
                r"([0-9a-fA-F-]{17})"
            )

            for line in result.stdout.splitlines():

                match = pattern.search(line)

                if match:
                    ip = match.group(1)
                    mac = match.group(2).replace("-", ":").upper()

                    arp_table[ip] = mac

        except (subprocess.SubprocessError, OSError):
            pass

        return arp_table

    # 执行扫描
    def run(self):

        hosts = list(self.network.hosts())

        total = len(hosts)

        # 扫描网段内所有可用地址
        online_ips = []

        completed = 0

        # 本机加入扫描结果
        online_ips.append(self.local_ip)

        self.device_found.emit({
            "ip": self.local_ip,
            "mac": "--",
            "name": "本机",
            "status": "本机"
        })

        self.progress_changed.emit(0, total)

        # 并发扫描
        with ThreadPoolExecutor(max_workers=64) as executor:

            futures = {}

            for host in hosts:

                ip = str(host)

                if ip == self.local_ip:
                    completed += 1
                    continue

                if self.stop_event.is_set():
                    break

                future = executor.submit(
                    self.ping_host,
                    ip
                )

                futures[future] = ip

            for future in as_completed(futures):

                if self.stop_event.is_set():
                    break

                ip = futures[future]

                try:
                    online = future.result()
                except (RuntimeError, OSError):
                    online = False

                completed += 1

                if online:
                    online_ips.append(ip)

                self.progress_changed.emit(
                    completed,
                    total
                )

        # 获取 ARP 缓存
        arp_table = self.get_arp_table()

        # 发送扫描结果
        online_count = 1

        for ip in sorted(
                set(online_ips),
                key=lambda value: ipaddress.ip_address(value)
        ):

            if self.stop_event.is_set():
                break

            if ip == self.local_ip:
                continue

            mac = arp_table.get(ip, "--")

            self.device_found.emit({
                "ip": ip,
                "mac": mac,
                "name": "未知设备",
                "status": "在线"
            })

            online_count += 1

        self.scan_finished.emit(
            online_count,
            self.stop_event.is_set()
        )


class LanScanPage(QWidget):
    # 网卡刷新动画时长
    REFRESH_MIN_DURATION = 700

    def __init__(self):
        super().__init__()

        self.refresh_progress_bar = None
        self.refresh_animation = None

        self.device_table = None
        self.network_info_label = None
        self.device_count_label = None
        self.total_label = None
        self.online_label = None
        self.status_label = None
        self.progress_bar = None
        self.stop_button = None
        self.scan_button = None
        self.clear_button = None
        self.interface_combo = None
        self.refresh_interface_button = None
        self.refresh_status_label = None

        self.worker = None
        self.interface_worker = None

        self.interfaces = []

        # 网卡刷新相关状态
        self.refresh_start_time = 0
        self.pending_interfaces = []
        self.pending_refresh_error = ""

        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                color: #263445;
                font-family: "Microsoft YaHei";
                border: none;
            }

            QLabel {
                background: transparent;
                border: none;
            }
        """)

        self.setup_ui()
        self.load_interfaces()

    # 初始化界面
    def setup_ui(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 22, 25, 20)
        layout.setSpacing(12)

        # 标题区域
        header_layout = QHBoxLayout()

        title_layout = QVBoxLayout()
        title_layout.setSpacing(5)

        title = QLabel("局域网设备扫描")
        title.setStyleSheet("""
            font-size: 23px;
            font-weight: bold;
            color: #1e293b;
        """)

        title_layout.addWidget(title)

        header_layout.addLayout(title_layout)
        header_layout.addStretch()

        layout.addLayout(header_layout)

        # 网卡选择卡片
        network_card = self.create_card()

        network_layout = QVBoxLayout(network_card)
        network_layout.setContentsMargins(18, 15, 18, 15)
        network_layout.setSpacing(12)

        network_title = QLabel("扫描设置")
        network_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        network_layout.addWidget(network_title)

        setting_layout = QGridLayout()
        setting_layout.setHorizontalSpacing(12)
        setting_layout.setVerticalSpacing(10)

        interface_label = QLabel("网络适配器")
        interface_label.setStyleSheet("""
            font-size: 12px;
            color: #64748b;
        """)

        self.interface_combo = QComboBox()
        self.interface_combo.setMinimumHeight(36)

        self.interface_combo.setStyleSheet("""
            QComboBox {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 5px 10px;
                color: #334155;
                font-size: 12px;
            }

            QComboBox:hover {
                border-color: #93c5fd;
            }

            QComboBox::drop-down {
                border: none;
                width: 25px;
            }
        """)

        # 网卡切换信号只连接一次
        self.interface_combo.currentIndexChanged.connect(
            self.update_network_info
        )

        self.refresh_interface_button = QPushButton("刷新网卡")
        self.refresh_interface_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.refresh_interface_button.setFixedSize(85, 36)

        self.refresh_interface_button.setStyleSheet("""
            QPushButton {
                background-color: white;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                color: #475569;
                font-size: 12px;
            }

            QPushButton:hover {
                background-color: #f1f5f9;
                color: #2563eb;
            }

            QPushButton:disabled {
                color: #94a3b8;
                background-color: #f8fafc;
            }
        """)

        self.refresh_interface_button.clicked.connect(
            self.load_interfaces
        )

        setting_layout.addWidget(interface_label, 0, 0)
        setting_layout.addWidget(self.interface_combo, 0, 1)
        setting_layout.addWidget(
            self.refresh_interface_button, 0, 2
        )

        network_layout.addLayout(setting_layout)

        # 当前网络信息
        self.network_info_label = QLabel("等待选择网络适配器")
        self.network_info_label.setStyleSheet("""
            font-size: 12px;
            color: #64748b;
        """)

        network_layout.addWidget(self.network_info_label)

        # 网卡刷新状态
        refresh_status_layout = QHBoxLayout()
        refresh_status_layout.setSpacing(8)

        self.refresh_status_label = QLabel("网卡信息会自动加载")
        self.refresh_status_label.setStyleSheet("""
            font-size: 11px;
            color: #94a3b8;
        """)

        self.refresh_progress_bar = QProgressBar()
        self.refresh_progress_bar.setRange(0, 100)
        self.refresh_progress_bar.setValue(0)
        self.refresh_progress_bar.setTextVisible(False)
        self.refresh_progress_bar.setFixedSize(100, 5)

        self.refresh_progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #edf1f5;
                border: none;
                border-radius: 2px;
            }

            QProgressBar::chunk {
                background-color: #3b82f6;
                border-radius: 2px;
            }
        """)

        self.refresh_progress_bar.hide()

        # 固定长度、单次填充动画
        self.refresh_animation = QPropertyAnimation(
            self.refresh_progress_bar,
            b"value",
            self
        )

        self.refresh_animation.setDuration(
            self.REFRESH_MIN_DURATION
        )

        self.refresh_animation.setStartValue(0)
        self.refresh_animation.setEndValue(100)

        self.refresh_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        refresh_status_layout.addWidget(self.refresh_status_label)
        refresh_status_layout.addWidget(self.refresh_progress_bar)
        refresh_status_layout.addStretch()

        network_layout.addLayout(refresh_status_layout)

        # 扫描按钮
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)

        self.scan_button = QPushButton("🔍  开始扫描")
        self.scan_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.scan_button.setFixedSize(125, 36)

        self.scan_button.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 12px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #1d4ed8;
            }

            QPushButton:disabled {
                background-color: #94a3b8;
            }
        """)

        self.scan_button.clicked.connect(self.start_scan)

        self.stop_button = QPushButton("停止扫描")
        self.stop_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.stop_button.setFixedSize(95, 36)
        self.stop_button.setEnabled(False)

        self.stop_button.setStyleSheet("""
            QPushButton {
                background-color: white;
                color: #ef4444;
                border: 1px solid #fecaca;
                border-radius: 6px;
                font-size: 12px;
            }

            QPushButton:hover {
                background-color: #fef2f2;
            }

            QPushButton:disabled {
                color: #94a3b8;
                border-color: #e2e8f0;
            }
        """)

        self.stop_button.clicked.connect(self.stop_scan)

        # 清空结果按钮
        self.clear_button = QPushButton("🧹 清空结果")
        self.clear_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.clear_button.setFixedSize(105, 36)

        self.clear_button.setStyleSheet("""
            QPushButton {
                background-color: white;
                color: #64748b;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                font-size: 12px;
            }

            QPushButton:hover {
                background-color: #f1f5f9;
                color: #2563eb;
            }

            QPushButton:disabled {
                color: #cbd5e1;
                background-color: #f8fafc;
            }
        """)

        self.clear_button.clicked.connect(
            self.clear_results
        )

        button_layout.addWidget(self.scan_button)
        button_layout.addWidget(self.stop_button)
        button_layout.addWidget(self.clear_button)
        button_layout.addStretch()

        network_layout.addLayout(button_layout)

        layout.addWidget(network_card)

        # 扫描状态卡片
        status_card = self.create_card()

        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(18, 14, 18, 14)
        status_layout.setSpacing(10)

        status_header = QHBoxLayout()

        status_title = QLabel("扫描状态")
        status_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        self.status_label = QLabel("等待开始扫描")
        self.status_label.setStyleSheet("""
            color: #64748b;
            font-size: 12px;
        """)

        status_header.addWidget(status_title)
        status_header.addStretch()
        status_header.addWidget(self.status_label)

        status_layout.addLayout(status_header)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(8)

        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #edf1f5;
                border: none;
                border-radius: 4px;
            }

            QProgressBar::chunk {
                background-color: #3b82f6;
                border-radius: 4px;
            }
        """)

        status_layout.addWidget(self.progress_bar)

        # 统计信息
        statistics_layout = QHBoxLayout()
        statistics_layout.setSpacing(12)

        self.total_label = self.create_stat_item(
            "扫描地址", "0"
        )

        self.online_label = self.create_stat_item(
            "在线设备", "0"
        )

        statistics_layout.addWidget(self.total_label)
        statistics_layout.addWidget(self.online_label)

        status_layout.addLayout(statistics_layout)

        layout.addWidget(status_card)

        # 设备列表卡片
        device_card = self.create_card()

        device_layout = QVBoxLayout(device_card)
        device_layout.setContentsMargins(18, 14, 18, 14)
        device_layout.setSpacing(12)

        device_header = QHBoxLayout()

        device_title = QLabel("设备列表")
        device_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        self.device_count_label = QLabel("0 台设备")
        self.device_count_label.setStyleSheet("""
            font-size: 12px;
            color: #94a3b8;
        """)

        device_header.addWidget(device_title)
        device_header.addStretch()
        device_header.addWidget(self.device_count_label)

        device_layout.addLayout(device_header)

        self.device_table = QTableWidget()
        self.device_table.setColumnCount(4)

        self.device_table.setHorizontalHeaderLabels([
            "IP 地址",
            "MAC 地址",
            "设备名称",
            "状态"
        ])

        self.device_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.device_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.device_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )

        self.device_table.verticalHeader().setVisible(False)

        self.device_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.device_table.setAlternatingRowColors(True)

        self.device_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                alternate-background-color: #f8fafc;
                border: none;
                gridline-color: #edf1f5;
                color: #334155;
                font-size: 12px;
                selection-background-color: #eff6ff;
                selection-color: #1d4ed8;
            }

            QHeaderView::section {
                background-color: #f8fafc;
                color: #64748b;
                border: none;
                border-bottom: 1px solid #e8edf3;
                padding: 9px;
                font-size: 12px;
                font-weight: bold;
            }
        """)

        self.device_table.setMinimumHeight(240)

        device_layout.addWidget(self.device_table)

        layout.addWidget(device_card, 1)

    # 创建白色卡片
    @staticmethod
    def create_card():

        card = QFrame()
        card.setObjectName("lanCard")

        card.setStyleSheet("""
            QFrame#lanCard {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }
        """)

        return card

    # 创建统计项
    @staticmethod
    def create_stat_item(title, value):

        container = QWidget()

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("""
            color: #94a3b8;
            font-size: 11px;
        """)

        value_label = QLabel(value)
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_label.setStyleSheet("""
            color: #263445;
            font-size: 20px;
            font-weight: bold;
        """)

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        container.value_label = value_label

        return container

    # 加载网卡：后台线程执行
    def load_interfaces(self):

        # 防止重复启动刷新线程
        if self.interface_worker and self.interface_worker.isRunning():
            return

        # 记录刷新开始时间
        self.refresh_start_time = time.monotonic()

        # 清空上一次暂存结果
        self.pending_interfaces = []
        self.pending_refresh_error = ""

        # 禁用操作按钮
        self.refresh_interface_button.setEnabled(False)
        self.interface_combo.setEnabled(False)

        # 修改按钮文字
        self.refresh_interface_button.setText("刷新中...")

        # 显示刷新状态
        self.refresh_status_label.setText("正在刷新网卡...")
        self.refresh_status_label.setStyleSheet("""
            font-size: 11px;
            color: #2563eb;
        """)

        # 启动单次进度动画
        self.refresh_animation.stop()
        self.refresh_progress_bar.setValue(0)
        self.refresh_progress_bar.show()
        self.refresh_animation.start()

        # 创建刷新线程
        self.interface_worker = InterfaceRefreshWorker()

        self.interface_worker.refresh_finished.connect(
            self.on_interfaces_refreshed
        )

        self.interface_worker.finished.connect(
            self.on_interface_worker_finished
        )

        self.interface_worker.finished.connect(
            self.interface_worker.deleteLater
        )

        self.interface_worker.start()

    # 暂存网卡刷新结果
    def on_interfaces_refreshed(self, interfaces, error):

        self.pending_interfaces = interfaces
        self.pending_refresh_error = error

    # 网卡刷新线程结束
    def on_interface_worker_finished(self):

        # 计算已经消耗的时间
        elapsed = (
                          time.monotonic() - self.refresh_start_time
                  ) * 1000

        # 保证进度动画至少运行指定时间
        remaining = max(
            0,
            int(self.REFRESH_MIN_DURATION - elapsed)
        )

        self.interface_worker = None

        # 延迟完成刷新
        QTimer.singleShot(
            remaining,
            self.finish_interface_refresh
        )

    # 刷新完成，更新界面
    def finish_interface_refresh(self):

        self.interfaces = self.pending_interfaces

        self.interface_combo.clear()

        error = self.pending_refresh_error

        if error:

            self.network_info_label.setText(
                "网卡信息获取失败"
            )

            self.refresh_status_label.setText(
                f"刷新失败：{error}"
            )

            self.refresh_status_label.setStyleSheet("""
                font-size: 11px;
                color: #ef4444;
            """)

        else:

            for interface in self.interfaces:
                text = (
                    f"{interface['name']}  "
                    f"({interface['ip']})"
                )

                self.interface_combo.addItem(
                    text,
                    interface
                )

            if self.interfaces:

                self.interface_combo.setCurrentIndex(0)

                self.update_network_info()

                self.refresh_status_label.setText(
                    f"刷新完成 🟢 共发现 {len(self.interfaces)} 个可用网卡"
                )

                self.refresh_status_label.setStyleSheet("""
                    font-size: 11px;
                    color: #16a34a;
                """)

            else:

                self.network_info_label.setText(
                    "没有发现可用的 IPv4 网络适配器"
                )

                self.refresh_status_label.setText(
                    "刷新完成 🟢 没有发现可用网卡"
                )

                self.refresh_status_label.setStyleSheet("""
                    font-size: 11px;
                    color: #d97706;
                """)

        # 停止动画
        self.refresh_animation.stop()

        # 隐藏进度条
        self.refresh_progress_bar.hide()

        # 恢复操作按钮
        self.refresh_interface_button.setEnabled(True)
        self.refresh_interface_button.setText("刷新网卡")

        self.interface_combo.setEnabled(True)

        # 清空暂存数据
        self.pending_interfaces = []
        self.pending_refresh_error = ""

    # 更新网络信息
    def update_network_info(self):

        interface = self.interface_combo.currentData()

        if not interface:
            return

        self.network_info_label.setText(
            f"本机 IP：{interface['ip']}    "
            f"子网掩码：{interface['mask']}    "
            f"扫描网段：{interface['network']}"
        )

    # 开始扫描
    def start_scan(self):

        interface = self.interface_combo.currentData()

        if not interface:
            self.status_label.setText("没有可用的网络适配器")
            return

        network = ipaddress.ip_network(
            interface["network"],
            strict=False
        )

        if network.num_addresses > 1024:
            self.status_label.setText(
                "当前网段过大，请选择更小的网络网段"
            )
            return

        self.device_table.setRowCount(0)

        self.progress_bar.setValue(0)

        self.total_label.value_label.setText(
            str(network.num_addresses - 2)
        )

        self.online_label.value_label.setText("0")

        self.device_count_label.setText("0 台设备")

        self.status_label.setText("正在扫描...")

        self.scan_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.interface_combo.setEnabled(False)

        self.worker = LanScanWorker(
            interface["network"],
            interface["ip"]
        )

        self.worker.progress_changed.connect(
            self.update_progress
        )

        self.worker.device_found.connect(
            self.add_device
        )

        self.worker.scan_finished.connect(
            self.scan_finished
        )

        self.worker.start()

    # 更新进度
    def update_progress(self, current, total):

        if total <= 0:
            return

        percent = int(current / total * 100)

        self.progress_bar.setValue(percent)

        self.status_label.setText(
            f"正在扫描 {current}/{total}"
        )

    # 添加设备
    def add_device(self, device):

        row = self.device_table.rowCount()

        self.device_table.insertRow(row)

        values = [
            device["ip"],
            device["mac"],
            device["name"],
            device["status"]
        ]

        for column, value in enumerate(values):

            item = QTableWidgetItem(value)

            item.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            if column == 3:
                item.setForeground(Qt.GlobalColor.darkGreen)

            self.device_table.setItem(
                row,
                column,
                item
            )

        count = self.device_table.rowCount()

        self.online_label.value_label.setText(str(count))
        self.device_count_label.setText(f"{count} 台设备")

    # 清空扫描结果
    def clear_results(self):

        # 正在扫描时不允许清空
        if self.worker and self.worker.isRunning():
            self.status_label.setText(
                "请先停止扫描，再清空结果"
            )
            return

        # 清空设备列表
        self.device_table.setRowCount(0)

        # 清空进度条
        self.progress_bar.setValue(0)

        # 重置统计信息
        self.total_label.value_label.setText("0")
        self.online_label.value_label.setText("0")
        self.device_count_label.setText("0 台设备")

        # 更新状态
        self.status_label.setText("扫描结果已清空")

    # 停止扫描
    def stop_scan(self):

        if self.worker and self.worker.isRunning():
            self.worker.stop()

            self.stop_button.setEnabled(False)

            self.status_label.setText("正在停止扫描...")

    # 扫描结束
    def scan_finished(self, count, stopped):

        self.progress_bar.setValue(
            self.progress_bar.value() if stopped else 100
        )

        if stopped:
            self.status_label.setText("扫描已停止")
        else:
            self.status_label.setText("扫描完成")

        self.scan_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.interface_combo.setEnabled(True)

        self.online_label.value_label.setText(str(count))
        self.device_count_label.setText(f"{count} 台设备")

    # 页面销毁时停止线程
    def closeEvent(self, event):

        if self.refresh_animation:
            self.refresh_animation.stop()

        if self.interface_worker and self.interface_worker.isRunning():
            self.interface_worker.quit()
            self.interface_worker.wait()

        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()

        super().closeEvent(event)
