from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QPainter, QColor, QPainterPath
from PySide6.QtWidgets import (
    QWidget,
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QProgressBar,
    QSizePolicy,
)

GRID_ROW_HEIGHT = 76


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
