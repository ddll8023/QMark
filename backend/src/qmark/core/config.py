"""运行配置：解析 SQLite 数据库路径，环境变量优先。"""

import os
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[3] / "data" / "qmark.db"


def get_db_path() -> Path:
    """返回数据库文件路径；QMARK_DB_PATH 存在时覆盖默认值。"""
    configured = os.environ.get("QMARK_DB_PATH")
    return Path(configured) if configured else DEFAULT_DB_PATH
