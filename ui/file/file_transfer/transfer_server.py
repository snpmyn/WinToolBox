import base64
import hashlib
import json
import os
import platform
import re
import secrets
import socket
import struct
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, TypedDict
from urllib.parse import parse_qs, quote, urlparse

from PySide6.QtCore import QObject, Signal

from file.file_transfer.mobile_transfer_view import MOBILE_HTML

TRANSFER_PORT = 8765
BUFFER_SIZE = 1024 * 512
MAX_FILE_SIZE = 10 * 1024 * 1024 * 1024

DOWNLOAD_START_TIMEOUT = 30
DOWNLOAD_TIMEOUT = 3600
INTERRUPTED_GRACE_SECONDS = 300.0
COMPLETED_TASK_RETENTION_SECONDS = 300.0
SAVE_ACK_WAIT_SECONDS = 1.5
PROGRESS_NOTIFY_INTERVAL = 0.12

_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$", re.IGNORECASE)


class DownloadTask(TypedDict):
    file_id: str
    file_path: Path
    name: str
    total: int
    current: int
    status: str
    download_url: str
    started_event: threading.Event
    event: threading.Event
    saved_event: threading.Event
    saved_on_mobile: bool
    finished_at: float | None
    stream_lock: threading.Lock
    stream_epoch: int
    active_cancel_event: threading.Event | None
    active_stream: bool
    last_active_at: float
    success: bool
    message: str


def _parse_byte_range(range_header: str | None, file_size: int) -> tuple[int, int] | None:
    if not range_header or file_size <= 0:
        return None
    header = range_header.strip()
    if "," in header:
        return None
    match = _RANGE_RE.match(header)
    if not match:
        return None

    start_str, end_str = match.group(1), match.group(2)
    if not start_str and not end_str:
        return None

    if start_str:
        start = int(start_str)
        if start >= file_size:
            return None
        if end_str:
            end = min(int(end_str), file_size - 1)
        else:
            end = file_size - 1
    else:
        suffix_len = int(end_str)
        if suffix_len <= 0:
            return None
        start = max(0, file_size - suffix_len)
        end = file_size - 1

    if start > end:
        return None
    return start, end


def _is_preferred_lan_ip(ip: str) -> bool:
    if not ip or ip.startswith("127.") or ip.startswith("169.254."):
        return False
    parts = ip.split(".")
    if len(parts) != 4:
        return False
    try:
        a, b = int(parts[0]), int(parts[1])
    except ValueError:
        return False
    if a == 192 and b == 168:
        return True
    if a == 10:
        return True
    if a == 172 and 16 <= b <= 31:
        return True
    return False


def has_reachable_lan_ip(ip: str) -> bool:
    if not ip or ip.startswith("127.") or ip.startswith("169.254.") or ip == "0.0.0.0":
        return False
    return True


def detect_wifi_connected() -> bool | None:
    """尝试检测当前电脑是否连接 Wi-Fi；无法判定时返回 None。"""
    system = platform.system().lower()
    try:
        if system == "windows":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            proc = subprocess.run(
                ["netsh", "wlan", "show", "interfaces"],
                capture_output=True,
                text=True,
                timeout=1.5,
                creationflags=creationflags,
            )
            if proc.returncode != 0:
                return None
            out = proc.stdout or ""
            if "100%" in out and ("SSID" in out or "ssid" in out.lower()):
                return True
            if re.search(r"^\s*(状态|State)\s*:\s*(已连接|connected)\s*$", out, re.MULTILINE | re.IGNORECASE):
                return True
            if re.search(r"^\s*(状态|State)\s*:\s*(已断开|disconnected)\s*$", out, re.MULTILINE | re.IGNORECASE):
                return False
            return False

        if system == "darwin":
            proc = subprocess.run(
                ["networksetup", "-listallhardwareports"],
                capture_output=True,
                text=True,
                timeout=1.5,
            )
            if proc.returncode != 0:
                return None
            wifi_dev = None
            current_port = None
            for line in (proc.stdout or "").splitlines():
                if "Hardware Port:" in line:
                    current_port = line.split(":", 1)[1].strip()
                elif "Device:" in line and current_port and "wi-fi" in current_port.lower():
                    wifi_dev = line.split(":", 1)[1].strip()
                    break
            if not wifi_dev:
                return None
            ip_proc = subprocess.run(
                ["ipconfig", "getifaddr", wifi_dev],
                capture_output=True,
                text=True,
                timeout=1.5,
            )
            return bool((ip_proc.stdout or "").strip())

        if system == "linux":
            wireless_path = Path("/proc/net/wireless")
            if wireless_path.exists():
                content = wireless_path.read_text(encoding="utf-8", errors="ignore")
                lines = [ln.strip() for ln in content.splitlines()[2:] if ln.strip()]
                return len(lines) > 0
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return None


