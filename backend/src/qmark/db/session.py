"""数据库引擎、会话工厂与集中建表入口。"""

from pathlib import Path

from sqlalchemy import create_engine, event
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
    """按当前模型定义创建缺失的表，不删除已有数据。"""
    Base.metadata.create_all(bind=engine)
