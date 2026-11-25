from PySide6.QtCore import QObject, Signal

from ..workers.disk_scan_worker import DiskScanWorker


class DiskScanManager(QObject):
    """管理后台磁盘扫描线程的启动、取消与生命周期状态。"""

    progress = Signal(int, int, str)
    scan_completed = Signal(object)
    scan_error = Signal(str)
    worker_finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker = None

    def start_scan(self, scan_path):
        """启动后台扫描任务；若已有任务正在运行或路径无效则返回 False。"""
        if not scan_path or self.is_running():
            return False

        # 若存在尚未销毁的旧 worker 引用，先断开其信号并交由 Qt 延迟释放
        if self.worker is not None:
            old_worker = self.worker
            self.worker = None
            try:
                old_worker.disconnect()
            except RuntimeError:
                pass
            old_worker.deleteLater()

        worker = DiskScanWorker(scan_path, self)
        self.worker = worker

        worker.progress.connect(self.progress.emit)
        worker.scan_completed.connect(self.scan_completed.emit)
        worker.scan_error.connect(self.scan_error.emit)

        # 线程结束后立即释放引用并通知上层，随后再由 Qt 延迟删除对象
        worker.finished.connect(
            lambda w=worker: self._on_worker_finished(w)
        )
        worker.finished.connect(worker.deleteLater)

        worker.start()
        return True

    def _on_worker_finished(self, worker):
        if self.worker is worker:
            self.worker = None
        self.worker_finished.emit()

    def cancel_scan(self):
        """请求中断当前正在运行的扫描线程。"""
        worker = self.worker
        if worker is not None and worker.isRunning():
            worker.requestInterruption()

    def is_running(self):
        """判断当前是否有扫描线程处于运行状态。"""
        return self.worker is not None and self.worker.isRunning()
