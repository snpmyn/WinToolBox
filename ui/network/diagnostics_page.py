import re
import socket
import subprocess
import time
from typing import Callable, Optional

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QSizePolicy,
    QToolButton,
)


# =========================================================
# 自定义 SpinBox
# =========================================================

class CustomSpinBox(QWidget):

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._minimum = 0
        self._maximum = 99
        self._value = 0
        self._suffix = ""

        self.setFixedWidth(95)
        self.setMinimumHeight(38)

        # 外层布局
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 5, 0)
        layout.setSpacing(2)

        # 数字显示区域
        self.value_label = QLabel()
        self.value_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.value_label.setStyleSheet("""
            QLabel {
                color: #273449;
                background: transparent;
                border: none;
                padding: 0px;
                font-size: 13px;
            }
        """)

        layout.addWidget(self.value_label, 1)

        # 右侧上下箭头区域
        button_layout = QVBoxLayout()
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(0)

        self.up_button = QToolButton()
        self.up_button.setText("▲")
        self.up_button.setFixedSize(20, 15)
        self.up_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.up_button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        self.down_button = QToolButton()
        self.down_button.setText("▼")
        self.down_button.setFixedSize(20, 15)
        self.down_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.down_button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        button_style = """
            QToolButton {
                color: #8490a3;
                background: transparent;
                border: none;
                padding: 0px;
                font-size: 8px;
            }
            QToolButton:hover {
                color: #3478f6;
            }
            QToolButton:disabled {
                color: #aab2bf;
            }
        """

        self.up_button.setStyleSheet(button_style)
        self.down_button.setStyleSheet(button_style)

        button_layout.addWidget(self.up_button)
        button_layout.addWidget(self.down_button)

        layout.addLayout(button_layout)

        self.up_button.clicked.connect(self.stepUp)
        self.down_button.clicked.connect(self.stepDown)

        self._update_display()

    def setRange(self, minimum: int, maximum: int) -> None:
        self._minimum = minimum
        self._maximum = maximum

        self._value = max(
            self._minimum,
            min(self._value, self._maximum)
        )

        self._update_display()

    def setValue(self, value: int) -> None:
        self._value = max(
            self._minimum,
            min(value, self._maximum)
        )

        self._update_display()

    def value(self) -> int:
        return self._value

    def setSuffix(self, suffix: str) -> None:
        self._suffix = suffix
        self._update_display()

    def stepUp(self) -> None:
        self.setValue(self._value + 1)

    def stepDown(self) -> None:
        self.setValue(self._value - 1)

    def _update_display(self) -> None:
        self.value_label.setText(
            f"{self._value}{self._suffix}"
        )

    def setToolTip(self, text: str) -> None:
        super().setToolTip(text)
        self.value_label.setToolTip(text)
        self.up_button.setToolTip(text)
        self.down_button.setToolTip(text)


# =========================================================
# Ping 检测线程
# =========================================================

class PingWorker(QThread):
    output_received = Signal(str)
    result_received = Signal(bool, object)

    def __init__(self, host: str, count: int) -> None:
        super().__init__()
        self.host = host
        self.count = count

    def run(self) -> None:
        for _ in range(self.count):
            if self.isInterruptionRequested():
                break

            try:
                process = subprocess.run(
                    ["ping", "-n", "1", "-w", "1000", self.host],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=3,
                    creationflags=getattr(
                        subprocess, "CREATE_NO_WINDOW", 0
                    ),
                )

                output = process.stdout.decode("gbk", errors="replace")

                for line in output.splitlines():
                    if line.strip():
                        self.output_received.emit(line)

                success = bool(
                    re.search(r"TTL\s*=", output, re.IGNORECASE)
                )
                latency: Optional[int] = None

                if success:
                    match = re.search(
                        r"(?:时间|time)\s*=\s*(\d+)\s*ms",
                        output,
                        re.IGNORECASE,
                    )

                    if match:
                        latency = int(match.group(1))
                    elif re.search(
                            r"(?:时间|time)\s*<\s*1\s*ms",
                            output,
                            re.IGNORECASE,
                    ):
                        latency = 1

                self.result_received.emit(success, latency)

            except subprocess.TimeoutExpired:
                self.output_received.emit("Ping 检测超时")
                self.result_received.emit(False, None)

            except OSError as exc:
                self.output_received.emit(f"Ping 执行失败：{exc}")
                break


