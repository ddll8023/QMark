<!-- 书籍正文导入弹窗：支持一次选择或拖入多个 .txt / .md 文件（每文件一章）或粘贴文本按标题/章节正则拆章，预览后批量入库。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useFileDrop } from '../composables/useFileDrop'
import QmButton from './QmButton.vue'
import QmRadioGroup from './QmRadioGroup.vue'

type SplitMode = 'auto' | 'markdown' | 'zh_chapter' | 'single'

/** 超过该长度的粘贴不再进 textarea（整本正文会卡住 DOM），改走与文件相同的内存通道。 */
const MAX_PASTE_CHARS = 200_000
const ALLOWED_EXT = new Set(['txt', 'md', 'markdown'])
/** 文件内容只存内存不进入输入框；上限防止主线程拆章与请求体过大。 */
const MAX_FILE_BYTES = 20 * 1024 * 1024
/** 与后端 MAX_CHAPTER_CONTENT_BYTES、MySQL MEDIUMTEXT 对齐；单章超限写库会失败，提交前拦截。 */
const MAX_CHAPTER_BYTES = 16_000_000
/** 线上反代 50m 上限，留出 JSON 转义余量。 */
const MAX_PAYLOAD_BYTES = 45 * 1024 * 1024
/** 与后端 BookChapterImportRequest.chapters 的 max_length=2000 对齐。 */
const MAX_CHAPTERS = 2000

const props = withDefaults(
  defineProps<{
    open: boolean
    bookTitle: string
    hasExistingChapters: boolean
    saving?: boolean
    error?: string | null
  }>(),
  { saving: false, error: null },
)

const emit = defineEmits<{
  submit: [chapters: { title: string; content: string }[], replaceExisting: boolean]
  close: []
}>()

const dialogRef = ref<HTMLElement | null>(null)
const rawText = ref('')

interface LoadedFile {
  name: string
  size: number
  text: string
}

/** 文件内容与输入框解耦：整本书只存字符串数组，不绑到 textarea 触发 DOM 排版。 */
const loadedFiles = ref<LoadedFile[]>([])
const isMultiFile = computed(() => loadedFiles.value.length > 1)
const reading = ref(false)
const splitMode = ref<SplitMode>('auto')
const replaceExisting = ref(false)
const localError = ref<string | null>(null)
/** 单文件或粘贴的切分输入；多文件模式每文件直接成章，不走这里。 */
const singleText = computed(() =>
  loadedFiles.value.length === 1 ? loadedFiles.value[0].text : loadedFiles.value.length === 0 ? rawText.value : '',
)
const previewChars = computed(() =>
  isMultiFile.value
    ? loadedFiles.value.reduce((sum, f) => sum + f.text.length, 0)
    : singleText.value.length,
)

function extensionOf(name: string): string {
  const idx = name.lastIndexOf('.')
  return idx < 0 ? '' : name.slice(idx + 1).toLowerCase()
}

/** 多文件模式下用文件名（去扩展名）作章标题。 */
function titleFromFile(name: string): string {
  const idx = name.lastIndexOf('.')
  const base = idx > 0 ? name.slice(0, idx) : name
  return (base.trim() || name).slice(0, 255)
}

const { dragging } = useFileDrop({
  target: dialogRef,
  isBusy: () => props.saving || reading.value,
  onFiles: (files) => loadFiles(files),
})

const SPLIT_OPTIONS: { value: SplitMode; label: string; hint: string }[] = [
  { value: 'auto', label: '自动识别', hint: '自动识别：# 标题或 第X章 任一种命中即切分' },
  { value: 'markdown', label: '按标题', hint: '按 Markdown 一级/二级标题切分' },
  { value: 'zh_chapter', label: '按章节', hint: '按中文章节（第X章/回/节/卷）切分' },
  { value: 'single', label: '不切分', hint: '不切分，整份文本作为单章导入' },
]
const SPLIT_RADIO_OPTIONS = SPLIT_OPTIONS.map(({ value, label }) => ({ value, label }))
/** 当前拆章规则的完整说明：四项枚举平铺后，长解释放到下方一行，避免按钮标签过长。 */
const splitHint = computed(() => SPLIT_OPTIONS.find((item) => item.value === splitMode.value)?.hint ?? '')

