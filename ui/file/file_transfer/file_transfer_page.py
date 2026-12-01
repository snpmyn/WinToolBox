import uuid
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QUrl, QTimer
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
    QProgressBar,
    QLineEdit,
    QSizePolicy,
    QApplication,
)

from file.file_transfer.transfer_server import (
    TRANSFER_PORT,
    FileTransferServer,
    detect_wifi_connected,
    format_size,
    get_local_ip,
    has_reachable_lan_ip,
)
from file.file_transfer.transfer_widgets import (
    GRID_ROW_HEIGHT,
    RoundedProgressBar,
    SharedFileCard,
    TransferNoticeDialog,
)

GRID_COLUMNS = 3
VISIBLE_GRID_ROWS = 3
GRID_COL_SPACING = 12
GRID_ROW_SPACING = 12

NO_MOBILE_HINT_DELAY_MS = 6000
NETWORK_POLL_INTERVAL_MS = 5000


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
                and has_reachable_lan_ip(self.transfer_server.local_ip)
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
        latest_wifi = detect_wifi_connected()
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
        has_lan = has_reachable_lan_ip(ip)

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
            self.wifi_connected = detect_wifi_connected()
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
