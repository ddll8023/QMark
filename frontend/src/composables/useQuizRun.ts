/**
 * 题库内出题：一轮题的抽取、作答状态与结算。
 *
 * 与 useQuestionBank 分开的原因：题库状态负责「浏览与筛选」，本轮是一次性会话——
 * 抽完即固定、退出即清空，不参与列表分页与排序，两者生命周期不同。合在一个
 * composable 里会让「当前题」出现两个来源（列表选中 vs 本轮第 n 题）。
 *
 * 本轮不落库、不写 localStorage：刷新或退出即丢，符合「答完即弃」的练习语义。
 *
 * 出题范围（知识库 / 文档）由设置弹窗独立选择：打开时默认带入题库当前的知识库 / 文档筛选，
 * 可改选且不改动列表筛选；关键词与小标题不参与出题。文档候选随所选知识库加载，与列表筛选各管各的。
 */
import { computed, reactive, ref, watch } from 'vue'
import { buildQuiz, fetchQuestions } from '../api/questions'
import type { QuizQuery } from '../api/questions'
import type { DocumentSummary, QuestionDetail, QuestionType } from '../api/types'
import { fetchDocuments } from '../api/workspace'
import { messageOf } from '../api/client'

/** 设置里的题型口径：「全部」映射为空数组，「仅主观」映射简答 + 概念/推导。 */
export type QuizTypeChoice = 'all' | 'single_choice' | 'subjective'

export interface QuizSetup {
  count: number
  types: QuizTypeChoice
  weighted: boolean
}

/** 出题范围：弹窗内独立选择的知识库 / 文档（null 表示该级不限）；
 *  打开弹窗时默认带入题库当前的知识库 / 文档筛选，可在弹窗内改选，不改动列表筛选。 */
export interface QuizScope {
  categoryId: number | null
  documentId: number | null
}

/** 本轮实际范围快照：额外记住文档标题，避免结算卡依赖可能被清空的候选列表。 */
export interface QuizRoundScope extends QuizScope {
  documentTitle: string | null
}

export const DEFAULT_QUIZ_SETUP: QuizSetup = { count: 10, types: 'all', weighted: true }

const TYPE_MAP: Record<QuizTypeChoice, QuestionType[]> = {
  all: [],
  single_choice: ['single_choice'],
  subjective: ['short_answer', 'concept_derivation'],
}

