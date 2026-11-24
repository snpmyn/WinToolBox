import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QProcess, QUrl, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QPlainTextEdit,
    QSplitter,
    QFileDialog,
    QScrollArea,
    QDialog,
    QDialogButtonBox,
    QMessageBox,
    QTextBrowser,
)

# ==================================================
# ADB 常用命令
# ==================================================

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
    ("屏幕显示", "获取屏幕截图", "adb shell screencap -p /sdcard/screen.png", "将截图保存到设备 /sdcard/screen.png。"),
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


class CommandPickerDialog(QDialog):
    """ADB 常用命令选择卡片"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.selected_command = ""
        self.current_category = "全部命令"

        self.setWindowTitle("选择常用命令")
        self.resize(820, 640)
        self.setMinimumSize(700, 500)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(12)

        title = QLabel("ADB 常用命令")
        title.setStyleSheet("""
            QLabel {
                color: #1e293b;
                font-size: 16px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        main_layout.addWidget(title)

        description = QLabel(
            "选择命令后将自动填入命令输入框，不会立即执行"
        )
        description.setStyleSheet("""
            QLabel {
                color: #64748b;
                font-size: 11px;
                background: transparent;
                border: none;
            }
        """)
        main_layout.addWidget(description)

        # 分类区域
        category_scroll = QScrollArea()
        category_scroll.setWidgetResizable(True)
        category_scroll.setFixedHeight(54)
        category_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        category_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        category_frame = QFrame()
        category_frame.setStyleSheet("""
            QFrame {
                background-color: #f8fafc;
                border: 1px solid #e8edf3;
                border-radius: 7px;
            }
        """)

        category_layout = QHBoxLayout(category_frame)
        category_layout.setContentsMargins(9, 7, 9, 7)
        category_layout.setSpacing(6)

        self.category_group = None
        self.category_buttons = {}

        for category in CATEGORIES:
            button = QPushButton(category)
            button.setCheckable(True)
            button.setFixedHeight(32)

            button.setStyleSheet("""
                QPushButton {
                    background-color: white;
                    border: 1px solid #dce3ec;
                    border-radius: 5px;
                    padding: 5px 9px;
                    color: #475569;
                    font-size: 11px;
                }

                QPushButton:checked {
                    background-color: #2563eb;
                    border-color: #2563eb;
                    color: white;
                }

                QPushButton:hover {
                    border-color: #93c5fd;
                }
            """)

            self.category_buttons[category] = button

            button.clicked.connect(
                lambda checked=False, value=category:
                self.select_category(value)
            )

            category_layout.addWidget(button)

        category_layout.addStretch()

        self.category_buttons["全部命令"].setChecked(True)

        category_scroll.setWidget(category_frame)
        main_layout.addWidget(category_scroll)

        # 命令列表
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.list_widget = QWidget()

        self.list_layout = QVBoxLayout(self.list_widget)

        # 右侧增加内边距，避免列表内容贴近滚动条
        self.list_layout.setContentsMargins(2, 2, 12, 2)

        self.list_layout.setSpacing(8)

        self.scroll_area.setWidget(self.list_widget)
        main_layout.addWidget(self.scroll_area, 1)

        # 底部
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch()

        close_button = QPushButton("关闭")
        close_button.setFixedSize(90, 34)

        # 按钮文本水平、垂直居中
        close_button.setStyleSheet("""
            QPushButton {
                text-align: center;
                padding: 0px;
            }
        """)

        close_button.clicked.connect(self.reject)

        bottom_layout.addWidget(close_button)
        main_layout.addLayout(bottom_layout)

        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                font-family: "Microsoft YaHei";
            }

            QScrollArea {
                background: transparent;
                border: none;
            }

            QScrollArea > QWidget > QWidget {
                background: transparent;
            }

            QPushButton {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 6px 12px;
                color: #475569;
            }

            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }

            QPushButton#primaryButton {
                background-color: #2563eb;
                color: white;
                border: 1px solid #2563eb;
            }

            QPushButton#primaryButton:hover {
                background-color: #1d4ed8;
                border-color: #1d4ed8;
                color: white;
            }
        """)

        self.render_commands()

    def select_category(self, category):

        self.current_category = category

        for name, button in self.category_buttons.items():
            button.setChecked(name == category)

        self.render_commands()

        self.scroll_area.verticalScrollBar().setValue(0)

    def clear_command_list(self):

        while self.list_layout.count():

            item = self.list_layout.takeAt(0)

            widget = item.widget()

            if widget is not None:
                widget.hide()
                widget.deleteLater()

    def render_commands(self):

        self.clear_command_list()

        if self.current_category == "全部命令":
            commands = COMMANDS
        else:
            commands = [
                item for item in COMMANDS
                if item[0] == self.current_category
            ]

        for category, name, command, description in commands:
            card = QFrame()
            card.setObjectName("commandCard")
            card.setStyleSheet("""
                QFrame#commandCard {
                    background-color: white;
                    border: 1px solid #e8edf3;
                    border-radius: 7px;
                }
            """)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 10, 12, 10)
            card_layout.setSpacing(7)

            # 名称和分类
            header_layout = QHBoxLayout()

            name_label = QLabel(name)
            name_label.setStyleSheet("""
                QLabel {
                    color: #1e293b;
                    font-size: 12px;
                    font-weight: bold;
                    background: transparent;
                    border: none;
                }
            """)
            header_layout.addWidget(name_label)

            category_label = QLabel(category)
            category_label.setStyleSheet("""
                QLabel {
                    color: #2563eb;
                    background-color: #eff6ff;
                    border-radius: 4px;
                    padding: 3px 7px;
                    font-size: 10px;
                }
            """)
            header_layout.addWidget(category_label)
            header_layout.addStretch()

            card_layout.addLayout(header_layout)

            # 命令内容
            command_layout = QHBoxLayout()
            command_layout.setSpacing(8)

            command_label = QLabel(command)
            command_label.setTextFormat(
                Qt.TextFormat.PlainText
            )
            command_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            command_label.setWordWrap(True)
            command_label.setStyleSheet("""
                QLabel {
                    background-color: #f8fafc;
                    border: 1px solid #edf0f4;
                    border-radius: 4px;
                    padding: 7px 9px;
                    color: #334155;
                    font-family: Consolas;
                    font-size: 11px;
                }
            """)

            command_layout.addWidget(command_label, 1)

            select_button = QPushButton("选择")
            select_button.setObjectName("primaryButton")
            select_button.setFixedSize(65, 31)

            # 按钮文本水平、垂直居中
            select_button.setStyleSheet("""
                QPushButton {
                    text-align: center;
                    padding: 0px;
                }
            """)

            select_button.clicked.connect(
                lambda checked=False, value=command:
                self.choose_command(value)
            )

            command_layout.addWidget(select_button)
            card_layout.addLayout(command_layout)

            # 说明
            description_label = QLabel(description)
            description_label.setWordWrap(True)
            description_label.setStyleSheet("""
                QLabel {
                    color: #94a3b8;
                    font-size: 10px;
                    background: transparent;
                    border: none;
                }
            """)

            card_layout.addWidget(description_label)

            self.list_layout.addWidget(card)

        self.list_layout.addStretch()

    def choose_command(self, command):

        self.selected_command = command
        self.accept()


class StyledMessageBox(QDialog):
    """自定义统一风格的消息弹框"""

    def __init__(
            self,
            parent,
            title,
            text,
            _icon_type,
            buttons=None,
            default_button=None,
            button_texts=None
    ):
        super().__init__(parent)

        self.result_button = QMessageBox.StandardButton.NoButton

        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.FramelessWindowHint
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(430)

        if buttons is None:
            buttons = QMessageBox.StandardButton.Ok

        if button_texts is None:
            button_texts = {}

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        content_widget = QWidget()
        content_widget.setObjectName("messageContent")

        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(22, 20, 22, 18)
        content_layout.setSpacing(0)

        main_layout.addWidget(content_widget)

        # 标题区域
        title_label = QLabel(title)
        title_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        title_label.setStyleSheet("""
            QLabel {
                color: #1e293b;
                font-size: 15px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)

        content_layout.addWidget(title_label)
        content_layout.addSpacing(18)

        # 内容区域
        content_label = QLabel(text)
        content_label.setWordWrap(True)
        content_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        content_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        content_label.setStyleSheet("""
            QLabel {
                color: #64748b;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)

        content_layout.addWidget(content_label)
        content_layout.addSpacing(24)

        # 分隔线
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("""
            QFrame {
                background-color: #edf0f4;
                border: none;
            }
        """)

        content_layout.addWidget(divider)
        content_layout.addSpacing(16)

        # 按钮区域
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        button_layout.addStretch()

        button_order = (
            QMessageBox.StandardButton.Ok,
            QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Cancel
        )

        self.buttons = {}

        default_texts = {
            QMessageBox.StandardButton.Ok: "确定",
            QMessageBox.StandardButton.Yes: "确定",
            QMessageBox.StandardButton.No: "取消",
            QMessageBox.StandardButton.Cancel: "取消",
        }

        for standard_button in button_order:

            if not buttons & standard_button:
                continue

            text_value = button_texts.get(
                standard_button,
                default_texts.get(
                    standard_button,
                    "确定"
                )
            )

            button = QPushButton(text_value)
            button.setFixedSize(88, 34)
            button.setStyleSheet(
                "text-align: center;"
            )

            is_primary = standard_button in (
                QMessageBox.StandardButton.Ok,
                QMessageBox.StandardButton.Yes
            )

            if is_primary:
                button.setObjectName("primaryButton")
            else:
                button.setObjectName("secondaryButton")

            button.clicked.connect(
                lambda checked=False, value=standard_button:
                self.finish(value)
            )

            self.buttons[standard_button] = button
            button_layout.addWidget(button)

        button_layout.addStretch()

        content_layout.addLayout(button_layout)

        # 默认按钮
        if default_button in self.buttons:
            self.buttons[default_button].setDefault(True)
            self.buttons[default_button].setFocus()

        elif self.buttons:
            first_button = next(iter(self.buttons.values()))
            first_button.setDefault(True)

        self.setStyleSheet("""
            QDialog {
                background: transparent;
                border: none;
                font-family: "Microsoft YaHei";
            }

            QWidget#messageContent {
                background-color: #ffffff;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }

            QPushButton {
                border-radius: 5px;
                font-family: "Microsoft YaHei";
                font-size: 12px;
                font-weight: 500;
                text-align: center;
            }

            QPushButton#primaryButton {
                background-color: #2563eb;
                color: #ffffff;
                border: 1px solid #2563eb;
            }

            QPushButton#primaryButton:hover {
                background-color: #1d4ed8;
                border-color: #1d4ed8;
            }

            QPushButton#primaryButton:pressed {
                background-color: #1e40af;
            }

            QPushButton#secondaryButton {
                background-color: #ffffff;
                color: #475569;
                border: 1px solid #dce3ec;
            }

            QPushButton#secondaryButton:hover {
                background-color: #f1f5f9;
                border-color: #cbd5e1;
            }

            QPushButton#secondaryButton:pressed {
                background-color: #e2e8f0;
            }
        """)

    def finish(self, button_result):

        self.result_button = button_result
        self.accept()

    def closeEvent(self, event):

        if self.result_button == QMessageBox.StandardButton.NoButton:
            self.result_button = QMessageBox.StandardButton.No

        super().closeEvent(event)

    @staticmethod
    def show_message(
            parent,
            title,
            text,
            icon,
            buttons=None,
            default_button=None,
            button_texts=None
    ):

        dialog = StyledMessageBox(
            parent,
            title,
            text,
            icon,
            buttons,
            default_button,
            button_texts
        )

        dialog.exec()

        return dialog.result_button

    @staticmethod
    def information(parent, title, text):

        return StyledMessageBox.show_message(
            parent,
            title,
            text,
            QMessageBox.Icon.Information
        )

    @staticmethod
    def warning(parent, title, text):

        return StyledMessageBox.show_message(
            parent,
            title,
            text,
            QMessageBox.Icon.Warning
        )

    @staticmethod
    def critical(parent, title, text):

        return StyledMessageBox.show_message(
            parent,
            title,
            text,
            QMessageBox.Icon.Critical
        )

    @staticmethod
    def question(
            parent,
            title,
            text,
            yes_text="确定",
            no_text="取消"
    ):

        return StyledMessageBox.show_message(
            parent,
            title,
            text,
            QMessageBox.Icon.Question,
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
            {
                QMessageBox.StandardButton.Yes: yes_text,
                QMessageBox.StandardButton.No: no_text
            }
        )


class ConfigItemDialog(QDialog):
    """构建变体和快捷指令编辑对话框"""

    def __init__(
            self,
            title: str,
            name: str = "",
            command: str = "",
            apk_path: str = "",
            is_variant: bool = True,
            parent=None
    ):
        super().__init__(parent)

        self.is_variant = is_variant

        self.setWindowTitle(title)
        self.setMinimumWidth(430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 14)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(12)

        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText("请输入名称")

        self.name_edit.textChanged.connect(
            lambda: self.name_edit.setStyleSheet("")
        )

        form.addRow("名称", self.name_edit)

        self.command_edit = QLineEdit(command)

        self.command_edit.textChanged.connect(
            lambda: self.command_edit.setStyleSheet("")
        )

        if is_variant:

            self.command_edit.setPlaceholderText(
                "例如：:app:assembleDevelopRelease"
            )
            form.addRow("Gradle 任务", self.command_edit)

            self.apk_path_edit = QLineEdit(apk_path)
            self.apk_path_edit.setPlaceholderText(
                "例如：app\\build\\outputs\\apk\\develop\\release"
            )

            apk_layout = QHBoxLayout()
            apk_layout.setSpacing(6)
            apk_layout.addWidget(self.apk_path_edit, 1)

            browse_button = QPushButton("选择")
            browse_button.clicked.connect(
                self.select_apk_directory
            )
            apk_layout.addWidget(browse_button)

            form.addRow("APK 目录", apk_layout)

        else:

            self.command_edit.setPlaceholderText(
                "请输入要执行的命令"
            )
            form.addRow("执行命令", self.command_edit)
            self.apk_path_edit = None

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                color: #334155;
                font-family: "Microsoft YaHei";
            }

            QLabel {
                color: #475569;
            }

            QLineEdit {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 7px 9px;
            }

            QLineEdit:focus {
                border-color: #93c5fd;
            }

            QPushButton {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 7px 12px;
                color: #475569;
            }

            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }
        """)

    def select_apk_directory(self):

        directory = QFileDialog.getExistingDirectory(
            self,
            "选择 APK 输出目录"
        )

        if directory:
            self.apk_path_edit.setText(directory)

    def validate_and_accept(self):

        name = self.name_edit.text().strip()
        command = self.command_edit.text().strip()

        if not name:
            self.name_edit.setStyleSheet("""
                QLineEdit {
                    background-color: white;
                    border: 1px solid #ef4444;
                    border-radius: 5px;
                    padding: 7px 9px;
                    color: #ef4444;
                }
            """)
            self.name_edit.setFocus()
            return

        self.name_edit.setStyleSheet("")

        if not command:
            self.command_edit.setStyleSheet("""
                QLineEdit {
                    background-color: white;
                    border: 1px solid #ef4444;
                    border-radius: 5px;
                    padding: 7px 9px;
                    color: #ef4444;
                }
            """)
            self.command_edit.setFocus()
            return

        self.command_edit.setStyleSheet("")

        self.accept()

    def get_data(self):

        data = {
            "name": self.name_edit.text().strip()
        }

        if self.is_variant:

            data["task"] = self.command_edit.text().strip()
            data["apk_path"] = (
                self.apk_path_edit.text().strip()
            )

        else:

            data["cmd"] = self.command_edit.text().strip()

        return data


