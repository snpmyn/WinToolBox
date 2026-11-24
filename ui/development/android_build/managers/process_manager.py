from PySide6.QtCore import QObject, QProcess


class ProcessManager(QObject):
    """封装 QProcess 生命周期；页面仍负责展示输出和更新界面状态。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

    def start(self, command: str, working_directory: str):
        """在指定工作目录启动 PowerShell，保持原 UTF-8 输出设置。"""
        self.process.setWorkingDirectory(working_directory)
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
                "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-Command", script,
            ],
        )
