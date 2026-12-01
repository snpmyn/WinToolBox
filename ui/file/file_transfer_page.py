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

from PySide6.QtCore import Qt, QObject, Signal, QUrl, QRectF, QTimer
from PySide6.QtGui import QPixmap, QDesktopServices, QPainter, QColor, QPainterPath
from PySide6.QtWidgets import (
    QWidget,
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QScrollArea,
    QLabel,
    QPushButton,
    QFrame,
    QFileDialog,
    QProgressBar,
    QLineEdit,
    QSizePolicy,
    QApplication,
)

TRANSFER_PORT = 8765
BUFFER_SIZE = 1024 * 512
MAX_FILE_SIZE = 10 * 1024 * 1024 * 1024

GRID_COLUMNS = 3
VISIBLE_GRID_ROWS = 3
GRID_COL_SPACING = 12
GRID_ROW_SPACING = 12
GRID_ROW_HEIGHT = 76

DOWNLOAD_START_TIMEOUT = 30
DOWNLOAD_TIMEOUT = 3600
INTERRUPTED_GRACE_SECONDS = 300.0
PROGRESS_NOTIFY_INTERVAL = 0.12

NO_MOBILE_HINT_DELAY_MS = 6000
NETWORK_POLL_INTERVAL_MS = 5000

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
    stream_lock: threading.Lock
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


def _has_reachable_lan_ip(ip: str) -> bool:
    if not ip or ip.startswith("127.") or ip.startswith("169.254.") or ip == "0.0.0.0":
        return False
    return True


def _detect_wifi_connected() -> bool | None:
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

    invalid_chars = '<gt>:""|?*'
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
        with self.download_lock:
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
                    self.download_to_mobile(file_id, download_id)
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

            def download_to_mobile(self, file_id: str, download_id: str) -> None:
                if transfer_server.stop_event.is_set():
                    self.send_error(503, "Service Unavailable")
                    self.close_connection = True
                    return

                if not download_id:
                    self.send_error(400, "Invalid Download Task")
                    self.close_connection = True
                    return

                with transfer_server.download_lock:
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
                    task["event"].set()
                    self.send_error(404, "File Unreadable")
                    self.close_connection = True
                    return

                parsed_range = _parse_byte_range(self.headers.get("Range"), file_size)
                if self.headers.get("Range") and parsed_range is None:
                    self.send_error(416, "Range Not Satisfiable")
                    self.close_connection = True
                    return

                if not task["stream_lock"].acquire(timeout=4.0):
                    self.send_error(409, "Download Stream Busy")
                    self.close_connection = True
                    return

                start_offset, end_offset = parsed_range if parsed_range else (0, max(0, file_size - 1))
                bytes_to_send = (end_offset - start_offset + 1) if file_size > 0 else 0
                is_partial = parsed_range is not None

                with transfer_server.download_lock:
                    if task["event"].is_set() and task["success"]:
                        task["stream_lock"].release()
                        self.send_error(410, "Already Completed")
                        self.close_connection = True
                        return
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
                    "download_id": download_id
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
                                    "current": reported,
                                    "total": file_size
                                })

                    self.wfile.flush()
                    success = received == file_size and remaining == 0
                    message = "发送完成" if success else "文件传输不完整"

                except (OSError, ConnectionError) as e:
                    if getattr(e, "winerror", None) == 10054:
                        message = "切屏导致连接重置，切回后自动续传"
                    else:
                        message = str(e) or "连接中断"

                finally:
                    with transfer_server.download_lock:
                        task["active_stream"] = False
                        task["last_active_at"] = time.monotonic()
                        final_current = max(task.get("current", 0), received)
                        task["current"] = file_size if success else final_current
                        task["total"] = file_size
                        if success:
                            task["success"] = True
                            task["message"] = message
                            task["status"] = "success"
                            task["event"].set()
                        elif not task["event"].is_set():
                            task["success"] = False
                            task["message"] = message
                            task["status"] = "interrupted"

                    task["stream_lock"].release()
                    self.close_connection = True

                    if not success and not transfer_server.stop_event.is_set():
                        transfer_server.send_mobile_message({
                            "type": "file_error",
                            "id": file_id,
                            "download_id": download_id,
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

                    task: DownloadTask = {
                        "file_id": file_id,
                        "file_path": file_path,
                        "name": file_path.name,
                        "total": file_size,
                        "current": 0,
                        "status": "waiting",
                        "download_url": download_url,
                        "started_event": threading.Event(),
                        "event": threading.Event(),
                        "stream_lock": threading.Lock(),
                        "active_stream": False,
                        "last_active_at": time.monotonic(),
                        "success": False,
                        "message": "等待手机建立下载连接"
                    }

                    with self.download_lock:
                        self.active_downloads[download_id] = task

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

                    started = task["started_event"].wait(timeout=DOWNLOAD_START_TIMEOUT)
                    if self.stop_event.is_set():
                        raise RuntimeError("服务已停止")

                    if not started:
                        if task["event"].is_set():
                            with self.download_lock:
                                task_msg = task["message"]
                            raise RuntimeError(task_msg)
                        raise TimeoutError(
                            "手机未建立下载连接，请检查手机浏览器下载权限或拦截设置"
                        )

                    deadline = time.monotonic() + DOWNLOAD_TIMEOUT
                    completed = False
                    while time.monotonic() < deadline:
                        if self.stop_event.is_set():
                            raise RuntimeError("服务已停止")
                        if task["event"].wait(timeout=1.0):
                            completed = True
                            break
                        with self.download_lock:
                            if (
                                    task.get("status") == "interrupted"
                                    and not task.get("active_stream", False)
                                    and (time.monotonic() - task.get("last_active_at", 0.0)) > INTERRUPTED_GRACE_SECONDS
                            ):
                                task["status"] = "failed"
                                task["success"] = False
                                task["event"].set()
                                completed = True
                                break

                    if not completed:
                        raise TimeoutError("文件传输超时")

                    with self.download_lock:
                        task_success = task["success"]
                        task_msg = task["message"]
                    if not task_success:
                        raise RuntimeError(task_msg)

                    self.send_mobile_message({
                        "type": "file_end",
                        "id": file_id,
                        "download_id": download_id,
                        "current": file_size,
                        "total": file_size
                    })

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
                        self.active_downloads.pop(download_id, None)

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

        with self.download_lock:
            tasks = list(self.active_downloads.values())

        with self.download_lock:
            for task in tasks:
                task["success"] = False
                task["message"] = "电脑端已停止服务"
                task["status"] = "failed"
        for task in tasks:
            task["event"].set()
            task["started_event"].set()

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


MOBILE_HTML = r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1.0, maximum-scale=1.0">

    <title>局域网文件传输</title>

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            padding: 20px 16px 40px;
            background: linear-gradient(180deg, #f3f6fc 0%, #f8fafc 100%);
            color: #1e293b;
            font-family: -apple-system, BlinkMacSystemFont,
                         "Segoe UI", "Microsoft YaHei", sans-serif;
        }

        .container {
            max-width: 600px;
            margin: 0 auto;
        }

        .header {
            margin-bottom: 14px;
        }

        .header h2 {
            margin: 0 0 5px;
            font-size: 22px;
            font-weight: 700;
            letter-spacing: -0.2px;
            color: #0f172a;
        }

        .header p {
            margin: 0;
            color: #64748b;
            font-size: 13px;
        }

        .card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 14px;
            padding: 18px;
            margin-bottom: 14px;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
        }

        .card-title {
            font-size: 15px;
            font-weight: 700;
            color: #0f172a;
            margin-bottom: 14px;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .upload-button {
            display: block;
            width: 100%;
            padding: 14px 16px;
            text-align: center;
            background: #2563eb;
            color: #ffffff;
            border-radius: 10px;
            font-size: 15px;
            font-weight: 600;
            cursor: pointer;
            -webkit-tap-highlight-color: transparent;
            user-select: none;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.2);
            transition: transform 0.1s ease, background-color 0.15s ease;
        }

        .upload-button:active {
            background: #1d4ed8;
            transform: scale(0.99);
        }

        .upload-button.disabled {
            background: #cbd5e1;
            color: #64748b;
            box-shadow: none;
            pointer-events: none;
            cursor: not-allowed;
        }

        input[type=file] {
            display: none;
        }

        .progress {
            width: 100%;
            height: 8px;
            margin-top: 14px;
            background: #e2e8f0;
            border-radius: 999px;
            overflow: hidden;
            display: none;
        }

        .progress-inner {
            height: 100%;
            width: 0;
            background: #2563eb;
            border-radius: 999px;
            transition: width .12s linear;
        }

        .progress.stopped .progress-inner {
            background: #94a3b8;
        }

        .upload-result {
            margin-top: 10px;
            padding: 10px 12px;
            border-radius: 10px;
            border: 1px solid #e2e8f0;
            background: #f8fafc;
            display: none;
        }

        .upload-result-top {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 13px;
            font-weight: 600;
            color: #334155;
        }

        .upload-result-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            flex-shrink: 0;
            background: #94a3b8;
        }

        .upload-result-detail {
            margin-top: 4px;
            padding-left: 16px;
            padding-right: 16px;
            font-size: 12px;
            line-height: 1.5;
            color: #64748b;
            white-space: nowrap;
            overflow: hidden;
            text-align: left;
            display: none;
        }

        .upload-result.success {
            background: #f0fdf4;
            border-color: #bbf7d0;
        }

        .upload-result.success .upload-result-top {
            color: #15803d;
        }

        .upload-result.success .upload-result-dot {
            background: #16a34a;
        }

        .upload-result.disconnected,
        .upload-result.error {
            background: #fef2f2;
            border-color: #fecaca;
        }

        .upload-result.disconnected .upload-result-top,
        .upload-result.error .upload-result-top {
            color: #b91c1c;
        }

        .upload-result.disconnected .upload-result-dot,
        .upload-result.error .upload-result-dot {
            background: #dc2626;
        }

        .file-item {
            display: flex;
            flex-direction: column;
            padding: 14px 0;
            border-bottom: 1px solid #f1f5f9;
        }

        .file-item:first-child {
            padding-top: 2px;
        }

        .file-item:last-child {
            border-bottom: none;
            padding-bottom: 2px;
        }

        .file-head {
            display: flex;
            align-items: stretch;
            gap: 12px;
            min-height: 40px;
        }

        .file-icon {
            width: 40px;
            height: 40px;
            flex-shrink: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            background: #eff6ff;
            border: 1px solid #dbeafe;
            border-radius: 10px;
            font-size: 19px;
        }

        .file-meta {
            flex: 1;
            min-width: 0;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            min-height: 40px;
        }

        .file-name {
            font-size: 14px;
            font-weight: 600;
            line-height: 1.25;
            color: #0f172a;
            overflow-wrap: anywhere;
            word-break: break-word;
        }

        .file-size {
            color: #94a3b8;
            font-size: 12px;
            line-height: 1.2;
        }

        .file-body {
            margin-top: 8px;
        }

        .empty {
            padding: 28px 12px;
            color: #94a3b8;
            text-align: center;
            font-size: 13px;
            line-height: 1.6;
        }

        .empty-icon {
            font-size: 22px;
            line-height: 1.2;
            margin-bottom: 6px;
            opacity: 0.85;
        }

        .tip {
            color: #64748b;
            font-size: 12px;
            line-height: 1.5;
            margin-top: 12px;
            padding: 0 2px;
        }

        .connection-status {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            margin: 0 0 16px;
            padding: 7px 12px;
            border-radius: 999px;
            background: #f1f5f9;
            border: 1px solid #e2e8f0;
            color: #475569;
            font-size: 12px;
            font-weight: 500;
            line-height: 1.4;
            max-width: 100%;
        }

        .connection-status.connected {
            background: #f0fdf4;
            border-color: #bbf7d0;
            color: #15803d;
        }

        .connection-status.warning {
            background: #fffbeb;
            border-color: #fde68a;
            color: #b45309;
        }

        .connection-status.stopped {
            background: #fef2f2;
            border-color: #fecaca;
            color: #b91c1c;
        }

        .connection-dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #94a3b8;
            flex-shrink: 0;
        }

        .connection-dot.connected {
            background: #16a34a;
        }

        .connection-dot.warning {
            background: #d97706;
        }

        .connection-dot.stopped {
            background: #dc2626;
        }

        .received-status {
            color: #475569;
            font-size: 12px;
            line-height: 1.5;
            overflow-wrap: anywhere;
            word-break: break-word;
        }

        .receive-progress {
            width: 100%;
            height: 7px;
            margin-top: 7px;
            background: #e2e8f0;
            border-radius: 999px;
            overflow: hidden;
        }

        .receive-progress-inner {
            height: 100%;
            width: 0;
            background: #2563eb;
            border-radius: 999px;
            transition: width .12s linear;
        }

        .received-size {
            margin-top: 5px;
            color: #94a3b8;
            font-size: 12px;
        }

        .wechat-warning {
            display: none;
            padding: 13px 15px;
            margin-bottom: 14px;
            border: 1px solid #fed7aa;
            border-radius: 12px;
            background: #fff7ed;
            color: #9a3412;
            font-size: 13px;
            line-height: 1.65;
        }

        .wechat-warning-desc {
            margin-top: 4px;
            text-align: justify;
            text-justify: inter-ideograph;
            text-align-last: auto;
        }

        .copy-link-btn {
            margin-top: 9px;
            padding: 6px 12px;
            border: 1px solid #fdba74;
            border-radius: 7px;
            background: #ffffff;
            color: #c2410c;
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
            -webkit-tap-highlight-color: transparent;
        }

        .copy-link-btn:active {
            background: #ffedd5;
        }

        .copy-link-hint {
            margin-left: 8px;
            font-size: 12px;
            color: #c2410c;
        }

        .manual-link {
            display: none;
            margin-top: 8px;
            padding: 5px 10px;
            font-size: 12px;
            font-weight: 500;
            color: #1d4ed8;
            background: #eff6ff;
            border: 1px solid #bfdbfe;
            border-radius: 6px;
            cursor: pointer;
            -webkit-tap-highlight-color: transparent;
        }

        .manual-link:active {
            background: #dbeafe;
        }
    </style>
