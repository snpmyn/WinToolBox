import calendar
from datetime import date, datetime

from PySide6.QtCore import (
    Qt,
    QObject,
    QThread,
    Signal
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFrame,
    QSizePolicy,
    QMessageBox
)

from components.centered_arrow import CenteredArrow
from ui.daily.holiday.holiday_manager import HolidayManager


class HolidayLoadWorker(QObject):
    finished = Signal(object)

    # ============================================================
    # 初始化
    # ============================================================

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

    # ============================================================
    # 加载数据
    # ============================================================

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
                errors.append(
                    self.manager.last_error
                )

        self.finished.emit({
            "data": result,
            "errors": errors
        })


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


class HolidayPage(QWidget):

    # ============================================================
    # 初始化
    # ============================================================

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

        self._initializing = True

        self.setup_ui()

        self.load_cache()

        self.refresh_calendar()
        self.refresh_next_holiday()
        self.refresh_data_status()

        self._initializing = False

        self.load_network_data(
            [
                self.current_year,
                self.current_year + 1
            ]
        )

    # ============================================================
    # 初始化界面
    # ============================================================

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

    # ============================================================
    # 下一个节假日卡片
    # ============================================================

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

        # --------------------------------------------------------
        # 节假日网格
        # --------------------------------------------------------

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

            grid_row = 0
            grid_column = index

            self.holiday_grid.addWidget(
                row,
                grid_row,
                grid_column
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

        # --------------------------------------------------------
        # 月份控制栏
        # --------------------------------------------------------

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

        # --------------------------------------------------------
        # 上一个月按钮
        # --------------------------------------------------------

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

        # --------------------------------------------------------
        # 今天按钮
        # --------------------------------------------------------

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

        # --------------------------------------------------------
        # 下一个月按钮
        # --------------------------------------------------------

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

        # --------------------------------------------------------
        # 星期栏
        # --------------------------------------------------------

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

        # --------------------------------------------------------
        # 日期区域
        # --------------------------------------------------------

        self.day_widgets = []

        for row in range(1, 7):

            for column in range(7):
                cell = QFrame()

                # 修改：取消日期格的最小高度约束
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

        # --------------------------------------------------------
        # 图例
        # --------------------------------------------------------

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

    # ============================================================
    # 底部状态栏
    # ============================================================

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

        # --------------------------------------------------------
        # 数据说明按钮
        # --------------------------------------------------------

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

    # ============================================================
    # 显示数据说明
    # ============================================================

    def show_data_info(self):

        QMessageBox.information(
            self,
            "节假日数据说明",
            "节假日数据加载规则：\n\n"
            "1. 有数据的年份：优先使用本地缓存，缓存有效期为 24 小时。"
            "缓存过期后，再次加载时会尝试联网更新。\n\n"
            "2. 没有数据的年份：首次请求如果返回 HTTP 404，"
            "程序会记录该年份，本次运行期间不再重复请求。\n\n"
            "3. 切换月份：同一年份的数据只需加载一次，"
            "不会因为切换月份而重复请求接口。\n\n"
            "4. 手动更新：点击“更新数据”会强制重新请求接口。\n\n"
            "5. 重启程序：无数据年份的记录会重置，"
            "后续再次访问该年份时会重新尝试获取数据。"
        )

    # ============================================================
    # 读取本地缓存
    # ============================================================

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

    # ============================================================
    # 后台加载网络数据
    # ============================================================

    def load_network_data(
            self,
            years,
            force_update=False
    ):

        if self.thread and self.thread.isRunning():

            self.pending_years.update(
                years
            )

            if force_update:
                self.pending_force_update = True

            return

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

    # ============================================================
    # 数据加载完成
    # ============================================================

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

        if errors:
            QMessageBox.warning(
                self,
                "节假日数据提示",
                "\n".join(errors)
            )

    # ============================================================
    # 线程结束
    # ============================================================

    def on_thread_finished(self):

        self.thread = None
        self.worker = None

        if self.pending_years:
            years = sorted(
                self.pending_years
            )

            force_update = self.pending_force_update

            self.pending_years.clear()
            self.pending_force_update = False

            self.load_network_data(
                years,
                force_update=force_update
            )

            return

        self.refresh_button.setEnabled(True)

    # ============================================================
    # 手动刷新数据
    # ============================================================

    def refresh_data(self):

        self.refresh_button.setEnabled(False)

        self.footer_label.setText(
            "正在更新节假日数据..."
        )

        self.load_network_data(
            [
                self.current_year,
                self.current_year + 1
            ],
            force_update=True
        )

    # ============================================================
    # 更新日历
    # ============================================================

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

        if (
                not self._initializing
                and self.current_year not in self.year_data
        ):
            self.load_network_data(
                [self.current_year]
            )

    # ============================================================
    # 更新单个日期格
    # ============================================================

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

        # --------------------------------------------------------
        # 只有数字时，日期垂直居中
        # 有节假日名称时，保持原来的上下排列
        # --------------------------------------------------------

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

        # --------------------------------------------------------
        # 周末
        # --------------------------------------------------------

        if day_type == "weekend":

            background = "#f1f5f9"
            day_color = "#64748b"

        # --------------------------------------------------------
        # 节假日
        # --------------------------------------------------------

        elif day_type == "holiday":

            background = "#dcfce7"
            border = "#86efac"
            day_color = "#15803d"
            name_color = "#16a34a"

        # --------------------------------------------------------
        # 调休工作日
        # --------------------------------------------------------

        elif day_type == "makeup":

            background = "#fef3c7"
            border = "#fcd34d"
            day_color = "#92400e"
            name_color = "#d97706"

        # --------------------------------------------------------
        # 今天
        # --------------------------------------------------------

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

    # ============================================================
    # 获取本地日期信息
    # ============================================================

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

    # ============================================================
    # 更新近期节假日
    # ============================================================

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

    # ============================================================
    # 更新数据状态
    # ============================================================

    def refresh_data_status(self):

        year_data = self.year_data.get(
            self.current_year
        )

        if not year_data:
            self.footer_label.setText(
                "节假日数据暂不可用"
            )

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

    # ============================================================
    # 上一个月
    # ============================================================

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

    # ============================================================
    # 下一个月
    # ============================================================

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

    # ============================================================
    # 返回今天
    # ============================================================

    def go_today(self):

        self.current_date = date.today()

        self.current_year = self.current_date.year
        self.current_month = self.current_date.month

        self.refresh_calendar()
        self.refresh_next_holiday()
        self.refresh_data_status()
