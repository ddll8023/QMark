<!-- 书目编辑及 JSON 批量导入；复用人物署名选择器；JSON 导入支持粘贴或选择、拖入 .json 文件。 -->
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { findAuthors, roles, saveAuthor, type Person } from '../api/authors'
import type {
  AuthorRole,
  BookAuthorInput,
  BookCreatePayload,
  BookDetail,
  BookImportItem,
  BookUpdatePayload,
  EditionFormat,
  ReadingStatus,
} from '../api/books'
import { messageOf } from '../api/client'
import type { ShelfTreeNode } from '../composables/useBooks'
import { useFileDrop } from '../composables/useFileDrop'
import QmButton from './QmButton.vue'
import QmSegmented from './QmSegmented.vue'
import QmRadioGroup from './QmRadioGroup.vue'
import QmSelect from './QmSelect.vue'
import AuthorPicker from './AuthorPicker.vue'

const props = withDefaults(
  defineProps<{
    open: boolean
    book?: BookDetail | null
    shelves: ShelfTreeNode[]
    defaultShelfId?: number | null
    saving?: boolean
    error?: string | null
  }>(),
  { book: null, defaultShelfId: null, saving: false, error: null },
)

const emit = defineEmits<{
  'submit-create': [payload: BookCreatePayload]
  'submit-update': [payload: BookUpdatePayload]
  'submit-import': [items: BookImportItem[], skipExisting: boolean]
  close: []
}>()

const isEdit = computed(() => props.book !== null)
const mode = ref<'form' | 'json'>('form')
const BOOK_ENTRY_MODE_OPTIONS: { value: 'form' | 'json'; label: string; id: string; controls: string }[] = [
  { value: 'form', label: '表单录入', id: 'qm-book-mode-form', controls: 'qm-book-dialog-mode-panel' },
  { value: 'json', label: 'JSON 导入', id: 'qm-book-mode-json', controls: 'qm-book-dialog-mode-panel' },
]

const title = ref('')
const subtitle = ref('')
const originalTitle = ref('')
const language = ref('')
const authors = ref<BookAuthorInput[]>([])
const selectedShelfIds = ref<number[]>([])
const tagsText = ref('')
const readingStatus = ref<ReadingStatus>('want_to_read')
const rating = ref<number | null>(null)
const series = ref('')
const seriesIndex = ref('')
const coverUrl = ref('')
const startedAt = ref('')
const finishedAt = ref('')
const description = ref('')

const metaOpen = ref(false)
const editionOpen = ref(false)
const editionFormat = ref<EditionFormat>('')
const editionStatement = ref('')
const editionPublisher = ref('')
const editionPubDate = ref('')
const editionIsbn13 = ref('')
const editionDownloadUrl = ref('')
const editionDownloadNote = ref('')
const editionReadUrl = ref('')

const jsonRaw = ref('')
const skipExisting = ref(true)
const localError = ref<string | null>(null)
const dialogRef = ref<HTMLElement | null>(null)
/** JSON 文件只读取到编辑区，解析与作者匹配仍走现有「解析并预览」。 */
const reading = ref(false)
const jsonFileName = ref('')
const JSON_MAX_BYTES = 5 * 1024 * 1024
const previewItems = ref<ParsedBook[]>([])
const matches = ref(new Map<string, Person[]>())
const chosen = ref(new Map<string, number>())
const matching = ref(false)
const titleRef = ref<HTMLInputElement | null>(null)

/** 解析后的书目草稿：署名统一为对象，供预览与补齐人物编号。 */
type ParsedBook = Omit<BookImportItem, 'authors'> & { authors: BookAuthorInput[] }

const STATUS_OPTIONS: { value: ReadingStatus; label: string }[] = [
  { value: 'want_to_read', label: '想读' },
  { value: 'reading', label: '在读' },
  { value: 'read', label: '已读' },
  { value: 'on_hold', label: '搁置' },
]



