import psutil
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QFrame,
    QProgressBar,
    QPushButton
)

from .dialogs.disk_scan_dialog import DiskScanDialog
from .utils.resource_utils import format_bytes


class RoundedProgressBar(QProgressBar):
    """自定义圆角进度条，解决小数值时圆角消失的问题。"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.bar_color = QColor("#3b82f6")

        self.setRange(0, 100)
        self.setValue(0)
        self.setTextVisible(False)
        self.setFixedHeight(8)

        self.setStyleSheet("""
            QProgressBar {
                background: transparent;
                border: none;
            }
        """)

    def set_bar_color(self, color):
        self.bar_color = QColor(color)
        self.update()

    def paintEvent(self, event):

        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        rect = QRectF(self.rect())

        width = rect.width()
        height = rect.height()

        if width <= 0 or height <= 0:
            return

        radius = height / 2

        # 绘制圆角背景
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#edf1f5"))

        painter.drawRoundedRect(
            rect,
            radius,
            radius
        )

        # 获取真实进度比例
        minimum = self.minimum()
        maximum = self.maximum()

        if maximum <= minimum:
            return

        value = self.value()

        if value <= minimum:
            return

        progress_ratio = (
                (value - minimum) / (maximum - minimum)
        )

        # 根据真实数值计算进度宽度
        progress_width = width * progress_ratio

        # 进度大于 0 时，保证填充块具有圆角显示空间
        progress_width = max(
            progress_width,
            height
        )

        progress_width = min(
            progress_width,
            width
        )

        progress_rect = QRectF(
            rect.left(),
            rect.top(),
            progress_width,
            height
        )

        # 绘制圆角进度块
        painter.setBrush(self.bar_color)

        painter.drawRoundedRect(
            progress_rect,
            radius,
            radius
        )


def create_card():
    card = QFrame()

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

        title_layout.addWidget(title_label)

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
        self.refresh_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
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

        self.refresh_button.clicked.connect(
            self.manual_refresh
        )

        header_layout.addWidget(self.refresh_button)

        main_layout.addLayout(header_layout)

        # 页面内容区域，不使用滚动区域
        content = QWidget()
        content.setStyleSheet("""
            background: transparent;
            border: none;
        """)

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 5, 0, 0)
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

        # 物理核心数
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

        # 逻辑处理器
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

        # 当前频率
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

        # 内容区域铺满剩余空间
        content_layout.addStretch(1)

        main_layout.addWidget(content, 1)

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

        self.set_refresh_status(
            "正在刷新...",
            "#2563eb"
        )

        QApplication.processEvents()

        try:
            self.refresh_data()

            self.set_refresh_status(
                "🟢 刷新完成",
                "#10b981"
            )

        except Exception as e:

            self.set_refresh_status(
                "🔴 刷新失败",
                "#ef4444"
            )

            print(f"资源刷新失败：{e}")

        finally:

            self.refresh_button.setEnabled(True)
            self.refresh_button.setText("♻️ 刷新")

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
    def update_resource_color(
            self,
            progress,
            usage_label,
            usage
    ):

        color = self.get_usage_color(usage)

        usage_label.setStyleSheet(f"""
            font-size: 27px;
            font-weight: bold;
            color: {color};
        """)

        progress.set_bar_color(color)

    # 创建资源卡片
    def create_resource_card(
            self,
            title,
            subtitle,
            color
    ):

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

        # 使用自定义圆角进度条
        progress = RoundedProgressBar()
        progress.set_bar_color(color)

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
        return format_bytes(size)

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
                self.cpu_core_value_label.setText(
                    str(physical_count)
                )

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
                self.cpu_logical_value_label.setText(
                    str(logical_count)
                )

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

            self.memory_usage_label.setText(
                f"{usage:.1f}%"
            )

            self.memory_progress.setValue(int(usage))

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
                    usage = psutil.disk_usage(
                        partition.mountpoint
                    )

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
                self.disk_detail_label.setText(
                    "没有可用的磁盘分区"
                )

                self.disk_progress.setValue(0)

                self.update_disk_partition_list([])
                return

            # 以使用率最高的分区作为顶部概览
            main_disk = max(
                disk_data,
                key=lambda item: item["percent"]
            )

            usage = main_disk["percent"]

            self.disk_usage_label.setText(
                f"{usage:.1f}%"
            )

            self.disk_progress.setValue(int(usage))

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
            label = create_info_label(
                "暂无磁盘分区信息"
            )

            self.disk_info_layout.addWidget(label)
            return

        for disk in disk_data:
            row = QVBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(4)

            # 分区名称
            name_label = QLabel(
                f"{disk['device']}  ({disk['mountpoint']})"
            )

            name_label.setStyleSheet("""
                color: #334155;
                font-size: 12px;
                background: transparent;
                border: none;
            """)

            # 扫描按钮
            scan_button = QPushButton("🔍 扫描")
            scan_button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            scan_button.setFixedSize(68, 28)

            scan_button.setStyleSheet("""
                QPushButton {
                    background-color: #eff6ff;
                    color: #2563eb;
                    border: 1px solid #bfdbfe;
                    border-radius: 4px;
                    font-size: 11px;
                }

                QPushButton:hover {
                    background-color: #dbeafe;
                }

                QPushButton:pressed {
                    background-color: #bfdbfe;
                }
            """)

            mountpoint = disk["mountpoint"]

            scan_button.clicked.connect(
                lambda checked=False, path=mountpoint:
                self.open_disk_scan_dialog(path)
            )

            # 分区名称行
            title_layout = QHBoxLayout()
            title_layout.setSpacing(8)

            title_layout.addWidget(name_label)
            title_layout.addStretch()

            # 进度条和扫描按钮单独一行
            progress_layout = QHBoxLayout()
            progress_layout.setSpacing(10)

            progress = QProgressBar()
            progress.setRange(0, 100)
            progress.setValue(int(disk["percent"]))
            progress.setTextVisible(False)
            progress.setFixedHeight(7)

            # 获取当前分区使用率对应的颜色
            bar_color = self.get_usage_color(
                disk["percent"]
            )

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

            # 进度条占据剩余空间，按钮固定在最右侧
            progress_layout.addWidget(progress, 1)
            progress_layout.addWidget(scan_button, 0)

            # 容量信息行
            detail_layout = QHBoxLayout()
            detail_layout.setSpacing(10)

            # 已用容量：保持原来的灰色
            used_label = create_info_label(
                f"已用 {self.format_bytes(disk['used'])}"
            )

            # 剩余容量：颜色与进度条保持一致
            free_label = QLabel(
                f"剩余 {self.format_bytes(disk['free'])}"
            )

            free_label.setStyleSheet(f"""
                font-size: 12px;
                color: {bar_color};
                background: transparent;
                border: none;
            """)

            # 总容量：保持原来的灰色
            total_label = create_info_label(
                f"总计 {self.format_bytes(disk['total'])}"
            )

            # 使用率百分比：颜色与进度条保持一致
            percent_label = QLabel(
                f"使用率 {disk['percent']:.1f}%"
            )

            percent_label.setStyleSheet(f"""
                font-size: 12px;
                color: {bar_color};
                background: transparent;
                border: none;
            """)

            # 按照 已用、剩余、总计、百分比 的顺序排列
            detail_layout.addWidget(used_label)
            detail_layout.addWidget(free_label)
            detail_layout.addWidget(total_label)
            detail_layout.addWidget(percent_label)
            detail_layout.addStretch()

            # 保持原有三行布局
            row.addLayout(title_layout)
            row.addLayout(progress_layout)
            row.addLayout(detail_layout)

            container = QWidget()
            container.setStyleSheet("""
                background: transparent;
                border: none;
            """)

            container.setLayout(row)

            self.disk_info_layout.addWidget(container)

    # 打开磁盘扫描窗口
    def open_disk_scan_dialog(self, scan_path):

        dialog = DiskScanDialog(
            scan_path,
            self
        )

        dialog.exec()
