/** 题库视图状态：三级筛选（知识库 / 文档 / 小标题）、归档范围与入口计数、题目列表、当前题详情与重要性调整。 */
import { reactive, ref } from 'vue'
import { fetchCategories, fetchDocument, fetchDocuments } from '../api/workspace'
import {
  bumpImportance as requestImportance,
  createQuestion,
  deleteQuestion,
  fetchQuestion,
  fetchQuestions,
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
  /** 归档待删除的题量：正常态下也要在入口显示，避免只有切进去才知道有残留。 */
  const archiveCount = ref(0)

  /** 三级筛选、题型与关键词。null 表示「全部」，不参与查询条件；archived 与正常题目互斥。 */
  const filter = reactive({
    categoryId: null as number | null,
    documentId: null as number | null,
    sectionAnchor: null as string | null,
    type: null as QuestionType | null,
    keyword: '',
    linked: 'all' as LinkedFilter,
    archived: false,
    /** 列表按题目序号排序的方向：desc 新题在前（默认），asc 旧题在前。 */
    order: 'desc' as 'asc' | 'desc',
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
        order: filter.order,
      })
      if (seq !== listSeq) return
      questions.value = rows
      // 归档态下列表本身就是全量归档题，计数与列表同源，不再多发一次请求。
      if (filter.archived) archiveCount.value = rows.length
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

  /** 读取题目详情；force 为真时忽略「已是当前题」的短路，保存后必须用它拿到新的关联与正文。 */
  async function select(id: number | null, force = false): Promise<void> {
    if (id === null) {
      current.value = null
      return
    }
    if (!force && current.value?.id === id) return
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
    // 归档态的计数由 load 内同步；切回正常态要重新取一次，否则入口一直显示旧数量。
    if (!archived) await refreshArchiveCount()
  }

  /** 归档计数独立于当前列表：正常态下也能在入口看到待清理数量。 */
  async function refreshArchiveCount(): Promise<void> {
    try {
      const rows = await fetchQuestions({ archived: true })
      archiveCount.value = rows.length
    } catch {
      // 计数只是提示，失败不打断主流程
    }
  }

  async function setType(type: QuestionType | null): Promise<void> {
    filter.type = type
    await load()
  }

  async function setKeyword(keyword: string): Promise<void> {
    filter.keyword = keyword
    await load()
  }

  /** 切换题目序号的排序方向：重拉列表，上一题 / 下一题随之按新顺序走。 */
  async function setOrder(order: 'asc' | 'desc'): Promise<void> {
    if (filter.order === order) return
    filter.order = order
    await load()
  }

  /** 保存新题或改题；成功后重拉列表并强制刷新当前题详情。 */
  async function save(payload: QuestionPayload, id?: number): Promise<boolean> {
    error.value = null
    try {
      const saved = id === undefined
        ? await createQuestion(payload)
        : await updateQuestion({ ...payload, id } as QuestionUpdatePayload)
      await load()
      // 当前题可能仍是同一 id：必须强制重取，否则关联与正文停留在编辑前的详情
      await select(saved.id, true)
      return true
    } catch (cause) {
      error.value = messageOf(cause, '保存失败')
      return false
    }
  }

  /** 调整题目重要性：只改当前题与列表项上的数值，不重拉列表、不动顺序。
   *  逐字段赋值而非整体替换 current，否则会触发视图对 current 的监听、把已选的作答状态清空。 */
  async function bumpImportance(id: number, delta: 1 | -1): Promise<boolean> {
    error.value = null
    try {
      const saved = await requestImportance(id, delta)
      if (current.value?.id === saved.id) current.value.importance = saved.importance
      const row = questions.value.find((item) => item.id === saved.id)
      if (row) row.importance = saved.importance
      return true
    } catch (cause) {
      error.value = messageOf(cause, '重要性调整失败')
      return false
    }
  }

  async function remove(id: number): Promise<boolean> {
    error.value = null
    try {
      await deleteQuestion(id)
      if (current.value?.id === id) current.value = null
      await load()
      // 正常态删题也可能影响归档量（关联已消失的题不再计入），顺手校正入口计数。
      if (!filter.archived) await refreshArchiveCount()
      return true
    } catch (cause) {
      error.value = messageOf(cause, '删除失败')
      return false
    }
  }

  /** 批量清理归档题：串行删除后统一重拉，避免逐条刷新列表；返回实际删除条数。 */
  async function removeArchived(): Promise<number> {
    const targets = questions.value.filter((item) => item.archived_at !== null).map((item) => item.id)
    if (!targets.length) return 0
    error.value = null
    let removed = 0
    for (const id of targets) {
      try {
        await deleteQuestion(id)
        if (current.value?.id === id) current.value = null
        removed += 1
      } catch (cause) {
        error.value = messageOf(cause, '删除失败')
        break
      }
    }
    await load()
    return removed
  }

  return {
    categories,
    documents,
    headings,
    questions,
    current,
    loading,
    error,
    archiveCount,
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
    refreshArchiveCount,
    setType,
    setKeyword,
    setOrder,
    save,
    bumpImportance,
    remove,
    removeArchived,
  }
}
