import sqlite3

_BASE_DIRECTORY_SELECT = """
                         SELECT d.id,
                                d.name,
                                d.path,
                                d.size,
                                EXISTS (SELECT 1
                                        FROM directories c
                                        WHERE c.parent_id = d.id) AS has_children
                         FROM directories d \
                         """


def _open_connection(db_path):
    """打开只读/查询数据库连接并配置行映射。"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_root_directory(db_path):
    """获取根目录节点信息；若数据库不存在或无根节点则返回 None。"""
    if not db_path:
        return None

    conn = _open_connection(db_path)
    try:
        row = conn.execute(
            f"{_BASE_DIRECTORY_SELECT} WHERE d.parent_id IS NULL LIMIT 1"
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_directory_children(db_path, parent_id):
    """按占用空间降序获取指定目录的直接子目录列表。"""
    if not db_path or parent_id is None:
        return []

    conn = _open_connection(db_path)
    try:
        rows = conn.execute(
            f"{_BASE_DIRECTORY_SELECT} WHERE d.parent_id = ? ORDER BY d.size DESC, d.id ASC",
            (parent_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