const MD_HEADING_RE = /^#{1,2}\s+(.+?)\s*$/
const ZH_CHAPTER_RE = /^\s*(第[零一二三四五六七八九十百千万两0-9]+[章回节卷篇集部][^\n]{0,60}|序章|楔子|引子|尾声|番外[^\n]{0,40})\s*$/

watch(
  () => props.open,
  (open) => {
    if (!open) return
    rawText.value = ''
    loadedFiles.value = []
    reading.value = false
    splitMode.value = 'auto'
    replaceExisting.value = false
    localError.value = null
  },
)

function splitChapters(text: string, mode: SplitMode): { title: string; content: string }[] {
  const normalized = text.replace(/\r\n/g, '\n').trim()
  if (!normalized) return []
  if (mode === 'single') {
    return [{ title: props.bookTitle || '正文', content: normalized }]
  }

  const lines = normalized.split('\n')
  const chapters: { title: string; content: string }[] = []
  let currentTitle = ''
  let buffer: string[] = []

  const flush = () => {
    const body = buffer.join('\n').trim()
    if (!currentTitle && !body) return
    chapters.push({
      title: (currentTitle || (chapters.length === 0 ? '前言 / 引子' : `第 ${chapters.length + 1} 章`)).slice(0, 255),
      content: body,
    })
    buffer = []
  }

  for (const line of lines) {
    const mdMatch = (mode === 'markdown' || mode === 'auto') ? line.match(MD_HEADING_RE) : null
    const zhMatch = !mdMatch && (mode === 'zh_chapter' || mode === 'auto') ? line.match(ZH_CHAPTER_RE) : null
    if (mdMatch) {
      flush()
      currentTitle = mdMatch[1].trim()
    } else if (zhMatch) {
      flush()
      currentTitle = zhMatch[1].trim()
    } else {
      buffer.push(line)
    }
  }
  flush()

  if (!chapters.length) {
    return [{ title: props.bookTitle || '正文', content: normalized }]
  }
  return chapters
}

const previewChapters = computed(() => {
  if (isMultiFile.value) {
    return loadedFiles.value.map((f) => ({ title: titleFromFile(f.name), content: f.text.trim() }))
  }
  return splitChapters(singleText.value, splitMode.value)
})

function clearFile(): void {
  loadedFiles.value = []
  localError.value = null
}

/** 一次读取全部合法文件；按文件名排序后作为章节顺序，逐文件容错并记录跳过名单。 */
async function loadFiles(files: File[]): Promise<void> {
  if (reading.value) return
  localError.value = null
  const candidates = files.filter((f) => ALLOWED_EXT.has(extensionOf(f.name)))
  const invalidNames = files.filter((f) => !ALLOWED_EXT.has(extensionOf(f.name))).map((f) => f.name)
  if (!candidates.length) {
    localError.value = invalidNames.length
      ? `仅支持导入 .txt 或 .md 文件，已跳过：${invalidNames.join('、')}`
      : '仅支持导入 .txt 或 .md 文件'
    return
  }
  const oversized = candidates.find((f) => f.size > MAX_FILE_BYTES)
  if (oversized) {
    localError.value = `文件「${oversized.name}」过大（${(oversized.size / 1024 / 1024).toFixed(1)} MB），单文件上限 ${MAX_FILE_BYTES / 1024 / 1024} MB`
    return
  }
  reading.value = true
  try {
    const loaded: LoadedFile[] = []
    const skipped = [...invalidNames]
    for (const file of candidates) {
      try {
        const text = await file.text()
        if (!text.trim()) {
          skipped.push(`${file.name}（内容为空）`)
          continue
        }
        loaded.push({ name: file.name, size: file.size, text })
      } catch {
        skipped.push(`${file.name}（读取失败）`)
      }
    }
    if (!loaded.length) {
      localError.value = `所选文件均无法导入（${skipped.join('、')}），请确认文件为 UTF-8 文本`
      return
    }
    loaded.sort((a, b) => a.name.localeCompare(b.name, 'zh-CN'))
    rawText.value = ''
    loadedFiles.value = loaded
    if (skipped.length) localError.value = `已跳过：${skipped.join('、')}`
  } finally {
    reading.value = false
  }
}

