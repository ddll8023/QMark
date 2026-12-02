"""账号与会话实体：单账号模式，会话按令牌摘要索引。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from qmark.db.base import Base


class User(Base):
    """唯一账号；password_hash 存 scrypt 参数与盐，不留明文或可逆摘要。"""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class AuthSession(Base):
    """登录会话；expires_at 为无时区 UTC，过期即失效，登录时顺带清理。

    表名用 sessions，类名避开 sqlalchemy.orm.Session 以免导入时重名。
    """

    __tablename__ = "sessions"
    __table_args__ = (Index("ix_sessions_token", "token_hash", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
