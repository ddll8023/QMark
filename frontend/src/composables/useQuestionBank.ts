/** 题库视图状态：三级筛选（知识库 / 文档 / 小标题）、归档范围与入口计数、分页列表、当前题详情与重要性调整。 */
import { reactive, ref } from 'vue'
import { fetchCategories, fetchDocument, fetchDocuments } from '../api/workspace'
import {
  bumpImportance as requestImportance,
  createQuestion,
  deleteQuestion,
  fetchQuestion,
  fetchQuestions,
  purgeArchived,
  updateQuestion,
} from '../api/questions'
import type { QuestionListQuery, QuestionPayload, QuestionUpdatePayload } from '../api/questions'
import type { Category, DocumentSummary, Heading, QuestionDetail, QuestionSummary, QuestionType } from '../api/types'
import { messageOf } from '../api/client'

export type LinkedFilter = 'all' | 'linked' | 'unlinked'
/** 列表排序态：按序号升 / 降，或在当前筛选结果内乱序（范围永远是筛选结果，不是全库）。 */
export type SortMode = 'asc' | 'desc' | 'random'

/** 每页题数：左栏一屏约 5–6 张卡片，50 条需滚 3–4 屏；上限由服务端限制为 200。 */
export const PAGE_SIZE = 50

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
  /** 当前页码（从 1 起）与命中总数：总数参与页数、「第 x / y 题」与跨页判断。 */
  const page = ref(1)
  const total = ref(0)

  /** 三级筛选、题型与关键词。null 表示「全部」，不参与查询条件；archived 与正常题目互斥。 */
  const filter = reactive({
    categoryId: null as number | null,
    documentId: null as number | null,
    sectionAnchor: null as string | null,
    type: null as QuestionType | null,
    keyword: '',
    linked: 'all' as LinkedFilter,
    archived: false,
    /** 列表排序：desc 新题在前（默认）、asc 旧题在前、random 在当前筛选结果内乱序。 */
    order: 'desc' as SortMode,
    /** 乱序种子：同一轮内固定，翻页与上一题 / 下一题落在同一条序列上；换种子即重洗。 */
    seed: 0,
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

  /** 当前筛选条件（不含分页），列表请求与归档计数共用，避免两处参数各写一遍。 */
  function listQuery(): QuestionListQuery {
    return {
      categoryId: filter.categoryId,
      documentId: filter.documentId,
      sectionAnchor: filter.sectionAnchor,
      type: filter.type,
      keyword: filter.keyword,
      linked: filter.linked,
      archived: filter.archived,
      order: filter.order,
      seed: filter.seed,
    }
  }

  /** 重新抽乱序种子：只在乱序态有意义，同一轮内不重抽，翻页才不会重复或漏题。 */
  function reseed(): void {
    filter.seed = Math.floor(Math.random() * 2 ** 31)
  }

  /** 筛选条件变化：回第 1 页；乱序态另换一轮种子——顺序是在当前筛选结果内洗的，范围变了就该重洗。 */
  function beginFilter(): void {
    page.value = 1
    if (filter.order === 'random') reseed()
  }

  /** 总页数：题量为 0 时仍给 1，页码读数为「第 1 / 1 页」而不是「第 0 页」。 */
  function pageCount(count = total.value): number {
    return Math.max(1, Math.ceil(count / PAGE_SIZE))
  }

  /**
   * 取当前页。`pick` 决定当前题不在本页时落到哪条（默认首条，反向翻页用末条）。
   * 删题或筛选后总数变小可能让页码越界，此时夹到末页重取一次，不把空页留在界面上。
   */
  async function load(options: { pick?: 'first' | 'last' } = {}): Promise<void> {
    const seq = ++listSeq
    loading.value = true
    error.value = null
    try {
      let result = await fetchQuestions({ ...listQuery(), page: page.value, pageSize: PAGE_SIZE })
      if (seq !== listSeq) return
      const maxPage = pageCount(result.total)
      if (page.value > maxPage) {
        page.value = maxPage
        result = await fetchQuestions({ ...listQuery(), page: page.value, pageSize: PAGE_SIZE })
        if (seq !== listSeq) return
      }
      questions.value = result.items
      total.value = result.total
      // 归档态下列表本身就是全部归档题，计数与列表同源，不再多发一次请求。
      if (filter.archived) archiveCount.value = result.total
      // 当前题被筛掉、已不在本页或尚未选定时落到该页首条（反向翻页落末条）。
      const rows = questions.value
      const stillVisible = rows.some((item) => item.id === current.value?.id)
      if (!stillVisible) {
        const target = options.pick === 'last' ? rows[rows.length - 1] : rows[0]
        await select(target?.id ?? null)
      }
    } catch (cause) {
      if (seq !== listSeq) return
      error.value = messageOf(cause, '题目加载失败')
    } finally {
      if (seq === listSeq) loading.value = false
    }
  }

  /** 跳到指定页；越界夹到 1..总页数，翻页后当前题不在新页即落到页首。 */
  async function goPage(target: number): Promise<void> {
    const next = Math.min(Math.max(1, Math.trunc(target)), pageCount())
    if (next === page.value) return
    page.value = next
    await load()
  }

  /**
   * 上一题 / 下一题：页内移动，走到页边界时自动翻到相邻页并选中该页首条（上一题取末条）。
   * 到绝对首页 / 末页即止，不再绕回另一端——绕回会在长题库里凭空跳几千条。
   */
  async function step(delta: 1 | -1): Promise<void> {
    const rows = questions.value
    if (!rows.length) return
    const index = rows.findIndex((item) => item.id === current.value?.id)
    const nextIndex = (index < 0 ? 0 : index) + delta
    if (nextIndex >= 0 && nextIndex < rows.length) {
      await select(rows[nextIndex].id)
      return
    }
    const target = page.value + delta
    if (target < 1 || target > pageCount()) return
    page.value = target
    await load({ pick: delta > 0 ? 'first' : 'last' })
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
    beginFilter()
    await loadDocuments()
    await load()
  }

  /** 切换文档：小标题失效，回到「全部小标题」。 */
  async function pickDocument(id: number | null): Promise<void> {
    filter.documentId = id
    filter.sectionAnchor = null
    beginFilter()
    await loadHeadings()
    await load()
  }

  async function pickSection(anchor: string | null): Promise<void> {
    filter.sectionAnchor = anchor
    beginFilter()
    await load()
  }

  /** 切换「归档待删除」范围：与正常题目互斥，切回时恢复普通列表。 */
  async function setArchived(archived: boolean): Promise<void> {
    filter.archived = archived
    beginFilter()
    await load()
    // 归档态的计数由 load 内同步；切回正常态要重新取一次，否则入口一直显示旧数量。
    if (!archived) await refreshArchiveCount()
  }

  /** 归档计数独立于当前列表：正常态下也能在入口看到待清理数量，只取总数不取条目。 */
  async function refreshArchiveCount(): Promise<void> {
    try {
      const result = await fetchQuestions({ archived: true, pageSize: 1 })
      archiveCount.value = result.total
    } catch {
      // 计数只是提示，失败不打断主流程
    }
  }

  async function setType(type: QuestionType | null): Promise<void> {
    filter.type = type
    beginFilter()
    await load()
  }

  async function setKeyword(keyword: string): Promise<void> {
    filter.keyword = keyword
    beginFilter()
    await load()
  }

  /** 切换列表排序：升序 → 降序 → 乱序 → 升序；进入乱序或点回乱序都重抽种子，
   *  等于在当前筛选结果内重新洗一轮。页码一律回第 1 页，上一题 / 下一题随新顺序走。 */
  async function setOrder(order: SortMode): Promise<void> {
    if (filter.order === order && order !== 'random') return
    filter.order = order
    beginFilter()
    await load()
  }

  /** 保存新题或改题；成功后重拉列表并强制刷新当前题详情。
   *  新建要落到该题所在页：desc 新题在末页之后的首位即第 1 页，asc 在末页；改题不动页码。
   *  乱序态没有「新题所在页」可言，重洗一轮并回第 1 页，新题由随后的强制取详情展示。 */
  async function save(payload: QuestionPayload, id?: number): Promise<boolean> {
    error.value = null
    try {
      const saved = id === undefined
        ? await createQuestion(payload)
        : await updateQuestion({ ...payload, id } as QuestionUpdatePayload)
      if (id === undefined) {
        if (filter.order === 'random') beginFilter()
        else page.value = filter.order === 'desc' ? 1 : pageCount(total.value + 1)
      }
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

  /** 批量清理归档题：交给服务端一次删除全部归档题，返回实际删除条数。 */
  async function removeArchived(): Promise<number> {
    error.value = null
    try {
      const { removed } = await purgeArchived()
      await load()
      return removed
    } catch (cause) {
      error.value = messageOf(cause, '删除失败')
      return 0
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
    archiveCount,
    page,
    total,
    filter,
    loadCategories,
    loadDocuments,
    loadHeadings,
    load,
    goPage,
    step,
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