function onPaste(event: ClipboardEvent): void {
  const text = event.clipboardData?.getData('text/plain') ?? ''
  if (text.length <= MAX_PASTE_CHARS) return
  event.preventDefault()
  localError.value = null
  rawText.value = ''
  loadedFiles.value = [{ name: '粘贴的文本.txt', size: new Blob([text]).size, text }]
}

async function onFileSelected(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files ?? [])
  if (!files.length) return
  try {
    await loadFiles(files)
  } finally {
    input.value = ''
  }
}

function submit(): void {
  if (props.saving) return
  localError.value = null
  if (!previewChapters.value.length) {
    localError.value = '请先选择文本文件或粘贴书籍正文'
    return
  }
  if (previewChapters.value.length > MAX_CHAPTERS) {
    localError.value = `章节数 ${previewChapters.value.length} 超过单次上限 ${MAX_CHAPTERS} 章，请分批导入`
    return
  }
  const chapters = previewChapters.value
  const encoder = new TextEncoder()
  let payloadBytes = 0
  for (const ch of chapters) {
    const bytes = encoder.encode(ch.content).byteLength
    if (bytes > MAX_CHAPTER_BYTES) {
      localError.value = isMultiFile.value
        ? `文件「${ch.title}」正文超过 16 MB 上限，请拆成多个文件后分批导入`
        : `章节「${ch.title.slice(0, 24)}」正文超过 16 MB 上限，请改用按标题或中文章节切分`
      return
    }
    payloadBytes += bytes
  }
  if (payloadBytes > MAX_PAYLOAD_BYTES) {
    localError.value = `正文约 ${(payloadBytes / 1024 / 1024).toFixed(1)} MB，超过单次导入上限，请分批导入`
    return
  }
  emit('submit', chapters, replaceExisting.value)
}
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @mousedown.self="emit('close')">
      <form
        ref="dialogRef"
        class="qm-dialog qm-import-ch-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-import-ch-title"
        @submit.prevent="submit"
        @keydown.esc.stop="emit('close')"
      >
        <div class="qm-dialog-head">
          <h2 id="qm-import-ch-title">导入正文并拆章 — 《{{ props.bookTitle }}》</h2>
        </div>

        <div class="qm-dialog-body qm-import-ch-body">
          <div class="qm-import-ch-controls">
            <label class="qm-file-pick">
              <span class="qm-btn qm-btn-secondary qm-btn-sm">选择 .txt / .md 文件（可多选）</span>
              <input type="file" multiple accept=".txt,.md,.markdown,text/plain,text/markdown" hidden @change="onFileSelected" />
            </label>
            <div class="qm-import-mode-select">
              <template v-if="!isMultiFile">
                <QmRadioGroup
                  v-model="splitMode"
                  :options="SPLIT_RADIO_OPTIONS"
                  label="拆章规则"
                  orientation="horizontal"
                />
                <p class="qm-field-hint qm-import-mode-hint">{{ splitHint }}</p>
              </template>
              <p v-else class="qm-field-hint qm-import-mode-hint">
                多文件模式：每个文件作为独立一章，标题取文件名（去扩展名），不再拆章。
              </p>
            </div>
          </div>
          <p class="qm-field-hint qm-import-ch-drop-hint">
            {{ reading ? '正在读取文件…' : '可一次选择或拖入多个 .txt / .md 文件' }}
          </p>

          <div v-if="loadedFiles.length" class="qm-import-ch-files">
            <div class="qm-import-ch-files-head">
              <strong>{{ isMultiFile ? `已选择 ${loadedFiles.length} 个文件` : '已选择文件' }}</strong>
              <button type="button" class="qm-btn qm-btn-secondary qm-btn-sm" @click="clearFile">清除内容</button>
            </div>
            <ul class="qm-import-ch-file-list">
              <li v-for="(f, idx) in loadedFiles" :key="idx" class="qm-import-ch-file">
                <span class="qm-import-idx">{{ idx + 1 }}.</span>
                <div class="qm-import-ch-file-main">
                  <strong class="qm-import-ch-file-name">{{ f.name }}</strong>
                  <span class="qm-muted">{{ (f.size / 1024 / 1024).toFixed(1) }} MB · {{ f.text.length }} 字符</span>
                </div>
              </li>
            </ul>
          </div>
          <textarea
            v-else
            v-model="rawText"
            class="qm-input qm-import-ch-text"
            rows="7"
            placeholder="也可直接在此粘贴整本或部分章节文本…"
            aria-label="书籍正文文本"
            @paste="onPaste"
          />

          <div v-if="previewChapters.length" class="qm-import-preview">
            <div class="qm-import-preview-head">
              <strong>{{ isMultiFile ? '章节预览' : '拆章预览' }}：共 {{ previewChapters.length }} 章</strong>
              <span class="qm-muted">总计约 {{ previewChars }} 字符</span>
            </div>
            <ul class="qm-import-preview-list">
              <li v-for="(ch, idx) in previewChapters.slice(0, 60)" :key="idx">
                <span class="qm-import-idx">{{ idx + 1 }}.</span>
                <span class="qm-import-title">{{ ch.title }}</span>
                <span class="qm-muted">{{ ch.content.length }} 字</span>
              </li>
              <li v-if="previewChapters.length > 60" class="qm-muted">
                …其余 {{ previewChapters.length - 60 }} 章一并导入
              </li>
            </ul>
          </div>

          <div v-if="props.hasExistingChapters" class="qm-import-switch-row">
            <span class="qm-field-hint">替换全部目录（含作品引用，不删除原作；关闭则追加普通章节）</span>
            <button
              type="button"
              class="qm-switch"
              role="switch"
              aria-label="覆盖已有章节"
              :aria-checked="replaceExisting"
              @click="replaceExisting = !replaceExisting"
            ></button>
          </div>
        </div>

        <p class="qm-dialog-msg" role="alert">{{ localError || props.error }}</p>

        <div class="qm-dialog-actions">
          <span class="qm-spacer"></span>
          <QmButton variant="secondary" size="md" @click="emit('close')">取消</QmButton>
          <QmButton type="submit" variant="primary" size="md" :loading="props.saving || reading">
            导入 {{ previewChapters.length ? `(${previewChapters.length} 章)` : '' }}
          </QmButton>
        </div>

        <div v-if="dragging" class="qm-import-ch-drop" aria-hidden="true">
          <strong>松开鼠标导入文件</strong>
          <span class="qm-muted">支持 .txt / .md，可一次拖入多个</span>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-import-ch-dialog {
  position: relative;
  width: min(680px, calc(100vw - 24px));
  max-height: min(90vh, 800px);
  display: flex;
  flex-direction: column;
}