</head>

<body>

<div class="container">

    <div class="header">
        <h2>局域网文件传输</h2>
        <p>手机与电脑之间，轻松传输文件</p>
    </div>

    <div class="connection-status" id="connectionBadge">
        <span class="connection-dot" id="connectionDot"></span>
        <span id="connectionStatus">正在连接电脑...</span>
    </div>

    <div class="wechat-warning" id="wechatWarning">
        <strong>当前正在使用微信内置浏览器</strong><br>
        <div class="wechat-warning-desc">请点击右上角「…」选择「在浏览器打开」，或复制链接到系统浏览器接收文件：</div>
        <button type="button" class="copy-link-btn" id="copyPageUrlBtn">复制当前访问链接</button>
        <span class="copy-link-hint" id="copyUrlHint"></span>
    </div>

    <div class="card">

        <div class="card-title">手机发送到电脑</div>

        <label class="upload-button" id="uploadButton" for="fileInput">
            ＋ 选择手机文件
        </label>

        <input id="fileInput" type="file" multiple>

        <div class="progress" id="progress">
            <div class="progress-inner" id="progressInner"></div>
        </div>

        <div class="upload-result" id="uploadResult">
            <div class="upload-result-top">
                <span class="upload-result-dot"></span>
                <span id="uploadResultTitle"></span>
            </div>
            <div class="upload-result-detail" id="uploadResultDetail"></div>
        </div>

        <div class="tip">支持多选文件，上传后存入电脑接收目录。</div>

    </div>

    <div class="card">

        <div class="card-title">电脑发送到手机</div>

        <div id="receivedList">
            <div class="empty"><div class="empty-icon">📥</div><div>等待电脑发送文件</div></div>
        </div>

        <div class="tip">电脑点击「开始传输」后自动下载保存到手机</div>

    </div>

</div>

<script>
const TOKEN = __TOKEN__;

const fileInput = document.getElementById("fileInput");
const uploadButton = document.getElementById("uploadButton");
const progress = document.getElementById("progress");
const progressInner = document.getElementById("progressInner");
const uploadResult = document.getElementById("uploadResult");
const uploadResultTitle = document.getElementById("uploadResultTitle");
const uploadResultDetail = document.getElementById("uploadResultDetail");
const receivedList = document.getElementById("receivedList");

const connectionBadge = document.getElementById("connectionBadge");
const connectionDot = document.getElementById("connectionDot");
const connectionStatus = document.getElementById("connectionStatus");
const wechatWarning = document.getElementById("wechatWarning");
const copyPageUrlBtn = document.getElementById("copyPageUrlBtn");
const copyUrlHint = document.getElementById("copyUrlHint");

const IS_WECHAT = /MicroMessenger/i.test(navigator.userAgent);

let websocket = null;
let reconnectTimer = null;
let heartbeatTimer = null;
let reconnectDelay = 800;
let socketGeneration = 0;
let serverStopped = false;
let isUploading = false;
let lastUploadSuccessRawName = "";
let resizeTimer = null;

const receiveTasks = new Map();
const IDB_NAME = "lan_transfer_chunks_v1";
const IDB_STORE = "chunks";
let idbPromise = null;

function openChunkDB() {
    if (typeof indexedDB === "undefined") {
        return Promise.resolve(null);
    }
    if (idbPromise) {
        return idbPromise;
    }
    idbPromise = new Promise((resolve) => {
        try {
            const req = indexedDB.open(IDB_NAME, 1);
            req.onupgradeneeded = function() {
                const db = req.result;
                if (!db.objectStoreNames.contains(IDB_STORE)) {
                    db.createObjectStore(IDB_STORE, { keyPath: "key" });
                }
            };
            req.onsuccess = function() {
                resolve(req.result);
            };
            req.onerror = function() {
                resolve(null);
            };
        } catch (_) {
            resolve(null);
        }
    });
    return idbPromise;
}

function makeChunkKey(downloadId) {
    return String(TOKEN || "") + "::" + String(downloadId || "");
}

async function idbLoadTaskChunks(downloadId) {
    const db = await openChunkDB();
    if (!db || !downloadId) {
        return { chunks: [], receivedBytes: 0, size: 0, saved: false };
    }
    return new Promise((resolve) => {
        try {
            const tx = db.transaction(IDB_STORE, "readonly");
            const store = tx.objectStore(IDB_STORE);
            const req = store.get(makeChunkKey(downloadId));
            req.onsuccess = function() {
                const val = req.result;
                if (!val || !Array.isArray(val.chunks)) {
                    resolve({ chunks: [], receivedBytes: 0, size: 0, saved: false });
                    return;
                }
                const chunks = val.chunks.map((buf) => new Uint8Array(buf));
                const totalBytes = chunks.reduce((acc, c) => acc + c.byteLength, 0);
                resolve({
                    chunks: chunks,
                    receivedBytes: totalBytes,
                    size: Number(val.size || 0),
                    saved: Boolean(val.saved)
                });
            };
            req.onerror = function() {
                resolve({ chunks: [], receivedBytes: 0, size: 0, saved: false });
            };
        } catch (_) {
            resolve({ chunks: [], receivedBytes: 0, size: 0, saved: false });
        }
    });
}

async function idbSaveTaskChunks(task) {
    const db = await openChunkDB();
    if (!db || !task || !task.downloadId) {
        return;
    }
    const buffers = (task.chunks || []).map((c) => {
        if (c instanceof ArrayBuffer) return c;
        return c.buffer.slice(c.byteOffset, c.byteOffset + c.byteLength);
    });
    return new Promise((resolve) => {
        try {
            const tx = db.transaction(IDB_STORE, "readwrite");
            const store = tx.objectStore(IDB_STORE);
            store.put({
                key: makeChunkKey(task.downloadId),
                downloadId: task.downloadId,
                name: task.name || "",
                size: Number(task.size || 0),
                saved: Boolean(task.saved),
                chunks: buffers,
                updatedAt: Date.now()
            });
            tx.oncomplete = function() { resolve(true); };
            tx.onerror = function() { resolve(false); };
        } catch (_) {
            resolve(false);
        }
    });
}

async function idbDeleteTaskChunks(downloadId) {
    const db = await openChunkDB();
    if (!db || !downloadId) {
        return;
    }
    return new Promise((resolve) => {
        try {
            const tx = db.transaction(IDB_STORE, "readwrite");
            const store = tx.objectStore(IDB_STORE);
            store.delete(makeChunkKey(downloadId));
            tx.oncomplete = function() { resolve(true); };
            tx.onerror = function() { resolve(false); };
        } catch (_) {
            resolve(false);
        }
    });
}

async function idbClearAllChunks() {
    const db = await openChunkDB();
    if (!db) {
        return;
    }
    return new Promise((resolve) => {
        try {
            const tx = db.transaction(IDB_STORE, "readwrite");
            tx.objectStore(IDB_STORE).clear();
            tx.oncomplete = function() { resolve(true); };
            tx.onerror = function() { resolve(false); };
        } catch (_) {
            resolve(false);
        }
    });
}