def get_local_ip() -> str:
    candidates: list[str] = []

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.5)
    try:
        sock.connect(("223.5.5.5", 80))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
            candidates.append(ip)
    except OSError:
        pass
    finally:
        sock.close()

    try:
        _, _, ips = socket.gethostbyname_ex(socket.gethostname())
        for ip in ips:
            if ip and not ip.startswith("127.") and ip not in candidates:
                candidates.append(ip)
    except OSError:
        pass

    for ip in candidates:
        if _is_preferred_lan_ip(ip):
            return ip

    for ip in candidates:
        if not ip.startswith("169.254."):
            return ip

    return candidates[0] if candidates else "127.0.0.1"


def safe_filename(filename: str) -> str:
    filename = os.path.basename(filename)
    filename = filename.replace("/", "_").replace("\\", "_")

    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, "_")

    filename = filename.strip(" .")
    return filename or "received_file"


def unique_path(directory: Path, filename: str) -> Path:
    path = directory / filename
    if not path.exists():
        return path

    stem = path.stem
    suffix = path.suffix
    index = 1

    while True:
        new_path = directory / f"{stem} ({index}){suffix}"
        if not new_path.exists():
            return new_path
        index += 1


def format_size(size: float | int) -> str:
    size = float(size)
    units = ["B", "KB", "MB", "GB", "TB"]

    for unit in units:
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024

    return f"{size:.1f} TB"


class TransferSignals(QObject):
    client_status_changed = Signal(bool)

    upload_progress = Signal(str, int, int)
    upload_finished = Signal(str, bool, str)

    send_progress = Signal(str, int, int)
    send_finished = Signal(str, bool, str)
    transfer_finished = Signal(bool, str)


class WebSocketClient:
    def __init__(self, connection: socket.socket):
        self.connection = connection
        self.send_lock = threading.Lock()
        self.closed = False

    def send_frame(self, opcode: int, data: bytes | str = b"") -> None:
        raw = data.encode("utf-8") if isinstance(data, str) else data
        length = len(raw)

        if length < 126:
            header = bytes([0x80 | opcode, length])
        elif length <= 65535:
            header = bytes([0x80 | opcode, 126]) + struct.pack("!H", length)
        else:
            header = bytes([0x80 | opcode, 127]) + struct.pack("!Q", length)

        with self.send_lock:
            if self.closed:
                raise ConnectionError("手机连接已断开")
            self.connection.sendall(header + raw)

    def send_text(self, data: Any) -> None:
        self.send_frame(0x1, json.dumps(data, ensure_ascii=False))

    def send_pong(self, data: bytes) -> None:
        self.send_frame(0xA, data)

    def send_ping(self, data: bytes = b"ping") -> None:
        self.send_frame(0x9, data)

    def close(self) -> None:
        with self.send_lock:
            if self.closed:
                return
            self.closed = True

            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            try:
                self.connection.close()
            except OSError:
                pass


