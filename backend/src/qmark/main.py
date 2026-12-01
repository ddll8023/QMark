"""QMark 后端应用入口：注册异常映射、API 路由与建表。"""

from fastapi import FastAPI

from qmark.api.router import router as api_router
from qmark.core.exceptions import register_exception_handlers, success
from qmark.db.session import SessionLocal, init_db
from qmark.modules.categories import service as categories_service
from qmark.modules.documents import service as documents_service

app = FastAPI(title="QMark API")
register_exception_handlers(app)
app.include_router(api_router)
init_db()
# 系统暂存箱必须先于文档回填创建；两类回填均幂等，重复执行无副作用。
with SessionLocal() as session:
    categories_service.ensure_inbox(session)
    documents_service.backfill_inbox(session)
    documents_service.backfill_derived(session)


@app.post("/health")
def health() -> dict[str, object]:
    """健康检查入口，仅返回运行状态。"""
    return success({"status": "ok"})
