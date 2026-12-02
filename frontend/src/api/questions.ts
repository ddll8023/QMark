/** 题库端点封装：题目读写与 JSON 录题，字段保持后端 snake_case。 */
import { post } from './client'
import type { QuestionDetail, QuestionSummary, QuestionType } from './types'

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

export function fetchQuestions(query: QuestionListQuery = {}, signal?: AbortSignal): Promise<QuestionSummary[]> {
  return post<QuestionSummary[]>(
    '/questions/list',
    {
      category_id: query.categoryId ?? null,
      document_id: query.documentId ?? null,
      section_anchor: query.sectionAnchor ?? null,
      type: query.type ?? null,
      keyword: query.keyword ?? '',
      linked: query.linked ?? 'all',
      archived: query.archived ?? false,
    },
    { signal },
  )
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

/** JSON 录题：原文交给后端解析，校验规则与表单提交一致。 */
export function importQuestionJson(
  payload: { category_id: number; raw: string; links?: QuestionLinkInput[] },
  signal?: AbortSignal,
): Promise<QuestionDetail> {
  return post<QuestionDetail>('/questions/import-json', payload, { signal })
}