# =========================================================
# TCP 端口检测线程
# =========================================================

class TcpWorker(QThread):
    output_received = Signal(str)
    result_received = Signal(bool, object)

    def __init__(
            self,
            host: str,
            ports: list[int],
            timeout: int,
    ) -> None:
        super().__init__()
        self.host = host
        self.ports = ports
        self.timeout = timeout

    def run(self) -> None:
        for port in self.ports:
            if self.isInterruptionRequested():
                break

            start_time = time.perf_counter()

            try:
                with socket.create_connection(
                        (self.host, port),
                        timeout=self.timeout,
                ):
                    elapsed = (
                                      time.perf_counter() - start_time
                              ) * 1000

                    self.output_received.emit(
                        f"[开放] {self.host}:{port} "
                        f"连接成功，耗时 {elapsed:.1f} ms"
                    )
                    self.result_received.emit(True, elapsed)

            except socket.timeout:
                self.output_received.emit(
                    f"[超时] {self.host}:{port} 连接超时"
                )
                self.result_received.emit(False, None)

            except ConnectionRefusedError:
                self.output_received.emit(
                    f"[关闭] {self.host}:{port} 连接被拒绝"
                )
                self.result_received.emit(False, None)

            except OSError as exc:
                self.output_received.emit(
                    f"[失败] {self.host}:{port} {exc}"
                )
                self.result_received.emit(False, None)


# =========================================================
# 网络诊断页面
# =========================================================

def input_style() -> str:
    return """
        QLineEdit {
            background-color: #f7f9fc;
            color: #273449;
            border: 1px solid #e5e8ef;
            border-radius: 6px;
            padding: 0 10px;
            font-size: 13px;
        }

        QLineEdit:focus {
            border: 1px solid #3478f6;
            background-color: white;
        }
    """


def set_status(
        label: QLabel,
        text: str,
        status: str = "default",
) -> None:
    styles = {
        "default": ("#8490a3", "#f1f3f6"),
        "running": ("#3478f6", "#edf4ff"),
        "success": ("#16a36a", "#e9f8f0"),
        "warning": ("#d97706", "#fff7e8"),
        "error": ("#dc4444", "#fff0f0"),
    }

    color, background = styles.get(status, styles["default"])

    label.setText(text)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setMinimumHeight(25)
    label.setStyleSheet(f"""
        QLabel {{
            color: {color};
            background-color: {background};
            border: none;
            border-radius: 12px;
            padding: 3px 12px;
            font-size: 12px;
            font-weight: 600;
        }}
    """)


def create_secondary_button(text: str) -> QPushButton:
    button = QPushButton(text)
    button.setMinimumHeight(38)
    button.setFixedWidth(75)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setStyleSheet("""
        QPushButton {
            background-color: #f1f3f6;
            color: #536176;
            border: 1px solid #e2e6ed;
            border-radius: 6px;
            font-size: 13px;
        }
        QPushButton:hover {
            background-color: #e7ebf1;
        }
        QPushButton:disabled {
            color: #aab2bf;
        }
    """)
    return button


def create_section_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet("""
        QLabel {
            color: #273449;
            font-size: 16px;
            font-weight: bold;
            border: none;
            background: transparent;
        }
    """)
    return label


def create_card() -> QFrame:
    card = QFrame()
    card.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Expanding,
    )
    card.setStyleSheet("""
        QFrame {
            background-color: white;
            border: 1px solid #e8ebf1;
            border-radius: 10px;
        }
    """)
    return card


