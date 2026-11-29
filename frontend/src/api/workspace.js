/** 工作台端点封装：分类、文档与关联题目的 POST 请求，字段保持后端 snake_case。 */
import { post, postForm } from './client.js'

export function fetchCategories(signal) {
  return post('/categories/list', {}, { signal })
}

export function fetchDocuments(categoryId, signal) {
  return post('/documents/list', { category_id: categoryId ?? null }, { signal })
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

export function importDocument(file, categoryId, signal) {
  const formData = new FormData()
  formData.append('file', file)
  if (categoryId !== null && categoryId !== undefined) {
    formData.append('category_id', String(categoryId))
  }
  return postForm('/documents/import', formData, { signal })
}

export function fetchQuestions({ documentId, sectionAnchor } = {}, signal) {
  return post(
    '/questions/list',
    { document_id: documentId ?? null, section_anchor: sectionAnchor ?? null },
    { signal },
  )
}