function getAdaptiveWeightLimit(availPx = 0) {
    const measured = availPx > 0 ? availPx : Math.max(140, (window.innerWidth || 390) - 92);
    return Math.max(20, Math.floor((measured - 6) / 6.2));
}

function getWeightedLength(str) {
    let len = 0;
    for (const ch of String(str || "")) {
        len += ch.charCodeAt(0) > 255 ? 2 : 1;
    }
    return len;
}

function truncateWeightedEnd(str, maxWeight) {
    let out = "";
    let used = 0;
    for (const ch of str) {
        const w = ch.charCodeAt(0) > 255 ? 2 : 1;
        if (used + w > maxWeight) break;
        out += ch;
        used += w;
    }
    return out;
}

function truncateWeightedStart(str, maxWeight) {
    let out = "";
    let used = 0;
    const chars = Array.from(str);
    for (let i = chars.length - 1; i >= 0; i--) {
        const ch = chars[i];
        const w = ch.charCodeAt(0) > 255 ? 2 : 1;
        if (used + w > maxWeight) break;
        out = ch + out;
        used += w;
    }
    return out;
}

function formatMiddleEllipsis(text, _baseMax = 28, availPx = 0, suffixWeight = 0) {
    const str = String(text || "");
    const maxWeight = Math.max(14, getAdaptiveWeightLimit(availPx) - suffixWeight);
    if (getWeightedLength(str) <= maxWeight) {
        return str;
    }

    const dotIdx = str.lastIndexOf(".");
    const hasExt = dotIdx > 0 && dotIdx < str.length - 1 && (str.length - dotIdx) <= 8;
    const ext = hasExt ? str.slice(dotIdx) : "";
    const base = hasExt ? str.slice(0, dotIdx) : str;

    const extWeight = getWeightedLength(ext);
    const ellipsisWeight = 2;
    const availWeight = Math.max(8, maxWeight - extWeight - ellipsisWeight);
    const headWeight = Math.ceil(availWeight * 0.56);
    const tailWeight = Math.max(3, availWeight - headWeight);

    const head = truncateWeightedEnd(base, headWeight);
    const tail = truncateWeightedStart(base, tailWeight);
    if (getWeightedLength(head) + getWeightedLength(tail) >= getWeightedLength(base)) {
        return str;
    }
    return head + "…" + tail + ext;
}

function getUploadDetailAvailPx() {
    const cardWidth = uploadResult.clientWidth || Math.min(600, window.innerWidth || 390) - 32;
    return Math.max(120, cardWidth - 56);
}

function refreshAdaptiveLabelsOnResize() {
    receiveTasks.forEach(function(task) {
        if (task && task.nameElement && task.name) {
            const avail = task.nameElement.clientWidth || 0;
            task.nameElement.textContent = formatMiddleEllipsis(task.name, 28, avail);
        }
    });

    if (uploadResult.style.display === "block" && uploadResultTitle.textContent === "上传成功" && lastUploadSuccessRawName) {
        renderUploadBanner(
            "上传成功",
            formatMiddleEllipsis(lastUploadSuccessRawName, 26, getUploadDetailAvailPx()),
            "success"
        );
    } else if (serverStopped && uploadResult.style.display === "block" && !isUploading && lastUploadSuccessRawName) {
        const suffix = " 上传成功";
        const suffixW = getWeightedLength(suffix);
        renderUploadBanner(
            "已断开",
            formatMiddleEllipsis(lastUploadSuccessRawName, 26, getUploadDetailAvailPx(), suffixW) + suffix,
            "disconnected"
        );
    }
}

window.addEventListener("resize", function() {
    if (resizeTimer) {
        clearTimeout(resizeTimer);
    }
    resizeTimer = setTimeout(refreshAdaptiveLabelsOnResize, 100);
});


function syncUploadButtonState() {
    if (serverStopped || isUploading) {
        uploadButton.classList.add("disabled");
        uploadButton.setAttribute("aria-disabled", "true");
        fileInput.disabled = true;
    } else {
        uploadButton.classList.remove("disabled");
        uploadButton.removeAttribute("aria-disabled");
        fileInput.disabled = false;
    }
}


function renderUploadBanner(title, detail = "", mode = "normal") {
    uploadResult.className = "upload-result" + (mode ? " " + mode : "");
    uploadResultTitle.textContent = title;
    if (detail) {
        uploadResultDetail.textContent = detail;
        uploadResultDetail.style.display = "block";
    } else {
        uploadResultDetail.textContent = "";
        uploadResultDetail.style.display = "none";
    }
    uploadResult.style.display = title ? "block" : "none";
}


function setUploadStatusText(text, isStopped = false, isSuccess = false, rawName = "") {
    if (!isStopped && isSuccess && text) {
        if (rawName) {
            lastUploadSuccessRawName = rawName;
        }
        renderUploadBanner("上传成功", text, "success");
        return;
    }
    if (isStopped) {
        renderUploadBanner("已断开", text || "", "disconnected");
        return;
    }
    if (text) {
        renderUploadBanner("正在处理", text, "normal");
    } else {
        renderUploadBanner("", "", "normal");
    }
}


function applyStoppedUploadUI() {
    if (progress.style.display !== "none" && progress.style.display !== "") {
        progress.classList.add("stopped");
    }
    if (isUploading) {
        renderUploadBanner("已断开", "当前文件上传已中断", "disconnected");
    } else if (lastUploadSuccessRawName) {
        const suffix = " 上传成功";
        const suffixW = getWeightedLength(suffix);
        renderUploadBanner(
            "已断开",
            formatMiddleEllipsis(lastUploadSuccessRawName, 26, getUploadDetailAvailPx(), suffixW) + suffix,
            "disconnected"
        );
    } else if (uploadResult.style.display === "block" && uploadResultDetail.textContent) {
        renderUploadBanner("已断开", uploadResultDetail.textContent, "disconnected");
    } else {
        renderUploadBanner("已断开", "", "disconnected");
    }
}


function fallbackCopyText(text) {
    const input = document.createElement("textarea");
    input.value = text;
    input.style.position = "fixed";
    input.style.opacity = "0";
    document.body.appendChild(input);
    input.select();
    try {
        document.execCommand("copy");
        copyUrlHint.textContent = "已复制";
    } catch (e) {
        copyUrlHint.textContent = "请长按地址栏复制";
    }
    document.body.removeChild(input);
}


if (IS_WECHAT) {
    wechatWarning.style.display = "block";
    setConnectionStatus("请在系统浏览器中打开此页面接收文件", "warning");
    if (copyPageUrlBtn) {
        copyPageUrlBtn.addEventListener("click", function() {
            const fullUrl = location.href;
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(fullUrl).then(function() {
                    copyUrlHint.textContent = "已复制";
                }).catch(function() {
                    fallbackCopyText(fullUrl);
                });
            } else {
                fallbackCopyText(fullUrl);
            }
        });
    }
}


function formatSize(size) {
    size = Number(size) || 0;
    const units = ["B", "KB", "MB", "GB", "TB"];

    for (const unit of units) {
        if (size < 1024) {
            return size.toFixed(1) + " " + unit;
        }
        size /= 1024;
    }

    return size.toFixed(1) + " TB";
}


function setConnectionStatus(text, state) {
    connectionStatus.textContent = text;
    connectionDot.classList.remove("connected", "warning", "stopped");
    connectionBadge.classList.remove("connected", "warning", "stopped");

    if (state === "connected") {
        connectionDot.classList.add("connected");
        connectionBadge.classList.add("connected");
    } else if (state === "warning") {
        connectionDot.classList.add("warning");
        connectionBadge.classList.add("warning");
    } else if (state === "stopped") {
        connectionDot.classList.add("stopped");
        connectionBadge.classList.add("stopped");
    }
    syncUploadButtonState();
}


function clearReconnectTimer() {
    if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
    }
}


function stopHeartbeat() {
    if (heartbeatTimer) {
        clearInterval(heartbeatTimer);
        heartbeatTimer = null;
    }
}


function startHeartbeat(ws, generation) {
    stopHeartbeat();
    heartbeatTimer = setInterval(function() {
        if (
            websocket !== ws ||
            generation !== socketGeneration ||
            ws.readyState !== WebSocket.OPEN
        ) {
            return;
        }
        try {
            ws.send(JSON.stringify({ type: "ping" }));
        } catch (e) {
            try {
                ws.close();
            } catch (_) {}
        }
    }, 15000);
}


function scheduleReconnect(immediate = false) {
    if (IS_WECHAT || serverStopped || document.hidden) {
        return;
    }

    if (reconnectTimer && !immediate) {
        return;
    }

    if (immediate && reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
    }

    const delay = immediate ? 120 : reconnectDelay;
    reconnectTimer = setTimeout(function() {
        reconnectTimer = null;
        connectReceiver();
    }, delay);

    if (!immediate) {
        reconnectDelay = Math.min(8000, Math.floor(reconnectDelay * 1.6));
    }
}


function connectReceiver() {
    if (IS_WECHAT || serverStopped) {
        return;
    }

    clearReconnectTimer();

    if (
        websocket &&
        (
            websocket.readyState === WebSocket.CONNECTING ||
            websocket.readyState === WebSocket.OPEN
        )
    ) {
        return;
    }

    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const url =
        protocol + "//" + location.host +
        "/ws?token=" + encodeURIComponent(TOKEN);

    const ws = new WebSocket(url);
    const generation = ++socketGeneration;
    websocket = ws;

    setConnectionStatus("正在连接电脑...", "connecting");

    ws.onopen = function() {
        if (websocket !== ws || generation !== socketGeneration) {
            return;
        }
        reconnectDelay = 800;
        startHeartbeat(ws, generation);
        setConnectionStatus("已连接电脑 · 等待接收文件", "connected");
    };

    ws.onmessage = function(event) {
        if (websocket !== ws || generation !== socketGeneration) {
            return;
        }
        if (typeof event.data !== "string") {
            return;
        }

        let message;
        try {
            message = JSON.parse(event.data);
        } catch (e) {
            return;
        }

        handleServerMessage(message);
    };

    ws.onerror = function() {
        if (websocket !== ws || generation !== socketGeneration || serverStopped) {
            return;
        }
        setConnectionStatus("连接波动 · 准备重连", "warning");
    };

    ws.onclose = function() {
        stopHeartbeat();
        if (websocket !== ws || generation !== socketGeneration) {
            return;
        }
        websocket = null;

        if (serverStopped) {
            return;
        }

        setConnectionStatus("连接已断开，正在重连...", "warning");
        scheduleReconnect(false);
    };
}


