import json
import os
import secrets
import socket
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
    QLabel,
    QPushButton,
    QFrame,
    QListWidget,
    QListWidgetItem,
    QFileDialog,
    QMessageBox,
    QProgressBar,
    QLineEdit,
)

TRANSFER_PORT = 8765
BUFFER_SIZE = 1024 * 256
MAX_FILE_SIZE = 10 * 1024 * 1024 * 1024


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

            def log_message(self, format: str, *args: Any) -> None:  # type: ignore[reportShadowedBuiltins]
                # 不在控制台输出 HTTP 访问日志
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
                self.send_header("Content-Length", str(len(content)))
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
                self.send_header("Content-Length", str(len(content)))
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

    def set_shared_files(self, files):

        with self.lock:
            self.shared_files = dict(files)

    def stop(self):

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
    </style>
</head>

<body>

<div class="container">

    <div class="header">
        <h2>局域网文件传输</h2>
        <p>手机与电脑之间，轻松传输文件</p>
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

        <div class="card-title">
            电脑发送到手机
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

<script>
const TOKEN = __TOKEN__;

const fileInput = document.getElementById("fileInput");
const progress = document.getElementById("progress");
const progressInner = document.getElementById("progressInner");
const uploadStatus = document.getElementById("uploadStatus");
const fileList = document.getElementById("fileList");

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

            if (xhr.status >= 200 &&
                xhr.status < 300 &&
                result.success) {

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

loadFiles();

setInterval(loadFiles, 10000);
</script>

</body>
</html>
"""


class FileTransferPage(QWidget):

    def __init__(self):
        super().__init__()

        self.progress_label = None
        self.start_button = None
        self.qr_label = None
        self.shared_list = None
        self.result_label = None
        self.progress_bar = None
        self.directory_input = None
        self.copy_button = None
        self.address_input = None
        self.stop_button = None
        self.server_status = None
        self.save_directory = str(Path.home() / "Downloads")

        self.shared_files = {}
        self.transfer_server = None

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

            QListWidget {
                border: none;
                outline: none;
                background-color: transparent;
                font-size: 13px;
            }

            QListWidget::item {
                padding: 10px;
                border-radius: 6px;
            }

            QListWidget::item:selected {
                background-color: #e8f0fe;
                color: #2563eb;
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

        # 标题
        title_layout = QVBoxLayout()

        title = QLabel("局域网文件传输")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")

        subtitle = QLabel(
            "通过浏览器，在电脑和手机之间快速传输文件"
        )
        subtitle.setStyleSheet("color: #94a3b8;")

        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        main_layout.addLayout(title_layout)

        # 手机访问区域
        access_card = QFrame()
        access_card.setObjectName("card")

        access_layout = QHBoxLayout(access_card)
        access_layout.setContentsMargins(18, 16, 18, 16)
        access_layout.setSpacing(18)

        qr_layout = QVBoxLayout()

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

        address_layout = QVBoxLayout()
        address_layout.setSpacing(10)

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
        address_layout.addWidget(self.server_status)
        address_layout.addWidget(self.address_input)
        address_layout.addLayout(address_button_layout)
        address_layout.addStretch()

        access_layout.addLayout(address_layout, 1)

        main_layout.addWidget(access_card)

        # 电脑共享文件区域
        shared_card = QFrame()
        shared_card.setObjectName("card")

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

        shared_title_layout.addWidget(shared_title)
        shared_title_layout.addStretch()
        shared_title_layout.addWidget(add_button)
        shared_title_layout.addWidget(remove_button)

        shared_layout.addLayout(shared_title_layout)

        self.shared_list = QListWidget()
        self.shared_list.setMinimumHeight(150)

        shared_layout.addWidget(self.shared_list)

        main_layout.addWidget(shared_card)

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

        main_layout.addStretch()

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

            server.start()

            self.transfer_server = server

            self.address_input.setText(server.address)

            self.server_status.setText(
                f"服务运行中 · {server.local_ip}:{TRANSFER_PORT}"
            )

            self.server_status.setStyleSheet("color: #16a34a;")

            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(True)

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

        self.progress_label.setText("等待传输")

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

        self.refresh_shared_list()
        self.update_server_shared_files()

    # 移除共享文件
    def remove_shared_file(self):

        item = self.shared_list.currentItem()

        if not item:
            QMessageBox.information(
                self,
                "提示",
                "请先选择要移除的文件"
            )
            return

        file_id = item.data(Qt.UserRole)

        self.shared_files.pop(file_id, None)

        self.refresh_shared_list()
        self.update_server_shared_files()

    # 更新电脑共享文件列表
    def refresh_shared_list(self):

        self.shared_list.clear()

        for file_id, path in self.shared_files.items():

            try:
                size = format_size(path.stat().st_size)
            except OSError:
                size = "文件不可用"

            item = QListWidgetItem(
                f"📄  {path.name}    {size}"
            )

            item.setData(Qt.UserRole, file_id)

            self.shared_list.addItem(item)

    # 同步共享文件到 HTTP 服务
    def update_server_shared_files(self):

        if self.transfer_server:
            self.transfer_server.set_shared_files(
                self.shared_files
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
