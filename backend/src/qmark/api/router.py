"""API 路由聚合，统一挂载在 /api 前缀下。"""

from fastapi import APIRouter, Depends

from qmark.api.dependencies import require_user
from qmark.core.exceptions import success
from qmark.modules.auth.router import router as auth_router
from qmark.modules.books.router import router as books_router
from qmark.modules.categories.router import router as categories_router
from qmark.modules.documents.router import router as documents_router
from qmark.modules.questions.router import router as questions_router

router = APIRouter(prefix="/api")


@router.post("/health", summary="健康检查")
def health() -> dict[str, object]:
    """仅返回运行状态；公网反代只映射 /api/，外部探活走这里，根路径副本留在 main。"""
    return success({"status": "ok"})


# 鉴权接口必须放行，否则未登录时拿不到登录页所需的状态。
router.include_router(auth_router)

# 业务模块统一挂登录校验：只在这里加一次，避免逐个端点漏配。
secured = APIRouter(dependencies=[Depends(require_user)])
secured.include_router(categories_router)
secured.include_router(documents_router)
secured.include_router(questions_router)
secured.include_router(books_router)
router.include_router(secured)
