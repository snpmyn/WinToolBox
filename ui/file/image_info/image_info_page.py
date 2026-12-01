import os
from collections.abc import Sequence
from datetime import datetime
from fractions import Fraction
from typing import Any

from PIL import Image, ExifTags
from PySide6.QtCore import Qt, QUrl, QTimer
from PySide6.QtGui import QPixmap, QDesktopServices
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QLabel,
    QPushButton,
    QFileDialog,
    QScrollArea,
    QSizePolicy,
    QApplication,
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


def create_info_item(name, value):
    item_widget = QWidget()

    item_layout = QVBoxLayout(item_widget)
    item_layout.setContentsMargins(0, 2, 0, 5)
    item_layout.setSpacing(4)

    name_label = QLabel(name)
    name_label.setStyleSheet("""
        font-size: 11px;
        color: #94a3b8;
        background: transparent;
        border: none;
    """)

    value_label = QLabel(str(value))
    value_label.setWordWrap(True)
    value_label.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByMouse
    )
    value_label.setStyleSheet("""
        font-size: 12px;
        color: #475569;
        background: transparent;
        border: none;
    """)

    item_layout.addWidget(name_label)
    item_layout.addWidget(value_label)

    return item_widget


class ImageInfoPage(QWidget):

    def __init__(self):
        super().__init__()

        self.info_content = None
        self.info_scroll = None
        self.open_button = None
        self.copy_path_button = None
        self.choose_button = None
        self.image_path = None
        self.preview_label = None
        self.file_name_label = None
        self.file_path_label = None
        self.info_layout = None

        # 复制成功状态定时器
        self.copy_reset_timer = QTimer(self)
        self.copy_reset_timer.setSingleShot(True)
        self.copy_reset_timer.timeout.connect(
            self.reset_copy_button
        )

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

            QScrollArea {
                background: transparent;
                border: none;
            }

            QScrollBar:vertical {
                background: #f8fafc;
                width: 7px;
                border: none;
                margin: 2px;
            }

            QScrollBar::handle:vertical {
                background: #cbd5e1;
                border-radius: 3px;
                min-height: 25px;
            }

            QScrollBar::handle:vertical:hover {
                background: #94a3b8;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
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

        # 主体区域
        content_layout = QHBoxLayout()
        content_layout.setSpacing(12)

        # 左侧预览卡片
        preview_card = create_card()
        preview_card.setFixedWidth(320)

        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(16, 16, 16, 16)
        preview_layout.setSpacing(12)

        preview_title = QLabel("图片预览")
        preview_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        preview_layout.addWidget(preview_title)

        self.preview_label = QLabel("请选择一张图片")
        self.preview_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.preview_label.setMinimumHeight(220)
        self.preview_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )
        self.preview_label.setStyleSheet("""
            background-color: #f8fafc;
            border: 1px dashed #dce3ec;
            border-radius: 8px;
            color: #94a3b8;
            font-size: 13px;
        """)

        preview_layout.addWidget(self.preview_label, 1)

        self.file_name_label = QLabel("尚未选择图片")
        self.file_name_label.setWordWrap(True)
        self.file_name_label.setStyleSheet("""
            font-size: 13px;
            font-weight: bold;
            color: #ef4444;
        """)

        preview_layout.addWidget(self.file_name_label)

        self.file_path_label = QLabel("")
        self.file_path_label.setWordWrap(True)
        self.file_path_label.setStyleSheet("""
            font-size: 11px;
            color: #94a3b8;
        """)

        preview_layout.addWidget(self.file_path_label)

        path_button_layout = QHBoxLayout()
        path_button_layout.setSpacing(8)

        # 打开原图按钮
        self.open_button = QPushButton("打开原图")
        self.open_button.setMinimumHeight(42)
        self.open_button.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                border: 1px solid #2563eb;
                border-radius: 6px;
                padding: 8px 22px;
                font-size: 12px;
                font-weight: bold;
                text-align: center;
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
        self.open_button.clicked.connect(self.open_image)
        self.open_button.setEnabled(False)

        # 复制路径按钮
        self.copy_path_button = QPushButton("复制路径")
        self.copy_path_button.setMinimumHeight(42)
        self.copy_path_button.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                border: 1px solid #2563eb;
                border-radius: 6px;
                padding: 8px 22px;
                font-size: 12px;
                font-weight: bold;
                text-align: center;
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
        self.copy_path_button.clicked.connect(self.copy_path)
        self.copy_path_button.setEnabled(False)

        path_button_layout.addWidget(self.open_button)
        path_button_layout.addWidget(self.copy_path_button)

        preview_layout.addLayout(path_button_layout)

        # 选择图片按钮
        self.choose_button = QPushButton("＋ 选择图片")
        self.choose_button.setMinimumHeight(46)
        self.choose_button.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.choose_button.setStyleSheet("""
            QPushButton {
                background-color: #f59e0b;
                color: white;
                border: 1px solid #f59e0b;
                border-radius: 6px;
                padding: 8px 22px;
                font-size: 13px;
                font-weight: bold;
                text-align: center;
            }

            QPushButton:hover {
                background-color: #d97706;
                border-color: #d97706;
            }
        """)
        self.choose_button.clicked.connect(self.choose_image)

        # 按钮文字居中，按钮横向铺满
        self.choose_button.setLayoutDirection(
            Qt.LayoutDirection.LeftToRight
        )
        self.choose_button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        preview_layout.addWidget(self.choose_button)

        content_layout.addWidget(preview_card)

        # 右侧信息区域
        info_card = create_card()

        info_card_layout = QVBoxLayout(info_card)
        info_card_layout.setContentsMargins(16, 14, 16, 14)
        info_card_layout.setSpacing(10)

        info_title = QLabel("详细信息")
        info_title.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            color: #263445;
        """)

        info_card_layout.addWidget(info_title)

        self.info_scroll = QScrollArea()
        self.info_scroll.setWidgetResizable(True)

        self.info_content = QWidget()
        self.info_content.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.info_layout = QVBoxLayout(self.info_content)
        self.info_layout.setContentsMargins(0, 0, 4, 0)
        self.info_layout.setSpacing(14)

        self.info_scroll.setWidget(self.info_content)

        info_card_layout.addWidget(self.info_scroll, 1)

        content_layout.addWidget(info_card, 1)

        main_layout.addLayout(content_layout, 1)

        self.show_empty_info()

    # 选择图片
    def choose_image(self):

        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择图片",
            "",
            "图片文件 (*.jpg *.jpeg *.png *.webp *.bmp *.gif *.tif *.tiff *.ico)"
        )

        if not path:
            return

        self.load_image(path)

    # 加载图片
    def load_image(self, path):

        try:
            with Image.open(path) as image:
                _, height = image.size

                preview = image.copy()
                preview.seek(0)
                preview.thumbnail((700, 700))

                if preview.mode not in ("RGB", "RGBA"):
                    preview = preview.convert("RGBA")

                preview.save(
                    os.path.join(
                        os.path.dirname(path),
                        "__image_info_preview_tmp.png"
                    ),
                    format="PNG"
                )

            self.image_path = path

            pixmap = QPixmap(
                os.path.join(
                    os.path.dirname(path),
                    "__image_info_preview_tmp.png"
                )
            )

            self.preview_label.setPixmap(
                pixmap.scaled(
                    self.preview_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
            )

            self.file_name_label.setText(
                os.path.basename(path)
            )
            self.file_name_label.setStyleSheet("""
                font-size: 13px;
                font-weight: bold;
                color: #334155;
            """)

            self.file_path_label.setText(path)

            self.open_button.setEnabled(True)
            self.copy_path_button.setEnabled(True)

            self.show_image_info(path)

            # 清理临时预览文件
            try:
                os.remove(
                    os.path.join(
                        os.path.dirname(path),
                        "__image_info_preview_tmp.png"
                    )
                )
            except OSError:
                pass

        except Exception as e:
            self.preview_label.setText("图片加载失败")
            self.show_empty_info()
            print(f"图片加载失败：{e}")

    # 图片信息展示
    def show_image_info(self, path):

        self.clear_info()

        file_stat = os.stat(path)

        file_size = file_stat.st_size
        created_time = datetime.fromtimestamp(
            file_stat.st_ctime
        ).strftime("%Y-%m-%d %H:%M:%S")

        modified_time = datetime.fromtimestamp(
            file_stat.st_mtime
        ).strftime("%Y-%m-%d %H:%M:%S")

        with Image.open(path) as image:

            width, height = image.size

            image_format = image.format or "未知"
            mode = image.mode

            ratio = Fraction(width, height)

            dpi = image.info.get("dpi")
            icc = image.info.get("icc_profile")

            frame_count = getattr(image, "n_frames", 1)
            is_animated = getattr(image, "is_animated", False)

            self.add_section("文件信息", [
                ("文件名称", os.path.basename(path)),
                ("文件格式", image_format),
                ("文件大小", self.format_bytes(file_size)),
                ("文件路径", path),
                ("创建时间", created_time),
                ("修改时间", modified_time),
            ])

            self.add_section("图像属性", [
                ("图片宽度", f"{width} px"),
                ("图片高度", f"{height} px"),
                ("图片尺寸", f"{width} × {height}"),
                ("宽高比例", f"{ratio.numerator}:{ratio.denominator}"),
                ("色彩模式", mode),
                ("色彩通道", str(len(image.getbands()))),
                (
                    "透明通道",
                    "有" if "A" in image.getbands() or "transparency" in image.info else "无"
                ),
                (
                    "DPI",
                    self.format_dpi(dpi)
                    if isinstance(dpi, tuple | list)
                    else "未知"
                ),
            ])

            # EXIF 信息
            exif = image.getexif()

            exif_data = []

            if exif:
                exif_tags = {
                    value: key
                    for key, value in ExifTags.TAGS.items()
                }

                exif_map = {
                    "Make": "相机品牌",
                    "Model": "相机型号",
                    "DateTime": "拍摄时间",
                    "DateTimeOriginal": "原始拍摄时间",
                    "ExposureTime": "快门速度",
                    "FNumber": "光圈",
                    "ISOSpeedRatings": "ISO",
                    "PhotographicSensitivity": "ISO",
                    "FocalLength": "焦距",
                    "ExposureBiasValue": "曝光补偿",
                    "Flash": "闪光灯",
                    "WhiteBalance": "白平衡",
                    "MeteringMode": "测光模式",
                    "Orientation": "图片方向",
                    "Software": "编辑软件",
                }

                for key, value in exif.items():

                    tag_name = exif_tags.get(key, str(key))

                    if tag_name in exif_map:
                        display_name = exif_map[tag_name]

                        exif_data.append(
                            (
                                display_name,
                                self.format_exif_value(value)
                            )
                        )

                # GPS 信息
                gps_info = exif.get_ifd(ExifTags.IFD.GPSInfo)

                if gps_info:
                    gps_tags = {
                        value: key
                        for key, value in ExifTags.GPSTAGS.items()
                    }

                    gps_data = {
                        gps_tags.get(key, str(key)): value
                        for key, value in gps_info.items()
                    }

                    gps_latitude = gps_data.get("GPSLatitude")
                    gps_latitude_ref = gps_data.get("GPSLatitudeRef")

                    gps_longitude = gps_data.get("GPSLongitude")
                    gps_longitude_ref = gps_data.get("GPSLongitudeRef")

                    latitude = None
                    longitude = None

                    if isinstance(gps_latitude, (tuple, list)):
                        latitude = self.convert_gps(
                            gps_latitude,
                            gps_latitude_ref
                        )

                    if isinstance(gps_longitude, (tuple, list)):
                        longitude = self.convert_gps(
                            gps_longitude,
                            gps_longitude_ref
                        )

                    if latitude is not None and longitude is not None:
                        exif_data.append(
                            ("GPS 纬度", str(latitude))
                        )
                        exif_data.append(
                            ("GPS 经度", str(longitude))
                        )

            if exif_data:
                self.add_section("拍摄信息（EXIF）", exif_data)
            else:
                self.add_section("拍摄信息（EXIF）", [
                    ("EXIF 信息", "无")
                ])

            # 其他信息
            other_data = [
                ("ICC 色彩配置", "有" if icc else "无"),
                ("动画图片", "是" if is_animated else "否"),
                ("图片帧数", str(frame_count)),
            ]

            if is_animated:
                duration = image.info.get("duration")
                loop = image.info.get("loop")

                other_data.append(
                    (
                        "当前帧间隔",
                        f"{duration} ms" if duration is not None else "未知"
                    )
                )

                other_data.append(
                    (
                        "循环次数",
                        "无限循环"
                        if loop == 0
                        else str(loop) if loop is not None else "未知"
                    )
                )

            self.add_section("其他信息", other_data)

    # 添加信息分组（三列布局）
    def add_section(self, title, items):

        section = QWidget()

        section_layout = QVBoxLayout(section)
        section_layout.setContentsMargins(0, 0, 0, 0)
        section_layout.setSpacing(10)

        # 分组标题
        title_label = QLabel(title)
        title_label.setStyleSheet("""
            font-size: 13px;
            font-weight: bold;
            color: #334155;
            background: transparent;
            border: none;
        """)

        section_layout.addWidget(title_label)

        # 分组分割线
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setFixedHeight(1)
        divider.setStyleSheet("""
            background-color: #edf1f5;
            border: none;
        """)

        section_layout.addWidget(divider)

        # 三列信息布局
        grid_layout = QGridLayout()
        grid_layout.setContentsMargins(0, 2, 0, 0)
        grid_layout.setHorizontalSpacing(24)
        grid_layout.setVerticalSpacing(12)

        for column_index in range(3):
            grid_layout.setColumnStretch(column_index, 1)

        row_index = 0
        column_index = 0

        for name, value in items:

            item_widget = create_info_item(name, value)

            # 文件路径独占一整行
            if name == "文件路径":

                if column_index != 0:
                    row_index += 1

                grid_layout.addWidget(
                    item_widget,
                    row_index,
                    0,
                    1,
                    3
                )

                row_index += 1
                column_index = 0

                continue

            grid_layout.addWidget(
                item_widget,
                row_index,
                column_index
            )

            column_index += 1

            # 当前行放满三项，换到下一行
            if column_index >= 3:
                column_index = 0
                row_index += 1

        section_layout.addLayout(grid_layout)

        self.info_layout.addWidget(section)

    # 清空信息
    def clear_info(self):

        while self.info_layout.count():
            item = self.info_layout.takeAt(0)

            widget = item.widget()

            if widget:
                widget.deleteLater()

    # 空白信息
    def show_empty_info(self):

        self.clear_info()

        # 创建占满右侧内容区域的容器
        empty_container = QWidget()
        empty_container.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        empty_layout = QVBoxLayout(empty_container)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        empty_layout.setSpacing(0)

        # 上方弹性空间
        empty_layout.addStretch(1)

        # 提示文字
        empty_label = QLabel(
            "选择一张图片后\n这里将显示详细属性信息"
        )

        empty_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        empty_label.setWordWrap(True)

        empty_label.setStyleSheet("""
            font-size: 12px;
            color: #94a3b8;
            padding: 30px;
        """)

        empty_layout.addWidget(
            empty_label,
            0,
            Qt.AlignmentFlag.AlignCenter
        )

        # 下方弹性空间
        empty_layout.addStretch(1)

        # 容器占据右侧全部可用空间
        self.info_layout.addWidget(
            empty_container,
            1
        )

    # 打开原图
    def open_image(self):

        if self.image_path:
            QDesktopServices.openUrl(
                QUrl.fromLocalFile(self.image_path)
            )

    # 复制图片路径
    def copy_path(self):

        if not self.image_path:
            return

        QApplication.clipboard().setText(self.image_path)

        # 修改按钮文字
        self.copy_path_button.setText("复制成功")

        # 修改为绿色成功状态
        self.copy_path_button.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: white;
                border: 1px solid #16a34a;
                border-radius: 6px;
                padding: 8px 22px;
                font-size: 12px;
                font-weight: bold;
                text-align: center;
            }

            QPushButton:hover {
                background-color: #15803d;
                border-color: #15803d;
            }

            QPushButton:disabled {
                background-color: #86efac;
                border-color: #86efac;
                color: white;
            }
        """)

        # 重新启动定时器，1.5 秒后恢复
        self.copy_reset_timer.start(1500)

    # 恢复复制按钮
    def reset_copy_button(self):

        if not self.copy_path_button:
            return

        self.copy_path_button.setText("复制路径")

        # 恢复原来的蓝色样式
        self.copy_path_button.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                border: 1px solid #2563eb;
                border-radius: 6px;
                padding: 8px 22px;
                font-size: 12px;
                font-weight: bold;
                text-align: center;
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

    # 格式化 DPI
    @staticmethod
    def format_dpi(dpi: Sequence[Any] | None):

        if not dpi:
            return "无"

        try:
            if len(dpi) < 2:
                return str(dpi)

            return f"{float(dpi[0]):.2f} × {float(dpi[1]):.2f}"

        except (TypeError, ValueError, IndexError):
            return str(dpi)

    # 格式化 EXIF 数值
    @staticmethod
    def format_exif_value(value):

        if isinstance(value, bytes):
            return value.hex().upper()

        if isinstance(value, tuple):
            return ", ".join(
                str(item) for item in value
            )

        try:
            if hasattr(value, "numerator") and hasattr(value, "denominator"):
                if value.denominator == 0:
                    return str(value)

                return f"{float(value):.4g}"

        except (TypeError, ValueError, ZeroDivisionError):
            pass

        return str(value)

    # GPS 坐标转换
    @staticmethod
    def convert_gps(
            value: Sequence[Any] | None,
            direction: str | bytes | None
    ):

        if not value or not direction:
            return None

        try:
            if len(value) < 3:
                return None

            degrees = float(value[0])
            minutes = float(value[1])
            seconds = float(value[2])

            result = degrees + minutes / 60 + seconds / 3600

            if isinstance(direction, bytes):
                direction = direction.decode(
                    "ascii",
                    errors="ignore"
                )

            if direction in ("S", "W"):
                result = -result

            return round(result, 7)

        except (TypeError, ValueError, IndexError):
            return None
