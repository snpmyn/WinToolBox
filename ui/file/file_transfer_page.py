import base64
import hashlib
import json
import os
import secrets
import socket
import struct
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

from PySide6.QtCore import Qt, QObject, Signal, QUrl
from PySide6.QtGui import QPixmap, QDesktopServices
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QScrollArea,
    QLabel,
    QPushButton,
    QFrame,
    QFileDialog,
    QMessageBox,
    QProgressBar,
    QLineEdit,
    QSizePolicy,
)

TRANSFER_PORT = 8765
BUFFER_SIZE = 1024 * 256
MAX_FILE_SIZE = 10 * 1024 * 1024 * 1024

# 共享文件网格配置（固定三列、可见三行，超出允许垂直滑动）
GRID_COLUMNS = 3
VISIBLE_GRID_ROWS = 3
GRID_COL_SPACING = 12
GRID_ROW_SPACING = 12
GRID_ROW_HEIGHT = 76


def get_local_ip():
    """获取当前局域网 IP"""

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]

    except OSError:
        pass

    finally:
        sock.close()

    try:
        addresses = socket.gethostbyname_ex(socket.gethostname())[2]

        for address in addresses:
            if not address.startswith("127."):
                return address

    except OSError:
        pass

    return "127.0.0.1"


def safe_filename(filename: str) -> str:
    """清理文件名，避免路径穿越和非法字符。"""

    filename = os.path.basename(filename)
    filename = filename.replace("/", "_").replace("\\", "_")

    invalid_chars = '<>:"|?*'

    for char in invalid_chars:
        filename = filename.replace(char, "_")

    filename = filename.strip(" .")

    if not filename:
        return "received_file"

    return filename


def unique_path(directory, filename):
    """避免覆盖已有文件"""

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


def format_size(size):
    size = float(size)

    units = ["B", "KB", "MB", "GB", "TB"]

    for unit in units:
        if size < 1024:
            return f"{size:.1f} {unit}"

        size /= 1024

    return f"{size:.1f} TB"


class TransferSignals(QObject):
    upload_progress = Signal(str, int, int)
    upload_finished = Signal(str, bool, str)

    send_progress = Signal(str, int, int)
    send_finished = Signal(str, bool, str)
    transfer_finished = Signal(bool, str)


