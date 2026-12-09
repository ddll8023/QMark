"""请求级中间件：分配关联 id 并记录访问日志，不改写响应体、不吞异常。

异常照常上抛给异常处理层，本模块只在 finally 里补一条访问记录，避免与异常 handler
重复记录同一失败。
"""

import logging
import re
import time
import uuid
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from qmark.core.logging import get_logger, request_id_var

REQUEST_ID_HEADER = "x-request-id"
# 慢请求阈值：批量导入与远端 MySQL 的正常请求也会超过 500ms，取 1000ms 减少误报。
SLOW_REQUEST_MS = 1000.0
# 只接受字母数字与 ._-，避免调用方传入的值污染日志行或响应头。
_VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

logger = get_logger("qmark.access")


class RequestLogMiddleware:
    """纯 ASGI 实现：为每请求写入 request_id、回写响应头并统计耗时。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _pick_request_id(scope)
        token = request_id_var.set(request_id)
        # 写进同一份 state：require_user 补 user_id；异常处理在最外层，只能靠 request_id 回填。
        state: dict[str, Any] = scope.setdefault("state", {})
        state["request_id"] = request_id
        status = 500
        started = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = list(message.get("headers", []))
                headers.append((REQUEST_ID_HEADER.encode("latin-1"), request_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            level = (
                logging.WARNING
                if status >= 500 or elapsed_ms >= SLOW_REQUEST_MS
                else logging.INFO
            )
            logger.log(
                level,
                "%s %s",
                scope.get("method", "-"),
                scope.get("path", "-"),
                extra={
                    "status": status,
                    "duration_ms": elapsed_ms,
                    "user_id": state.get("user_id"),
                },
            )
            request_id_var.reset(token)


def _pick_request_id(scope: Scope) -> str:
    """沿用调用方传入的合法 id 便于前后端对号，缺失或非法则新生成。"""
    for key, value in scope.get("headers", []):
        if key != REQUEST_ID_HEADER.encode("latin-1"):
            continue
        candidate = value.decode("latin-1").strip()
        if _VALID_REQUEST_ID.fullmatch(candidate):
            return candidate
        break
    return uuid.uuid4().hex[:16]
