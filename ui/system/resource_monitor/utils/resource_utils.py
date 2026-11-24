import os


def format_bytes(size):
    """将字节数转换为易读的容量文本。"""

    if size is None:
        return "--"

    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)

    for unit in units:
        if value < 1024 or unit == "TB":
            return f"{value:.2f} {unit}"

        value /= 1024

    return "--"


def normalize_path(path):
    """规范化文件路径。"""

    return os.path.abspath(os.path.normpath(path))