class WebSocketClient:
    """手机浏览器 WebSocket 连接"""

    def __init__(self, connection):

        self.connection = connection
        self.send_lock = threading.Lock()
        self.closed = False

    def send_frame(self, opcode, data=b""):

        if self.closed:
            raise ConnectionError("手机连接已断开")

        if isinstance(data, str):
            data = data.encode("utf-8")

        length = len(data)

        if length < 126:
            header = bytes([
                0x80 | opcode,
                length
            ])

        elif length <= 65535:
            header = bytes([
                0x80 | opcode,
                126
            ]) + struct.pack("!H", length)

        else:
            header = bytes([
                0x80 | opcode,
                127
            ]) + struct.pack("!Q", length)

        with self.send_lock:

            if self.closed:
                raise ConnectionError("手机连接已断开")

            self.connection.sendall(header + data)

    def send_text(self, data):

        self.send_frame(
            0x1,
            json.dumps(data, ensure_ascii=False)
        )

    def send_binary(self, data):

        self.send_frame(0x2, data)

    def send_pong(self, data):

        self.send_frame(0xA, data)

    def close(self):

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
    """提供手机浏览器访问的 HTTP 文件传输服务"""

    def __init__(self, save_directory):

        self.save_directory = Path(save_directory)
        self.token = secrets.token_urlsafe(24)

        self.shared_files: dict[str, Path] = {}
        self.lock = threading.Lock()

        self.signals = TransferSignals()

        self.http_server = None
        self.server_thread = None

        self.mobile_client = None
        self.mobile_client_lock = threading.Lock()

        self.transfer_lock = threading.Lock()
        self.transfer_running = False

        self.local_ip = get_local_ip()

        # noinspection HttpUrlsUsage
        self.address = (
            f"http://{self.local_ip}:{TRANSFER_PORT}"
            f"/?token={self.token}"
        )

    def start(self):

        handler = self.create_handler()

        self.http_server = ThreadingHTTPServer(
            ("0.0.0.0", TRANSFER_PORT),
            handler
        )

        self.http_server.daemon_threads = True

        self.server_thread = threading.Thread(
            target=self.http_server.serve_forever,
            daemon=True
        )

        self.server_thread.start()

    def create_handler(self):

        transfer_server = self

        class RequestHandler(BaseHTTPRequestHandler):

            def log_message(self, format: str, *args: Any) -> None:
                pass

            def send_json(self, status, data):

                content = json.dumps(
                    data,
                    ensure_ascii=False
                ).encode("utf-8")

                self.send_response(status)
                self.send_header(
                    "Content-Type",
                    "application/json; charset=utf-8"
                )
                self.send_header(
                    "Content-Length",
                    str(len(content))
                )
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(content)

            @staticmethod
            def check_token(query):

                token = query.get("token", [""])[0]

                return secrets.compare_digest(
                    token,
                    transfer_server.token
                )

            def do_GET(self):

                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)

                if not self.check_token(query):
                    self.send_error(403, "访问令牌无效")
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

                self.send_error(404)

            def show_mobile_page(self):

                html = MOBILE_HTML.replace(
                    "__TOKEN__",
                    json.dumps(transfer_server.token)
                )

                content = html.encode("utf-8")

                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "text/html; charset=utf-8"
                )
                self.send_header(
                    "Content-Length",
                    str(len(content))
                )
                self.send_header("Cache-Control", "no-store")
                self.end_headers()

                self.wfile.write(content)

            def show_shared_files(self):

                with transfer_server.lock:
                    files = list(
                        transfer_server.shared_files.items()
                    )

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

            def download_file(self, file_id):

                with transfer_server.lock:
                    file_path = transfer_server.shared_files.get(file_id)

                if file_path is None or not file_path.is_file():
                    self.send_error(404, "文件不存在")
                    return

                try:
                    file_size = file_path.stat().st_size

                    self.send_response(200)
                    self.send_header(
                        "Content-Type",
                        "application/octet-stream"
                    )
                    self.send_header(
                        "Content-Length",
                        str(file_size)
                    )
                    self.send_header(
                        "Content-Disposition",
                        "attachment; filename*=UTF-8''"
                        + quote(file_path.name)
                    )
                    self.send_header("Connection", "close")
                    self.end_headers()

                    with open(file_path, "rb") as file:

                        while True:
                            data = file.read(BUFFER_SIZE)

                            if not data:
                                break

                            self.wfile.write(data)

                except (OSError, ConnectionError):
                    pass

            def handle_websocket(self):
                """建立手机浏览器 WebSocket 接收通道"""

                if self.headers.get("Upgrade", "").lower() != "websocket":
                    self.send_error(400, "WebSocket 升级请求无效")
                    return

                websocket_key = self.headers.get("Sec-WebSocket-Key")

                if not websocket_key:
                    self.send_error(400, "WebSocket Key 无效")
                    return

                accept_source = (
                        websocket_key
                        + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
                )

                accept_value = base64.b64encode(
                    hashlib.sha1(
                        accept_source.encode("ascii")
                    ).digest()
                ).decode("ascii")

                response = (
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {accept_value}\r\n"
                    "\r\n"
                )

                try:
                    self.connection.sendall(
                        response.encode("ascii")
                    )

                except OSError:
                    return

                client = WebSocketClient(self.connection)

                transfer_server.register_mobile_client(client)

                try:
                    self.receive_websocket_frames(client)

                except (OSError, ConnectionError, ValueError):
                    pass

                finally:
                    transfer_server.unregister_mobile_client(client)

            def receive_websocket_frames(self, client):
                """接收浏览器发来的 WebSocket 控制帧"""

                connection = self.connection

                while True:

                    first = self.recv_exact(connection, 2)

                    if not first:
                        break

                    opcode = first[0] & 0x0F
                    masked = (first[1] & 0x80) != 0
                    length = first[1] & 0x7F

                    if length == 126:
                        length = struct.unpack(
                            "!H",
                            self.recv_exact(connection, 2)
                        )[0]

                    elif length == 127:
                        length = struct.unpack(
                            "!Q",
                            self.recv_exact(connection, 8)
                        )[0]

                    mask = b""

                    if masked:
                        mask = self.recv_exact(connection, 4)

                    payload = self.recv_exact(
                        connection,
                        length
                    )

                    if masked:
                        payload = bytes(
                            value ^ mask[index % 4]
                            for index, value in enumerate(payload)
                        )

                    if opcode == 0x8:
                        break

                    if opcode == 0x9:
                        client.send_pong(payload)

            @staticmethod
            def recv_exact(connection, length):

                data = bytearray()

                while len(data) < length:

                    chunk = connection.recv(
                        length - len(data)
                    )

                    if not chunk:
                        raise ConnectionError("WebSocket 连接关闭")

                    data.extend(chunk)

                return bytes(data)

            def do_POST(self):

                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)

                if parsed.path != "/upload":
                    self.send_error(404)
                    return

                if not self.check_token(query):
                    self.send_error(403, "访问令牌无效")
                    return

                filename = safe_filename(
                    query.get("filename", ["received_file"])[0]
                )

                try:
                    file_size = int(
                        self.headers.get("Content-Length", "-1")
                    )

                    if file_size < 0:
                        raise ValueError("文件大小无效")

                    if file_size > MAX_FILE_SIZE:
                        raise ValueError("文件超过 10GB，暂不接收")

                    transfer_server.save_directory.mkdir(
                        parents=True,
                        exist_ok=True
                    )

                    target = unique_path(
                        transfer_server.save_directory,
                        filename
                    )

                    temp_path = target.with_name(
                        target.name + "." + uuid.uuid4().hex + ".part"
                    )

                    received = 0

                    try:
                        with open(temp_path, "wb") as file:

                            while received < file_size:

                                data = self.rfile.read(
                                    min(
                                        BUFFER_SIZE,
                                        file_size - received
                                    )
                                )

                                if not data:
                                    raise ConnectionError("上传中断")

                                file.write(data)
                                received += len(data)

                                transfer_server.signals.upload_progress.emit(
                                    filename,
                                    received,
                                    file_size
                                )

                        os.replace(temp_path, target)

                    except Exception:
                        if temp_path.exists():
                            temp_path.unlink()
                        raise

                    transfer_server.signals.upload_finished.emit(
                        filename,
                        True,
                        f"已保存到：{target}"
                    )

                    self.send_json(200, {
                        "success": True,
                        "message": "上传成功",
                    })

                except Exception as e:

                    transfer_server.signals.upload_finished.emit(
                        filename,
                        False,
                        str(e)
                    )

                    try:
                        self.send_json(400, {
                            "success": False,
                            "message": str(e),
                        })
                    except OSError:
                        pass

        return RequestHandler

    def register_mobile_client(self, client):

        with self.mobile_client_lock:
            old_client = self.mobile_client
            self.mobile_client = client

        if old_client and old_client is not client:
            old_client.close()

    def unregister_mobile_client(self, client):

        with self.mobile_client_lock:
            if self.mobile_client is client:
                self.mobile_client = None

        client.close()

    def has_mobile_client(self):

        with self.mobile_client_lock:
            return (
                    self.mobile_client is not None
                    and not self.mobile_client.closed
            )

    def set_shared_files(self, files):

        with self.lock:
            self.shared_files = dict(files)

    def start_transfer(self):
        """电脑端主动向手机发送全部共享文件"""

        if not self.has_mobile_client():
            return False, "手机尚未连接，请先使用手机扫码打开页面"

        with self.transfer_lock:

            if self.transfer_running:
                return False, "文件正在传输中，请勿重复操作"

            self.transfer_running = True

        with self.lock:
            files = list(self.shared_files.items())

        if not files:
            with self.transfer_lock:
                self.transfer_running = False

            return False, "请先添加要发送的文件"

        thread = threading.Thread(
            target=self.send_files_to_mobile,
            args=(files,),
            daemon=True
        )

        thread.start()

        return True, "已开始向手机发送文件"

    def send_files_to_mobile(self, files):
        """逐个文件发送，手机端接收后暂存在网页内存中"""

        success_count = 0
        failed_count = 0

        try:

            with self.mobile_client_lock:
                client = self.mobile_client

            if client is None or client.closed:
                raise ConnectionError("手机连接已断开")

            for file_id, file_path in files:

                try:

                    if client.closed:
                        raise ConnectionError("手机连接已断开")

                    if not file_path.is_file():
                        raise FileNotFoundError("文件不存在")

                    file_size = file_path.stat().st_size

                    client.send_text({
                        "type": "file_start",
                        "id": file_id,
                        "name": file_path.name,
                        "size": file_size,
                    })

                    sent = 0

                    self.signals.send_progress.emit(
                        file_id,
                        0,
                        file_size
                    )

                    with open(file_path, "rb") as file:

                        while True:

                            if client.closed:
                                raise ConnectionError("手机连接已断开")

                            data = file.read(BUFFER_SIZE)

                            if not data:
                                break

                            client.send_binary(data)

                            sent += len(data)

                            self.signals.send_progress.emit(
                                file_id,
                                sent,
                                file_size
                            )

                    client.send_text({
                        "type": "file_end",
                        "id": file_id,
                    })

                    self.signals.send_finished.emit(
                        file_id,
                        True,
                        "发送完成"
                    )

                    success_count += 1

                except Exception as e:

                    self.signals.send_finished.emit(
                        file_id,
                        False,
                        str(e)
                    )

                    failed_count += 1

                    if client.closed:
                        break

            client.send_text({
                "type": "transfer_end",
                "success": success_count,
                "failed": failed_count,
            })

            message = (
                f"传输结束：成功 {success_count} 个，"
                f"失败 {failed_count} 个"
            )

            self.signals.transfer_finished.emit(
                failed_count == 0,
                message
            )

        except Exception as e:

            self.signals.transfer_finished.emit(
                False,
                f"传输失败：{e}"
            )

        finally:

            with self.transfer_lock:
                self.transfer_running = False

    def stop(self):

        with self.mobile_client_lock:
            client = self.mobile_client
            self.mobile_client = None

        if client:
            client.close()

        if self.http_server:
            self.http_server.shutdown()
            self.http_server.server_close()
            self.http_server = None

        if self.server_thread:
            self.server_thread.join(timeout=2)
            self.server_thread = None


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
            background: #f5f7fb;
            color: #263445;
            font-family: -apple-system, BlinkMacSystemFont,
                         "Segoe UI", "Microsoft YaHei", sans-serif;
        }

        .container {
            max-width: 600px;
            margin: 0 auto;
        }

        .header {
            margin-bottom: 22px;
        }

        .header h2 {
            margin: 0 0 8px;
            font-size: 23px;
        }

        .header p {
            margin: 0;
            color: #94a3b8;
            font-size: 13px;
        }

        .card {
            background: white;
            border: 1px solid #e8edf3;
            border-radius: 12px;
            padding: 18px;
            margin-bottom: 16px;
        }

        .card-title {
            font-size: 16px;
            font-weight: bold;
            margin-bottom: 15px;
        }

        .upload-button {
            display: block;
            width: 100%;
            padding: 14px;
            text-align: center;
            background: #2563eb;
            color: white;
            border-radius: 8px;
            font-size: 15px;
            font-weight: bold;
            cursor: pointer;
        }

        .upload-button:active {
            background: #1d4ed8;
        }

        input[type=file] {
            display: none;
        }

        .progress {
            width: 100%;
            height: 9px;
            margin-top: 14px;
            background: #e8edf3;
            border-radius: 10px;
            overflow: hidden;
            display: none;
        }

        .progress-inner {
            height: 100%;
            width: 0;
            background: #2563eb;
            transition: width .15s;
        }

        .status {
            margin-top: 10px;
            color: #64748b;
            font-size: 13px;
            word-break: break-all;
        }

        .file-item {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 13px 0;
            border-bottom: 1px solid #f1f5f9;
        }

        .file-item:last-child {
            border-bottom: none;
        }

        .file-icon {
            width: 42px;
            height: 42px;
            flex-shrink: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            background: #eff6ff;
            border-radius: 9px;
            font-size: 21px;
        }

        .file-info {
            flex: 1;
            min-width: 0;
        }

        .file-name {
            font-size: 14px;
            font-weight: 500;
            word-break: break-all;
        }

        .file-size {
            margin-top: 5px;
            color: #94a3b8;
            font-size: 12px;
        }

        .download {
            flex-shrink: 0;
            padding: 8px 12px;
            color: white;
            background: #2563eb;
            border-radius: 6px;
            text-decoration: none;
            font-size: 13px;
        }

        .empty {
            padding: 24px 0;
            color: #94a3b8;
            text-align: center;
            font-size: 13px;
        }

        .refresh {
            float: right;
            border: none;
            background: #eff6ff;
            color: #2563eb;
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 12px;
        }

        .tip {
            color: #94a3b8;
            font-size: 12px;
            line-height: 1.7;
            margin-top: 14px;
        }

        .connection-status {
            display: flex;
            align-items: center;
            gap: 7px;
            margin: -5px 0 14px;
            color: #94a3b8;
            font-size: 12px;
        }

        .connection-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #94a3b8;
        }

        .connection-dot.connected {
            background: #16a34a;
        }

        .received-status {
            color: #16a34a;
            font-size: 12px;
            margin-top: 5px;
        }

        .received-progress {
            width: 100%;
            height: 5px;
            margin-top: 8px;
            background: #e8edf3;
            border-radius: 10px;
            overflow: hidden;
        }

        .received-progress-inner {
            height: 100%;
            width: 0;
            background: #2563eb;
        }
    </style>
