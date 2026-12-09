"""账号与会话业务规则：初始化、登录、解析与登出。

单账号模式：users 只有一行，登录只决定能否访问业务接口，数据本身不按账号隔离。
"""

import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from qmark.core.exceptions import ConflictError, DomainError, UnauthorizedError
from qmark.core.logging import get_logger
from qmark.modules.auth import security
from qmark.modules.auth.models import AuthSession, User
from qmark.modules.auth.schemas import AuthLoginRequest, AuthSetupRequest

logger = get_logger(__name__)

SESSION_TTL = timedelta(days=30)
# 失败滑窗：同一来源 5 分钟内累计 5 次失败即锁 60 秒。进程内实现，与单实例部署匹配。
FAIL_WINDOW = 300.0
FAIL_LIMIT = 5
LOCK_SECONDS = 60.0

_failures: dict[str, list[float]] = defaultdict(list)
_locks: dict[str, float] = {}


def now_utc() -> datetime:
    """与库内默认值一致：无时区 UTC，避免与会话时区产生偏移。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _guard_source(source: str) -> None:
    """锁定期内直接拒绝，不查库。"""
    if _locks.get(source, 0.0) > time.monotonic():
        raise DomainError("尝试过于频繁，请稍后再试", code="too_many_attempts", status_code=429)


def _record_failure(source: str) -> None:
    """记录失败时间戳；滑窗内达到阈值即锁定并清空计数。"""
    now = time.monotonic()
    stamps = [stamp for stamp in _failures[source] if now - stamp < FAIL_WINDOW]
    stamps.append(now)
    if len(stamps) >= FAIL_LIMIT:
        _locks[source] = now + LOCK_SECONDS
        _failures.pop(source, None)
        logger.warning("登录失败次数达到阈值 来源=%s 锁定=%.0fs", source, LOCK_SECONDS)
        return
    _failures[source] = stamps


def _clear_failure(source: str) -> None:
    """登录成功后清掉该来源的失败记录。"""
    _failures.pop(source, None)
    _locks.pop(source, None)


def has_user(session: Session) -> bool:
    """是否已完成初始化；前端据此区分设置页与登录页。"""
    return session.scalar(select(User.id).limit(1)) is not None


def _issue(session: Session, user: User) -> str:
    """在当前事务内登记新会话并返回明文令牌，库内只留摘要。"""
    token = security.new_token()
    session.add(
        AuthSession(
            user_id=user.id,
            token_hash=security.token_digest(token),
            expires_at=now_utc() + SESSION_TTL,
        )
    )
    return token


def setup(session: Session, payload: AuthSetupRequest) -> tuple[User, str]:
    """创建唯一账号并立即建立会话；已有账号时拒绝，避免被后来者接管。"""
    with session.begin():
        if session.scalar(select(User.id).limit(1)) is not None:
            raise ConflictError("账号已初始化")
        user = User(
            username=payload.username,
            password_hash=security.hash_password(payload.password),
        )
        session.add(user)
        session.flush()
        token = _issue(session, user)
    logger.info("账号初始化完成 user_id=%s", user.id)
    return user, token


def login(session: Session, payload: AuthLoginRequest, source: str) -> tuple[User, str]:
    """校验口令并新建会话；失败不区分「无此账号」与「密码错误」。"""
    _guard_source(source)
    with session.begin():
        user = session.scalar(select(User).where(User.username == payload.username))
        if user is None or not security.verify_password(payload.password, user.password_hash):
            _record_failure(source)
            logger.warning("登录失败 来源=%s", source)
            raise UnauthorizedError("用户名或密码错误")
        # 顺手清掉过期会话，避免表随登录次数无限增长。
        session.execute(delete(AuthSession).where(AuthSession.expires_at < now_utc()))
        token = _issue(session, user)
    _clear_failure(source)
    logger.info("登录成功 user_id=%s", user.id)
    return user, token


def resolve(session: Session, token: str | None) -> User | None:
    """按令牌摘要取未过期会话对应的账号；缺失、过期或伪造一律返回 None。

    用独立事务收尾，避免留下 autobegin 事务与业务层 with session.begin() 冲突；
    会话工厂设了 expire_on_commit=False，提交后仍可直接读取返回对象的字段。
    """
    if not token:
        return None
    with session.begin():
        return session.scalar(
            select(User)
            .join(AuthSession, AuthSession.user_id == User.id)
            .where(
                AuthSession.token_hash == security.token_digest(token),
                AuthSession.expires_at > now_utc(),
            )
        )


def logout(session: Session, token: str | None) -> None:
    """删除当前会话；重复登出与未登录调用均不报错。"""
    if not token:
        return
    with session.begin():
        session.execute(
            delete(AuthSession).where(AuthSession.token_hash == security.token_digest(token))
        )