.qm-import-ch-drop-hint {
  margin: 0;
}

.qm-import-ch-files-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 6px;
}

.qm-import-ch-file-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 132px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qm-import-ch-file {
  display: flex;
  align-items: center;
  gap: 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
  padding: 8px 10px;
}

.qm-import-ch-file-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.qm-import-ch-file-name {
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-import-ch-drop {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 2px dashed var(--accent, var(--line));
  border-radius: var(--radius);
  background: color-mix(in srgb, var(--surface) 88%, transparent);
  pointer-events: none;
  z-index: 2;
}

.qm-import-ch-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
  overflow-y: auto;
}

.qm-import-ch-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.qm-file-pick {
  cursor: pointer;
}

.qm-import-mode-select {
  flex: 1;
  min-width: 220px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.qm-import-mode-hint {
  margin: 0;
}

.qm-import-ch-text {
  resize: vertical;
  min-height: 120px;
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.5;
}

.qm-import-preview {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
  padding: 10px 12px;
}

.qm-import-preview-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12.5px;
  margin-bottom: 6px;
}

.qm-import-preview-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 150px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12.5px;
}

.qm-import-preview-list li {
  display: flex;
  align-items: center;
  gap: 8px;
}

.qm-import-idx {
  color: var(--text-3);
  width: 28px;
  flex-shrink: 0;
}

.qm-import-title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-import-switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.qm-field-hint,
.qm-muted {
  font-size: 12px;
  color: var(--text-3);
}

@media (max-width: 767px) {
  .qm-import-ch-dialog { max-height: calc(100dvh - 24px - env(safe-area-inset-bottom)); }
  .qm-import-ch-controls { gap: 8px; }
  .qm-import-mode-select { flex: 1 1 100%; min-width: 0; }
  .qm-import-ch-file { padding: 10px; }
  .qm-import-preview-head { flex-wrap: wrap; gap: 4px 8px; }
  .qm-import-ch-body { gap: 10px; }
}
</style>
