"""书库接口：挂载人物与作品子路由，处理书目、专题、载体、目录与批量操作。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from qmark.modules.books import author_router, service, work_router
from qmark.modules.books.schemas import (
    BookBatchRequest,
    BookChapterBatchRequest,
    BookChapterCreateRequest,
    BookChapterIdRequest,
    BookChapterImportRequest,
    BookChapterLinkCreateRequest,
    BookChapterLinkIdRequest,
    BookChapterReorderRequest,
    BookChapterUpdateRequest,
    BookCreateRequest,
    BookEditionCreateRequest,
    BookEditionIdRequest,
    BookEditionOut,
    BookEditionUpdateRequest,
    BookFilterRequest,
    BookIdRequest,
    BookImportRequest,
    BookPageOut,
    BookShelfCreateRequest,
    BookShelfIdRequest,
    BookShelfUpdateRequest,
    BookStatusUpdateRequest,
    BookUpdateRequest,
)

router = APIRouter(prefix="/books", tags=["books"])
router.include_router(author_router.router)
router.include_router(work_router.router)


@router.post("/list", summary="书籍列表")
def list_books(
    payload: BookFilterRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按阅读状态、标签、作者、格式、评分与关键词分页查询书目列表。"""
    items, total = service.list_books(session, payload)
    page = BookPageOut(items=items, total=total, page=payload.page, page_size=payload.page_size)
    return success(page.model_dump())


