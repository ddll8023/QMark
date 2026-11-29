"""API 路由聚合，统一挂载在 /api 前缀下。"""

from fastapi import APIRouter

from qmark.modules.categories.router import router as categories_router
from qmark.modules.documents.router import router as documents_router

router = APIRouter(prefix="/api")
router.include_router(categories_router)
router.include_router(documents_router)
