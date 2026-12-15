<!-- 题目弹窗：JSON 粘贴区与表单同页（粘贴后解析回填字段），关联由独立面板添加；保存走同一套后端校验。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import type { Category, QuestionDetail, QuestionType } from '../api/types'
import type { QuestionLinkInput, QuestionPayload } from '../api/questions'
import QmButton from './QmButton.vue'
import QmSelect from './QmSelect.vue'
import QmRelationPicker from './QmRelationPicker.vue'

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
  close: []
}>()

const type = ref<QuestionType>('single_choice')
const stem = ref('')
const options = ref<{ key: string; content: string }[]>([])
const answer = ref('')
const analysis = ref('')
const categoryId = ref<number | null>(null)
const links = ref<LocalLink[]>([])
const raw = ref('')
const localError = ref<string | null>(null)
/** 新建题目时默认展开 JSON 粘贴区，编辑已有题目时默认收起。 */
const jsonOpen = ref(props.question === null)
/** 解析成功后的回填提示，与错误提示分开，避免成功态被判成失败。 */
const jsonNotice = ref('')
const stemRef = ref<HTMLTextAreaElement | null>(null)
const rawRef = ref<HTMLTextAreaElement | null>(null)

/* 关联选择：弹窗内不再堆三级下拉，改为打开独立面板一次完成「库 → 文档 → 小节」 */
const pickerOpen = ref(false)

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
    raw.value = ''
    return
  }
  type.value = 'single_choice'
  stem.value = ''
  options.value = blankOptions()
  answer.value = 'A'
  analysis.value = ''
  categoryId.value = props.preset?.categoryId ?? props.categories[0]?.id ?? null
  // 阅读侧建题不代生成关联条目：位置由面板选中后才写入
  links.value = []
  raw.value = ''
}

init()

