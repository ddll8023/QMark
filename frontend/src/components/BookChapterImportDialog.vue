<!-- 书籍正文拆章导入弹窗：支持选择或拖入 .txt / .md 文件、直接粘贴文本，按 Markdown 标题或中文章节正则切分预览后批量入库。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useFileDrop } from '../composables/useFileDrop'
import QmButton from './QmButton.vue'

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
/** 文件内容与输入框解耦：整本书只存字符串，不绑到 textarea 触发 DOM 排版。 */
const fileText = ref('')
const fileName = ref('')
const fileSize = ref(0)
const reading = ref(false)
const splitMode = ref<SplitMode>('auto')
const replaceExisting = ref(false)
const localError = ref<string | null>(null)
const sourceText = computed(() => fileText.value || rawText.value)

function extensionOf(name: string): string {
  const idx = name.lastIndexOf('.')
  return idx < 0 ? '' : name.slice(idx + 1).toLowerCase()
}

const { dragging } = useFileDrop({
  target: dialogRef,
  isBusy: () => props.saving || reading.value,
  onFiles: (files) => {
    const file = files.find((f) => ALLOWED_EXT.has(extensionOf(f.name)))
    if (!file) {
      localError.value = '仅支持导入 .txt 或 .md 文件'
      return
    }
    return loadFile(file)
  },
})

const SPLIT_OPTIONS: { value: SplitMode; label: string; hint: string }[] = [
  { value: 'auto', label: '自动识别', hint: '自动识别：# 标题或 第X章 任一种命中即切分' },
  { value: 'markdown', label: '按标题', hint: '按 Markdown 一级/二级标题切分' },
  { value: 'zh_chapter', label: '按章节', hint: '按中文章节（第X章/回/节/卷）切分' },
  { value: 'single', label: '不切分', hint: '不切分，整份文本作为单章导入' },
]
/** 当前拆章规则的完整说明：四项枚举平铺后，长解释放到下方一行，避免按钮标签过长。 */
const splitHint = computed(() => SPLIT_OPTIONS.find((item) => item.value === splitMode.value)?.hint ?? '')

const MD_HEADING_RE = /^#{1,2}\s+(.+?)\s*$/
const ZH_CHAPTER_RE = /^\s*(第[零一二三四五六七八九十百千万两0-9]+[章回节卷篇集部][^\n]{0,60}|序章|楔子|引子|尾声|番外[^\n]{0,40})\s*$/

watch(
  () => props.open,
  (open) => {
    if (!open) return
    rawText.value = ''
    fileText.value = ''
    fileName.value = ''
    fileSize.value = 0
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

const previewChapters = computed(() => splitChapters(sourceText.value, splitMode.value))

function clearFile(): void {
  fileText.value = ''
  fileName.value = ''
  fileSize.value = 0
  localError.value = null
}

async function loadFile(file: File): Promise<void> {
  localError.value = null
  if (!ALLOWED_EXT.has(extensionOf(file.name))) {
    localError.value = '仅支持导入 .txt 或 .md 文件'
    return
  }
  if (file.size > MAX_FILE_BYTES) {
    localError.value = `文件过大（${(file.size / 1024 / 1024).toFixed(1)} MB），上限 ${MAX_FILE_BYTES / 1024 / 1024} MB`
    return
  }
  reading.value = true
  try {
    const text = await file.text()
    if (!text.trim()) {
      localError.value = '文件内容为空'
      return
    }
    rawText.value = ''
    fileText.value = text
    fileName.value = file.name
    fileSize.value = file.size
  } catch {
    localError.value = '读取文件失败，请确认文件为 UTF-8 文本格式'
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
  fileText.value = text
  fileName.value = '粘贴的文本'
  fileSize.value = new Blob([text]).size
}

async function onFileSelected(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    await loadFile(file)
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
  const chapters = previewChapters.value
  const encoder = new TextEncoder()
  let payloadBytes = 0
  for (const ch of chapters) {
    const bytes = encoder.encode(ch.content).byteLength
    if (bytes > MAX_CHAPTER_BYTES) {
      localError.value = `章节「${ch.title.slice(0, 24)}」正文超过 16 MB 上限，请改用按标题或中文章节切分`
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
              <span class="qm-btn qm-btn-secondary qm-btn-sm">选择 .txt / .md 文件</span>
              <input type="file" accept=".txt,.md,.markdown,text/plain,text/markdown" hidden @change="onFileSelected" />
            </label>
            <div class="qm-import-mode-select">
              <div class="qm-seg" role="radiogroup" aria-label="拆章规则">
                <button
                  v-for="opt in SPLIT_OPTIONS"
                  :key="opt.value"
                  type="button"
                  role="radio"
                  class="qm-seg-item"
                  :class="{ active: splitMode === opt.value }"
                  :aria-checked="splitMode === opt.value"
                  @click="splitMode = opt.value"
                >{{ opt.label }}</button>
              </div>
              <p class="qm-field-hint qm-import-mode-hint">{{ splitHint }}</p>
            </div>
          </div>
          <p class="qm-field-hint qm-import-ch-drop-hint">
            {{ reading ? '正在读取文件…' : '也可将 .txt / .md 文件直接拖入本窗口' }}
          </p>

          <div v-if="fileText" class="qm-import-ch-file">
            <div class="qm-import-ch-file-main">
              <strong class="qm-import-ch-file-name">{{ fileName }}</strong>
              <span class="qm-muted">{{ (fileSize / 1024 / 1024).toFixed(1) }} MB · {{ fileText.length }} 字符</span>
            </div>
            <button type="button" class="qm-btn qm-btn-secondary qm-btn-sm" @click="clearFile">清除内容</button>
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
              <strong>拆章预览：共 {{ previewChapters.length }} 章</strong>
              <span class="qm-muted">总计约 {{ sourceText.length }} 字符</span>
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
          <span class="qm-muted">支持 .txt / .md</span>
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

.qm-import-ch-file {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
  padding: 10px 12px;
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
  .qm-import-ch-file { flex-wrap: wrap; padding: 10px; }
  .qm-import-preview-head { flex-wrap: wrap; gap: 4px 8px; }
  .qm-import-ch-body { gap: 10px; }
}
</style>
