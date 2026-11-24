from PySide6.QtCore import QObject, Signal

from ..workers.disk_scan_worker import DiskScanWorker


class DiskScanManager(QObject):
    progress = Signal(int, int, str)
    scan_completed = Signal(object)
    scan_error = Signal(str)
    worker_finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.worker = None

    def start_scan(self, scan_path):

        if self.worker is not None and self.worker.isRunning():
            return False

        self.worker = DiskScanWorker(
            scan_path,
            self
        )

        self.worker.progress.connect(
            self.progress.emit
        )

        self.worker.scan_completed.connect(
            self.scan_completed.emit
        )

        self.worker.scan_error.connect(
            self.scan_error.emit
        )

        self.worker.finished.connect(
            self.worker_finished.emit
        )

        self.worker.start()

        return True

    def cancel_scan(self):

        if self.worker is not None and self.worker.isRunning():
            self.worker.requestInterruption()

    def is_running(self):

        return (
                self.worker is not None
                and self.worker.isRunning()
        )
