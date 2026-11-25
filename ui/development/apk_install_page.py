import os
import shutil
from html import escape

from PySide6.QtCore import QProcess, Qt, QPointF, QTimer, QSettings
from PySide6.QtGui import (
    QFont,
    QColor,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QFileDialog,
    QFrame,
    QPlainTextEdit,
    QSizePolicy,
    QMessageBox,
)


def create_card():
    card = QFrame()
    card.setObjectName("ToolCard")

    return card


class DownArrowLabel(QLabel):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedSize(24, 28)

        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        pen = QPen(QColor("#64748b"))

        pen.setWidthF(1.6)

        pen.setCapStyle(
            Qt.PenCapStyle.RoundCap
        )

        pen.setJoinStyle(
            Qt.PenJoinStyle.RoundJoin
        )

        painter.setPen(pen)

        center_x = self.width() / 2
        center_y = self.height() / 2

        painter.drawPolyline([
            QPointF(center_x - 4, center_y - 1),
            QPointF(center_x, center_y + 3),
            QPointF(center_x + 4, center_y - 1)
        ])

        painter.end()


class ArrowComboBox(QComboBox):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.arrow = DownArrowLabel(self)

        self.update_arrow_position()

    def update_arrow_position(self):
        self.arrow.move(
            self.width() - self.arrow.width(),
            (self.height() - self.arrow.height()) // 2
        )

        self.arrow.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)

        self.update_arrow_position()


def parse_devices(output):
    devices = []

    for line in output.splitlines():

        line = line.strip()

        if not line:
            continue

        if line.startswith("List of devices"):
            continue

        parts = line.split()

        if (
                len(parts) >= 2
                and parts[1] == "device"
        ):
            devices.append(parts[0])

    return devices