function saveBlobToDevice(task) {
    if (!task.chunks || task.chunks.length === 0 || task.saved) {
        return;
    }
    task.saved = true;
    idbSaveTaskChunks(task);
    const blob = new Blob(task.chunks, { type: "application/octet-stream" });
    const objectUrl = URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = task.name || "received_file";
    link.style.display = "none";

    document.body.appendChild(link);
    link.click();

    setTimeout(function() {
        link.remove();
        URL.revokeObjectURL(objectUrl);
        idbDeleteTaskChunks(task.downloadId);
    }, 3000);
}


async function streamDownloadTask(task) {
    if (!task.downloadUrl || serverStopped || IS_WECHAT) {
        return;
    }
    if (task.status === "success" || task.downloading) {
        return;
    }

    task.downloading = true;
    task.abortController = new AbortController();
    updateReceiveStatus(task, "sending", task.receivedBytes > 0 ? "正在续传..." : "正在下载");

    try {
        while (!serverStopped && task.status !== "success") {
            if (document.hidden) {
                task.pausedForBackground = true;
                updateReceiveStatus(task, "interrupted", "切到后台暂停，切回后自动续传");
                break;
            }

            const headers = {};
            const startByte = task.receivedBytes || 0;
            if (startByte > 0 && task.size > 0 && startByte < task.size) {
                headers["Range"] = "bytes=" + startByte + "-" + (task.size - 1);
            }

            const resp = await fetch(task.downloadUrl, {
                method: "GET",
                headers: headers,
                cache: "no-store",
                signal: task.abortController.signal
            });

            if (resp.status === 410) {
                if (task.receivedBytes >= task.size && task.size > 0) {
                    updateReceiveProgress(task, task.size, task.size);
                    updateReceiveStatus(task, "success", "下载完成");
                    saveBlobToDevice(task);
                } else {
                    updateReceiveStatus(task, "failed", "任务已完成，请重新从电脑发起");
                }
                break;
            }

            if (!resp.ok && resp.status !== 206) {
                throw new Error("HTTP " + resp.status);
            }

            if (resp.status === 200 && startByte > 0) {
                task.chunks = [];
                task.receivedBytes = 0;
            }

            const contentLength = Number(resp.headers.get("Content-Length") || 0);
            if (!task.size && contentLength > 0) {
                task.size = startByte + contentLength;
            }

            let lastPersistAt = performance.now();
            if (!resp.body || !resp.body.getReader) {
                const buf = await resp.arrayBuffer();
                const bytes = new Uint8Array(buf);
                if (bytes.byteLength > 0) {
                    task.chunks.push(bytes);
                    task.receivedBytes += bytes.byteLength;
                    updateReceiveProgress(task, task.receivedBytes, task.size || task.receivedBytes);
                    await idbSaveTaskChunks(task);
                }
            } else {
                const reader = resp.body.getReader();
                while (true) {
                    if (serverStopped) {
                        throw new Error("电脑端已停止服务");
                    }
                    if (document.hidden) {
                        task.pausedForBackground = true;
                        try { reader.cancel(); } catch (_) {}
                        await idbSaveTaskChunks(task);
                        updateReceiveStatus(task, "interrupted", "切到后台暂停，切回后自动续传");
                        break;
                    }
                    const { done, value } = await reader.read();
                    if (done) {
                        await idbSaveTaskChunks(task);
                        break;
                    }
                    if (value && value.byteLength > 0) {
                        const copy = new Uint8Array(value);
                        task.chunks.push(copy);
                        task.receivedBytes += copy.byteLength;
                        updateReceiveProgress(task, task.receivedBytes, task.size || task.receivedBytes);
                        const nowMs = performance.now();
                        if (nowMs - lastPersistAt >= 350) {
                            lastPersistAt = nowMs;
                            idbSaveTaskChunks(task);
                        }
                    }
                }
            }

            if (document.hidden) {
                break;
            }

            if (task.size > 0 && task.receivedBytes >= task.size) {
                updateReceiveProgress(task, task.size, task.size);
                updateReceiveStatus(task, "success", "下载完成");
                saveBlobToDevice(task);
                break;
            }

            if (task.size === 0 && task.receivedBytes > 0) {
                updateReceiveProgress(task, task.receivedBytes, task.receivedBytes);
                updateReceiveStatus(task, "success", "下载完成");
                saveBlobToDevice(task);
                break;
            }

            await new Promise(r => setTimeout(r, 250));
        }
    } catch (err) {
        if (task.chunks && task.chunks.length > 0 && task.status !== "success") {
            idbSaveTaskChunks(task);
        }
        if (serverStopped) {
            updateReceiveStatus(task, "failed", "电脑端已停止服务");
        } else if (document.hidden) {
            task.pausedForBackground = true;
            updateReceiveStatus(task, "interrupted", "切屏导致连接中断，切回后自动续传");
        } else {
            updateReceiveStatus(task, "interrupted", "连接已断开，可点击继续下载");
        }
    } finally {
        task.downloading = false;
        task.abortController = null;
    }
}


document.addEventListener("visibilitychange", function() {
    if (document.hidden) {
        receiveTasks.forEach(function(task) {
            if (task.downloading && task.abortController) {
                task.pausedForBackground = true;
                try { task.abortController.abort(); } catch (_) {}
            }
        });
        return;
    }

    if (!serverStopped && !IS_WECHAT) {
        if (
            !websocket ||
            (
                websocket.readyState !== WebSocket.OPEN &&
                websocket.readyState !== WebSocket.CONNECTING
            )
        ) {
            scheduleReconnect(true);
        }

        receiveTasks.forEach(function(task) {
            if (
                !task.downloading &&
                task.status !== "success" &&
                task.status !== "failed" &&
                task.downloadUrl
            ) {
                task.pausedForBackground = false;
                streamDownloadTask(task);
            }
        });
    }
});

window.addEventListener("online", function() {
    if (!serverStopped && !IS_WECHAT) {
        reconnectDelay = 800;
        scheduleReconnect(true);
    }
});

window.addEventListener("pagehide", function() {
    receiveTasks.forEach(function(task) {
        if (task.abortController) {
            try { task.abortController.abort(); } catch (_) {}
        }
        if (task.chunks && task.chunks.length > 0 && task.status !== "success") {
            idbSaveTaskChunks(task);
        }
    });
});


function createReceiveTask(message) {
    const downloadId = message.download_id;
    if (!downloadId) {
        return null;
    }

    if (receiveTasks.has(downloadId)) {
        return receiveTasks.get(downloadId);
    }

    if (
        receivedList.children.length === 1 &&
        receivedList.querySelector(".empty")
    ) {
        receivedList.innerHTML = "";
    }

    const item = document.createElement("div");
    item.className = "file-item";
    item.id = "receiving-" + downloadId;

    const head = document.createElement("div");
    head.className = "file-head";

    const icon = document.createElement("div");
    icon.className = "file-icon";
    icon.textContent = "📄";

    const meta = document.createElement("div");
    meta.className = "file-meta";

    const rawName = message.name || "未知文件";
    const name = document.createElement("div");
    name.className = "file-name";
    name.title = rawName;
    name.textContent = formatMiddleEllipsis(rawName, 28);

    const size = document.createElement("div");
    size.className = "file-size";
    size.textContent = formatSize(message.size || message.total || 0);

    meta.appendChild(name);
    meta.appendChild(size);

    head.appendChild(icon);
    head.appendChild(meta);

    const body = document.createElement("div");
    body.className = "file-body";

    const status = document.createElement("div");
    status.className = "received-status";
    status.textContent = "等待下载";

    const receiveProgress = document.createElement("div");
    receiveProgress.className = "receive-progress";

    const inner = document.createElement("div");
    inner.className = "receive-progress-inner";
    receiveProgress.appendChild(inner);

    const receivedSize = document.createElement("div");
    receivedSize.className = "received-size";
    const total = Number(message.size || message.total || 0);
    receivedSize.textContent = formatSize(0) + " / " + formatSize(total);

    const manualBtn = document.createElement("button");
    manualBtn.type = "button";
    manualBtn.className = "manual-link";
    manualBtn.textContent = "继续 / 重新下载该文件";

    body.appendChild(status);
    body.appendChild(receiveProgress);
    body.appendChild(receivedSize);
    body.appendChild(manualBtn);

    item.appendChild(head);
    item.appendChild(body);
    receivedList.appendChild(item);

    const task = {
        id: message.id,
        downloadId: downloadId,
        name: rawName,
        size: total,
        current: 0,
        receivedBytes: 0,
        chunks: [],
        saved: false,
        downloading: false,
        pausedForBackground: false,
        abortController: null,
        status: "waiting",
        downloadUrl: message.download_url || "",
        item: item,
        nameElement: name,
        statusElement: status,
        progressElement: inner,
        sizeElement: receivedSize,
        manualLinkElement: manualBtn
    };

    manualBtn.addEventListener("click", function() {
        if (!serverStopped && !IS_WECHAT && task.downloadUrl && !task.downloading) {
            task.pausedForBackground = false;
            streamDownloadTask(task);
        }
    });

    task.restoredPromise = idbLoadTaskChunks(downloadId).then(function(restored) {
        if (!restored || restored.receivedBytes <= 0) {
            return task;
        }
        if (task.receivedBytes === 0 && (!task.chunks || task.chunks.length === 0)) {
            task.chunks = restored.chunks;
            task.receivedBytes = restored.receivedBytes;
            task.current = Math.max(task.current || 0, restored.receivedBytes);
            const total = task.size || restored.size || restored.receivedBytes;
            if (total > 0) {
                task.size = total;
            }
            updateReceiveProgress(task, task.receivedBytes, task.size);
            if (restored.saved && task.size > 0 && task.receivedBytes >= task.size) {
                task.saved = true;
                updateReceiveStatus(task, "success", "下载完成");
            } else {
                updateReceiveStatus(task, "sending", "已恢复进度，正在续传...");
            }
        }
        return task;
    });

    receiveTasks.set(downloadId, task);
    return task;
}


function updateReceiveProgress(task, current, total) {
    current = Math.max(0, Number(current) || 0);
    total = Math.max(0, Number(total) || task.size || 0);
    if (total > 0) {
        current = Math.min(current, total);
    }

    task.current = Math.max(task.current || 0, current);
    task.size = total;

    const percent = total > 0 ? Math.min(100, task.current * 100 / total) : 0;
    task.progressElement.style.width = percent + "%";
    task.sizeElement.textContent = formatSize(task.current) + " / " + formatSize(total);
}