</head>

<body>

<div class="container">

    <div class="header">
        <h2>局域网文件传输</h2>
        <p>手机与电脑之间，轻松传输文件</p>
    </div>

    <div class="connection-status">
        <span class="connection-dot" id="connectionDot"></span>
        <span id="connectionStatus">正在连接电脑...</span>
    </div>

    <div class="card">

        <div class="card-title">手机发送到电脑</div>

        <label class="upload-button" for="fileInput">
            ＋ 选择手机文件
        </label>

        <input id="fileInput" type="file" multiple>

        <div class="progress" id="progress">
            <div class="progress-inner" id="progressInner"></div>
        </div>

        <div class="status" id="uploadStatus">
            选择文件后即可上传到电脑
        </div>

        <div class="tip">
            支持选择多个文件。上传完成后，文件会保存到电脑设置的接收目录。
        </div>

    </div>

    <div class="card">

        <div class="card-title">电脑发送到手机</div>

        <div style="font-size:14px;font-weight:500;margin-bottom:8px;">
            已接收文件
        </div>

        <div id="receivedList">
            <div class="empty">等待电脑发送文件</div>
        </div>

        <div class="tip" style="margin-bottom:20px;">
            电脑点击「开始传输」后，文件会自动传输到此页面并显示。
        </div>

        <div style="border-top:1px solid #f1f5f9;padding-top:16px;">

            <div class="card-title">
                电脑共享文件
                <button class="refresh" onclick="loadFiles()">刷新</button>
            </div>

            <div id="fileList">
                <div class="empty">正在加载文件...</div>
            </div>

            <div class="tip">
                点击文件右侧的下载按钮，即可将电脑共享文件下载到手机。
            </div>

        </div>

    </div>