class AndroidBuildFlowDialog(QDialog):
    """Android 构建页面业务流程图"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Android 构建页面 - 流程图")
        self.resize(1000, 760)
        self.setMinimumSize(800, 600)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        title = QLabel("Android 构建页面业务流程")
        title.setStyleSheet("""
            QLabel {
                color: #1e293b;
                font-size: 17px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(title)

        description = QLabel(
            "页面初始化、配置文件管理、命令执行及日志状态处理"
        )
        description.setStyleSheet("""
            QLabel {
                color: #64748b;
                font-size: 11px;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(description)

        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        self.browser.setStyleSheet("""
            QTextBrowser {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 7px;
                padding: 10px;
                color: #334155;
                font-family: "Microsoft YaHei";
                font-size: 12px;
            }
        """)
        self.browser.setHtml(self.build_html())
        layout.addWidget(self.browser, 1)

        button_layout = QHBoxLayout()
        button_layout.addStretch()

        close_button = QPushButton("关闭")
        close_button.setFixedSize(90, 34)
        close_button.setStyleSheet("""
            QPushButton {
                text-align: center;
                padding: 0px;
            }
        """)
        close_button.clicked.connect(self.accept)
        button_layout.addWidget(close_button)

        layout.addLayout(button_layout)

        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                font-family: "Microsoft YaHei";
            }

            QPushButton {
                background-color: #ffffff;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 6px 12px;
                color: #475569;
            }

            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }
        """)

    @staticmethod
    def node(text, color="#eff6ff", border="#93c5fd"):
        return f"""
        <table width="100%" cellspacing="0" cellpadding="0">
            <tr>
                <td align="center" bgcolor="{color}"
                    style="
                        border: 1px solid {border};
                        border-radius: 6px;
                        padding: 10px 14px;
                        color: #334155;
                        font-size: 12px;
                    ">
                    {text}
                </td>
            </tr>
        </table>
        """

    @staticmethod
    def arrow(text=""):
        label = (
            f'<div style="color:#64748b;font-size:11px;">{text}</div>'
            if text else ""
        )
        return f"""
        <div align="center"
             style="color:#94a3b8;font-size:19px;">↓</div>
        {label}
        """

    @staticmethod
    def section_title(number, title):
        return f"""
        <table width="100%" cellspacing="0" cellpadding="0">
            <tr>
                <td bgcolor="#eaf2ff"
                    style="
                        padding:10px;
                        border-radius:5px;
                        color:#1d4ed8;
                        font-size:14px;
                        font-weight:bold;
                    ">
                    {number}. {title}
                </td>
            </tr>
        </table>
        """

    @staticmethod
    def branch(left_title, left_content, right_title, right_content):
        return f"""
        <table width="100%" cellspacing="10" cellpadding="8">
            <tr>
                <td width="50%" bgcolor="#f0fdf4"
                    style="
                        border:1px solid #bbf7d0;
                        border-radius:6px;
                    ">
                    <div align="center"
                         style="color:#15803d;font-weight:bold;">
                        {left_title}
                    </div>
                    <div align="center" style="color:#334155;">
                        {left_content}
                    </div>
                </td>
                <td width="50%" bgcolor="#fff7ed"
                    style="
                        border:1px solid #fed7aa;
                        border-radius:6px;
                    ">
                    <div align="center"
                         style="color:#c2410c;font-weight:bold;">
                        {right_title}
                    </div>
                    <div align="center" style="color:#334155;">
                        {right_content}
                    </div>
                </td>
            </tr>
        </table>
        """

    def build_html(self):
        html = """
        <html>
        <body style="
            font-family:'Microsoft YaHei';
            color:#334155;
            background-color:#f8fafc;
        ">
        """

        html += self.section_title("一", "打开页面时，会发生什么？")
        html += self.node("打开 Android 构建页面")
        html += self.arrow()
        html += self.node("程序自动查找配置文件")
        html += self.arrow()
        html += self.node("有没有已经保存的配置文件？", "#fefce8", "#fde68a")
        html += self.branch(
            "找到了",
            "直接读取这份配置<br/>页面显示已有的构建选项",
            "没有找到",
            "使用软件自带的默认配置<br/>并在电脑上保存一份"
        )
        html += self.arrow()
        html += self.node(
            "页面准备完成，可以选择构建任务或快捷指令",
            "#dcfce7", "#86efac"
        )
        html += """
        <div style="color:#64748b;font-size:11px;padding:8px;">
            简单来说：第一次打开时使用软件自带的配置；以后打开时，优先使用电脑上保存的配置。
        </div>
        <br/>
        """

        html += self.section_title("二", "配置文件怎么管理？")
        html += self.branch(
            "重新加载",
            "重新读取电脑上正在使用的外部配置文件<br/>让页面重新显示这份文件里的内容",
            "导入配置",
            "选择一份 JSON 文件<br/>用它替换电脑上正在使用的外部配置文件<br/>导入前会自动备份原文件"
        )
        html += self.branch(
            "导出默认配置",
            "把软件自带的初始配置复制出来<br/>保存到你指定的位置<br/>不会替换正在使用的配置",
            "添加、修改或删除选项",
            "直接调整当前页面里的构建任务或快捷指令<br/>修改结果会保存到电脑上的外部配置文件"
        )
        html += self.arrow("导入配置，或添加、修改、删除选项后")
        html += self.node(
            "实际使用的外部配置文件会更新：config/tasks.json",
            "#dcfce7", "#86efac"
        )
        html += """
        <div style="color:#64748b;font-size:11px;padding:8px;background:#f1f5f9;border-radius:5px;">
            <b>这里要区分两份配置：</b><br/>
            ① 软件自带的默认配置：相当于初始模板，供首次使用或导出时使用，不会被页面上的编辑操作修改。<br/>
            ② 电脑上的外部配置：软件平时真正读取和使用的配置。重新加载读取它；导入会替换它；添加、修改、删除也都会保存到它。<br/>
            ③ 导入前会先备份原来的外部配置，避免误操作后无法找回。
        </div>
        <br/>
        """

        html += self.section_title("三", "点击构建或快捷指令后，会发生什么？")
        html += self.node("选择一个构建任务、快捷指令，或输入自己的命令")
        html += self.arrow()
        html += self.node("软件先检查：是否有其他任务正在运行？项目文件夹是否正常？",
                          "#fefce8", "#fde68a")
        html += self.arrow()
        html += self.node("检查通过后，软件开始执行命令")
        html += self.arrow()
        html += self.node(
            "执行过程中，命令产生的信息会不断显示在下方日志区域",
            "#eaf2ff", "#93c5fd"
        )
        html += self.arrow()
        html += self.node("命令执行结束，软件查看执行结果", "#fefce8", "#fde68a")
        html += self.branch(
            "执行成功",
            "显示成功提示<br/>构建任务成功时，尝试打开 APK 输出目录",
            "执行失败",
            "显示失败信息<br/>可以根据日志检查原因"
        )
        html += self.arrow()
        html += self.node("任务结束，页面恢复，可以继续执行其他任务",
                          "#dcfce7", "#86efac")
        html += """
        <div style="color:#64748b;font-size:11px;padding:8px;">
            如果命令无法启动，软件也会显示相应的错误信息。
        </div>
        <br/>
        """

        html += self.section_title("四", "运行日志和清空日志")
        html += self.branch(
            "运行过程中",
            "软件自动显示命令输出<br/>也会记录成功或失败提示",
            "点击“清空日志”",
            "如果任务还在运行，会保留现有日志<br/>任务结束后可以再清空"
        )
        html += self.arrow()
        html += self.node("没有任务运行时，点击清空日志即可清除显示内容")
        html += "<br/>"

        html += self.section_title("五", "配置文件保存在哪里？")
        html += self.node(
            "软件自带的默认配置<br/>相当于一份初始模板",
            "#f1f5f9", "#cbd5e1"
        )
        html += self.arrow("第一次打开且电脑上还没有配置文件时")
        html += self.node(
            "电脑上的 config/tasks.json<br/>软件平时实际读取和修改的配置",
            "#dcfce7", "#86efac"
        )
        html += """
        <div style="
            color:#64748b;
            font-size:11px;
            padding:8px;
            background:#f1f5f9;
            border-radius:5px;
        ">
            如果已经打包成 EXE，配置文件会保存在 EXE 所在文件夹下的 config 目录中。
            修改配置时，修改的是这份外部文件，不是把内容写进 EXE。
        </div>
        </body>
        </html>
        """
        return html


class AndroidBuildPage(QWidget):

    def __init__(self):
        super().__init__()

        # 程序运行目录
        self.log_text = None
        self.clear_log_button = None
        self.quick_list_layout = None
        self.status_label = None
        self.run_button = None
        self.command_edit = None
        self.select_command_button = None
        self.quick_layout = None
        self.variant_list_layout = None
        self.variant_layout = None
        self.project_path_edit = None
        self.export_button = None
        self.import_button = None
        self.config_path_edit = None

        self.app_root = self.get_app_root()

        # 内置默认 JSON 所在目录
        self.resource_root = self.get_resource_root()

        # 内置默认配置：只读
        self.default_config_path = (
                self.resource_root / "resources" / "tasks.json"
        )

        # 外部实际使用配置：允许修改
        self.config_path = (
                self.app_root / "config" / "tasks.json"
        )

        self.config: dict[str, Any] = {}

        self.config_loaded = False

        self.project_root = self.app_root

        self.current_variant = None
        self.action_buttons = []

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

        self.setup_style()
        self.setup_ui()

    # --------------------------------------------------
    # 页面首次展示
    # --------------------------------------------------

    def showEvent(self, event):

        super().showEvent(event)

        if not self.config_loaded:
            self.config_loaded = True

            QTimer.singleShot(
                0,
                self.load_config
            )

    # --------------------------------------------------
    # 路径
    # --------------------------------------------------

    @staticmethod
    def get_app_root():

        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent

        return Path(__file__).resolve().parents[2]

    @staticmethod
    def get_resource_root():

        if getattr(sys, "frozen", False):
            return Path(str(sys._MEIPASS))

        return Path(__file__).resolve().parents[2]

    def resolve_project_path(self, path):

        project_path = Path(path)

        if not project_path.is_absolute():
            project_path = self.app_root / project_path

        return project_path.resolve()

    # --------------------------------------------------
    # 样式
    # --------------------------------------------------

    def setup_style(self):

        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                color: #334155;
                font-family: "Microsoft YaHei";
            }

            QFrame#card {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }

            QLabel {
                background: transparent;
                border: none;
            }

            QPushButton {
                background-color: #ffffff;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 7px 12px;
                color: #475569;
            }

            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }

            QPushButton:disabled {
                color: #a0aab8;
                background-color: #f5f6f8;
                border-color: #e5e7eb;
            }

            QPushButton#primaryButton {
                background-color: #2563eb;
                color: white;
                border: 1px solid #2563eb;
            }

            QPushButton#primaryButton:hover {
                background-color: #1d4ed8;
            }

            QPushButton#smallButton {
                padding: 4px 9px;
                font-size: 11px;
            }

            QLineEdit {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 7px 9px;
                color: #334155;
            }

            QLineEdit:focus {
                border-color: #93c5fd;
            }

            QPlainTextEdit {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 5px;
                padding: 8px;
                font-family: Consolas;
                font-size: 10pt;
                color: #334155;
            }

            QScrollArea {
                background: transparent;
                border: none;
            }

            QScrollArea > QWidget > QWidget {
                background: transparent;
            }

            QCheckBox {
                color: #64748b;
                spacing: 6px;
            }

            QCheckBox::indicator {
                width: 15px;
                height: 15px;
            }

            QSplitter {
                background: transparent;
                border: none;
            }
        """)

    # --------------------------------------------------
    # UI
    # --------------------------------------------------

    def setup_ui(self):

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)

        # 顶部配置栏
        config_card = QFrame()
        config_card.setObjectName("card")

        config_layout = QHBoxLayout(config_card)
        config_layout.setContentsMargins(12, 10, 12, 10)
        config_layout.setSpacing(8)

        config_label = QLabel("配置文件")
        config_layout.addWidget(config_label)

        self.config_path_edit = QLineEdit(
            str(self.config_path)
        )
        self.config_path_edit.setReadOnly(True)

        config_layout.addWidget(
            self.config_path_edit, 1
        )

        reload_button = QPushButton("重新加载")
        reload_button.clicked.connect(self.load_config)
        config_layout.addWidget(reload_button)

        self.import_button = QPushButton("导入配置")
        self.import_button.clicked.connect(
            self.import_config
        )
        config_layout.addWidget(self.import_button)

        self.export_button = QPushButton("导出默认配置")
        self.export_button.clicked.connect(
            self.export_default_config
        )
        config_layout.addWidget(self.export_button)

        flow_button = QPushButton("页面流程")
        flow_button.clicked.connect(self.show_flow_chart)
        config_layout.addWidget(flow_button)

        main_layout.addWidget(config_card)

        # 主体左右分栏
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # 左侧
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        left_widget = QWidget()

        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 5, 0)
        left_layout.setSpacing(12)

        # 项目目录
        project_card = QFrame()
        project_card.setObjectName("card")

        project_layout = QVBoxLayout(project_card)
        project_layout.setContentsMargins(12, 12, 12, 12)
        project_layout.setSpacing(10)

        project_header = QHBoxLayout()
        project_header.setSpacing(6)

        project_title = QLabel("Android 项目")
        project_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        project_header.addWidget(project_title)

        project_header.addStretch()

        browse_button = QPushButton("选择目录")
        browse_button.clicked.connect(
            self.select_project_directory
        )
        project_header.addWidget(browse_button)

        project_layout.addLayout(project_header)

        self.project_path_edit = QLineEdit()
        self.project_path_edit.setReadOnly(True)
        project_layout.addWidget(self.project_path_edit)

        left_layout.addWidget(project_card)

        # 构建变体
        variant_card = QFrame()
        variant_card.setObjectName("card")

        self.variant_layout = QVBoxLayout(variant_card)
        self.variant_layout.setContentsMargins(
            12, 12, 12, 12
        )
        self.variant_layout.setSpacing(9)

        variant_header = QHBoxLayout()

        variant_title = QLabel("变体快速打包")
        variant_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        variant_header.addWidget(variant_title)

        variant_header.addStretch()

        add_variant_button = QPushButton("+ 添加")
        add_variant_button.setObjectName("smallButton")
        add_variant_button.clicked.connect(
            self.add_variant
        )
        variant_header.addWidget(add_variant_button)

        self.variant_layout.addLayout(variant_header)

        self.variant_list_layout = QVBoxLayout()
        self.variant_list_layout.setSpacing(7)
        self.variant_layout.addLayout(
            self.variant_list_layout
        )

        left_layout.addWidget(variant_card)

        # 快捷指令
        quick_card = QFrame()
        quick_card.setObjectName("card")

        self.quick_layout = QVBoxLayout(quick_card)
        self.quick_layout.setContentsMargins(
            12, 12, 12, 12
        )
        self.quick_layout.setSpacing(9)

        quick_header = QHBoxLayout()

        quick_title = QLabel("常用快捷指令")
        quick_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        quick_header.addWidget(quick_title)

        quick_header.addStretch()

        add_quick_button = QPushButton("+ 添加")
        add_quick_button.setObjectName("smallButton")
        add_quick_button.clicked.connect(
            self.add_quick_action
        )
        quick_header.addWidget(add_quick_button)

        self.quick_layout.addLayout(quick_header)

        self.quick_list_layout = QVBoxLayout()
        self.quick_list_layout.setSpacing(7)
        self.quick_layout.addLayout(
            self.quick_list_layout
        )

        left_layout.addWidget(quick_card)

        left_layout.addStretch()

        left_scroll.setWidget(left_widget)

        # 右侧
        right_widget = QWidget()

        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(5, 0, 0, 0)
        right_layout.setSpacing(12)

        # 命令执行
        command_card = QFrame()
        command_card.setObjectName("card")

        command_layout = QVBoxLayout(command_card)
        command_layout.setContentsMargins(
            12, 12, 12, 12
        )
        command_layout.setSpacing(10)

        command_title = QLabel("命令执行")
        command_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        command_layout.addWidget(command_title)

        command_input_layout = QHBoxLayout()
        command_input_layout.setSpacing(7)

        # 选择命令按钮
        self.select_command_button = QPushButton("选择命令")
        self.select_command_button.setFixedHeight(36)
        self.select_command_button.clicked.connect(
            self.show_command_picker
        )
        command_input_layout.addWidget(
            self.select_command_button
        )

        self.command_edit = QLineEdit()
        self.command_edit.setFixedHeight(36)
        self.command_edit.setPlaceholderText(
            "输入 PowerShell 命令，按回车执行..."
        )
        self.command_edit.returnPressed.connect(
            self.execute_custom_command
        )
        command_input_layout.addWidget(
            self.command_edit, 1
        )

        self.run_button = QPushButton("执行")
        self.run_button.setObjectName("primaryButton")
        self.run_button.setFixedHeight(36)
        self.run_button.clicked.connect(
            self.execute_custom_command
        )
        command_input_layout.addWidget(self.run_button)

        command_layout.addLayout(command_input_layout)

        right_layout.addWidget(command_card)

        # 日志
        log_card = QFrame()
        log_card.setObjectName("card")

        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(
            12, 12, 12, 12
        )
        log_layout.setSpacing(9)

        log_header = QHBoxLayout()

        log_title = QLabel("实时日志")
        log_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        log_header.addWidget(log_title)

        log_header.addStretch()

        self.status_label = QLabel("等待执行")
        self.status_label.setStyleSheet(
            "font-size: 11px; color: #64748b;"
        )
        log_header.addWidget(self.status_label)

        self.clear_log_button = QPushButton("清空日志")
        self.clear_log_button.clicked.connect(
            self.clear_log
        )
        log_header.addWidget(self.clear_log_button)

        log_layout.addLayout(log_header)

        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setLineWrapMode(
            QPlainTextEdit.LineWrapMode.NoWrap
        )
        log_layout.addWidget(self.log_text, 1)

        right_layout.addWidget(log_card, 1)

        splitter.addWidget(left_scroll)
        splitter.addWidget(right_widget)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([350, 700])

        main_layout.addWidget(splitter, 1)

    # --------------------------------------------------
    # 常用命令选择
    # --------------------------------------------------

    def show_command_picker(self):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            return

        dialog = CommandPickerDialog(self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        command = dialog.selected_command

        if not command:
            return

        self.command_edit.setText(command)
        self.command_edit.setFocus()
        self.command_edit.setCursorPosition(
            len(command)
        )

    # --------------------------------------------------
    # 页面流程图
    # --------------------------------------------------

    def show_flow_chart(self):
        dialog = AndroidBuildFlowDialog(self)
        dialog.exec()

    # --------------------------------------------------
    # JSON 文件读取
    # --------------------------------------------------

    @staticmethod
    def read_json_file(path: Path):

        with open(
                path,
                "r",
                encoding="utf-8"
        ) as file:
            return json.load(file)

    # --------------------------------------------------
    # 配置文件存在性检查
    # --------------------------------------------------

    def check_config_file_exists(self):

        if self.config_path.is_file():
            return True

        self.config = {}

        self.project_root = self.app_root
        self.project_path_edit.clear()

        self.refresh_task_buttons()

        self.append_log(
            f"配置文件不存在，已清空页面配置：{self.config_path}"
        )

        message = (
            "外部配置文件不存在\n已清空页面中的旧配置\n\n"
            f"配置文件位置\n{self.config_path}\n\n"
            "请点击「重新加载」恢复默认配置\n"
            "或重新导入配置文件"
        )

        QTimer.singleShot(
            0,
            lambda: StyledMessageBox.warning(
                self,
                "配置文件不存在",
                message
            )
        )

        return False

    # --------------------------------------------------
    # 配置加载
    # --------------------------------------------------

    def load_config(self):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            StyledMessageBox.warning(
                self,
                "提示",
                "当前有命令正在执行，暂时不能重新加载配置。"
            )
            return

        try:

            if self.config_path.exists():

                data = self.read_json_file(
                    self.config_path
                )

                self.validate_config(data)

                self.config = data

                self.append_log(
                    "外部配置文件加载成功"
                )

            else:

                if not self.default_config_path.exists():
                    raise FileNotFoundError(
                        "未找到内置默认配置文件：\n"
                        f"{self.default_config_path}\n\n"
                        "请检查程序打包资源。"
                    )

                data = self.read_json_file(
                    self.default_config_path
                )

                self.validate_config(data)

                self.config = data

                if not self.save_config(show_message=False):
                    raise OSError(
                        "内置默认配置已加载，但导出到外部配置目录失败。"
                    )

                StyledMessageBox.information(
                    self,
                    "初始化完成",
                    "首次运行已加载内置默认配置\n\n"
                    "并自动导出到外部配置文件\n\n"
                    f"{self.config_path}\n\n"
                    "之后所有配置修改都会保存到这个外部文件"
                )

                self.append_log(
                    "首次运行：已从内置默认 JSON 初始化外部配置"
                )

            self.update_project_path()
            self.refresh_task_buttons()

        except (
                OSError,
                json.JSONDecodeError,
                ValueError,
                TypeError
        ) as exc:

            StyledMessageBox.critical(
                self,
                "配置加载失败",
                str(exc)
            )

            self.append_log(
                f"配置加载失败：{exc}"
            )

    # --------------------------------------------------
    # 更新项目目录显示
    # --------------------------------------------------

    def update_project_path(self):

        self.project_root = self.resolve_project_path(
            self.config.get("project_root", ".")
        )

        self.project_path_edit.setText(
            str(self.project_root)
        )

    # --------------------------------------------------
    # 配置校验
    # --------------------------------------------------

    @staticmethod
    def validate_config(data):

        if not isinstance(data, dict):
            raise ValueError(
                "配置文件根节点必须是 JSON 对象"
            )

        if not isinstance(
                data.get("project_root", "."),
                str
        ):
            raise ValueError(
                "project_root 必须是字符串"
            )

        variants = data.get("variants", [])
        quick_actions = data.get("quick_actions", [])

        if not isinstance(variants, list):
            raise ValueError(
                "variants 必须是数组"
            )

        if not isinstance(quick_actions, list):
            raise ValueError(
                "quick_actions 必须是数组"
            )

        for index, item in enumerate(variants):

            if not isinstance(item, dict):
                raise ValueError(
                    f"第 {index + 1} 个构建变体格式不正确"
                )

            if not isinstance(item.get("name"), str):
                raise ValueError(
                    f"第 {index + 1} 个构建变体缺少名称"
                )

            if not isinstance(item.get("task"), str):
                raise ValueError(
                    f"第 {index + 1} 个构建变体缺少 task"
                )

            if not isinstance(
                    item.get("apk_path", ""),
                    str
            ):
                raise ValueError(
                    f"第 {index + 1} 个构建变体的 apk_path 必须是字符串"
                )

        for index, item in enumerate(quick_actions):

            if not isinstance(item, dict):
                raise ValueError(
                    f"第 {index + 1} 个快捷指令格式不正确"
                )

            if not isinstance(item.get("name"), str):
                raise ValueError(
                    f"第 {index + 1} 个快捷指令缺少名称"
                )

            if not isinstance(item.get("cmd"), str):
                raise ValueError(
                    f"第 {index + 1} 个快捷指令缺少 cmd"
                )

    # --------------------------------------------------
    # 写入 JSON 文件
    # --------------------------------------------------

    @staticmethod
    def write_json_file(data, path: Path):

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temp_path = path.with_suffix(
            path.suffix + ".tmp"
        )

        try:

            with open(
                    temp_path,
                    "w",
                    encoding="utf-8"
            ) as file:

                json.dump(
                    data,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

            os.replace(
                temp_path,
                path
            )

        finally:

            if temp_path.exists():
                temp_path.unlink()

    # --------------------------------------------------
    # 保存配置
    # --------------------------------------------------

    def save_config(self, show_message=True):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            StyledMessageBox.warning(
                self,
                "提示",
                "命令执行期间不能保存配置"
            )
            return False

        try:

            self.validate_config(self.config)

            self.write_json_file(
                self.config,
                self.config_path
            )

            if show_message:
                StyledMessageBox.information(
                    self,
                    "保存成功",
                    "配置文件已保存"
                )

                self.append_log(
                    "外部配置文件保存成功"
                )

            return True

        except (
                OSError,
                ValueError,
                TypeError
        ) as exc:

            StyledMessageBox.critical(
                self,
                "保存失败",
                str(exc)
            )

            self.append_log(
                f"配置保存失败：{exc}"
            )

            return False

    # --------------------------------------------------
    # 备份当前外部配置
    # --------------------------------------------------

    def backup_current_config(self):

        if not self.config_path.exists():
            return None

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        backup_path = self.config_path.with_name(
            f"tasks.backup_{timestamp}.json"
        )

        shutil.copy2(
            self.config_path,
            backup_path
        )

        return backup_path

    # --------------------------------------------------
    # 导入外部配置
    # --------------------------------------------------

    def import_config(self):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            StyledMessageBox.warning(
                self,
                "提示",
                "命令执行期间不能导入配置"
            )
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择要导入的 JSON 配置",
            "",
            "JSON 文件 (*.json);;所有文件 (*.*)"
        )

        if not file_path:
            return

        try:

            import_path = Path(file_path)

            new_config = self.read_json_file(
                import_path
            )

            self.validate_config(new_config)

        except (
                OSError,
                json.JSONDecodeError,
                ValueError,
                TypeError
        ) as exc:

            StyledMessageBox.critical(
                self,
                "导入失败",
                f"配置文件读取或校验失败：\n\n{exc}"
            )
            return

        result = StyledMessageBox.question(
            self,
            "确认导入",
            "导入后将替换当前正在使用的外部配置\n\n"
            "当前配置会先自动备份\n\n"
            "内置默认 JSON 不会受到影响\n\n"
            "确定继续吗？",
            yes_text="确定导入",
            no_text="取消"
        )

        if result != QMessageBox.StandardButton.Yes:
            return

        old_config = self.config.copy()

        try:

            backup_path = self.backup_current_config()

            self.config = new_config

            if not self.save_config(show_message=False):
                self.config = old_config
                self.refresh_task_buttons()
                return

            self.update_project_path()
            self.refresh_task_buttons()

            message = "配置导入成功"

            if backup_path is not None:
                message += (
                    f"\n\n原配置备份位置：\n{backup_path}"
                )

            StyledMessageBox.information(
                self,
                "导入成功",
                message
            )

            self.append_log(
                "外部配置导入成功"
            )

        except OSError as exc:

            self.config = old_config
            self.update_project_path()
            self.refresh_task_buttons()

            StyledMessageBox.critical(
                self,
                "导入失败",
                str(exc)
            )

            self.append_log(
                f"配置导入失败：{exc}"
            )

    # --------------------------------------------------
    # 导出内置默认配置
    # --------------------------------------------------

    def export_default_config(self):

        if not self.default_config_path.exists():
            StyledMessageBox.critical(
                self,
                "导出失败",
                "未找到内置默认 JSON 文件\n"
                f"{self.default_config_path}"
            )
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出内置默认配置",
            "tasks.default.json",
            "JSON 文件 (*.json)"
        )

        if not file_path:
            return

        export_path = Path(file_path)

        try:

            shutil.copy2(
                self.default_config_path,
                export_path
            )

            StyledMessageBox.information(
                self,
                "导出成功",
                f"内置默认配置已导出\n{export_path}"
            )

            self.append_log(
                f"已导出内置默认配置：{export_path}"
            )

        except OSError as exc:

            StyledMessageBox.critical(
                self,
                "导出失败",
                str(exc)
            )

    # --------------------------------------------------
    # 项目目录
    # --------------------------------------------------

    def select_project_directory(self):

        directory = QFileDialog.getExistingDirectory(
            self,
            "选择 Android 项目目录",
            str(self.project_root)
        )

        if not directory:
            return

        self.project_root = Path(directory).resolve()

        self.project_path_edit.setText(
            str(self.project_root)
        )

        self.config["project_root"] = str(
            self.project_root
        )

        self.append_log(
            f"已选择项目目录：{self.project_root}"
        )

        self.save_config(show_message=False)

    # --------------------------------------------------
    # 布局清理
    # --------------------------------------------------

    @staticmethod
    def clear_layout(layout):

        while layout.count():

            item = layout.takeAt(0)

            widget = item.widget()

            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

            child_layout = item.layout()

            if child_layout is not None:
                AndroidBuildPage.clear_layout(
                    child_layout
                )

    # --------------------------------------------------
    # 刷新构建和快捷指令
    # --------------------------------------------------

    def refresh_task_buttons(self):

        self.clear_layout(self.variant_list_layout)
        self.clear_layout(self.quick_list_layout)

        self.action_buttons.clear()

        variants = self.config.get("variants", [])

        if not variants:
            empty_label = QLabel(
                "暂无构建变体，点击右上角添加。"
            )
            empty_label.setStyleSheet(
                "font-size: 11px; color: #94a3b8;"
            )
            self.variant_list_layout.addWidget(
                empty_label
            )

        for index, variant in enumerate(variants):
            row = QHBoxLayout()
            row.setSpacing(5)

            name = variant.get("name", "未命名任务")
            task = variant.get("task", "")

            build_button = QPushButton(name)
            build_button.setToolTip(task)
            build_button.setMinimumHeight(34)

            build_button.clicked.connect(
                lambda checked=False, i=index:
                self.execute_gradle_task(i)
            )

            row.addWidget(build_button, 1)

            edit_button = QPushButton("编辑")
            edit_button.setObjectName("smallButton")
            edit_button.clicked.connect(
                lambda checked=False, i=index:
                self.edit_variant(i)
            )

            delete_button = QPushButton("删除")
            delete_button.setObjectName("smallButton")
            delete_button.clicked.connect(
                lambda checked=False, i=index:
                self.delete_variant(i)
            )

            row.addWidget(edit_button)
            row.addWidget(delete_button)

            self.variant_list_layout.addLayout(row)

            self.action_buttons.extend([
                build_button,
                edit_button,
                delete_button
            ])

        quick_actions = self.config.get(
            "quick_actions", []
        )

        if not quick_actions:
            empty_label = QLabel(
                "暂无快捷指令，点击右上角添加。"
            )
            empty_label.setStyleSheet(
                "font-size: 11px; color: #94a3b8;"
            )
            self.quick_list_layout.addWidget(
                empty_label
            )

        for index, action in enumerate(quick_actions):
            row = QHBoxLayout()
            row.setSpacing(5)

            name = action.get("name", "快捷指令")
            command = action.get("cmd", "")

            run_button = QPushButton(name)
            run_button.setToolTip(command)
            run_button.setMinimumHeight(34)

            run_button.clicked.connect(
                lambda checked=False, i=index:
                self.execute_quick_action(i)
            )

            row.addWidget(run_button, 1)

            edit_button = QPushButton("编辑")
            edit_button.setObjectName("smallButton")
            edit_button.clicked.connect(
                lambda checked=False, i=index:
                self.edit_quick_action(i)
            )

            delete_button = QPushButton("删除")
            delete_button.setObjectName("smallButton")
            delete_button.clicked.connect(
                lambda checked=False, i=index:
                self.delete_quick_action(i)
            )

            row.addWidget(edit_button)
            row.addWidget(delete_button)

            self.quick_list_layout.addLayout(row)

            self.action_buttons.extend([
                run_button,
                edit_button,
                delete_button
            ])

        self.set_running_state(
            self.process.state() != QProcess.ProcessState.NotRunning
        )

    # --------------------------------------------------
    # 构建变体管理
    # --------------------------------------------------

    def add_variant(self):

        dialog = ConfigItemDialog(
            "添加构建变体",
            is_variant=True,
            parent=self
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        self.config.setdefault("variants", []).append(
            dialog.get_data()
        )

        self.refresh_task_buttons()
        self.save_config(show_message=False)

    def edit_variant(self, index):

        variants = self.config.get("variants", [])

        if not 0 <= index < len(variants):
            return

        item = variants[index]

        dialog = ConfigItemDialog(
            "编辑构建变体",
            name=item.get("name", ""),
            command=item.get("task", ""),
            apk_path=item.get("apk_path", ""),
            is_variant=True,
            parent=self
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        variants[index] = dialog.get_data()

        self.refresh_task_buttons()
        self.save_config(show_message=False)

    def delete_variant(self, index):

        variants = self.config.get("variants", [])

        if not 0 <= index < len(variants):
            return

        name = variants[index].get(
            "name",
            "该构建变体"
        )

        result = StyledMessageBox.question(
            self,
            "确认删除",
            f"确定删除「{name}」吗？",
            yes_text="确定删除",
            no_text="取消"
        )

        if result != QMessageBox.StandardButton.Yes:
            return

        deleted_item = variants.pop(index)

        self.refresh_task_buttons()

        if not self.save_config(show_message=False):
            variants.insert(index, deleted_item)

            self.refresh_task_buttons()

            return

        self.append_log(
            f"已删除构建变体：{name}"
        )

    # --------------------------------------------------
    # 快捷指令管理
    # --------------------------------------------------

    def add_quick_action(self):

        dialog = ConfigItemDialog(
            "添加快捷指令",
            is_variant=False,
            parent=self
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        self.config.setdefault(
            "quick_actions", []
        ).append(dialog.get_data())

        self.refresh_task_buttons()
        self.save_config(show_message=False)

    def edit_quick_action(self, index):

        actions = self.config.get("quick_actions", [])

        if not 0 <= index < len(actions):
            return

        item = actions[index]

        dialog = ConfigItemDialog(
            "编辑快捷指令",
            name=item.get("name", ""),
            command=item.get("cmd", ""),
            is_variant=False,
            parent=self
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        actions[index] = dialog.get_data()

        self.refresh_task_buttons()
        self.save_config(show_message=False)

    def delete_quick_action(self, index):

        actions = self.config.get("quick_actions", [])

        if not 0 <= index < len(actions):
            return

        name = actions[index].get(
            "name",
            "该快捷指令"
        )

        result = StyledMessageBox.question(
            self,
            "确认删除",
            f"确定删除「{name}」吗？",
            yes_text="确定删除",
            no_text="取消"
        )

        if result != QMessageBox.StandardButton.Yes:
            return

        deleted_item = actions.pop(index)

        self.refresh_task_buttons()

        if not self.save_config(show_message=False):
            actions.insert(index, deleted_item)

            self.refresh_task_buttons()

            return

        self.append_log(
            f"已删除快捷指令：{name}"
        )

    # --------------------------------------------------
    # Gradle 执行
    # --------------------------------------------------

    def execute_gradle_task(self, index):

        if not self.check_config_file_exists():
            return

        variants = self.config.get("variants", [])

        if not 0 <= index < len(variants):
            return

        variant = variants[index]

        task = variant.get("task", "")
        name = variant.get("name", "Gradle 构建")

        if not task:
            self.append_log("Gradle 任务为空。")
            return

        gradle_path = self.project_root / "gradlew.bat"

        if not gradle_path.exists():
            self.append_log(
                f"未找到 Gradle Wrapper：{gradle_path}"
            )
            return

        self.current_variant = variant

        self.start_command(
            f".\\gradlew.bat {task}",
            f"开始执行构建任务：{name}"
        )

    def execute_quick_action(self, index):

        if not self.check_config_file_exists():
            return

        actions = self.config.get("quick_actions", [])

        if not 0 <= index < len(actions):
            return

        action = actions[index]

        command = action.get("cmd", "")
        name = action.get("name", "快捷指令")

        if not command:
            self.append_log("快捷指令为空。")
            return

        self.current_variant = None

        self.start_command(
            command,
            f"开始执行快捷指令：{name}"
        )

    def execute_custom_command(self):

        command = self.command_edit.text().strip()

        if not command:
            return

        self.current_variant = None

        self.start_command(
            command,
            "执行自定义命令"
        )

    # --------------------------------------------------
    # 启动进程
    # --------------------------------------------------

    def start_command(self, command, title):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.append_log(
                "当前已有任务正在执行，请稍候。"
            )
            return

        if not self.project_root.exists():
            self.append_log(
                f"项目目录不存在：{self.project_root}"
            )
            return

        self.set_running_state(True)

        self.status_label.setText("正在执行...")
        self.status_label.setStyleSheet(
            "font-size: 11px; color: #2563eb;"
        )

        self.append_log("")
        self.append_log("=" * 60)
        self.append_log(title)
        self.append_log(f"工作目录：{self.project_root}")
        self.append_log(f"执行命令：{command}")
        self.append_log("-" * 60)
        self.append_log("")

        self.process.setWorkingDirectory(
            str(self.project_root)
        )

        script = (
            "$OutputEncoding = "
            "[Console]::OutputEncoding = "
            "New-Object System.Text.UTF8Encoding; "
            "chcp 65001 > $null; "
            f"{command}"
        )

        self.process.start(
            "powershell.exe",
            [
                "-NoLogo",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                script
            ]
        )

    # --------------------------------------------------
    # 进程输出
    # --------------------------------------------------

    def read_process_output(self):

        data = self.process.readAllStandardOutput().data()

        if not data:
            return

        content = bytes(data).decode(
            "utf-8",
            errors="replace"
        )

        self.log_text.moveCursor(
            self.log_text.textCursor().MoveOperation.End
        )

        self.log_text.insertPlainText(content)
        self.log_text.ensureCursorVisible()

    def on_process_finished(self, exit_code):

        self.read_process_output()

        if exit_code == 0:

            self.append_log("")
            self.append_log("执行成功")

            self.status_label.setText("执行成功")
            self.status_label.setStyleSheet(
                "font-size: 11px; color: #16a34a;"
            )

            if self.current_variant is not None:
                self.open_apk_directory(
                    self.current_variant
                )

        else:

            self.append_log("")
            self.append_log(
                f"执行失败，退出代码：{exit_code}"
            )

            self.status_label.setText("执行失败")
            self.status_label.setStyleSheet(
                "font-size: 11px; color: #dc2626;"
            )

        self.current_variant = None
        self.set_running_state(False)

    def on_process_error(self, error):

        if error == QProcess.ProcessError.FailedToStart:
            self.append_log(
                "启动失败：无法启动 PowerShell，请检查系统环境。"
            )

            self.status_label.setText("启动失败")
            self.status_label.setStyleSheet(
                "font-size: 11px; color: #dc2626;"
            )

            self.current_variant = None
            self.set_running_state(False)

    # --------------------------------------------------
    # APK 目录
    # --------------------------------------------------

    def open_apk_directory(self, variant):

        apk_path = variant.get("apk_path", "").strip()

        if not apk_path:
            self.append_log(
                "该构建变体没有配置 APK 输出目录"
            )
            return

        directory = Path(apk_path)

        if not directory.is_absolute():
            directory = self.project_root / directory

        directory = directory.resolve()

        if not directory.exists():
            self.append_log(
                f"APK 输出目录不存在：{directory}"
            )
            return

        self.append_log(
            f"正在打开 APK 输出目录：{directory}"
        )

        QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(directory))
        )

    # --------------------------------------------------
    # 状态和日志
    # --------------------------------------------------

    def set_running_state(self, running):

        self.run_button.setEnabled(not running)
        self.command_edit.setEnabled(not running)
        self.select_command_button.setEnabled(not running)

        self.import_button.setEnabled(not running)
        self.export_button.setEnabled(not running)

        for button in self.action_buttons:
            button.setEnabled(not running)

    def append_log(self, content):

        self.log_text.appendPlainText(content)
        self.log_text.ensureCursorVisible()

    def clear_log(self):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.append_log(
                "任务执行中，暂不清空日志。"
            )
            return

        self.log_text.clear()

        self.status_label.setText("等待执行")
        self.status_label.setStyleSheet(
            "font-size: 11px; color: #64748b;"
        )

    def closeEvent(self, event):

        if self.process.state() != QProcess.ProcessState.NotRunning:

            result = StyledMessageBox.question(
                self,
                "确认退出",
                "当前命令仍在执行，确定退出并终止任务吗？",
                yes_text="确定退出",
                no_text="继续执行"
            )

            if result != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

        event.accept()