function updateReceiveStatus(task, status, message) {
    task.status = status;

    const labels = {
        waiting: "等待下载",
        sending: "正在下载",
        interrupted: "连接已断开",
        success: "下载完成",
        failed: "下载失败"
    };

    let text = labels[status] || status;
    if (message) {
        text += "：" + message;
    }

    task.statusElement.textContent = text;

    if (status === "success") {
        task.statusElement.style.color = "#15803d";
        task.progressElement.style.background = "#16a34a";
        task.manualLinkElement.style.display = "none";
    } else if (status === "failed") {
        task.statusElement.style.color = "#b91c1c";
        task.progressElement.style.background = "#dc2626";
        task.manualLinkElement.style.display =
            (!serverStopped && !IS_WECHAT && task.downloadUrl) ? "inline-block" : "none";
    } else if (status === "interrupted") {
        task.statusElement.style.color = "#b45309";
        task.progressElement.style.background = "#d97706";
        task.manualLinkElement.style.display =
            (!serverStopped && !IS_WECHAT && task.downloadUrl) ? "inline-block" : "none";
    } else {
        task.statusElement.style.color = "#475569";
        task.progressElement.style.background = "#2563eb";
        task.manualLinkElement.style.display = "none";
    }
}


async function startAutomaticDownload(message) {
    if (IS_WECHAT) {
        return;
    }

    const task = createReceiveTask(message);
    if (!task) {
        return;
    }

    if (task.restoredPromise) {
        await task.restoredPromise;
    }

    task.downloadUrl = message.download_url || task.downloadUrl;
    if (task.status === "success" || task.downloading) {
        return;
    }

    if (!task.receivedBytes) {
        updateReceiveStatus(task, "waiting");
    }
    streamDownloadTask(task);
}


async function handleTaskSnapshot(message) {
    const task = createReceiveTask(message);
    if (!task) {
        return;
    }

    if (task.restoredPromise) {
        await task.restoredPromise;
    }

    task.downloadUrl = message.download_url || task.downloadUrl;
    const total = Number(message.total || message.size || task.size || 0);
    if (total > 0) {
        task.size = total;
    }

    if (message.status === "success") {
        if (task.receivedBytes > 0 && task.chunks && task.chunks.length > 0 && !task.saved) {
            updateReceiveProgress(task, task.receivedBytes, task.size || task.receivedBytes);
            saveBlobToDevice(task);
        } else {
            updateReceiveProgress(task, total, total);
        }
        updateReceiveStatus(task, "success");
        idbDeleteTaskChunks(task.downloadId);
        return;
    }

    if (message.status === "failed") {
        updateReceiveStatus(task, "failed", message.message || "传输失败");
        idbDeleteTaskChunks(task.downloadId);
        return;
    }

    if (task.receivedBytes > 0) {
        updateReceiveProgress(task, task.receivedBytes, task.size);
    }

    if (task.status !== "success" && !task.downloading && task.downloadUrl) {
        streamDownloadTask(task);
    }
}


function handleServerMessage(message) {
    if (message.type === "pong") {
        return;
    }

    if (message.type === "server_stopped") {
        serverStopped = true;
        idbClearAllChunks();
        clearReconnectTimer();
        stopHeartbeat();

        receiveTasks.forEach(function(task) {
            if (task.abortController) {
                try { task.abortController.abort(); } catch (_) {}
            }
            if (task.status !== "success") {
                updateReceiveStatus(task, "failed", "电脑端已停止服务");
            }
        });

        setConnectionStatus(
            "电脑端已断开，请刷新页面或重新连接",
            "stopped"
        );
        applyStoppedUploadUI();
        return;
    }

    if (message.type === "transfer_start") {
        setConnectionStatus("电脑已开始传输 · 准备接收文件", "connected");
        return;
    }

    if (message.type === "file_start") {
        startAutomaticDownload(message);
        return;
    }

    if (message.type === "task_snapshot") {
        handleTaskSnapshot(message);
        return;
    }

    if (message.type === "download_started") {
        const task = receiveTasks.get(message.download_id);
        if (task && task.status !== "success") {
            updateReceiveStatus(task, "sending");
        }
        setConnectionStatus("正在接收文件...", "connected");
        return;
    }

    if (message.type === "file_progress") {
        setConnectionStatus("正在接收文件...", "connected");
        return;
    }

    if (message.type === "file_end") {
        const task = receiveTasks.get(message.download_id);
        if (task && task.size > 0 && task.receivedBytes >= task.size && task.status !== "success") {
            updateReceiveProgress(task, task.size, task.size);
            updateReceiveStatus(task, "success", "下载完成");
            saveBlobToDevice(task);
        }
        return;
    }

    if (message.type === "file_error") {
        const task = receiveTasks.get(message.download_id);
        if (task && task.status !== "success" && !task.downloading) {
            updateReceiveStatus(task, "interrupted", message.message || "连接已断开，切回后自动续传");
        }
        return;
    }

    if (message.type === "transfer_end") {
        setConnectionStatus(
            "传输完成：成功 " + message.success +
            " 个，失败 " + message.failed + " 个",
            message.failed > 0 ? "warning" : "connected"
        );
        return;
    }
}


fileInput.addEventListener("change", async function() {
    if (serverStopped) {
        renderUploadBanner("已断开", "请刷新页面或重新连接", "disconnected");
        fileInput.value = "";
        return;
    }

    const files = Array.from(fileInput.files);
    if (files.length === 0) {
        return;
    }

    isUploading = true;
    syncUploadButtonState();

    let okCount = 0;
    let failCount = 0;
    const failedNames = [];

    for (let i = 0; i < files.length; i++) {
        if (serverStopped) {
            break;
        }

        const file = files[i];
        const shortName = formatMiddleEllipsis(file.name, 26, getUploadDetailAvailPx());
        progress.classList.remove("stopped");
        progress.style.display = "block";
        progressInner.style.width = "0%";
        setUploadStatusText(
            "(" + (i + 1) + "/" + files.length + ") " + shortName,
            false,
            false
        );

        try {
            await uploadFile(file);
            okCount++;
        } catch (error) {
            failCount++;
            failedNames.push(shortName);
            renderUploadBanner(
                serverStopped ? "已断开" : "上传失败",
                shortName + "：" + error.message,
                "disconnected"
            );
        }
    }

    isUploading = false;
    syncUploadButtonState();

    if (serverStopped) {
        applyStoppedUploadUI();
    } else if (files.length > 1) {
        let summary = "成功 " + okCount + " 个，失败 " + failCount + " 个";
        if (failedNames.length > 0) {
            summary += "（" + failedNames.join("、") + "）";
        }
        if (failCount === 0) {
            renderUploadBanner("上传成功", summary, "success");
        } else {
            renderUploadBanner("部分失败", summary, "disconnected");
        }
    }

    fileInput.value = "";
});


function uploadFile(file) {
    return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        const url =
            "/upload?token=" + encodeURIComponent(TOKEN) +
            "&filename=" + encodeURIComponent(file.name);

        const shortName = formatMiddleEllipsis(file.name, 26, getUploadDetailAvailPx());

        xhr.open("POST", url, true);

        xhr.upload.onprogress = function(event) {
            if (event.lengthComputable) {
                const percent = Math.floor(event.loaded * 100 / event.total);
                progressInner.style.width = percent + "%";
                setUploadStatusText(
                    shortName + "  " + formatSize(event.loaded) + " / " + formatSize(event.total),
                    false,
                    false
                );
            }
        };

        xhr.onload = function() {
            let result = {};
            try {
                result = JSON.parse(xhr.responseText);
            } catch (e) {
                reject(new Error("服务器响应异常"));
                return;
            }

            if (xhr.status >= 200 && xhr.status < 300 && result.success) {
                progressInner.style.width = "100%";
                lastUploadSuccessRawName = file.name;
                renderUploadBanner("上传成功", shortName, "success");
                resolve();
            } else {
                reject(new Error(result.message || "上传失败"));
            }
        };

        xhr.onerror = function() {
            reject(new Error("网络连接失败"));
        };

        xhr.onabort = function() {
            reject(new Error("上传已取消"));
        };

        xhr.send(file);
    });
}


if (!IS_WECHAT) {
    connectReceiver();
}
</script>

</body>
</html>
"""


class RoundedProgressBar(QProgressBar):
    """自定义圆角进度条"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRange(0, 100)
        self.setValue(0)
        self.setFormat("%p%")
        self.setFixedHeight(14)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.chunk_color = "#cbd5e1"
        self.text_color = "#475569"
        self.setTextVisible(True)

    def set_progress_style(self, chunk_color: str, text_color: str = "#475569") -> None:
        self.chunk_color = chunk_color
        self.text_color = text_color
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#e8edf3"))
        painter.drawRoundedRect(rect, radius, radius)

        value = self.value()
        minimum = self.minimum()
        maximum = self.maximum()

        if maximum > minimum and value > minimum:
            percent = (value - minimum) / (maximum - minimum)
            fill_width = rect.width() * percent

            painter.save()
            clip_path = QPainterPath()
            clip_path.addRoundedRect(rect, radius, radius)
            painter.setClipPath(clip_path)
            painter.setBrush(QColor(self.chunk_color))
            painter.drawRect(
                QRectF(rect.left(), rect.top(), fill_width, rect.height())
            )
            painter.restore()

        if self.isTextVisible():
            painter.setPen(QColor(self.text_color))
            font = painter.font()
            font.setPointSize(8)
            painter.setFont(font)
            painter.drawText(self.rect(), Qt.AlignCenter, self.text())

        painter.end()


class SharedFileCard(QFrame):
    clicked = Signal(str)

    def __init__(self, file_id: str, file_name: str, size_text: str, parent=None):
        super().__init__(parent)
        self.file_id = file_id
        self.selected = False

        self.setObjectName("sharedFileCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFixedHeight(GRID_ROW_HEIGHT)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 7, 11, 8)
        layout.setSpacing(4)

        self.name_label = QLabel(file_name)
        self.name_label.setToolTip(file_name)
        self.name_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.name_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.name_label.setStyleSheet("""
            QLabel {
                border: none;
                background: transparent;
                font-size: 13px;
                font-weight: 600;
                color: #1e293b;
                padding-top: 0px;
                margin-top: 0px;
            }
        """)

        layout.addWidget(self.name_label)
        layout.addStretch(1)

        bottom_layout = QHBoxLayout()
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(8)

        size_box = QWidget()
        size_box.setStyleSheet("background: transparent; border: none;")
        size_box.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

        size_layout = QHBoxLayout(size_box)
        size_layout.setContentsMargins(0, 0, 0, 0)
        size_layout.setSpacing(0)

        self.size_label = QLabel(size_text)
        self.size_label.setToolTip(size_text)
        self.size_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.size_label.setStyleSheet("""
            QLabel {
                border: none;
                background: transparent;
                font-size: 11px;
                color: #64748b;
            }
        """)

        size_layout.addWidget(self.size_label, 1)

        self.progress_bar = RoundedProgressBar()
        self.progress_bar.set_progress_style("#cbd5e1", "#475569")

        bottom_layout.addWidget(size_box, 1)
        bottom_layout.addWidget(self.progress_bar, 1)

        layout.addLayout(bottom_layout)
        self.update_style()

    def set_selected(self, selected: bool) -> None:
        self.selected = selected
        self.update_style()

    def update_style(self) -> None:
        if self.selected:
            self.setStyleSheet("""
                QFrame#sharedFileCard {
                    background-color: #eff6ff;
                    border: 1.5px solid #2563eb;
                    border-radius: 9px;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame#sharedFileCard {
                    background-color: #ffffff;
                    border: 1px solid #e2e8f0;
                    border-radius: 9px;
                }
                QFrame#sharedFileCard:hover {
                    border-color: #93c5fd;
                    background-color: #f8fafc;
                }
            """)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.file_id)
        super().mousePressEvent(event)