</div>

<script>
const TOKEN = __TOKEN__;

const fileInput = document.getElementById("fileInput");
const progress = document.getElementById("progress");
const progressInner = document.getElementById("progressInner");
const uploadStatus = document.getElementById("uploadStatus");
const fileList = document.getElementById("fileList");
const receivedList = document.getElementById("receivedList");

const connectionDot = document.getElementById("connectionDot");
const connectionStatus = document.getElementById("connectionStatus");

let websocket = null;
let currentFile = null;

const receivedFiles = [];

function formatSize(size) {
    const units = ["B", "KB", "MB", "GB", "TB"];

    for (const unit of units) {
        if (size < 1024) {
            return size.toFixed(1) + " " + unit;
        }

        size /= 1024;
    }

    return size.toFixed(1) + " TB";
}


// 建立电脑与手机之间的接收连接
function connectReceiver() {

    if (
        websocket &&
        (
            websocket.readyState === WebSocket.CONNECTING ||
            websocket.readyState === WebSocket.OPEN
        )
    ) {
        return;
    }

    const protocol =
        location.protocol === "https:" ? "wss:" : "ws:";

    const url =
        protocol + "//" + location.host +
        "/ws?token=" + encodeURIComponent(TOKEN);

    websocket = new WebSocket(url);

    websocket.binaryType = "blob";

    websocket.onopen = function() {

        connectionDot.classList.add("connected");
        connectionStatus.textContent = "已连接电脑，等待接收文件";
    };

    websocket.onmessage = function(event) {

        if (typeof event.data === "string") {

            let message;

            try {
                message = JSON.parse(event.data);
            } catch (e) {
                return;
            }

            handleServerMessage(message);

        } else {

            if (currentFile) {
                currentFile.chunks.push(event.data);
                currentFile.received += event.data.size;
                updateReceivedProgress();
            }
        }
    };

    websocket.onerror = function() {

        connectionDot.classList.remove("connected");
        connectionStatus.textContent = "连接异常，正在重连...";
    };

    websocket.onclose = function() {

        connectionDot.classList.remove("connected");
        connectionStatus.textContent = "连接断开，正在重连...";

        setTimeout(connectReceiver, 3000);
    };
}


// 处理电脑发来的控制消息
function handleServerMessage(message) {

    if (message.type === "file_start") {

        currentFile = {
            id: message.id,
            name: message.name,
            size: message.size,
            received: 0,
            chunks: []
        };

        connectionStatus.textContent =
            "正在接收：" + message.name;

        showReceivingFile();

        return;
    }

    if (message.type === "file_end") {

        if (!currentFile) {
            return;
        }

        const blob = new Blob(currentFile.chunks);

        receivedFiles.push({
            id: currentFile.id,
            name: currentFile.name,
            size: currentFile.size,
            blob: blob
        });

        renderReceivedFiles();

        currentFile = null;

        return;
    }

    if (message.type === "transfer_end") {

        connectionStatus.textContent =
            "传输完成：成功 " + message.success +
            " 个，失败 " + message.failed + " 个";

        return;
    }
}


// 显示正在接收的文件
function showReceivingFile() {

    if (!currentFile) {
        return;
    }

    let item = document.getElementById(
        "receiving-" + currentFile.id
    );

    if (!item) {

        item = document.createElement("div");
        item.className = "file-item";
        item.id = "receiving-" + currentFile.id;

        const icon = document.createElement("div");
        icon.className = "file-icon";
        icon.textContent = "📄";

        const info = document.createElement("div");
        info.className = "file-info";

        const name = document.createElement("div");
        name.className = "file-name";
        name.textContent = currentFile.name;

        const size = document.createElement("div");
        size.className = "file-size";
        size.textContent = "正在接收...";

        const bar = document.createElement("div");
        bar.className = "received-progress";

        const inner = document.createElement("div");
        inner.className = "received-progress-inner";
        inner.id = "receive-progress-" + currentFile.id;

        bar.appendChild(inner);

        info.appendChild(name);
        info.appendChild(size);
        info.appendChild(bar);

        item.appendChild(icon);
        item.appendChild(info);

        if (
            receivedList.children.length === 1 &&
            receivedList.querySelector(".empty")
        ) {
            receivedList.innerHTML = "";
        }

        receivedList.appendChild(item);
    }
}


