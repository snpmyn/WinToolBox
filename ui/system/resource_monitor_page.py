import psutil

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QFrame,
    QProgressBar,
    QScrollArea,
    QPushButton
)


def create_card():
    card = QFrame()

    # 设置专属对象名称，避免样式影响内部 QLabel
    card.setObjectName("resourceCard")

    card.setStyleSheet("""
        QFrame#resourceCard {
            background-color: white;
            border: 1px solid #e8edf3;
            border-radius: 10px;
        }
    """)

    return card


def create_info_label(text):
    label = QLabel(text)
    label.setStyleSheet("""
        font-size: 12px;
        color: #64748b;
        background: transparent;
        border: none;
    """)

    return label


class ResourceMonitorPage(QWidget):

    def __init__(self):
        super().__init__()

        self.refresh_button = None
        self.refresh_status_label = None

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

        self.cpu_progress = None
        self.memory_progress = None
        self.disk_progress = None

        self.cpu_usage_label = None
        self.cpu_detail_label = None

        self.memory_usage_label = None
        self.memory_detail_label = None

        self.disk_usage_label = None
        self.disk_detail_label = None

        self.cpu_core_value_label = None
        self.cpu_logical_value_label = None
        self.cpu_frequency_value_label = None

        self.disk_info_layout = None

        self.setup_ui()

        # CPU 第一次采样
        psutil.cpu_percent(interval=None)

        # 定时刷新
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_data)
        self.timer.start(1000)

        # 首次刷新
        self.refresh_data()

    # 初始化界面
    def setup_ui(self):

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 22, 25, 20)
        main_layout.setSpacing(12)

        # 标题区域
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(5)

        title_label = QLabel("资源监控")
        title_label.setStyleSheet("""
            font-size: 23px;
            font-weight: bold;
            color: #1e293b;
        """)

        subtitle_label = QLabel(
            "实时查看计算机 CPU、内存、磁盘运行状态"
        )
        subtitle_label.setStyleSheet("""
            font-size: 12px;
            color: #8793a3;
        """)

        title_layout.addWidget(title_label)
        title_layout.addWidget(subtitle_label)

        header_layout.addLayout(title_layout)
        header_layout.addStretch()

        # 刷新状态提示
        self.refresh_status_label = QLabel("")
        self.refresh_status_label.setAlignment(
            Qt.AlignmentFlag.AlignRight |
            Qt.AlignmentFlag.AlignVCenter
        )
        self.refresh_status_label.setMinimumWidth(130)
        self.refresh_status_label.setStyleSheet("""
            font-size: 12px;
            color: #2563eb;
            background: transparent;
            border: none;
        """)

        header_layout.addWidget(self.refresh_status_label)

        # 刷新按钮
        self.refresh_button = QPushButton("♻️ 刷新")
        self.refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_button.setFixedSize(90, 34)

        self.refresh_button.setStyleSheet("""
            QPushButton {
                background-color: white;
                color: #475569;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                font-size: 12px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #f1f5f9;
                color: #2563eb;
                border: 1px solid #bfdbfe;
            }

            QPushButton:pressed {
                background-color: #e2e8f0;
            }

            QPushButton:disabled {
                background-color: #f8fafc;
                color: #94a3b8;
                border: 1px solid #e2e8f0;
            }
        """)

        self.refresh_button.clicked.connect(self.manual_refresh)

        header_layout.addWidget(self.refresh_button)

        main_layout.addLayout(header_layout)

        # 滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)

        # 隐藏水平和垂直滚动条
        scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        content = QWidget()
        content.setStyleSheet("""
            background: transparent;
            border: none;
        """)

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 5, 5, 5)
        content_layout.setSpacing(12)

        # CPU、内存、磁盘卡片
        resource_layout = QGridLayout()
        resource_layout.setSpacing(12)

        resource_layout.setColumnStretch(0, 1)
        resource_layout.setColumnStretch(1, 1)
        resource_layout.setColumnStretch(2, 1)

        cpu_card = self.create_resource_card(
            "CPU",
            "处理器使用情况",
            "#3b82f6"
        )

        memory_card = self.create_resource_card(
            "内存",
            "系统内存使用情况",
            "#10b981"
        )

        disk_card = self.create_resource_card(
            "磁盘",
            "系统磁盘使用情况",
            "#f59e0b"
        )

        resource_layout.addWidget(cpu_card, 0, 0)
        resource_layout.addWidget(memory_card, 0, 1)
        resource_layout.addWidget(disk_card, 0, 2)

        content_layout.addLayout(resource_layout)

        # CPU 详细信息
        cpu_info_card = create_card()

        cpu_info_layout = QVBoxLayout(cpu_info_card)
        cpu_info_layout.setContentsMargins(18, 12, 18, 12)
        cpu_info_layout.setSpacing(10)

        cpu_info_title = QLabel("处理器信息")
        cpu_info_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        cpu_info_layout.addWidget(cpu_info_title)

        cpu_detail_layout = QHBoxLayout()
        cpu_detail_layout.setSpacing(20)

        # 物理核心数：名称灰色，数值单独设置颜色
        core_layout = QHBoxLayout()
        core_layout.setSpacing(4)

        core_name_label = create_info_label("物理核心数")
        self.cpu_core_value_label = QLabel("--")
        self.cpu_core_value_label.setStyleSheet("""
            font-size: 12px;
            color: #94a3b8;
            background: transparent;
            border: none;
        """)

        core_layout.addWidget(core_name_label)
        core_layout.addWidget(self.cpu_core_value_label)

        # 逻辑处理器：名称灰色，数值单独设置颜色
        logical_layout = QHBoxLayout()
        logical_layout.setSpacing(4)

        logical_name_label = create_info_label("逻辑处理器")
        self.cpu_logical_value_label = QLabel("--")
        self.cpu_logical_value_label.setStyleSheet("""
            font-size: 12px;
            color: #94a3b8;
            background: transparent;
            border: none;
        """)

        logical_layout.addWidget(logical_name_label)
        logical_layout.addWidget(self.cpu_logical_value_label)

        # 当前频率：名称灰色，数值单独设置颜色
        frequency_layout = QHBoxLayout()
        frequency_layout.setSpacing(4)

        frequency_name_label = create_info_label("当前频率")
        self.cpu_frequency_value_label = QLabel("--")
        self.cpu_frequency_value_label.setStyleSheet("""
            font-size: 12px;
            color: #94a3b8;
            background: transparent;
            border: none;
        """)

        frequency_layout.addWidget(frequency_name_label)
        frequency_layout.addWidget(self.cpu_frequency_value_label)

        cpu_detail_layout.addLayout(core_layout)
        cpu_detail_layout.addLayout(logical_layout)
        cpu_detail_layout.addLayout(frequency_layout)
        cpu_detail_layout.addStretch()

        cpu_info_layout.addLayout(cpu_detail_layout)

        content_layout.addWidget(cpu_info_card)

        # 磁盘分区信息
        disk_card_detail = create_card()

        disk_layout = QVBoxLayout(disk_card_detail)
        disk_layout.setContentsMargins(18, 12, 18, 12)
        disk_layout.setSpacing(10)

        disk_title = QLabel("磁盘分区")
        disk_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        disk_layout.addWidget(disk_title)

        self.disk_info_layout = QVBoxLayout()
        self.disk_info_layout.setSpacing(8)

        disk_layout.addLayout(self.disk_info_layout)

        content_layout.addWidget(disk_card_detail)

        # 弹性空间
        content_layout.addStretch(1)

        scroll_area.setWidget(content)
        main_layout.addWidget(scroll_area, 1)

    # 设置刷新状态
    def set_refresh_status(self, text, color):

        self.refresh_status_label.setText(text)

        self.refresh_status_label.setStyleSheet(f"""
            font-size: 12px;
            color: {color};
            background: transparent;
            border: none;
        """)

    # 设置右侧 CPU 数值颜色
    @staticmethod
    def set_cpu_value_style(label, status):

        colors = {
            "gray": "#94a3b8",
            "blue": "#2563eb",
            "red": "#ef4444"
        }

        color = colors.get(status, "#94a3b8")

        label.setStyleSheet(f"""
            font-size: 12px;
            color: {color};
            background: transparent;
            border: none;
        """)

    # 手动刷新
    def manual_refresh(self):

        if not self.refresh_button.isEnabled():
            return

        self.refresh_button.setEnabled(False)
        self.refresh_button.setText("刷新中...")

        # 显示刷新中提示
        self.set_refresh_status(
            "正在刷新...",
            "#2563eb"
        )

        # 让 Qt 立即处理界面更新，确保提示及时显示
        QApplication.processEvents()

        try:
            self.refresh_data()

            # 刷新完成
            self.set_refresh_status(
                "🟢 刷新完成",
                "#10b981"
            )

        except Exception as e:

            # 刷新失败
            self.set_refresh_status(
                "🔴 刷新失败",
                "#ef4444"
            )

            print(f"资源刷新失败：{e}")

        finally:

            self.refresh_button.setEnabled(True)
            self.refresh_button.setText("♻️ 刷新")

            # 1.5 秒后清除状态提示
            QTimer.singleShot(
                1500,
                lambda: self.refresh_status_label.setText("")
            )

    # 根据使用率获取状态颜色
    @staticmethod
    def get_usage_color(usage):

        if usage < 50:
            return "#10b981"
        elif usage < 70:
            return "#eab308"
        elif usage < 90:
            return "#f59e0b"
        else:
            return "#ef4444"

    # 更新资源卡片的颜色
    def update_resource_color(self, progress, usage_label, usage):

        color = self.get_usage_color(usage)

        usage_label.setStyleSheet(f"""
            font-size: 27px;
            font-weight: bold;
            color: {color};
        """)

        progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: #edf1f5;
                border: none;
                border-radius: 4px;
            }}

            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 4px;
            }}
        """)

    # 创建资源卡片
    def create_resource_card(self, title, subtitle, color):

        card = create_card()

        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 13)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
            color: #263445;
        """)

        subtitle_label = QLabel(subtitle)
        subtitle_label.setStyleSheet("""
            font-size: 11px;
            color: #94a3b8;
        """)

        usage_label = QLabel("0%")
        usage_label.setStyleSheet("""
            font-size: 27px;
            font-weight: bold;
            color: #263445;
        """)

        progress = QProgressBar()
        progress.setRange(0, 100)
        progress.setValue(0)
        progress.setTextVisible(False)
        progress.setFixedHeight(8)

        progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: #edf1f5;
                border: none;
                border-radius: 4px;
            }}

            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 4px;
            }}
        """)

        detail_label = QLabel("--")
        detail_label.setStyleSheet("""
            font-size: 11px;
            color: #8793a3;
        """)

        layout.addWidget(title_label)
        layout.addWidget(subtitle_label)
        layout.addSpacing(3)
        layout.addWidget(usage_label)
        layout.addWidget(progress)
        layout.addWidget(detail_label)

        if title == "CPU":
            self.cpu_usage_label = usage_label
            self.cpu_progress = progress
            self.cpu_detail_label = detail_label

        elif title == "内存":
            self.memory_usage_label = usage_label
            self.memory_progress = progress
            self.memory_detail_label = detail_label

        elif title == "磁盘":
            self.disk_usage_label = usage_label
            self.disk_progress = progress
            self.disk_detail_label = detail_label

        return card

    # 格式化容量
    @staticmethod
    def format_bytes(size):

        if size is None:
            return "--"

        units = ["B", "KB", "MB", "GB", "TB"]
        value = float(size)

        for unit in units:

            if value < 1024 or unit == "TB":
                return f"{value:.2f} {unit}"

            value /= 1024

        return "--"

    # 刷新资源数据
    def refresh_data(self):

        self.refresh_cpu()
        self.refresh_memory()
        self.refresh_disk()

    # 刷新 CPU
    def refresh_cpu(self):

        try:
            usage = psutil.cpu_percent(interval=None)

            self.cpu_usage_label.setText(f"{usage:.1f}%")
            self.cpu_progress.setValue(int(usage))

            # 根据 CPU 使用率动态调整颜色
            self.update_resource_color(
                self.cpu_progress,
                self.cpu_usage_label,
                usage
            )

            self.cpu_detail_label.setText(
                f"{psutil.cpu_count(logical=True) or 0} 个逻辑处理器"
            )

            # 物理核心数
            physical_count = psutil.cpu_count(logical=False)

            if physical_count is not None:
                self.cpu_core_value_label.setText(str(physical_count))
                self.set_cpu_value_style(
                    self.cpu_core_value_label,
                    "blue"
                )
            else:
                self.cpu_core_value_label.setText("暂不可用")
                self.set_cpu_value_style(
                    self.cpu_core_value_label,
                    "red"
                )

            # 逻辑处理器
            logical_count = psutil.cpu_count(logical=True)

            if logical_count is not None:
                self.cpu_logical_value_label.setText(str(logical_count))
                self.set_cpu_value_style(
                    self.cpu_logical_value_label,
                    "blue"
                )
            else:
                self.cpu_logical_value_label.setText("暂不可用")
                self.set_cpu_value_style(
                    self.cpu_logical_value_label,
                    "red"
                )

            # 当前频率
            frequency = psutil.cpu_freq()

            if frequency and frequency.current is not None:
                self.cpu_frequency_value_label.setText(
                    f"{frequency.current:.0f} MHz"
                )
                self.set_cpu_value_style(
                    self.cpu_frequency_value_label,
                    "blue"
                )
            else:
                self.cpu_frequency_value_label.setText("暂不可用")
                self.set_cpu_value_style(
                    self.cpu_frequency_value_label,
                    "red"
                )

        except (OSError, RuntimeError, ValueError):

            self.cpu_usage_label.setText("--")
            self.cpu_detail_label.setText("CPU 信息获取失败")

            # 只将右侧三个数值设置为红色
            self.cpu_core_value_label.setText("暂不可用")
            self.cpu_logical_value_label.setText("暂不可用")
            self.cpu_frequency_value_label.setText("暂不可用")

            self.set_cpu_value_style(
                self.cpu_core_value_label,
                "red"
            )
            self.set_cpu_value_style(
                self.cpu_logical_value_label,
                "red"
            )
            self.set_cpu_value_style(
                self.cpu_frequency_value_label,
                "red"
            )

    # 刷新内存
    def refresh_memory(self):

        try:
            memory = psutil.virtual_memory()

            usage = memory.percent

            self.memory_usage_label.setText(f"{usage:.1f}%")
            self.memory_progress.setValue(int(usage))

            # 根据内存使用率动态调整颜色
            self.update_resource_color(
                self.memory_progress,
                self.memory_usage_label,
                usage
            )

            self.memory_detail_label.setText(
                f"已用 {self.format_bytes(memory.used)} / "
                f"总计 {self.format_bytes(memory.total)}"
            )

        except (OSError, RuntimeError, ValueError):
            self.memory_usage_label.setText("--")
            self.memory_detail_label.setText("内存信息获取失败")

    # 刷新磁盘
    def refresh_disk(self):

        try:
            partitions = psutil.disk_partitions(all=False)

            disk_data = []

            for partition in partitions:

                try:
                    usage = psutil.disk_usage(partition.mountpoint)

                    disk_data.append({
                        "device": partition.device,
                        "mountpoint": partition.mountpoint,
                        "percent": usage.percent,
                        "used": usage.used,
                        "total": usage.total,
                        "free": usage.free
                    })

                except (PermissionError, OSError):
                    continue

            if not disk_data:
                self.disk_usage_label.setText("--")
                self.disk_detail_label.setText("没有可用的磁盘分区")
                self.disk_progress.setValue(0)

                self.update_disk_partition_list([])
                return

            # 以使用率最高的分区作为顶部概览
            main_disk = max(
                disk_data,
                key=lambda item: item["percent"]
            )

            usage = main_disk["percent"]

            self.disk_usage_label.setText(f"{usage:.1f}%")
            self.disk_progress.setValue(int(usage))

            # 根据磁盘使用率动态调整颜色
            self.update_resource_color(
                self.disk_progress,
                self.disk_usage_label,
                usage
            )

            self.disk_detail_label.setText(
                f"{main_disk['mountpoint']}  "
                f"已用 {self.format_bytes(main_disk['used'])} / "
                f"总计 {self.format_bytes(main_disk['total'])}"
            )

            self.update_disk_partition_list(disk_data)

        except (OSError, RuntimeError, ValueError):
            self.disk_usage_label.setText("--")
            self.disk_detail_label.setText("磁盘信息获取失败")

    # 更新磁盘分区列表
    def update_disk_partition_list(self, disk_data):

        while self.disk_info_layout.count():

            item = self.disk_info_layout.takeAt(0)
            widget = item.widget()

            if widget:
                widget.deleteLater()

        if not disk_data:
            label = create_info_label("暂无磁盘分区信息")
            self.disk_info_layout.addWidget(label)
            return

        for disk in disk_data:
            row = QVBoxLayout()
            row.setSpacing(4)

            title_layout = QHBoxLayout()

            name_label = QLabel(
                f"{disk['device']}  ({disk['mountpoint']})"
            )
            name_label.setStyleSheet("""
                color: #334155;
                font-size: 12px;
                background: transparent;
                border: none;
            """)

            percent_label = QLabel(
                f"{disk['percent']:.1f}%"
            )
            percent_label.setStyleSheet("""
                color: #64748b;
                font-size: 12px;
                background: transparent;
                border: none;
            """)

            title_layout.addWidget(name_label)
            title_layout.addStretch()
            title_layout.addWidget(percent_label)

            progress = QProgressBar()
            progress.setRange(0, 100)
            progress.setValue(int(disk["percent"]))
            progress.setTextVisible(False)
            progress.setFixedHeight(7)

            # 根据磁盘使用率动态调整进度条颜色
            bar_color = self.get_usage_color(disk["percent"])

            progress.setStyleSheet(f"""
                QProgressBar {{
                    background-color: #edf1f5;
                    border: none;
                    border-radius: 3px;
                }}

                QProgressBar::chunk {{
                    background-color: {bar_color};
                    border-radius: 3px;
                }}
            """)

            detail_label = create_info_label(
                f"已用 {self.format_bytes(disk['used'])}    "
                f"剩余 {self.format_bytes(disk['free'])}    "
                f"总计 {self.format_bytes(disk['total'])}"
            )

            row.addLayout(title_layout)
            row.addWidget(progress)
            row.addWidget(detail_label)

            container = QWidget()
            container.setStyleSheet("""
                background: transparent;
                border: none;
            """)
            container.setLayout(row)

            self.disk_info_layout.addWidget(container)