const FORMAT_OPTIONS: { value: EditionFormat; label: string }[] = [
  { value: '', label: '未指定格式' },
  { value: 'paper', label: '纸质书' },
  { value: 'epub', label: 'EPUB' },
  { value: 'pdf', label: 'PDF' },
  { value: 'audio', label: '有声书' },
  { value: 'other', label: '其他' },
]

const RATING_OPTIONS: { value: number | null; label: string }[] = [
  { value: null, label: '未评分' },
  { value: 5, label: '5 星' },
  { value: 4, label: '4 星' },
  { value: 3, label: '3 星' },
  { value: 2, label: '2 星' },
  { value: 1, label: '1 星' },
]

const JSON_TEMPLATE = `[
  {
    "title": "深入理解计算机系统",
    "authors": [
      { "name": "Randal E. Bryant", "role": "author" },
      { "name": "龚奕利", "role": "translator" }
    ],
    "reading_status": "reading",
    "rating": 5,
    "tags": ["计算机基础", "系统"],
    "editions": [
      {
        "edition_statement": "原书第 3 版",
        "format": "pdf",
        "download_url": "https://example.com/csapp.pdf",
        "download_note": "提取码: abcd"
      }
    ]
  }
]`

function resetForm(book: BookDetail | null): void {
  localError.value = null
  mode.value = 'form'
  jsonRaw.value = ''
  jsonFileName.value = ''
  reading.value = false
  previewItems.value = []
  matches.value.clear()
  chosen.value.clear()
  if (!book) {
    title.value = ''
    subtitle.value = ''
    originalTitle.value = ''
    language.value = ''
    authors.value = []
    selectedShelfIds.value = props.defaultShelfId ? [props.defaultShelfId] : []
    tagsText.value = ''
    readingStatus.value = 'want_to_read'
    rating.value = null
    series.value = ''
    seriesIndex.value = ''
    coverUrl.value = ''
    startedAt.value = ''
    finishedAt.value = ''
    description.value = ''
    metaOpen.value = false
    editionOpen.value = false
    editionFormat.value = ''
    editionStatement.value = ''
    editionPublisher.value = ''
    editionPubDate.value = ''
    editionIsbn13.value = ''
    editionDownloadUrl.value = ''
    editionDownloadNote.value = ''
    editionReadUrl.value = ''
    return
  }

  title.value = book.title
  subtitle.value = book.subtitle
  originalTitle.value = book.original_title
  language.value = book.language
  authors.value = book.authors.map(({ id, name, role }) => ({ id, name, role }))
  selectedShelfIds.value = book.shelves.map((s) => s.id)
  tagsText.value = book.tags.map((t) => t.name).join(', ')
  readingStatus.value = book.reading_status
  rating.value = book.rating
  series.value = book.series
  seriesIndex.value = book.series_index !== null ? String(book.series_index) : ''
  coverUrl.value = book.cover_url
  startedAt.value = book.started_at ?? ''
  finishedAt.value = book.finished_at ?? ''
  description.value = book.description
  metaOpen.value = Boolean(
    book.subtitle || book.original_title || book.language || book.series || book.cover_url || book.description,
  )
  editionOpen.value = false
}

watch(
  () => [props.open, props.book] as const,
  ([open, book]) => {
    if (!open) return
    resetForm(book)
    nextTick(() => {
      titleRef.value?.focus()
    })
  },
  { immediate: true },
)



function toggleShelfSelection(id: number): void {
  if (selectedShelfIds.value.includes(id)) {
    selectedShelfIds.value = selectedShelfIds.value.filter((x) => x !== id)
  } else {
    selectedShelfIds.value = [...selectedShelfIds.value, id]
  }
}

function parseTags(raw: string): string[] {
  return raw
    .split(/[,，、;；]/)
    .map((s) => s.trim())
    .filter(Boolean)
}

