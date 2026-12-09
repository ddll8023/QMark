"""运行配置：数据库连接、会话 Cookie 与日志开关统一由环境变量提供。"""

import os

_TRUE_VALUES = {"1", "true", "yes"}
_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
DEFAULT_LOG_RETENTION_DAYS = 30


def get_database_url() -> str:
    """返回 SQLAlchemy 连接串；必须由 QMARK_DATABASE_URL 提供。

    不给缺省值：本地经隧道连服务端库、服务端连本机库，两者主机与端口都不同，
    任何默认值都会在另一侧静默连错库。
    """
    configured = os.environ.get("QMARK_DATABASE_URL", "").strip()
    if configured:
        return configured
    raise RuntimeError(
        "未设置 QMARK_DATABASE_URL。\n"
        "  本地开发：scripts/start-dev.cmd（或 .command）已注入 SQLite 默认值，直接用脚本启动即可；\n"
        "  服务端（MySQL 与后端同机）：\n"
        "    mysql+pymysql://qmark:<password>@127.0.0.1:3306/qmark?charset=utf8mb4\n"
        "  本地开发（隧道把远端 3306 映射到 13306）：\n"
        "    mysql+pymysql://qmark:<password>@127.0.0.1:13306/qmark?charset=utf8mb4"
    )


def cookie_secure() -> bool:
    """会话 Cookie 是否只走 HTTPS；本地 http 必须保持 false，生产置 true。"""
    return os.environ.get("QMARK_COOKIE_SECURE", "").strip().lower() in _TRUE_VALUES


def log_level() -> str:
    """根 logger 级别；写错值回落到 INFO，避免配置失误让排查线索整段丢失。"""
    configured = os.environ.get("QMARK_LOG_LEVEL", "").strip().upper()
    return configured if configured in _LOG_LEVELS else "INFO"


def log_format() -> str:
    """text 供本地阅读，json 供线上采集；只认精确的 json，其余按 text。"""
    return "json" if os.environ.get("QMARK_LOG_FORMAT", "").strip().lower() == "json" else "text"


def log_file() -> str | None:
    """落盘路径；未设置时只输出 stdout，交给部署侧的进程管理收集。"""
    configured = os.environ.get("QMARK_LOG_FILE", "").strip()
    return configured or None


def log_retention_days() -> int:
    """文件日志保留天数（含当天），默认 30；非法值回落默认，避免误删历史。"""
    raw = os.environ.get("QMARK_LOG_RETENTION_DAYS", "").strip()
    if raw.isdigit():
        days = int(raw)
        if 1 <= days <= 365:
            return days
    return DEFAULT_LOG_RETENTION_DAYS


def log_sql() -> bool:
    """是否让 SQLAlchemy 逐条打印 SQL；仅调试用，默认关闭。"""
    return os.environ.get("QMARK_LOG_SQL", "").strip().lower() in _TRUE_VALUES
