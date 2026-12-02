/** 题库视图状态：三级筛选（知识库 / 文档 / 小标题）、归档范围、题目列表与当前题详情。 */
import { reactive, ref } from 'vue'
import { fetchCategories, fetchDocument, fetchDocuments } from '../api/workspace'
import {
  createQuestion,
  deleteQuestion,
  fetchQuestion,
  fetchQuestions,
  importQuestionJson,
  updateQuestion,
} from '../api/questions'
import type { QuestionPayload, QuestionUpdatePayload } from '../api/questions'
import type { Category, DocumentSummary, Heading, QuestionDetail, QuestionSummary, QuestionType } from '../api/types'
import { messageOf } from '../api/client'

export type LinkedFilter = 'all' | 'linked' | 'unlinked'

export function useQuestionBank() {
  const categories = ref<Category[]>([])
  const documents = ref<DocumentSummary[]>([])
  const headings = ref<Heading[]>([])
  const questions = ref<QuestionSummary[]>([])
  const current = ref<QuestionDetail | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  /** 三级筛选、题型与关键词。null 表示「全部」，不参与查询条件；archived 与正常题目互斥。 */
  const filter = reactive({
    categoryId: null as number | null,
    documentId: null as number | null,
    sectionAnchor: null as string | null,
    type: null as QuestionType | null,
    keyword: '',
    linked: 'all' as LinkedFilter,
    archived: false,
  })

  /** 请求序号：筛选切换较快时丢弃过期响应。 */
  let listSeq = 0

  async function loadCategories(): Promise<void> {
    try {
      categories.value = await fetchCategories()
    } catch (cause) {
      error.value = messageOf(cause, '知识库加载失败')
    }
  }

  /** 文档下拉依赖知识库：未选知识库时清空，避免跨库全量拉取。 */
  async function loadDocuments(): Promise<void> {
    if (filter.categoryId === null) {
      documents.value = []
      return
    }
    try {
      documents.value = await fetchDocuments({ categoryId: filter.categoryId })
    } catch (cause) {
      error.value = messageOf(cause, '文档加载失败')
    }
  }

  /** 小标题下拉依赖文档：取该文档的大纲快照。 */
  async function loadHeadings(): Promise<void> {
    if (filter.documentId === null) {
      headings.value = []
      return
    }
    try {
      const detail = await fetchDocument(filter.documentId)
      headings.value = detail.headings
    } catch (cause) {
      error.value = messageOf(cause, '章节加载失败')
    }
  }

  async function load(): Promise<void> {
    const seq = ++listSeq
    loading.value = true
    error.value = null
    try {
      const rows = await fetchQuestions({
        categoryId: filter.categoryId,
        documentId: filter.documentId,
        sectionAnchor: filter.sectionAnchor,
        type: filter.type,
        keyword: filter.keyword,
        linked: filter.linked,
        archived: filter.archived,
      })
      if (seq !== listSeq) return
      questions.value = rows
      // 当前题被筛掉或尚未选定时，落到首条，避免右侧停留在已不可见的题目上。
      const stillVisible = rows.some((item) => item.id === current.value?.id)
      if (!stillVisible) await select(rows[0]?.id ?? null)
    } catch (cause) {
      if (seq !== listSeq) return
      error.value = messageOf(cause, '题目加载失败')
    } finally {
      if (seq === listSeq) loading.value = false
    }
  }

  async function select(id: number | null): Promise<void> {
    if (id === null) {
      current.value = null
      return
    }
    if (current.value?.id === id) return
    try {
      current.value = await fetchQuestion(id)
    } catch (cause) {
      error.value = messageOf(cause, '题目加载失败')
    }
  }

  /** 切换知识库：文档与小标题一并失效，避免留下不属于该库的筛选值。 */
  async function pickCategory(id: number | null): Promise<void> {
    filter.categoryId = id
    filter.documentId = null
    filter.sectionAnchor = null
    headings.value = []
    await loadDocuments()
    await load()
  }

  /** 切换文档：小标题失效，回到「全部小标题」。 */
  async function pickDocument(id: number | null): Promise<void> {
    filter.documentId = id
    filter.sectionAnchor = null
    await loadHeadings()
    await load()
  }

  async function pickSection(anchor: string | null): Promise<void> {
    filter.sectionAnchor = anchor
    await load()
  }

  /** 切换「归档待删除」范围：与正常题目互斥，切回时恢复普通列表。 */
  async function setArchived(archived: boolean): Promise<void> {
    filter.archived = archived
    await load()
  }

  async function setType(type: QuestionType | null): Promise<void> {
    filter.type = type
    await load()
  }

  async function setKeyword(keyword: string): Promise<void> {
    filter.keyword = keyword
    await load()
  }

  /** 保存新题或改题；成功后重拉列表并定位到该题。 */
  async function save(payload: QuestionPayload, id?: number): Promise<boolean> {
    error.value = null
    try {
      const saved = id === undefined
        ? await createQuestion(payload)
        : await updateQuestion({ ...payload, id } as QuestionUpdatePayload)
      await load()
      await select(saved.id)
      return true
    } catch (cause) {
      error.value = messageOf(cause, '保存失败')
      return false
    }
  }

  /** JSON 录题：成功后与表单提交走同一条刷新路径。 */
  async function saveJson(categoryId: number, raw: string, links: { document_id: number; section_anchor?: string }[]): Promise<boolean> {
    error.value = null
    try {
      const saved = await importQuestionJson({ category_id: categoryId, raw, links })
      await load()
      await select(saved.id)
      return true
    } catch (cause) {
      error.value = messageOf(cause, 'JSON 录入失败')
      return false
    }
  }

  async function remove(id: number): Promise<boolean> {
    error.value = null
    try {
      await deleteQuestion(id)
      if (current.value?.id === id) current.value = null
      await load()
      return true
    } catch (cause) {
      error.value = messageOf(cause, '删除失败')
      return false
    }
  }

  return {
    categories,
    documents,
    headings,
    questions,
    current,
    loading,
    error,
    filter,
    loadCategories,
    loadDocuments,
    loadHeadings,
    load,
    select,
    pickCategory,
    pickDocument,
    pickSection,
    setArchived,
    setType,
    setKeyword,
    save,
    saveJson,
    remove,
  }
}