/** 解析单条书目 JSON：仅 title 必填，校验署名结构并把字符串署名归一为著者。 */
function parseBook(value: unknown): ParsedBook {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error('每条书目必须是对象')
  }
  const row = value as Record<string, unknown>
  if (typeof row.title !== 'string' || !row.title.trim()) {
    throw new Error('每条书目必须包含非空 title')
  }
  if (row.authors !== undefined && !Array.isArray(row.authors)) {
    throw new Error('authors 必须是数组')
  }
  const authors = (row.authors ?? []).map((item: unknown) => {
    if (typeof item === 'string') {
      const name = item.trim()
      if (!name) throw new Error('署名缺少姓名')
      return { name, role: 'author' as AuthorRole }
    }
    if (!item || typeof item !== 'object' || Array.isArray(item)) {
      throw new Error('署名必须是姓名对象或字符串')
    }
    const a = item as Record<string, unknown>
    if (typeof a.name !== 'string' || !a.name.trim()) throw new Error('署名缺少姓名')
    const role = a.role ?? 'author'
    if (typeof role !== 'string' || !Object.hasOwn(roles, role)) {
      throw new Error(`未知署名角色 ${String(role)}`)
    }
    if (a.id !== undefined && typeof a.id !== 'number') throw new Error('作者编号必须为数字')
    return a.id !== undefined
      ? { id: a.id, name: a.name.trim(), role: role as AuthorRole }
      : { name: a.name.trim(), role: role as AuthorRole }
  })
  return { ...(row as unknown as BookImportItem), title: row.title.trim(), authors }
}

/** 解析 JSON 并按姓名探测已有作者：库中同名或跨书目共用的署名需用户显式指定人物。 */
async function previewBooks(): Promise<void> {
  if (matching.value) return
  const raw = jsonRaw.value.trim()
  if (!raw) {
    localError.value = '请先粘贴 JSON 内容'
    return
  }
  localError.value = null
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    localError.value = 'JSON 格式解析失败，请检查括号与引号'
    return
  }
  const values = Array.isArray(parsed) ? parsed : [parsed]
  if (!values.length || values.length > 500) {
    localError.value = '请提供 1 至 500 条书目'
    return
  }
  matching.value = true
  try {
    const drafts = values.map(parseBook)
    const nameCounts = new Map<string, number>()
    for (const draft of drafts) {
      const names = new Set(draft.authors.filter((a) => a.id === undefined).map((a) => a.name))
      for (const name of names) nameCounts.set(name, (nameCounts.get(name) ?? 0) + 1)
    }
    matches.value.clear()
    chosen.value.clear()
    for (const name of nameCounts.keys()) {
      const people: Person[] = []
      for (let page = 1; ; page++) {
        const result = await findAuthors(name, page)
        people.push(...result.items.filter((a) => a.name === name))
        if (page * 30 >= result.total) break
      }
      // 与作品导入一致：同名新署名跨书目复用必须由用户明确指定，不靠字符串自动合并。
      if (people.length || (nameCounts.get(name) ?? 0) > 1) matches.value.set(name, people)
    }
    previewItems.value = drafts
  } catch (reason) {
    localError.value = reason instanceof Error ? reason.message : '预览失败'
  } finally {
    matching.value = false
  }
}

/** 新建人物并选定为当前姓名的共用作者，避免同名署名被静默拆成多个人物。 */
async function createPerson(name: string): Promise<void> {
  if (matching.value) return
  matching.value = true
  localError.value = null
  try {
    const person = await saveAuthor({ name, aliases: '', lifespan: '', bio: '' })
    matches.value.set(name, [...(matches.value.get(name) ?? []), person])
    chosen.value.set(name, person.id)
  } catch (reason) {
    localError.value = messageOf(reason, '新建作者失败')
  } finally {
    matching.value = false
  }
}

/** 返回 JSON 编辑态并丢弃预览；原文保留供修改。 */
function backToRaw(): void {
  previewItems.value = []
  matches.value.clear()
  chosen.value.clear()
  localError.value = null
}

