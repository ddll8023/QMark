<!-- 题目弹窗：表单与 JSON 双页签，关联按「知识库 → 文档 → 小标题」三级选择；保存走同一套后端校验。 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { fetchDocument, fetchDocuments } from '../api/workspace'
import type { Category, DocumentSummary, Heading, QuestionDetail, QuestionType } from '../api/types'
import type { QuestionLinkInput, QuestionPayload } from '../api/questions'
import { messageOf } from '../api/client'
import QmSelect from './QmSelect.vue'

/** 阅读侧建题时带入的预填信息：当前文档与该文档的当前小节。 */
export interface QuestionPreset {
  categoryId: number | null
  documentId: number | null
  documentTitle: string
  sectionAnchor: string
  sectionTitle: string
}

/** 弹窗内的关联条目，带上文档与小标题标题，供 chips 展示。 */
interface LocalLink extends QuestionLinkInput {
  document_title: string
  section_title: string
  /** 原文已在回收站：标签标注，保存时保留关联以便恢复后自动解除归档。 */
  document_deleted?: boolean
}

const props = withDefaults(
  defineProps<{
    question?: QuestionDetail | null
    preset?: QuestionPreset | null
    categories: Category[]
    saving?: boolean
    error?: string | null
  }>(),
  { question: null, preset: null, saving: false, error: null },
)

const emit = defineEmits<{
  submit: [payload: QuestionPayload, id: number | undefined]
  'submit-json': [categoryId: number, raw: string, links: QuestionLinkInput[]]
  close: []
}>()

const tab = ref<'form' | 'json'>('form')
const type = ref<QuestionType>('single_choice')
const stem = ref('')
const options = ref<{ key: string; content: string }[]>([])
const answer = ref('')
const analysis = ref('')
const categoryId = ref<number | null>(null)
const links = ref<LocalLink[]>([])
const raw = ref('')
const localError = ref<string | null>(null)

/* 新增关联的三级选择器 */
const linkCategory = ref<number | null>(null)
const linkDocument = ref<number | null>(null)
const linkAnchor = ref('')
const linkDocuments = ref<DocumentSummary[]>([])
const linkHeadings = ref<Heading[]>([])
const linkBusy = ref(false)

const isEdit = computed<boolean>(() => props.question !== null)
const isChoice = computed<boolean>(() => type.value === 'single_choice')

/** 题型只有三项，平铺比下拉少一次展开。 */
const TYPE_OPTIONS: { value: QuestionType; label: string }[] = [
  { value: 'single_choice', label: '单选' },
  { value: 'short_answer', label: '简答' },
  { value: 'concept_derivation', label: '概念/推导' },
]

const categoryOptions = computed(() =>
  props.categories.map((item) => ({ value: item.id as number | null, label: item.name })),
)
/** 正确答案的候选项随选项列表变化，保持与选项标识同源。 */
const answerOptions = computed(() =>
  options.value.map((item) => ({ value: item.key as string, label: item.key })),
)
const linkCategoryOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '选择知识库' },
  ...props.categories.map((item) => ({ value: item.id as number | null, label: item.name })),
])
const linkDocumentOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '选择文档' },
  ...linkDocuments.value.map((item) => ({ value: item.id as number | null, label: item.title })),
])
const linkAnchorOptions = computed(() => [
  { value: '', label: '整篇文档' },
  ...linkHeadings.value.map((item) => ({ value: item.anchor, label: item.title })),
])

const JSON_TEMPLATE = `{
  "type": "single_choice",
  "stem": "题干，支持 Markdown 与 $LaTeX$",
  "options": [
    { "key": "A", "content": "选项一" },
    { "key": "B", "content": "选项二" }
  ],
  "answer": "A",
  "analysis": "解析，可省略"
}`

/** 单选选项的默认集合：两空选项比一个空行更好用，直接原地改写即可。 */
function blankOptions(): { key: string; content: string }[] {
  return [
    { key: 'A', content: '' },
    { key: 'B', content: '' },
  ]
}

function nextKey(index: number): string {
  return String.fromCharCode(65 + index)
}

function init(): void {
  const question = props.question
  if (question) {
    type.value = question.type
    stem.value = question.stem
    options.value = question.options.length ? question.options.map((item) => ({ ...item })) : blankOptions()
    answer.value = question.answer
    analysis.value = question.analysis
    categoryId.value = question.category_id
    links.value = question.links.map((item) => ({
      document_id: item.document_id,
      section_anchor: item.section_anchor,
      document_title: item.document_title,
      section_title: item.section_title,
      document_deleted: item.document_deleted,
    }))
    raw.value = JSON_TEMPLATE
    return
  }
  type.value = 'single_choice'
  stem.value = ''
  options.value = blankOptions()
  answer.value = 'A'
  analysis.value = ''
  categoryId.value = props.preset?.categoryId ?? props.categories[0]?.id ?? null
  links.value = props.preset?.documentId
    ? [{
        document_id: props.preset.documentId,
        section_anchor: props.preset.sectionAnchor,
        document_title: props.preset.documentTitle,
        section_title: props.preset.sectionTitle,
      }]
    : []
  linkCategory.value = props.preset?.categoryId ?? props.categories[0]?.id ?? null
  raw.value = JSON_TEMPLATE
}