// 更新手机接收进度
function updateReceivedProgress() {

    if (!currentFile) {
        return;
    }

    const inner = document.getElementById(
        "receive-progress-" + currentFile.id
    );

    if (inner) {

        const percent = currentFile.size
            ? Math.floor(
                currentFile.received * 100 / currentFile.size
            )
            : 100;

        inner.style.width = percent + "%";
    }
}


// 渲染已经接收完成的文件
function renderReceivedFiles() {

    if (receivedFiles.length === 0) {
        return;
    }

    receivedFiles.forEach(file => {

        const oldItem = document.getElementById(
            "receiving-" + file.id
        );

        if (oldItem) {

            const info = oldItem.querySelector(".file-info");

            info.innerHTML = "";

            const name = document.createElement("div");
            name.className = "file-name";
            name.textContent = file.name;

            const size = document.createElement("div");
            size.className = "file-size";
            size.textContent = formatSize(file.size);

            const status = document.createElement("div");
            status.className = "received-status";
            status.textContent = "已接收";

            info.appendChild(name);
            info.appendChild(size);
            info.appendChild(status);

        } else {

            const exists = document.getElementById(
                "received-" + file.id
            );

            if (exists) {
                return;
            }

            const item = document.createElement("div");
            item.className = "file-item";
            item.id = "received-" + file.id;

            const icon = document.createElement("div");
            icon.className = "file-icon";
            icon.textContent = "📄";

            const info = document.createElement("div");
            info.className = "file-info";

            const name = document.createElement("div");
            name.className = "file-name";
            name.textContent = file.name;

            const size = document.createElement("div");
            size.className = "file-size";
            size.textContent = formatSize(file.size);

            const status = document.createElement("div");
            status.className = "received-status";
            status.textContent = "已接收";

            info.appendChild(name);
            info.appendChild(size);
            info.appendChild(status);

            item.appendChild(icon);
            item.appendChild(info);

            receivedList.appendChild(item);
        }
    });
}


// 手机上传文件到电脑
fileInput.addEventListener("change", async function() {

    const files = Array.from(fileInput.files);

    if (files.length === 0) {
        return;
    }

    for (let i = 0; i < files.length; i++) {

        const file = files[i];

        progress.style.display = "block";
        progressInner.style.width = "0%";

        uploadStatus.textContent =
            "正在上传：" + file.name;

        try {
            await uploadFile(file);

        } catch (error) {

            uploadStatus.textContent =
                file.name + " 上传失败：" + error.message;

            break;
        }
    }

    fileInput.value = "";
    loadFiles();
});