function submitForm(): void {
  if (props.saving) return
  localError.value = null

  if (mode.value === 'json') {
    if (!previewItems.value.length) return
    const items = previewItems.value.map((book) => ({
      ...book,
      authors: book.authors.map((a) => (a.id !== undefined ? a : { ...a, id: chosen.value.get(a.name) })),
    }))
    emit('submit-import', items, skipExisting.value)
    return
  }

  const trimmedTitle = title.value.trim()
  if (!trimmedTitle) {
    localError.value = '书名不能为空'
    titleRef.value?.focus()
    return
  }

  let parsedSeriesIndex: number | null = null
  if (seriesIndex.value.trim()) {
    const num = Number(seriesIndex.value.trim())
    if (!Number.isFinite(num) || num < 0) {
      localError.value = '丛书序号必须为非负数字（支持小数如 2.5）'
      return
    }
    parsedSeriesIndex = num
  }

  const dateRe = /^\d{4}-\d{2}-\d{2}$/
  if (startedAt.value.trim() && !dateRe.test(startedAt.value.trim())) {
    localError.value = '开始阅读日期请使用 YYYY-MM-DD 格式'
    return
  }
  if (finishedAt.value.trim() && !dateRe.test(finishedAt.value.trim())) {
    localError.value = '读完日期请使用 YYYY-MM-DD 格式'
    return
  }

  const cleanAuthors = authors.value
  const tags = parseTags(tagsText.value)

  if (isEdit.value && props.book) {
    const payload: BookUpdatePayload = {
      id: props.book.id,
      title: trimmedTitle,
      subtitle: subtitle.value.trim(),
      original_title: originalTitle.value.trim(),
      language: language.value.trim(),
      description: description.value.trim(),
      series: series.value.trim(),
      series_index: parsedSeriesIndex,
      clear_series_index: parsedSeriesIndex === null,
      cover_url: coverUrl.value.trim(),
      reading_status: readingStatus.value,
      rating: rating.value,
      clear_rating: rating.value === null,
      started_at: startedAt.value || null,
      clear_started_at: !startedAt.value,
      finished_at: finishedAt.value || null,
      clear_finished_at: !finishedAt.value,
      authors: cleanAuthors,
      tags,
      shelf_ids: selectedShelfIds.value,
    }
    emit('submit-update', payload)
    return
  }

  const hasEdition = Boolean(
    editionFormat.value ||
      editionStatement.value.trim() ||
      editionPublisher.value.trim() ||
      editionPubDate.value.trim() ||
      editionIsbn13.value.trim() ||
      editionDownloadUrl.value.trim() ||
      editionDownloadNote.value.trim() ||
      editionReadUrl.value.trim(),
  )

  const payload: BookCreatePayload = {
    title: trimmedTitle,
    subtitle: subtitle.value.trim(),
    original_title: originalTitle.value.trim(),
    language: language.value.trim(),
    description: description.value.trim(),
    series: series.value.trim(),
    series_index: parsedSeriesIndex,
    cover_url: coverUrl.value.trim(),
    reading_status: readingStatus.value,
    rating: rating.value,
    started_at: startedAt.value || null,
    finished_at: finishedAt.value || null,
    authors: cleanAuthors,
    tags,
    shelf_ids: selectedShelfIds.value,
    edition: hasEdition
      ? {
          format: editionFormat.value,
          edition_statement: editionStatement.value.trim(),
          publisher: editionPublisher.value.trim(),
          pub_date: editionPubDate.value.trim(),
          isbn13: editionIsbn13.value.trim(),
          download_url: editionDownloadUrl.value.trim(),
          download_note: editionDownloadNote.value.trim(),
          read_url: editionReadUrl.value.trim(),
        }
      : null,
  }
  emit('submit-create', payload)
}

function fillTemplate(): void {
  backToRaw()
  jsonRaw.value = JSON_TEMPLATE
}

/** 读取 .json 文件文本到编辑区；清空已解析预览，避免新旧数据叠在一起。 */
async function loadJsonFile(file: File): Promise<void> {
  localError.value = null
  if (!file.name.toLowerCase().endsWith('.json')) {
    localError.value = '仅支持导入 .json 文件'
    return
  }
  if (file.size > JSON_MAX_BYTES) {
    localError.value = `文件过大（${(file.size / 1024 / 1024).toFixed(1)} MB），上限 5 MB`
    return
  }
  reading.value = true
  try {
    const text = await file.text()
    if (!text.trim()) {
      localError.value = '文件内容为空'
      return
    }
    backToRaw()
    jsonRaw.value = text
    jsonFileName.value = file.name
  } catch {
    localError.value = '读取文件失败，请确认文件为 UTF-8 编码的 JSON'
  } finally {
    reading.value = false
  }
}