class ApkInstallPage(QWidget):
    DEFAULT_DIR = r"C:\Users\1\Desktop\scanqtone"

    MODES = {
        "测试版安装": {
            "settings_group": "apk_install/test",
            "suffix": ".apk",
            "description": "*关键字*.apk",
        },
        "正式版安装": {
            "settings_group": "apk_install/release",
            "suffix": ".apk",
            "description": "*关键字*.apk",
        },
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        self.log_status = None
        self.log_output = None
        self.stop_button = None
        self.clear_button = None
        self.reset_config_button = None
        self.match_status = None
        self.install_button = None
        self.browse_button = None
        self.search_button = None
        self.device_combo = None
        self.keyword_input = None
        self.mode_keyword_input = None
        self.mode_keyword_save_button = None
        self.saved_mode_keyword = ""
        self.path_input = None
        self.device_status = None
        self.refresh_button = None
        self.mode_description = None
        self.mode_combo = None

        # 使用 QSettings 保存配置，Windows 下默认写入注册表
        self.settings = QSettings("QTone", "WinToolBox")

        self.adb_path = (
                shutil.which("adb")
                or shutil.which("adb.exe")
        )

        self.process = QProcess(self)

        self.process.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels
        )

        self.process.readyReadStandardOutput.connect(
            self.read_process_output
        )

        self.process.finished.connect(
            self.on_process_finished
        )

        self.process.errorOccurred.connect(
            self.on_process_error
        )

        self.current_task = None
        self.process_output = ""

        self.devices = []
        self.matched_apks = []

        self.install_queue = []
        self.current_apk = None

        self.install_total = 0
        self.install_success = 0
        self.install_failed = 0

        self.stop_requested = False

        self.init_ui()
        self.setup_style()

        if self.adb_path:

            self.append_log(
                f"ADB 路径：{self.adb_path}"
            )

            self.detect_devices()

        else:

            self.append_log(
                "未找到 ADB，请检查 Android SDK Platform-Tools 环境变量"
            )

            self.device_status.setText(
                "ADB 不可用"
            )

    # =====================================================
    # UI
    # =====================================================

    def init_ui(self):

        self.setObjectName("ApkInstallPage")

        root = QVBoxLayout(self)

        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # 页面标题
        header = QHBoxLayout()

        title_layout = QVBoxLayout()
        title_layout.setSpacing(4)

        header.addLayout(title_layout)
        header.addStretch()

        root.addLayout(header)

        # =================================================
        # 顶部区域：安装模式 + 设备选择
        # =================================================

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        # 安装模式
        mode_card = create_card()

        mode_layout = QVBoxLayout(mode_card)
        mode_layout.setContentsMargins(12, 12, 12, 12)
        mode_layout.setSpacing(12)

        mode_title = QLabel("安装场景")
        mode_title.setObjectName("SectionTitle")

        mode_layout.addWidget(mode_title)

        mode_row = QHBoxLayout()

        self.mode_combo = ArrowComboBox()

        self.mode_combo.addItems(
            list(self.MODES.keys())
        )

        self.mode_combo.setMinimumHeight(38)

        self.mode_combo.currentTextChanged.connect(
            self.on_mode_changed
        )

        mode_row.addWidget(
            self.mode_combo,
            1
        )

        # 场景关键字输入框
        self.mode_keyword_input = QLineEdit()

        self.mode_keyword_input.setPlaceholderText(
            "设置 APK 匹配关键字"
        )

        mode_row.addWidget(
            self.mode_keyword_input,
            1
        )

        # 保存按钮
        self.mode_keyword_save_button = QPushButton(
            "保存"
        )

        self.mode_keyword_save_button.setObjectName(
            "ModeKeywordSaveButton"
        )

        self.mode_keyword_save_button.setEnabled(False)

        self.mode_keyword_save_button.clicked.connect(
            self.save_mode_keyword
        )

        self.mode_keyword_input.textChanged.connect(
            self.update_mode_keyword_save_state
        )

        mode_row.addWidget(
            self.mode_keyword_save_button
        )

        mode_layout.addLayout(mode_row)

        self.mode_description = QLabel()
        self.mode_description.setObjectName("HintLabel")

        mode_layout.addWidget(
            self.mode_description
        )

        top_row.addWidget(mode_card, 1)

        # 设备选择
        device_card = create_card()

        device_layout = QVBoxLayout(device_card)
        device_layout.setContentsMargins(12, 12, 12, 12)
        device_layout.setSpacing(11)

        device_title = QLabel("设备选择")
        device_title.setObjectName("SectionTitle")

        device_layout.addWidget(device_title)

        device_row = QHBoxLayout()

        self.device_combo = ArrowComboBox()

        self.device_combo.setMinimumHeight(38)

        self.device_combo.setPlaceholderText(
            "请选择 Android 设备"
        )

        self.refresh_button = QPushButton("刷新设备")

        self.refresh_button.setObjectName(
            "SecondaryButton"
        )

        self.refresh_button.clicked.connect(
            self.detect_devices
        )

        device_row.addWidget(
            self.device_combo,
            1
        )

        device_row.addWidget(
            self.refresh_button
        )

        device_layout.addLayout(device_row)

        self.device_status = QLabel(
            "等待检测设备"
        )

        self.device_status.setObjectName(
            "HintLabel"
        )

        device_layout.addWidget(
            self.device_status
        )

        top_row.addWidget(device_card, 1)

        root.addLayout(top_row)

        # =================================================
        # APK 搜索：目录 + 关键字，分别使用独立卡片
        # =================================================

        search_row = QHBoxLayout()
        search_row.setSpacing(12)

        # APK 目录卡片
        path_card = create_card()

        path_layout = QVBoxLayout(path_card)
        path_layout.setContentsMargins(12, 12, 12, 12)
        path_layout.setSpacing(12)

        path_title = QLabel("APK 目录")
        path_title.setObjectName("SectionTitle")

        path_layout.addWidget(path_title)

        path_row = QHBoxLayout()

        self.path_input = QLineEdit()
        self.path_input.setObjectName("PathInput")

        self.path_input.setPlaceholderText(
            "请选择 APK 所在目录"
        )

        self.browse_button = QPushButton(
            "选择目录"
        )

        self.browse_button.setObjectName(
            "SecondaryButton"
        )

        self.browse_button.clicked.connect(
            self.select_directory
        )

        path_row.addWidget(
            self.path_input,
            1
        )

        path_row.addWidget(
            self.browse_button
        )

        path_layout.addLayout(path_row)

        search_row.addWidget(path_card, 1)

        # 搜索关键字卡片
        keyword_card = create_card()

        keyword_layout = QVBoxLayout(keyword_card)
        keyword_layout.setContentsMargins(12, 12, 12, 12)
        keyword_layout.setSpacing(12)

        # 标题和匹配状态放在同一行
        keyword_header = QHBoxLayout()

        keyword_title = QLabel(
            "版本号或搜索关键字"
        )
        keyword_title.setObjectName("SectionTitle")

        self.match_status = QLabel(
            "请输入关键字并查找 APK"
        )

        self.match_status.setObjectName(
            "HintLabel"
        )

        keyword_header.addWidget(
            keyword_title
        )

        keyword_header.addStretch()

        keyword_header.addWidget(
            self.match_status
        )

        keyword_layout.addLayout(keyword_header)

        keyword_row = QHBoxLayout()

        self.keyword_input = QLineEdit()

        self.keyword_input.setPlaceholderText(
            "例如：2.2.20"
        )

        self.keyword_input.returnPressed.connect(
            self.search_apks
        )

        self.search_button = QPushButton(
            "查找 APK"
        )

        self.search_button.setObjectName(
            "PrimaryButton"
        )

        self.search_button.clicked.connect(
            self.search_apks
        )

        keyword_row.addWidget(
            self.keyword_input,
            1
        )

        keyword_row.addWidget(
            self.search_button
        )

        keyword_layout.addLayout(keyword_row)

        search_row.addWidget(keyword_card, 1)

        root.addLayout(search_row)

        # =================================================
        # 操作区域
        # =================================================

        operation_card = create_card()

        operation_layout = QHBoxLayout(
            operation_card
        )

        operation_layout.setContentsMargins(
            12, 12, 12, 12
        )

        self.install_button = QPushButton(
            "安装匹配的 APK"
        )

        self.install_button.setObjectName(
            "PrimaryButton"
        )

        self.install_button.clicked.connect(
            self.install_apks
        )

        self.stop_button = QPushButton("停止")

        self.stop_button.setObjectName(
            "DangerButton"
        )

        self.stop_button.setEnabled(False)

        self.stop_button.clicked.connect(
            self.stop_install
        )

        self.reset_config_button = QPushButton(
            "重置配置"
        )

        self.reset_config_button.setObjectName(
            "SecondaryButton"
        )

        self.reset_config_button.clicked.connect(
            self.reset_config
        )

        self.clear_button = QPushButton(
            "清空日志"
        )

        self.clear_button.setObjectName(
            "SecondaryButton"
        )

        self.clear_button.clicked.connect(
            self.clear_log
        )

        operation_layout.addWidget(
            self.install_button
        )

        operation_layout.addWidget(
            self.stop_button
        )

        operation_layout.addStretch()

        operation_layout.addWidget(
            self.reset_config_button
        )

        operation_layout.addWidget(
            self.clear_button
        )

        root.addWidget(operation_card)

        # =================================================
        # 日志区域
        # =================================================

        log_card = create_card()

        log_layout = QVBoxLayout(log_card)

        log_layout.setContentsMargins(
            12, 12, 12, 12
        )

        log_layout.setSpacing(10)

        log_header = QHBoxLayout()

        log_title = QLabel("执行日志")
        log_title.setObjectName("SectionTitle")

        self.log_status = QLabel("就绪")
        self.log_status.setObjectName("HintLabel")

        log_header.addWidget(log_title)
        log_header.addStretch()
        log_header.addWidget(self.log_status)

        log_layout.addLayout(log_header)

        self.log_output = QPlainTextEdit()

        self.log_output.setReadOnly(True)
        self.log_output.setMinimumHeight(120)
        self.log_output.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Ignored
        )
        self.log_output.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn
        )

        self.log_output.setPlaceholderText(
            "设备检测、APK 搜索和安装信息将在这里显示"
        )

        self.log_output.setFont(
            QFont("Consolas", 10)
        )

        log_layout.addWidget(
            self.log_output,
            1
        )

        root.addWidget(
            log_card,
            1
        )

        self.on_mode_changed(
            self.mode_combo.currentText()
        )

    # =====================================================
    # 样式
    # =====================================================

    def setup_style(self):

        self.setStyleSheet("""
            QWidget#ApkInstallPage {
                background-color: #f5f7fb;
                color: #263445;
                font-family: "Microsoft YaHei";
                font-size: 13px;
            }

            QLabel#PageTitle {
                font-size: 21px;
                font-weight: bold;
                color: #202d3d;
            }

            QLabel#PageSubtitle {
                color: #8995a5;
                font-size: 12px;
            }

            QLabel#SectionTitle {
                font-size: 15px;
                font-weight: bold;
                color: #29384a;
            }

            QLabel#HintLabel {
                color: #8995a5;
                font-size: 12px;
            }

            QFrame#ToolCard {
                background-color: white;
                border: 1px solid #e8edf4;
                border-radius: 10px;
            }

            QLineEdit, QComboBox {
                background-color: white;
                border: 1px solid #dce3ed;
                border-radius: 6px;
                padding: 7px 10px;
                padding-right: 24px;
                color: #263445;
                min-height: 22px;
            }

            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #4388e8;
            }

            QLineEdit#PathInput[invalid="true"] {
                border: 1px solid #e05252;
                background-color: #fff5f5;
                color: #dc514b;
            }

            QLineEdit#PathInput[invalid="true"]:focus {
                border: 1px solid #e05252;
            }

            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 24px;
                border: none;
                background: transparent;
            }

            QComboBox::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
            }

            QPushButton {
                border: none;
                border-radius: 6px;
                padding: 8px 17px;
                min-height: 22px;
                font-weight: bold;
            }

            QPushButton#PrimaryButton {
                background-color: #3478e5;
                color: white;
            }

            QPushButton#PrimaryButton:hover {
                background-color: #2869d2;
            }

            QPushButton#SecondaryButton {
                background-color: #edf2f8;
                color: #46566b;
            }

            QPushButton#SecondaryButton:hover {
                background-color: #e1e9f3;
            }

            QPushButton#ModeKeywordSaveButton {
                background-color: #3478e5;
                color: white;
            }

            QPushButton#ModeKeywordSaveButton:hover {
                background-color: #2869d2;
            }

            QPushButton#ModeKeywordSaveButton:disabled {
                background-color: #f3f5f8;
                color: #c0c7d1;
            }

            QPushButton#DangerButton {
                background-color: #fff0ef;
                color: #dc514b;
            }

            QPushButton#DangerButton:hover {
                background-color: #ffe2df;
            }

            QPushButton:disabled {
                background-color: #e7ebf1;
                color: #a3adba;
            }

            QPlainTextEdit {
                background-color: #fafbfd;
                border: 1px solid #e8edf4;
                border-radius: 6px;
                padding: 9px;
                color: #344256;
                selection-background-color: #c9ddfb;
            }
        """)

    # =====================================================
    # 模式配置
    # =====================================================

    def current_mode(self):

        return self.mode_combo.currentText()

    def current_mode_config(self):

        return self.MODES[
            self.current_mode()
        ]

    def on_mode_changed(self, mode):

        if self.is_busy():
            return

        self.matched_apks = []

        self.match_status.setText(
            "请输入关键字并查找 APK"
        )

        self.load_mode_config()

        self.append_log("")
        self.append_log(
            f"切换安装场景：{mode}"
        )

    def load_mode_config(self):

        config = self.current_mode_config()
        settings_group = config["settings_group"]

        current_dir = self.settings.value(
            f"{settings_group}/directory",
            self.DEFAULT_DIR
        )

        current_keyword = self.settings.value(
            f"{settings_group}/keyword",
            ""
        )

        current_dir = str(current_dir or "")
        current_keyword = str(current_keyword or "")

        self.saved_mode_keyword = current_keyword

        self.mode_keyword_input.setText(
            current_keyword
        )

        if os.path.isdir(current_dir):

            self.path_input.setText(current_dir)

            self.set_directory_invalid(False)

        else:

            self.path_input.clear()

            self.set_directory_invalid(True)

            self.append_log(
                f"已保存的 APK 目录不存在：{current_dir or '未设置'}"
            )

            self.append_log(
                "请重新选择 APK 搜索目录"
            )

        self.update_mode_keyword_hint()
        self.update_mode_keyword_save_state()

    def set_directory_invalid(self, invalid):

        self.path_input.setProperty(
            "invalid",
            invalid
        )

        if invalid:

            self.path_input.setPlaceholderText(
                "请重新选择 APK 目录"
            )

        else:

            self.path_input.setPlaceholderText(
                "请选择 APK 所在目录"
            )

        self.path_input.style().unpolish(
            self.path_input
        )

        self.path_input.style().polish(
            self.path_input
        )

        self.path_input.update()

    def update_mode_keyword_hint(self):

        config = self.current_mode_config()

        keyword = self.saved_mode_keyword.strip()

        keyword_text = keyword if keyword else "未设置"

        if keyword:
            keyword_display = (
                f'<span style="color: #16a34a;">'
                f'{escape(keyword_text)}'
                f'</span>'
            )
        else:
            keyword_display = (
                f'<span>{escape(keyword_text)}</span>'
            )

        self.mode_description.setText(
            f"匹配规则：{config['description']}"
            f"&nbsp;&nbsp;&nbsp;&nbsp;"
            f"当前关键字：{keyword_display}"
        )

        self.mode_description.setToolTip(
            f"当前场景已保存的匹配关键字：{keyword_text}"
        )

    def update_mode_keyword_save_state(self):

        current_keyword = self.mode_keyword_input.text().strip()

        saved_keyword = self.saved_mode_keyword.strip()

        self.mode_keyword_save_button.setEnabled(
            current_keyword != saved_keyword
        )

    def save_mode_keyword(self):

        current_keyword = self.mode_keyword_input.text().strip()

        if current_keyword == self.saved_mode_keyword.strip():
            self.mode_keyword_save_button.setEnabled(False)
            return

        old_keyword = self.saved_mode_keyword

        self.saved_mode_keyword = current_keyword

        if self.save_mode_config():

            self.update_mode_keyword_hint()
            self.update_mode_keyword_save_state()

            self.append_log(
                f"{self.current_mode()}匹配关键字已保存："
                f"{current_keyword if current_keyword else '未设置'}"
            )

        else:

            self.saved_mode_keyword = old_keyword
            self.update_mode_keyword_save_state()

    def save_mode_config(self):

        config = self.current_mode_config()
        settings_group = config["settings_group"]

        current_dir = self.path_input.text().strip()

        # 只有目录有效时才更新保存的目录，
        # 避免目录失效期间保存关键字时覆盖原目录配置。
        if current_dir and os.path.isdir(current_dir):
            self.settings.setValue(
                f"{settings_group}/directory",
                current_dir
            )

        self.settings.setValue(
            f"{settings_group}/keyword",
            self.saved_mode_keyword
        )

        self.settings.sync()

        if self.settings.status() != QSettings.Status.NoError:
            self.append_log(
                "保存配置失败，请检查系统注册表写入权限"
            )

            return False

        return True

    def reset_config(self):

        if self.is_busy():
            return

        # 使用自定义 QMessageBox，避免系统深色主题导致弹框变黑
        msg_box = QMessageBox(self)

        msg_box.setWindowTitle("重置配置")

        msg_box.setText(
            "确定要重置 APK 安装配置吗\n\n"
            "将清除测试版和正式版的 APK 目录及场景匹配关键字"
        )

        msg_box.setIcon(
            QMessageBox.Icon.Question
        )

        reset_button = msg_box.addButton(
            "重置",
            QMessageBox.ButtonRole.YesRole
        )

        cancel_button = msg_box.addButton(
            "等下",
            QMessageBox.ButtonRole.NoRole
        )

        msg_box.setDefaultButton(
            cancel_button
        )

        msg_box.setStyleSheet("""
            QMessageBox {
                background-color: #ffffff;
                color: #263445;
            }

            QMessageBox QLabel {
                color: #263445;
                background-color: transparent;
                font-size: 13px;
            }

            QMessageBox QPushButton {
                background-color: #edf2f8;
                color: #46566b;
                border: none;
                border-radius: 6px;
                padding: 7px 18px;
                min-width: 55px;
                text-align: center;
            }

            QMessageBox QPushButton:hover {
                background-color: #e1e9f3;
            }
        """)

        msg_box.exec()

        if msg_box.clickedButton() != reset_button:
            return

        self.settings.remove("apk_install")
        self.settings.sync()

        if self.settings.status() != QSettings.Status.NoError:
            QMessageBox.warning(
                self,
                "重置失败",
                "配置清理失败，请检查系统注册表写入权限。"
            )

            return

        self.saved_mode_keyword = ""

        self.matched_apks.clear()

        self.keyword_input.clear()

        self.load_mode_config()

        self.match_status.setText(
            "请输入关键字并查找 APK"
        )

        self.append_log("")
        self.append_log("APK 安装配置已重置")

    # =====================================================
    # 日志
    # =====================================================

    def _scroll_log_to_bottom(self):
        scrollbar = self.log_output.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def append_log(self, message):

        scrollbar = self.log_output.verticalScrollBar()
        was_at_bottom = (
                scrollbar.value() >= scrollbar.maximum() - 4
        )

        self.log_output.appendPlainText(
            str(message)
        )

        if was_at_bottom:
            QTimer.singleShot(0, self._scroll_log_to_bottom)

    def clear_log(self):

        self.log_output.clear()

    # =====================================================
    # ADB 设备检测
    # =====================================================

    def detect_devices(self):

        if self.is_busy():
            return

        if not self.adb_path:

            if self.device_status.text() != "ADB 不可用":
                self.device_status.setText(
                    "ADB 不可用"
                )

            self.append_log(
                "未找到 ADB，请检查环境变量"
            )

            return

        # 不在检测开始时清空设备列表，
        # 也不切换状态文字，避免界面出现不必要的闪动。

        self.append_log(
            "正在检测已连接的 Android 设备"
        )

        started = self.start_process(
            "detect",
            ["devices"]
        )

        if not started:
            self.append_log(
                "ADB 设备检测未能启动"
            )

    # =====================================================
    # APK 目录
    # =====================================================

    def select_directory(self):

        directory = QFileDialog.getExistingDirectory(
            self,
            "选择 APK 搜索目录",
            self.path_input.text()
            if os.path.isdir(self.path_input.text())
            else os.path.expanduser("~")
        )

        if directory:
            self.path_input.setText(directory)

            self.set_directory_invalid(False)

            self.save_mode_config()

    # =====================================================
    # APK 搜索
    # =====================================================

    def search_apks(self):

        if self.is_busy():
            return

        directory = self.path_input.text().strip()

        keyword = (
            self.keyword_input.text().strip()
            .replace(" ", "")
        )

        mode_keyword = (
            self.mode_keyword_input.text().strip()
            .replace(" ", "")
        )

        self.matched_apks = []

        if not os.path.isdir(directory):
            self.path_input.clear()

            self.set_directory_invalid(True)

            self.match_status.setText(
                "APK 搜索目录不存在"
            )

            self.append_log(
                f"目录不存在：{directory}"
            )

            return

        if not keyword:
            self.match_status.setText(
                "搜索关键字不能为空"
            )

            return

        mode = self.current_mode()

        config = self.current_mode_config()

        try:

            for filename in os.listdir(directory):

                lower_name = filename.lower()

                if not lower_name.endswith(".apk"):
                    continue

                if keyword.lower() not in lower_name:
                    continue

                if (
                        mode_keyword
                        and mode_keyword.lower() not in lower_name
                ):
                    continue

                if (
                        mode == "测试版安装"
                        and not lower_name.endswith(".apk")
                ):
                    continue

                full_path = os.path.join(
                    directory,
                    filename
                )

                if os.path.isfile(full_path):
                    self.matched_apks.append(
                        full_path
                    )

        except OSError as e:

            self.append_log(
                f"搜索 APK 失败：{e}"
            )

            return

        self.matched_apks.sort(
            key=lambda path: os.path.basename(path).lower()
        )

        count = len(self.matched_apks)

        self.append_log("")
        self.append_log(
            f"搜索场景：{mode}"
        )

        self.append_log(
            f"搜索规则：{config['description']}"
        )

        if mode_keyword:
            self.append_log(
                f"场景匹配关键字：{mode_keyword}"
            )

        self.append_log(
            f"本次搜索关键字：{keyword}"
        )

        if count == 0:
            self.match_status.setText(
                f"没有找到包含「{keyword}」的 APK"
            )

            self.append_log(
                f"没有找到匹配文件：{config['description']}"
            )

            return

        self.match_status.setText(
            f"找到 {count} 个匹配 APK"
        )

        self.append_log(
            f"找到 {count} 个匹配 APK："
        )

        for apk_path in self.matched_apks:
            self.append_log(
                f"  {os.path.basename(apk_path)}"
            )

    # =====================================================
    # QProcess
    # =====================================================

    def start_process(self, task, arguments):

        if not self.adb_path:
            return False

        if (
                self.process.state()
                != QProcess.ProcessState.NotRunning
        ):
            return False

        self.current_task = task
        self.process_output = ""

        self.process.start(
            self.adb_path,
            arguments
        )

        return True

    def read_process_output(self):

        data = self.process.readAllStandardOutput()

        output = bytes(
            data.data()
        ).decode(
            "utf-8",
            errors="replace"
        )

        if not output:
            return

        normalized = output.replace("\r\n", "\n").replace("\r", "\n")
        self.process_output += normalized

        text = normalized.rstrip("\n")
        if text:
            self.append_log(text)

    # =====================================================
    # 进程完成
    # =====================================================

    def on_process_finished(
            self,
            exit_code,
            _exit_status
    ):

        self.read_process_output()

        task = self.current_task

        self.current_task = None

        if task == "detect":

            self.handle_device_result(
                exit_code
            )

        elif task == "install":

            if exit_code == 0:

                self.install_success += 1

                self.append_log(
                    f"安装成功：{os.path.basename(self.current_apk)}"
                )

            else:

                self.install_failed += 1

                self.append_log(
                    f"安装失败：{os.path.basename(self.current_apk)}"
                )

                self.append_log(
                    f"ADB 退出码：{exit_code}"
                )

            self.current_apk = None

            if self.stop_requested:

                self.finish_install()

            else:

                self.install_next()

        elif task == "stopping":

            self.current_apk = None

            self.finish_install()

    def handle_device_result(self, exit_code):

        # ADB 执行失败时保留原有设备列表，
        # 避免一次检测异常导致已有选择被清空。
        if exit_code != 0:

            if self.device_status.text() != "ADB 设备检测失败":
                self.device_status.setText(
                    "ADB 设备检测失败"
                )

            self.append_log(
                f"adb devices 执行失败，退出码：{exit_code}"
            )

            return

        new_devices = parse_devices(
            self.process_output
        )

        # 只有设备列表真正发生变化时，才更新下拉框。
        if new_devices != self.devices:

            old_selected_device = self.device_combo.currentData()

            self.device_combo.blockSignals(True)

            self.device_combo.clear()

            for device in new_devices:
                self.device_combo.addItem(
                    device,
                    device
                )

            # 尽量保留之前选中的设备。
            if old_selected_device in new_devices:

                index = self.device_combo.findData(
                    old_selected_device
                )

                if index >= 0:
                    self.device_combo.setCurrentIndex(index)

            self.device_combo.blockSignals(False)

            self.devices = new_devices

        if not self.devices:

            status_text = "未检测到可用设备"

            if self.device_status.text() != status_text:
                self.device_status.setText(status_text)

            self.append_log(
                "未检测到处于 device 状态的设备"
            )

            return

        if len(self.devices) == 1:

            status_text = (
                f"检测到 1 台设备，已自动选中：{self.devices[0]}"
            )

        else:

            status_text = (
                f"检测到 {len(self.devices)} 台设备，请选择目标设备"
            )

        if self.device_status.text() != status_text:
            self.device_status.setText(status_text)

        self.append_log(
            f"设备检测完成，共 {len(self.devices)} 台"
        )

    def on_process_error(self, error):

        if error == QProcess.ProcessError.FailedToStart:

            self.append_log(
                "ADB 启动失败，请检查 ADB 路径"
            )

            task = self.current_task

            self.current_task = None

            if task == "install":

                self.install_failed += 1

                self.current_apk = None

                if self.stop_requested:

                    self.finish_install()

                else:

                    self.install_next()

            elif task == "detect":

                if self.device_status.text() != "设备检测失败":
                    self.device_status.setText(
                        "设备检测失败"
                    )

    # =====================================================
    # 安装
    # =====================================================

    def install_apks(self):

        if self.is_busy():
            return

        if not self.adb_path:
            self.append_log(
                "ADB 不可用"
            )

            return

        if not self.matched_apks:
            self.search_apks()

        if not self.matched_apks:
            return

        device = self.device_combo.currentData()

        if not device:
            self.append_log(
                "请先检测并选择 Android 设备"
            )

            return

        self.install_queue = list(
            self.matched_apks
        )

        self.install_total = len(
            self.install_queue
        )

        self.install_success = 0
        self.install_failed = 0

        self.stop_requested = False

        self.set_busy(True)

        self.append_log("")
        self.append_log("=" * 55)

        self.append_log(
            f"安装模式：{self.current_mode()}"
        )

        self.append_log(
            f"目标设备：{device}"
        )

        self.append_log(
            f"待安装 APK：{self.install_total} 个"
        )

        self.install_next()

    def install_next(self):

        if self.stop_requested:
            self.finish_install()

            return

        if not self.install_queue:
            self.finish_install()

            return

        device = self.device_combo.currentData()

        self.current_apk = self.install_queue.pop(0)

        filename = os.path.basename(
            self.current_apk
        )

        self.append_log("")
        self.append_log("-" * 55)

        self.append_log(
            f"正在安装：{filename}"
        )

        self.append_log(
            f"目标设备：{device}"
        )

        self.log_status.setText(
            f"正在安装，剩余 {len(self.install_queue)} 个"
        )

        self.start_process(
            "install",
            [
                "-s",
                device,
                "install",
                "-r",
                self.current_apk
            ]
        )

    # =====================================================
    # 停止安装
    # =====================================================

    def stop_install(self):

        self.stop_requested = True

        self.install_queue.clear()

        self.stop_button.setEnabled(False)

        self.append_log(
            "已请求停止安装，正在结束当前 ADB 命令..."
        )

        if (
                self.process.state()
                != QProcess.ProcessState.NotRunning
        ):

            self.current_task = "stopping"

            self.process.kill()

        else:

            self.finish_install()

    def finish_install(self):

        self.install_queue.clear()

        self.current_apk = None

        self.set_busy(False)

        self.append_log("")
        self.append_log("=" * 55)

        if self.stop_requested:

            self.append_log(
                "安装任务已停止"
            )

        else:

            self.append_log(
                "安装任务执行完毕"
            )

        self.append_log(
            f"总数：{self.install_total}，"
            f"成功：{self.install_success}，"
            f"失败：{self.install_failed}"
        )

    # =====================================================
    # 状态管理
    # =====================================================

    def is_busy(self):

        return (
                self.process.state()
                != QProcess.ProcessState.NotRunning
                or self.current_task == "install"
        )

    def set_busy(self, busy):

        self.mode_combo.setEnabled(not busy)

        self.mode_keyword_input.setEnabled(not busy)

        self.mode_keyword_save_button.setEnabled(
            not busy
            and self.mode_keyword_input.text().strip()
            != self.saved_mode_keyword.strip()
        )

        self.device_combo.setEnabled(not busy)

        self.refresh_button.setEnabled(not busy)

        self.path_input.setEnabled(not busy)

        self.browse_button.setEnabled(not busy)

        self.keyword_input.setEnabled(not busy)

        self.search_button.setEnabled(not busy)

        self.install_button.setEnabled(not busy)

        self.reset_config_button.setEnabled(not busy)

        self.stop_button.setEnabled(busy)

        self.log_status.setText(
            "正在执行" if busy else "就绪"
        )
