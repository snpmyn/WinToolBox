import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QProcess, QUrl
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
        form.addRow("名称", self.name_edit)

        self.command_edit = QLineEdit(command)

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
            QMessageBox.warning(
                self,
                "提示",
                "请输入名称"
            )
            return

        if not command:
            QMessageBox.warning(
                self,
                "提示",
                "请输入任务或执行命令"
            )
            return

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
        self.load_config()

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
            return Path(sys._MEIPASS)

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

        project_title = QLabel("Android 项目")
        project_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        project_layout.addWidget(project_title)

        project_path_layout = QHBoxLayout()
        project_path_layout.setSpacing(6)

        self.project_path_edit = QLineEdit()
        self.project_path_edit.setReadOnly(True)

        project_path_layout.addWidget(
            self.project_path_edit, 1
        )

        browse_button = QPushButton("选择目录")
        browse_button.clicked.connect(
            self.select_project_directory
        )
        project_path_layout.addWidget(browse_button)

        project_layout.addLayout(project_path_layout)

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

        self.command_edit = QLineEdit()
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
    # 配置加载
    # --------------------------------------------------

    def load_config(self):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.warning(
                self,
                "提示",
                "当前有命令正在执行，暂时不能重新加载配置。"
            )
            return

        try:

            # 优先加载外部配置
            if self.config_path.exists():

                data = self.read_json_file(
                    self.config_path
                )

                self.validate_config(data)

                self.config = data

                self.append_log(
                    "外部配置文件加载成功。"
                )

            else:

                # 外部配置不存在，读取内置默认配置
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

                # 自动导出一份到外部
                if not self.save_config(show_message=False):
                    raise OSError(
                        "内置默认配置已加载，但导出到外部配置目录失败。"
                    )

                QMessageBox.information(
                    self,
                    "初始化完成",
                    "首次运行已加载内置默认配置，"
                    "并自动导出到外部配置文件：\n\n"
                    f"{self.config_path}\n\n"
                    "之后所有配置修改都会保存到这个外部文件。"
                )

                self.append_log(
                    "首次运行：已从内置默认 JSON 初始化外部配置。"
                )

            self.update_project_path()
            self.refresh_task_buttons()

        except (
                OSError,
                json.JSONDecodeError,
                ValueError,
                TypeError
        ) as exc:

            QMessageBox.critical(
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
                "配置文件根节点必须是 JSON 对象。"
            )

        if not isinstance(
                data.get("project_root", "."),
                str
        ):
            raise ValueError(
                "project_root 必须是字符串。"
            )

        variants = data.get("variants", [])
        quick_actions = data.get("quick_actions", [])

        if not isinstance(variants, list):
            raise ValueError(
                "variants 必须是数组。"
            )

        if not isinstance(quick_actions, list):
            raise ValueError(
                "quick_actions 必须是数组。"
            )

        for index, item in enumerate(variants):

            if not isinstance(item, dict):
                raise ValueError(
                    f"第 {index + 1} 个构建变体格式不正确。"
                )

            if not isinstance(item.get("name"), str):
                raise ValueError(
                    f"第 {index + 1} 个构建变体缺少名称。"
                )

            if not isinstance(item.get("task"), str):
                raise ValueError(
                    f"第 {index + 1} 个构建变体缺少 task。"
                )

            if not isinstance(
                    item.get("apk_path", ""),
                    str
            ):
                raise ValueError(
                    f"第 {index + 1} 个构建变体的 apk_path 必须是字符串。"
                )

        for index, item in enumerate(quick_actions):

            if not isinstance(item, dict):
                raise ValueError(
                    f"第 {index + 1} 个快捷指令格式不正确。"
                )

            if not isinstance(item.get("name"), str):
                raise ValueError(
                    f"第 {index + 1} 个快捷指令缺少名称。"
                )

            if not isinstance(item.get("cmd"), str):
                raise ValueError(
                    f"第 {index + 1} 个快捷指令缺少 cmd。"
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
            QMessageBox.warning(
                self,
                "提示",
                "命令执行期间不能保存配置。"
            )
            return False

        try:

            self.validate_config(self.config)

            # 始终只保存到外部配置文件
            self.write_json_file(
                self.config,
                self.config_path
            )

            if show_message:
                QMessageBox.information(
                    self,
                    "保存成功",
                    "配置文件已保存。"
                )

                self.append_log(
                    "外部配置文件保存成功。"
                )

            return True

        except (
                OSError,
                ValueError,
                TypeError
        ) as exc:

            QMessageBox.critical(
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
            QMessageBox.warning(
                self,
                "提示",
                "命令执行期间不能导入配置。"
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

            # 先读取并校验，校验通过前不修改当前配置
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

            QMessageBox.critical(
                self,
                "导入失败",
                f"配置文件读取或校验失败：\n\n{exc}"
            )
            return

        result = QMessageBox.question(
            self,
            "确认导入",
            "导入后将替换当前正在使用的外部配置。\n\n"
            "当前配置会先自动备份。\n\n"
            "内置默认 JSON 不会受到影响。\n\n"
            "确定继续吗？",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if result != QMessageBox.StandardButton.Yes:
            return

        old_config = self.config.copy()

        try:

            backup_path = self.backup_current_config()

            self.config = new_config

            if not self.save_config(show_message=False):
                self.config = old_config
                return

            self.update_project_path()
            self.refresh_task_buttons()

            message = "外部配置导入成功。"

            if backup_path:
                message += (
                    f"\n\n原配置备份位置：\n{backup_path}"
                )

            QMessageBox.information(
                self,
                "导入成功",
                message
            )

            self.append_log(
                f"已导入外部配置：{import_path}"
            )

        except (
                OSError,
                ValueError,
                TypeError
        ) as exc:

            self.config = old_config
            self.update_project_path()
            self.refresh_task_buttons()

            QMessageBox.critical(
                self,
                "导入失败",
                str(exc)
            )

    # --------------------------------------------------
    # 导出内置默认配置
    # --------------------------------------------------

    def export_default_config(self):

        if not self.default_config_path.exists():
            QMessageBox.critical(
                self,
                "导出失败",
                "未找到内置默认 JSON 文件：\n"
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

            # 直接复制内置默认文件，不使用当前外部配置
            shutil.copy2(
                self.default_config_path,
                export_path
            )

            QMessageBox.information(
                self,
                "导出成功",
                f"内置默认配置已导出：\n{export_path}"
            )

            self.append_log(
                f"已导出内置默认配置：{export_path}"
            )

        except OSError as exc:

            QMessageBox.critical(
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

        name = variants[index].get("name", "该构建变体")

        result = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除「{name}」吗？"
        )

        if result != QMessageBox.StandardButton.Yes:
            return

        variants.pop(index)

        self.refresh_task_buttons()
        self.save_config(show_message=False)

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

        name = actions[index].get("name", "该快捷指令")

        result = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除「{name}」吗？"
        )

        if result != QMessageBox.StandardButton.Yes:
            return

        actions.pop(index)

        self.refresh_task_buttons()
        self.save_config(show_message=False)

    # --------------------------------------------------
    # Gradle 执行
    # --------------------------------------------------

    def execute_gradle_task(self, index):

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

        data = bytes(
            self.process.readAllStandardOutput()
        )

        if not data:
            return

        content = data.decode(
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
            self.append_log("执行成功。")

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
                "该构建变体没有配置 APK 输出目录。"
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

            result = QMessageBox.question(
                self,
                "确认退出",
                "当前命令仍在执行，确定退出并终止任务吗？"
            )

            if result != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

            self.process.kill()
            self.process.waitForFinished(1500)

        event.accept()
