"""QMark 后端应用入口：配置日志、注册异常映射与 API 路由、建表与启动回填。"""

from fastapi import FastAPI

from qmark.api.router import health, router as api_router
from qmark.core.exceptions import register_exception_handlers
from qmark.core.logging import get_logger, setup_logging
from qmark.core.middleware import RequestLogMiddleware
from qmark.db.session import SessionLocal, init_db
from qmark.modules.categories import service as categories_service
from qmark.modules.documents import service as documents_service

# 先于应用与建表执行：否则建表、回填阶段的输出会落到 uvicorn 默认配置，格式与关联 id 都不一致。
setup_logging()
logger = get_logger(__name__)

app = FastAPI(title="QMark API")
app.add_middleware(RequestLogMiddleware)
register_exception_handlers(app)
app.include_router(api_router)
# 同一处理器再挂一份根路径副本，供本机进程内探活；公网探活走 /api/health。
app.add_api_route("/health", health, methods=["POST"], summary="健康检查（本机）")
init_db()
# 系统暂存箱必须先于文档回填创建；两类回填均幂等，重复执行无副作用。
with SessionLocal() as session:
    categories_service.ensure_inbox(session)
    documents_service.backfill_inbox(session)
    documents_service.backfill_derived(session)
# 此处是导入期初始化，端口绑定在之后才由 uvicorn 完成，日志措辞不对应「已就绪」。
logger.info("QMark 后端初始化完成")
