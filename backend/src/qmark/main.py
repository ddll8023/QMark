"""QMark 后端应用入口：注册异常映射、API 路由与建表。"""

from fastapi import FastAPI

from qmark.api.router import router as api_router
from qmark.core.exceptions import register_exception_handlers, success
from qmark.db.session import SessionLocal, init_db
from qmark.modules.documents import service as documents_service

app = FastAPI(title="QMark API")
register_exception_handlers(app)
app.include_router(api_router)
init_db()
# 派生字段由业务层计算，启动时补齐既有文档，重复执行无副作用。
with SessionLocal() as session:
    documents_service.backfill_derived(session)


@app.post("/health")
def health() -> dict[str, object]:
    """健康检查入口，仅返回运行状态。"""
    return success({"status": "ok"})
