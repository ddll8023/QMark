"""鉴权接口：状态查询、首次初始化、登录与登出，全部 POST。"""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from qmark.api.dependencies import SESSION_COOKIE, get_db
from qmark.core.config import cookie_secure
from qmark.core.exceptions import success
from qmark.modules.auth import service
from qmark.modules.auth.schemas import AuthLoginRequest, AuthSetupRequest, AuthStatusOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _source(request: Request) -> str:
    """取请求来源用于失败限速；直接访问时 client 可能为空。"""
    return request.client.host if request.client else "unknown"


def _set_session_cookie(response: Response, token: str) -> None:
    """会话令牌只入 HttpOnly Cookie；SameSite=Lax 挡跨站表单提交。"""
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(service.SESSION_TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=cookie_secure(),
        path="/",
    )


@router.post("/status", summary="登录状态")
def auth_status(request: Request, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回账号是否已初始化，以及当前 Cookie 对应的用户名（未登录为 None）。"""
    user = service.resolve(session, request.cookies.get(SESSION_COOKIE))
    return success(
        AuthStatusOut(
            initialized=service.has_user(session),
            username=user.username if user else None,
        )
    )


@router.post("/setup", summary="初始化账号")
def auth_setup(
    payload: AuthSetupRequest,
    response: Response,
    session: Session = Depends(get_db),
) -> dict[str, object]:
    """首次设置唯一账号并直接建立会话，免于二次登录；重复调用返回 409。"""
    user, token = service.setup(session, payload)
    _set_session_cookie(response, token)
    return success(AuthStatusOut(initialized=True, username=user.username))


@router.post("/login", summary="登录")
def auth_login(
    payload: AuthLoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_db),
) -> dict[str, object]:
    """校验口令并写会话 Cookie；同一来源连续失败会被短暂锁定。"""
    user, token = service.login(session, payload, _source(request))
    _set_session_cookie(response, token)
    return success(AuthStatusOut(initialized=True, username=user.username))


@router.post("/logout", summary="登出")
def auth_logout(
    request: Request,
    response: Response,
    session: Session = Depends(get_db),
) -> dict[str, object]:
    """删除当前会话并清 Cookie；未登录调用同样成功，保持幂等。"""
    service.logout(session, request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return success()
