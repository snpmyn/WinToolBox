import heapq
import os
import time

from PySide6.QtCore import QThread, Signal

from ..utils.resource_utils import normalize_path


def calculate_directory_sizes(root_node):
    stack = [(root_node, False)]

    while stack:

        node, visited = stack.pop()

        if visited:

            node["size"] = (
                    node.get("_file_size", 0)
                    + sum(
                child["size"]
                for child in node["children"]
            )
            )

            node.pop("_file_size", None)

        else:

            stack.append((node, True))

            for child in node["children"]:
                stack.append((child, False))


class DiskScanWorker(QThread):
    progress = Signal(int, int, str)
    scan_completed = Signal(object)
    scan_error = Signal(str)

    def __init__(self, scan_path, parent=None):
        super().__init__(parent)

        self.scan_path = normalize_path(scan_path)

        self.scanned_files = 0
        self.skipped_count = 0

        # 最多保留 100 个最大文件
        self.top_files = []
        self.file_counter = 0

        self.last_progress_time = 0

    def run(self):

        try:
            result = self.scan_directory()
            self.scan_completed.emit(result)

        except Exception as e:
            self.scan_error.emit(str(e))

    def scan_directory(self):

        root_name = os.path.basename(
            os.path.normpath(self.scan_path)
        ) or self.scan_path

        root_node = {
            "name": root_name,
            "path": self.scan_path,
            "size": 0,
            "children": []
        }

        # 使用迭代方式遍历，避免深层目录递归导致栈溢出
        stack = [
            (self.scan_path, root_node, False)
        ]

        while stack:

            if self.isInterruptionRequested():
                break

            current_path, current_node, visited = stack.pop()

            # 第二次访问目录时，汇总子目录容量
            if visited:
                current_node["size"] = sum(
                    child["size"]
                    for child in current_node["children"]
                ) + current_node.get("_file_size", 0)

                current_node.pop("_file_size", None)
                continue

            stack.append(
                (current_path, current_node, True)
            )

            try:
                with os.scandir(current_path) as entries:

                    for entry in entries:

                        if self.isInterruptionRequested():
                            break

                        try:
                            if entry.is_symlink():
                                continue

                            if entry.is_dir(
                                    follow_symlinks=False
                            ):

                                child_node = {
                                    "name": entry.name,
                                    "path": entry.path,
                                    "size": 0,
                                    "children": []
                                }

                                current_node["children"].append(
                                    child_node
                                )

                                stack.append(
                                    (
                                        entry.path,
                                        child_node,
                                        False
                                    )
                                )

                            elif entry.is_file(
                                    follow_symlinks=False
                            ):

                                stat = entry.stat(
                                    follow_symlinks=False
                                )

                                file_size = stat.st_size

                                current_node["_file_size"] = (
                                        current_node.get("_file_size", 0)
                                        + file_size
                                )

                                self.scanned_files += 1

                                self.add_large_file(
                                    file_size,
                                    entry.path
                                )

                        except (
                                PermissionError,
                                FileNotFoundError,
                                OSError
                        ):
                            self.skipped_count += 1

                        self.emit_progress(current_path)

            except (
                    PermissionError,
                    FileNotFoundError,
                    NotADirectoryError,
                    OSError
            ):
                self.skipped_count += 1

        # 确保中途取消时，已经扫描的目录也能汇总容量
        calculate_directory_sizes(root_node)

        large_files = [
            {
                "size": item[0],
                "path": item[2]
            }
            for item in self.top_files
        ]

        large_files.sort(
            key=lambda item: item["size"],
            reverse=True
        )

        return {
            "root": root_node,
            "large_files": large_files,
            "scanned_files": self.scanned_files,
            "skipped_count": self.skipped_count,
            "cancelled": self.isInterruptionRequested()
        }

    def add_large_file(self, size, path):

        self.file_counter += 1

        item = (
            size,
            self.file_counter,
            path
        )

        if len(self.top_files) < 100:
            heapq.heappush(
                self.top_files,
                item
            )

        elif size > self.top_files[0][0]:
            heapq.heapreplace(
                self.top_files,
                item
            )

    def emit_progress(self, current_path):

        now = time.monotonic()

        if now - self.last_progress_time >= 0.3:
            self.last_progress_time = now

            self.progress.emit(
                self.scanned_files,
                self.skipped_count,
                current_path
            )