async function onJsonFileSelected(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    await loadJsonFile(file)
  } finally {
    input.value = ''
  }
}

/** 拖入窗口的 JSON 文件：只在新建书籍的 JSON 导入态接收。 */
const { dragging } = useFileDrop({
  target: dialogRef,
  isBusy: () => props.saving || reading.value || mode.value !== 'json' || isEdit.value,
  onFiles: (files) => {
    const file = files.find((f) => f.name.toLowerCase().endsWith('.json'))
    if (!file) {
      localError.value = '仅支持导入 .json 文件'
      return
    }
    return loadJsonFile(file)
  },
})
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @mousedown.self="emit('close')">
      <form
        ref="dialogRef"
        class="qm-dialog qm-book-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-book-dialog-title"
        @submit.prevent="submitForm"
        @keydown.esc.stop="emit('close')"
      >
        <div class="qm-dialog-head qm-book-dialog-head">
          <h2 id="qm-book-dialog-title">{{ isEdit ? '编辑书籍' : '录入新书' }}</h2>
          <QmSegmented
            v-if="!isEdit"
            v-model="mode"
            :options="BOOK_ENTRY_MODE_OPTIONS"
            mode="tabs"
            label="录入方式"
            id="qm-book-mode-tabs"
            density="compact"
            fit="content"
          />
        </div>

        <div
          v-if="mode === 'json'"
          id="qm-book-dialog-mode-panel"
          class="qm-dialog-body qm-book-dialog-body"
          :role="!isEdit ? 'tabpanel' : undefined"
          :aria-labelledby="!isEdit ? 'qm-book-mode-json' : undefined"
        >
          <template v-if="!previewItems.length">
            <div class="qm-book-json-bar">
              <span class="qm-field-hint">支持单个书目对象或书目对象数组，仅 title 必填</span>
              <QmButton variant="text" size="sm" @click="fillTemplate">填入示例</QmButton>
            </div>
            <textarea
              v-model="jsonRaw"
              class="qm-input qm-book-textarea-lg"
              rows="12"
              placeholder="粘贴书目 JSON 数组或对象，已有作者可只写 name，预览时匹配人物或新建"
              aria-label="书目 JSON"
            />
            <div class="qm-book-json-foot">
              <span class="qm-field-hint">
                {{ jsonFileName ? `已载入 ${jsonFileName}，点击「解析并预览」继续` : '也可将 .json 文件直接拖入本窗口' }}
              </span>
              <label class="qm-file-pick">
                <span class="qm-btn text qm-btn-sm">{{ reading ? '读取中…' : '选择文件' }}</span>
                <input
                  type="file"
                  accept=".json,application/json"
                  hidden
                  :disabled="props.saving || reading"
                  @change="onJsonFileSelected"
                />
              </label>
            </div>
            <div class="qm-book-switch-row">
              <span class="qm-field-hint">跳过书库中已存在的同名书籍</span>
              <button
                type="button"
                class="qm-switch"
                role="switch"
                aria-label="跳过书库中已存在的同名书籍"
                :aria-checked="skipExisting"
                @click="skipExisting = !skipExisting"
              ></button>
            </div>
          </template>

          <template v-else>
            <p class="qm-book-import-hint">
              预览后按姓名匹配已有作者；已有同名作者或跨书目共用的姓名须在匹配行指定人物，不同人物同名请在 JSON 中直接填写
              <code>id</code> 与 <code>name</code>。
            </p>
            <section v-if="matches.size" class="qm-book-import-sec">
              <h3 class="qm-book-import-title">署名作者匹配</h3>
              <div class="qm-book-import-list">
                <div v-for="[name, people] in matches" :key="name" class="qm-book-match-row">
                  <span class="qm-book-match-name">{{ name }}</span>
                  <div class="qm-book-match-ops">
                    <QmSelect
                      v-if="people.length"
                      :model-value="chosen.get(name)"
                      :aria-label="`匹配作者 ${name}`"
                      :disabled="matching || props.saving"
                      :options="people.map((p) => ({ value: p.id, label: `${p.name}${p.lifespan ? ` ${p.lifespan}` : ''} #${p.id}` }))"
                      @update:model-value="(id) => id !== undefined && chosen.set(name, id)"
                    />
                    <QmButton
                      v-if="!chosen.has(name)"
                      size="sm"
                      :disabled="matching || props.saving"
                      @click="createPerson(name)"
                    >
                      新建作者并共用
                    </QmButton>
                  </div>
                </div>
              </div>
            </section>
            <section class="qm-book-import-sec">
              <h3 class="qm-book-import-title">待导入书目（{{ previewItems.length }}）</h3>
              <div class="qm-book-import-list">
                <div v-for="(book, i) in previewItems" :key="i" class="qm-book-preview-row">
                  <strong>{{ book.title }}</strong>
                  <span class="qm-book-preview-authors">{{ book.authors.map((a) => a.name).join('、') || '未署作者' }}</span>
                </div>
              </div>
            </section>
          </template>
        </div>

        <div
          v-else
          id="qm-book-dialog-mode-panel"
          class="qm-dialog-body qm-book-dialog-body"
          :role="!isEdit ? 'tabpanel' : undefined"
          :aria-labelledby="!isEdit ? 'qm-book-mode-form' : undefined"
        >
          <label class="qm-field">
            <span class="qm-field-label">书名 *</span>
            <input
              ref="titleRef"
              v-model="title"
              class="qm-input"
              maxlength="255"
              placeholder="输入书名（唯一必填项）"
            />
          </label>

          <AuthorPicker v-model="authors" />

          <div v-if="props.shelves.length" class="qm-field">
            <span class="qm-field-label">归入专题书架（可多选）</span>
            <div class="qm-shelf-checks">
              <button
                v-for="sh in props.shelves"
                :key="sh.id"
                type="button"
                class="qm-shelf-check-chip"
                :class="{ active: selectedShelfIds.includes(sh.id) }"
                :aria-pressed="selectedShelfIds.includes(sh.id)"
                @click="toggleShelfSelection(sh.id)"
              >
                {{ '· '.repeat(sh.level) }}{{ sh.name }}
              </button>
            </div>
          </div>

          <div class="qm-book-grid-2">
            <div class="qm-field">
              <QmRadioGroup
                v-model="readingStatus"
                :options="STATUS_OPTIONS"
                label="阅读状态"
                orientation="horizontal"
              />
            </div>
            <div class="qm-field">
              <span class="qm-field-label">评分</span>
              <QmSelect v-model="rating" :options="RATING_OPTIONS" aria-label="评分" />
            </div>
          </div>

          <label class="qm-field">
            <span class="qm-field-label">标签（逗号分隔，可选）</span>
            <input v-model="tagsText" class="qm-input" placeholder="如：计算机, 经典, 工具书" />
          </label>

          <div v-if="!isEdit" class="qm-book-fold">
            <button type="button" class="qm-book-fold-btn" @click="editionOpen = !editionOpen">
              <span>{{ editionOpen ? '▾' : '▸' }} 主载体与下载 / 在线阅读入口（可选）</span>
            </button>
            <div v-if="editionOpen" class="qm-book-fold-body">
              <div class="qm-book-grid-2">
                <div class="qm-field">
                  <span class="qm-field-label">载体格式</span>
                  <QmSelect v-model="editionFormat" :options="FORMAT_OPTIONS" aria-label="载体格式" />
                </div>
                <label class="qm-field">
                  <span class="qm-field-label">版次 / 译本说明</span>
                  <input v-model="editionStatement" class="qm-input" placeholder="如：中华书局点校本" />
                </label>
              </div>
              <label class="qm-field">
                <span class="qm-field-label">文件下载地址</span>
                <input
                  v-model="editionDownloadUrl"
                  class="qm-input"
                  maxlength="1024"
                  placeholder="https://... 或网盘/NAS 链接"
                />
              </label>
              <label class="qm-field">
                <span class="qm-field-label">在线阅读入口（书籍主页，如识典古籍）</span>
                <input
                  v-model="editionReadUrl"
                  class="qm-input"
                  maxlength="1024"
                  placeholder="https://www.shidianguji.com/zh/book/..."
                />
              </label>
              <div class="qm-book-grid-2">
                <label class="qm-field">
                  <span class="qm-field-label">下载说明 / 提取码</span>
                  <input v-model="editionDownloadNote" class="qm-input" placeholder="如：提取码 abcd" />
                </label>
                <label class="qm-field">
                  <span class="qm-field-label">ISBN-13</span>
                  <input v-model="editionIsbn13" class="qm-input" placeholder="978..." />
                </label>
              </div>
              <div class="qm-book-grid-2">
                <label class="qm-field">
                  <span class="qm-field-label">出版社</span>
                  <input v-model="editionPublisher" class="qm-input" />
                </label>
                <label class="qm-field">
                  <span class="qm-field-label">出版日期</span>
                  <input v-model="editionPubDate" class="qm-input" placeholder="如：2023-05" />
                </label>
              </div>
            </div>
          </div>

          <div class="qm-book-fold">
            <button type="button" class="qm-book-fold-btn" @click="metaOpen = !metaOpen">
              <span>{{ metaOpen ? '▾' : '▸' }} 更多书目信息（副标题、原名、丛书、封面、简介）</span>
            </button>
            <div v-if="metaOpen" class="qm-book-fold-body">
              <div class="qm-book-grid-2">
                <label class="qm-field">
                  <span class="qm-field-label">副标题</span>
                  <input v-model="subtitle" class="qm-input" />
                </label>
                <label class="qm-field">
                  <span class="qm-field-label">原书名</span>
                  <input v-model="originalTitle" class="qm-input" />
                </label>
              </div>
              <div class="qm-book-grid-3">
                <label class="qm-field">
                  <span class="qm-field-label">语种</span>
                  <input v-model="language" class="qm-input" placeholder="中文 / 文言 / English" />
                </label>
                <label class="qm-field">
                  <span class="qm-field-label">丛书名称</span>
                  <input v-model="series" class="qm-input" />
                </label>
                <label class="qm-field">
                  <span class="qm-field-label">丛书序号</span>
                  <input v-model="seriesIndex" class="qm-input" placeholder="如 1 或 2.5" />
                </label>
              </div>
              <div class="qm-book-grid-2">
                <label class="qm-field">
                  <span class="qm-field-label">开始阅读日期</span>
                  <input v-model="startedAt" class="qm-input" placeholder="YYYY-MM-DD" maxlength="10" />
                </label>
                <label class="qm-field">
                  <span class="qm-field-label">读完日期</span>
                  <input v-model="finishedAt" class="qm-input" placeholder="YYYY-MM-DD" maxlength="10" />
                </label>
              </div>
              <label class="qm-field">
                <span class="qm-field-label">封面图片链接（http/https/data:image）</span>
                <input v-model="coverUrl" class="qm-input" placeholder="https://..." />
              </label>
              <label class="qm-field">
                <span class="qm-field-label">内容简介</span>
                <textarea v-model="description" class="qm-input qm-book-textarea" rows="3" />
              </label>
            </div>
          </div>
        </div>

        <p class="qm-dialog-msg" role="alert">{{ localError || props.error }}</p>

        <div class="qm-dialog-actions">
          <QmButton
            v-if="mode === 'json' && previewItems.length"
            variant="text"
            size="md"
            :disabled="matching || props.saving"
            @click="backToRaw"
          >← 修改原文</QmButton>
          <span class="qm-spacer"></span>
          <QmButton variant="secondary" size="md" @click="emit('close')">取消</QmButton>
          <QmButton
            v-if="mode === 'json' && !previewItems.length"
            type="button"
            variant="primary"
            size="md"
            :loading="matching"
            :disabled="!jsonRaw.trim()"
            @click="previewBooks"
          >解析并预览</QmButton>
          <QmButton
            v-else
            type="submit"
            variant="primary"
            size="md"
            :loading="props.saving"
            :disabled="mode === 'json' && chosen.size !== matches.size"
          >
            {{ mode === 'json' ? '开始导入' : isEdit ? '保存修改' : '创建书籍' }}
          </QmButton>
        </div>
        <div v-if="dragging" class="qm-book-drop" aria-hidden="true">
          <strong>松开鼠标导入 JSON</strong>
          <span class="qm-field-hint">支持 .json</span>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-book-dialog {
  position: relative;
  width: min(720px, calc(100vw - 24px));
  max-height: min(90vh, 840px);
  display: flex;
  flex-direction: column;
}

