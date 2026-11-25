import calendar
from datetime import date, datetime, timedelta

from PySide6.QtCore import (
    Qt,
    QObject,
    QThread,
    Signal,
    QTimer,
    QEvent
)
from PySide6.QtGui import QPainter, QColor, QPainterPath
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFrame,
    QSizePolicy,
    QMessageBox,
    QDialog
)

from components.centered_arrow import CenteredArrow
from ui.daily.holiday.holiday_manager import HolidayManager


# ============================================================
# 圆角不确定进度条
# ============================================================

class RoundedProgressBar(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedHeight(10)

        self._offset = 0

        self._timer = QTimer(self)

        self._timer.setInterval(16)

        self._timer.timeout.connect(
            self.update_progress
        )

    def update_progress(self):
        self._offset += 5

        if self._offset > self.width() + 80:
            self._offset = -80

        self.update()

    def showEvent(self, event):
        super().showEvent(event)

        self._timer.start()

    def hideEvent(self, event):
        self._timer.stop()

        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        rect = self.rect()

        radius = rect.height() / 2

        # 背景槽
        background_path = QPainterPath()

        background_path.addRoundedRect(
            rect,
            radius,
            radius
        )

        painter.fillPath(
            background_path,
            QColor("#e2e8f0")
        )

        # 蓝色移动块
        chunk_width = max(
            60,
            int(rect.width() * 0.28)
        )

        chunk_rect = rect.adjusted(
            self._offset,
            0,
            self._offset + chunk_width - rect.width(),
            0
        )

        chunk_rect.setWidth(chunk_width)

        # 使用圆角路径裁剪，确保移动块两端都是圆角
        chunk_path = QPainterPath()

        chunk_path.addRoundedRect(
            chunk_rect,
            radius,
            radius
        )

        painter.save()

        painter.setClipPath(
            background_path
        )

        painter.fillPath(
            chunk_path,
            QColor("#3b82f6")
        )

        painter.restore()


# ============================================================
# 加载对话框
# ============================================================

class HolidayLoadingDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        self._loading = True
        self._event_filter_installed = False

        self.setWindowTitle("节假日数据")

        # 隐藏右上角系统关闭按钮
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.CustomizeWindowHint
            | Qt.WindowType.WindowTitleHint
        )

        # 使用非模态窗口，避免 Qt 原生模态窗口导致点击外部抖动
        self.setWindowModality(
            Qt.WindowModality.NonModal
        )

        self.setFixedWidth(340)

        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                color: #1e293b;
            }

            QLabel {
                background: transparent;
                color: #334155;
                font-family: "Microsoft YaHei";
                font-size: 13px;
            }

            QPushButton {
                border: none;
                border-radius: 6px;
                background-color: #f1f5f9;
                color: #334155;
                padding: 7px 18px;
            }

            QPushButton:hover {
                background-color: #e2e8f0;
            }
        """)

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            24, 22, 24, 20
        )

        layout.setSpacing(14)

        self.message_label = QLabel(
            "正在加载节假日数据，请稍候..."
        )

        # 单行显示，不自动换行
        self.message_label.setWordWrap(False)

        # 根据内容自动计算宽高，类似 Android wrap_content
        self.message_label.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed
        )

        self.message_label.adjustSize()

        self.message_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(
            self.message_label,
            alignment=Qt.AlignmentFlag.AlignCenter
        )

        self.progress_bar = RoundedProgressBar()

        self.progress_bar.setFixedWidth(280)

        layout.addWidget(
            self.progress_bar,
            alignment=Qt.AlignmentFlag.AlignCenter
        )

        self.error_label = QLabel()

        self.error_label.setWordWrap(True)

        self.error_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.error_label.setStyleSheet("""
            color: #dc2626;
            font-size: 12px;
            background: transparent;
        """)

        self.error_label.hide()

        layout.addWidget(
            self.error_label,
            alignment=Qt.AlignmentFlag.AlignCenter
        )

        self.close_button = QPushButton("关闭")

        self.close_button.clicked.connect(
            self.close
        )

        self.close_button.hide()

        button_layout = QHBoxLayout()

        button_layout.addStretch()

        button_layout.addWidget(
            self.close_button
        )

        layout.addLayout(
            button_layout
        )

    # ========================================================
    # 相对于父页面居中
    # ========================================================

    def center_on_parent(self):

        parent = self.parentWidget()

        if parent is None:
            return

        center = parent.mapToGlobal(
            parent.rect().center()
        )

        self.move(
            center.x() - self.width() // 2,
            center.y() - self.height() // 2
        )

    # ========================================================
    # 显示加载状态
    # ========================================================

    def show_loading(self):

        self._loading = True

        self.setWindowModality(
            Qt.WindowModality.NonModal
        )

        self.message_label.setText(
            "正在加载节假日数据，请稍候..."
        )

        # 文字内容变化后重新计算尺寸
        self.message_label.adjustSize()

        self.progress_bar.show()

        self.error_label.clear()
        self.error_label.hide()

        self.close_button.hide()

        self.adjustSize()

        self.install_outside_click_filter()

        self.show()

        self.center_on_parent()

    # ========================================================
    # 显示失败状态
    # ========================================================

    def show_failure(self, errors):

        self._loading = False

        self.setWindowModality(
            Qt.WindowModality.NonModal
        )

        self.message_label.setText(
            "节假日数据加载失败"
        )

        self.message_label.adjustSize()

        self.progress_bar.hide()

        # 清理错误信息中的 ❌
        clean_errors = []

        for error in errors:

            error_text = str(error)

            error_text = error_text.replace(
                "❌",
                ""
            ).strip()

            error_text = error_text.lstrip(
                "：: "
            ).strip()

            if error_text:
                clean_errors.append(error_text)

        error_text = "\n".join(
            clean_errors
        )

        self.error_label.setText(
            error_text or "暂时无法获取节假日数据，请稍后重试。"
        )

        self.error_label.show()

        self.close_button.show()

        self.adjustSize()

        self.install_outside_click_filter()

        if not self.isVisible():
            self.show()

        self.center_on_parent()

    # ========================================================
    # 加载成功，关闭弹框
    # ========================================================

    def finish_success(self):

        self._loading = False

        self.remove_outside_click_filter()

        self.close()

    # ========================================================
    # 安装外部点击监听
    # ========================================================

    def install_outside_click_filter(self):

        if self._event_filter_installed:
            return

        app = QApplication.instance()

        if app is None:
            return

        app.installEventFilter(
            self
        )

        self._event_filter_installed = True

    # ========================================================
    # 移除外部点击监听
    # ========================================================

    def remove_outside_click_filter(self):

        if not self._event_filter_installed:
            return

        app = QApplication.instance()

        if app:
            app.removeEventFilter(self)

        self._event_filter_installed = False

    # ========================================================
    # 事件过滤
    # ========================================================

    def eventFilter(self, watched, event):

        if event.type() != QEvent.Type.MouseButtonPress:
            return False

        if not self.isVisible():
            return False

        widget = QApplication.widgetAt(
            event.globalPosition().toPoint()
        )

        current = widget

        inside_dialog = False

        while current is not None:

            if current is self:
                inside_dialog = True
                break

            current = current.parentWidget()

        # 点击弹框内部，不拦截
        if inside_dialog:
            return False

        # 加载期间点击外部：
        # 拦截事件，不让底层页面响应，也不触发弹框关闭
        if self._loading:
            return True

        # 加载失败后点击外部，关闭弹框
        self.close()

        # 允许事件继续传递
        return False

    # ========================================================
    # 关闭事件
    # ========================================================

    def closeEvent(self, event):

        if self._loading:
            event.ignore()
            return

        self.remove_outside_click_filter()

        event.accept()


# ============================================================
# 后台加载线程
# ============================================================

class HolidayLoadWorker(QObject):
    finished = Signal(object)

    # ========================================================
    # 初始化
    # ========================================================

    def __init__(
            self,
            manager,
            years,
            force_update=False
    ):

        super().__init__()

        self.manager = manager
        self.years = years
        self.force_update = force_update

    # ========================================================
    # 加载数据
    # ========================================================

    def run(self):

        result = {}
        errors = []

        for year in self.years:

            data = self.manager.get_year(
                year,
                force_update=self.force_update
            )

            if data:
                result[year] = data

            if self.manager.last_error:

                error_text = str(
                    self.manager.last_error
                )

                error_text = error_text.replace(
                    "❌",
                    ""
                ).strip()

                error_text = error_text.lstrip(
                    "：: "
                ).strip()

                if error_text:
                    errors.append(error_text)

        self.finished.emit({
            "data": result,
            "errors": errors
        })


# ============================================================
# 图例
# ============================================================

def add_legend_item(
        layout,
        background,
        color,
        text
):
    item_layout = QHBoxLayout()

    item_layout.setSpacing(5)

    dot = QLabel()

    dot.setFixedSize(12, 12)

    dot.setStyleSheet(
        f"""
        background-color: {background};
        border: 1px solid {color};
        border-radius: 6px;
        """
    )

    label = QLabel(text)

    label.setStyleSheet("""
        color: #64748b;
        font-size: 12px;
        background: transparent;
    """)

    item_layout.addWidget(dot)
    item_layout.addWidget(label)

    layout.addLayout(
        item_layout
    )


# ============================================================
# 星期文字
# ============================================================

def get_weekday_text(target_date):
    weekdays = [
        "星期一",
        "星期二",
        "星期三",
        "星期四",
        "星期五",
        "星期六",
        "星期日"
    ]

    return weekdays[
        target_date.weekday()
    ]


# ============================================================
# 假日页面
# ============================================================

class HolidayPage(QWidget):

    # ========================================================
    # 初始化
    # ========================================================

    def __init__(self, parent=None):

        super().__init__(parent)

        # 限制页面垂直尺寸提示，避免撑大外层窗口
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Ignored
        )

        self.today_button = None
        self.next_holiday_card = None
        self.footer_label = None
        self.day_widgets = None
        self.info_button = None
        self.calendar_card = None
        self.calendar_grid = None
        self.next_button = None
        self.previous_button = None
        self.holiday_grid = None
        self.month_label = None
        self.holiday_rows = None
        self.main_layout = None
        self.refresh_button = None

        self.manager = HolidayManager()

        self.current_date = date.today()

        self.current_year = self.current_date.year
        self.current_month = self.current_date.month

        self.year_data = {}

        self.thread = None
        self.worker = None

        self.pending_years = set()
        self.pending_force_update = False

        # 排队请求是否需要显示加载框
        self.pending_show_dialog = False

        # 当前批次正在加载的年份
        self._active_years = set()

        # 当前批次是否需要显示加载框
        self._active_show_dialog = False

        # 当前加载流程是否曾经要求显示加载框
        self._load_dialog_requested = False

        # 当前批次累计的错误
        self._load_errors = []

        # 加载对话框
        self.loading_dialog = None

        # 正在重新检查磁盘缓存
        self._checking_cache = False

        self._initializing = True

        self.setup_ui()

        self.load_cache()

        self.refresh_calendar()
        self.refresh_next_holiday()
        self.refresh_data_status()

        self._initializing = False

        # 不在构造函数中启动网络请求。
        # 只有页面真正显示后才检查缓存。

    # ========================================================
    # 页面显示事件
    # ========================================================

    def showEvent(self, event):

        super().showEvent(event)

        # 每次进入页面都重新读取磁盘缓存
        self._checking_cache = True

        self.load_cache()

        self.refresh_calendar()
        self.refresh_next_holiday()
        self.refresh_data_status()

        self._checking_cache = False

        # 缓存检查完成后，再决定是否需要联网
        QTimer.singleShot(
            0,
            self.start_initial_load
        )

    # ========================================================
    # 页面隐藏事件
    # ========================================================

    def hideEvent(self, event):

        super().hideEvent(event)

    # ========================================================
    # 判断缓存是否有效（24小时）
    # ========================================================

    def is_cache_valid(self, year):

        year_data = self.year_data.get(year)

        if not year_data:
            return False

        cached_at = year_data.get("cached_at")

        if not cached_at:
            return False

        try:

            cached_time = datetime.fromisoformat(
                cached_at
            )

            now = (
                datetime.now(cached_time.tzinfo)
                if cached_time.tzinfo
                else datetime.now()
            )

            return (
                    now - cached_time
                    < timedelta(
                hours=self.manager.CACHE_EXPIRE_HOURS
            )
            )

        except (TypeError, ValueError):

            return False

    # ========================================================
    # 每次进入页面时检查缓存
    # ========================================================

    def start_initial_load(self):

        if not self.isVisible():
            return

        years = [
            self.current_year,
            self.current_year + 1
        ]

        # 只加载缓存不存在或超过24小时的年份
        years_to_load = [
            year
            for year in years
            if not self.is_cache_valid(year)
        ]

        # 缓存都有效，不执行任何加载逻辑
        if not years_to_load:
            return

        # 只要需要加载，就显示加载框
        self.load_network_data(
            years_to_load,
            show_dialog=True
        )

    # ========================================================
    # 创建加载框
    # ========================================================

    def ensure_loading_dialog(self):

        if self.loading_dialog is None:
            self.loading_dialog = HolidayLoadingDialog(
                self
            )

        return self.loading_dialog

    # ========================================================
    # 初始化界面
    # ========================================================

    def setup_ui(self):

        self.setStyleSheet("""
            QWidget {
                background-color: #f5f7fb;
                color: #1e293b;
                font-family: "Microsoft YaHei";
            }

            QPushButton {
                border: none;
                border-radius: 6px;
                background-color: #ffffff;
                color: #334155;
                padding: 8px 14px;
            }

            QPushButton:hover {
                background-color: #e8eef7;
            }

            QPushButton:pressed {
                background-color: #dbeafe;
            }
        """)

        self.main_layout = QVBoxLayout(self)

        self.main_layout.setContentsMargins(
            0, 0, 0, 0
        )

        self.main_layout.setSpacing(16)

        self.create_next_holiday_card()
        self.create_calendar_card()
        self.create_footer()

    # ========================================================
    # 下一个节假日卡片
    # ========================================================

    def create_next_holiday_card(self):

        self.next_holiday_card = QFrame()

        self.next_holiday_card.setObjectName(
            "nextHolidayCard"
        )

        self.next_holiday_card.setStyleSheet("""
            QFrame#nextHolidayCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
        """)

        card_layout = QVBoxLayout(
            self.next_holiday_card
        )

        card_layout.setContentsMargins(
            22, 16, 22, 16
        )

        card_layout.setSpacing(10)

        title = QLabel(
            "近期节假日"
        )

        title.setStyleSheet("""
            color: #64748b;
            font-size: 13px;
            background: transparent;
        """)

        card_layout.addWidget(title)

        self.holiday_grid = QGridLayout()

        self.holiday_grid.setHorizontalSpacing(10)
        self.holiday_grid.setVerticalSpacing(8)

        self.holiday_rows = []

        for index in range(4):
            row = QFrame()

            row.setStyleSheet("""
                QFrame {
                    background-color: #f8fafc;
                    border: none;
                    border-radius: 6px;
                }
            """)

            row_layout = QVBoxLayout(row)

            row_layout.setContentsMargins(
                12, 8, 12, 8
            )

            row_layout.setSpacing(5)

            name_label = QLabel()

            name_label.setStyleSheet("""
                color: #16a34a;
                font-size: 15px;
                font-weight: bold;
                background: transparent;
            """)

            date_label = QLabel()

            date_label.setStyleSheet("""
                color: #64748b;
                font-size: 12px;
                background: transparent;
            """)

            countdown_label = QLabel()

            countdown_label.setStyleSheet("""
                color: #16a34a;
                font-size: 13px;
                font-weight: bold;
                background: transparent;
            """)

            row_layout.addWidget(name_label)
            row_layout.addWidget(date_label)
            row_layout.addWidget(countdown_label)

            self.holiday_grid.addWidget(
                row,
                0,
                index
            )

            self.holiday_rows.append({
                "row": row,
                "name": name_label,
                "date": date_label,
                "countdown": countdown_label
            })

        card_layout.addLayout(
            self.holiday_grid
        )

        self.main_layout.addWidget(
            self.next_holiday_card
        )

    # ============================================================
    # 月历卡片
    # ============================================================

    def create_calendar_card(self):

        self.calendar_card = QFrame()

        self.calendar_card.setObjectName(
            "calendarCard"
        )

        self.calendar_card.setStyleSheet("""
            QFrame#calendarCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
        """)

        card_layout = QVBoxLayout(
            self.calendar_card
        )

        card_layout.setContentsMargins(
            20, 18, 20, 18
        )

        card_layout.setSpacing(14)

        # ----------------------------------------------------
        # 月份控制栏
        # ----------------------------------------------------

        month_layout = QHBoxLayout()

        self.month_label = QLabel()

        self.month_label.setStyleSheet("""
            font-size: 19px;
            font-weight: bold;
            color: #1e293b;
            background: transparent;
        """)

        month_layout.addWidget(
            self.month_label
        )

        month_layout.addStretch()

        # ----------------------------------------------------
        # 上一个月按钮
        # ----------------------------------------------------

        self.previous_button = QPushButton()

        self.previous_button.setFixedSize(
            44, 40
        )

        self.previous_button.setStyleSheet("""
            QPushButton {
                padding: 0px;
            }
        """)

        previous_layout = QVBoxLayout(
            self.previous_button
        )

        previous_layout.setContentsMargins(
            0, 0, 0, 0
        )

        previous_layout.setSpacing(0)

        previous_arrow = CenteredArrow(
            "left"
        )

        previous_layout.addWidget(
            previous_arrow
        )

        self.previous_button.clicked.connect(
            self.previous_month
        )

        # ----------------------------------------------------
        # 今天按钮
        # ----------------------------------------------------

        self.today_button = QPushButton()

        self.today_button.setFixedSize(
            64, 40
        )

        self.today_button.setStyleSheet("""
            QPushButton {
                padding: 0px;
            }
        """)

        today_layout = QVBoxLayout(
            self.today_button
        )

        today_layout.setContentsMargins(
            0, 0, 0, 0
        )

        today_layout.setSpacing(0)

        today_label = QLabel("今天")

        today_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        today_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        today_label.setStyleSheet("""
            QLabel {
                font-size: 13px;
                font-weight: normal;
                color: #334155;
                background: transparent;
                border: none;
            }
        """)

        today_layout.addWidget(
            today_label
        )

        self.today_button.clicked.connect(
            self.go_today
        )

        # ----------------------------------------------------
        # 下一个月按钮
        # ----------------------------------------------------

        self.next_button = QPushButton()

        self.next_button.setFixedSize(
            44, 40
        )

        self.next_button.setStyleSheet("""
            QPushButton {
                padding: 0px;
            }
        """)

        next_layout = QVBoxLayout(
            self.next_button
        )

        next_layout.setContentsMargins(
            0, 0, 0, 0
        )

        next_layout.setSpacing(0)

        next_arrow = CenteredArrow(
            "right"
        )

        next_layout.addWidget(
            next_arrow
        )

        self.next_button.clicked.connect(
            self.next_month
        )

        month_layout.addWidget(
            self.previous_button
        )

        month_layout.addWidget(
            self.today_button
        )

        month_layout.addWidget(
            self.next_button
        )

        card_layout.addLayout(
            month_layout
        )

        # ----------------------------------------------------
        # 星期栏
        # ----------------------------------------------------

        self.calendar_grid = QGridLayout()

        self.calendar_grid.setSpacing(6)

        weekdays = [
            "一",
            "二",
            "三",
            "四",
            "五",
            "六",
            "日"
        ]

        for index, weekday in enumerate(weekdays):
            label = QLabel(
                weekday
            )

            label.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            label.setFixedHeight(30)

            label.setStyleSheet("""
                color: #64748b;
                font-size: 13px;
                background: transparent;
            """)

            self.calendar_grid.addWidget(
                label,
                0,
                index
            )

        card_layout.addLayout(
            self.calendar_grid
        )

        # ----------------------------------------------------
        # 日期区域
        # ----------------------------------------------------

        self.day_widgets = []

        for row in range(1, 7):

            for column in range(7):
                cell = QFrame()

                # 取消日期格的最小高度约束
                cell.setMinimumHeight(0)

                cell.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Expanding
                )

                cell.setStyleSheet("""
                    QFrame {
                        background-color: #f8fafc;
                        border: 1px solid #e2e8f0;
                        border-radius: 8px;
                    }
                """)

                cell_layout = QVBoxLayout(cell)

                cell_layout.setContentsMargins(
                    4, 4, 4, 4
                )

                cell_layout.setSpacing(2)

                day_label = QLabel()

                day_label.setAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                day_label.setStyleSheet("""
                    font-size: 14px;
                    color: #334155;
                    background: transparent;
                    border: none;
                """)

                name_label = QLabel()

                name_label.setAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                name_label.setStyleSheet("""
                    font-size: 10px;
                    color: #64748b;
                    background: transparent;
                    border: none;
                """)

                cell_layout.addWidget(day_label)
                cell_layout.addWidget(name_label)

                self.calendar_grid.addWidget(
                    cell,
                    row,
                    column
                )

                self.day_widgets.append({
                    "cell": cell,
                    "day": day_label,
                    "name": name_label
                })

        # ----------------------------------------------------
        # 图例
        # ----------------------------------------------------

        legend_layout = QHBoxLayout()

        legend_layout.setSpacing(16)

        legend_layout.addStretch()

        add_legend_item(
            legend_layout,
            "#dcfce7",
            "#16a34a",
            "节假日"
        )

        add_legend_item(
            legend_layout,
            "#fef3c7",
            "#d97706",
            "调休上班"
        )

        add_legend_item(
            legend_layout,
            "#f1f5f9",
            "#64748b",
            "周末"
        )

        legend_layout.addStretch()

        card_layout.addLayout(
            legend_layout
        )

        self.main_layout.addWidget(
            self.calendar_card,
            1
        )

    # ========================================================
    # 底部状态栏
    # ========================================================

    def create_footer(self):

        footer_layout = QHBoxLayout()

        self.footer_label = QLabel(
            "节假日数据加载中..."
        )

        self.footer_label.setStyleSheet("""
            color: #94a3b8;
            font-size: 11px;
            background: transparent;
        """)

        footer_layout.addWidget(
            self.footer_label
        )

        footer_layout.addStretch()

        # ----------------------------------------------------
        # 数据说明按钮
        # ----------------------------------------------------

        self.info_button = QPushButton(
            "数据说明"
        )

        self.info_button.clicked.connect(
            self.show_data_info
        )

        footer_layout.addWidget(
            self.info_button
        )

        self.refresh_button = QPushButton(
            "♻️ 更新数据"
        )

        self.refresh_button.clicked.connect(
            self.refresh_data
        )

        footer_layout.addWidget(
            self.refresh_button
        )

        self.main_layout.addLayout(
            footer_layout
        )

    # ========================================================
    # 显示数据说明
    # ========================================================

    def show_data_info(self):

        QMessageBox.information(
            self,
            "节假日数据说明",
            "关于节假日数据：\n\n"
            "1. 数据缓存：已获取的节假日数据会保存在本地，"
            "缓存有效期为 24 小时。有效期内优先使用本地数据，"
            "无需重复联网获取。\n\n"
            "2. 自动更新：进入节假日页面时，程序会自动检查数据状态。"
            "如果本地没有数据或缓存已过期，会尝试联网获取最新数据。\n\n"
            "3. 数据获取失败：如果暂时无法获取某一年的节假日数据，"
            "程序会记录本次获取结果，避免短时间内重复请求。"
            "重新启动程序后，会再次尝试获取。\n\n"
            "4. 手动更新：点击“更新数据”，可以主动重新获取"
            "当前年份及下一年的节假日数据。\n\n"
            "5. 数据来源：节假日安排以官方发布信息为准，"
            "网络数据仅供日常查询参考。"
        )

    # ========================================================
    # 读取本地缓存
    # ========================================================

    def load_cache(self):

        years = {
            self.current_year,
            self.current_year + 1,
            self.current_year + 2
        }

        for year in years:

            data = self.manager.get_year(
                year,
                allow_network=False
            )

            if data:

                self.year_data[year] = data

            else:

                # 磁盘缓存不存在或读取失败时，
                # 同时清除内存中的旧数据，避免继续使用旧缓存
                self.year_data.pop(
                    year,
                    None
                )

    # ========================================================
    # 后台加载网络数据
    # ========================================================

    def load_network_data(
            self,
            years,
            force_update=False,
            show_dialog=False
    ):

        # 页面没有显示时，不执行网络请求
        if not self.isVisible():
            return

        years = set(years)

        if not years:
            return

        # ----------------------------------------------------
        # 当前线程正在运行
        # ----------------------------------------------------

        if self.thread and self.thread.isRunning():

            # 已经在加载的普通请求不重复排队。
            # 但强制更新必须排队，不能被当前普通请求吞掉。
            if force_update:

                self.pending_years.update(years)

                self.pending_force_update = True

            else:

                self.pending_years.update(
                    years - self._active_years
                )

            # 排队请求中只要有一个要求显示加载框，
            # 后续批次就保留这个要求。
            if show_dialog:
                self.pending_show_dialog = True

            return

        # ----------------------------------------------------
        # 开始一个新的加载流程
        # ----------------------------------------------------

        self._load_errors = []

        self._load_dialog_requested = False

        self.start_load_batch(
            years,
            force_update,
            show_dialog
        )

    # ========================================================
    # 启动一个加载批次
    # ========================================================

    def start_load_batch(
            self,
            years,
            force_update=False,
            show_dialog=False
    ):

        years = sorted(set(years))

        if not years:
            return

        self._active_years = set(years)

        self._active_show_dialog = show_dialog

        if show_dialog:
            self._load_dialog_requested = True

            dialog = self.ensure_loading_dialog()

            dialog.show_loading()

        self.refresh_button.setEnabled(False)

        self.thread = QThread(self)

        self.worker = HolidayLoadWorker(
            self.manager,
            years,
            force_update
        )

        self.worker.moveToThread(
            self.thread
        )

        self.thread.started.connect(
            self.worker.run
        )

        self.worker.finished.connect(
            self.on_data_loaded
        )

        self.worker.finished.connect(
            self.thread.quit
        )

        self.worker.finished.connect(
            self.worker.deleteLater
        )

        self.thread.finished.connect(
            self.thread.deleteLater
        )

        self.thread.finished.connect(
            self.on_thread_finished
        )

        self.thread.start()

    # ========================================================
    # 数据加载完成
    # ========================================================

    def on_data_loaded(self, result):

        self.year_data.update(
            result["data"]
        )

        self.refresh_calendar()
        self.refresh_next_holiday()
        self.refresh_data_status()

        errors = result.get(
            "errors",
            []
        )

        self._load_errors.extend(
            errors
        )

    # ========================================================
    # 线程结束
    # ========================================================

    def on_thread_finished(self):

        self.thread = None
        self.worker = None

        self._active_years.clear()

        self._active_show_dialog = False

        # ----------------------------------------------------
        # 有排队请求，继续加载
        # ----------------------------------------------------

        if self.pending_years:
            years = sorted(
                self.pending_years
            )

            force_update = self.pending_force_update
            show_dialog = self.pending_show_dialog

            self.pending_years.clear()
            self.pending_force_update = False
            self.pending_show_dialog = False

            self.start_load_batch(
                years,
                force_update,
                show_dialog
            )

            return

        # ----------------------------------------------------
        # 所有加载任务结束
        # ----------------------------------------------------

        self.refresh_button.setEnabled(True)

        if self._load_errors:

            if self._load_dialog_requested:
                self.ensure_loading_dialog().show_failure(
                    self._load_errors
                )

            self.footer_label.setText(
                "部分节假日数据加载失败"
            )

            # 加载失败：红色
            self.footer_label.setStyleSheet("""
                color: #dc2626;
                font-size: 11px;
                background: transparent;
            """)

        else:

            if self._load_dialog_requested and self.loading_dialog:
                self.loading_dialog.finish_success()

            self.refresh_data_status()

        self._load_dialog_requested = False

    # ========================================================
    # 手动刷新数据
    # ========================================================

    def refresh_data(self):

        self.refresh_button.setEnabled(False)

        self.footer_label.setText(
            "正在更新节假日数据..."
        )

        self.footer_label.setStyleSheet("""
            color: #94a3b8;
            font-size: 11px;
            background: transparent;
        """)

        self.load_network_data(
            [
                self.current_year,
                self.current_year + 1
            ],
            force_update=True,
            show_dialog=True
        )

    # ========================================================
    # 更新日历
    # ========================================================

    def refresh_calendar(self):

        self.month_label.setText(
            f"{self.current_year} 年 {self.current_month} 月"
        )

        calendar_data = calendar.monthcalendar(
            self.current_year,
            self.current_month
        )

        for index, widget in enumerate(self.day_widgets):

            row = index // 7
            column = index % 7

            cell_date = None

            if row < len(calendar_data):

                day_number = calendar_data[row][column]

                if day_number:
                    cell_date = date(
                        self.current_year,
                        self.current_month,
                        day_number
                    )

            if cell_date is None:
                widget["day"].setText("")
                widget["name"].setText("")

                widget["cell"].setStyleSheet("""
                    QFrame {
                        background-color: #ffffff;
                        border: 1px solid transparent;
                    }
                """)

                continue

            self.update_day_cell(
                widget,
                cell_date
            )

        # 当前年份没有数据时，尝试加载。
        # 只要需要联网，就显示加载框。
        # 页面未显示或正在重新检查缓存时不发起网络请求。
        if (
                not self._initializing
                and not self._checking_cache
                and self.current_year not in self.year_data
                and self.current_year not in self.manager.unavailable_years
                and self.isVisible()
        ):
            self.load_network_data(
                [self.current_year],
                show_dialog=True
            )

    # ========================================================
    # 更新单个日期格
    # ========================================================

    def update_day_cell(
            self,
            widget,
            target_date
    ):

        widget["day"].setText(
            str(target_date.day)
        )

        info = self.get_local_day_info(
            target_date
        )

        name = info["name"]
        day_type = info["type"]

        widget["name"].setText(name)

        # ----------------------------------------------------
        # 只有数字时，日期垂直居中
        # 有节假日名称时，保持原来的上下排列
        # ----------------------------------------------------

        if name:

            widget["name"].show()

            widget["cell"].layout().setStretch(
                0,
                0
            )

        else:

            widget["name"].hide()

            widget["cell"].layout().setStretch(
                0,
                1
            )

        background = "#f8fafc"
        border = "#e2e8f0"
        day_color = "#334155"
        name_color = "#64748b"

        # ----------------------------------------------------
        # 周末
        # ----------------------------------------------------

        if day_type == "weekend":

            background = "#f1f5f9"
            day_color = "#64748b"

        # ----------------------------------------------------
        # 节假日
        # ----------------------------------------------------

        elif day_type == "holiday":

            background = "#dcfce7"
            border = "#86efac"
            day_color = "#15803d"
            name_color = "#16a34a"

        # ----------------------------------------------------
        # 调休工作日
        # ----------------------------------------------------

        elif day_type == "makeup":

            background = "#fef3c7"
            border = "#fcd34d"
            day_color = "#92400e"
            name_color = "#d97706"

        # ----------------------------------------------------
        # 今天
        # ----------------------------------------------------

        if target_date == date.today():

            border = "#3b82f6"

            widget["day"].setStyleSheet("""
                font-size: 14px;
                font-weight: bold;
                color: #2563eb;
                background: transparent;
                border: none;
            """)

        else:

            widget["day"].setStyleSheet(
                f"""
                font-size: 14px;
                color: {day_color};
                background: transparent;
                border: none;
                """
            )

        widget["name"].setStyleSheet(
            f"""
            font-size: 10px;
            color: {name_color};
            background: transparent;
            border: none;
            """
        )

        widget["cell"].setStyleSheet(
            f"""
            QFrame {{
                background-color: {background};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            """
        )

    # ========================================================
    # 获取本地日期信息
    # ========================================================

    def get_local_day_info(self, target_date):

        year_data = self.year_data.get(
            target_date.year
        )

        if year_data is None:

            if target_date.weekday() >= 5:
                return {
                    "name": "周末",
                    "type": "weekend"
                }

            return {
                "name": "",
                "type": "weekday"
            }

        if not year_data.get("published"):

            if target_date.weekday() >= 5:
                return {
                    "name": "周末",
                    "type": "weekend"
                }

            return {
                "name": "",
                "type": "weekday"
            }

        target_str = target_date.isoformat()

        days = year_data.get("days") or []

        for item in days:

            if item["date"] != target_str:
                continue

            if item["isOffDay"]:
                return {
                    "name": item["name"],
                    "type": "holiday"
                }

            return {
                "name": "调休",
                "type": "makeup"
            }

        if target_date.weekday() >= 5:
            return {
                "name": "周末",
                "type": "weekend"
            }

        return {
            "name": "",
            "type": "weekday"
        }

    # ========================================================
    # 更新近期节假日
    # ========================================================

    def refresh_next_holiday(self):

        today = date.today()

        candidates = []

        for year in (
                today.year,
                today.year + 1,
                today.year + 2
        ):

            year_data = self.year_data.get(
                year
            )

            if year_data is None:
                continue

            if not year_data.get("published"):
                continue

            year_holidays = {}

            days = year_data.get("days") or []

            for item in days:

                if not item["isOffDay"]:
                    continue

                try:

                    holiday_date = date.fromisoformat(
                        item["date"]
                    )

                except (TypeError, ValueError):

                    continue

                if holiday_date < today:
                    continue

                holiday_name = item["name"]

                if not holiday_name:
                    continue

                key = (
                    year,
                    holiday_name
                )

                if key not in year_holidays:

                    year_holidays[key] = {
                        "date": holiday_date,
                        "name": holiday_name
                    }

                elif holiday_date < year_holidays[key]["date"]:

                    year_holidays[key]["date"] = holiday_date

            candidates.extend(
                year_holidays.values()
            )

        candidates.sort(
            key=lambda candidate: candidate["date"]
        )

        for index, row in enumerate(self.holiday_rows):

            if index >= len(candidates):
                row["row"].hide()

                continue

            holiday = candidates[index]

            holiday_date = holiday["date"]

            days_until = (
                    holiday_date - today
            ).days

            row["row"].show()

            row["name"].setText(
                holiday["name"]
            )

            row["date"].setText(
                holiday_date.strftime("%Y 年 %m 月 %d 日")
                + " · "
                + get_weekday_text(holiday_date)
            )

            if days_until == 0:

                countdown_text = "今天"

            else:

                countdown_text = f"还有 {days_until} 天"

            row["countdown"].setText(
                countdown_text
            )

        if not candidates:

            self.holiday_rows[0]["row"].show()

            self.holiday_rows[0]["name"].setText(
                "暂无数据"
            )

            self.holiday_rows[0]["date"].setText(
                "等待节假日数据更新"
            )

            self.holiday_rows[0]["countdown"].setText(
                "--"
            )

            for row in self.holiday_rows[1:]:
                row["row"].hide()

    # ========================================================
    # 更新数据状态
    # ========================================================

    def refresh_data_status(self):

        year_data = self.year_data.get(
            self.current_year
        )

        if not year_data:
            self.footer_label.setText(
                "节假日数据暂不可用"
            )

            # 数据不可用：红色
            self.footer_label.setStyleSheet("""
                color: #dc2626;
                font-size: 11px;
                background: transparent;
            """)

            return

        cached_at = year_data.get(
            "cached_at"
        )

        if cached_at:

            try:

                cached_time = datetime.fromisoformat(
                    cached_at
                )

                self.footer_label.setText(
                    "数据更新时间："
                    + cached_time.strftime("%Y-%m-%d %H:%M")
                )

            except (TypeError, ValueError):

                self.footer_label.setText(
                    "节假日数据已加载"
                )

        else:

            self.footer_label.setText(
                "节假日数据已加载"
            )

        # 数据加载成功：绿色
        self.footer_label.setStyleSheet("""
            color: #16a34a;
            font-size: 11px;
            background: transparent;
        """)

    # ========================================================
    # 上一个月
    # ========================================================

    def previous_month(self):

        if self.current_month == 1:

            self.current_year -= 1
            self.current_month = 12

        else:

            self.current_month -= 1

        day = min(
            self.current_date.day,
            calendar.monthrange(
                self.current_year,
                self.current_month
            )[1]
        )

        self.current_date = date(
            self.current_year,
            self.current_month,
            day
        )

        self.refresh_calendar()
        self.refresh_next_holiday()
        self.refresh_data_status()

    # ========================================================
    # 下一个月
    # ========================================================

    def next_month(self):

        if self.current_month == 12:

            self.current_year += 1
            self.current_month = 1

        else:

            self.current_month += 1

        day = min(
            self.current_date.day,
            calendar.monthrange(
                self.current_year,
                self.current_month
            )[1]
        )

        self.current_date = date(
            self.current_year,
            self.current_month,
            day
        )

        self.refresh_calendar()
        self.refresh_next_holiday()
        self.refresh_data_status()

    # ========================================================
    # 返回今天
    # ========================================================

    def go_today(self):

        self.current_date = date.today()

        self.current_year = self.current_date.year
        self.current_month = self.current_date.month

        self.refresh_calendar()
        self.refresh_next_holiday()
        self.refresh_data_status()