class FileTransferServer:
    def __init__(self, save_directory: str | Path):
        self.save_directory = Path(save_directory)
        self.token = secrets.token_urlsafe(24)

        self.shared_files: dict[str, Path] = {}
        self.lock = threading.Lock()

        self.signals = TransferSignals()

        self.http_server: ThreadingHTTPServer | None = None
        self.server_thread: threading.Thread | None = None

        self.mobile_client: WebSocketClient | None = None
        self.mobile_client_lock = threading.Lock()

        self.transfer_lock = threading.Lock()
        self.transfer_running = False
        self.stop_event = threading.Event()

        self.download_lock = threading.Lock()
        self.active_downloads: dict[str, DownloadTask] = {}

        self.local_ip = get_local_ip()
        # noinspection HttpUrlsUsage
        self.address = f"http://{self.local_ip}:{TRANSFER_PORT}/?token={self.token}"

    def get_save_directory(self) -> Path:
        with self.lock:
            return self.save_directory

    def set_save_directory(self, directory: str | Path) -> None:
        with self.lock:
            self.save_directory = Path(directory)

    def _prune_finished_downloads_locked(self, now: float, *, force_finished: bool = False) -> None:
        expired_ids: list[str] = []
        for did, task in self.active_downloads.items():
            finished_at = task.get("finished_at")
            if finished_at is None:
                continue
            if force_finished or (now - finished_at) >= COMPLETED_TASK_RETENTION_SECONDS:
                expired_ids.append(did)
        for did in expired_ids:
            self.active_downloads.pop(did, None)

    @staticmethod
    def _mark_task_finished_locked(task: DownloadTask, now: float) -> None:
        if task.get("finished_at") is None:
            task["finished_at"] = now

    def start(self) -> None:
        self.stop_event.clear()
        handler = self.create_handler()

        class ReusableThreadingHTTPServer(ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        http_server = ReusableThreadingHTTPServer(
            ("0.0.0.0", TRANSFER_PORT),
            handler
        )

        server_thread = threading.Thread(
            target=http_server.serve_forever,
            kwargs={"poll_interval": 0.2},
            daemon=True
        )

        self.http_server = http_server
        self.server_thread = server_thread

        server_thread.start()

    def send_mobile_message(self, message: dict[str, Any]) -> bool:
        with self.mobile_client_lock:
            client = self.mobile_client

        if client is None or client.closed:
            return False

        try:
            client.send_text(message)
            return True
        except (OSError, ConnectionError, RuntimeError):
            with self.mobile_client_lock:
                if self.mobile_client is client:
                    self.mobile_client = None
                    self.signals.client_status_changed.emit(False)
            client.close()
            return False

    def send_download_snapshot(self, client: WebSocketClient) -> None:
        now = time.monotonic()
        with self.download_lock:
            self._prune_finished_downloads_locked(now)
            snapshots = [
                {
                    "id": task["file_id"],
                    "download_id": download_id,
                    "name": task["name"],
                    "size": task["total"],
                    "current": task["current"],
                    "total": task["total"],
                    "status": task["status"],
                    "message": task.get("message", ""),
                    "download_url": task["download_url"],
                }
                for download_id, task in self.active_downloads.items()
            ]

        for snapshot in snapshots:
            try:
                if client.closed:
                    return
                client.send_text({"type": "task_snapshot", **snapshot})
            except (OSError, ConnectionError, RuntimeError):
                return

    def create_handler(self):
        transfer_server = self

        class RequestHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def handle(self) -> None:
                try:
                    super().handle()
                except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                    self.close_connection = True

            # noinspection PyShadowingBuiltins
            def log_message(self, format: str, *args: Any) -> None:
                pass

            def send_json(self, status: int, data: Any) -> None:
                content = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(content)
                self.close_connection = True

            @staticmethod
            def check_token(query: dict[str, list[str]]) -> bool:
                token = query.get("token", [""])[0]
                return secrets.compare_digest(token, transfer_server.token)

            def do_GET(self) -> None:
                if transfer_server.stop_event.is_set():
                    self.close_connection = True
                    return

                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)

                if not self.check_token(query):
                    self.send_error(403, "Invalid Token")
                    self.close_connection = True
                    return

                if parsed.path == "/":
                    self.show_mobile_page()
                    return

                if parsed.path == "/api/files":
                    self.show_shared_files()
                    return

                if parsed.path == "/ws":
                    self.handle_websocket()
                    return

                if parsed.path.startswith("/download/"):
                    file_id = parsed.path.split("/")[-1]
                    self.download_file(file_id)
                    return

                if parsed.path.startswith("/receive/"):
                    file_id = parsed.path.split("/")[-1]
                    download_id = query.get("download_id", [""])[0]
                    req_epoch_raw = query.get("stream_epoch", ["0"])[0]
                    try:
                        req_epoch = int(req_epoch_raw)
                    except ValueError:
                        req_epoch = 0
                    self.download_to_mobile(file_id, download_id, req_epoch)
                    return

                self.send_error(404)
                self.close_connection = True

            def show_mobile_page(self) -> None:
                html = MOBILE_HTML.replace(
                    "__TOKEN__",
                    json.dumps(transfer_server.token)
                )
                content = html.encode("utf-8")

                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(content)
                self.close_connection = True

            def show_shared_files(self) -> None:
                with transfer_server.lock:
                    files = list(transfer_server.shared_files.items())

                result = []
                for file_id, file_path in files:
                    if not file_path.is_file():
                        continue
                    try:
                        result.append({
                            "id": file_id,
                            "name": file_path.name,
                            "size": file_path.stat().st_size,
                        })
                    except OSError:
                        continue

                self.send_json(200, result)

            def download_file(self, file_id: str) -> None:
                with transfer_server.lock:
                    file_path = transfer_server.shared_files.get(file_id)

                if file_path is None or not file_path.is_file():
                    self.send_error(404, "File Not Found")
                    self.close_connection = True
                    return

                try:
                    file_size = file_path.stat().st_size
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(file_size))
                    self.send_header(
                        "Content-Disposition",
                        "attachment; filename*=UTF-8''" + quote(file_path.name)
                    )
                    self.send_header("Connection", "close")
                    self.end_headers()

                    with open(file_path, "rb") as file:
                        while True:
                            if transfer_server.stop_event.is_set():
                                break
                            data = file.read(BUFFER_SIZE)
                            if not data:
                                break
                            self.wfile.write(data)
                except (OSError, ConnectionError):
                    pass
                finally:
                    self.close_connection = True

            def download_to_mobile(self, file_id: str, download_id: str, req_epoch: int = 0) -> None:
                if transfer_server.stop_event.is_set():
                    self.send_error(503, "Service Unavailable")
                    self.close_connection = True
                    return

                if not download_id:
                    self.send_error(400, "Invalid Download Task")
                    self.close_connection = True
                    return

                with transfer_server.download_lock:
                    transfer_server._prune_finished_downloads_locked(time.monotonic())
                    task = transfer_server.active_downloads.get(download_id)

                if task is None or task["file_id"] != file_id:
                    self.send_error(404, "Task Not Found")
                    self.close_connection = True
                    return

                file_path: Path = task["file_path"]
                if not file_path.is_file():
                    with transfer_server.download_lock:
                        task["success"] = False
                        task["status"] = "failed"
                        task["message"] = "文件不存在"
                        transfer_server._mark_task_finished_locked(task, time.monotonic())
                    task["event"].set()
                    self.send_error(404, "File Not Found")
                    self.close_connection = True
                    return

                try:
                    file_size = file_path.stat().st_size
                except OSError as e:
                    with transfer_server.download_lock:
                        task["success"] = False
                        task["status"] = "failed"
                        task["message"] = str(e)
                        transfer_server._mark_task_finished_locked(task, time.monotonic())
                    task["event"].set()
                    self.send_error(404, "File Unreadable")
                    self.close_connection = True
                    return

                parsed_range = _parse_byte_range(self.headers.get("Range"), file_size)
                if self.headers.get("Range") and parsed_range is None:
                    self.send_error(416, "Range Not Satisfiable")
                    self.close_connection = True
                    return

                with transfer_server.download_lock:
                    if task["event"].is_set() and task["success"]:
                        self.send_error(410, "Already Completed")
                        self.close_connection = True
                        return
                    prev_cancel = task.get("active_cancel_event")
                    if prev_cancel is not None:
                        prev_cancel.set()
                    try:
                        self.connection.settimeout(2.0)
                    except OSError:
                        pass

                lock_acquired = False
                for _attempt in range(3):
                    if transfer_server.stop_event.is_set():
                        break
                    if task["stream_lock"].acquire(timeout=1.5):
                        lock_acquired = True
                        break

                if not lock_acquired:
                    self.send_error(409, "Download Stream Busy")
                    self.close_connection = True
                    return

                my_cancel_event = threading.Event()
                start_offset, end_offset = parsed_range if parsed_range else (0, max(0, file_size - 1))
                bytes_to_send = (end_offset - start_offset + 1) if file_size > 0 else 0
                is_partial = parsed_range is not None

                with transfer_server.download_lock:
                    if task["event"].is_set() and task["success"]:
                        task["stream_lock"].release()
                        self.send_error(410, "Already Completed")
                        self.close_connection = True
                        return
                    my_epoch = req_epoch if req_epoch > 0 else (task.get("stream_epoch", 0) + 1)
                    task["stream_epoch"] = max(my_epoch, task.get("stream_epoch", 0))
                    task["active_cancel_event"] = my_cancel_event
                    task["active_stream"] = True
                    task["last_active_at"] = time.monotonic()
                    task["status"] = "sending"
                    task["message"] = "正在发送"
                    task["total"] = file_size
                    if is_partial:
                        task["current"] = max(task.get("current", 0), start_offset)
                    else:
                        task["current"] = max(task.get("current", 0), 0)

                received = start_offset
                success = False
                message = "下载失败"
                last_notify_time = 0.0

                transfer_server.send_mobile_message({
                    "type": "download_started",
                    "id": file_id,
                    "download_id": download_id,
                    "stream_epoch": my_epoch,
                })

                task["started_event"].set()

                try:
                    if is_partial:
                        self.send_response(206)
                        self.send_header(
                            "Content-Range",
                            f"bytes {start_offset}-{end_offset}/{file_size}"
                        )
                    else:
                        self.send_response(200)

                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(bytes_to_send))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()

                    remaining = bytes_to_send
                    with open(file_path, "rb") as file:
                        if start_offset > 0:
                            file.seek(start_offset)

                        while remaining > 0:
                            if transfer_server.stop_event.is_set():
                                raise ConnectionError("服务已停止")
                            if my_cancel_event.is_set():
                                raise ConnectionError("已被新续传连接接管")

                            data = file.read(min(BUFFER_SIZE, remaining))
                            if not data:
                                break

                            self.wfile.write(data)
                            remaining -= len(data)
                            received += len(data)

                            now = time.monotonic()
                            is_done = remaining <= 0
                            if is_done or (now - last_notify_time) >= PROGRESS_NOTIFY_INTERVAL:
                                self.wfile.flush()
                                last_notify_time = now

                                if transfer_server.stop_event.is_set():
                                    raise ConnectionError("服务已停止")
                                if my_cancel_event.is_set():
                                    raise ConnectionError("已被新续传连接接管")

                                with transfer_server.download_lock:
                                    reported = max(task.get("current", 0), received)
                                    task["current"] = reported
                                    task["total"] = file_size
                                    task["status"] = "sending"
                                    task["last_active_at"] = now

                                transfer_server.signals.send_progress.emit(
                                    file_id,
                                    reported,
                                    file_size
                                )

                                transfer_server.send_mobile_message({
                                    "type": "file_progress",
                                    "id": file_id,
                                    "download_id": download_id,
                                    "stream_epoch": my_epoch,
                                    "current": reported,
                                    "total": file_size
                                })

                    self.wfile.flush()
                    success = received == file_size and remaining == 0
                    message = "发送完成" if success else "文件传输不完整"

                except (OSError, ConnectionError) as e:
                    if getattr(e, "winerror", None) == 10054:
                        message = "连接被重置，恢复后可自动续传"
                    else:
                        message = str(e) or "连接中断"

                finally:
                    now_done = time.monotonic()
                    superseded = my_cancel_event.is_set()
                    with transfer_server.download_lock:
                        if task.get("active_cancel_event") is my_cancel_event:
                            task["active_cancel_event"] = None
                        task["active_stream"] = False
                        task["last_active_at"] = now_done
                        final_current = max(task.get("current", 0), received)
                        task["current"] = file_size if success else final_current
                        task["total"] = file_size
                        if success:
                            task["success"] = True
                            task["message"] = message
                            task["status"] = "success"
                            transfer_server._mark_task_finished_locked(task, now_done)
                            task["event"].set()
                        elif not task["event"].is_set() and not superseded:
                            task["success"] = False
                            task["message"] = message
                            task["status"] = "interrupted"

                    task["stream_lock"].release()
                    self.close_connection = True

                    if not success and not superseded and not transfer_server.stop_event.is_set():
                        transfer_server.send_mobile_message({
                            "type": "file_error",
                            "id": file_id,
                            "download_id": download_id,
                            "stream_epoch": my_epoch,
                            "current": max(task.get("current", 0), received),
                            "total": file_size,
                            "message": message
                        })

            def handle_websocket(self) -> None:
                if transfer_server.stop_event.is_set():
                    self.close_connection = True
                    return

                if self.headers.get("Upgrade", "").lower() != "websocket":
                    self.send_error(400, "Invalid WebSocket Upgrade")
                    self.close_connection = True
                    return

                websocket_key: str = self.headers.get("Sec-WebSocket-Key") or ""

                if not websocket_key:
                    self.send_error(400, "Invalid WebSocket Key")
                    self.close_connection = True
                    return

                accept_source = websocket_key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
                accept_value = base64.b64encode(
                    hashlib.sha1(accept_source.encode("ascii"), usedforsecurity=True).digest()  # nosec B324
                ).decode("ascii")

                response = (
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {accept_value}\r\n"
                    "\r\n"
                )

                try:
                    self.connection.sendall(response.encode("ascii"))
                    self.connection.settimeout(25.0)
                except OSError:
                    self.close_connection = True
                    return

                client = WebSocketClient(self.connection)
                transfer_server.register_mobile_client(client)

                try:
                    self.receive_websocket_frames(client)
                except (OSError, ConnectionError, ValueError):
                    pass
                finally:
                    transfer_server.unregister_mobile_client(client)
                    self.close_connection = True

            def receive_websocket_frames(self, client: WebSocketClient) -> None:
                connection = self.connection

                while not client.closed and not transfer_server.stop_event.is_set():
                    try:
                        first = self.recv_exact(connection, 2)
                    except socket.timeout:
                        if transfer_server.stop_event.is_set():
                            break
                        client.send_ping(b"hb")
                        continue

                    if not first:
                        break

                    opcode = first[0] & 0x0F
                    masked = (first[1] & 0x80) != 0
                    length = first[1] & 0x7F

                    if length == 126:
                        length = struct.unpack("!H", self.recv_exact(connection, 2))[0]
                    elif length == 127:
                        length = struct.unpack("!Q", self.recv_exact(connection, 8))[0]

                    mask = self.recv_exact(connection, 4) if masked else b""
                    payload = self.recv_exact(connection, length)

                    if masked:
                        payload = bytes(
                            value ^ mask[index % 4]
                            for index, value in enumerate(payload)
                        )

                    if opcode == 0x8:
                        break
                    if opcode == 0x9:
                        client.send_pong(payload)
                    elif opcode == 0xA:
                        continue
                    elif opcode == 0x1:
                        self.handle_mobile_message(client, payload)

            @staticmethod
            def handle_mobile_message(client: WebSocketClient, payload: bytes) -> None:
                with transfer_server.mobile_client_lock:
                    if transfer_server.mobile_client is not client:
                        return

                try:
                    message = json.loads(payload.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    return

                if not isinstance(message, dict):
                    return

                msg_type = message.get("type")
                if msg_type == "ping":
                    try:
                        client.send_text({"type": "pong"})
                    except (OSError, ConnectionError):
                        pass
                    return

                if msg_type == "file_saved":
                    download_id = str(message.get("download_id") or "")
                    if not download_id:
                        return
                    with transfer_server.download_lock:
                        task = transfer_server.active_downloads.get(download_id)
                        if task is not None:
                            task["saved_on_mobile"] = True
                            task["saved_event"].set()
                    return

            @staticmethod
            def recv_exact(connection: socket.socket, length: int) -> bytes:
                data = bytearray()
                while len(data) < length:
                    chunk = connection.recv(length - len(data))
                    if not chunk:
                        raise ConnectionError("WebSocket 连接关闭")
                    data.extend(chunk)
                return bytes(data)

            def do_POST(self) -> None:
                if transfer_server.stop_event.is_set():
                    self.send_error(503, "Service Unavailable")
                    self.close_connection = True
                    return

                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)

                if parsed.path != "/upload":
                    self.send_error(404)
                    self.close_connection = True
                    return

                if not self.check_token(query):
                    self.send_error(403, "Invalid Token")
                    self.close_connection = True
                    return

                filename = safe_filename(query.get("filename", ["received_file"])[0])

                temp_path: Path | None = None
                last_notify_time = 0.0

                try:
                    file_size = int(self.headers.get("Content-Length", "-1"))

                    if file_size < 0:
                        raise ValueError("文件大小无效")

                    if file_size > MAX_FILE_SIZE:
                        raise ValueError("文件超过 10GB，暂不接收")

                    save_dir = transfer_server.get_save_directory()
                    save_dir.mkdir(parents=True, exist_ok=True)

                    target = unique_path(save_dir, filename)

                    temp_file_path: Path = target.with_name(
                        f"{target.name}.{uuid.uuid4().hex}.part"
                    )

                    temp_path = temp_file_path

                    received = 0

                    transfer_server.signals.upload_progress.emit(
                        filename,
                        0,
                        file_size
                    )

                    with temp_file_path.open("wb") as file:
                        while received < file_size:

                            if transfer_server.stop_event.is_set():
                                raise ConnectionError("服务已停止")

                            data: bytes = self.rfile.read(
                                min(BUFFER_SIZE, file_size - received)
                            )

                            if not data:
                                raise ConnectionError("上传中断")

                            file.write(data)
                            received += len(data)

                            now = time.monotonic()

                            if (
                                    received >= file_size
                                    or (now - last_notify_time)
                                    >= PROGRESS_NOTIFY_INTERVAL
                            ):
                                last_notify_time = now

                                transfer_server.signals.upload_progress.emit(
                                    filename,
                                    received,
                                    file_size
                                )

                        file.flush()

                    if transfer_server.stop_event.is_set():
                        raise ConnectionError("服务已停止")

                    os.replace(temp_file_path, target)
                    temp_path = None

                    transfer_server.signals.upload_finished.emit(
                        filename,
                        True,
                        f"已保存到：{target}"
                    )

                    self.send_json(
                        200,
                        {
                            "success": True,
                            "message": "上传成功"
                        }
                    )

                except (OSError, ValueError, ConnectionError) as e:

                    if temp_path is not None and temp_path.exists():
                        try:
                            temp_path.unlink()
                        except OSError:
                            pass

                    transfer_server.signals.upload_finished.emit(
                        filename,
                        False,
                        str(e)
                    )

                    try:
                        self.send_json(
                            400,
                            {
                                "success": False,
                                "message": str(e)
                            }
                        )
                    except OSError:
                        pass

        return RequestHandler

    def register_mobile_client(self, client: WebSocketClient) -> None:
        if self.stop_event.is_set():
            client.close()
            return

        with self.mobile_client_lock:
            old_client = self.mobile_client
            self.mobile_client = client

        if old_client is not None and old_client is not client:
            assert isinstance(old_client, WebSocketClient)
            old_client.close()

        self.signals.client_status_changed.emit(True)
        self.send_download_snapshot(client)

    def unregister_mobile_client(self, client: WebSocketClient) -> None:
        notify_disconnected = False
        with self.mobile_client_lock:
            if self.mobile_client is client:
                self.mobile_client = None
                notify_disconnected = True

        client.close()

        if notify_disconnected and not self.stop_event.is_set():
            self.signals.client_status_changed.emit(False)

    def has_mobile_client(self) -> bool:
        with self.mobile_client_lock:
            return (
                    self.mobile_client is not None
                    and not self.mobile_client.closed
            )

    def set_shared_files(self, files: dict[str, Path]) -> None:
        with self.lock:
            self.shared_files = dict(files)

    def start_transfer(self) -> tuple[bool, str]:
        with self.transfer_lock:
            if self.stop_event.is_set():
                return False, "服务已停止，请先启动服务"
            if not self.has_mobile_client():
                return False, "手机尚未连接，请先使用手机扫码打开页面"
            if self.transfer_running:
                return False, "文件正在传输中，请勿重复操作"
            with self.lock:
                files = list(self.shared_files.items())
            if not files:
                return False, "请先添加要发送的文件"
            with self.download_lock:
                self._prune_finished_downloads_locked(time.monotonic(), force_finished=True)
            self.transfer_running = True

        try:
            thread = threading.Thread(
                target=self.send_files_to_mobile,
                args=(files,),
                daemon=True
            )
            thread.start()
        except (OSError, RuntimeError) as e:
            with self.transfer_lock:
                self.transfer_running = False
            return False, f"启动发送线程失败：{e}"

        return True, "已开始向手机发送文件"

    def send_files_to_mobile(self, files: list[tuple[str, Path]]) -> None:
        success_count = 0
        failed_count = 0

        try:
            self.send_mobile_message({
                "type": "transfer_start",
                "total_files": len(files),
            })

            for file_id, file_path in files:
                if self.stop_event.is_set():
                    break

                download_id = uuid.uuid4().hex

                try:
                    if not file_path.is_file():
                        raise FileNotFoundError("文件不存在")

                    file_size = file_path.stat().st_size
                    download_url = (
                        f"/receive/{file_id}"
                        f"?token={self.token}"
                        f"&download_id={download_id}"
                    )

                    current_task: DownloadTask = {
                        "file_id": file_id,
                        "file_path": file_path,
                        "name": file_path.name,
                        "total": file_size,
                        "current": 0,
                        "status": "waiting",
                        "download_url": download_url,
                        "started_event": threading.Event(),
                        "event": threading.Event(),
                        "saved_event": threading.Event(),
                        "saved_on_mobile": False,
                        "finished_at": None,
                        "stream_lock": threading.Lock(),
                        "stream_epoch": 0,
                        "active_cancel_event": None,
                        "active_stream": False,
                        "last_active_at": time.monotonic(),
                        "success": False,
                        "message": "等待手机建立下载连接"
                    }

                    with self.download_lock:
                        self._prune_finished_downloads_locked(time.monotonic())
                        self.active_downloads[download_id] = current_task

                    self.signals.send_progress.emit(file_id, 0, file_size)

                    sent = self.send_mobile_message({
                        "type": "file_start",
                        "id": file_id,
                        "download_id": download_id,
                        "name": file_path.name,
                        "size": file_size,
                        "download_url": download_url
                    })

                    if not sent and self.stop_event.is_set():
                        raise RuntimeError("服务已停止")

                    started = current_task["started_event"].wait(timeout=DOWNLOAD_START_TIMEOUT)
                    if self.stop_event.is_set():
                        raise RuntimeError("服务已停止")

                    if not started:
                        if current_task["event"].is_set():
                            with self.download_lock:
                                task_msg = current_task["message"]
                            raise RuntimeError(task_msg)
                        raise TimeoutError(
                            "手机未建立下载连接，请检查手机浏览器下载权限或拦截设置"
                        )

                    deadline = time.monotonic() + DOWNLOAD_TIMEOUT
                    completed = False
                    while time.monotonic() < deadline:
                        if self.stop_event.is_set():
                            raise RuntimeError("服务已停止")
                        if current_task["event"].wait(timeout=1.0):
                            completed = True
                            break
                        with self.download_lock:
                            if (
                                    current_task.get("status") == "interrupted"
                                    and not current_task.get("active_stream", False)
                                    and (time.monotonic() - current_task.get("last_active_at",
                                                                             0.0)) > INTERRUPTED_GRACE_SECONDS
                            ):
                                current_task["status"] = "failed"
                                current_task["success"] = False
                                self._mark_task_finished_locked(current_task, time.monotonic())
                                current_task["event"].set()
                                completed = True
                                break

                    if not completed:
                        raise TimeoutError("文件传输超时")

                    with self.download_lock:
                        task_success = current_task["success"]
                        task_msg = current_task["message"]
                    if not task_success:
                        raise RuntimeError(task_msg)

                    self.send_mobile_message({
                        "type": "file_end",
                        "id": file_id,
                        "download_id": download_id,
                        "current": file_size,
                        "total": file_size
                    })

                    if self.has_mobile_client() and not current_task["saved_event"].is_set():
                        current_task["saved_event"].wait(timeout=SAVE_ACK_WAIT_SECONDS)

                    self.signals.send_finished.emit(file_id, True, "发送完成")
                    success_count += 1

                    if self.stop_event.wait(timeout=0.25):
                        break

                except (OSError, RuntimeError, TimeoutError, ValueError) as e:
                    err_msg = "服务已停止" if self.stop_event.is_set() else str(e)
                    self.signals.send_finished.emit(file_id, False, err_msg)
                    failed_count += 1

                    if not self.stop_event.is_set():
                        self.send_mobile_message({
                            "type": "file_error",
                            "id": file_id,
                            "download_id": download_id,
                            "message": err_msg
                        })

                finally:
                    with self.download_lock:
                        cur_task = self.active_downloads.get(download_id)
                        if cur_task is not None:
                            self._mark_task_finished_locked(cur_task, time.monotonic())
                        self._prune_finished_downloads_locked(time.monotonic())

            if not self.stop_event.is_set():
                self.send_mobile_message({
                    "type": "transfer_end",
                    "success": success_count,
                    "failed": failed_count,
                })
                message = f"传输结束：成功 {success_count} 个，失败 {failed_count} 个"
                self.signals.transfer_finished.emit(failed_count == 0, message)
            else:
                self.signals.transfer_finished.emit(False, "服务已停止，传输已中断")

        except (OSError, RuntimeError, ValueError) as e:
            self.signals.transfer_finished.emit(False, f"传输失败：{e}")

        finally:
            with self.transfer_lock:
                self.transfer_running = False

    def stop(self) -> None:
        self.stop_event.set()

        with self.transfer_lock:
            self.transfer_running = False

        with self.mobile_client_lock:
            client = self.mobile_client
            self.mobile_client = None

        if client and not client.closed:
            try:
                client.send_text({
                    "type": "server_stopped",
                    "message": "电脑端已停止传输服务"
                })
            except (OSError, ConnectionError, RuntimeError):
                pass
            client.close()

        now = time.monotonic()
        with self.download_lock:
            tasks = list(self.active_downloads.values())
            for task in tasks:
                cancel_ev = task.get("active_cancel_event")
                if cancel_ev is not None:
                    cancel_ev.set()
                if task.get("status") != "success":
                    task["success"] = False
                    task["message"] = "电脑端已停止服务"
                    task["status"] = "failed"
                self._mark_task_finished_locked(task, now)
            self.active_downloads.clear()

        for task in tasks:
            task["event"].set()
            task["started_event"].set()
            task["saved_event"].set()

        server = self.http_server
        self.http_server = None
        if server:
            try:
                server.shutdown()
                server.server_close()
            except OSError:
                pass

        thread = self.server_thread
        self.server_thread = None
        if thread and thread.is_alive():
            thread.join(timeout=2)
