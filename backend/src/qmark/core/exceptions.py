"""领域异常定义与全局异常映射，错误响应不暴露内部细节。"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from qmark.core.logging import get_logger

logger = get_logger(__name__)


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

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # 校验失败也走统一响应壳：首条错误带字段路径，原始数组放 data 便于前端定位。
        # 只留 loc/msg/type：Pydantic 的 input 会原样回显请求值（如初始化时的明文口令）。
        errors = [
            {
                "loc": item.get("loc", ()),
                "msg": item.get("msg", ""),
                "type": item.get("type", ""),
            }
            for item in exc.errors()
        ]
        first = errors[0] if errors else {"loc": (), "msg": "请求参数校验失败"}
        location = ".".join(str(part) for part in first["loc"])
        reason = first["msg"] or "请求参数校验失败"
        message = f"{location} {reason}".strip() if location else reason
        logger.warning("参数校验失败 %s %s %s", request.method, request.url.path, message)
        return JSONResponse(
            status_code=422,
            content={
                "code": "validation_error",
                "message": message,
                "data": {"errors": jsonable_encoder(errors)},
            },
        )

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        # 业务拒绝属正常分支，只记摘要：路径 + 错误码，正文与口令不进入日志。
        logger.warning(
            "业务拒绝 %s %s -> %s %s",
            request.method,
            request.url.path,
            exc.status_code,
            exc.code or "domain_error",
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code or "domain_error", "message": exc.public_message, "data": None},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # 兜底分支：完整堆栈只进日志，对外保持与其余接口一致的响应壳。
        # 该 handler 位于最外层，中间件已复位请求上下文，request_id 只能从 state 取。
        request_id = getattr(request.state, "request_id", "-")
        logger.error(
            "未捕获异常 %s %s",
            request.method,
            request.url.path,
            exc_info=(type(exc), exc, exc.__traceback__),
            extra={"request_id": request_id},
        )
        return JSONResponse(
            status_code=500,
            content={"code": "internal_error", "message": "服务内部错误", "data": None},
            # 该响应由最外层 ServerErrorMiddleware 直接发出，不经请求中间件，头要在此补。
            headers={"X-Request-Id": request_id} if request_id != "-" else None,
        )
