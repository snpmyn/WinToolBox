import json
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen


class HolidayManager:
    API_URL = "https://hi8.com/api/holiday/{year}.json"

    CACHE_EXPIRE_HOURS = 24

    # ============================================================
    # 初始化
    # ============================================================

    def __init__(self, cache_dir=None):

        if cache_dir is None:

            self.cache_dir = (
                    Path.home()
                    / "AppData"
                    / "Local"
                    / "WinToolBox"
                    / "data"
            )

        else:

            self.cache_dir = Path(cache_dir)

        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.last_error = None

        # 记录已经确认没有数据的年份
        self.unavailable_years = set()

    # ============================================================
    # 获取指定年份数据
    # ============================================================

    def get_year(
            self,
            year=None,
            force_update=False,
            allow_network=True
    ):

        if year is None:
            year = date.today().year

        self.last_error = None

        cache_data = self._read_cache(year)

        # --------------------------------------------------------
        # 强制更新
        # --------------------------------------------------------

        if force_update and allow_network:

            # 强制更新时允许重新请求
            self.unavailable_years.discard(year)

            network_data = self._fetch_year(year)

            if network_data is not None:
                self._save_cache(
                    year,
                    network_data
                )

                return network_data

            return cache_data

        # --------------------------------------------------------
        # 缓存有效，直接返回
        # --------------------------------------------------------

        if (
                cache_data is not None
                and not self._is_expired(cache_data)
        ):
            return cache_data

        # --------------------------------------------------------
        # 已确认该年份没有数据，跳过网络请求
        # --------------------------------------------------------

        if year in self.unavailable_years:
            return cache_data

        # --------------------------------------------------------
        # 允许联网时尝试更新
        # --------------------------------------------------------

        if allow_network:

            network_data = self._fetch_year(year)

            if network_data is not None:
                self._save_cache(
                    year,
                    network_data
                )

                return network_data

        # --------------------------------------------------------
        # 网络不可用时返回旧缓存
        # --------------------------------------------------------

        return cache_data

    # ============================================================
    # 联网获取年份数据
    # ============================================================

    def _fetch_year(self, year):

        url = self.API_URL.format(
            year=year
        )

        request = Request(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 "
                    "(Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 "
                    "(KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                "Accept": "application/json"
            }
        )

        try:

            with urlopen(
                    request,
                    timeout=10
            ) as response:

                content = response.read().decode(
                    "utf-8"
                )

            raw_data = json.loads(
                content
            )

            # ----------------------------------------------------
            # 校验数据结构
            # ----------------------------------------------------

            if not isinstance(raw_data, dict):
                raise ValueError("返回数据格式错误")

            if "published" not in raw_data:
                raise ValueError("缺少 published 字段")

            if "days" not in raw_data:
                raise ValueError("缺少 days 字段")

            if not isinstance(raw_data["days"], list):
                raise ValueError("days 字段格式错误")

            days = []

            for item in raw_data["days"]:

                if not isinstance(item, dict):
                    continue

                if not all(
                        key in item
                        for key in (
                                "date",
                                "name",
                                "isOffDay"
                        )
                ):
                    continue

                try:

                    date.fromisoformat(
                        item["date"]
                    )

                except (TypeError, ValueError):
                    continue

                days.append({
                    "date": item["date"],
                    "name": str(item["name"]),
                    "isOffDay": bool(item["isOffDay"])
                })

            result = {
                "year": year,
                "published": bool(raw_data["published"]),
                "days": days,
                "cached_at": datetime.now().isoformat(
                    timespec="seconds"
                )
            }

            print(
                f"[HolidayManager] {year} 年数据联网获取成功"
            )

            return result

        except HTTPError as error:

            if error.code == 404:
                # 记录该年份暂无数据
                self.unavailable_years.add(year)

                self.last_error = (
                    f"{year} 年暂无节假日数据\n"
                    f"可能是数据源尚未发布该年份的数据"
                )

            print(
                f"[HolidayManager] HTTP 请求失败：{error}"
            )

        except URLError as error:

            print(
                f"[HolidayManager] 网络连接失败：{error}"
            )

        except (
                json.JSONDecodeError,
                ValueError,
                TypeError,
                KeyError
        ) as error:

            print(
                f"[HolidayManager] 数据解析失败：{error}"
            )

        except Exception as error:

            print(
                f"[HolidayManager] 获取数据失败：{error}"
            )

        return None

    # ============================================================
    # 读取本地缓存
    # ============================================================

    def _read_cache(self, year):

        cache_file = self._get_cache_file(
            year
        )

        if not cache_file.exists():
            return None

        try:

            with cache_file.open(
                    "r",
                    encoding="utf-8"
            ) as file:

                data = json.load(file)

            if not isinstance(data, dict):
                return None

            if not isinstance(data.get("days"), list):
                return None

            data.setdefault(
                "year",
                year
            )

            data.setdefault(
                "published",
                False
            )

            data.setdefault(
                "cached_at",
                ""
            )

            return data

        except (
                json.JSONDecodeError,
                OSError,
                TypeError
        ) as error:

            print(
                f"[HolidayManager] 读取缓存失败：{error}"
            )

            return None

    # ============================================================
    # 保存本地缓存
    # ============================================================

    def _save_cache(
            self,
            year,
            data
    ):

        cache_file = self._get_cache_file(
            year
        )

        try:

            self.cache_dir.mkdir(
                parents=True,
                exist_ok=True
            )

            with cache_file.open(
                    "w",
                    encoding="utf-8"
            ) as file:

                json.dump(
                    data,
                    file,
                    ensure_ascii=False,
                    indent=4
                )

            print(
                f"[HolidayManager] {year} 年数据缓存成功"
            )

            return True

        except OSError as error:

            print(
                f"[HolidayManager] 保存缓存失败：{error}"
            )

            return False

    # ============================================================
    # 获取缓存文件路径
    # ============================================================

    def _get_cache_file(self, year):

        return self.cache_dir / f"{year}.json"

    # ============================================================
    # 判断缓存是否过期
    # ============================================================

    def _is_expired(self, data):

        cached_at = data.get(
            "cached_at"
        )

        if not cached_at:
            return True

        try:

            cached_time = datetime.fromisoformat(
                cached_at
            )

        except (TypeError, ValueError):
            return True

        return (
                datetime.now() - cached_time
                > timedelta(hours=self.CACHE_EXPIRE_HOURS)
        )

    # ============================================================
    # 获取某一天的信息
    # ============================================================

    def get_day_info(self, target_date):

        if isinstance(target_date, str):

            try:

                target_date = date.fromisoformat(
                    target_date
                )

            except ValueError:

                return None

        if not isinstance(target_date, date):
            return None

        year_data = self.get_year(
            target_date.year
        )

        if not year_data:
            return {
                "date": target_date.isoformat(),
                "name": "",
                "is_holiday": False,
                "is_workday": target_date.weekday() < 5,
                "type": (
                    "weekend"
                    if target_date.weekday() >= 5
                    else "weekday"
                )
            }

        if not year_data.get("published"):
            return {
                "date": target_date.isoformat(),
                "name": "",
                "is_holiday": False,
                "is_workday": target_date.weekday() < 5,
                "type": (
                    "weekend"
                    if target_date.weekday() >= 5
                    else "weekday"
                )
            }

        target_str = target_date.isoformat()

        # 明确检查 days 类型，避免遍历非列表数据
        days = year_data.get("days")

        if not isinstance(days, list):
            days = []

        for item in days:

            if not isinstance(item, dict):
                continue

            if item.get("date") != target_str:
                continue

            if item.get("isOffDay"):
                return {
                    "date": target_str,
                    "name": item.get("name", ""),
                    "is_holiday": True,
                    "is_workday": False,
                    "type": "holiday"
                }

            return {
                "date": target_str,
                "name": item.get("name", ""),
                "is_holiday": False,
                "is_workday": True,
                "type": "makeup"
            }

        if target_date.weekday() >= 5:
            return {
                "date": target_str,
                "name": "周末",
                "is_holiday": False,
                "is_workday": False,
                "type": "weekend"
            }

        return {
            "date": target_str,
            "name": "",
            "is_holiday": False,
            "is_workday": True,
            "type": "weekday"
        }

    # ============================================================
    # 是否为工作日
    # ============================================================

    def is_workday(self, target_date):

        info = self.get_day_info(
            target_date
        )

        if info is None:
            return False

        return info["is_workday"]

    # ============================================================
    # 是否为节假日
    # ============================================================

    def is_holiday(self, target_date):

        info = self.get_day_info(
            target_date
        )

        if info is None:
            return False

        return info["is_holiday"]

    # ============================================================
    # 获取下一个节假日
    # ============================================================

    def get_next_holiday(self, start_date=None):

        if start_date is None:
            start_date = date.today()

        if isinstance(start_date, str):

            try:

                start_date = date.fromisoformat(
                    start_date
                )

            except ValueError:

                return None

        if not isinstance(start_date, date):
            return None

        # 最多向后查找三年
        for year in range(
                start_date.year,
                start_date.year + 3
        ):

            year_data = self.get_year(
                year
            )

            if not year_data:
                continue

            if not year_data.get("published"):
                continue

            candidates = []

            # 明确检查 days 类型，避免遍历非列表数据
            days = year_data.get("days")

            if not isinstance(days, list):
                continue

            for item in days:

                if not isinstance(item, dict):
                    continue

                if not item.get("isOffDay"):
                    continue

                date_value = item.get("date")

                if not isinstance(date_value, str):
                    continue

                try:

                    holiday_date = date.fromisoformat(
                        date_value
                    )

                except (TypeError, ValueError):
                    continue

                if holiday_date < start_date:
                    continue

                candidates.append({
                    "date": holiday_date,
                    "name": item.get("name", "")
                })

            if candidates:
                candidates.sort(
                    key=lambda candidate: candidate["date"]
                )

                result = candidates[0]

                return {
                    "date": result["date"].isoformat(),
                    "name": result["name"],
                    "days_until": (
                            result["date"] - start_date
                    ).days
                }

        return None

    # ============================================================
    # 更新指定年份
    # ============================================================

    def update_year(self, year=None):

        return self.get_year(
            year,
            force_update=True
        )

    # ============================================================
    # 清空缓存
    # ============================================================

    def clear_cache(self, year=None):

        if year is not None:

            # 同时清除该年份的无数据记录
            self.unavailable_years.discard(year)

            cache_file = self._get_cache_file(
                year
            )

            if cache_file.exists():

                try:

                    cache_file.unlink()

                    return True

                except OSError as error:

                    print(
                        f"[HolidayManager] 删除缓存失败：{error}"
                    )

                    return False

            return True

        try:

            for cache_file in self.cache_dir.glob(
                    "*.json"
            ):
                cache_file.unlink()

            # 清除全部无数据年份记录
            self.unavailable_years.clear()

            return True

        except OSError as error:

            print(
                f"[HolidayManager] 清空缓存失败：{error}"
            )

            return False
