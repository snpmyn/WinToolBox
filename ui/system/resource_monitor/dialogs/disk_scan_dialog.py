import os

import psutil
from PySide6.QtCore import (
    Qt,
    QUrl,
    QPointF,
    QRectF,
    QTimer,
    QEvent
)
from PySide6.QtGui import (
    QDesktopServices,
    QPainter,
    QColor,
    QPen,
    QPainterPath
)
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QFileDialog,
    QProgressBar,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)

from ..managers.disk_scan_manager import DiskScanManager
from ..utils.disk_scan_store import (
    get_root_directory,
    get_directory_children
)
from ..utils.resource_utils import format_bytes

# ============================================================
# 数据角色常量
# ============================================================

PATH_ROLE = Qt.ItemDataRole.UserRole
DIRECTORY_ID_ROLE = Qt.ItemDataRole.UserRole + 1
LOADED_ROLE = Qt.ItemDataRole.UserRole + 2

# ============================================================
# 界面样式表
# ============================================================

DIALOG_STYLESHEET = """
    QDialog {
        background-color: #f8fafc;
        color: #263445;
        font-family: "Microsoft YaHei", "PingFang SC", sans-serif;
    }

    QLabel {
        background: transparent;
        border: none;
    }

    QPushButton {
        min-height: 30px;
        padding: 0 13px;
        border: 1px solid #e2e8f0;
        border-radius: 5px;
        background-color: white;
        color: #475569;
    }

    QPushButton:hover {
        background-color: #eff6ff;
        color: #2563eb;
        border-color: #bfdbfe;
    }

    QPushButton:disabled {
        color: #94a3b8;
        background-color: #f1f5f9;
    }

    QTreeWidget, QTableWidget {
        background-color: white;
        border: 1px solid #e2e8f0;
        border-radius: 6px;
        gridline-color: #f1f5f9;
    }

    QHeaderView::section {
        background-color: #f8fafc;
        color: #475569;
        padding: 8px;
        border: none;
        border-bottom: 1px solid #e2e8f0;
    }

    QTabWidget::pane {
        border: 1px solid #e2e8f0;
        border-radius: 6px;
        background-color: white;
    }

    QTabBar::tab {
        padding: 9px 18px;
        color: #64748b;
        background-color: transparent;
    }

    QTabBar::tab:selected {
        color: #2563eb;
        font-weight: bold;
    }

    QComboBox {
        min-height: 30px;
        padding: 0 28px 0 8px;
        background-color: white;
        border: 1px solid #e2e8f0;
        border-radius: 5px;
    }

    QComboBox::drop-down {
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 28px;
        border: none;
        background: transparent;
    }

    QComboBox::down-arrow {
        image: none;
        width: 0px;
        height: 0px;
    }
"""

PRIMARY_BUTTON_STYLESHEET = """
    QPushButton {
        background-color: #2563eb;
        color: white;
        border: none;
        font-weight: bold;
    }

    QPushButton:hover {
        background-color: #1d4ed8;
    }

    QPushButton:disabled {
        background-color: #93c5fd;
        color: #eff6ff;
    }
"""

SECONDARY_TEXT_STYLESHEET = "color: #64748b; font-size: 12px;"


# ============================================================
# 辅助函数
# ============================================================

def _make_placeholder_item():
    """创建用于显示展开箭头的占位子节点。"""
    return QTreeWidgetItem(["", "", ""])


def create_tree_item(node, root_size):
    """根据目录节点数据创建目录树节点。"""
    size = int(node.get("size") or 0)
    root_size = int(root_size or 0)
    percent = (size / root_size * 100) if root_size > 0 else 0.0

    item = QTreeWidgetItem([
        node["name"],
        format_bytes(size),
        f"{percent:.1f}%"
    ])

    item.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
    item.setTextAlignment(2, Qt.AlignmentFlag.AlignCenter)

    item.setData(0, PATH_ROLE, node["path"])
    item.setData(0, DIRECTORY_ID_ROLE, node["id"])
    item.setData(0, LOADED_ROLE, False)
    item.setToolTip(0, node["path"])

    if node.get("has_children", False):
        item.addChild(_make_placeholder_item())

    return item


