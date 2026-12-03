"""运行配置：数据库连接串由环境变量提供，不设默认值。"""

import os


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
    return os.environ.get("QMARK_COOKIE_SECURE", "").strip().lower() in {"1", "true", "yes"}
