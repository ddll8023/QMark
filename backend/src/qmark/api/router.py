"""API 路由聚合，统一挂载在 /api 前缀下。"""

from fastapi import APIRouter

from qmark.modules.categories.router import router as categories_router
from qmark.modules.documents.router import router as documents_router
from qmark.modules.links.router import router as links_router
from qmark.modules.questions.router import router as questions_router

router = APIRouter(prefix="/api")
router.include_router(categories_router)
router.include_router(documents_router)
router.include_router(questions_router)
router.include_router(links_router)
