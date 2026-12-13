<!-- 书籍正文拆章导入弹窗：支持上传 .txt / .md 文件或直接粘贴大段文本，按 Markdown 标题或中文章节正则切分预览后批量入库。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import QmButton from './QmButton.vue'
import QmSelect from './QmSelect.vue'

type SplitMode = 'auto' | 'markdown' | 'zh_chapter' | 'single'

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

const rawText = ref('')
const splitMode = ref<SplitMode>('auto')
const replaceExisting = ref(false)
const localError = ref<string | null>(null)

const SPLIT_OPTIONS: { value: SplitMode; label: string }[] = [
  { value: 'auto', label: '自动识别（# 标题或 第X章）' },
  { value: 'markdown', label: '按 Markdown 一级/二级标题切分' },
  { value: 'zh_chapter', label: '按中文章节（第X章/回/节/卷）切分' },
  { value: 'single', label: '不切分（作为单章导入）' },
]

const MD_HEADING_RE = /^#{1,2}\s+(.+?)\s*$/
const ZH_CHAPTER_RE = /^\s*(第[零一二三四五六七八九十百千万两0-9]+[章回节卷篇集部][^\n]{0,60}|序章|楔子|引子|尾声|番外[^\n]{0,40})\s*$/

watch(
  () => props.open,
  (open) => {
    if (!open) return
    rawText.value = ''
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

const previewChapters = computed(() => splitChapters(rawText.value, splitMode.value))

async function onFileSelected(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  localError.value = null
  try {
    rawText.value = await file.text()
  } catch {
    localError.value = '读取文件失败，请确认文件为 UTF-8 文本格式'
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
  emit('submit', previewChapters.value, replaceExisting.value)
}
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @mousedown.self="emit('close')">
      <form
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
              <QmSelect v-model="splitMode" :options="SPLIT_OPTIONS" aria-label="拆章规则" />
            </div>
          </div>

          <textarea
            v-model="rawText"
            class="qm-input qm-import-ch-text"
            rows="7"
            placeholder="也可直接在此粘贴整本或部分章节文本…"
            aria-label="书籍正文文本"
          />

          <div v-if="previewChapters.length" class="qm-import-preview">
            <div class="qm-import-preview-head">
              <strong>拆章预览：共 {{ previewChapters.length }} 章</strong>
              <span class="qm-muted">总计约 {{ rawText.length }} 字符</span>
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
          <QmButton type="submit" variant="primary" size="md" :loading="props.saving">
            导入 {{ previewChapters.length ? `(${previewChapters.length} 章)` : '' }}
          </QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-import-ch-dialog {
  width: min(680px, calc(100vw - 24px));
  max-height: min(90vh, 800px);
  display: flex;
  flex-direction: column;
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
</style>