function uploadFile(file) {

    return new Promise((resolve, reject) => {

        const xhr = new XMLHttpRequest();

        const url =
            "/upload?token=" + encodeURIComponent(TOKEN) +
            "&filename=" + encodeURIComponent(file.name);

        xhr.open("POST", url, true);

        xhr.upload.onprogress = function(event) {

            if (event.lengthComputable) {

                const percent =
                    Math.floor(event.loaded * 100 / event.total);

                progressInner.style.width = percent + "%";

                uploadStatus.textContent =
                    "正在上传：" + file.name +
                    "  " + formatSize(event.loaded) +
                    " / " + formatSize(event.total);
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

            if (
                xhr.status >= 200 &&
                xhr.status < 300 &&
                result.success
            ) {

                progressInner.style.width = "100%";

                uploadStatus.textContent =
                    file.name + " 上传成功";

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


// 原有电脑共享文件列表及下载按钮
async function loadFiles() {

    try {

        const response = await fetch(
            "/api/files?token=" + encodeURIComponent(TOKEN),
            { cache: "no-store" }
        );

        if (!response.ok) {
            throw new Error("获取文件列表失败");
        }

        const files = await response.json();

        fileList.innerHTML = "";

        if (files.length === 0) {

            fileList.innerHTML =
                '<div class="empty">电脑暂未添加共享文件</div>';

            return;
        }

        files.forEach(file => {

            const item = document.createElement("div");
            item.className = "file-item";

            const icon = document.createElement("div");
            icon.className = "file-icon";
            icon.textContent = "📄";

            const info = document.createElement("div");
            info.className = "file-info";

            const name = document.createElement("div");
            name.className = "file-name";
            name.textContent = file.name;

            const size = document.createElement("div");
            size.className = "file-size";
            size.textContent = formatSize(file.size);

            info.appendChild(name);
            info.appendChild(size);

            const link = document.createElement("a");
            link.className = "download";
            link.textContent = "下载";

            link.href =
                "/download/" + encodeURIComponent(file.id) +
                "?token=" + encodeURIComponent(TOKEN);

            item.appendChild(icon);
            item.appendChild(info);
            item.appendChild(link);

            fileList.appendChild(item);
        });

    } catch (error) {

        fileList.innerHTML =
            '<div class="empty">文件列表加载失败，请刷新重试</div>';
    }
}


connectReceiver();
loadFiles();

setInterval(loadFiles, 10000);
</script>

</body>
</html>
"""


class SharedFileCard(QFrame):
    """单个共享文件网格卡片"""

    clicked = Signal(str)

    def __init__(self, file_id: str, file_name: str, size_text: str, parent=None):
        super().__init__(parent)
        self.file_id = file_id
        self.selected = False

        self.setObjectName("sharedFileCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFixedHeight(GRID_ROW_HEIGHT)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 7)
        layout.setSpacing(4)

        # 第一行：文件名置于左上顶部
        self.name_label = QLabel(f"📄  {file_name}")
        self.name_label.setToolTip(file_name)
        self.name_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.name_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.name_label.setStyleSheet("""
            QLabel {
                border: none;
                background: transparent;
                font-size: 13px;
                font-weight: 500;
                color: #334155;
                padding-top: 0px;
                margin-top: 0px;
            }
        """)
        layout.addWidget(self.name_label)
        layout.addStretch(1)

        # 第二行：文件大小（带图标）与进度条按 50% : 50% 比例设置
        bottom_layout = QHBoxLayout()
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(8)

        size_box = QWidget()
        size_box.setStyleSheet("background: transparent; border: none;")
        size_box.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

        size_layout = QHBoxLayout(size_box)
        size_layout.setContentsMargins(0, 0, 0, 0)
        size_layout.setSpacing(4)

        size_icon = QLabel("📦")
        size_icon.setStyleSheet("""
            QLabel {
                border: none;
                background: transparent;
                font-size: 11px;
                color: #64748b;
            }
        """)
        size_icon.setFixedWidth(16)

        self.size_label = QLabel(size_text)
        self.size_label.setToolTip(size_text)
        self.size_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.size_label.setStyleSheet("""
            QLabel {
                border: none;
                background: transparent;
                font-size: 12px;
                color: #64748b;
            }
        """)

        size_layout.addWidget(size_icon)
        size_layout.addWidget(self.size_label, 1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setFixedHeight(12)
        self.progress_bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                height: 12px;
                min-height: 12px;
                max-height: 12px;
                border: none;
                border-radius: 6px;
                background-color: #e8edf3;
                text-align: center;
                font-size: 9px;
                color: #475569;
            }

            QProgressBar::chunk {
                border: none;
                border-radius: 6px;
                background-color: #cbd5e1;
            }
        """)

        bottom_layout.addWidget(size_box, 1)
        bottom_layout.addWidget(self.progress_bar, 1)

        layout.addLayout(bottom_layout)
        self.update_style()

    def set_selected(self, selected: bool):
        self.selected = selected
        self.update_style()

    def update_style(self):
        if self.selected:
            self.setStyleSheet("""
                QFrame#sharedFileCard {
                    background-color: #eff6ff;
                    border: 1px solid #2563eb;
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame#sharedFileCard {
                    background-color: #ffffff;
                    border: 1px solid #e2e8f0;
                    border-radius: 8px;
                }
                QFrame#sharedFileCard:hover {
                    border-color: #93c5fd;
                    background-color: #f8fafc;
                }
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.file_id)
        super().mousePressEvent(event)


class FileTransferPage(QWidget):

    def __init__(self):
        super().__init__()

        self.progress_label = None
        self.start_button = None
        self.send_button = None
        self.qr_label = None
        self.scroll_area = None
        self.grid_container = None
        self.grid_layout = None
        self.result_label = None
        self.progress_bar = None
        self.directory_input = None
        self.copy_button = None
        self.address_input = None
        self.stop_button = None
        self.server_status = None

        self.save_directory = str(Path.home() / "Downloads")

        self.shared_files = {}
        self.selected_file_id = None
        self.file_cards = {}
        self.transfer_server = None

        self.progress_widgets = {}
        self.transfer_progress = {}

        self.setup_ui()

    def setup_ui(self):

        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                color: #263445;
                font-family: "Microsoft YaHei";
            }

            QFrame#card {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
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
                border: none;
                border-radius: 6px;
                padding: 9px 16px;
                background-color: #f1f5f9;
                color: #334155;
                font-size: 13px;
                text-align: center;
            }

            QPushButton:hover {
                background-color: #e2e8f0;
            }

            QPushButton#primary {
                background-color: #2563eb;
                color: white;
            }

            QPushButton#primary:hover {
                background-color: #1d4ed8;
            }

            QPushButton#danger {
                background-color: #fef2f2;
                color: #dc2626;
            }

            QLineEdit {
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 8px;
                background-color: white;
            }

            QProgressBar {
                height: 9px;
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

        # 手机访问区域
        access_card = QFrame()
        access_card.setObjectName("card")

        access_layout = QHBoxLayout(access_card)
        access_layout.setContentsMargins(18, 16, 18, 16)
        access_layout.setSpacing(18)

        # 左侧二维码：保持正方形
        qr_layout = QVBoxLayout()
        qr_layout.setContentsMargins(0, 0, 0, 0)

        self.qr_label = QLabel("启动服务后生成二维码")
        self.qr_label.setFixedSize(150, 150)
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setStyleSheet("""
            background-color: #f8fafc;
            border: 1px dashed #cbd5e1;
            border-radius: 8px;
            color: #94a3b8;
        """)

        qr_layout.addWidget(self.qr_label)

        access_layout.addLayout(qr_layout)

        # 右侧内容：高度与二维码一致，间距均匀分配
        address_layout = QVBoxLayout()
        address_layout.setContentsMargins(0, 0, 0, 0)
        address_layout.setSpacing(0)

        access_title = QLabel("手机扫码访问")
        access_title.setStyleSheet(
            "font-size: 15px; font-weight: bold;"
        )

        self.server_status = QLabel("服务尚未启动")
        self.server_status.setStyleSheet("color: #94a3b8;")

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
        self.copy_button.clicked.connect(self.copy_address)

        address_button_layout.addWidget(self.start_button)
        address_button_layout.addWidget(self.stop_button)
        address_button_layout.addWidget(self.copy_button)

        address_layout.addWidget(access_title)
        address_layout.addStretch(1)

        address_layout.addWidget(self.server_status)
        address_layout.addStretch(1)

        address_layout.addWidget(self.address_input)
        address_layout.addStretch(1)

        address_layout.addLayout(address_button_layout)

        access_layout.addLayout(address_layout, 1)

        main_layout.addWidget(access_card)

        # 电脑共享文件区域
        shared_card = QFrame()
        shared_card.setObjectName("card")
        shared_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        shared_layout = QVBoxLayout(shared_card)
        shared_layout.setContentsMargins(18, 16, 18, 16)
        shared_layout.setSpacing(10)

        shared_title_layout = QHBoxLayout()

        shared_title = QLabel("电脑共享文件")
        shared_title.setStyleSheet(
            "font-size: 15px; font-weight: bold;"
        )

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

        # 三列网格容器 + 滑动区域（可见三行，超出允许垂直滑动）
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

        # 直接设置竖向滚动条样式，确保滑块圆角生效
        self.scroll_area.verticalScrollBar().setStyleSheet("""
            QScrollBar:vertical {
                width: 10px;
                margin: 6px 0px;
                background: transparent;
                border: none;
            }

            QScrollBar::groove:vertical {
                background: transparent;
                border: none;
            }

            QScrollBar::handle:vertical {
                background: #94a3b8;
                border: none;
                border-radius: 5px;
                min-height: 36px;
            }

            QScrollBar::handle:vertical:hover {
                background: #64748b;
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

        # 接收目录
        directory_card = QFrame()
        directory_card.setObjectName("card")

        directory_layout = QVBoxLayout(directory_card)
        directory_layout.setContentsMargins(18, 16, 18, 16)
        directory_layout.setSpacing(10)

        directory_title = QLabel("手机文件接收目录")
        directory_title.setStyleSheet(
            "font-size: 15px; font-weight: bold;"
        )

        path_layout = QHBoxLayout()

        self.directory_input = QLineEdit(self.save_directory)
        self.directory_input.setReadOnly(True)

        directory_button = QPushButton("选择目录")
        directory_button.clicked.connect(
            self.select_save_directory
        )

        view_directory_button = QPushButton("查看文件")
        view_directory_button.clicked.connect(
            self.open_save_directory
        )

        path_layout.addWidget(self.directory_input)
        path_layout.addWidget(directory_button)
        path_layout.addWidget(view_directory_button)

        directory_layout.addWidget(directory_title)
        directory_layout.addLayout(path_layout)

        main_layout.addWidget(directory_card)

        # 传输进度
        progress_card = QFrame()
        progress_card.setObjectName("card")

        progress_layout = QVBoxLayout(progress_card)
        progress_layout.setContentsMargins(18, 16, 18, 16)
        progress_layout.setSpacing(10)

        progress_title = QLabel("传输状态")
        progress_title.setStyleSheet(
            "font-size: 15px; font-weight: bold;"
        )

        self.progress_label = QLabel("等待传输")
        self.progress_label.setStyleSheet("color: #64748b;")

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        self.result_label = QLabel("")
        self.result_label.setStyleSheet("color: #64748b;")

        progress_layout.addWidget(progress_title)
        progress_layout.addWidget(self.progress_label)
        progress_layout.addWidget(self.progress_bar)
        progress_layout.addWidget(self.result_label)

        main_layout.addWidget(progress_card)

    # 出现垂直滚动条时在滚动条左侧增加间距，无滚动条时不占额外宽度
    def update_scrollbar_spacing(self, _min_val: int, max_val: int):

        if not self.grid_layout:
            return

        right_spacing = 10 if max_val > 0 else 0
        self.grid_layout.setContentsMargins(0, 0, right_spacing, 0)

    # 启动 HTTP 服务
    def start_server(self):

        if self.transfer_server:
            return

        try:
            server = FileTransferServer(self.save_directory)

            server.set_shared_files(self.shared_files)

            server.signals.upload_progress.connect(
                self.update_upload_progress
            )

            server.signals.upload_finished.connect(
                self.handle_upload_finished
            )

            server.signals.send_progress.connect(
                self.update_send_progress
            )

            server.signals.send_finished.connect(
                self.handle_send_finished
            )

            server.signals.transfer_finished.connect(
                self.handle_transfer_finished
            )

            server.start()

            self.transfer_server = server

            self.address_input.setText(server.address)

            self.server_status.setText(
                f"服务运行中 · {server.local_ip}:{TRANSFER_PORT}"
            )

            self.server_status.setStyleSheet("color: #16a34a;")

            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(True)
            self.send_button.setEnabled(True)

            self.generate_qr_code(server.address)

        except Exception as e:

            self.transfer_server = None

            QMessageBox.warning(
                self,
                "启动失败",
                f"无法启动文件传输服务：\n{e}"
            )

    # 停止 HTTP 服务
    def stop_server(self):

        if not self.transfer_server:
            return

        self.transfer_server.stop()
        self.transfer_server = None

        self.address_input.clear()

        self.server_status.setText("服务已停止")
        self.server_status.setStyleSheet("color: #94a3b8;")

        self.qr_label.clear()
        self.qr_label.setText("服务已停止")

        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.send_button.setEnabled(False)

        self.progress_label.setText("等待传输")

        for file_id in self.transfer_progress:
            self.transfer_progress[file_id] = {
                "current": 0,
                "total": 0,
                "status": "waiting"
            }

        self.refresh_shared_list()

    # 生成二维码
    def generate_qr_code(self, address):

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
                    140,
                    140,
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

    # 复制访问地址
    def copy_address(self):

        address = self.address_input.text().strip()

        if not address:
            QMessageBox.information(
                self,
                "提示",
                "请先启动传输服务"
            )
            return

        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(address)

        self.result_label.setText("手机访问地址已复制")

    # 添加电脑共享文件
    def add_shared_files(self):

        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择要共享给手机的文件",
            "",
            "所有文件 (*.*)"
        )

        if not files:
            return

        for file in files:

            path = Path(file).resolve()

            if not path.is_file():
                continue

            if any(
                    existing == path
                    for existing in self.shared_files.values()
            ):
                continue

            file_id = uuid.uuid4().hex
            self.shared_files[file_id] = path

            self.transfer_progress[file_id] = {
                "current": 0,
                "total": 0,
                "status": "waiting"
            }

        self.refresh_shared_list()
        self.update_server_shared_files()

    # 选中单个文件卡片
    def on_file_card_clicked(self, file_id: str):

        self.selected_file_id = file_id

        for cid, card in self.file_cards.items():
            card.set_selected(cid == file_id)

    # 移除共享文件
    def remove_shared_file(self):

        if not self.selected_file_id or self.selected_file_id not in self.shared_files:
            QMessageBox.information(
                self,
                "提示",
                "请先选择要移除的文件"
            )
            return

        file_id = self.selected_file_id

        self.shared_files.pop(file_id, None)
        self.transfer_progress.pop(file_id, None)
        self.selected_file_id = None

        self.refresh_shared_list()
        self.update_server_shared_files()

    # 更新电脑共享文件网格（支持超出三行滑动）
    def refresh_shared_list(self):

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
                file_size = path.stat().st_size
                size_text = format_size(file_size)

            except OSError:
                size_text = "文件不可用"

            card = SharedFileCard(
                file_id,
                path.name,
                size_text,
                self.grid_container
            )
            card.set_selected(file_id == self.selected_file_id)
            card.clicked.connect(self.on_file_card_clicked)

            self.grid_layout.addWidget(card, row, col)
            self.file_cards[file_id] = card
            self.progress_widgets[file_id] = card.progress_bar

            if file_id in self.transfer_progress:
                self.apply_progress_state(file_id)

    # 更新单个文件的进度条状态
    def apply_progress_state(self, file_id):

        progress_bar = self.progress_widgets.get(file_id)

        if not progress_bar:
            return

        state = self.transfer_progress.get(file_id)

        if not state:
            return

        current = state["current"]
        total = state["total"]
        status = state["status"]

        percent = (
            int(current * 100 / total)
            if total > 0 else 0
        )

        progress_bar.setValue(percent)

        if status == "success":

            progress_bar.setValue(100)

            progress_bar.setStyleSheet("""
                QProgressBar {
                    height: 12px;
                    min-height: 12px;
                    max-height: 12px;
                    border: none;
                    border-radius: 6px;
                    background-color: #e8edf3;
                    text-align: center;
                    font-size: 9px;
                    color: #ffffff;
                }

                QProgressBar::chunk {
                    border: none;
                    border-radius: 6px;
                    background-color: #16a34a;
                }
            """)

        elif status == "failed":

            progress_bar.setStyleSheet("""
                QProgressBar {
                    height: 12px;
                    min-height: 12px;
                    max-height: 12px;
                    border: none;
                    border-radius: 6px;
                    background-color: #e8edf3;
                    text-align: center;
                    font-size: 9px;
                    color: #475569;
                }

                QProgressBar::chunk {
                    border: none;
                    border-radius: 6px;
                    background-color: #dc2626;
                }
            """)

        elif status == "sending":

            progress_bar.setStyleSheet("""
                QProgressBar {
                    height: 12px;
                    min-height: 12px;
                    max-height: 12px;
                    border: none;
                    border-radius: 6px;
                    background-color: #e8edf3;
                    text-align: center;
                    font-size: 9px;
                    color: #475569;
                }

                QProgressBar::chunk {
                    border: none;
                    border-radius: 6px;
                    background-color: #2563eb;
                }
            """)

        else:

            progress_bar.setStyleSheet("""
                QProgressBar {
                    height: 12px;
                    min-height: 12px;
                    max-height: 12px;
                    border: none;
                    border-radius: 6px;
                    background-color: #e8edf3;
                    text-align: center;
                    font-size: 9px;
                    color: #475569;
                }

                QProgressBar::chunk {
                    border: none;
                    border-radius: 6px;
                    background-color: #cbd5e1;
                }
            """)

    # 同步共享文件到 HTTP 服务
    def update_server_shared_files(self):

        if self.transfer_server:
            self.transfer_server.set_shared_files(
                self.shared_files
            )

    # 电脑端开始发送文件
    def start_transfer(self):

        if not self.transfer_server:
            QMessageBox.information(
                self,
                "提示",
                "请先启动传输服务"
            )
            return

        if not self.shared_files:
            QMessageBox.information(
                self,
                "提示",
                "请先添加文件"
            )
            return

        success, message = self.transfer_server.start_transfer()

        if not success:
            QMessageBox.information(
                self,
                "无法开始传输",
                message
            )
            return

        for file_id in self.shared_files:
            self.transfer_progress[file_id] = {
                "current": 0,
                "total": 0,
                "status": "sending"
            }

            self.apply_progress_state(file_id)

        self.progress_label.setText("正在向手机发送文件...")
        self.result_label.setText(message)

        self.send_button.setEnabled(False)

    # 更新电脑发送进度
    def update_send_progress(self, file_id, current, total):

        if file_id not in self.shared_files:
            return

        self.transfer_progress[file_id] = {
            "current": current,
            "total": total,
            "status": "sending"
        }

        self.apply_progress_state(file_id)

        path = self.shared_files[file_id]

        percent = (
            int(current * 100 / total)
            if total > 0 else 100
        )

        self.progress_label.setText(
            f"正在发送：{path.name}  "
            f"{percent}%  "
            f"{format_size(current)} / {format_size(total)}"
        )

    # 单个文件发送完成
    def handle_send_finished(self, file_id, success, message):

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

    # 全部文件发送结束
    def handle_transfer_finished(self, success, message):

        self.progress_label.setText(
            "文件发送完成" if success else "文件发送结束"
        )

        self.result_label.setText(message)

        self.send_button.setEnabled(
            self.transfer_server is not None
        )

    # 更新手机上传进度
    def update_upload_progress(self, filename, current, total):

        percent = int(current * 100 / total) if total else 100

        self.progress_bar.setValue(percent)

        self.progress_label.setText(
            f"手机正在上传：{filename}  "
            f"{format_size(current)} / {format_size(total)}"
        )

    # 手机上传完成
    def handle_upload_finished(self, filename, success, message):

        self.result_label.setText(message)

        if success:
            self.progress_bar.setValue(100)
            self.progress_label.setText(
                f"手机上传完成：{filename}"
            )
        else:
            self.progress_label.setText(
                f"手机上传失败：{filename}"
            )

    # 选择手机文件接收目录
    def select_save_directory(self):

        directory = QFileDialog.getExistingDirectory(
            self,
            "选择手机文件接收目录",
            self.save_directory
        )

        if not directory:
            return

        self.save_directory = directory
        self.directory_input.setText(directory)

        if self.transfer_server:
            self.transfer_server.save_directory = Path(directory)

    # 打开手机文件接收目录
    def open_save_directory(self):

        directory = Path(self.save_directory)

        try:
            directory.mkdir(parents=True, exist_ok=True)

            QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(directory.resolve()))
            )

        except OSError as e:
            QMessageBox.warning(
                self,
                "打开失败",
                f"无法打开接收目录：\n{e}"
            )

    # 页面销毁时关闭服务
    def closeEvent(self, event):

        self.stop_server()

        super().closeEvent(event)
