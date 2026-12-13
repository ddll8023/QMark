/** 作品及其多版本正文；收录关系由书籍目录维护。 */
import { post } from './client'
import type { BookAuthorInput } from './books'
import type { Source } from './authors'

export interface Version { id?: number; label: string; source: string; content: string }
export interface WorkDraft {
  id?: number
  title: string
  kind: string
  tags: string[]
  authors: BookAuthorInput[]
  shelf_ids: number[]
  texts: Version[]
}
export interface WorkRow extends Pick<WorkDraft, 'kind' | 'tags' | 'authors'>, Source {
  deleted: boolean
  /** 列表附带已收录该作品的在架书籍，用于目录内直接跳转。 */
  sources?: { id: number; title: string }[]
}
export interface WorkDetail extends WorkRow {
  texts: (Version & { id: number })[]
  shelf_ids: number[]
  sources: (Source & { text_id: number; chapter_id: number; entry: string; deleted: boolean })[]
}
export interface WorkFilter {
  keyword: string
  kind: string
  tag: string
  author_id: number | null
  shelf_id: number | null
  book_id: number | null
  deleted: boolean
}
export const findWorks = (filter: WorkFilter, page: number, signal?: AbortSignal) =>
  post<{items: WorkRow[]; total: number}>('/books/works/list', { ...filter, page }, { signal })
export const getWork = (id: number, signal?: AbortSignal) =>
  post<WorkDetail>('/books/works/detail', { id }, { signal })
export const saveWork = (data: WorkDraft) => post<{id: number}>('/books/works/save', data)
export const importWorks = (items: WorkDraft[]) =>
  post<{imported: number[]; failed: {index: number; reason: string}[]}>('/books/works/import', { items })
export type WorkAction = 'delete' | 'restore' | 'purge'
export const batchWorks = (ids: number[], action: WorkAction) =>
  post('/books/works/batch', { ids, action })
