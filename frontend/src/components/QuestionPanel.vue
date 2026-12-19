<!-- 阅读侧题目面板：按当前文档取题，可切「本篇 / 本小节」；点条目就地打开预览弹窗，右上角 ↗ 另开标签页去题库作答；建题时带上文档与小标题。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { fetchAllQuestions } from '../api/questions'
import type { QuestionSummary } from '../api/types'
import { messageOf } from '../api/client'
import { relativeTime } from '../utils/format'
import { plainExcerpt } from '../utils/markdown'
import QmButton from './QmButton.vue'
import QmTooltip from './QmTooltip.vue'

const props = withDefaults(
  defineProps<{
    documentId: number | null
    documentTitle: string
    categoryId: number | null
    activeAnchor: string
    activeTitle: string
    refreshToken?: number
  }>(),
  { refreshToken: 0 },
)

const emit = defineEmits<{
  /** 就地查看：由知识库视图打开预览弹窗，不切换模块。 */
  'preview-question': [id: number]
  /** 在题库查看：由知识库视图另开标签页，当前阅读页不动。 */
  'open-question': [id: number]
  create: [preset: { categoryId: number | null; documentId: number | null; documentTitle: string; sectionAnchor: string; sectionTitle: string }]
}>()

const TYPE_LABEL: Record<string, string> = {
  single_choice: '单选',
  short_answer: '简答',
  concept_derivation: '概念/推导',
}

const questions = ref<QuestionSummary[]>([])
const scope = ref<'doc' | 'section'>('doc')
const loading = ref(false)
const error = ref<string | null>(null)
/** 请求序号守卫：快速切换 documentId 时只允许最新一次请求写回结果，避免旧响应覆盖新文档的题目。 */
let loadSeq = 0

/** 本小节按锚点过滤；未定位到章节时退回全篇，避免面板空着却看不出原因。 */
const visible = computed<QuestionSummary[]>(() => {
  if (scope.value === 'section' && props.activeAnchor) {
    return questions.value.filter((item) =>
      item.links.some((link) => link.document_id === props.documentId && link.section_anchor === props.activeAnchor),
    )
  }
  return questions.value
})

async function load(): Promise<void> {
  const seq = ++loadSeq
  if (props.documentId === null) {
    questions.value = []
    loading.value = false
    error.value = null
    return
  }
  loading.value = true
  error.value = null
  try {
    // 阅读侧按单篇文档取题，仍在本地按「本篇 / 本小节」切换，故逐页取满而不再分页展示
    const next = await fetchAllQuestions({ documentId: props.documentId })
    if (seq !== loadSeq) return
    questions.value = next
  } catch (cause) {
    if (seq !== loadSeq) return
    error.value = messageOf(cause, '题目加载失败')
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

watch(() => [props.documentId, props.refreshToken], () => { void load() }, { immediate: true })

function createQuestion(): void {
  emit('create', {
    categoryId: props.categoryId,
    documentId: props.documentId,
    documentTitle: props.documentTitle,
    // 默认跟随当前阅读位置：正在读哪一节就给哪一节出题，未停在任何标题上时为空
    sectionAnchor: props.activeAnchor,
    sectionTitle: props.activeTitle,
  })
}
</script>

<template>
  <div class="qm-qpanel">
    <div class="qm-qpanel-scope" role="group" aria-label="题目范围">
      <button type="button" class="qm-qpanel-chip" :class="{ active: scope === 'doc' }" @click="scope = 'doc'">
        本篇 {{ questions.length }}
      </button>
      <QmTooltip :text="activeAnchor ? `只看「${activeTitle}」` : '当前文档没有定位到小节'">
        <button
          type="button"
          class="qm-qpanel-chip"
          :class="{ active: scope === 'section' }"
          :disabled="!activeAnchor"
          @click="scope = 'section'"
        >
          本小节
        </button>
      </QmTooltip>
    </div>

    <div class="qm-qpanel-list">
      <div v-for="item in visible" :key="item.id" class="qm-qpanel-item">
        <button
          type="button"
          class="qm-qpanel-main"
          @click="emit('preview-question', item.id)"
        >
          <span class="qm-qpanel-top">
            <span class="qm-qb-badge" :data-type="item.type">{{ TYPE_LABEL[item.type] }}</span>
            <span v-if="item.links[0]?.section_title" class="qm-qpanel-sec">{{ item.links[0].section_title }}</span>
            <span class="qm-qpanel-meta">{{ relativeTime(item.updated_at) }}</span>
          </span>
          <span class="qm-qpanel-stem">{{ plainExcerpt(item.stem) }}</span>
        </button>
        <QmTooltip class="qm-qpanel-jump-host" text="在题库中打开（可作答与编辑）">
          <button
            type="button"
            class="qm-qpanel-jump"
            :aria-label="`在题库中打开：${plainExcerpt(item.stem)}`"
            @click="emit('open-question', item.id)"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M7 17 17 7M9 7h8v8" />
            </svg>
          </button>
        </QmTooltip>
      </div>
      <p v-if="error" class="qm-error-inline" role="alert">{{ error }}</p>
      <p v-else-if="!visible.length && !loading" class="qm-qpanel-empty">
        {{ scope === 'section' ? '本小节还没有题，切到「本篇」或新建' : '本篇还没有关联题目' }}
      </p>
    </div>

    <div class="qm-qpanel-foot">
      <QmButton :disabled="documentId === null" @click="createQuestion">＋ 新建题目</QmButton>
    </div>
  </div>
</template>
