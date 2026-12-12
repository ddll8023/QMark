<!-- 书目弹窗：新建/编辑书目（支持文史标引、多专题归属、署名角色 著/编/校/注/译 与纯文本/Markdown 笔记），新建态支持切换 JSON 批量导入。 -->
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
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
import type { ShelfTreeNode } from '../composables/useBooks'
import QmButton from './QmButton.vue'
import QmSelect from './QmSelect.vue'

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

const title = ref('')
const subtitle = ref('')
const originalTitle = ref('')
const language = ref('')
const authors = ref<BookAuthorInput[]>([{ name: '', role: 'author' }])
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

const jsonRaw = ref('')
const skipExisting = ref(true)
const localError = ref<string | null>(null)
const titleRef = ref<HTMLInputElement | null>(null)

const STATUS_OPTIONS: { value: ReadingStatus; label: string }[] = [
  { value: 'want_to_read', label: '想读' },
  { value: 'reading', label: '在读' },
  { value: 'read', label: '已读' },
  { value: 'on_hold', label: '搁置' },
]

const ROLE_OPTIONS: { value: AuthorRole; label: string }[] = [
  { value: 'author', label: '著' },
  { value: 'editor', label: '编' },
  { value: 'collator', label: '校' },
  { value: 'annotator', label: '注' },
  { value: 'translator', label: '译' },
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
  if (!book) {
    title.value = ''
    subtitle.value = ''
    originalTitle.value = ''
    language.value = ''
    authors.value = [{ name: '', role: 'author' }]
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
    return
  }

  title.value = book.title
  subtitle.value = book.subtitle
  originalTitle.value = book.original_title
  language.value = book.language
  authors.value = book.authors.length
    ? book.authors.map((a) => ({ name: a.name, role: a.role }))
    : [{ name: '', role: 'author' }]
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

function addAuthorRow(): void {
  authors.value.push({ name: '', role: 'author' })
}

function removeAuthorRow(idx: number): void {
  if (authors.value.length <= 1) {
    authors.value[0] = { name: '', role: 'author' }
    return
  }
  authors.value.splice(idx, 1)
}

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

function submitForm(): void {
  if (props.saving) return
  localError.value = null

  if (mode.value === 'json') {
    const raw = jsonRaw.value.trim()
    if (!raw) {
      localError.value = '请先粘贴 JSON 内容'
      return
    }
    try {
      const parsed = JSON.parse(raw) as unknown
      const items = Array.isArray(parsed) ? parsed : [parsed]
      if (!items.length || typeof items[0] !== 'object' || items[0] === null) {
        localError.value = 'JSON 必须为书目对象或书目对象数组'
        return
      }
      emit('submit-import', items as BookImportItem[], skipExisting.value)
    } catch {
      localError.value = 'JSON 格式解析失败，请检查括号与引号'
    }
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
    .map((a) => ({ name: a.name.trim(), role: a.role }))
    .filter((a) => Boolean(a.name))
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
      editionDownloadNote.value.trim(),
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
        }
      : null,
  }
  emit('submit-create', payload)
}

function fillTemplate(): void {
  jsonRaw.value = JSON_TEMPLATE
  localError.value = null
}
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @mousedown.self="emit('close')">
      <form
        class="qm-dialog qm-book-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-book-dialog-title"
        @submit.prevent="submitForm"
        @keydown.esc.stop="emit('close')"
      >
        <div class="qm-dialog-head qm-book-dialog-head">
          <h2 id="qm-book-dialog-title">{{ isEdit ? '编辑书籍' : '录入新书' }}</h2>
          <div v-if="!isEdit" class="qm-seg" role="tablist" aria-label="录入方式">
            <button
              type="button"
              class="qm-seg-item"
              :class="{ active: mode === 'form' }"
              @click="mode = 'form'"
            >表单录入</button>
            <button
              type="button"
              class="qm-seg-item"
              :class="{ active: mode === 'json' }"
              @click="mode = 'json'"
            >JSON 导入</button>
          </div>
        </div>

        <div v-if="mode === 'json'" class="qm-dialog-body qm-book-dialog-body">
          <div class="qm-book-json-bar">
            <span class="qm-field-hint">支持单个书目对象或书目对象数组，仅 title 必填</span>
            <QmButton variant="text" size="sm" @click="fillTemplate">填入示例</QmButton>
          </div>
          <textarea
            v-model="jsonRaw"
            class="qm-input qm-book-textarea-lg"
            rows="12"
            placeholder="粘贴书目 JSON 数组或对象…"
            aria-label="书目 JSON"
          />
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
        </div>

        <div v-else class="qm-dialog-body qm-book-dialog-body">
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

          <div class="qm-field">
            <div class="qm-book-row-head">
              <span class="qm-field-label">署名与角色（著 / 编 / 校 / 注 / 译）</span>
              <QmButton variant="text" size="sm" @click="addAuthorRow">＋ 添加署名</QmButton>
            </div>
            <div class="qm-author-rows">
              <div v-for="(item, idx) in authors" :key="idx" class="qm-author-row">
                <input v-model="item.name" class="qm-input" placeholder="姓名" />
                <div class="qm-author-role">
                  <QmSelect v-model="item.role" :options="ROLE_OPTIONS" aria-label="署名角色" />
                </div>
                <QmButton variant="text" size="sm" @click="removeAuthorRow(idx)">删</QmButton>
              </div>
            </div>
          </div>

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
              <span class="qm-field-label">阅读状态</span>
              <div class="qm-seg">
                <button
                  v-for="opt in STATUS_OPTIONS"
                  :key="opt.value"
                  type="button"
                  class="qm-seg-item"
                  :class="{ active: readingStatus === opt.value }"
                  @click="readingStatus = opt.value"
                >{{ opt.label }}</button>
              </div>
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
              <span>{{ editionOpen ? '▾' : '▸' }} 主载体与文件下载地址（可选）</span>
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
          <span class="qm-spacer"></span>
          <QmButton variant="secondary" size="md" @click="emit('close')">取消</QmButton>
          <QmButton type="submit" variant="primary" size="md" :loading="props.saving">
            {{ mode === 'json' ? '开始导入' : isEdit ? '保存修改' : '创建书籍' }}
          </QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-book-dialog {
  width: min(720px, calc(100vw - 24px));
  max-height: min(90vh, 840px);
  display: flex;
  flex-direction: column;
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

.qm-book-row-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.qm-author-rows {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qm-author-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 92px auto;
  gap: 6px;
  align-items: center;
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

@media (max-width: 640px) {
  .qm-book-grid-2,
  .qm-book-grid-3 {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