class StatCard(QFrame):

    def __init__(self, title: str, value: str) -> None:
        super().__init__()

        self.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #e8ebf1;
                border-radius: 10px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setStyleSheet("""
            QLabel {
                color: #8490a3;
                font-size: 12px;
                border: none;
                background: transparent;
            }
        """)

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet("""
            QLabel {
                color: #273449;
                font-size: 21px;
                font-weight: bold;
                border: none;
                background: transparent;
            }
        """)

        layout.addWidget(title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


def create_primary_button(text: str) -> QPushButton:
    button = QPushButton(text)
    button.setMinimumHeight(38)
    button.setFixedWidth(100)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setStyleSheet("""
        QPushButton {
            background-color: #3478f6;
            color: white;
            border: none;
            border-radius: 6px;
            font-size: 13px;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #2468e8;
        }
        QPushButton:disabled {
            background-color: #a8c3f5;
        }
    """)
    return button


def create_page_layout(page: QWidget) -> QVBoxLayout:
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 18, 0, 0)
    layout.setSpacing(15)
    return layout


class DiagnosticsPage(QWidget):

    def __init__(self) -> None:
        super().__init__()

        self.worker: Optional[QThread] = None

        self.sent_count = 0
        self.received_count = 0
        self.latencies: list[int] = []

        self.tcp_count = 0
        self.tcp_open_count = 0
        self.tcp_latencies: list[float] = []

        self.tabs = QTabWidget()
        self.ping_page = QWidget()
        self.tcp_page = QWidget()

        # Ping 控件
        self.ping_host = QLineEdit()
        self.ping_count = CustomSpinBox()
        self.ping_start = create_primary_button("开始检测")
        self.ping_stop = create_secondary_button("停止")

        self.ping_sent = StatCard("发送次数", "0")
        self.ping_received = StatCard("接收次数", "0")
        self.ping_loss = StatCard("丢包率", "0%")
        self.ping_avg = StatCard("平均延迟", "--")
        self.ping_min = StatCard("最小延迟", "--")
        self.ping_max = StatCard("最大延迟", "--")

        self.ping_status = QLabel()
        self.ping_text = QPlainTextEdit()
        self.ping_result = QFrame()

        # TCP 控件
        self.tcp_host = QLineEdit()
        self.tcp_ports = QLineEdit()
        self.tcp_timeout = CustomSpinBox()
        self.tcp_start = create_primary_button("开始检测")
        self.tcp_stop = create_secondary_button("停止")

        self.tcp_total = StatCard("检测端口", "0")
        self.tcp_open = StatCard("开放端口", "0")
        self.tcp_closed = StatCard("未连接端口", "0")
        self.tcp_avg = StatCard("平均连接耗时", "--")

        self.tcp_status = QLabel()
        self.tcp_text = QPlainTextEdit()
        self.tcp_result = QFrame()

        self.init_ui()

    # =====================================================
    # 页面 UI
    # =====================================================

    def init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(18)

        title = QLabel("网络诊断")
        title.setStyleSheet("""
            QLabel {
                font-size: 23px;
                font-weight: bold;
                color: #202938;
            }
        """)

        main_layout.addWidget(title)

        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background: transparent;
                top: 0px;
            }

            QTabBar::tab {
                background: transparent;
                color: #8490a3;
                padding: 10px 22px;
                margin-right: 8px;
                font-size: 14px;
                border-bottom: 2px solid transparent;
            }

            QTabBar::tab:selected {
                color: #3478f6;
                font-weight: bold;
                border-bottom: 2px solid #3478f6;
            }

            QTabBar::tab:hover {
                color: #3478f6;
            }
        """)

        self.init_ping_page()
        self.init_tcp_page()

        self.tabs.addTab(self.ping_page, "Ping 检测")
        self.tabs.addTab(self.tcp_page, "TCP 端口检测")
        self.tabs.currentChanged.connect(self.on_tab_changed)

        # Tab 区域占据主界面剩余高度
        main_layout.addWidget(self.tabs, 1)

    @staticmethod
    def _create_config_card() -> tuple[
        QFrame, QVBoxLayout, QHBoxLayout, QHBoxLayout
    ]:
        config_card = create_card()

        config_layout = QVBoxLayout(config_card)
        config_layout.setContentsMargins(20, 18, 20, 18)
        config_layout.setSpacing(14)

        # 检测配置标题行
        title_layout = QHBoxLayout()
        title_layout.addWidget(create_section_title("检测配置"))
        title_layout.addStretch()

        config_layout.addLayout(title_layout)

        input_layout = QHBoxLayout()
        input_layout.setSpacing(10)
        config_layout.addLayout(input_layout)

        return config_card, config_layout, title_layout, input_layout

    @staticmethod
    def _configure_host_input(
            line_edit: QLineEdit,
            placeholder: str,
    ) -> None:
        line_edit.setText("www.baidu.com")
        line_edit.setPlaceholderText(placeholder)
        line_edit.setMinimumHeight(38)
        line_edit.setStyleSheet(input_style())

    @staticmethod
    def _configure_spin_box(
            spin_box: CustomSpinBox,
            min_val: int,
            max_val: int,
            value: int,
            suffix: str,
            width: int = 95,
    ) -> None:
        spin_box.setRange(min_val, max_val)
        spin_box.setValue(value)
        spin_box.setSuffix(suffix)
        spin_box.setMinimumHeight(38)
        spin_box.setFixedWidth(width)

        # 自定义控件外层样式
        spin_box.setStyleSheet("""
            CustomSpinBox {
                background-color: #f7f9fc;
                border: 1px solid #e5e8ef;
                border-radius: 6px;
            }
            CustomSpinBox:hover {
                border: 1px solid #d5dce7;
            }
        """)

    def _bind_action_buttons(
            self,
            input_layout: QHBoxLayout,
            start_btn: QPushButton,
            stop_btn: QPushButton,
            on_start: Callable[[], None],
    ) -> None:
        start_btn.clicked.connect(on_start)
        stop_btn.setEnabled(False)
        stop_btn.clicked.connect(self.stop_detection)

        input_layout.addWidget(start_btn)
        input_layout.addWidget(stop_btn)

    @staticmethod
    def _build_stats_grid(
            cards: list[StatCard],
            columns: int = 3,
    ) -> QGridLayout:
        stats_layout = QGridLayout()
        stats_layout.setSpacing(12)

        for index, card in enumerate(cards):
            stats_layout.addWidget(
                card,
                index // columns,
                index % columns,
            )

        return stats_layout

    @staticmethod
    def _reset_cards(values: dict[StatCard, str]) -> None:
        for card, text in values.items():
            card.set_value(text)

    # =====================================================
    # Ping 页面
    # =====================================================

    def init_ping_page(self) -> None:
        layout = create_page_layout(self.ping_page)

        config_card, config_layout, title_layout, input_layout = (
            self._create_config_card()
        )

        self._configure_host_input(
            self.ping_host,
            "请输入域名或 IP 地址",
        )
        self._configure_spin_box(
            self.ping_count,
            1,
            999,
            4,
            " 次",
        )

        self.ping_count.setToolTip(
            "发送 Ping 探测包次数（1~999 次），单次等待约 1 秒"
        )

        # 将原有提示放到检测配置标题行的最右侧
        ping_tip = QLabel(
            "右侧次数：发送探测包次数 1 ~ 999 次"
        )
        ping_tip.setStyleSheet("""
            QLabel {
                color: #8490a3;
                font-size: 12px;
                border: none;
                background: transparent;
            }
        """)

        title_layout.addWidget(ping_tip)

        input_layout.addWidget(self.ping_host, 1)
        input_layout.addWidget(self.ping_count)

        self._bind_action_buttons(
            input_layout,
            self.ping_start,
            self.ping_stop,
            self.start_ping,
        )

        layout.addWidget(config_card)

        ping_cards = [
            self.ping_sent,
            self.ping_received,
            self.ping_loss,
            self.ping_avg,
            self.ping_min,
            self.ping_max,
        ]

        layout.addLayout(
            self._build_stats_grid(ping_cards)
        )

        set_status(
            self.ping_status,
            "等待检测",
            "default",
        )

        self.ping_result = self.create_result_card(
            self.ping_status,
            self.ping_text,
            lambda: self.clear_results("ping"),
        )

        # 检测结果区域占据页面剩余高度
        layout.addWidget(self.ping_result, 1)

    # =====================================================
    # TCP 页面
    # =====================================================

    def init_tcp_page(self) -> None:
        layout = create_page_layout(self.tcp_page)

        config_card, config_layout, _, input_layout = (
            self._create_config_card()
        )

        self._configure_host_input(
            self.tcp_host,
            "目标域名或 IP",
        )

        self.tcp_ports.setText("80,443")
        self.tcp_ports.setPlaceholderText(
            "端口，例如 80,443,8080"
        )
        self.tcp_ports.setMinimumHeight(38)

        # 删除固定宽度，使用布局比例分配宽度
        self.tcp_ports.setStyleSheet(input_style())

        self._configure_spin_box(
            self.tcp_timeout,
            1,
            30,
            3,
            " 秒",
        )

        self.tcp_timeout.setToolTip(
            "单个端口的连接超时时间（1~30 秒），非全部端口总耗时"
        )

        # 主机输入框和端口输入框按照 2:1 分配宽度
        input_layout.addWidget(self.tcp_host, 2)
        input_layout.addWidget(self.tcp_ports, 1)
        input_layout.addWidget(self.tcp_timeout, 0)

        self._bind_action_buttons(
            input_layout,
            self.tcp_start,
            self.tcp_stop,
            self.start_tcp,
        )

        tip = QLabel(
            "支持多个端口，使用英文逗号分隔，例如：80,443,8080；"
            "秒数为单个端口连接超时时间"
        )
        tip.setStyleSheet("""
            QLabel {
                color: #8490a3;
                font-size: 12px;
                border: none;
                background: transparent;
            }
        """)

        config_layout.addWidget(tip)
        layout.addWidget(config_card)

        tcp_cards = [
            self.tcp_total,
            self.tcp_open,
            self.tcp_closed,
            self.tcp_avg,
        ]

        # TCP 统计卡片：一行四列
        layout.addLayout(
            self._build_stats_grid(
                tcp_cards,
                columns=4,
            )
        )

        set_status(
            self.tcp_status,
            "等待检测",
            "default",
        )

        self.tcp_result = self.create_result_card(
            self.tcp_status,
            self.tcp_text,
            lambda: self.clear_results("tcp"),
        )

        # 检测结果区域占据页面剩余高度
        layout.addWidget(self.tcp_result, 1)

    # =====================================================
    # 通用 UI 组件
    # =====================================================

    @staticmethod
    def create_result_card(
            status_label: QLabel,
            result_text: QPlainTextEdit,
            clear_callback: Callable[[], None],
    ) -> QFrame:
        card = create_card()

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = create_section_title("检测结果")

        # 复制按钮
        copy_button = QPushButton("复制")
        copy_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        copy_button.setStyleSheet("""
            QPushButton {
                color: #64748b;
                background: transparent;
                border: none;
                font-size: 12px;
            }
            QPushButton:hover {
                color: #3478f6;
            }
        """)

        # 清空按钮
        clear_button = QPushButton("清空")
        clear_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        clear_button.setStyleSheet("""
            QPushButton {
                color: #64748b;
                background: transparent;
                border: none;
                font-size: 12px;
            }
            QPushButton:hover {
                color: #3478f6;
            }
        """)

        # 复制当前检测结果
        def copy_results() -> None:
            text = result_text.toPlainText()

            if not text.strip():
                copy_button.setText("暂无内容")
            else:
                QApplication.clipboard().setText(text)
                copy_button.setText("已复制")

            QTimer.singleShot(
                1500,
                lambda: copy_button.setText("复制")
            )

        copy_button.clicked.connect(copy_results)
        clear_button.clicked.connect(clear_callback)

        header.addWidget(title)
        header.addStretch()
        header.addWidget(status_label)
        header.addSpacing(10)
        header.addWidget(copy_button)
        header.addSpacing(8)
        header.addWidget(clear_button)

        layout.addLayout(header)

        result_text.setReadOnly(True)

        # 允许文本框随父容器拉伸和收缩
        result_text.setMinimumHeight(0)
        result_text.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        result_text.setStyleSheet("""
            QPlainTextEdit {
                background-color: #f7f9fc;
                color: #455468;
                border: 1px solid #edf0f5;
                border-radius: 6px;
                padding: 10px;
                font-size: 12px;
                font-family: Consolas, Microsoft YaHei;
            }
        """)

        # 文本框占据结果卡片内部剩余高度
        layout.addWidget(result_text, 1)

        return card

    # =====================================================
    # Ping 检测
    # =====================================================

    def _set_ping_controls_running(
            self,
            running: bool,
    ) -> None:
        self.ping_host.setEnabled(not running)
        self.ping_count.setEnabled(not running)
        self.ping_start.setEnabled(not running)
        self.ping_stop.setEnabled(running)

    def _set_tcp_controls_running(
            self,
            running: bool,
    ) -> None:
        self.tcp_host.setEnabled(not running)
        self.tcp_ports.setEnabled(not running)
        self.tcp_timeout.setEnabled(not running)
        self.tcp_start.setEnabled(not running)
        self.tcp_stop.setEnabled(running)

    def start_ping(self) -> None:
        host = self.ping_host.text().strip()

        if not self.valid_host(host):
            set_status(
                self.ping_status,
                "目标地址不正确",
                "error",
            )
            return

        self.reset_ping_statistics()
        self.ping_text.clear()

        self.append_result(
            "ping",
            f"开始检测：{host}",
        )

        set_status(
            self.ping_status,
            "正在检测...",
            "running",
        )

        self._set_ping_controls_running(True)

        worker = PingWorker(
            host,
            self.ping_count.value(),
        )

        worker.output_received.connect(
            lambda text: self.append_result("ping", text)
        )
        worker.result_received.connect(
            self.update_ping_statistics
        )
        worker.finished.connect(
            self.on_detection_finished
        )

        self.worker = worker
        worker.start()

    def update_ping_statistics(
            self,
            success: bool,
            latency: object,
    ) -> None:
        self.sent_count += 1

        if success:
            self.received_count += 1

            if isinstance(latency, int):
                self.latencies.append(latency)

        loss = (
                (self.sent_count - self.received_count)
                / self.sent_count
                * 100
        )

        self.ping_sent.set_value(str(self.sent_count))
        self.ping_received.set_value(
            str(self.received_count)
        )
        self.ping_loss.set_value(f"{loss:.1f}%")

        if self.latencies:
            avg = sum(self.latencies) / len(self.latencies)

            self.ping_avg.set_value(f"{avg:.1f} ms")
            self.ping_min.set_value(
                f"{min(self.latencies)} ms"
            )
            self.ping_max.set_value(
                f"{max(self.latencies)} ms"
            )

    def reset_ping_statistics(self) -> None:
        self.sent_count = 0
        self.received_count = 0
        self.latencies = []

        self._reset_cards({
            self.ping_sent: "0",
            self.ping_received: "0",
            self.ping_loss: "0%",
            self.ping_avg: "--",
            self.ping_min: "--",
            self.ping_max: "--",
        })

    # =====================================================
    # TCP 端口检测
    # =====================================================

    def _parse_ports(self) -> Optional[list[int]]:
        try:
            ports = [
                int(item.strip())
                for item in self.tcp_ports.text().split(",")
                if item.strip()
            ]

            if (
                    not ports
                    or any(
                port < 1 or port > 65535
                for port in ports
            )
            ):
                raise ValueError

            if len(ports) > 100:
                set_status(
                    self.tcp_status,
                    "最多检测 100 个端口",
                    "warning",
                )
                return None

            return list(dict.fromkeys(ports))

        except ValueError:
            set_status(
                self.tcp_status,
                "端口格式不正确",
                "error",
            )
            return None

    def start_tcp(self) -> None:
        host = self.tcp_host.text().strip()

        if not self.valid_host(host):
            set_status(
                self.tcp_status,
                "目标地址不正确",
                "error",
            )
            return

        ports = self._parse_ports()

        if ports is None:
            return

        self.reset_tcp_statistics()
        self.tcp_text.clear()

        self.append_result(
            "tcp",
            f"开始检测：{host}",
        )
        self.append_result(
            "tcp",
            f"检测端口：{', '.join(map(str, ports))}",
        )

        set_status(
            self.tcp_status,
            "正在检测...",
            "running",
        )

        self._set_tcp_controls_running(True)

        worker = TcpWorker(
            host,
            ports,
            self.tcp_timeout.value(),
        )

        worker.output_received.connect(
            lambda text: self.append_result("tcp", text)
        )
        worker.result_received.connect(
            self.update_tcp_statistics
        )
        worker.finished.connect(
            self.on_detection_finished
        )

        self.worker = worker
        worker.start()

    def update_tcp_statistics(
            self,
            success: bool,
            latency: object,
    ) -> None:
        self.tcp_count += 1

        if success:
            self.tcp_open_count += 1

            if isinstance(latency, (int, float)):
                self.tcp_latencies.append(float(latency))

        self.tcp_total.set_value(str(self.tcp_count))
        self.tcp_open.set_value(
            str(self.tcp_open_count)
        )
        self.tcp_closed.set_value(
            str(self.tcp_count - self.tcp_open_count)
        )

        if self.tcp_latencies:
            avg = (
                    sum(self.tcp_latencies)
                    / len(self.tcp_latencies)
            )
            self.tcp_avg.set_value(f"{avg:.1f} ms")

    def reset_tcp_statistics(self) -> None:
        self.tcp_count = 0
        self.tcp_open_count = 0
        self.tcp_latencies = []

        self._reset_cards({
            self.tcp_total: "0",
            self.tcp_open: "0",
            self.tcp_closed: "0",
            self.tcp_avg: "--",
        })

    # =====================================================
    # 通用操作
    # =====================================================

    def stop_detection(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()

            self.ping_stop.setEnabled(False)
            self.tcp_stop.setEnabled(False)

    def _update_finish_status(self) -> None:
        if self.tabs.currentWidget() is self.ping_page:

            if self.sent_count == 0:
                set_status(
                    self.ping_status,
                    "检测已停止",
                    "default",
                )

            elif self.received_count == self.sent_count:
                set_status(
                    self.ping_status,
                    "检测成功",
                    "success",
                )

            elif self.received_count == 0:
                set_status(
                    self.ping_status,
                    "目标无法连通",
                    "error",
                )

            else:
                set_status(
                    self.ping_status,
                    "检测完成 🟠 存在丢包",
                    "warning",
                )

            return

        if self.tcp_count == 0:
            set_status(
                self.tcp_status,
                "检测已停止",
                "default",
            )

        elif self.tcp_open_count > 0:
            set_status(
                self.tcp_status,
                f"检测完成 🟢 开放 {self.tcp_open_count} 个端口",
                "success",
            )

        else:
            set_status(
                self.tcp_status,
                "未发现开放端口",
                "warning",
            )

    def on_detection_finished(self) -> None:
        self._set_ping_controls_running(False)
        self._set_tcp_controls_running(False)

        if self.worker:
            self.worker.deleteLater()
            self.worker = None

        self._update_finish_status()

    def on_tab_changed(self) -> None:
        if self.worker and self.worker.isRunning():
            self.tabs.blockSignals(True)

            self.tabs.setCurrentIndex(
                0 if isinstance(self.worker, PingWorker) else 1
            )

            self.tabs.blockSignals(False)

    def append_result(
            self,
            mode: str,
            text: str,
    ) -> None:
        target = (
            self.ping_text
            if mode == "ping"
            else self.tcp_text
        )

        target.appendPlainText(text)

        scrollbar = target.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def clear_results(self, mode: str) -> None:
        if mode == "ping":
            self.ping_text.clear()
            self.reset_ping_statistics()

            set_status(
                self.ping_status,
                "等待检测",
                "default",
            )

        else:
            self.tcp_text.clear()
            self.reset_tcp_statistics()

            set_status(
                self.tcp_status,
                "等待检测",
                "default",
            )

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.worker.wait(1500)

        super().closeEvent(event)

    @staticmethod
    def valid_host(host: str) -> bool:
        if not host:
            return False

        if any(char.isspace() for char in host):
            return False

        if len(host) > 253:
            return False

        if host.startswith("-"):
            return False

        return True
