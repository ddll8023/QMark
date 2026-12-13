"""Alembic 迁移环境：连接串与模型元数据都取自应用侧，避免 ini 与代码两处配置漂移。

连接串只由 QMARK_DATABASE_URL 提供，与后端启动走同一套解析逻辑；
对哪个库执行迁移，取决于运行命令时该变量的取值。
"""

from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# 未以 editable 方式安装项目时也能运行：把 backend/src 放进导入路径。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# 显式导入全部业务模型：Base 本身不导入业务模块，不导入则 target_metadata 为空，
# autogenerate 会把所有表当成「需要删除」。
import qmark.modules.auth.models  # noqa: F401,E402
import qmark.modules.books.models  # noqa: F401,E402
import qmark.modules.categories.models  # noqa: F401,E402
import qmark.modules.documents.models  # noqa: F401,E402
import qmark.modules.questions.models  # noqa: F401,E402
from qmark.core.config import get_database_url  # noqa: E402
from qmark.db.base import Base  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 连接串注入 ini 的插值层；密码里的 % 必须转义，否则 configparser 会当作占位符。
config.set_main_option("sqlalchemy.url", get_database_url().replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """离线模式：只生成 SQL，不连库。"""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：连库执行迁移。

    SQLite 不支持多数 ALTER，改用 batch 模式重建表；MySQL 下 batch 会退化为普通 ALTER。
    compare_type 让 autogenerate 能识别列类型变化，默认值是关闭的。
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
