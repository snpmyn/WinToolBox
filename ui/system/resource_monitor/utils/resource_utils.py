import os


def format_bytes(size):
    """将字节数转换为易读的容量文本。"""
    if size is None or isinstance(size, bool):
        return "--"

    try:
        value = float(size)
    except (TypeError, ValueError):
        return "--"

    if value < 0:
        return "--"

    if value < 1024:
        return f"{int(value)} B"

    units = ["KB", "MB", "GB", "TB"]
    value /= 1024.0

    for unit in units:
        if value < 1024.0 or unit == "TB":
            return f"{value:.2f} {unit}"
        value /= 1024.0

    return "--"


def normalize_path(path):
    """规范化文件路径（兼容 Windows 盘符根目录如 'C:'）。"""
    if not path:
        return ""

    raw = str(path).strip()
    if not raw:
        return ""

    # Windows 盘符形式（如 "C:" 或 "c:"）补全路径分隔符，防止 abspath 解析为当前工作目录。
    if len(raw) == 2 and raw[1] == ":" and raw[0].isalpha():
        raw = raw + os.sep

    return os.path.abspath(os.path.normpath(raw))
