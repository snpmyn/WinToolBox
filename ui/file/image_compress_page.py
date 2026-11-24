import os
from datetime import datetime

from PIL import Image
from PySide6.QtCore import Qt, QThread, Signal, QUrl, QPointF
from PySide6.QtGui import QDesktopServices, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QFileDialog,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QComboBox,
    QSlider,
    QSpinBox,
    QProgressBar,
    QLineEdit,
    QMessageBox,
)


def create_card():
    card = QFrame()
    card.setObjectName("resourceCard")
    card.setStyleSheet("""
        QFrame#resourceCard {
            background-color: white;
            border: 1px solid #e8edf3;
            border-radius: 10px;
        }
    """)
    return card


def create_info_label(text):
    label = QLabel(text)
    label.setStyleSheet("""
        font-size: 12px;
        color: #64748b;
        background: transparent;
        border: none;
    """)
    return label


class DownArrowLabel(QLabel):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(24, 28)
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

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


class SpinBoxArrowLabel(QLabel):

    def __init__(self, direction, parent=None):
        super().__init__(parent)
        self.direction = direction
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        pen = QPen(QColor("#64748b"))
        pen.setWidthF(1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        painter.setPen(pen)

        center_x = self.width() / 2
        center_y = self.height() / 2

        if self.direction == "up":
            points = [
                QPointF(center_x - 3.5, center_y + 1),
                QPointF(center_x, center_y - 2.5),
                QPointF(center_x + 3.5, center_y + 1)
            ]
        else:
            points = [
                QPointF(center_x - 3.5, center_y - 1),
                QPointF(center_x, center_y + 2.5),
                QPointF(center_x + 3.5, center_y - 1)
            ]

        painter.drawPolyline(points)
        painter.end()


class ArrowSpinBox(QSpinBox):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.up_arrow = SpinBoxArrowLabel("up", self)
        self.down_arrow = SpinBoxArrowLabel("down", self)

        self.update_arrow_position()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_arrow_position()

    def update_arrow_position(self):
        arrow_width = 22
        half_height = self.height() // 2

        self.up_arrow.setGeometry(
            self.width() - arrow_width,
            0,
            arrow_width,
            half_height
        )

        self.down_arrow.setGeometry(
            self.width() - arrow_width,
            half_height,
            arrow_width,
            self.height() - half_height
        )


# 自定义图片表格：只在图片条目区域绘制左右竖线
class ImageTableWidget(QTableWidget):

    def paintEvent(self, event):

        # 先绘制原有表格内容和内部网格线
        super().paintEvent(event)

        # 没有图片条目时不绘制左右竖线
        row_count = self.rowCount()

        if row_count <= 0:
            return

        viewport = self.viewport()

        if viewport.width() <= 0 or viewport.height() <= 0:
            return

        # 获取第一行和最后一行的位置
        first_row_y = self.rowViewportPosition(0)

        last_row = row_count - 1

        last_row_y = (
                self.rowViewportPosition(last_row)
                + self.rowHeight(last_row)
        )

        # 根据可视区域裁剪，避免竖线延伸到空白区域
        top = max(0, first_row_y)
        bottom = min(viewport.height(), last_row_y)

        if bottom <= top:
            return

        painter = QPainter(viewport)

        pen = QPen(QColor("#e8edf3"))
        pen.setWidth(1)

        painter.setPen(pen)

        # 只绘制图片条目区域的左右两条竖线
        painter.drawLine(
            0,
            top,
            0,
            bottom - 1
        )

        painter.drawLine(
            viewport.width() - 1,
            top,
            viewport.width() - 1,
            bottom - 1
        )

        painter.end()


class ImageCompressWorker(QThread):
    progress_changed = Signal(int)

    # 压缩后的文件名
    image_finished = Signal(int, str, str, str)

    compression_finished = Signal(int, int)

    def __init__(
            self,
            images,
            output_dir,
            quality,
            output_format,
            max_width,
            max_height
    ):
        super().__init__()

        self.images = images
        self.output_dir = output_dir
        self.quality = quality
        self.output_format = output_format
        self.max_width = max_width
        self.max_height = max_height

        # 同一批次使用统一的日期时间
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    def run(self):
        success_count = 0
        failed_count = 0

        try:
            os.makedirs(self.output_dir, exist_ok=True)

            total = len(self.images)

            for index, image_path in enumerate(self.images):
                try:
                    output_path = self.compress_image(image_path)

                    output_size = os.path.getsize(output_path)

                    # 将实际输出文件名一起传回主线程
                    output_filename = os.path.basename(output_path)

                    self.image_finished.emit(
                        index,
                        "压缩完成",
                        self.format_bytes(output_size),
                        output_filename
                    )

                    success_count += 1

                except Exception as e:
                    self.image_finished.emit(
                        index,
                        f"压缩失败：{e}",
                        "--",
                        ""
                    )
                    failed_count += 1

                self.progress_changed.emit(
                    int((index + 1) / total * 100)
                )

        except OSError:
            failed_count += (
                    len(self.images) - success_count - failed_count
            )

        self.compression_finished.emit(
            success_count,
            failed_count
        )

    def compress_image(self, image_path):

        with Image.open(image_path) as original:
            image = original.copy()
            original_format = original.format

            if self.output_format == "保持原格式":
                output_format = original_format or "JPEG"
            else:
                output_format = self.output_format

            format_map = {
                "JPG": "JPEG",
                "JPEG": "JPEG",
                "PNG": "PNG",
                "WEBP": "WEBP",
            }

            output_format = format_map.get(
                output_format.upper(),
                "JPEG"
            )

            extension_map = {
                "JPEG": ".jpg",
                "PNG": ".png",
                "WEBP": ".webp",
            }

            extension = extension_map.get(
                output_format,
                ".jpg"
            )

            max_width = self.max_width or image.width
            max_height = self.max_height or image.height

            image.thumbnail(
                (max_width, max_height),
                Image.Resampling.LANCZOS
            )

            # 获取源文件名，不包含扩展名。
            source_filename = os.path.splitext(
                os.path.basename(image_path)
            )[0]

            # 源文件名 + 日期时间 + 扩展名
            output_filename = (
                f"{source_filename}_"
                f"{self.timestamp}"
                f"{extension}"
            )

            output_path = os.path.join(
                self.output_dir,
                output_filename
            )

            if output_format == "JPEG":

                if image.mode in ("RGBA", "LA"):
                    rgba_image = image.convert("RGBA")

                    background = Image.new(
                        "RGB",
                        rgba_image.size,
                        (255, 255, 255)
                    )

                    background.paste(
                        rgba_image,
                        mask=rgba_image.getchannel("A")
                    )

                    image = background

                elif image.mode != "RGB":
                    image = image.convert("RGB")

                image.save(
                    output_path,
                    format="JPEG",
                    quality=self.quality,
                    optimize=True,
                    progressive=True
                )

            elif output_format == "WEBP":

                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGB")

                image.save(
                    output_path,
                    format="WEBP",
                    quality=self.quality,
                    method=6
                )

            elif output_format == "PNG":

                image.save(
                    output_path,
                    format="PNG",
                    optimize=True,
                    compress_level=9
                )

            return output_path

    @staticmethod
    def format_bytes(size):
        units = ["B", "KB", "MB", "GB"]
        value = float(size)

        for unit in units:
            if value < 1024 or unit == "GB":
                return f"{value:.2f} {unit}"
            value /= 1024

        return "--"


class ImageCompressPage(QWidget):

    def __init__(self):
        super().__init__()

        self.image_paths = []
        self.worker = None

        self.count_label = None
        self.image_table = None
        self.output_input = None

        self.quality_slider = None
        self.quality_label = None
        self.quality_hint_label = None

        self.format_combo = None
        self.format_arrow = None

        self.max_width_spin = None
        self.max_height_spin = None

        self.progress_bar = None
        self.progress_label = None

        # 状态标签必须在 setup_ui() 之前创建
        self.status_label = QLabel("等待添加图片")
        self.status_label.setStyleSheet("""
            font-size: 12px;
            color: #64748b;
            background: transparent;
            border: none;
        """)

        self.add_button = None
        self.remove_button = None
        self.clear_button = None
        self.compress_button = None
        self.open_folder_button = None

        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                color: #263445;
                font-family: "Microsoft YaHei";
                border: none;
            }

            QLabel {
                background: transparent;
                border: none;
            }

            QPushButton {
                background-color: white;
                color: #475569;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 7px 13px;
                font-size: 12px;
            }

            QPushButton:hover {
                background-color: #f1f5f9;
                color: #2563eb;
                border-color: #bfdbfe;
            }

            QPushButton:disabled {
                background-color: #f8fafc;
                color: #94a3b8;
                border-color: #e2e8f0;
            }

            QLineEdit, QComboBox, QSpinBox {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 6px 9px;
                color: #475569;
                min-height: 20px;
            }

            QComboBox {
                padding-right: 25px;
            }

            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 25px;
                border: none;
                background: transparent;
            }

            QComboBox::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
            }

            QSpinBox {
                padding-right: 25px;
            }

            QSpinBox::up-button {
                subcontrol-origin: border;
                subcontrol-position: top right;
                width: 22px;
                border: none;
                background: transparent;
            }

            QSpinBox::down-button {
                subcontrol-origin: border;
                subcontrol-position: bottom right;
                width: 22px;
                border: none;
                background: transparent;
            }

            QSpinBox::up-arrow,
            QSpinBox::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
            }

            QLineEdit:focus,
            QComboBox:focus,
            QSpinBox:focus {
                border-color: #93c5fd;
            }

            QTableWidget {
                background-color: white;
                border-left: none;
                border-right: none;
                border-top: none;
                border-bottom: none;
                gridline-color: #f1f5f9;
                color: #475569;
                font-size: 12px;
                selection-background-color: #dbeafe;
                selection-color: #1d4ed8;
            }

            /* 当前窗口激活时的选中效果 */
            QTableWidget::item:selected {
                background-color: #dbeafe;
                color: #1d4ed8;
            }

            QTableWidget::item:selected:active {
                background-color: #dbeafe;
                color: #1d4ed8;
            }

            /* 当前窗口失去焦点时的选中效果 */
            QTableWidget::item:selected:!active {
                background-color: #eff6ff;
                color: #1d4ed8;
            }

            QHeaderView::section {
                background-color: #f8fafc;
                color: #64748b;
                border: none;
                border-bottom: 1px solid #e8edf3;
                padding: 9px 6px;
                font-size: 12px;
                font-weight: bold;
            }

            QProgressBar {
                background-color: #edf1f5;
                border: none;
                border-radius: 4px;
            }

            QProgressBar::chunk {
                background-color: #3b82f6;
                border-radius: 4px;
            }
        """)

        self.setup_ui()

    def setup_ui(self):

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)

        # 标题区域
        header_layout = QHBoxLayout()

        title_layout = QVBoxLayout()
        title_layout.setSpacing(5)

        header_layout.addLayout(title_layout)
        header_layout.addStretch()

        main_layout.addLayout(header_layout)

        # 压缩设置卡片
        setting_card = create_card()

        setting_layout = QVBoxLayout(setting_card)
        setting_layout.setContentsMargins(18, 14, 18, 14)
        setting_layout.setSpacing(12)

        setting_title = QLabel("压缩设置")
        setting_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        setting_layout.addWidget(setting_title)

        # 压缩质量
        quality_layout = QVBoxLayout()
        quality_layout.setSpacing(7)

        quality_title_layout = QHBoxLayout()

        quality_title = create_info_label("压缩质量")

        self.quality_label = QLabel("80%")
        self.quality_label.setStyleSheet("""
            color: #22c55e;
            font-size: 12px;
            font-weight: bold;
        """)

        quality_title_layout.addWidget(quality_title)
        quality_title_layout.addStretch()
        quality_title_layout.addWidget(self.quality_label)

        quality_layout.addLayout(quality_title_layout)

        self.quality_slider = QSlider(
            Qt.Orientation.Horizontal
        )

        self.quality_slider.setRange(6, 100)
        self.quality_slider.setSingleStep(5)
        self.quality_slider.setPageStep(10)
        self.quality_slider.setValue(80)

        self.quality_slider.valueChanged.connect(
            self.update_quality_label
        )

        quality_layout.addWidget(self.quality_slider)

        self.quality_hint_label = QLabel(
            "均衡模式：兼顾图片画质与文件大小"
        )

        self.quality_hint_label.setStyleSheet("""
            font-size: 11px;
            color: #22c55e;
            background: transparent;
        """)

        quality_layout.addWidget(self.quality_hint_label)

        setting_layout.addLayout(quality_layout)

        # 最大宽度、最大高度、输出格式
        size_layout = QHBoxLayout()
        size_layout.setSpacing(10)

        size_layout.addWidget(create_info_label("最大宽度"))

        self.max_width_spin = ArrowSpinBox()
        self.max_width_spin.setRange(0, 10000)
        self.max_width_spin.setValue(0)
        self.max_width_spin.setSingleStep(100)
        self.max_width_spin.setSuffix(" px")
        self.max_width_spin.setSpecialValueText("不限制")

        size_layout.addWidget(self.max_width_spin)
        size_layout.addSpacing(15)

        size_layout.addWidget(create_info_label("最大高度"))

        self.max_height_spin = ArrowSpinBox()
        self.max_height_spin.setRange(0, 10000)
        self.max_height_spin.setValue(0)
        self.max_height_spin.setSingleStep(100)
        self.max_height_spin.setSuffix(" px")
        self.max_height_spin.setSpecialValueText("不限制")

        size_layout.addWidget(self.max_height_spin)
        size_layout.addSpacing(15)

        size_layout.addWidget(create_info_label("输出格式"))

        self.format_combo = QComboBox()
        self.format_combo.addItems([
            "保持原格式",
            "JPEG",
            "WEBP",
            "PNG",
        ])

        self.format_combo.currentIndexChanged.connect(
            lambda _: self.update_quality_label(
                self.quality_slider.value()
            )
        )

        self.format_arrow = DownArrowLabel(self.format_combo)

        self.format_combo.resizeEvent = self.combo_resize_event

        size_layout.addWidget(self.format_combo)
        size_layout.addStretch()

        setting_layout.addLayout(size_layout)

        hint_label = QLabel(
            "提示：JPEG / WEBP 支持有损压缩；PNG 使用无损优化。"
            "宽度和高度设为 0 表示对应方向不限制，图片保持原始比例。"
        )

        hint_label.setStyleSheet("""
            font-size: 11px;
            color: #94a3b8;
            background: transparent;
        """)

        setting_layout.addWidget(hint_label)

        main_layout.addWidget(setting_card)

        # 输出目录卡片
        output_card = create_card()

        output_layout = QVBoxLayout(output_card)
        output_layout.setContentsMargins(18, 12, 18, 12)
        output_layout.setSpacing(8)

        output_title = QLabel("输出目录")
        output_title.setStyleSheet("""
            font-size: 14px;
            font-weight: bold;
            color: #263445;
        """)

        output_layout.addWidget(output_title)

        output_row = QHBoxLayout()
        output_row.setSpacing(8)

        default_dir = os.path.join(
            os.path.expanduser("~"),
            "Pictures",
            "Compressed"
        )

        self.output_input = QLineEdit(default_dir)
        self.output_input.setReadOnly(True)

        choose_button = QPushButton("选择目录")
        choose_button.clicked.connect(self.choose_output_dir)

        self.open_folder_button = QPushButton("打开目录")
        self.open_folder_button.clicked.connect(self.open_output_dir)

        output_row.addWidget(self.output_input, 1)
        output_row.addWidget(choose_button)
        output_row.addWidget(self.open_folder_button)

        output_layout.addLayout(output_row)

        main_layout.addWidget(output_card)

        # 图片列表卡片
        list_card = create_card()

        list_layout = QVBoxLayout(list_card)
        list_layout.setContentsMargins(18, 12, 18, 14)
        list_layout.setSpacing(10)

        list_header = QHBoxLayout()

        list_title = QLabel("图片列表")
        list_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        self.count_label = QLabel("共 0 张图片")
        self.count_label.setStyleSheet("""
            font-size: 12px;
            color: #94a3b8;
        """)

        list_header.addWidget(list_title)
        list_header.addStretch()
        list_header.addWidget(self.count_label)

        list_layout.addLayout(list_header)

        # 使用自定义表格，其他配置保持不变
        self.image_table = ImageTableWidget(0, 5)

        self.image_table.setHorizontalHeaderLabels([
            "图片名称",
            "原始大小",
            "图片尺寸",
            "压缩状态",
            "压缩后大小",
        ])

        self.image_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.image_table.setSelectionMode(
            QTableWidget.SelectionMode.ExtendedSelection
        )

        self.image_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.image_table.verticalHeader().setVisible(False)

        self.image_table.horizontalHeader().setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch
        )

        for column in range(1, 5):
            self.image_table.horizontalHeader().setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.ResizeToContents
            )

        self.image_table.setMinimumHeight(180)

        list_layout.addWidget(self.image_table, 1)

        # 图片操作按钮
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        self.add_button = QPushButton("＋ 添加图片")
        self.add_button.clicked.connect(self.add_images)

        self.remove_button = QPushButton("移除选中")
        self.remove_button.clicked.connect(self.remove_selected)

        self.clear_button = QPushButton("清空列表")
        self.clear_button.clicked.connect(self.clear_images)

        self.compress_button = QPushButton("开始压缩")
        self.compress_button.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                border: 1px solid #2563eb;
                border-radius: 6px;
                padding: 8px 22px;
                font-size: 12px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #1d4ed8;
                border-color: #1d4ed8;
            }

            QPushButton:disabled {
                background-color: #93c5fd;
                border-color: #93c5fd;
                color: white;
            }
        """)

        self.compress_button.clicked.connect(self.start_compression)

        button_layout.addWidget(self.add_button)
        button_layout.addWidget(self.remove_button)
        button_layout.addWidget(self.clear_button)
        button_layout.addStretch()

        # 状态提示位于开始压缩按钮左侧
        button_layout.addWidget(self.status_label)
        button_layout.addWidget(self.compress_button)

        list_layout.addLayout(button_layout)

        main_layout.addWidget(list_card, 1)

        # 压缩进度卡片
        progress_card = create_card()

        progress_layout = QVBoxLayout(progress_card)
        progress_layout.setContentsMargins(18, 12, 18, 12)
        progress_layout.setSpacing(8)

        progress_header = QHBoxLayout()

        progress_title = QLabel("压缩进度")
        progress_title.setStyleSheet("""
            font-size: 14px;
            font-weight: bold;
            color: #263445;
        """)

        self.progress_label = QLabel("0%")
        self.progress_label.setStyleSheet("""
            font-size: 12px;
            color: #2563eb;
            font-weight: bold;
        """)

        progress_header.addWidget(progress_title)
        progress_header.addStretch()
        progress_header.addWidget(self.progress_label)

        progress_layout.addLayout(progress_header)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(8)

        progress_layout.addWidget(self.progress_bar)

        main_layout.addWidget(progress_card)

        self.update_quality_label(
            self.quality_slider.value()
        )

    # 下拉框尺寸变化时调整箭头位置
    def combo_resize_event(self, event):

        QComboBox.resizeEvent(
            self.format_combo,
            event
        )

        self.format_arrow.move(
            self.format_combo.width() - self.format_arrow.width(),
            (self.format_combo.height() - self.format_arrow.height()) // 2
        )

    # 更新压缩质量提示
    def update_quality_label(self, value):

        self.quality_label.setText(f"{value}%")

        if value <= 20:
            color = "#ef4444"
            hint = "极强压缩：文件更小，但画质损失可能比较明显。"

        elif value <= 30:
            color = "#f05252"
            hint = "强压缩：适合对画质要求不高的场景"

        elif value <= 40:
            color = "#f97316"
            hint = "较强压缩：优先减小文件体积"

        elif value <= 50:
            color = "#fb923c"
            hint = "偏强压缩：文件体积较小，画质会有所损失。"

        elif value <= 60:
            color = "#eab308"
            hint = "中等压缩：画质与文件大小适当平衡"

        elif value <= 70:
            color = "#a3b82a"
            hint = "适中质量：画质和文件大小比较均衡"

        elif value <= 80:
            color = "#65a30d"
            hint = "均衡模式：兼顾图片画质与文件大小"

        elif value <= 90:
            color = "#22c55e"
            hint = "高质量：画质保留较好，文件可能更大。"

        else:
            color = "#16a34a"
            hint = "极高质量：尽可能保留画质，文件体积可能明显增加。"

        if self.format_combo.currentText() == "PNG":
            color = "#94a3b8"
            hint = "PNG 使用无损压缩，当前质量设置不会生效。"

        self.quality_label.setStyleSheet(f"""
            color: {color};
            font-size: 12px;
            font-weight: bold;
        """)

        self.quality_hint_label.setText(hint)

        self.quality_hint_label.setStyleSheet(f"""
            font-size: 11px;
            color: {color};
            background: transparent;
        """)

        self.quality_slider.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 5px;
                background: #e2e8f0;
                border-radius: 2px;
            }}

            QSlider::sub-page:horizontal {{
                background: {color};
                border-radius: 2px;
            }}

            QSlider::add-page:horizontal {{
                background: #e2e8f0;
                border-radius: 2px;
            }}

            QSlider::handle:horizontal {{
                background: {color};
                border: 2px solid white;
                width: 10px;
                height: 10px;
                margin: -4px 0;
                border-radius: 6px;
            }}

            QSlider::handle:horizontal:hover {{
                border: 2px solid {color};
            }}
        """)

    # 添加图片
    def add_images(self):

        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择图片",
            "",
            "图片文件 (*.jpg *.jpeg *.png *.webp *.bmp)"
        )

        if not files:
            return

        added_count = 0

        for path in files:

            if path in self.image_paths:
                continue

            try:
                with Image.open(path) as image:
                    width, height = image.size

                file_size = os.path.getsize(path)

                row = self.image_table.rowCount()
                self.image_table.insertRow(row)
                self.image_paths.append(path)

                self.set_table_item(
                    row, 0, os.path.basename(path)
                )

                self.set_table_item(
                    row, 1, self.format_bytes(file_size)
                )

                self.set_table_item(
                    row, 2, f"{width} × {height}"
                )

                self.set_table_item(
                    row, 3, "等待压缩"
                )

                self.set_table_item(
                    row, 4, "--"
                )

                added_count += 1

            except (OSError, ValueError):
                continue

        self.update_count()

        self.status_label.setText(
            f"已添加 {added_count} 张 🟢 当前共 {len(self.image_paths)} 张"
            if added_count
            else f"没有添加新的有效图片 🟠 当前共 {len(self.image_paths)} 张"
        )

        # 图片条目变化后刷新绘制
        self.image_table.viewport().update()

    # 设置表格内容
    def set_table_item(self, row, column, text):

        item = QTableWidgetItem(str(text))

        item.setTextAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.image_table.setItem(row, column, item)

    # 更新图片数量
    def update_count(self):

        self.count_label.setText(
            f"共 {len(self.image_paths)} 张图片"
        )

    # 移除选中图片
    def remove_selected(self):

        rows = sorted(
            {
                int(index.row())
                for index in self.image_table.selectedIndexes()
            },
            reverse=True
        )

        if not rows:
            self.status_label.setText("🔴 请先选择需要移除的图片")
            return

        for row in rows:
            self.image_table.removeRow(row)
            self.image_paths.pop(row)

        self.update_count()

        # 删除后刷新左右竖线
        self.image_table.viewport().update()

        self.status_label.setText(
            f"已移除 {len(rows)} 张 🟠 剩余 {len(self.image_paths)} 张"
        )

    # 清空图片列表
    def clear_images(self):

        if not self.image_paths:
            self.status_label.setText("🟢 图片列表已经为空")
            return

        self.image_paths.clear()
        self.image_table.setRowCount(0)

        self.progress_bar.setValue(0)
        self.progress_label.setText("0%")

        self.update_count()

        # 清空后刷新，左右竖线自动消失
        self.image_table.viewport().update()

        self.status_label.setText(
            "已清空图片列表 🟢 剩余 0 张"
        )

    # 选择输出目录
    def choose_output_dir(self):

        directory = QFileDialog.getExistingDirectory(
            self,
            "选择图片输出目录",
            self.output_input.text()
        )

        if directory:
            self.output_input.setText(directory)

    # 打开输出目录
    def open_output_dir(self):

        directory = self.output_input.text()

        if not os.path.isdir(directory):
            QMessageBox.information(
                self,
                "提示",
                "输出目录尚未创建，请先完成一次图片压缩。"
            )
            return

        QDesktopServices.openUrl(
            QUrl.fromLocalFile(directory)
        )

    # 开始压缩
    def start_compression(self):

        if not self.image_paths:
            self.status_label.setText("🔴 请先添加需要压缩的图片")
            return

        output_dir = self.output_input.text().strip()

        if not output_dir:
            self.status_label.setText("请先选择输出目录")
            return

        for row in range(self.image_table.rowCount()):
            self.set_table_item(
                row,
                0,
                os.path.basename(self.image_paths[row])
            )
            self.set_table_item(row, 3, "等待压缩")
            self.set_table_item(row, 4, "--")

        self.progress_bar.setValue(0)
        self.progress_label.setText("0%")

        self.set_controls_enabled(False)

        self.status_label.setText("正在压缩图片...")

        self.worker = ImageCompressWorker(
            images=list(self.image_paths),
            output_dir=output_dir,
            quality=self.quality_slider.value(),
            output_format=self.format_combo.currentText(),
            max_width=self.max_width_spin.value(),
            max_height=self.max_height_spin.value()
        )

        self.worker.progress_changed.connect(
            self.update_progress
        )

        self.worker.image_finished.connect(
            self.update_image_status
        )

        self.worker.compression_finished.connect(
            self.compression_finished
        )

        self.worker.start()

    # 更新压缩进度
    def update_progress(self, value):

        self.progress_bar.setValue(value)
        self.progress_label.setText(f"{value}%")

    # 更新单张图片状态
    def update_image_status(
            self,
            row,
            status,
            output_size,
            output_filename
    ):

        if row >= self.image_table.rowCount():
            return

        # 压缩成功后，第一列显示实际生成的文件名
        if output_filename:
            self.set_table_item(
                row,
                0,
                output_filename
            )

        self.set_table_item(row, 3, status)
        self.set_table_item(row, 4, output_size)

    # 压缩完成
    def compression_finished(self, success_count, failed_count):

        self.set_controls_enabled(True)

        self.status_label.setText(
            f"压缩完成 🟢 成功 {success_count} 张，失败 {failed_count} 张。"
        )

        if self.worker:
            self.worker.deleteLater()
            self.worker = None

    # 设置控件状态
    def set_controls_enabled(self, enabled):

        self.add_button.setEnabled(enabled)
        self.remove_button.setEnabled(enabled)
        self.clear_button.setEnabled(enabled)
        self.compress_button.setEnabled(enabled)

    # 格式化文件大小
    @staticmethod
    def format_bytes(size):

        units = ["B", "KB", "MB", "GB"]
        value = float(size)

        for unit in units:
            if value < 1024 or unit == "GB":
                return f"{value:.2f} {unit}"

            value /= 1024

        return "--"