@router.post("/detail", summary="书籍详情")
def get_book(payload: BookIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回书目信息、章节目录摘要和载体版本，不含正文。"""
    book = service.get_book(session, payload.id)
    return success(service.book_to_detail(session, book).model_dump())


@router.post("/facets", summary="书库分面候选项")
def get_facets(session: Session = Depends(get_db)) -> dict[str, object]:
    """返回书目分面候选、馆藏统计和专题树；专题分别统计书目与作品。"""
    return success(service.get_facets(session).model_dump())


@router.post("/create", summary="新建书籍")
def create_book(
    payload: BookCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """新建书目，仅书名必填，支持可选内联主载体与下载地址。"""
    book = service.create_book(session, payload)
    return success(service.book_to_detail(session, book).model_dump())


@router.post("/update", summary="更新书籍")
def update_book(
    payload: BookUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """更新书目字段、作者与标签关联。"""
    book = service.update_book(session, payload)
    return success(service.book_to_detail(session, book).model_dump())


@router.post("/status", summary="快速更新阅读状态或评分")
def update_book_status(
    payload: BookStatusUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """在详情页原地切换阅读状态或评分。"""
    book = service.update_book_status(session, payload)
    return success(service.book_to_detail(session, book).model_dump())


@router.post("/import", summary="批量导入书籍 JSON")
def import_books(
    payload: BookImportRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按结构化 JSON 批量导入书目，返回导入、跳过与失败统计。"""
    return success(service.import_books(session, payload).model_dump())


@router.post("/delete", summary="删除书籍（软删除）")
def delete_book(payload: BookIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """将书籍移入书库回收站。"""
    service.soft_delete_book(session, payload.id)
    return success()


@router.post("/restore", summary="恢复书籍")
def restore_book(payload: BookIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """从书库回收站恢复书籍。"""
    book = service.restore_book(session, payload.id)
    return success(service.book_to_detail(session, book).model_dump())


@router.post("/purge", summary="彻底删除书籍")
def purge_book(payload: BookIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """物理删除书籍及所属版本、专题、作者与标签绑定。"""
    service.purge_book(session, payload.id)
    return success()


@router.post("/batch", summary="批量操作书籍")
def batch_books(payload: BookBatchRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """批量修改阅读状态、归入/移出专题、追加标签或批量删除恢复。"""
    affected = service.batch_books(session, payload)
    return success({"affected": affected})


@router.post("/shelf/create", summary="新建专题书架")
def create_shelf(
    payload: BookShelfCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """创建专题书架，支持指定父级专题。"""
    return success(service.create_shelf(session, payload).model_dump())


@router.post("/shelf/update", summary="更新专题书架")
def update_shelf(
    payload: BookShelfUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """更新专题名称、描述、排序或上级专题。"""
    return success(service.update_shelf(session, payload).model_dump())


@router.post("/shelf/delete", summary="删除专题书架")
def delete_shelf(
    payload: BookShelfIdRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """删除专题、上提子专题并解除书籍和作品的归属，不删除馆藏内容。"""
    service.delete_shelf(session, payload.id)
    return success()


@router.post("/edition/create", summary="新增书籍版本")
def create_edition(
    payload: BookEditionCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """为书籍追加一条版本或文件下载地址记录。"""
    edition = service.create_edition(session, payload)
    return success(BookEditionOut.model_validate(edition, from_attributes=True).model_dump())


@router.post("/edition/update", summary="更新书籍版本")
def update_edition(
    payload: BookEditionUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """更新既有版本信息或文件下载地址。"""
    edition = service.update_edition(session, payload)
    return success(BookEditionOut.model_validate(edition, from_attributes=True).model_dump())


@router.post("/edition/delete", summary="删除书籍版本")
def delete_edition(
    payload: BookEditionIdRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """物理删除一条版本记录。"""
    service.delete_edition(session, payload.id)
    return success()


@router.post("/chapter/list", summary="书籍章节目录")
def list_chapters(payload: BookIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回指定书籍的章节目录（不含正文）。"""
    return success([item.model_dump() for item in service.list_chapters(session, payload.id)])


@router.post("/chapter/detail", summary="书籍单章正文")
def get_chapter_detail(
    payload: BookChapterIdRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按目录项读取普通章正文或所引用版本的当前正文。"""
    return success(service.get_chapter_detail(session, payload.id).model_dump())


@router.post("/chapter/create", summary="新建书籍章节")
def create_chapter(
    payload: BookChapterCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """新建普通章节或收录指定作品文本，收录时不接受非空正文。"""
    return success(service.create_chapter(session, payload).model_dump())


@router.post("/chapter/update", summary="更新书籍章节")
def update_chapter(
    payload: BookChapterUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """更新标题或排序；仅普通章节允许写入正文。"""
    return success(service.update_chapter(session, payload).model_dump())


@router.post("/chapter/delete", summary="删除书籍章节")
def delete_chapter(
    payload: BookChapterIdRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """删除普通章节（移入章节回收站）或解除收录，不删除被引用的文本。"""
    service.delete_chapter(session, payload.id)
    return success()


@router.post("/chapter/delete-batch", summary="批量删除书籍章节")
def delete_chapters(
    payload: BookChapterBatchRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """普通章移入章节回收站，收录项解除收录；整批校验通过后写入。"""
    return success(service.delete_chapters(session, payload).model_dump())


@router.post("/chapter/trash/list", summary="章节回收站列表")
def list_deleted_chapters(
    payload: BookIdRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """返回指定书籍已移入回收站的普通章，按删除时间倒序。"""
    return success([item.model_dump() for item in service.list_deleted_chapters(session, payload.id)])


@router.post("/chapter/restore", summary="恢复章节回收站章节")
def restore_chapters(
    payload: BookChapterBatchRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """恢复所选回收站章节回原目录顺序，返回恢复数量。"""
    return success(service.restore_chapters(session, payload))


@router.post("/chapter/purge", summary="彻底删除章节回收站章节")
def purge_chapters(
    payload: BookChapterBatchRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """物理删除所选回收站章节及其软链接，不可恢复。"""
    return success(service.purge_chapters(session, payload))


@router.post("/chapter/reorder", summary="重排书籍章节顺序")
def reorder_chapters(
    payload: BookChapterReorderRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按提交的章节 ID 顺序重排整本书的章节。"""
    service.reorder_chapters(session, payload)
    return success()


@router.post("/chapter/import", summary="批量导入拆章文本")
def import_chapters(
    payload: BookChapterImportRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按普通章追加或替换目录；替换会解除已有收录。"""
    return success([item.model_dump() for item in service.import_chapters(session, payload)])


@router.post("/chapter/link/list", summary="章节作品链接列表")
def list_chapter_links(
    payload: BookChapterIdRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """返回章节与章内各小节的软链接，作品或小节失效时只标失效。"""
    return success([item.model_dump() for item in service.list_chapter_links(session, payload.id)])


@router.post("/chapter/link/create", summary="新增章节作品链接")
def create_chapter_link(
    payload: BookChapterLinkCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """在章节或指定小节处单向链接一部未删除的作品，不改变章节正文。"""
    return success(service.create_chapter_link(session, payload).model_dump())


@router.post("/chapter/link/delete", summary="移除章节作品链接")
def delete_chapter_link(
    payload: BookChapterLinkIdRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """移除软链接；不删除章节正文，也不影响作品。"""
    service.delete_chapter_link(session, payload.id)
    return success()