class TransferNoticeDialog(QDialog):
    """简洁浅色提示弹窗"""

    def __init__(self, kind: str, title: str, message: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(360)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)

        is_warning = kind == "warning"
        badge_bg = "#fef3c7" if is_warning else "#eff6ff"
        badge_fg = "#b45309" if is_warning else "#2563eb"
        badge_border = "#fde68a" if is_warning else "#dbeafe"
        badge_symbol = "!" if is_warning else "i"

        self.setStyleSheet(f"""
            QDialog {{
                background-color: #ffffff;
                color: #1e293b;
                font-family: "Microsoft YaHei";
            }}
            QLabel#badge {{
                background-color: {badge_bg};
                color: {badge_fg};
                border: 1px solid {badge_border};
                border-radius: 15px;
                font-size: 14px;
                font-weight: 700;
            }}
            QLabel#dialogTitle {{
                background-color: transparent;
                color: #0f172a;
                font-size: 14px;
                font-weight: 600;
            }}
            QLabel#dialogMessage {{
                background-color: transparent;
                color: #475569;
                font-size: 13px;
                line-height: 1.5;
            }}
            QPushButton#okBtn {{
                min-width: 78px;
                padding: 7px 16px;
                border-radius: 7px;
                border: 1px solid #2563eb;
                background-color: #2563eb;
                color: #ffffff;
                font-size: 13px;
                font-weight: 500;
            }}
            QPushButton#okBtn:hover {{
                background-color: #1d4ed8;
                border-color: #1d4ed8;
            }}
            QPushButton#okBtn:pressed {{
                background-color: #1e40af;
                border-color: #1e40af;
            }}
        """)

        edge_margin = 18

        root = QVBoxLayout(self)
        root.setContentsMargins(edge_margin, edge_margin, edge_margin, edge_margin)
        root.setSpacing(16)

        content_row = QHBoxLayout()
        content_row.setContentsMargins(0, 0, 0, 0)
        content_row.setSpacing(12)

        badge = QLabel(badge_symbol)
        badge.setObjectName("badge")
        badge.setFixedSize(30, 30)
        badge.setAlignment(Qt.AlignCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(4)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("dialogTitle")

        msg_lbl = QLabel(message)
        msg_lbl.setObjectName("dialogMessage")
        msg_lbl.setWordWrap(True)

        text_col.addWidget(title_lbl)
        text_col.addWidget(msg_lbl)

        content_row.addWidget(badge, 0, Qt.AlignTop)
        content_row.addLayout(text_col, 1)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.addStretch(1)

        ok_btn = QPushButton("确定")
        ok_btn.setObjectName("okBtn")
        ok_btn.setDefault(True)
        ok_btn.setAutoDefault(True)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)

        root.addLayout(content_row)
        root.addLayout(btn_row)


