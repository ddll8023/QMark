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
  categoryId?: number | null
  /** 只看未分类文档：与「全部分类」互斥，后端按 category_id IS NULL 过滤。 */
  onlyUncategorized?: boolean
}

export interface DocumentCreatePayload {
  category_id: number | null
  title: string
  content: string
}

export interface DocumentUpdatePayload {
  id: number
  title?: string
  content?: string
  category_id?: number | null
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
  { categoryId = null, onlyUncategorized = false }: DocumentListQuery = {},
  signal?: AbortSignal,
): Promise<DocumentSummary[]> {
  return post<DocumentSummary[]>(
    '/documents/list',
    { category_id: categoryId, only_uncategorized: onlyUncategorized },
    { signal },
  )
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

export function restoreDocument(id: number, signal?: AbortSignal): Promise<DocumentDetail> {
  return post<DocumentDetail>('/documents/restore', { id }, { signal })
}

export function importDocuments(
  files: File[],
  categoryId: number | null,
  signal?: AbortSignal,
): Promise<ImportResult> {
  const formData = new FormData()
  for (const file of files) formData.append('files', file)
  if (categoryId !== null && categoryId !== undefined) {
    formData.append('category_id', String(categoryId))
  }
  // 同分类同名的文档直接跳过，避免同一批文件重复导入时标题成倍增长。
  formData.append('skip_existing', 'true')
  return postForm<ImportResult>('/documents/import', formData, { signal })
}
