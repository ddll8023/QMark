/**
 * 题库内出题：一轮题的抽取、作答状态与结算。
 *
 * 与 useQuestionBank 分开的原因：题库状态负责「浏览与筛选」，本轮是一次性会话——
 * 抽完即固定、退出即清空，不参与列表分页与排序，两者生命周期不同。合在一个
 * composable 里会让「当前题」出现两个来源（列表选中 vs 本轮第 n 题）。
 *
 * 本轮不落库、不写 localStorage：刷新或退出即丢，符合「答完即弃」的练习语义。
 */
import { computed, reactive, ref } from 'vue'
import { buildQuiz } from '../api/questions'
import type { QuizQuery } from '../api/questions'
import type { QuestionDetail, QuestionType } from '../api/types'
import { messageOf } from '../api/client'

/** 设置里的题型口径：「全部」映射为空数组，「仅主观」映射简答 + 概念/推导。 */
export type QuizTypeChoice = 'all' | 'single_choice' | 'subjective'

export interface QuizSetup {
  count: number
  types: QuizTypeChoice
  weighted: boolean
}

/** 出题筛选：与题库当前的筛选状态同源，由视图在开始本轮时传入。 */
export interface QuizScope {
  categoryId: number | null
  documentId: number | null
  sectionAnchor: string | null
  keyword: string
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

  /** 服务端返回的命中可抽总数与本次请求题量；界面上的不足提示在设置弹窗按题库命中数预估，不依赖这两个值。 */
  const total = ref(0)
  const requested = ref(0)
  const setup = reactive<QuizSetup>({ ...DEFAULT_QUIZ_SETUP })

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
  }

  /** 退出本轮：清空作答，题库回到浏览态；未交卷也直接丢弃，不留半轮状态。 */
  function exit(): void {
    reset()
    error.value = null
  }

  function openSetup(): void {
    setupOpen.value = true
  }

  function closeSetup(): void {
    setupOpen.value = false
  }

  /**
   * 开始一轮：沿用题库当前筛选，按设置抽题。
   * seed 每轮重抽——同一 seed 下结果固定，便于重试同一轮；换一轮就是新种子。
   */
  async function start(scope: QuizScope, signal?: AbortSignal): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const query: QuizQuery = {
        categoryId: scope.categoryId,
        documentId: scope.documentId,
        sectionAnchor: scope.sectionAnchor,
        keyword: scope.keyword,
        types: TYPE_MAP[setup.types],
        count: setup.count,
        weighted: setup.weighted,
        seed: Math.floor(Math.random() * 2 ** 31),
      }
      const res = await buildQuiz(query, signal)
      // 空结果不进入本轮：留在设置弹窗里报错，避免出现「本轮 1 / 0」这种零题界面。
      if (!res.items.length) {
        error.value = '当前筛选下没有可出的题目'
        return
      }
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
      error.value = messageOf(cause, '出题失败')
    } finally {
      loading.value = false
    }
  }

  /** 同一条件重抽一轮：设置不动，题与顺序换一批。 */
  async function reroll(scope: QuizScope): Promise<void> {
    await start(scope)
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
    start,
    reroll,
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
