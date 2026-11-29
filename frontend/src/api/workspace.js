/** 工作台端点封装：分类、文档（含回收站）与关联题目的 POST 请求，字段保持后端 snake_case。 */
import { post, postForm } from './client.js'

/* 分类 */
export function fetchCategories(signal) {
  return post('/categories/list', {}, { signal })
}

export function createCategory(category, signal) {
  return post('/categories/create', category, { signal })
}

export function updateCategory(category, signal) {
  return post('/categories/update', category, { signal })
}

export function deleteCategory(id, signal) {
  return post('/categories/delete', { id }, { signal })
}

/* 文档 */
export function fetchDocuments(
  { categoryId = null, onlyUncategorized = false, deleted = false, sortBy = 'updated_at', sortDir = 'desc' } = {},
  signal,
) {
  return post(
    '/documents/list',
    {
      category_id: categoryId,
      only_uncategorized: onlyUncategorized,
      deleted,
      sort_by: sortBy,
      sort_dir: sortDir,
    },
    { signal },
  )
}

export function fetchDocument(id, signal) {
  return post('/documents/detail', { id }, { signal })
}

export function createDocument(payload, signal) {
  return post('/documents/create', payload, { signal })
}

export function updateDocument(payload, signal) {
  return post('/documents/update', payload, { signal })
}

export function deleteDocument(id, signal) {
  return post('/documents/delete', { id }, { signal })
}

export function deleteDocuments(ids, signal) {
  return post('/documents/delete-batch', { ids }, { signal })
}

export function restoreDocument(id, signal) {
  return post('/documents/restore', { id }, { signal })
}

export function purgeDocument(id, signal) {
  return post('/documents/purge', { id }, { signal })
}

export function importDocument(file, categoryId, signal) {
  const formData = new FormData()
  formData.append('file', file)
  if (categoryId !== null && categoryId !== undefined) {
    formData.append('category_id', String(categoryId))
  }
  return postForm('/documents/import', formData, { signal })
}

/* 题目：仅按文档/章节读取，写操作属阶段三 */
export function fetchQuestions({ documentId, sectionAnchor } = {}, signal) {
  return post(
    '/questions/list',
    { document_id: documentId ?? null, section_anchor: sectionAnchor ?? null },
    { signal },
  )
}