.qm-book-json-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin: 0;
}

.qm-file-pick {
  cursor: pointer;
}

.qm-book-drop {
  position: absolute;
  inset: 0;
  z-index: 5;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: 1.5px dashed var(--accent);
  border-radius: var(--radius);
  background: color-mix(in srgb, var(--surface) 92%, transparent);
  pointer-events: none;
}

.qm-book-dialog-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.qm-book-dialog-body {
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}


.qm-shelf-checks {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.qm-shelf-check-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--line-strong, var(--border));
  background: var(--surface-2, var(--surface));
  color: var(--text-2);
  font-size: 12.5px;
  cursor: pointer;
}

.qm-shelf-check-chip.active {
  background: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
  font-weight: 500;
}

.qm-book-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.qm-book-grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.qm-book-textarea,
.qm-book-textarea-lg {
  resize: vertical;
  min-height: 76px;
  font-family: inherit;
  line-height: 1.5;
}

.qm-book-textarea-lg {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
}

.qm-book-fold {
  border: 1px solid var(--line, var(--border));
  border-radius: var(--radius-sm, 6px);
  background: var(--surface-2, var(--surface));
}

.qm-book-fold-btn {
  width: 100%;
  text-align: left;
  padding: 9px 12px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-2);
  background: transparent;
  border: 0;
  cursor: pointer;
}

