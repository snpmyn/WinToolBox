from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QFormLayout, QPushButton,
    QLineEdit, QFileDialog, QDialog, QDialogButtonBox,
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
