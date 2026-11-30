import heapq
import os
import sqlite3
import tempfile
import time

from PySide6.QtCore import QThread, Signal

from ..utils.resource_utils import normalize_path

TOP_LARGE_FILES_LIMIT = 100
COMMIT_BATCH_SIZE = 10000
PROGRESS_INTERVAL_SECONDS = 0.3


class DiskScanWorker(QThread):
    """后台磁盘扫描线程，将目录结构与大小写入临时 SQLite 数据库。"""

    progress = Signal(int, int, str)
    scan_completed = Signal(object)
    scan_error = Signal(str)

    def __init__(self, scan_path, parent=None):
        super().__init__(parent)

        self.scan_path = normalize_path(scan_path) if scan_path else ""

        self.scanned_files = 0
        self.scanned_dirs = 0
        self.skipped_count = 0

        # 最小堆：(file_size, seq, file_path)
        self.top_files = []
        self.file_counter = 0

        self.last_progress_time = 0.0

        self.db_path = None
        self.conn = None
        self.pending_ops = 0

    def run(self):
        scan_succeeded = False
        try:
            result = self.scan_directory()
            scan_succeeded = True
            self.scan_completed.emit(result)
        except Exception as e:
            self.scan_error.emit(f"{type(e).__name__}: {e}")
        finally:
            self._close_database()
            # 若扫描未正常返回结果（如建库或遍历中途抛出异常），清理临时数据库
            if not scan_succeeded:
                self._remove_temp_database()

    def _close_database(self):
        if self.conn is not None:
            try:
                self.conn.commit()
            except sqlite3.Error:
                pass
            try:
                self.conn.close()
            except sqlite3.Error:
                pass
            self.conn = None

    def _remove_temp_database(self):
        db_path = self.db_path
        self.db_path = None
        if not db_path:
            return
        for suffix in ("", "-journal", "-wal", "-shm"):
            target = db_path + suffix
            try:
                if os.path.exists(target):
                    os.remove(target)
            except OSError:
                pass

    def _mark_db_op(self, force=False):
        self.pending_ops += 1
        if force or self.pending_ops >= COMMIT_BATCH_SIZE:
            self.conn.commit()
            self.pending_ops = 0

    def create_database(self):
        fd, self.db_path = tempfile.mkstemp(
            prefix="winkit_scan_",
            suffix=".db"
        )
        os.close(fd)

        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA journal_mode=OFF")
        self.conn.execute("PRAGMA synchronous=OFF")
        self.conn.execute("PRAGMA temp_store=MEMORY")
        self.conn.execute("PRAGMA cache_size=-8192")

        self.conn.execute(
            """
            CREATE TABLE directories
            (
                id        INTEGER PRIMARY KEY,
                parent_id INTEGER,
                name      TEXT    NOT NULL,
                path      TEXT    NOT NULL,
                size      INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        self.conn.execute(
            """
            CREATE INDEX idx_directories_parent
                ON directories (parent_id)
            """
        )

        self.conn.commit()
        self.pending_ops = 0

    def insert_directory(self, parent_id, name, path):
        cursor = self.conn.execute(
            """
            INSERT INTO directories (parent_id, name, path, size)
            VALUES (?, ?, ?, 0)
            """,
            (parent_id, name, path)
        )
        self._mark_db_op()
        return cursor.lastrowid

    def _add_directory_size(self, dir_id, delta_size):
        if dir_id is None or delta_size == 0:
            return
        self.conn.execute(
            """
            UPDATE directories
            SET size = size + ?
            WHERE id = ?
            """,
            (delta_size, dir_id)
        )
        self._mark_db_op()

    def _get_directory_size(self, dir_id):
        row = self.conn.execute(
            """
            SELECT size
            FROM directories
            WHERE id = ?
            """,
            (dir_id,)
        ).fetchone()
        return int(row[0]) if row and row[0] is not None else 0

    def scan_directory(self):
        if not self.scan_path or not os.path.isdir(self.scan_path):
            raise FileNotFoundError(
                f"扫描路径不存在或不是有效目录: {self.scan_path}"
            )

        self.create_database()

        root_name = (
                os.path.basename(os.path.normpath(self.scan_path))
                or self.scan_path
        )
        root_id = self.insert_directory(None, root_name, self.scan_path)

        # 栈元素: (current_path, current_id, parent_id, visited)
        stack: list[tuple[str, int, int | None, bool]] = [
            (self.scan_path, root_id, None, False)
        ]
        interrupted = False

        while stack:
            current_path, current_id, parent_id, visited = stack.pop()

            # 后序结算：当前目录及其已压入子目录处理完毕后，向上累加自身已统计大小
            if visited:
                directory_size = self._get_directory_size(current_id)
                if parent_id is not None:
                    self._add_directory_size(parent_id, directory_size)
                continue

            if self.isInterruptionRequested():
                interrupted = True
                continue

            # 先压入结算标记，确保子目录先出栈并完成统计
            stack.append((current_path, current_id, parent_id, True))

            own_size = 0
            dir_scan_finished = False

            try:
                with os.scandir(current_path) as entries:
                    for entry in entries:
                        if self.isInterruptionRequested():
                            interrupted = True
                            break

                        try:
                            if entry.is_symlink():
                                continue

                            if entry.is_dir(follow_symlinks=False):
                                child_id = self.insert_directory(
                                    current_id,
                                    entry.name,
                                    entry.path
                                )
                                self.scanned_dirs += 1
                                stack.append(
                                    (entry.path, child_id, current_id, False)
                                )
                            elif entry.is_file(follow_symlinks=False):
                                stat = entry.stat(follow_symlinks=False)
                                file_size = max(0, int(stat.st_size))
                                own_size += file_size
                                self.scanned_files += 1
                                self.add_large_file(file_size, entry.path)
                        except (PermissionError, FileNotFoundError, OSError):
                            self.skipped_count += 1

                        self.emit_progress(current_path)
                    else:
                        # 仅当 for 循环自然结束（未被中断 break）时，视为当前目录直属条目遍历完整
                        dir_scan_finished = True
            except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
                self.skipped_count += 1

            # 仅在当前目录完整遍历结束时记录其直属文件大小，避免中途截断产生半截数据
            if dir_scan_finished and own_size > 0:
                self._add_directory_size(current_id, own_size)

        self._mark_db_op(force=True)
        root_size = self._get_directory_size(root_id)

        large_files = [
            {"size": item[0], "path": item[2]}
            for item in self.top_files
        ]
        large_files.sort(key=lambda item: item["size"], reverse=True)

        self._close_database()

        return {
            "db_path": self.db_path,
            "root_id": root_id,
            "root_size": root_size,
            "large_files": large_files,
            "scanned_files": self.scanned_files,
            "scanned_dirs": self.scanned_dirs,
            "skipped_count": self.skipped_count,
            "cancelled": interrupted or self.isInterruptionRequested()
        }

    def add_large_file(self, size, path):
        self.file_counter += 1
        item = (size, self.file_counter, path)

        if len(self.top_files) < TOP_LARGE_FILES_LIMIT:
            heapq.heappush(self.top_files, item)
        elif size > self.top_files[0][0]:
            heapq.heapreplace(self.top_files, item)

    def emit_progress(self, current_path):
        now = time.monotonic()
        if now - self.last_progress_time >= PROGRESS_INTERVAL_SECONDS:
            self.last_progress_time = now
            self.progress.emit(
                self.scanned_files,
                self.skipped_count,
                current_path
            )