.qm-book-fold-body {
  padding: 0 12px 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.qm-book-json-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.qm-book-import-hint {
  margin: 0;
  font-size: 12px;
  color: var(--text-2);
}

.qm-book-import-hint code {
  font-family: var(--mono);
  font-size: 11.5px;
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--chip);
}

.qm-book-import-sec {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qm-book-import-title {
  margin: 0;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--text-3);
}

.qm-book-import-list {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow: hidden;
  background: var(--surface);
}

.qm-book-match-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--line);
}

.qm-book-match-row:last-child { border-bottom: 0; }

.qm-book-match-name {
  font-size: 13px;
  font-weight: 600;
}

.qm-book-match-ops {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.qm-book-preview-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 9px 12px;
  border-bottom: 1px solid var(--line);
  font-size: 13px;
}

.qm-book-preview-row:last-child { border-bottom: 0; }

.qm-book-preview-authors {
  font-size: 12px;
  color: var(--text-2);
}

.qm-field-hint {
  font-size: 12px;
  color: var(--text-3);
}

.qm-book-switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

@media (max-width: 767px) {
  /* 弹窗贴视口底部安全区，头部与动作区在小屏允许换行 */
  .qm-book-dialog { max-height: calc(100dvh - 24px - env(safe-area-inset-bottom)); }
  .qm-book-dialog-head { flex-wrap: wrap; gap: 8px; }
  .qm-dialog-actions { flex-wrap: wrap; padding: 14px; }
  .qm-book-json-bar { flex-wrap: wrap; }
  /* 署名匹配行上下堆叠：作者名在上，下拉与新建按钮占满整行 */
  .qm-book-match-row { flex-direction: column; align-items: stretch; gap: 6px; padding: 10px 12px; }
  .qm-book-match-ops { width: 100%; }
  .qm-book-match-ops .qm-select { flex: 1 1 140px; min-width: 0; }
}

@media (max-width: 640px) {
  .qm-book-grid-2,
  .qm-book-grid-3 {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
