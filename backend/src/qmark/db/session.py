"""数据库引擎、会话工厂与集中建表入口。"""

from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from qmark.core.config import get_db_path
from qmark.db.base import Base


@event.listens_for(Engine, "connect")
def _enable_foreign_keys(dbapi_connection, _: object) -> None:
    """SQLite 默认关闭外键，连接时显式开启以保证关联约束生效。"""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def _build_engine(path: Path) -> Engine:
    """按SQLite文件路径创建引擎，确保父目录存在。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})


engine = _build_engine(get_db_path())
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    """按当前模型定义创建缺失的表，并为既有表补齐新增列，不删除已有数据。"""
    Base.metadata.create_all(bind=engine)
    _ensure_document_columns()


def _ensure_document_columns() -> None:
    """create_all 不会修改已存在的表，后续新增的列在此补齐。"""
    with engine.begin() as connection:
        columns = {row[1] for row in connection.execute(text("PRAGMA table_info(documents)"))}
        if not columns:
            return
        if "deleted_at" not in columns:
            connection.execute(text("ALTER TABLE documents ADD COLUMN deleted_at DATETIME"))
        if "excerpt" not in columns:
            connection.execute(
                text("ALTER TABLE documents ADD COLUMN excerpt VARCHAR(240) NOT NULL DEFAULT ''")
            )
        if "word_count" not in columns:
            connection.execute(
                text("ALTER TABLE documents ADD COLUMN word_count INTEGER NOT NULL DEFAULT 0")
            )
