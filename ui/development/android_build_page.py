import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QProcess
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QPlainTextEdit,
    QSplitter,
    QFileDialog,
    QScrollArea,
)


class AndroidBuildPage(QWidget):

    def __init__(self):
        super().__init__()

        self.config_path = (
                Path(__file__).resolve().parents[2]
                / "config"
                / "tasks.json"
        )

        self.config: dict[str, Any] = {}
        self.project_root = Path(__file__).resolve().parents[2]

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

        self.action_buttons = []

        self.setup_style()
        self.setup_ui()
        self.load_config()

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

            QPushButton#dangerButton {
                color: #dc2626;
                border-color: #fecaca;
            }

            QPushButton#dangerButton:hover {
                background-color: #fef2f2;
                border-color: #fca5a5;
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

        # 顶部配置区域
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
        config_layout.addWidget(self.config_path_edit, 1)

        reload_button = QPushButton("重新加载")
        reload_button.clicked.connect(self.load_config)
        config_layout.addWidget(reload_button)

        main_layout.addWidget(config_card)

        # 主体区域
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # 左侧功能区域
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 5, 0)
        left_layout.setSpacing(12)

        # 项目目录卡片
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

        browse_button = QPushButton("选择")
        browse_button.clicked.connect(
            self.select_project_directory
        )
        project_path_layout.addWidget(browse_button)

        project_layout.addLayout(project_path_layout)

        left_layout.addWidget(project_card)

        # 变体快速打包卡片
        self.variant_card = QFrame()
        self.variant_card.setObjectName("card")

        self.variant_layout = QVBoxLayout(self.variant_card)
        self.variant_layout.setContentsMargins(12, 12, 12, 12)
        self.variant_layout.setSpacing(9)

        variant_title = QLabel("变体快速打包")
        variant_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        self.variant_layout.addWidget(variant_title)

        self.variant_hint = QLabel("根据配置文件生成构建任务")
        self.variant_hint.setStyleSheet(
            "font-size: 11px; color: #94a3b8;"
        )
        self.variant_layout.addWidget(self.variant_hint)

        left_layout.addWidget(self.variant_card)

        # 快捷指令卡片
        self.quick_card = QFrame()
        self.quick_card.setObjectName("card")

        self.quick_layout = QVBoxLayout(self.quick_card)
        self.quick_layout.setContentsMargins(12, 12, 12, 12)
        self.quick_layout.setSpacing(9)

        quick_title = QLabel("常用快捷指令")
        quick_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        self.quick_layout.addWidget(quick_title)

        self.quick_hint = QLabel("执行配置文件中的快捷命令")
        self.quick_hint.setStyleSheet(
            "font-size: 11px; color: #94a3b8;"
        )
        self.quick_layout.addWidget(self.quick_hint)

        left_layout.addWidget(self.quick_card)

        left_layout.addStretch()

        left_scroll.setWidget(left_widget)

        # 右侧命令与日志
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(5, 0, 0, 0)
        right_layout.setSpacing(12)

        # 命令输入卡片
        command_card = QFrame()
        command_card.setObjectName("card")

        command_layout = QVBoxLayout(command_card)
        command_layout.setContentsMargins(12, 12, 12, 12)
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

        # 日志卡片
        log_card = QFrame()
        log_card.setObjectName("card")

        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(12, 12, 12, 12)
        log_layout.setSpacing(9)

        log_header = QHBoxLayout()

        log_title = QLabel("实时执行日志")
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

        splitter.setSizes([320, 650])

        main_layout.addWidget(splitter, 1)

    # --------------------------------------------------
    # 配置文件
    # --------------------------------------------------

    def load_config(self):

        if not self.config_path.exists():
            self.config = {}
            self.project_root = self.config_path.parent.parent

            self.project_path_edit.setText(
                str(self.project_root)
            )

            self.refresh_task_buttons()

            self.append_log(
                f"配置文件不存在：{self.config_path}"
            )
            self.append_log(
                "请创建 config/tasks.json 并填写项目配置。"
            )

            return

        try:

            with open(
                    self.config_path,
                    "r",
                    encoding="utf-8"
            ) as file:
                self.config = json.load(file)

            project_path = self.config.get(
                "project_root", "."
            )

            project_path = Path(project_path)

            if not project_path.is_absolute():
                project_path = (
                        self.config_path.parent / project_path
                )

            self.project_root = project_path.resolve()

            self.project_path_edit.setText(
                str(self.project_root)
            )

            self.refresh_task_buttons()

            self.append_log("配置文件加载成功")

            if not self.project_root.exists():
                self.append_log(
                    f"项目目录不存在：{self.project_root}"
                )

        except (OSError, json.JSONDecodeError) as exc:

            self.config = {}
            self.refresh_task_buttons()

            self.append_log(
                f"配置文件加载失败：{exc}"
            )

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

        self.append_log(
            f"已选择项目目录：{self.project_root}"
        )

    # --------------------------------------------------
    # 动态生成构建按钮
    # --------------------------------------------------

    def clear_layout(self, layout):

        while layout.count():

            item = layout.takeAt(0)

            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

            child_layout = item.layout()

            if child_layout is not None:
                self.clear_layout(child_layout)

    def refresh_task_buttons(self):

        self.clear_layout(self.variant_layout)
        self.clear_layout(self.quick_layout)

        self.action_buttons.clear()

        # 恢复标题
        variant_title = QLabel("变体快速打包")
        variant_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        self.variant_layout.addWidget(variant_title)

        variants = self.config.get("variants", [])

        if not variants:
            hint = QLabel("暂无构建变体，请检查 tasks.json")
            hint.setStyleSheet(
                "font-size: 11px; color: #94a3b8;"
            )
            self.variant_layout.addWidget(hint)

        for variant in variants:
            name = variant.get("name", "未命名任务")
            task = variant.get("task", "")

            button = QPushButton(name)
            button.setToolTip(task)

            button.clicked.connect(
                lambda checked=False, t=task, n=name:
                self.execute_gradle_task(t, n)
            )

            self.variant_layout.addWidget(button)
            self.action_buttons.append(button)

        # 快捷指令
        quick_title = QLabel("常用快捷指令")
        quick_title.setStyleSheet(
            "font-weight: bold; font-size: 14px;"
        )
        self.quick_layout.addWidget(quick_title)

        quick_actions = self.config.get(
            "quick_actions", []
        )

        if not quick_actions:
            hint = QLabel("暂无快捷指令")
            hint.setStyleSheet(
                "font-size: 11px; color: #94a3b8;"
            )
            self.quick_layout.addWidget(hint)

        for action in quick_actions:
            name = action.get("name", "快捷命令")
            command = action.get("command", "")

            button = QPushButton(name)
            button.setToolTip(command)

            button.clicked.connect(
                lambda checked=False, c=command, n=name:
                self.execute_quick_action(c, n)
            )

            self.quick_layout.addWidget(button)
            self.action_buttons.append(button)

    # --------------------------------------------------
    # 命令执行
    # --------------------------------------------------

    def execute_gradle_task(self, task, name):

        if not task:
            self.append_log("Gradle 任务为空")
            return

        gradle_path = self.project_root / "gradlew.bat"

        if not gradle_path.exists():
            self.append_log(
                f"未找到 Gradle Wrapper：{gradle_path}"
            )
            return

        command = f".\\gradlew.bat {task}"

        self.start_command(
            command,
            f"开始执行构建任务：{name}"
        )

    def execute_quick_action(self, command, name):

        if not command:
            self.append_log("快捷命令为空")
            return

        self.start_command(
            command,
            f"开始执行快捷指令：{name}"
        )

    def execute_custom_command(self):

        command = self.command_edit.text().strip()

        if not command:
            return

        self.start_command(
            command,
            "执行自定义命令"
        )

    def start_command(self, command, title):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.append_log("当前已有任务正在执行，请稍候。")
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
        self.append_log("=" * 55)
        self.append_log(title)
        self.append_log(f"工作目录：{self.project_root}")
        self.append_log(f"执行命令：{command}")
        self.append_log("-" * 55)

        self.process.setWorkingDirectory(
            str(self.project_root)
        )

        # 设置 PowerShell 输出为 UTF-8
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

    def on_process_finished(self, exit_code, exit_status):

        self.read_process_output()

        if exit_code == 0:

            self.append_log("")
            self.append_log("执行成功")

            self.status_label.setText("执行成功")
            self.status_label.setStyleSheet(
                "font-size: 11px; color: #16a34a;"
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

            self.set_running_state(False)

    # --------------------------------------------------
    # 状态与日志
    # --------------------------------------------------

    def set_running_state(self, running):

        self.run_button.setEnabled(not running)
        self.command_edit.setEnabled(not running)

        for button in self.action_buttons:
            button.setEnabled(not running)

    def append_log(self, text):

        self.log_text.appendPlainText(text)

        self.log_text.ensureCursorVisible()

    def clear_log(self):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.append_log("任务执行中，暂不清空日志。")
            return

        self.log_text.clear()
        self.status_label.setText("等待执行")
        self.status_label.setStyleSheet(
            "font-size: 11px; color: #64748b;"
        )

    def closeEvent(self, event):

        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()
            self.process.waitForFinished(1000)

        super().closeEvent(event)
