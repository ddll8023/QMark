"""HTTP 请求级数据库会话依赖，不隐式提交业务写操作。"""

from collections.abc import Iterator

from sqlalchemy.orm import Session

from qmark.db.session import SessionLocal


def get_db() -> Iterator[Session]:
    """为每个请求提供独立会话，请求结束时关闭。"""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
