"""HTTP 请求级依赖：数据库会话与登录校验，不隐式提交业务写操作。"""

from collections.abc import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from qmark.core.exceptions import UnauthorizedError
from qmark.db.session import SessionLocal
from qmark.modules.auth import service as auth_service
from qmark.modules.auth.models import User

SESSION_COOKIE = "qmark_session"


def get_db() -> Iterator[Session]:
    """为每个请求提供独立会话，请求结束时关闭。"""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def require_user(request: Request, session: Session = Depends(get_db)) -> User:
    """校验会话 Cookie；缺失或过期统一按未登录处理，不区分原因。"""
    user = auth_service.resolve(session, request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise UnauthorizedError()
    # 访问日志据此把请求关联到账号，无需再查一次库。
    request.state.user_id = user.id
    return user
