/** 工作台端点封装：分类列表与文档读写的 POST 请求，字段保持后端 snake_case。 */
import { post, postForm } from './client.js'

/* 分类 */
export function fetchCategories(signal) {
  return post('/categories/list', {}, { signal })
}

/* 文档 */
export function fetchDocuments({ categoryId = null } = {}, signal) {
  return post('/documents/list', { category_id: categoryId }, { signal })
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

export function fetchRevisions(id, signal) {
  return post('/documents/revisions', { id }, { signal })
}

export function fetchRevision(id, signal) {
  return post('/documents/revision', { id }, { signal })
}

export function importDocument(file, categoryId, signal) {
  const formData = new FormData()
  formData.append('file', file)
  if (categoryId !== null && categoryId !== undefined) {
    formData.append('category_id', String(categoryId))
  }
  return postForm('/documents/import', formData, { signal })
}
