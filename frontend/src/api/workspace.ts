/** 工作台端点封装：分类与文档读写的 POST 请求，字段保持后端 snake_case。 */
import { post, postForm } from './client'
import type {
  Category,
  DocumentDetail,
  DocumentSummary,
  ImportResult,
} from './types'

export interface CategoryCreatePayload {
  name: string
  sort_order?: number
}

export interface CategoryUpdatePayload {
  id: number
  name?: string
  sort_order?: number
}

export interface DocumentListQuery {
  /** 目标知识库标识；列表页选定知识库后必然有值。 */
  categoryId: number
}

export interface DocumentCreatePayload {
  category_id: number | null
  parent_id?: number | null
  sort_order?: number
  /** 为真时创建目录分组：后端强制正文为空且不派生摘要。 */
  is_group?: boolean
  title: string
  content: string
}

export interface DocumentUpdatePayload {
  id: number
  title?: string
  content?: string
  category_id?: number | null
  parent_id?: number | null
  sort_order?: number
}

export interface DocumentReorderPayload {
  /** 被拖动或被移动的文档标识。 */
  id: number
  /** 目标父级；null 表示根层。 */
  parent_id: number | null
  /** 目标父级的完整同级顺序（含 id 自身），后端按此重写 sort_order。 */
  ordered_ids: number[]
}

/* 分类 */

export function fetchCategories(signal?: AbortSignal): Promise<Category[]> {
  return post<Category[]>('/categories/list', {}, { signal })
}

export function createCategory(payload: CategoryCreatePayload, signal?: AbortSignal): Promise<Category> {
  return post<Category>('/categories/create', payload, { signal })
}

export function updateCategory(payload: CategoryUpdatePayload, signal?: AbortSignal): Promise<Category> {
  return post<Category>('/categories/update', payload, { signal })
}

export function deleteCategory(id: number, signal?: AbortSignal): Promise<null> {
  return post<null>('/categories/delete', { id }, { signal })
}

/* 文档 */

export function fetchDocuments(
  { categoryId }: DocumentListQuery,
  signal?: AbortSignal,
): Promise<DocumentSummary[]> {
  return post<DocumentSummary[]>('/documents/list', { category_id: categoryId }, { signal })
}

export function fetchDocument(id: number, signal?: AbortSignal): Promise<DocumentDetail> {
  return post<DocumentDetail>('/documents/detail', { id }, { signal })
}

export function createDocument(
  payload: DocumentCreatePayload,
  signal?: AbortSignal,
): Promise<DocumentDetail> {
  return post<DocumentDetail>('/documents/create', payload, { signal })
}

export function updateDocument(
  payload: DocumentUpdatePayload,
  signal?: AbortSignal,
): Promise<DocumentDetail> {
  return post<DocumentDetail>('/documents/update', payload, { signal })
}

export function deleteDocument(id: number, signal?: AbortSignal): Promise<null> {
  return post<null>('/documents/delete', { id }, { signal })
}

/** 回收站列表：跨知识库取全部已删除项，不按分类筛选。 */
export function fetchTrashedDocuments(signal?: AbortSignal): Promise<DocumentSummary[]> {
  return post<DocumentSummary[]>(
    '/documents/list',
    { deleted: true, sort_by: 'updated_at', sort_dir: 'desc' },
    { signal },
  )
}

/** 彻底删除：物理移除，不可恢复。 */
export function purgeDocument(id: number, signal?: AbortSignal): Promise<null> {
  return post<null>('/documents/purge', { id }, { signal })
}

export function reorderDocument(payload: DocumentReorderPayload, signal?: AbortSignal): Promise<null> {
  return post<null>('/documents/reorder', payload, { signal })
}

export function restoreDocument(id: number, signal?: AbortSignal): Promise<DocumentDetail> {
  return post<DocumentDetail>('/documents/restore', { id }, { signal })
}

export function importDocuments(
  files: File[],
  categoryId: number | null,
  skipExisting: boolean,
  signal?: AbortSignal,
): Promise<ImportResult> {
  const formData = new FormData()
  for (const file of files) formData.append('files', file)
  if (categoryId !== null && categoryId !== undefined) {
    formData.append('category_id', String(categoryId))
  }
  formData.append('skip_existing', skipExisting ? 'true' : 'false')
  return postForm<ImportResult>('/documents/import', formData, { signal })
}
