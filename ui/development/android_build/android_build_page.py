import json
import shutil
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QProcess, QUrl, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QPushButton, QLineEdit, QPlainTextEdit, QSplitter, QFileDialog,
    QScrollArea, QDialog, QMessageBox,
)

from .dialogs import (
    CommandPickerDialog, StyledMessageBox, ConfigItemDialog,
    AndroidBuildFlowDialog,
)
from .managers import ConfigManager, ProcessManager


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
        self.clear_command_button = None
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
        self.last_command_category = None
        self.last_command_scroll_value = 0

        self.process_manager = ProcessManager(self)
        self.process = self.process_manager.process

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

        return Path(__file__).resolve().parents[3]

    @staticmethod
    def get_resource_root():

        if getattr(sys, "frozen", False):
            return Path(str(sys._MEIPASS))

        return Path(__file__).resolve().parents[3]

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
                color: #1e293b;
                font-family: "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
                font-size: 12px;
            }

            QFrame#card {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 10px;
            }

            QLabel {
                background: transparent;
                border: none;
                color: #334155;
            }

            QLabel#sectionTitle {
                font-size: 13px;
                font-weight: 600;
                color: #0f172a;
            }

            QLabel#mutedHint {
                font-size: 11px;
                color: #94a3b8;
                padding: 8px 4px;
            }

            QLabel#statusBadge[state="idle"] {
                background-color: #f1f5f9;
                color: #64748b;
                border: 1px solid #e2e8f0;
                border-radius: 10px;
                padding: 2px 8px;
                font-size: 11px;
            }

            QLabel#statusBadge[state="running"] {
                background-color: #eff6ff;
                color: #2563eb;
                border: 1px solid #bfdbfe;
                border-radius: 10px;
                padding: 2px 8px;
                font-size: 11px;
            }

            QLabel#statusBadge[state="success"] {
                background-color: #f0fdf4;
                color: #16a34a;
                border: 1px solid #bbf7d0;
                border-radius: 10px;
                padding: 2px 8px;
                font-size: 11px;
            }

            QLabel#statusBadge[state="error"] {
                background-color: #fef2f2;
                color: #dc2626;
                border: 1px solid #fecaca;
                border-radius: 10px;
                padding: 2px 8px;
                font-size: 11px;
            }

            QPushButton {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 6px 12px;
                color: #334155;
            }

            QPushButton:hover {
                background-color: #f8fafc;
                border-color: #93c5fd;
                color: #1d4ed8;
            }

            QPushButton:pressed {
                background-color: #eff6ff;
            }

            QPushButton:disabled {
                color: #94a3b8;
                background-color: #f8fafc;
                border-color: #e2e8f0;
            }

            QPushButton#primaryButton {
                background-color: #2563eb;
                color: #ffffff;
                border: 1px solid #2563eb;
                font-weight: 500;
            }

            QPushButton#primaryButton:hover {
                background-color: #1d4ed8;
                border-color: #1d4ed8;
                color: #ffffff;
            }

            QPushButton#primaryButton:pressed {
                background-color: #1e40af;
            }

            QPushButton#taskButton {
                text-align: left;
                padding: 6px 10px;
                font-weight: 500;
            }

            QPushButton#smallButton {
                padding: 4px 8px;
                font-size: 11px;
                border-radius: 5px;
            }

            QPushButton#dangerSmallButton {
                padding: 4px 8px;
                font-size: 11px;
                border-radius: 5px;
                color: #64748b;
            }

            QPushButton#dangerSmallButton:hover {
                background-color: #fef2f2;
                border-color: #fca5a5;
                color: #dc2626;
            }

            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 6px 10px;
                color: #0f172a;
                selection-background-color: #dbeafe;
                selection-color: #1e3a8a;
            }

            QLineEdit:read-only {
                background-color: #f8fafc;
                color: #475569;
            }

            QLineEdit:focus {
                border-color: #2563eb;
            }

            QLineEdit#commandInput {
                font-family: "Cascadia Mono", Consolas, monospace;
                font-size: 10pt;
            }

            QPlainTextEdit {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                padding: 10px;
                font-family: "Cascadia Mono", Consolas, monospace;
                font-size: 10pt;
                color: #1e293b;
                selection-background-color: #bfdbfe;
                selection-color: #0f172a;
            }

            QScrollArea {
                background: transparent;
                border: none;
            }

            QScrollArea > QWidget > QWidget {
                background: transparent;
            }

            QSplitter {
                background: transparent;
                border: none;
            }

            QSplitter::handle {
                background-color: transparent;
                width: 6px;
            }

            QSplitter::handle:hover {
                background-color: #dbeafe;
                border-radius: 3px;
            }
        """)

    def set_status_badge(self, text: str, state: str):
        self.status_label.setText(text)
        self.status_label.setProperty("state", state)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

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
        config_layout.setContentsMargins(14, 10, 14, 10)
        config_layout.setSpacing(8)

        config_label = QLabel("配置文件")
        config_label.setObjectName("sectionTitle")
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
        project_layout.setContentsMargins(14, 12, 14, 12)
        project_layout.setSpacing(10)

        project_header = QHBoxLayout()
        project_header.setSpacing(6)

        project_title = QLabel("Android 项目")
        project_title.setObjectName("sectionTitle")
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
            14, 12, 14, 12
        )
        self.variant_layout.setSpacing(10)

        variant_header = QHBoxLayout()

        variant_title = QLabel("变体快速打包")
        variant_title.setObjectName("sectionTitle")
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
            14, 12, 14, 12
        )
        self.quick_layout.setSpacing(10)

        quick_header = QHBoxLayout()

        quick_title = QLabel("常用快捷指令")
        quick_title.setObjectName("sectionTitle")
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
            14, 12, 14, 12
        )
        command_layout.setSpacing(10)

        command_title = QLabel("命令执行")
        command_title.setObjectName("sectionTitle")
        command_layout.addWidget(command_title)

        command_input_layout = QHBoxLayout()
        command_input_layout.setSpacing(8)

        # 选择命令按钮
        self.select_command_button = QPushButton("选择")
        self.select_command_button.setFixedHeight(36)
        self.select_command_button.clicked.connect(
            self.show_command_picker
        )
        command_input_layout.addWidget(
            self.select_command_button
        )

        self.command_edit = QLineEdit()
        self.command_edit.setObjectName("commandInput")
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

        # 清空按钮
        self.clear_command_button = QPushButton("清空")
        self.clear_command_button.setFixedHeight(36)
        self.clear_command_button.clicked.connect(
            self.command_edit.clear
        )
        command_input_layout.addWidget(
            self.clear_command_button
        )

        # 执行按钮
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
            14, 12, 14, 12
        )
        log_layout.setSpacing(10)

        log_header = QHBoxLayout()
        log_header.setSpacing(8)

        log_title = QLabel("实时日志")
        log_title.setObjectName("sectionTitle")
        log_header.addWidget(log_title)

        log_header.addStretch()

        self.status_label = QLabel("等待执行")
        self.status_label.setObjectName("statusBadge")
        self.status_label.setProperty("state", "idle")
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

        dialog = CommandPickerDialog(
            self,
            initial_category=self.last_command_category,
            initial_scroll_value=self.last_command_scroll_value,
        )

        accepted = dialog.exec() == QDialog.DialogCode.Accepted

        self.last_command_category = dialog.current_category
        self.last_command_scroll_value = dialog.last_scroll_value

        if not accepted:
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
        return ConfigManager.read_json_file(path)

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
        return ConfigManager.validate_config(data)

    # --------------------------------------------------
    # 写入 JSON 文件
    # --------------------------------------------------

    @staticmethod
    def write_json_file(data, path: Path):
        return ConfigManager.write_json_file(data, path)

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
        return ConfigManager.backup_current_config(self.config_path)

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
            "确定继续吗",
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

            if item is None:
                continue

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
            empty_label.setObjectName("mutedHint")
            self.variant_list_layout.addWidget(
                empty_label
            )

        for index, variant in enumerate(variants):
            row = QHBoxLayout()
            row.setSpacing(6)

            name = variant.get("name", "未命名任务")
            task = variant.get("task", "")

            build_button = QPushButton(name)
            build_button.setObjectName("taskButton")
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
            delete_button.setObjectName("dangerSmallButton")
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
            empty_label.setObjectName("mutedHint")
            self.quick_list_layout.addWidget(
                empty_label
            )

        for index, action in enumerate(quick_actions):
            row = QHBoxLayout()
            row.setSpacing(6)

            name = action.get("name", "快捷指令")
            command = action.get("cmd", "")

            run_button = QPushButton(name)
            run_button.setObjectName("taskButton")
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
            delete_button.setObjectName("dangerSmallButton")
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
            f"确定删除「{name}」吗",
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
            f"确定删除「{name}」吗",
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

        # 特殊处理：打开 APK 输出总目录
        if name == "打开 APK 输出总目录":

            apk_directory = (
                    self.project_root
                    / "app"
                    / "build"
                    / "outputs"
                    / "apk"
            ).resolve()

            self.append_log("")
            self.append_log("=" * 60)
            self.append_log(
                f"开始执行快捷指令：{name}"
            )
            self.append_log(
                f"APK 输出目录：{apk_directory}"
            )
            self.append_log("-" * 60)

            if not apk_directory.is_dir():
                self.append_log(
                    f"执行失败：APK 输出目录不存在或已被删除：{apk_directory}"
                )

                self.set_status_badge("执行失败", "error")
                return

            self.append_log(
                "正在打开 APK 输出目录"
            )

            QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(apk_directory))
            )

            self.append_log("执行成功")

            self.set_status_badge("执行成功", "success")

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

        self.set_status_badge("正在执行...", "running")

        self.append_log("")
        self.append_log("=" * 60)
        self.append_log(title)
        self.append_log(f"工作目录：{self.project_root}")
        self.append_log(f"执行命令：{command}")
        self.append_log("-" * 60)
        self.append_log("")

        self.process_manager.start(
            command,
            str(self.project_root)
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

            self.set_status_badge("执行成功", "success")

            if self.current_variant is not None:
                self.open_apk_directory(
                    self.current_variant
                )

        else:

            self.append_log("")
            self.append_log(
                f"执行失败，退出代码：{exit_code}"
            )

            self.set_status_badge("执行失败", "error")

        self.current_variant = None
        self.set_running_state(False)

    def on_process_error(self, error):

        if error == QProcess.ProcessError.FailedToStart:
            self.append_log(
                "启动失败：无法启动 PowerShell，请检查系统环境。"
            )

            self.set_status_badge("启动失败", "error")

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
        self.clear_command_button.setEnabled(not running)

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

        self.set_status_badge("等待执行", "idle")

    def closeEvent(self, event):

        if self.process.state() != QProcess.ProcessState.NotRunning:

            result = StyledMessageBox.question(
                self,
                "确认退出",
                "当前命令仍在执行\n确定退出并终止任务吗",
                yes_text="确定退出",
                no_text="继续执行"
            )

            if result != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

        event.accept()
