"""领域异常定义与全局异常映射，错误响应不暴露内部细节。"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    """业务规则不满足时抛出，对外只暴露 public_message。"""

    def __init__(
        self,
        public_message: str,
        *,
        code: str | None = None,
        status_code: int = 400,
        details: Any = None,
    ) -> None:
        super().__init__(public_message)
        self.public_message = public_message
        self.code = code
        self.status_code = status_code
        self.details = details


class NotFoundError(DomainError):
    """资源不存在。"""

    def __init__(self, public_message: str = "资源不存在") -> None:
        super().__init__(public_message, code="not_found", status_code=404)


class ConflictError(DomainError):
    """唯一约束或状态冲突。"""

    def __init__(self, public_message: str = "资源已存在") -> None:
        super().__init__(public_message, code="conflict", status_code=409)


class UnauthorizedError(DomainError):
    """未登录、会话过期或口令错误。"""

    def __init__(self, public_message: str = "登录状态已失效") -> None:
        super().__init__(public_message, code="unauthorized", status_code=401)


def success(data: Any = None, message: str = "ok") -> dict[str, Any]:
    """构造统一成功响应壳。"""
    return {"code": 0, "message": message, "data": data}


def register_exception_handlers(app: FastAPI) -> None:
    """集中注册异常映射，路由不重复包裹 try/except。"""

    @app.exception_handler(DomainError)
    async def handle_domain_error(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code or "domain_error", "message": exc.public_message, "data": None},
        )