init()

watch(linkCategory, async (id) => {
  linkDocument.value = null
  linkAnchor.value = ''
  linkHeadings.value = []
  if (id === null) {
    linkDocuments.value = []
    return
  }
  linkBusy.value = true
  try {
    linkDocuments.value = await fetchDocuments({ categoryId: id })
  } catch (cause) {
    localError.value = messageOf(cause, '文档加载失败')
  } finally {
    linkBusy.value = false
  }
}, { immediate: true })

watch(linkDocument, async (id) => {
  linkAnchor.value = ''
  if (id === null) {
    linkHeadings.value = []
    return
  }
  try {
    linkHeadings.value = (await fetchDocument(id)).headings
  } catch (cause) {
    localError.value = messageOf(cause, '章节加载失败')
  }
})

function addLink(): void {
  if (linkDocument.value === null) return
  const anchor = linkAnchor.value
  if (links.value.some((item) => item.document_id === linkDocument.value && item.section_anchor === anchor)) {
    localError.value = '这条关联已存在'
    return
  }
  const document = linkDocuments.value.find((item) => item.id === linkDocument.value)
  const heading = linkHeadings.value.find((item) => item.anchor === anchor)
  links.value.push({
    document_id: linkDocument.value,
    section_anchor: anchor,
    document_title: document?.title ?? '未知文档',
    section_title: heading?.title ?? '',
  })
  localError.value = null
}

function removeLink(index: number): void {
  links.value.splice(index, 1)
}

function addOption(): void {
  options.value.push({ key: nextKey(options.value.length), content: '' })
}

function removeOption(index: number): void {
  options.value.splice(index, 1)
  // 删掉中间一项后重排标识，避免出现 A、C、D 这种跳号。
  options.value = options.value.map((item, i) => ({ ...item, key: nextKey(i) }))
  if (!options.value.some((item) => item.key === answer.value)) answer.value = options.value[0]?.key ?? ''
}

function onTypeChange(): void {
  if (isChoice.value && options.value.length < 2) options.value = blankOptions()
  if (isChoice.value && !options.value.some((item) => item.key === answer.value)) {
    answer.value = options.value[0]?.key ?? ''
  }
}

/** 提交前只拦明显不完整的输入，选项与答案的严格校验以后端为准。 */
function submit(): void {
  localError.value = null
  if (categoryId.value === null) {
    localError.value = '请选择知识库'
    return
  }
  if (!stem.value.trim()) {
    localError.value = '题干不能为空'
    return
  }
  if (!answer.value.trim()) {
    localError.value = '答案不能为空'
    return
  }
  if (isChoice.value && options.value.some((item) => !item.content.trim())) {
    localError.value = '选项内容不能为空'
    return
  }
  emit('submit', {
    category_id: categoryId.value,
    type: type.value,
    stem: stem.value,
    options: isChoice.value ? options.value.map((item) => ({ key: item.key, content: item.content })) : [],
    answer: answer.value,
    analysis: analysis.value,
    links: submittableLinks(),
  }, props.question?.id)
}

function submitJson(): void {
  localError.value = null
  if (categoryId.value === null) {
    localError.value = '请选择知识库'
    return
  }
  emit('submit-json', categoryId.value, raw.value, submittableLinks())
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') emit('close')
}

// 弹窗内的按钮没有覆盖全部区域，Esc 需要挂在文档层才能随时生效。
onMounted(() => { document.addEventListener('keydown', onKeydown) })
onBeforeUnmount(() => { document.removeEventListener('keydown', onKeydown) })

function linkLabel(link: LocalLink): string {
  const base = link.section_title ? `${link.document_title} › ${link.section_title}` : `${link.document_title}（整篇）`
  return link.document_deleted ? `${base}（原文已删除）` : base
}

/** 指向回收站文档的既有关联照常提交：后端放行归档题的原关联，恢复原文后自动解除归档。 */
function submittableLinks(): QuestionLinkInput[] {
  return links.value.map((item) => ({
    document_id: item.document_id,
    section_anchor: item.section_anchor ?? '',
  }))
}
</script>

