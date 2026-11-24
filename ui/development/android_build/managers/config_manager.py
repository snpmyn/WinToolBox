import json
import os
import shutil
from datetime import datetime
from pathlib import Path


class ConfigManager:
    """负责配置 JSON 的读取、校验、原子写入和备份。"""

    @staticmethod
    def read_json_file(path: Path):
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)

    @staticmethod
    def validate_config(data):
        if not isinstance(data, dict):
            raise ValueError("配置文件根节点必须是 JSON 对象")
        if not isinstance(data.get("project_root", "."), str):
            raise ValueError("project_root 必须是字符串")
        variants = data.get("variants", [])
        quick_actions = data.get("quick_actions", [])
        if not isinstance(variants, list):
            raise ValueError("variants 必须是数组")
        if not isinstance(quick_actions, list):
            raise ValueError("quick_actions 必须是数组")
        for index, item in enumerate(variants):
            if not isinstance(item, dict):
                raise ValueError(f"第 {index + 1} 个构建变体格式不正确")
            if not isinstance(item.get("name"), str):
                raise ValueError(f"第 {index + 1} 个构建变体缺少名称")
            if not isinstance(item.get("task"), str):
                raise ValueError(f"第 {index + 1} 个构建变体缺少 task")
            if not isinstance(item.get("apk_path", ""), str):
                raise ValueError(f"第 {index + 1} 个构建变体的 apk_path 必须是字符串")
        for index, item in enumerate(quick_actions):
            if not isinstance(item, dict):
                raise ValueError(f"第 {index + 1} 个快捷指令格式不正确")
            if not isinstance(item.get("name"), str):
                raise ValueError(f"第 {index + 1} 个快捷指令缺少名称")
            if not isinstance(item.get("cmd"), str):
                raise ValueError(f"第 {index + 1} 个快捷指令缺少 cmd")

    @staticmethod
    def write_json_file(data, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_suffix(path.suffix + ".tmp")
        try:
            with open(temp_path, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=4, ensure_ascii=False)
            os.replace(temp_path, path)
        finally:
            if temp_path.exists():
                temp_path.unlink()

    @staticmethod
    def backup_current_config(config_path: Path):
        if not config_path.exists():
            return None
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = config_path.with_name(f"tasks.backup_{timestamp}.json")
        shutil.copy2(config_path, backup_path)
        return backup_path