class FileTransferPage(QWidget):

    def __init__(self):
        super().__init__()

        self.start_button = None
        self.send_button = None
        self.qr_label = None
        self.scroll_area = None
        self.grid_container = None
        self.grid_layout = None
        self.directory_input = None
        self.upload_status_label = None
        self.upload_progress_bar = None
        self.copy_button = None
        self.address_input = None
        self.stop_button = None
        self.server_status = None
        self.network_sub_label = None

        self.save_directory = str(Path.home() / "Downloads")

        self.shared_files: dict[str, Path] = {}
        self.selected_file_id: str | None = None
        self.file_cards: dict[str, SharedFileCard] = {}

        self.transfer_server: FileTransferServer | None = None
        self.server_generation = 0
        self.is_transferring = False
        self.mobile_connected = False
        self.wifi_connected: bool | None = None
        self._no_mobile_hint_ready = False

        self._no_mobile_hint_timer = QTimer(self)
        self._no_mobile_hint_timer.setSingleShot(True)
        self._no_mobile_hint_timer.setInterval(NO_MOBILE_HINT_DELAY_MS)
        self._no_mobile_hint_timer.timeout.connect(self._on_no_mobile_hint_timeout)

        self._network_poll_timer = QTimer(self)
        self._network_poll_timer.setInterval(NETWORK_POLL_INTERVAL_MS)
        self._network_poll_timer.timeout.connect(self._poll_network_state)

        self.progress_widgets: dict[str, RoundedProgressBar] = {}
        self.transfer_progress: dict[str, dict[str, Any]] = {}

        self.setup_ui()

    def _show_info(self, title: str, text: str) -> None:
        dlg = TransferNoticeDialog("info", title, text, self)
        dlg.exec()

    def _show_warning(self, title: str, text: str) -> None:
        dlg = TransferNoticeDialog("warning", title, text, self)
        dlg.exec()

    def setup_ui(self) -> None:
        self.setStyleSheet("""
            FileTransferPage {
                background-color: transparent;
                color: #1e293b;
                font-family: "Microsoft YaHei";
            }

            QFrame#card {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }

            QScrollArea#sharedGridScroll {
                border: none;
                background-color: transparent;
            }

            QScrollArea#sharedGridScroll > QWidget > QWidget {
                background-color: transparent;
            }

            QLabel {
                font-size: 13px;
            }

            QPushButton {
                border: 1px solid transparent;
                border-radius: 7px;
                padding: 8px 15px;
                background-color: #f1f5f9;
                color: #334155;
                font-size: 13px;
                font-weight: 500;
                text-align: center;
            }

            QPushButton:hover {
                background-color: #e2e8f0;
            }

            QPushButton:pressed {
                background-color: #cbd5e1;
            }

            QPushButton:disabled {
                background-color: #f8fafc;
                color: #94a3b8;
            }

            QPushButton#primary {
                background-color: #2563eb;
                color: #ffffff;
            }

            QPushButton#primary:hover {
                background-color: #1d4ed8;
            }

            QPushButton#primary:pressed {
                background-color: #1e40af;
            }

            QPushButton#primary:disabled {
                background-color: #bfdbfe;
                color: #ffffff;
            }

            QPushButton#danger {
                background-color: #fef2f2;
                border-color: #fecaca;
                color: #dc2626;
            }

            QPushButton#danger:hover {
                background-color: #fee2e2;
            }

            QPushButton#danger:disabled {
                background-color: #f8fafc;
                border-color: #e2e8f0;
                color: #cbd5e1;
            }

            QLineEdit {
                border: 1px solid #e2e8f0;
                border-radius: 7px;
                padding: 8px 10px;
                background-color: #f8fafc;
                color: #334155;
                selection-background-color: #dbeafe;
                selection-color: #1e3a8a;
            }

            QLineEdit:focus {
                border-color: #93c5fd;
                background-color: #ffffff;
            }

            QProgressBar {
                height: 8px;
                border: none;
                border-radius: 4px;
                background-color: #e8edf3;
                text-align: center;
            }

            QProgressBar::chunk {
                border-radius: 4px;
                background-color: #2563eb;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)

        access_card = QFrame()
        access_card.setObjectName("card")

        access_layout = QHBoxLayout(access_card)
        access_layout.setContentsMargins(18, 16, 18, 16)
        access_layout.setSpacing(18)

        qr_layout = QVBoxLayout()
        qr_layout.setContentsMargins(0, 0, 0, 0)

        self.qr_label = QLabel("启动服务后\n生成二维码")
        self.qr_label.setFixedSize(150, 150)
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setStyleSheet("""
            background-color: #f8fafc;
            border: 1px dashed #cbd5e1;
            border-radius: 10px;
            color: #94a3b8;
            line-height: 1.5;
        """)

        qr_layout.addWidget(self.qr_label)
        access_layout.addLayout(qr_layout)

        address_layout = QVBoxLayout()
        address_layout.setContentsMargins(0, 0, 0, 0)
        address_layout.setSpacing(0)

        access_title = QLabel("手机扫码访问")
        access_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #0f172a;")

        status_box = QVBoxLayout()
        status_box.setContentsMargins(0, 0, 0, 0)
        status_box.setSpacing(3)

        self.server_status = QLabel("服务尚未启动")
        self.server_status.setStyleSheet("color: #64748b; font-weight: 500;")

        self.network_sub_label = QLabel()
        self.network_sub_label.setWordWrap(True)
        self.network_sub_label.setStyleSheet("color: #64748b; font-size: 12px;")
        self.network_sub_label.hide()

        status_box.addWidget(self.server_status)
        status_box.addWidget(self.network_sub_label)

        self.address_input = QLineEdit()
        self.address_input.setReadOnly(True)
        self.address_input.setPlaceholderText("启动服务后显示访问地址")

        address_button_layout = QHBoxLayout()
        address_button_layout.setContentsMargins(0, 0, 0, 0)
        address_button_layout.setSpacing(8)

        self.start_button = QPushButton("启动传输")
        self.start_button.setObjectName("primary")
        self.start_button.clicked.connect(self.start_server)

        self.stop_button = QPushButton("停止服务")
        self.stop_button.setObjectName("danger")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_server)

        self.copy_button = QPushButton("复制地址")
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_address)

        address_button_layout.addWidget(self.start_button)
        address_button_layout.addWidget(self.stop_button)
        address_button_layout.addWidget(self.copy_button)

        address_layout.addWidget(access_title)
        address_layout.addStretch(1)
        address_layout.addLayout(status_box)
        address_layout.addStretch(1)
        address_layout.addWidget(self.address_input)
        address_layout.addStretch(1)
        address_layout.addLayout(address_button_layout)

        access_layout.addLayout(address_layout, 1)
        main_layout.addWidget(access_card)

        shared_card = QFrame()
        shared_card.setObjectName("card")
        shared_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        shared_layout = QVBoxLayout(shared_card)
        shared_layout.setContentsMargins(18, 16, 18, 16)
        shared_layout.setSpacing(12)

        shared_title_layout = QHBoxLayout()
        shared_title_layout.setSpacing(8)

        shared_title = QLabel("电脑共享文件")
        shared_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #0f172a;")

        add_button = QPushButton("添加文件")
        add_button.clicked.connect(self.add_shared_files)

        remove_button = QPushButton("移除选中")
        remove_button.clicked.connect(self.remove_shared_file)

        self.send_button = QPushButton("开始传输")
        self.send_button.setObjectName("primary")
        self.send_button.setEnabled(False)
        self.send_button.clicked.connect(self.start_transfer)

        shared_title_layout.addWidget(shared_title)
        shared_title_layout.addStretch()
        shared_title_layout.addWidget(add_button)
        shared_title_layout.addWidget(remove_button)
        shared_title_layout.addWidget(self.send_button)

        shared_layout.addLayout(shared_title_layout)

        self.grid_container = QWidget()
        self.grid_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setHorizontalSpacing(GRID_COL_SPACING)
        self.grid_layout.setVerticalSpacing(GRID_ROW_SPACING)

        for col in range(GRID_COLUMNS):
            self.grid_layout.setColumnStretch(col, 1)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("sharedGridScroll")
        self.scroll_area.setWidget(self.grid_container)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.scroll_area.verticalScrollBar().setStyleSheet("""
            QScrollBar:vertical {
                width: 8px;
                margin: 4px 0px;
                background: transparent;
                border: none;
            }

            QScrollBar::groove:vertical {
                background: transparent;
                border: none;
            }

            QScrollBar::handle:vertical {
                background: #cbd5e1;
                border: none;
                border-radius: 4px;
                min-height: 36px;
            }

            QScrollBar::handle:vertical:hover {
                background: #94a3b8;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
                border: none;
                background: transparent;
            }

            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: transparent;
                border: none;
            }
        """)

        visible_height = (
                VISIBLE_GRID_ROWS * GRID_ROW_HEIGHT
                + (VISIBLE_GRID_ROWS - 1) * GRID_ROW_SPACING
                + 4
        )

        self.scroll_area.setMinimumHeight(visible_height)
        self.scroll_area.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.scroll_area.verticalScrollBar().rangeChanged.connect(
            self.update_scrollbar_spacing
        )
        self.update_scrollbar_spacing(
            self.scroll_area.verticalScrollBar().minimum(),
            self.scroll_area.verticalScrollBar().maximum()
        )

        shared_layout.addWidget(self.scroll_area, 1)
        main_layout.addWidget(shared_card, 1)

        directory_card = QFrame()
        directory_card.setObjectName("card")

        directory_layout = QVBoxLayout(directory_card)
        directory_layout.setContentsMargins(18, 16, 18, 16)
        directory_layout.setSpacing(10)

        directory_top_layout = QHBoxLayout()
        directory_title = QLabel("手机文件接收目录")
        directory_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #0f172a;")

        self.upload_status_label = QLabel("暂无手机上传任务")
        self.upload_status_label.setStyleSheet("color: #64748b; font-size: 12px;")

        directory_top_layout.addWidget(directory_title)
        directory_top_layout.addStretch(1)
        directory_top_layout.addWidget(self.upload_status_label)

        path_layout = QHBoxLayout()
        path_layout.setSpacing(8)

        self.directory_input = QLineEdit(self.save_directory)
        self.directory_input.setReadOnly(True)

        directory_button = QPushButton("选择目录")
        directory_button.clicked.connect(self.select_save_directory)

        view_directory_button = QPushButton("查看文件")
        view_directory_button.clicked.connect(self.open_save_directory)

        path_layout.addWidget(self.directory_input)
        path_layout.addWidget(directory_button)
        path_layout.addWidget(view_directory_button)

        self.upload_progress_bar = QProgressBar()
        self.upload_progress_bar.setRange(0, 100)
        self.upload_progress_bar.setValue(0)
        self.upload_progress_bar.setTextVisible(False)
        self.upload_progress_bar.hide()

        directory_layout.addLayout(directory_top_layout)
        directory_layout.addLayout(path_layout)
        directory_layout.addWidget(self.upload_progress_bar)

        main_layout.addWidget(directory_card)

    def _set_network_sub_hint(self, text: str | None, is_error: bool = False) -> None:
        if not self.network_sub_label:
            return
        if not text:
            self.network_sub_label.clear()
            self.network_sub_label.hide()
            return
        color = "#b45309" if is_error else "#64748b"
        self.network_sub_label.setStyleSheet(f"color: {color}; font-size: 12px;")
        self.network_sub_label.setText(text)
        self.network_sub_label.show()

    def _sync_no_mobile_timer(self) -> None:
        should_arm = (
                self.transfer_server is not None
                and not self.mobile_connected
                and _has_reachable_lan_ip(self.transfer_server.local_ip)
                and not self._no_mobile_hint_ready
        )
        if should_arm:
            if not self._no_mobile_hint_timer.isActive():
                self._no_mobile_hint_timer.start()
        else:
            self._no_mobile_hint_timer.stop()
            if self.mobile_connected or self.transfer_server is None:
                self._no_mobile_hint_ready = False

    def _on_no_mobile_hint_timeout(self) -> None:
        if not self.transfer_server or self.mobile_connected:
            return
        self._no_mobile_hint_ready = True
        self._update_server_status_text()

    def _poll_network_state(self) -> None:
        if not self.transfer_server or self.mobile_connected:
            return
        latest_wifi = _detect_wifi_connected()
        latest_ip = get_local_ip()
        changed = False
        if latest_wifi != self.wifi_connected:
            self.wifi_connected = latest_wifi
            changed = True
        if latest_ip and latest_ip != self.transfer_server.local_ip:
            self.transfer_server.local_ip = latest_ip
            # noinspection HttpUrlsUsage
            self.transfer_server.address = f"http://{latest_ip}:{TRANSFER_PORT}/?token={self.transfer_server.token}"
            if self.address_input:
                self.address_input.setText(self.transfer_server.address)
            self.generate_qr_code(self.transfer_server.address)
            changed = True
        if changed:
            self._sync_no_mobile_timer()
            self._update_server_status_text()

    def update_scrollbar_spacing(self, _min_val: int, max_val: int) -> None:
        if not self.grid_layout:
            return
        right_spacing = 10 if max_val > 0 else 0
        self.grid_layout.setContentsMargins(0, 0, right_spacing, 0)

    def _sync_control_states(self) -> None:
        running = self.transfer_server is not None
        if self.start_button:
            self.start_button.setEnabled(not running)
        if self.stop_button:
            self.stop_button.setEnabled(running)
        if self.copy_button:
            self.copy_button.setEnabled(running)
        if self.send_button:
            self.send_button.setEnabled(
                running and (not self.is_transferring) and bool(self.shared_files)
            )

    def _update_server_status_text(self) -> None:
        if not self.server_status:
            return
        if not self.transfer_server:
            self.server_status.setText("服务已停止")
            self.server_status.setStyleSheet("color: #64748b; font-weight: 500;")
            self._set_network_sub_hint(None)
            return

        ip = self.transfer_server.local_ip
        endpoint = f"{ip}:{TRANSFER_PORT}"
        has_lan = _has_reachable_lan_ip(ip)

        if not has_lan:
            self.server_status.setText("服务运行中 · 仅本机地址 · 手机无法扫码")
            self.server_status.setStyleSheet("color: #b45309; font-weight: 500;")
            self._set_network_sub_hint(
                "请连同一 Wi-Fi 或电脑连手机热点；不用 Wi-Fi 可改用 USB 或蓝牙",
                is_error=True,
            )
            return

        if self.mobile_connected:
            self.server_status.setText(f"服务运行中 · {endpoint} · 手机已连接")
            self.server_status.setStyleSheet("color: #16a34a; font-weight: 500;")
            self._set_network_sub_hint(None)
            return

        self.server_status.setText(f"服务运行中 · {endpoint} · 等待手机扫码")
        self.server_status.setStyleSheet("color: #1d4ed8; font-weight: 500;")

        if self._no_mobile_hint_ready:
            self._set_network_sub_hint(
                "扫码打不开或无反应？请连同一 Wi-Fi（或电脑连手机热点）并改用手机浏览器打开",
                is_error=False,
            )
        else:
            self._set_network_sub_hint(None)

    def start_server(self) -> None:
        if self.transfer_server:
            return

        if self.start_button:
            self.start_button.setEnabled(False)
        self.server_generation += 1
        gen = self.server_generation

        try:
            server = FileTransferServer(self.save_directory)
            server.set_shared_files(self.shared_files)

            server.signals.client_status_changed.connect(
                lambda connected, g=gen: self._on_client_status_changed(g, connected)
            )
            server.signals.upload_progress.connect(
                lambda fn, cur, tot, g=gen: self.update_upload_progress(g, fn, cur, tot)
            )
            server.signals.upload_finished.connect(
                lambda fn, ok, msg, g=gen: self.handle_upload_finished(g, fn, ok, msg)
            )
            server.signals.send_progress.connect(
                lambda fid, cur, tot, g=gen: self.update_send_progress(g, fid, cur, tot)
            )
            server.signals.send_finished.connect(
                lambda fid, ok, msg, g=gen: self.handle_send_finished(g, fid, ok, msg)
            )
            server.signals.transfer_finished.connect(
                lambda _ok, _msg, g=gen: self.handle_transfer_finished(g)
            )

            server.start()
            self.transfer_server = server
            self.is_transferring = False
            self.mobile_connected = False
            self.wifi_connected = _detect_wifi_connected()
            self._no_mobile_hint_ready = False

            for file_id in self.transfer_progress:
                self.transfer_progress[file_id] = {
                    "current": 0,
                    "total": 0,
                    "status": "waiting"
                }
            self.refresh_shared_list()

            if self.address_input:
                self.address_input.setText(server.address)
            self._update_server_status_text()
            self._sync_no_mobile_timer()
            self._network_poll_timer.start()
            self.generate_qr_code(server.address)

        except (OSError, RuntimeError, ValueError) as e:
            self.transfer_server = None
            self.is_transferring = False
            self.mobile_connected = False
            self._no_mobile_hint_ready = False
            self._no_mobile_hint_timer.stop()
            self._network_poll_timer.stop()
            if self.server_status:
                self.server_status.setText("服务启动失败")
                self.server_status.setStyleSheet("color: #dc2626; font-weight: 500;")
            self._set_network_sub_hint(None)
            self._show_warning(
                "启动失败",
                f"无法启动文件传输服务（端口 {TRANSFER_PORT} 可能被占用）：\n{e}"
            )
        finally:
            self._sync_control_states()

    def stop_server(self) -> None:
        self._no_mobile_hint_timer.stop()
        self._network_poll_timer.stop()
        self._no_mobile_hint_ready = False

        if not self.transfer_server:
            return

        self.server_generation += 1
        server = self.transfer_server
        self.transfer_server = None
        self.is_transferring = False
        self.mobile_connected = False

        if self.stop_button:
            self.stop_button.setEnabled(False)
        if self.send_button:
            self.send_button.setEnabled(False)
        if self.copy_button:
            self.copy_button.setEnabled(False)

        server.stop()

        if self.address_input:
            self.address_input.clear()
        self._update_server_status_text()

        if self.qr_label:
            self.qr_label.clear()
            self.qr_label.setText("服务已停止")

        for file_id, state in list(self.transfer_progress.items()):
            if state.get("status") in ("waiting", "sending"):
                self.transfer_progress[file_id] = {
                    "current": state.get("current", 0),
                    "total": state.get("total", 0),
                    "status": "failed"
                }

        if (
                self.upload_progress_bar
                and self.upload_progress_bar.isVisible()
                and self.upload_progress_bar.value() < 100
        ):
            self.upload_progress_bar.hide()
            if self.upload_status_label:
                self.upload_status_label.setText("服务已停止，未完成的接收已中断")
                self.upload_status_label.setStyleSheet("color: #dc2626; font-size: 12px;")

        self.refresh_shared_list()
        self._sync_control_states()

    def _on_client_status_changed(self, generation: int, connected: bool) -> None:
        if generation != self.server_generation or not self.transfer_server:
            return
        self.mobile_connected = connected
        if connected:
            self._no_mobile_hint_ready = False
            self._no_mobile_hint_timer.stop()
        else:
            self._no_mobile_hint_ready = False
            self._sync_no_mobile_timer()
        self._update_server_status_text()

    def generate_qr_code(self, address: str) -> None:
        if not self.qr_label:
            return
        try:
            import io
            import qrcode

            qr = qrcode.make(address)
            buffer = io.BytesIO()
            qr.save(buffer, format="PNG")

            pixmap = QPixmap()
            pixmap.loadFromData(buffer.getvalue())

            self.qr_label.setPixmap(
                pixmap.scaled(
                    138,
                    138,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
            )

        except ImportError:
            self.qr_label.setText(
                "请安装二维码库\npip install \"qrcode[pil]\""
            )
        except (OSError, ValueError, TypeError):
            self.qr_label.setText("二维码生成失败")

    def copy_address(self) -> None:
        if not self.address_input:
            return
        address = self.address_input.text().strip()
        if not address:
            self._show_info("提示", "请先启动传输服务")
            return
        QApplication.clipboard().setText(address)
        if self.transfer_server and self.server_status:
            self.server_status.setText("访问地址已复制到剪贴板")
            self.server_status.setStyleSheet("color: #16a34a; font-weight: 500;")

            def restore_status() -> None:
                if (
                        self.transfer_server
                        and self.server_status
                        and self.server_status.text() == "访问地址已复制到剪贴板"
                ):
                    self._update_server_status_text()

            QTimer.singleShot(1800, restore_status)

    def add_shared_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择要共享给手机的文件",
            "",
            "所有文件 (*.*)"
        )
        if not files:
            return

        added = False
        for file in files:
            try:
                path = Path(file).resolve()
                if not path.is_file():
                    continue
            except OSError:
                continue

            if any(existing == path for existing in self.shared_files.values()):
                continue

            file_id = uuid.uuid4().hex
            self.shared_files[file_id] = path
            self.transfer_progress[file_id] = {
                "current": 0,
                "total": 0,
                "status": "waiting"
            }
            added = True

        if added:
            self.refresh_shared_list()
            self.update_server_shared_files()
            self._sync_control_states()

    def on_file_card_clicked(self, file_id: str) -> None:
        self.selected_file_id = file_id
        for cid, card in self.file_cards.items():
            card.set_selected(cid == file_id)

    def remove_shared_file(self) -> None:
        if (
                not self.selected_file_id
                or self.selected_file_id not in self.shared_files
        ):
            self._show_info("提示", "请先选择要移除的文件")
            return

        if self.is_transferring:
            self._show_info("提示", "文件正在传输中，暂不可移除文件")
            return

        file_id = self.selected_file_id
        self.shared_files.pop(file_id, None)
        self.transfer_progress.pop(file_id, None)
        self.selected_file_id = None

        self.refresh_shared_list()
        self.update_server_shared_files()
        self._sync_control_states()

    def refresh_shared_list(self) -> None:
        if not self.grid_layout:
            return

        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        self.file_cards.clear()
        self.progress_widgets.clear()

        if self.selected_file_id not in self.shared_files:
            self.selected_file_id = None

        items = list(self.shared_files.items())
        total_rows = max(
            VISIBLE_GRID_ROWS,
            (len(items) + GRID_COLUMNS - 1) // GRID_COLUMNS
        )

        for r in range(total_rows):
            self.grid_layout.setRowStretch(r, 1)

        for idx, (file_id, path) in enumerate(items):
            row = idx // GRID_COLUMNS
            col = idx % GRID_COLUMNS

            try:
                size_text = format_size(path.stat().st_size)
            except OSError:
                size_text = "文件不可用"

            card = SharedFileCard(file_id, path.name, size_text, self.grid_container)
            card.set_selected(file_id == self.selected_file_id)
            card.clicked.connect(self.on_file_card_clicked)

            self.grid_layout.addWidget(card, row, col)
            self.file_cards[file_id] = card
            self.progress_widgets[file_id] = card.progress_bar

            if file_id in self.transfer_progress:
                self.apply_progress_state(file_id)

    def apply_progress_state(self, file_id: str) -> None:
        progress_bar = self.progress_widgets.get(file_id)
        if not progress_bar:
            return

        state = self.transfer_progress.get(file_id)
        if not state:
            return

        current = state["current"]
        total = state["total"]
        status = state["status"]

        percent = int(current * 100 / total) if total > 0 else 0
        progress_bar.setValue(percent)

        if status == "success":
            progress_bar.setValue(100)
            progress_bar.set_progress_style("#16a34a", "#ffffff")
        elif status == "failed":
            progress_bar.set_progress_style("#dc2626", "#ffffff")
        elif status == "sending":
            progress_bar.set_progress_style("#2563eb", "#ffffff")
        else:
            progress_bar.set_progress_style("#cbd5e1", "#475569")

    def update_server_shared_files(self) -> None:
        if self.transfer_server:
            self.transfer_server.set_shared_files(self.shared_files)

    def start_transfer(self) -> None:
        if not self.transfer_server:
            self._show_info("提示", "请先启动传输服务")
            return

        if not self.shared_files:
            self._show_info("提示", "请先添加文件")
            return

        success, message = self.transfer_server.start_transfer()
        if not success:
            self._show_info("无法开始传输", message)
            return

        self.is_transferring = True
        for file_id in self.shared_files:
            self.transfer_progress[file_id] = {
                "current": 0,
                "total": 0,
                "status": "waiting"
            }
            self.apply_progress_state(file_id)

        self._sync_control_states()

    def update_send_progress(self, generation: int, file_id: str, current: int, total: int) -> None:
        if generation != self.server_generation or not self.transfer_server:
            return
        if file_id not in self.shared_files:
            return

        prev = self.transfer_progress.get(file_id, {})
        monotone_current = max(prev.get("current", 0), current)
        self.transfer_progress[file_id] = {
            "current": monotone_current,
            "total": total,
            "status": "sending"
        }
        self.apply_progress_state(file_id)

    def handle_send_finished(
            self,
            generation: int,
            file_id: str,
            success: bool,
            _message: str
    ) -> None:
        if generation != self.server_generation or not self.transfer_server:
            return
        if file_id not in self.shared_files:
            return

        state = self.transfer_progress.get(file_id, {})
        current = state.get("current", 0)
        total = state.get("total", 0)

        if success:
            self.transfer_progress[file_id] = {
                "current": total,
                "total": total,
                "status": "success"
            }
        else:
            self.transfer_progress[file_id] = {
                "current": current,
                "total": total,
                "status": "failed"
            }

        self.apply_progress_state(file_id)

    def handle_transfer_finished(self, generation: int) -> None:
        if generation != self.server_generation:
            return
        self.is_transferring = False
        self._sync_control_states()

    def update_upload_progress(self, generation: int, filename: str, current: int, total: int) -> None:
        if generation != self.server_generation or not self.transfer_server:
            return

        if self.upload_progress_bar:
            self.upload_progress_bar.show()
            percent = int(current * 100 / total) if total > 0 else 0
            self.upload_progress_bar.setValue(percent)

        if self.upload_status_label:
            self.upload_status_label.setText(
                f"正在接收：{filename} ({format_size(current)} / {format_size(total)})"
            )
            self.upload_status_label.setStyleSheet("color: #2563eb; font-size: 12px;")

    def handle_upload_finished(self, generation: int, filename: str, success: bool, message: str) -> None:
        if generation != self.server_generation or not self.transfer_server:
            return

        if self.upload_progress_bar:
            if success:
                self.upload_progress_bar.setValue(100)
            else:
                self.upload_progress_bar.setValue(0)
                self.upload_progress_bar.hide()

        if self.upload_status_label:
            if success:
                text = f"已接收：{filename}"
                self.upload_status_label.setText(text)
                self.upload_status_label.setToolTip(f"{text}（{message}）")
                self.upload_status_label.setStyleSheet("color: #16a34a; font-size: 12px;")
            else:
                text = f"接收失败（{filename}）：{message}"
                self.upload_status_label.setText(text)
                self.upload_status_label.setToolTip(text)
                self.upload_status_label.setStyleSheet("color: #dc2626; font-size: 12px;")

    def select_save_directory(self) -> None:
        directory = QFileDialog.getExistingDirectory(
            self,
            "选择手机文件接收目录",
            self.save_directory
        )
        if not directory:
            return

        self.save_directory = directory
        if self.directory_input:
            self.directory_input.setText(directory)

        if self.transfer_server:
            self.transfer_server.set_save_directory(directory)

    def open_save_directory(self) -> None:
        directory = Path(self.save_directory)
        try:
            directory.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory.resolve())))
        except OSError as e:
            self._show_warning(
                "打开失败",
                f"无法打开接收目录：\n{e}"
            )

    def closeEvent(self, event) -> None:
        self.stop_server()
        super().closeEvent(event)
