<!-- 载体版本弹窗：用于给指定书籍添加或编辑版本信息、文件下载地址与在线阅读入口。 -->
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import type { BookEdition, BookEditionInput, EditionFormat } from '../api/books'
import QmButton from './QmButton.vue'
import QmSelect from './QmSelect.vue'

const props = withDefaults(
  defineProps<{
    open: boolean
    edition?: BookEdition | null
    saving?: boolean
    error?: string | null
  }>(),
  { edition: null, saving: false, error: null },
)

const emit = defineEmits<{
  submit: [payload: BookEditionInput & { clear_page_count?: boolean }, editionId: number | null]
  close: []
}>()

const isEdit = computed(() => props.edition !== null)
const format = ref<EditionFormat>('')
const editionStatement = ref('')
const isbn13 = ref('')
const isbn10 = ref('')
const publisher = ref('')
const pubDate = ref('')
const pageCount = ref('')
const downloadUrl = ref('')
const downloadNote = ref('')
const readUrl = ref('')
const localError = ref<string | null>(null)
const urlRef = ref<HTMLInputElement | null>(null)

const FORMAT_OPTIONS: { value: EditionFormat; label: string }[] = [
  { value: '', label: '未指定格式' },
  { value: 'paper', label: '纸质书' },
  { value: 'epub', label: 'EPUB' },
  { value: 'pdf', label: 'PDF' },
  { value: 'audio', label: '有声书' },
  { value: 'other', label: '其他' },
]

watch(
  () => [props.open, props.edition] as const,
  ([open, ed]) => {
    if (!open) return
    localError.value = null
    format.value = ed?.format ?? ''
    editionStatement.value = ed?.edition_statement ?? ''
    isbn13.value = ed?.isbn13 ?? ''
    isbn10.value = ed?.isbn10 ?? ''
    publisher.value = ed?.publisher ?? ''
    pubDate.value = ed?.pub_date ?? ''
    pageCount.value = ed?.page_count !== null && ed?.page_count !== undefined ? String(ed.page_count) : ''
    downloadUrl.value = ed?.download_url ?? ''
    downloadNote.value = ed?.download_note ?? ''
    readUrl.value = ed?.read_url ?? ''
    nextTick(() => {
      urlRef.value?.focus()
    })
  },
  { immediate: true },
)

function submit(): void {
  if (props.saving) return
  localError.value = null
  let parsedPages: number | null = null
  if (pageCount.value.trim()) {
    const n = Number(pageCount.value.trim())
    if (!Number.isInteger(n) || n <= 0) {
      localError.value = '页数必须为正整数'
      return
    }
    parsedPages = n
  }
  const hasAny = Boolean(
    format.value ||
      editionStatement.value.trim() ||
      isbn13.value.trim() ||
      isbn10.value.trim() ||
      publisher.value.trim() ||
      pubDate.value.trim() ||
      parsedPages !== null ||
      downloadUrl.value.trim() ||
      downloadNote.value.trim() ||
      readUrl.value.trim(),
  )
  if (!hasAny) {
    localError.value = '请至少填写一项版本信息、下载地址或在线阅读入口'
    return
  }

  emit(
    'submit',
    {
      format: format.value,
      edition_statement: editionStatement.value.trim(),
      isbn13: isbn13.value.trim(),
      isbn10: isbn10.value.trim(),
      publisher: publisher.value.trim(),
      pub_date: pubDate.value.trim(),
      page_count: parsedPages,
      clear_page_count: parsedPages === null,
      download_url: downloadUrl.value.trim(),
      download_note: downloadNote.value.trim(),
      read_url: readUrl.value.trim(),
    },
    props.edition?.id ?? null,
  )
}
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @mousedown.self="emit('close')">
      <form
        class="qm-dialog qm-edition-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-edition-dialog-title"
        @submit.prevent="submit"
        @keydown.esc.stop="emit('close')"
      >
        <div class="qm-dialog-head">
          <h2 id="qm-edition-dialog-title">{{ isEdit ? '编辑版本与链接' : '添加版本与链接' }}</h2>
        </div>

        <div class="qm-dialog-body qm-edition-body">
          <div class="qm-edition-grid">
            <div class="qm-field">
              <span class="qm-field-label">载体格式</span>
              <QmSelect v-model="format" :options="FORMAT_OPTIONS" aria-label="载体格式" />
            </div>
            <label class="qm-field">
              <span class="qm-field-label">版次 / 译本说明</span>
              <input v-model="editionStatement" class="qm-input" placeholder="如：第 3 版 / 精装版" />
            </label>
          </div>

          <label class="qm-field">
            <span class="qm-field-label">文件下载地址</span>
            <input
              ref="urlRef"
              v-model="downloadUrl"
              class="qm-input"
              maxlength="1024"
              placeholder="https://... 或网盘/NAS 链接"
            />
          </label>

          <label class="qm-field">
            <span class="qm-field-label">下载说明 / 提取码</span>
            <input v-model="downloadNote" class="qm-input" placeholder="如：提取码 1234 / 无水印版" />
          </label>

          <label class="qm-field">
            <span class="qm-field-label">在线阅读入口（书籍主页，如识典古籍）</span>
            <input
              v-model="readUrl"
              class="qm-input"
              maxlength="1024"
              placeholder="https://www.shidianguji.com/zh/book/..."
            />
          </label>

          <div class="qm-edition-grid">
            <label class="qm-field">
              <span class="qm-field-label">出版社</span>
              <input v-model="publisher" class="qm-input" />
            </label>
            <label class="qm-field">
              <span class="qm-field-label">出版日期</span>
              <input v-model="pubDate" class="qm-input" placeholder="如：2024-01" />
            </label>
          </div>

          <div class="qm-edition-grid-3">
            <label class="qm-field">
              <span class="qm-field-label">ISBN-13</span>
              <input v-model="isbn13" class="qm-input" />
            </label>
            <label class="qm-field">
              <span class="qm-field-label">ISBN-10</span>
              <input v-model="isbn10" class="qm-input" />
            </label>
            <label class="qm-field">
              <span class="qm-field-label">页数</span>
              <input v-model="pageCount" class="qm-input" placeholder="如：420" />
            </label>
          </div>
        </div>

        <p class="qm-dialog-msg" role="alert">{{ localError || props.error }}</p>

        <div class="qm-dialog-actions">
          <span class="qm-spacer"></span>
          <QmButton variant="secondary" size="md" @click="emit('close')">取消</QmButton>
          <QmButton type="submit" variant="primary" size="md" :loading="props.saving">保存</QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-edition-dialog {
  width: min(560px, calc(100vw - 24px));
}

.qm-edition-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.qm-edition-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.qm-edition-grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

@media (max-width: 600px) {
  .qm-edition-grid,
  .qm-edition-grid-3 {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
