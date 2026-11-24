import codecs
import ctypes
import os
import shutil

from PySide6.QtCore import Qt, QProcess, QTimer, Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QSplitter,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QPlainTextEdit,
    QComboBox,
    QScrollArea,
    QSizePolicy,
)


class CommandCard(QFrame):
    """命令库中的单个命令卡片"""

    clicked = Signal(object)

    def __init__(self, data, parent=None):
        super().__init__(parent)

        self.data = data
        self.selected = False

        self.setObjectName("commandCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(0)

        # 只保留一级命令名称
        self.name_label = QLabel(data["name"])
        self.name_label.setObjectName("commandCardName")
        self.name_label.setWordWrap(True)

        # 水平、垂直均居中
        self.name_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.name_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum
        )

        layout.addWidget(self.name_label)

        self.set_selected(False)

    def set_selected(self, selected):
        self.selected = selected

        self.setProperty("selected", selected)

        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self)

        super().mousePressEvent(event)


class AdbToolPage(QWidget):
    """ADB 命令工具页面"""

    COMMANDS = [
        # 设备信息
        ("设备信息", "查看已连接设备", "adb devices -l", "列出当前连接的 Android 设备。"),
        ("设备信息", "查看设备状态", "adb get-state", "查看当前设备连接状态。"),
        ("设备信息", "查看设备序列号", "adb get-serialno", "获取设备序列号。"),
        ("设备信息", "查看 Android 版本", "adb shell getprop ro.build.version.release", "获取 Android 系统版本。"),
        ("设备信息", "查看 SDK 版本", "adb shell getprop ro.build.version.sdk", "获取 Android SDK API 级别。"),
        ("设备信息", "查看设备型号", "adb shell getprop ro.product.model", "获取设备型号。"),
        ("设备信息", "查看设备厂商", "adb shell getprop ro.product.manufacturer", "获取设备制造商。"),
        ("设备信息", "查看设备品牌", "adb shell getprop ro.product.brand", "获取设备品牌。"),
        ("设备信息", "查看系统指纹", "adb shell getprop ro.build.fingerprint", "获取系统 Build Fingerprint。"),
        ("设备信息", "查看设备运行时间", "adb shell uptime", "查看设备开机运行时间。"),

        # 应用管理
        ("应用管理", "查看全部应用包名", "adb shell pm list packages", "列出设备上的全部应用包名。"),
        ("应用管理", "查看第三方应用", "adb shell pm list packages -3", "只列出第三方安装的应用。"),
        ("应用管理", "查看系统应用", "adb shell pm list packages -s", "只列出系统应用。"),
        ("应用管理", "查看应用 APK 路径", "adb shell pm path <包名>", "将 <包名> 替换为实际包名。"),
        ("应用管理", "查看应用详细信息", "adb shell dumpsys package <包名>", "查看指定应用的详细信息。"),
        ("应用管理", "启动指定应用", "adb shell monkey -p <包名> 1", "将 <包名> 替换为实际包名。"),
        ("应用管理", "强制停止应用", "adb shell am force-stop <包名>", "强制停止指定应用。"),
        ("应用管理", "安装 APK", 'adb install "C:\\路径\\应用.apk"', "将路径替换为实际 APK 文件路径。"),
        ("应用管理", "覆盖安装 APK", 'adb install -r "C:\\路径\\应用.apk"', "保留应用数据并覆盖安装。"),
        ("应用管理", "卸载应用", "adb uninstall <包名>", "卸载指定应用。"),
        ("应用管理", "清除应用数据", "adb shell pm clear <包名>", "清除指定应用的数据和缓存。"),

        # 日志调试
        ("日志调试", "实时查看日志", "adb logcat", "持续输出设备日志，使用停止按钮结束。"),
        ("日志调试", "查看已有日志", "adb logcat -d", "导出当前日志缓冲区内容。"),
        ("日志调试", "清空日志缓冲区", "adb logcat -c", "清除设备当前日志缓冲区。"),
        ("日志调试", "日志显示时间", "adb logcat -v time", "以时间格式输出日志。"),
        ("日志调试", "只看错误日志", "adb logcat *:E", "只显示 Error 及以上级别日志。"),
        ("日志调试", "按 TAG 过滤日志", "adb logcat -s <TAG>", "将 <TAG> 替换为实际日志 TAG。"),
        ("日志调试", "查看 Activity 信息", "adb shell dumpsys activity activities", "查看当前 Activity 任务栈等信息。"),
        ("日志调试", "查看 Window 信息", "adb shell dumpsys window", "查看窗口和焦点相关信息。"),

        # 文件操作
        ("文件操作", "查看存储目录", "adb shell ls -la /sdcard/", "列出设备内部共享存储目录。"),
        ("文件操作", "查看当前目录", "adb shell pwd", "查看设备 Shell 当前工作目录。"),
        ("文件操作", "查看存储空间", "adb shell df -h", "查看设备文件系统空间使用情况。"),
        ("文件操作", "创建目录", "adb shell mkdir -p /sdcard/test", "在设备上创建目录。"),
        ("文件操作", "推送文件到设备", 'adb push "C:\\本地文件路径" "/sdcard/"', "将电脑文件复制到设备。"),
        ("文件操作", "从设备拉取文件", 'adb pull "/sdcard/文件路径" "C:\\本地保存路径"', "将设备文件复制到电脑。"),
        ("文件操作", "读取设备文件", "adb shell cat <设备文件路径>", "将路径替换为实际文件路径。"),
        ("文件操作", "删除设备文件", "adb shell rm <设备文件路径>", "删除设备上的指定文件，请谨慎使用。"),

        # 系统信息
        ("系统信息", "查看全部系统属性", "adb shell getprop", "查看设备全部系统属性。"),
        ("系统信息", "查看电池信息", "adb shell dumpsys battery", "查看电池状态、电量和温度等信息。"),
        ("系统信息", "查看内存信息", "adb shell cat /proc/meminfo", "查看 Linux 内存信息。"),
        ("系统信息", "查看应用内存", "adb shell dumpsys meminfo <包名>", "将 <包名> 替换为实际包名。"),
        ("系统信息", "查看 CPU 信息", "adb shell cat /proc/cpuinfo", "查看 CPU 型号和核心信息。"),
        ("系统信息", "查看 CPU 使用情况", "adb shell dumpsys cpuinfo", "查看系统进程 CPU 使用情况。"),
        ("系统信息", "查看温控信息", "adb shell dumpsys thermalservice", "查看设备温度和温控状态。"),
        ("系统信息", "查看电源信息", "adb shell dumpsys power", "查看电源管理相关信息。"),
        ("系统信息", "查看服务列表", "adb shell service list", "列出系统 Binder 服务。"),

        # 屏幕显示
        ("屏幕显示", "查看屏幕分辨率", "adb shell wm size", "查看设备当前屏幕分辨率。"),
        ("屏幕显示", "查看屏幕密度", "adb shell wm density", "查看设备当前屏幕 DPI。"),
        ("屏幕显示", "获取屏幕截图", "adb shell screencap -p /sdcard/screen.png",
         "将截图保存到设备 /sdcard/screen.png。"),
        ("屏幕显示", "拉取屏幕截图", 'adb pull /sdcard/screen.png "C:\\screen.png"', "将设备截图复制到电脑。"),
        ("屏幕显示", "查看屏幕亮度", "adb shell settings get system screen_brightness", "读取当前屏幕亮度值。"),
        ("屏幕显示", "开始屏幕录制", "adb shell screenrecord /sdcard/demo.mp4", "开始录屏，使用停止按钮结束。"),
        ("屏幕显示", "发送返回键", "adb shell input keyevent 4", "模拟 Android 返回键。"),
        ("屏幕显示", "发送 Home 键", "adb shell input keyevent 3", "模拟 Android Home 键。"),
        ("屏幕显示", "发送电源键", "adb shell input keyevent 26", "模拟电源键，可能会改变屏幕状态。"),

        # 网络信息
        ("网络信息", "查看 IP 地址", "adb shell ip addr", "查看设备网络接口和 IP 地址。"),
        ("网络信息", "查看路由信息", "adb shell ip route", "查看设备网络路由。"),
        ("网络信息", "查看网络连接", "adb shell dumpsys connectivity", "查看 Android 网络连接状态。"),
        ("网络信息", "查看端口转发", "adb forward --list", "查看当前 ADB forward 规则。"),
        ("网络信息", "查看反向端口转发", "adb reverse --list", "查看当前 ADB reverse 规则。"),

        # 进程管理
        ("进程管理", "查看全部进程", "adb shell ps -A", "列出设备当前运行的进程。"),
        ("进程管理", "查看进程状态", "adb shell top -n 1", "查看一次进程资源使用情况。"),
        ("进程管理", "查看 Activity 服务", "adb shell dumpsys activity services", "查看 ActivityManager 中的服务信息。"),
    ]

    CATEGORIES = [
        "全部命令",
        "设备信息",
        "应用管理",
        "日志调试",
        "文件操作",
        "系统信息",
        "屏幕显示",
        "网络信息",
        "进程管理",
    ]

    def __init__(self, parent=None):
        super().__init__(parent)

        self.adb_status_label = None
        self.refresh_adb_button = None
        self.search_edit = None
        self.category_combo = None
        self.command_count_label = None
        self.command_edit = None
        self.command_cards = []
        self.command_grid_layout = None
        self.command_grid_widget = None
        self.command_scroll_area = None
        self.command_scroll_frame = None
        self.execute_button = None
        self.log_status_label = None
        self.clear_input_button = None
        self.clear_log_button = None
        self.stop_button = None
        self.log_output = None

        self.adb_path = None
        self.current_category = "全部命令"

        self.stdout_decoder = self.create_decoder()
        self.stderr_decoder = self.create_decoder()

        # -----------------------------------------------------
        # 运行状态延迟显示
        # -----------------------------------------------------

        # 是否已经显示运行状态
        self.running_state_visible = False

        # 短命令不立即切换按钮，避免闪烁
        self.running_state_timer = QTimer(self)
        self.running_state_timer.setSingleShot(True)
        self.running_state_timer.setInterval(180)
        self.running_state_timer.timeout.connect(
            self.show_running_state
        )

        self.process = QProcess(self)

        self.process.setProcessChannelMode(
            QProcess.ProcessChannelMode.SeparateChannels
        )

        self.process.readyReadStandardOutput.connect(
            self.read_process_output
        )

        self.process.readyReadStandardError.connect(
            self.read_process_error_output
        )

        self.process.started.connect(
            self.process_started
        )

        self.process.finished.connect(
            self.process_finished
        )

        self.process.errorOccurred.connect(
            self.process_error
        )

        self.init_ui()
        self.setup_style()
        self.load_commands()

        QTimer.singleShot(
            300,
            self.check_adb_environment
        )

    # ---------------------------------------------------------
    # 解码工具
    # ---------------------------------------------------------

    @staticmethod
    def create_decoder():
        """创建 UTF-8 增量解码器，避免中文字符跨数据块乱码。"""
        return codecs.getincrementaldecoder("utf-8")(
            errors="replace"
        )

    @staticmethod
    def qbytearray_to_bytes(data):
        """将 PySide6 QByteArray 安全转换为 Python bytes。"""
        if data is None or data.isEmpty():
            return b""

        raw_data = data.data()

        if isinstance(raw_data, memoryview):
            return raw_data.tobytes()

        return bytes(raw_data)

    def reset_decoders(self):
        """每次执行新命令前重置解码器。"""
        self.stdout_decoder = self.create_decoder()
        self.stderr_decoder = self.create_decoder()

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)

        header_card = QFrame()
        header_card.setObjectName("card")

        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(16, 12, 16, 12)
        header_layout.setSpacing(12)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(4)

        title = QLabel("ADB 命令工具")
        title.setObjectName("pageTitle")

        subtitle = QLabel(
            "常用 Android Debug Bridge 命令查询与执行"
        )
        subtitle.setObjectName("subTitle")

        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        header_layout.addLayout(title_layout)
        header_layout.addStretch()

        self.adb_status_label = QLabel(
            "正在检测 ADB 环境..."
        )
        self.adb_status_label.setObjectName("statusLabel")

        self.refresh_adb_button = QPushButton("重新检测")
        self.refresh_adb_button.clicked.connect(
            self.check_adb_environment
        )

        header_layout.addWidget(self.adb_status_label)
        header_layout.addWidget(self.refresh_adb_button)

        main_layout.addWidget(header_card)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        left_card = self.create_command_library()
        splitter.addWidget(left_card)

        right_widget = self.create_execute_panel()
        splitter.addWidget(right_widget)

        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 6)
        splitter.setSizes([420, 680])

        main_layout.addWidget(splitter, 1)

    def create_command_library(self):
        card = QFrame()
        card.setObjectName("card")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        title = QLabel("常用命令")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "搜索命令名称、命令内容或说明..."
        )
        self.search_edit.textChanged.connect(
            self.filter_commands
        )
        layout.addWidget(self.search_edit)

        self.category_combo = QComboBox()
        self.category_combo.addItems(self.CATEGORIES)
        self.category_combo.currentTextChanged.connect(
            self.category_changed
        )
        layout.addWidget(self.category_combo)

        self.command_count_label = QLabel()
        self.command_count_label.setObjectName("subTitle")
        layout.addWidget(self.command_count_label)

        # -----------------------------------------------------
        # 命令卡片滚动区域
        # -----------------------------------------------------

        # 外层固定方框，负责显示边框。
        self.command_scroll_frame = QFrame()
        self.command_scroll_frame.setObjectName(
            "commandScrollFrame"
        )

        frame_layout = QVBoxLayout(
            self.command_scroll_frame
        )

        # 关键：滚动区域与外框四周保持固定距离。
        frame_layout.setContentsMargins(
            8, 8, 8, 8
        )
        frame_layout.setSpacing(0)

        # 内层滚动区域，不再绘制边框。
        self.command_scroll_area = QScrollArea()
        self.command_scroll_area.setObjectName(
            "commandScrollArea"
        )
        self.command_scroll_area.setWidgetResizable(True)
        self.command_scroll_area.setFrameShape(
            QFrame.Shape.NoFrame
        )
        self.command_scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.command_scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        # 网格容器
        self.command_grid_widget = QWidget()
        self.command_grid_widget.setObjectName(
            "commandGridWidget"
        )

        self.command_grid_layout = QGridLayout(
            self.command_grid_widget
        )

        # 外框已经负责留白，这里不再重复设置边距。
        self.command_grid_layout.setContentsMargins(
            0, 0, 0, 0
        )
        self.command_grid_layout.setHorizontalSpacing(8)
        self.command_grid_layout.setVerticalSpacing(8)

        # 两列等宽
        self.command_grid_layout.setColumnStretch(0, 1)
        self.command_grid_layout.setColumnStretch(1, 1)

        self.command_scroll_area.setWidget(
            self.command_grid_widget
        )

        frame_layout.addWidget(
            self.command_scroll_area
        )

        layout.addWidget(
            self.command_scroll_frame,
            1
        )

        tip = QLabel(
            "提示：点击命令只会填入右侧输入框，不会自动执行。"
        )
        tip.setObjectName("tipLabel")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        return card

    def create_execute_panel(self):
        widget = QWidget()

        layout = QVBoxLayout(widget)
        # 保留右侧命令执行和执行输出区域的 12px 左边距。
        layout.setContentsMargins(12, 0, 0, 0)
        layout.setSpacing(12)

        command_card = QFrame()
        command_card.setObjectName("card")

        command_layout = QVBoxLayout(command_card)
        command_layout.setContentsMargins(14, 14, 14, 14)
        command_layout.setSpacing(10)

        command_title = QLabel("命令执行")
        command_title.setObjectName("sectionTitle")
        command_layout.addWidget(command_title)

        self.command_edit = QLineEdit()
        self.command_edit.setPlaceholderText(
            "请输入 ADB 命令，例如：adb devices -l"
        )
        self.command_edit.returnPressed.connect(
            self.execute_command
        )
        command_layout.addWidget(self.command_edit)

        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        self.execute_button = QPushButton("执行命令")
        self.execute_button.setObjectName("primaryButton")
        self.execute_button.clicked.connect(
            self.execute_command
        )

        self.stop_button = QPushButton("停止执行")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(
            self.stop_command
        )

        self.clear_input_button = QPushButton("清空输入")
        self.clear_input_button.clicked.connect(
            self.command_edit.clear
        )

        button_layout.addWidget(self.execute_button)
        button_layout.addWidget(self.stop_button)
        button_layout.addStretch()
        button_layout.addWidget(self.clear_input_button)

        command_layout.addLayout(button_layout)

        input_tip = QLabel(
            "支持 adb 命令，也支持省略 adb 前缀，例如：shell getprop"
        )
        input_tip.setObjectName("tipLabel")
        command_layout.addWidget(input_tip)

        layout.addWidget(command_card)

        log_card = QFrame()
        log_card.setObjectName("card")

        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(14, 14, 14, 14)
        log_layout.setSpacing(10)

        log_header = QHBoxLayout()

        log_title = QLabel("执行输出")
        log_title.setObjectName("sectionTitle")

        self.log_status_label = QLabel("等待执行")
        self.log_status_label.setObjectName("statusLabel")

        self.clear_log_button = QPushButton("清空日志")
        self.clear_log_button.clicked.connect(
            self.clear_log
        )

        log_header.addWidget(log_title)
        log_header.addStretch()
        log_header.addWidget(self.log_status_label)
        log_header.addWidget(self.clear_log_button)

        log_layout.addLayout(log_header)

        self.log_output = QPlainTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setPlaceholderText(
            "ADB 命令执行结果将在这里显示..."
        )
        self.log_output.setFont(
            QFont("Consolas", 10)
        )
        self.log_output.setLineWrapMode(
            QPlainTextEdit.LineWrapMode.NoWrap
        )

        log_layout.addWidget(self.log_output, 1)

        layout.addWidget(log_card, 1)

        return widget

    # ---------------------------------------------------------
    # 命令库
    # ---------------------------------------------------------

    def load_commands(self):
        """加载命令卡片。"""

        # 清理旧卡片
        while self.command_grid_layout.count():
            item = self.command_grid_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        self.command_cards.clear()

        for category, name, command, description in self.COMMANDS:
            data = {
                "category": category,
                "name": name,
                "command": command,
                "description": description,
            }

            card = CommandCard(
                data,
                self.command_grid_widget
            )
            card.hide()

            card.setToolTip(
                f"命令：{command}\n说明：{description}"
            )

            card.clicked.connect(
                self.command_selected
            )

            self.command_cards.append(card)

        self.filter_commands()

    def rebuild_command_grid(self, visible_cards):
        """
        重新排列可见卡片。

        每行两列。
        QGridLayout 根据卡片内容自动计算行高，
        不设置固定卡片高度。
        """

        # 先从布局中移除所有卡片，但不删除卡片对象。
        while self.command_grid_layout.count():
            self.command_grid_layout.takeAt(0)

        # 两列排列
        for index, card in enumerate(visible_cards):
            row = index // 2
            column = index % 2

            self.command_grid_layout.addWidget(
                card,
                row,
                column
            )

        # 保持两列宽度一致
        self.command_grid_layout.setColumnStretch(0, 1)
        self.command_grid_layout.setColumnStretch(1, 1)

        # 让卡片靠上排列，不把卡片强行拉伸到整个区域高度。
        self.command_grid_layout.setRowStretch(
            len(visible_cards) // 2 + 1,
            1
        )

    def category_changed(self, category):
        self.current_category = category
        self.filter_commands()

    def filter_commands(self):
        keyword = self.search_edit.text().strip().lower()

        visible_cards = []

        for card in self.command_cards:
            data = card.data

            category_match = (
                    self.current_category == "全部命令"
                    or data["category"] == self.current_category
            )

            search_text = (
                    data["name"]
                    + " "
                    + data["command"]
                    + " "
                    + data["description"]
                    + " "
                    + data["category"]
            ).lower()

            keyword_match = keyword in search_text

            visible = category_match and keyword_match

            card.setVisible(visible)

            if visible:
                visible_cards.append(card)

        self.rebuild_command_grid(visible_cards)

        self.command_count_label.setText(
            f"共 {len(visible_cards)} 条命令"
        )

    def command_selected(self, card):
        data = card.data

        # 更新选中状态
        for item in self.command_cards:
            item.set_selected(item is card)

        # 点击卡片只填入命令，不自动执行。
        self.command_edit.setText(data["command"])
        self.log_status_label.setText("已载入命令")

    # ---------------------------------------------------------
    # ADB 环境检测
    # ---------------------------------------------------------

    def check_adb_environment(self):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return

        self.adb_path = (
                shutil.which("adb")
                or shutil.which("adb.exe")
        )

        if self.adb_path:
            self.adb_status_label.setText(
                f"ADB 已就绪：{self.adb_path}"
            )
            self.adb_status_label.setProperty(
                "status", "success"
            )

            self.append_log(
                f"[环境检测] 已找到 ADB：{self.adb_path}"
            )

        else:
            self.adb_status_label.setText("未找到 ADB")
            self.adb_status_label.setProperty(
                "status", "error"
            )

            self.append_log(
                "[环境检测] 未找到 adb.exe。\n"
                "请安装 Android SDK Platform-Tools，"
                "并将 platform-tools 目录添加到系统 PATH。"
            )

        self.refresh_status_style()

    def refresh_status_style(self):
        self.adb_status_label.style().unpolish(
            self.adb_status_label
        )
        self.adb_status_label.style().polish(
            self.adb_status_label
        )

    # ---------------------------------------------------------
    # 命令解析
    # ---------------------------------------------------------

    @staticmethod
    def parse_windows_command(command):
        """
        使用 Windows CommandLineToArgvW 解析命令行。
        支持带空格的 Windows 文件路径。
        """

        if os.name == "nt":
            shell32 = ctypes.windll.shell32
            kernel32 = ctypes.windll.kernel32

            shell32.CommandLineToArgvW.argtypes = [
                ctypes.c_wchar_p,
                ctypes.POINTER(ctypes.c_int),
            ]

            shell32.CommandLineToArgvW.restype = (
                ctypes.POINTER(ctypes.c_wchar_p)
            )

            kernel32.LocalFree.argtypes = [
                ctypes.c_void_p
            ]

            kernel32.LocalFree.restype = ctypes.c_void_p

            argc = ctypes.c_int(0)

            argv = shell32.CommandLineToArgvW(
                command,
                ctypes.byref(argc)
            )

            if not argv:
                raise ValueError("命令参数解析失败")

            try:
                return [
                    argv[index]
                    for index in range(argc.value)
                ]

            finally:
                kernel32.LocalFree(
                    ctypes.cast(argv, ctypes.c_void_p)
                )

        import shlex

        return shlex.split(command)

    # ---------------------------------------------------------
    # 命令执行
    # ---------------------------------------------------------

    def execute_command(self):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return

        command = self.command_edit.text().strip()

        if not command:
            self.log_status_label.setText("请输入命令")
            return

        if not self.adb_path:
            self.check_adb_environment()

        if not self.adb_path:
            self.append_log(
                "[错误] 当前环境未找到 adb.exe，无法执行命令。"
            )
            self.log_status_label.setText("ADB 不可用")
            return

        try:
            arguments = self.parse_windows_command(command)

        except Exception as exc:
            self.append_log(
                f"[错误] 命令解析失败：{exc}"
            )
            self.log_status_label.setText("解析失败")
            return

        if not arguments:
            return

        # 允许输入 adb xxx，也允许省略 adb 前缀。
        first = os.path.basename(arguments[0]).lower()

        if first in ("adb", "adb.exe"):
            arguments = arguments[1:]

        if not arguments:
            self.append_log(
                "[错误] 请在 adb 后面输入具体命令参数。"
            )
            return

        self.append_log("")
        self.append_log("=" * 65)
        self.append_log(f"[执行命令] {command}")
        self.append_log("=" * 65)

        self.reset_decoders()

        self.process.setWorkingDirectory(
            os.path.expanduser("~")
        )

        # -----------------------------------------------------
        # 运行状态延迟显示
        # -----------------------------------------------------

        # 取消可能遗留的延迟任务
        self.running_state_timer.stop()

        # 本次命令尚未显示运行状态
        self.running_state_visible = False

        # 确保停止按钮处于初始状态
        self.stop_button.setEnabled(False)

        # 更新执行状态
        self.log_status_label.setText("正在执行...")

        # 延迟 180ms 再切换运行按钮状态
        self.running_state_timer.start()

        self.process.start(
            self.adb_path,
            arguments
        )

    def show_running_state(self):
        """命令持续运行超过 180ms，才显示运行状态。"""

        if self.process.state() == QProcess.ProcessState.NotRunning:
            return

        self.running_state_visible = True
        self.set_running_state(True)

    def process_started(self):
        """进程成功启动。"""
        self.log_status_label.setText("正在执行...")

    # ---------------------------------------------------------
    # 输出读取
    # ---------------------------------------------------------

    def read_process_output(self):
        """读取标准输出。"""
        data = self.process.readAllStandardOutput()

        if data.isEmpty():
            return

        raw_data = self.qbytearray_to_bytes(data)

        if not raw_data:
            return

        output = self.stdout_decoder.decode(
            raw_data,
            final=False
        )

        if output:
            self.append_log(
                output,
                newline=False
            )

    def read_process_error_output(self):
        """读取标准错误输出。"""
        data = self.process.readAllStandardError()

        if data.isEmpty():
            return

        raw_data = self.qbytearray_to_bytes(data)

        if not raw_data:
            return

        output = self.stderr_decoder.decode(
            raw_data,
            final=False
        )

        if output:
            self.append_log(
                output,
                newline=False
            )

    def flush_process_output(self):
        """进程结束时读取剩余数据并刷新解码器。"""

        self.read_process_output()
        self.read_process_error_output()

        stdout_tail = self.stdout_decoder.decode(
            b"",
            final=True
        )

        if stdout_tail:
            self.append_log(
                stdout_tail,
                newline=False
            )

        stderr_tail = self.stderr_decoder.decode(
            b"",
            final=True
        )

        if stderr_tail:
            self.append_log(
                stderr_tail,
                newline=False
            )

        self.reset_decoders()

    def process_finished(self, exit_code, exit_status):
        """进程结束。"""

        # 取消延迟任务
        self.running_state_timer.stop()

        # 只有真正显示过运行状态，才恢复按钮
        if self.running_state_visible:
            self.set_running_state(False)

        self.running_state_visible = False

        self.flush_process_output()

        if exit_status == QProcess.ExitStatus.NormalExit:
            if exit_code == 0:
                self.log_status_label.setText("执行完成")
                self.log_status_label.setProperty(
                    "status", "success"
                )

                self.append_log(
                    f"\n[完成] 命令执行结束，退出码：{exit_code}"
                )

            else:
                self.log_status_label.setText("执行异常")
                self.log_status_label.setProperty(
                    "status", "error"
                )

                self.append_log(
                    f"\n[异常] 命令执行结束，退出码：{exit_code}"
                )

        else:
            self.log_status_label.setText("进程异常结束")
            self.log_status_label.setProperty(
                "status", "error"
            )

            self.append_log(
                "\n[异常] ADB 进程异常结束。"
            )

        # 刷新状态标签样式，使颜色立即生效。
        self.log_status_label.style().unpolish(
            self.log_status_label
        )
        self.log_status_label.style().polish(
            self.log_status_label
        )
        self.log_status_label.update()

    def process_error(self, error):
        """处理 QProcess 错误。"""

        if error == QProcess.ProcessError.FailedToStart:

            # 取消延迟任务
            self.running_state_timer.stop()

            # 如果已经显示过运行状态，才恢复按钮
            if self.running_state_visible:
                self.set_running_state(False)

            self.running_state_visible = False

            self.log_status_label.setText("启动失败")
            self.log_status_label.setProperty(
                "status", "error"
            )

            self.log_status_label.style().unpolish(
                self.log_status_label
            )
            self.log_status_label.style().polish(
                self.log_status_label
            )
            self.log_status_label.update()

            self.append_log(
                f"[错误] 无法启动 ADB：{self.process.errorString()}"
            )

        elif error == QProcess.ProcessError.Crashed:
            self.append_log(
                f"[错误] ADB 进程崩溃：{self.process.errorString()}"
            )

        elif error == QProcess.ProcessError.ReadError:
            self.append_log(
                f"[错误] 读取 ADB 输出失败：{self.process.errorString()}"
            )

        elif error == QProcess.ProcessError.WriteError:
            self.append_log(
                f"[错误] 写入 ADB 进程失败：{self.process.errorString()}"
            )

    # ---------------------------------------------------------
    # 停止与日志
    # ---------------------------------------------------------

    def stop_command(self):
        if self.process.state() == QProcess.ProcessState.NotRunning:
            return

        self.append_log(
            "\n[操作] 正在停止命令..."
        )

        self.log_status_label.setText("正在停止...")

        self.process.kill()

    def clear_log(self):
        self.log_output.clear()
        self.log_status_label.setText("等待执行")
        self.log_status_label.setProperty("status", "")

        self.log_status_label.style().unpolish(
            self.log_status_label
        )
        self.log_status_label.style().polish(
            self.log_status_label
        )
        self.log_status_label.update()

    def append_log(self, text, newline=True):
        """
        追加日志。

        newline=True：作为完整日志行追加。
        newline=False：按原始内容追加，不额外插入换行。
        """

        cursor = self.log_output.textCursor()

        cursor.movePosition(
            QTextCursor.MoveOperation.End
        )

        if newline:
            cursor.insertText(text + "\n")
        else:
            cursor.insertText(text)

        self.log_output.setTextCursor(cursor)
        self.log_output.ensureCursorVisible()

    def set_running_state(self, running):
        """
        控制运行状态。

        执行按钮、命令输入框、重新检测按钮保持可用。
        是否允许重复执行由 execute_command() 中的进程状态判断控制。
        停止按钮只在命令持续运行超过 180ms 后启用。
        """

        self.stop_button.setEnabled(running)

    # ---------------------------------------------------------
    # 样式
    # ---------------------------------------------------------

    def setup_style(self):
        self.setFont(
            QFont("Microsoft YaHei", 9)
        )

        self.setStyleSheet("""
            QWidget {
                font-family: "Microsoft YaHei";
                color: #334155;
            }

            QFrame#card {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }

            QLabel#pageTitle {
                font-size: 16px;
                font-weight: bold;
                color: #1e293b;
                border: none;
            }

            QLabel#sectionTitle {
                font-size: 14px;
                font-weight: bold;
                color: #334155;
                border: none;
            }

            QLabel#subTitle {
                font-size: 11px;
                color: #64748b;
                border: none;
            }

            QLabel#tipLabel {
                font-size: 11px;
                color: #94a3b8;
                border: none;
            }

            QLabel#statusLabel {
                font-size: 11px;
                color: #64748b;
                border: none;
                padding: 3px 6px;
            }

            QLabel#statusLabel[status="success"] {
                color: #16a34a;
            }

            QLabel#statusLabel[status="error"] {
                color: #dc2626;
            }

            QLineEdit {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 8px 10px;
                min-height: 20px;
                color: #334155;
                selection-background-color: #bfdbfe;
            }

            QLineEdit:focus {
                border: 1px solid #93c5fd;
            }

            QComboBox {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 7px 10px;
                min-height: 20px;
                color: #334155;
            }

            QComboBox:hover {
                border-color: #93c5fd;
            }

            QComboBox::drop-down {
                border: none;
                width: 24px;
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

            QPushButton:disabled {
                background-color: #f1f5f9;
                border-color: #e2e8f0;
                color: #94a3b8;
            }

            QPushButton#primaryButton {
                background-color: #2563eb;
                border: 1px solid #2563eb;
                color: white;
                font-weight: bold;
                padding: 7px 18px;
            }

            QPushButton#primaryButton:hover {
                background-color: #1d4ed8;
                border-color: #1d4ed8;
            }

            /* 命令卡片 */
            QFrame#commandCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 7px;
            }

            QFrame#commandCard:hover {
                background-color: #f8fbff;
                border: 1px solid #93c5fd;
            }

            QFrame#commandCard[selected="true"] {
                background-color: #eff6ff;
                border: 1px solid #60a5fa;
            }

            QLabel#commandCardName {
                font-size: 12px;
                font-weight: bold;
                color: #334155;
                background-color: transparent;
                border: none;
            }

            QFrame#commandCard[selected="true"] QLabel#commandCardName {
                color: #2563eb;
            }

            QLabel#commandCardDescription {
                font-size: 10px;
                color: #94a3b8;
                background-color: transparent;
                border: none;
            }

            /* 滚动区域外框：边框固定，不随内容滚动 */
            QFrame#commandScrollFrame {
                background-color: white;
                border: 1px solid #e2e8f0;
                border-radius: 5px;
            }

            /* 内层滚动区域不再绘制边框 */
            QScrollArea#commandScrollArea {
                background-color: white;
                border: none;
            }

            QWidget#commandGridWidget {
                background-color: white;
            }

            QPlainTextEdit {
                background-color: white;
                border: 1px solid #e2e8f0;
                border-radius: 5px;
                padding: 8px;
                color: #334155;
                selection-background-color: #bfdbfe;
            }

            QSplitter::handle {
                background-color: transparent;
                width: 8px;
            }

            QSplitter::handle:hover {
                background-color: #e2e8f0;
            }

            QScrollBar:vertical {
                background: #f8fafc;
                width: 8px;
                margin: 0;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical {
                background: #cbd5e1;
                min-height: 25px;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical:hover {
                background: #94a3b8;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
            }

            QScrollBar:horizontal {
                background: #f8fafc;
                height: 8px;
                margin: 0;
                border-radius: 4px;
            }

            QScrollBar::handle:horizontal {
                background: #cbd5e1;
                min-width: 25px;
                border-radius: 4px;
            }

            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {
                width: 0;
            }
        """)

    # ---------------------------------------------------------
    # 资源释放
    # ---------------------------------------------------------

    def closeEvent(self, event):
        # 关闭页面时取消延迟任务
        self.running_state_timer.stop()

        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()
            self.process.waitForFinished(1000)

        super().closeEvent(event)