/** 面板选中后回填一条关联；重复则提示而不新增。 */
function onPickLink(picked: { document_id: number; document_title: string; section_anchor: string; section_title: string }): void {
  pickerOpen.value = false
  if (links.value.some((item) => item.document_id === picked.document_id && item.section_anchor === picked.section_anchor)) {
    localError.value = '这条关联已存在'
    return
  }
  links.value.push(picked)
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

/** 只保留成对的 key 与 content，与后端 _parse_options 的过滤口径一致。 */
function parseOptions(input: unknown): { key: string; content: string }[] {
  if (!Array.isArray(input)) return []
  const output: { key: string; content: string }[] = []
  for (const item of input) {
    if (!item || typeof item !== 'object') continue
    const record = item as Record<string, unknown>
    const key = String(record.key ?? '').trim()
    const content = String(record.content ?? '').trim()
    if (key && content) output.push({ key, content })
  }
  return output
}

/**
 * 解析粘贴的 JSON 并回填表单字段，保存仍走 submit——JSON 只是录入方式，不是独立提交路径。
 * 这里拦的是明显不完整的输入，选项与答案的严格校验以后端为准。
 */
async function parseJson(): Promise<void> {
  localError.value = null
  jsonNotice.value = ''
  const text = raw.value.trim()
  if (!text) {
    localError.value = '先粘贴题目 JSON'
    return
  }
  let data: unknown
  try {
    data = JSON.parse(text)
  } catch (cause) {
    localError.value = `JSON 解析失败：${(cause as Error).message}`
    return
  }
  if (data === null || typeof data !== 'object' || Array.isArray(data)) {
    localError.value = 'JSON 顶层必须是单个对象，不能是数组'
    return
  }
  const record = data as Record<string, unknown>
  const nextType = record.type
  if (nextType !== 'single_choice' && nextType !== 'short_answer' && nextType !== 'concept_derivation') {
    localError.value = 'type 只能是 single_choice / short_answer / concept_derivation'
    return
  }
  const nextStem = typeof record.stem === 'string' ? record.stem.trim() : ''
  if (!nextStem) {
    localError.value = 'JSON 缺少题干 stem'
    return
  }
  const nextAnswer = typeof record.answer === 'string' ? record.answer.trim() : ''
  if (!nextAnswer) {
    localError.value = 'JSON 缺少答案 answer'
    return
  }
  const nextOptions = parseOptions(record.options)
  if (nextType === 'single_choice') {
    if (nextOptions.length < 2) {
      localError.value = '单选需要至少两个带 key 与 content 的选项'
      return
    }
    if (!nextOptions.some((item) => item.key === nextAnswer)) {
      localError.value = 'answer 必须是某个选项的 key'
      return
    }
  }
  type.value = nextType
  stem.value = nextStem
  options.value = nextType === 'single_choice' ? nextOptions : blankOptions()
  answer.value = nextAnswer
  analysis.value = typeof record.analysis === 'string' ? record.analysis : ''
  jsonNotice.value = nextType === 'single_choice' ? `已填入 ${nextOptions.length} 个选项` : '已填入主观题，无选项'
  // 回填即完成粘贴阶段：收起粘贴区并把焦点交回题干，用户直接核对结果
  jsonOpen.value = false
  await nextTick()
  stemRef.value?.focus()
}

/** 展开后立即把焦点交给输入框：点击展开即可直接粘贴，不必再点一次输入框。 */
async function toggleJson(): Promise<void> {
  jsonOpen.value = !jsonOpen.value
  if (!jsonOpen.value) return
  await nextTick()
  rawRef.value?.focus()
}

/**
 * 粘贴并解析：输入框已有内容时直接解析；为空时尝试读剪贴板。
 * 非安全上下文（HTTP）或未授权时读不到剪贴板，展开面板并聚焦输入框，
 * 由用户手动粘贴后再点一次同一按钮——浏览器限制，无法绕过。
 */
async function pasteAndParse(): Promise<void> {
  if (raw.value.trim()) {
    await parseJson()
    return
  }
  localError.value = null
  jsonNotice.value = ''
  let text = ''
  try {
    text = await navigator.clipboard.readText()
  } catch {
    text = ''
  }
  if (!text.trim()) {
    jsonOpen.value = true
    await nextTick()
    rawRef.value?.focus()
    localError.value = '无法读取剪贴板，请手动粘贴到输入框后再点「粘贴并解析」'
    return
  }
  raw.value = text
  jsonOpen.value = true
  await parseJson()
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
          <QmButton icon-only aria-label="关闭" @click="emit('close')">
            <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8" />
            </svg>
          </QmButton>
        </div>

        <div class="qm-qdialog-body">
          <!-- JSON 只是录入方式：解析后回填下方字段，保存仍走同一个 submit 与同一个端点 -->
          <section class="qm-qjson-panel" :class="{ open: jsonOpen }">
            <div class="qm-qjson-head">
              <button type="button" class="qm-qjson-toggle" :aria-expanded="jsonOpen" @click="toggleJson">
                <svg class="qm-qjson-chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="m9 5 7 7-7 7" />
                </svg>
                <span class="qm-qjson-title">从 JSON 粘贴</span>
                <!-- 回执放在头部：解析后粘贴区收起，成功提示仍然可见 -->
                <span class="qm-qjson-sub" :class="{ ok: jsonNotice }">{{ jsonNotice || '解析后回填下方表单，保存仍走同一套校验' }}</span>
              </button>
              <QmButton variant="primary" @click="pasteAndParse">粘贴并解析</QmButton>
            </div>
            <div v-if="jsonOpen" class="qm-qjson-body">
              <textarea
                ref="rawRef"
                v-model="raw"
                class="qm-input qm-qjson"
                rows="6"
                spellcheck="false"
                :placeholder="JSON_TEMPLATE"
                @keydown.enter.meta.prevent="pasteAndParse"
                @keydown.enter.ctrl.prevent="pasteAndParse"
              ></textarea>
            </div>
          </section>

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
            <textarea ref="stemRef" v-model="stem" class="qm-input qm-qtext" rows="4" placeholder="支持 Markdown 与 $LaTeX$"></textarea>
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

          <div v-if="isChoice" class="qm-field">
            <span class="qm-field-label">正确答案</span>
            <div class="qm-seg" role="radiogroup" aria-label="正确答案">
              <button
                v-for="opt in answerOptions"
                :key="opt.value"
                type="button"
                role="radio"
                class="qm-seg-item"
                :class="{ active: answer === opt.value }"
                :aria-checked="answer === opt.value"
                @click="answer = opt.value"
              >{{ opt.label }}</button>
            </div>
          </div>
          <label v-else class="qm-field">
            <span class="qm-field-label">参考答案</span>
            <textarea v-model="answer" class="qm-input qm-qtext" rows="4" placeholder="支持 Markdown 与 $LaTeX$"></textarea>
          </label>

          <label class="qm-field">
            <span class="qm-field-label">解析（可选）</span>
            <textarea v-model="analysis" class="qm-input qm-qtext" rows="3"></textarea>
          </label>

          <div class="qm-field">
            <span class="qm-field-label">关联位置</span>
            <div v-if="links.length" class="qm-qchips">
              <span v-for="(link, index) in links" :key="`${link.document_id}-${link.section_anchor}`" class="qm-qchip">
                {{ linkLabel(link) }}
                <button type="button" :aria-label="`移除 ${linkLabel(link)}`" @click="removeLink(index)">✕</button>
              </span>
            </div>
            <button type="button" class="qm-mini qm-qadd" @click="pickerOpen = true">＋ 添加关联</button>
            <p v-if="!links.length" class="qm-qhint">未关联文档的题目只能从题库页看到。</p>
          </div>
        </div>

        <!-- 提示行常驻占位：错误出现与消失不改变弹窗高度，底部按钮位置恒定 -->
        <p class="qm-qerror" role="alert">{{ localError || error }}</p>

        <div class="qm-qdialog-foot">
          <QmButton size="md" @click="emit('close')">取消</QmButton>
          <QmButton variant="primary" size="md" :loading="saving" @click="submit">保存</QmButton>
        </div>
      </div>
    </div>

    <QmRelationPicker
      v-if="pickerOpen"
      :categories="categories"
      :initial-category-id="preset?.categoryId ?? categoryId"
      :initial-document-id="preset?.documentId ?? null"
      :initial-anchor="preset?.sectionAnchor ?? ''"
      @pick="onPickLink"
      @close="pickerOpen = false"
    />
  </Teleport>
</template>