<template>
  <Teleport to="body">
    <div class="qm-scrim" @click.self="emit('close')">
      <div class="qm-qdialog" role="dialog" aria-modal="true" aria-labelledby="qm-qdialog-title">
        <div class="qm-qdialog-head">
          <h2 id="qm-qdialog-title">{{ isEdit ? '编辑题目' : '新建题目' }}</h2>
          <div class="qm-qdialog-tabs" role="tablist">
            <button type="button" role="tab" :aria-selected="tab === 'form'" :class="{ active: tab === 'form' }" @click="tab = 'form'">表单</button>
            <button type="button" role="tab" :aria-selected="tab === 'json'" :class="{ active: tab === 'json' }" @click="tab = 'json'">JSON</button>
          </div>
          <button type="button" class="qm-icon-btn" aria-label="关闭" @click="emit('close')">✕</button>
        </div>

        <div v-if="tab === 'form'" class="qm-qdialog-body">
          <div class="qm-qrow">
            <div class="qm-field">
              <span class="qm-field-label">题型</span>
              <div class="qm-seg" role="radiogroup" aria-label="题型">
                <button
                  v-for="item in TYPE_OPTIONS"
                  :key="item.value"
                  type="button"
                  role="radio"
                  class="qm-seg-item"
                  :class="{ active: type === item.value }"
                  :aria-checked="type === item.value"
                  @click="type = item.value; onTypeChange()"
                >{{ item.label }}</button>
              </div>
            </div>
            <label class="qm-field">
              <span class="qm-field-label">知识库</span>
              <QmSelect v-model="categoryId" :options="categoryOptions" aria-label="知识库" />
            </label>
          </div>

          <label class="qm-field">
            <span class="qm-field-label">题干</span>
            <textarea v-model="stem" class="qm-input qm-qtext" rows="4" placeholder="支持 Markdown 与 $LaTeX$"></textarea>
          </label>

          <div v-if="isChoice" class="qm-field">
            <span class="qm-field-label">选项（答案取选中标识）</span>
            <div v-for="(option, index) in options" :key="option.key" class="qm-qoption">
              <span class="qm-qoption-key">{{ option.key }}</span>
              <input v-model="option.content" class="qm-input" :aria-label="`选项 ${option.key}`" />
              <button type="button" class="qm-mini danger" :disabled="options.length <= 2" @click="removeOption(index)">删除</button>
            </div>
            <button type="button" class="qm-mini qm-qadd" @click="addOption">＋ 增加选项</button>
          </div>

          <label class="qm-field">
            <span class="qm-field-label">{{ isChoice ? '正确答案' : '参考答案' }}</span>
            <QmSelect v-if="isChoice" v-model="answer" :options="answerOptions" aria-label="正确答案" />
            <textarea v-else v-model="answer" class="qm-input qm-qtext" rows="4" placeholder="支持 Markdown 与 $LaTeX$"></textarea>
          </label>

          <label class="qm-field">
            <span class="qm-field-label">解析（可选）</span>
            <textarea v-model="analysis" class="qm-input qm-qtext" rows="3"></textarea>
          </label>

          <div class="qm-field">
            <span class="qm-field-label">关联：知识库 → 文档 → 小标题</span>
            <div class="qm-qrow qm-qrow-3">
              <QmSelect v-model="linkCategory" :options="linkCategoryOptions" aria-label="关联知识库" placeholder="选择知识库" />
              <QmSelect v-model="linkDocument" :options="linkDocumentOptions" aria-label="关联文档" placeholder="选择文档" :disabled="linkBusy" />
              <QmSelect v-model="linkAnchor" :options="linkAnchorOptions" aria-label="关联小标题" />
            </div>
            <button type="button" class="qm-mini qm-qadd" :disabled="linkDocument === null" @click="addLink">＋ 添加这条关联</button>
            <div v-if="links.length" class="qm-qchips">
              <span v-for="(link, index) in links" :key="`${link.document_id}-${link.section_anchor}`" class="qm-qchip">
                {{ linkLabel(link) }}
                <button type="button" :aria-label="`移除 ${linkLabel(link)}`" @click="removeLink(index)">✕</button>
              </span>
            </div>
            <p v-else class="qm-qhint">未关联文档的题目只能从题库页看到。</p>
          </div>
        </div>

        <div v-else class="qm-qdialog-body">
          <label class="qm-field">
            <span class="qm-field-label">知识库</span>
            <QmSelect v-model="categoryId" :options="categoryOptions" aria-label="知识库" />
          </label>
          <label class="qm-field">
            <span class="qm-field-label">题目 JSON</span>
            <textarea v-model="raw" class="qm-input qm-qjson" rows="14" spellcheck="false"></textarea>
          </label>
          <p class="qm-qhint">
            关联沿用{{ links.length ? `上方 ${links.length} 条` : '空' }}关联；JSON 只描述题目本身。
          </p>
        </div>

        <p v-if="localError || error" class="qm-qerror" role="alert">{{ localError || error }}</p>

        <div class="qm-qdialog-foot">
          <button type="button" class="qm-btn" @click="emit('close')">取消</button>
          <button v-if="tab === 'form'" type="button" class="qm-btn primary" :disabled="saving" @click="submit">
            {{ saving ? '保存中…' : '保存' }}
          </button>
          <button v-else type="button" class="qm-btn primary" :disabled="saving" @click="submitJson">
            {{ saving ? '保存中…' : '校验并保存' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