export function useQuizRun() {
  /** 本轮进行中（含结算页）；false 时题库保持浏览态。 */
  const active = ref(false)
  /** 已交卷：作答区换成结算卡，题序不再变化。 */
  const finished = ref(false)
  /** 出题设置弹窗开关。 */
  const setupOpen = ref(false)
  const loading = ref(false)
  const error = ref<string | null>(null)

  const items = ref<QuestionDetail[]>([])
  const index = ref(0)
  /** 按键为题目 id：本轮题目一经抽出不再变化，用 id 比用位次稳。 */
  const answers = reactive<Record<number, string>>({})
  const revealed = reactive<Record<number, boolean>>({})

  /** 服务端返回的命中可抽总数与本次请求题量；界面上的不足提示在设置弹窗按范围与题型预估，不依赖这两个值。 */
  const total = ref(0)
  const requested = ref(0)
  const setup = reactive<QuizSetup>({ ...DEFAULT_QUIZ_SETUP })

  /** 弹窗内当前选择的出题范围（知识库 / 文档），打开弹窗时由调用方带入初始值。 */
  const scope = reactive<QuizScope>({ categoryId: null, documentId: null })
  /** 开始出题时固化的范围快照：结算卡按它显示，不受请求期间弹窗改选影响。 */
  const roundScope = reactive<QuizRoundScope>({ categoryId: null, documentId: null, documentTitle: null })
  /** 弹窗文档下拉候选：随所选知识库重拉，与题库列表筛选的文档列表各管各的。 */
  const scopeDocuments = ref<DocumentSummary[]>([])
  /** 所选范围与题型的可抽总数：用于弹窗不足提示（与 start / drawRound 的过滤口径一致）；未知为 null。 */
  const scopeAvailable = ref<number | null>(null)
  let scopeDocumentsSeq = 0
  let scopeAvailableSeq = 0
  /** 出题请求序号：reset / exit 递增，用来丢弃在途响应，避免退出后晚到响应复活本轮。 */
  let startSeq = 0

  /** 用时：从开始抽题计时，交卷时定格；结算页展示用。 */
  let startedAt = 0
  const elapsedMs = ref(0)

  const current = computed<QuestionDetail | null>(() => items.value[index.value] ?? null)
  const currentNumber = computed<number>(() => (items.value.length ? index.value + 1 : 0))

  const answeredCount = computed<number>(
    () => items.value.filter((item) => answers[item.id] || revealed[item.id]).length,
  )

  /** 单选判定：只有 single_choice 会自动判分，主观题交由自评。 */
  const isChoice = computed<boolean>(() => current.value?.type === 'single_choice')
  const chosen = computed<string | null>(() => (current.value ? answers[current.value.id] ?? null : null))
  const showAnswer = computed<boolean>(() =>
    isChoice.value ? chosen.value !== null : Boolean(current.value && revealed[current.value.id]),
  )
  const isCorrect = computed<boolean>(
    () => chosen.value !== null && chosen.value === current.value?.answer,
  )

  /** 结算统计：单选答对 / 答错，主观题计自评数量（不自动判分）。 */
  const result = computed(() => {
    const choice = items.value.filter((item) => item.type === 'single_choice')
    const right = choice.filter((item) => answers[item.id] === item.answer).length
    const wrong = choice.filter(
      (item) => answers[item.id] !== undefined && answers[item.id] !== item.answer,
    ).length
    return {
      right,
      wrong,
      subjective: items.value.length - choice.length,
      answered: answeredCount.value,
      total: items.value.length,
    }
  })

  function reset(): void {
    items.value = []
    index.value = 0
    Object.keys(answers).forEach((key) => delete answers[Number(key)])
    Object.keys(revealed).forEach((key) => delete revealed[Number(key)])
    finished.value = false
    active.value = false
    reviewing.value = false
    total.value = 0
    requested.value = 0
    elapsedMs.value = 0
    // 失效在途出题请求与范围候选请求，退出后不再有晚到响应写回状态
    startSeq += 1
    loading.value = false
    scopeAvailableSeq += 1
    scopeAvailable.value = null
    scopeDocumentsSeq += 1
    scopeDocuments.value = []
    scope.categoryId = null
    scope.documentId = null
    roundScope.categoryId = null
    roundScope.documentId = null
    roundScope.documentTitle = null
  }

  /** 退出本轮：清空作答，题库回到浏览态；未交卷也直接丢弃，不留半轮状态。 */
  function exit(): void {
    reset()
    error.value = null
  }

  /** 打开设置弹窗：范围回到题库当前的知识库 / 文档筛选，并加载对应的文档候选与可抽总数。 */
  function openSetup(initial: QuizScope): void {
    scope.categoryId = initial.categoryId
    scope.documentId = initial.documentId
    error.value = null
    scopeAvailable.value = null
    scopeDocuments.value = []
    setupOpen.value = true
    void loadScopeDocuments()
    void loadScopeAvailable()
  }

  function closeSetup(): void {
    setupOpen.value = false
  }

  /** 文档下拉依赖知识库：未选知识库时清空，避免跨库全量拉取（与题库筛选口径一致）；
   *  请求失败静默降级为空候选，不影响用户重选知识库重试。 */
  async function loadScopeDocuments(): Promise<void> {
    const categoryId = scope.categoryId
    const seq = ++scopeDocumentsSeq
    if (categoryId === null) {
      scopeDocuments.value = []
      return
    }
    try {
      const list = await fetchDocuments({ categoryId })
      if (seq === scopeDocumentsSeq) scopeDocuments.value = list
    } catch {
      if (seq === scopeDocumentsSeq) scopeDocuments.value = []
    }
  }

  /** 按所选范围与题型统计可抽总数：与 start / drawRound 的过滤口径一致，过期响应丢弃；
   *  接口按单题型过滤，多题型（主观 = 简答 + 概念推导）逐个请求后求和，失败置 null 不显示上限提示。 */
  async function loadScopeAvailable(): Promise<void> {
    const seq = ++scopeAvailableSeq
    const categoryId = scope.categoryId
    const documentId = scope.documentId
    const types = TYPE_MAP[setup.types]
    const buckets: (QuestionType | null)[] = types.length ? types : [null]
    try {
      const counts = await Promise.all(
        buckets.map(async (type) => {
          const page = await fetchQuestions({ categoryId, documentId, type, page: 1, pageSize: 1 })
          return page.total
        }),
      )
      if (seq === scopeAvailableSeq) scopeAvailable.value = counts.reduce((sum, count) => sum + count, 0)
    } catch {
      if (seq === scopeAvailableSeq) scopeAvailable.value = null
    }
  }

  /** 改选知识库：清空已选文档并重拉候选与可抽总数；同值重选只刷新，顺便覆盖上次加载失败后的重试。 */
  function setScopeCategory(categoryId: number | null): void {
    if (scope.categoryId !== categoryId) {
      scope.categoryId = categoryId
      scope.documentId = null
      scopeDocuments.value = []
    }
    void loadScopeDocuments()
    void loadScopeAvailable()
  }

  /** 改选文档：只刷新可抽总数；同值重选用于失败后重试。 */
  function setScopeDocument(documentId: number | null): void {
    scope.documentId = documentId
    void loadScopeAvailable()
  }

  /** 题型变更影响可抽总数与不足提示：弹窗打开时随之刷新。 */
  watch(
    () => setup.types,
    () => {
      if (setupOpen.value) void loadScopeAvailable()
    },
  )

  /**
   * 开始一轮：按弹窗内选定的知识库 / 文档范围与设置抽题。
   * 请求前快照范围与设置，请求期间弹窗改选不影响本次抽题；正在加载时忽略重复触发。
   * seed 每轮重抽——同一 seed 下结果固定，便于重试同一轮；换一轮就是新种子。
   */
  async function start(signal?: AbortSignal): Promise<void> {
    if (loading.value) return
    const seq = ++startSeq
    loading.value = true
    error.value = null
    const snapshotScope: QuizScope = { categoryId: scope.categoryId, documentId: scope.documentId }
    const documentTitle =
      snapshotScope.documentId === null
        ? null
        : (scopeDocuments.value.find((item) => item.id === snapshotScope.documentId)?.title ?? null)
    const config = {
      types: TYPE_MAP[setup.types],
      count: setup.count,
      weighted: setup.weighted,
      seed: Math.floor(Math.random() * 2 ** 31),
    }
    try {
      const query: QuizQuery = {
        categoryId: snapshotScope.categoryId,
        documentId: snapshotScope.documentId,
        ...config,
      }
      const res = await buildQuiz(query, signal)
      // 退出或重置后晚到的响应直接丢弃，不能复活本轮
      if (seq !== startSeq) return
      // 空结果不进入本轮：留在设置弹窗里报错，避免出现「本轮 1 / 0」这种零题界面。
      if (!res.items.length) {
        error.value = '所选范围下没有可出的题目'
        return
      }
      roundScope.categoryId = snapshotScope.categoryId
      roundScope.documentId = snapshotScope.documentId
      roundScope.documentTitle = documentTitle
      items.value = res.items
      total.value = res.total
      requested.value = res.requested
      index.value = 0
      Object.keys(answers).forEach((key) => delete answers[Number(key)])
      Object.keys(revealed).forEach((key) => delete revealed[Number(key)])
      finished.value = false
      reviewing.value = false
      active.value = true
      setupOpen.value = false
      startedAt = Date.now()
      elapsedMs.value = 0
    } catch (cause) {
      if (seq === startSeq) error.value = messageOf(cause, '出题失败')
    } finally {
      if (seq === startSeq) loading.value = false
    }
  }

  /** 同一条件重抽一轮：设置与范围不动，题与顺序换一批。 */
  async function reroll(): Promise<void> {
    await start()
  }

  /** 导出用抽题：按弹窗当前的范围与设置抽一套题返回，不进入本轮、不改动本轮状态；seed 每次随机。 */
  async function drawRound(): Promise<QuestionDetail[]> {
    const res = await buildQuiz({
      categoryId: scope.categoryId,
      documentId: scope.documentId,
      types: TYPE_MAP[setup.types],
      count: setup.count,
      weighted: setup.weighted,
      seed: Math.floor(Math.random() * 2 ** 31),
    })
    return res.items
  }

  /** 单选点选即判；判过不再改判，避免来回点刷正确率。 */
  function choose(key: string): void {
    const item = current.value
    if (!item || item.type !== 'single_choice') return
    if (answers[item.id] !== undefined) return
    answers[item.id] = key
  }

  /** 主观题「先自己想一遍」→ 展开参考答案；再点收起。 */
  function toggleReveal(): void {
    const item = current.value
    if (!item) return
    revealed[item.id] = !revealed[item.id]
  }

  function move(delta: 1 | -1): void {
    if (!items.value.length) return
    index.value = Math.min(items.value.length - 1, Math.max(0, index.value + delta))
  }

  function jump(target: number): void {
    if (target < 0 || target >= items.value.length) return
    index.value = target
  }

  /** 交卷：定格用时并切到结算；本轮题目与作答保留到退出为止，便于回看。 */
  function finish(): void {
    if (!items.value.length) return
    elapsedMs.value = Date.now() - startedAt
    finished.value = true
  }

  /** 交卷后回看本轮题目：结算卡与作答区互切，不改作答状态。 */
  const reviewing = ref(false)

  function backToSummary(): void {
    reviewing.value = false
  }

  function review(): void {
    reviewing.value = true
  }

  return {
    active,
    finished,
    reviewing,
    setupOpen,
    loading,
    error,
    items,
    index,
    answers,
    revealed,
    total,
    requested,
    setup,
    scope,
    roundScope,
    scopeDocuments,
    scopeAvailable,
    elapsedMs,
    current,
    currentNumber,
    answeredCount,
    isChoice,
    chosen,
    showAnswer,
    isCorrect,
    result,
    openSetup,
    closeSetup,
    setScopeCategory,
    setScopeDocument,
    start,
    reroll,
    drawRound,
    exit,
    choose,
    toggleReveal,
    move,
    jump,
    finish,
    review,
    backToSummary,
  }
}