def open_tree_item(item):
    """双击打开目录。"""
    path = item.data(0, PATH_ROLE)
    if path and os.path.isdir(path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def open_file_item(item):
    """双击打开文件所在目录。"""
    path = item.data(0, PATH_ROLE)
    if not path:
        return

    folder = os.path.dirname(path)
    if folder and os.path.isdir(folder):
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))


# ============================================================
# 自定义圆角进度条
# ============================================================

class RoundedProgressBar(QProgressBar):
    """自定义圆角进度条，支持圆角忙碌动画。"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedHeight(8)
        self.setTextVisible(False)

        self.chunk_width_ratio = 0.3
        self.chunk_x = 0.0
        self.chunk_speed = 3.0

        self.animation_timer = QTimer(self)
        self.animation_timer.setInterval(16)
        self.animation_timer.timeout.connect(self.update_animation)

    def setRange(self, minimum, maximum):
        super().setRange(minimum, maximum)

        # 0, 0 表示忙碌模式
        if minimum == 0 and maximum == 0:
            self.chunk_x = -self.width() * self.chunk_width_ratio
            if not self.animation_timer.isActive():
                self.animation_timer.start()
        else:
            self.stop_animation()
            self.chunk_x = 0.0

        self.update()

    def stop_animation(self):
        if self.animation_timer.isActive():
            self.animation_timer.stop()

    def update_animation(self):
        chunk_width = self.width() * self.chunk_width_ratio
        self.chunk_x += self.chunk_speed

        # 从左向右流动，到达右侧后重新从左侧开始
        if self.chunk_x > self.width():
            self.chunk_x = -chunk_width

        self.update()

    def hideEvent(self, event):
        self.stop_animation()
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2

        # 绘制灰色圆角轨道
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#e2e8f0"))
        painter.drawRoundedRect(rect, radius, radius)

        # 创建圆角裁剪区域
        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, radius, radius)
        painter.setClipPath(clip_path)

        if self.minimum() == 0 and self.maximum() == 0:
            chunk_width = rect.width() * self.chunk_width_ratio
            chunk_rect = QRectF(
                self.chunk_x,
                rect.top(),
                chunk_width,
                rect.height()
            )
        else:
            value_range = self.maximum() - self.minimum()
            if value_range <= 0:
                painter.end()
                return

            ratio = max(0.0, min(1.0, (self.value() - self.minimum()) / value_range))
            chunk_rect = QRectF(
                rect.left(),
                rect.top(),
                rect.width() * ratio,
                rect.height()
            )

        painter.setBrush(QColor("#3b82f6"))
        painter.drawRoundedRect(chunk_rect, radius, radius)
        painter.end()


# ============================================================
# 自绘下拉箭头
# ============================================================

class DownArrowLabel(QLabel):
    """自绘下拉箭头。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(24, 28)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#64748b"))
        pen.setWidthF(1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        center_x = self.width() / 2
        center_y = self.height() / 2

        painter.drawPolyline([
            QPointF(center_x - 4, center_y - 1),
            QPointF(center_x, center_y + 3),
            QPointF(center_x + 4, center_y - 1)
        ])
        painter.end()


# ============================================================
# 磁盘扫描对话框
# ============================================================

class DiskScanDialog(QDialog):

    def __init__(self, scan_path=None, parent=None):
        super().__init__(parent)

        self.folder_button = None
        self.close_button = None
        self.cancel_button = None
        self.file_table = None
        self.tabs = None
        self.progress_bar = None
        self.tree = None
        self.summary_label = None
        self.path_label = None
        self.status_label = None
        self.start_button = None
        self.partition_combo = None
        self.partition_arrow = None

        self.scan_path = scan_path
        self.has_valid_partitions = False
        self.close_after_scan = False

        # SQLite 扫描结果数据库
        self.scan_db_path: str | None = None
        self.scan_root_size = 0

        # 扫描任务管理器
        self.manager = DiskScanManager(self)
        self.manager.progress.connect(self.update_progress)
        self.manager.scan_completed.connect(self.on_scan_completed)
        self.manager.scan_error.connect(self.on_scan_error)
        self.manager.worker_finished.connect(self.on_worker_finished)

        # 兜底清理：即使未经过 closeEvent 销毁也尝试移除临时数据库
        self.destroyed.connect(self._cleanup_on_destroyed)

        self.setWindowTitle("磁盘空间分析")
        self.resize(950, 680)
        self.setMinimumSize(760, 520)
        self.setStyleSheet(DIALOG_STYLESHEET)

        self.setup_ui()
        self.load_partitions()

    # ========================================================
    # 初始化界面
    # ========================================================

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(18, 16, 18, 16)
        main_layout.setSpacing(12)

        # 扫描范围区域
        range_layout = QVBoxLayout()
        range_layout.setSpacing(8)

        title_label = QLabel("扫描范围")
        title_label.setStyleSheet(
            "font-size: 15px; font-weight: bold; color: #263445;"
        )
        range_layout.addWidget(title_label)

        select_layout = QHBoxLayout()

        self.partition_combo = QComboBox()
        self.partition_combo.setMinimumWidth(180)
        self.partition_combo.installEventFilter(self)

        self.partition_arrow = DownArrowLabel(self.partition_combo)
        self._update_combo_arrow_position()

        select_layout.addWidget(self.partition_combo)

        self.folder_button = QPushButton("选择文件夹")
        self.folder_button.clicked.connect(self.select_folder)
        select_layout.addWidget(self.folder_button)

        self.start_button = QPushButton("开始扫描")
        self.start_button.setStyleSheet(PRIMARY_BUTTON_STYLESHEET)
        self.start_button.clicked.connect(self.start_scan)
        select_layout.addWidget(self.start_button)

        select_layout.addStretch()
        range_layout.addLayout(select_layout)

        self.path_label = QLabel("请选择要扫描的磁盘或文件夹")
        self.path_label.setStyleSheet(SECONDARY_TEXT_STYLESHEET)
        range_layout.addWidget(self.path_label)

        main_layout.addLayout(range_layout)

        # 扫描进度区域
        progress_layout = QVBoxLayout()
        progress_layout.setSpacing(6)

        self.status_label = QLabel("等待扫描")
        self.status_label.setStyleSheet(SECONDARY_TEXT_STYLESHEET)
        progress_layout.addWidget(self.status_label)

        self.progress_bar = RoundedProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)

        self.summary_label = QLabel("")
        self.summary_label.setStyleSheet(SECONDARY_TEXT_STYLESHEET)
        progress_layout.addWidget(self.summary_label)

        main_layout.addLayout(progress_layout)

        # 扫描结果选项卡
        self.tabs = QTabWidget()

        # 1. 目录占用分析树
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["文件夹", "占用空间", "占根目录比例"])

        for column in range(3):
            self.tree.headerItem().setTextAlignment(
                column,
                Qt.AlignmentFlag.AlignCenter
            )

        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.tree.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        tree_header = self.tree.header()
        tree_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tree_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        tree_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

        self.tree.itemDoubleClicked.connect(open_tree_item)
        self.tree.itemExpanded.connect(self.on_tree_item_expanded)

        self.tabs.addTab(self.tree, "目录占用分析")

        # 2. 大文件排行榜表格
        self.file_table = QTableWidget()
        self.file_table.setColumnCount(3)
        self.file_table.setHorizontalHeaderLabels(["文件路径", "文件大小", "所在目录"])
        self.file_table.setRowCount(0)
        self.file_table.setAlternatingRowColors(True)
        self.file_table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.file_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.file_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        table_header = self.file_table.horizontalHeader()
        table_header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        table_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        table_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        table_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

        self.file_table.itemDoubleClicked.connect(open_file_item)

        self.tabs.addTab(self.file_table, "大文件排行榜")

        main_layout.addWidget(self.tabs, 1)

        # 底部操作按钮
        bottom_layout = QHBoxLayout()

        self.cancel_button = QPushButton("取消扫描")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_scan)
        bottom_layout.addWidget(self.cancel_button)

        bottom_layout.addStretch()

        self.close_button = QPushButton("关闭")
        self.close_button.clicked.connect(self.close)
        bottom_layout.addWidget(self.close_button)

        main_layout.addLayout(bottom_layout)

    # ========================================================
    # 事件过滤与下拉箭头定位
    # ========================================================

    def eventFilter(self, watched, event):
        if (
                watched is self.partition_combo
                and event.type() == QEvent.Type.Resize
        ):
            self._update_combo_arrow_position()
        return super().eventFilter(watched, event)

    def _update_combo_arrow_position(self):
        if self.partition_combo is None or self.partition_arrow is None:
            return
        self.partition_arrow.move(
            self.partition_combo.width() - self.partition_arrow.width(),
            (self.partition_combo.height() - self.partition_arrow.height()) // 2
        )

    # ========================================================
    # 磁盘分区加载
    # ========================================================

    def load_partitions(self):
        current_path = self.scan_path
        self.partition_combo.blockSignals(True)
        self.partition_combo.clear()

        partitions = psutil.disk_partitions(all=False)
        added_paths = set()

        for partition in partitions:
            mountpoint = partition.mountpoint
            if mountpoint in added_paths:
                continue

            try:
                usage = psutil.disk_usage(mountpoint)
            except (PermissionError, OSError):
                continue

            added_paths.add(mountpoint)
            self.partition_combo.addItem(
                f"{mountpoint}  ({format_bytes(usage.total)})",
                mountpoint
            )

        self.has_valid_partitions = self.partition_combo.count() > 0

        if not self.has_valid_partitions:
            self.partition_combo.addItem("没有可用分区", None)
            self.partition_combo.setEnabled(False)

        if current_path:
            index = self.partition_combo.findData(current_path)
            if index >= 0:
                self.partition_combo.setCurrentIndex(index)
            self.path_label.setText(f"当前扫描范围：{current_path}")
        elif self.has_valid_partitions:
            selected_path = self.partition_combo.currentData()
            if selected_path:
                self.scan_path = selected_path
                self.path_label.setText(f"当前扫描范围：{selected_path}")

        self.partition_combo.blockSignals(False)
        self.partition_combo.currentIndexChanged.connect(
            self.on_partition_changed
        )

    def on_partition_changed(self):
        path = self.partition_combo.currentData()
        if path:
            self.scan_path = path
            self.path_label.setText(f"当前扫描范围：{path}")

    # ========================================================
    # 选择扫描目录
    # ========================================================

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "选择扫描文件夹",
            self.scan_path or ""
        )

        if not folder:
            return

        self.scan_path = folder
        self.path_label.setText(f"当前扫描范围：{folder}")

    # ========================================================
    # 清理扫描数据库
    # ========================================================

    @staticmethod
    def _remove_db_files(db_path: str | None) -> None:
        if not isinstance(db_path, str) or not db_path:
            return
        suffixes: tuple[str, ...] = ("", "-journal", "-wal", "-shm")
        for suffix in suffixes:
            target: str = db_path + suffix
            try:
                if os.path.exists(target):
                    os.remove(target)
            except OSError:
                pass

    def cleanup_scan_database(self):
        db_path = self.scan_db_path
        self.scan_db_path = None
        self.scan_root_size = 0
        self._remove_db_files(db_path)

    def _cleanup_on_destroyed(self, _obj=None):
        db_path = self.scan_db_path
        self.scan_db_path = None
        self._remove_db_files(db_path)

    # ========================================================
    # 开始扫描
    # ========================================================

    def start_scan(self):
        if not self.scan_path:
            self.scan_path = self.partition_combo.currentData()

        if not self.scan_path:
            self.status_label.setText("请先选择有效的扫描范围")
            return

        if not os.path.isdir(self.scan_path):
            self.status_label.setText("扫描路径不存在或不可访问")
            return

        # 清理上一次扫描数据库
        self.cleanup_scan_database()

        self.tree.clear()
        self.file_table.setRowCount(0)

        # 扫描总量未知，启用忙碌模式进度条
        self.progress_bar.setRange(0, 0)
        self.status_label.setText("正在准备扫描...")
        self.summary_label.setText("")

        self.set_controls_enabled(False)
        self.cancel_button.setEnabled(True)
        self.path_label.setText(f"正在扫描：{self.scan_path}")

        if not self.manager.start_scan(self.scan_path):
            self.set_controls_enabled(True)
            self.cancel_button.setEnabled(False)
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
            self.status_label.setText("扫描任务启动失败")

    # ========================================================
    # 扫描进度与结果回调
    # ========================================================

    def update_progress(self, scanned_files, skipped_count, current_path):
        self.status_label.setText(f"正在扫描：{current_path}")
        self.summary_label.setText(
            f"已扫描文件：{scanned_files:,}    "
            f"跳过项目：{skipped_count:,}"
        )

    def on_scan_completed(self, result):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        self.scan_db_path = result["db_path"]
        self.scan_root_size = result["root_size"]

        self.populate_tree()
        self.populate_large_files(result["large_files"])

        self.summary_label.setText(
            f"扫描文件：{result['scanned_files']:,}    "
            f"扫描目录：{result['scanned_dirs']:,}    "
            f"跳过项目：{result['skipped_count']:,}    "
            f"目录总大小：{format_bytes(result['root_size'])}"
        )

        if result["cancelled"]:
            self.status_label.setText(
                "扫描已取消 🟢 以下为已完成部分的统计结果"
            )
        else:
            self.status_label.setText("扫描完成")

        self.path_label.setText(f"扫描范围：{self.scan_path}")

    def on_scan_error(self, error):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.status_label.setText(f"扫描失败 🔴 {error}")
        self.summary_label.setText("")

    def on_worker_finished(self):
        if self.close_after_scan:
            self.close_after_scan = False
            self.close()
            return

        self.set_controls_enabled(True)
        self.cancel_button.setEnabled(False)
        self.close_button.setEnabled(True)

    # ========================================================
    # 控件状态
    # ========================================================

    def set_controls_enabled(self, enabled):
        self.partition_combo.setEnabled(enabled and self.has_valid_partitions)
        self.folder_button.setEnabled(enabled)
        self.start_button.setEnabled(enabled)

    # ========================================================
    # 目录树：加载根目录与懒加载子目录
    # ========================================================

    def populate_tree(self):
        self.tree.clear()

        if not self.scan_db_path:
            return

        try:
            root = get_root_directory(self.scan_db_path)
        except Exception as e:
            self.status_label.setText(f"读取根目录信息失败：{e}")
            return

        if not root:
            return

        root_item = create_tree_item(root, self.scan_root_size)
        self.tree.addTopLevelItem(root_item)
        root_item.setExpanded(True)

    def on_tree_item_expanded(self, item):
        if not self.scan_db_path:
            return

        if item.data(0, LOADED_ROLE):
            return

        directory_id = item.data(0, DIRECTORY_ID_ROLE)
        if directory_id is None:
            return

        try:
            children = get_directory_children(
                self.scan_db_path,
                directory_id
            )
        except Exception as e:
            # 查询失败时保留占位节点并恢复未加载状态，允许用户折叠后重试
            item.setData(0, LOADED_ROLE, False)
            if item.childCount() == 0:
                item.addChild(_make_placeholder_item())
            self.status_label.setText(f"读取目录信息失败：{e}")
            return

        item.setData(0, LOADED_ROLE, True)
        item.takeChildren()

        for child in children:
            child_item = create_tree_item(child, self.scan_root_size)
            item.addChild(child_item)

    # ========================================================
    # 大文件排行榜
    # ========================================================

    def populate_large_files(self, files):
        self.file_table.setUpdatesEnabled(False)
        try:
            self.file_table.setRowCount(len(files))

            for row, file_info in enumerate(files):
                path = file_info["path"]
                size = file_info["size"]
                folder = os.path.dirname(path)

                path_item = QTableWidgetItem(path)
                size_item = QTableWidgetItem(format_bytes(size))
                folder_item = QTableWidgetItem(folder)

                path_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                size_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                folder_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                path_item.setData(PATH_ROLE, path)
                path_item.setToolTip(path)
                folder_item.setToolTip(folder)

                self.file_table.setItem(row, 0, path_item)
                self.file_table.setItem(row, 1, size_item)
                self.file_table.setItem(row, 2, folder_item)
        finally:
            self.file_table.setUpdatesEnabled(True)

    # ========================================================
    # 取消扫描与关闭窗口
    # ========================================================

    def cancel_scan(self):
        if not self.manager.is_running():
            return

        self.manager.cancel_scan()
        self.cancel_button.setEnabled(False)
        self.status_label.setText("正在停止扫描，请稍候...")

    def closeEvent(self, event):
        if self.manager.is_running():
            self.close_after_scan = True
            self.manager.cancel_scan()
            self.cancel_button.setEnabled(False)
            self.close_button.setEnabled(False)
            self.status_label.setText("正在停止扫描...")
            event.ignore()
            return

        self.progress_bar.stop_animation()
        self.cleanup_scan_database()
        event.accept()
