/** 题库端点封装：题目读写、分页列表与重要性调整，字段保持后端 snake_case。 */
import { post } from './client'
import type { QuestionDetail, QuestionPage, QuestionSummary, QuestionType } from './types'

/** 关联入参：锚点缺省或空串表示只关联整篇文档。 */
export interface QuestionLinkInput {
  document_id: number
  section_anchor?: string
}

export interface QuestionListQuery {
  categoryId?: number | null
  documentId?: number | null
  /** 小标题锚点；传空串表示只看「整篇文档」这一档，传 null 表示不按小标题过滤。 */
  sectionAnchor?: string | null
  type?: QuestionType | null
  keyword?: string
  linked?: 'all' | 'linked' | 'unlinked'
  /** true 只看归档待删除的题目；默认只看正常题目。 */
  archived?: boolean
  /** 排序：desc 新题在前（默认）、asc 旧题在前、random 在当前筛选结果内乱序。 */
  order?: 'asc' | 'desc' | 'random'
  /** 乱序种子：同一 seed 下洗牌结果固定，翻页与上一题 / 下一题才不会重复或漏题。 */
  seed?: number
  /** 页码，从 1 起；服务端会夹到有效范围外返回空页。 */
  page?: number
  /** 每页条数，默认 50，上限 200。 */
  pageSize?: number
}

export interface QuestionPayload {
  category_id: number
  type: QuestionType
  stem: string
  options?: { key: string; content: string }[]
  answer: string
  analysis?: string
  links?: QuestionLinkInput[]
}

export interface QuestionUpdatePayload extends Partial<QuestionPayload> {
  id: number
}

/** 取一页题目；`total` 是命中总数，不是本页条数。 */
export function fetchQuestions(query: QuestionListQuery = {}, signal?: AbortSignal): Promise<QuestionPage> {
  return post<QuestionPage>(
    '/questions/list',
    {
      category_id: query.categoryId ?? null,
      document_id: query.documentId ?? null,
      section_anchor: query.sectionAnchor ?? null,
      type: query.type ?? null,
      keyword: query.keyword ?? '',
      linked: query.linked ?? 'all',
      archived: query.archived ?? false,
      order: query.order ?? 'desc',
      seed: query.seed ?? 0,
      page: query.page ?? 1,
      page_size: query.pageSize ?? 50,
    },
    { signal },
  )
}

/** 逐页取满同一筛选条件下的全部题目，供阅读侧等需要整篇题量的调用方使用。 */
export async function fetchAllQuestions(
  query: QuestionListQuery = {},
  signal?: AbortSignal,
): Promise<QuestionSummary[]> {
  const pageSize = 200
  const collected: QuestionSummary[] = []
  for (let page = 1; ; page += 1) {
    const result = await fetchQuestions({ ...query, page, pageSize }, signal)
    collected.push(...result.items)
    if (collected.length >= result.total || !result.items.length) return collected
  }
}

export function fetchQuestion(id: number, signal?: AbortSignal): Promise<QuestionDetail> {
  return post<QuestionDetail>('/questions/detail', { id }, { signal })
}

export function createQuestion(payload: QuestionPayload, signal?: AbortSignal): Promise<QuestionDetail> {
  return post<QuestionDetail>('/questions/create', payload, { signal })
}

export function updateQuestion(payload: QuestionUpdatePayload, signal?: AbortSignal): Promise<QuestionDetail> {
  return post<QuestionDetail>('/questions/update', payload, { signal })
}

export function deleteQuestion(id: number, signal?: AbortSignal): Promise<null> {
  return post<null>('/questions/delete', { id }, { signal })
}

/** 按 ±1 增量调整题目重要性；服务端不夹取范围，返回调整后的详情。 */
export function bumpImportance(id: number, delta: 1 | -1, signal?: AbortSignal): Promise<QuestionDetail> {
  return post<QuestionDetail>('/questions/importance', { id, delta }, { signal })
}

/** 一次清理全部归档待删除题目；分页后前端只持有当前页，批量删除只能交给服务端。 */
export function purgeArchived(signal?: AbortSignal): Promise<{ removed: number }> {
  return post<{ removed: number }>('/questions/purge-archived', {}, { signal })
}
