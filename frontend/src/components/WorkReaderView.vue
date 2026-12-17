<!-- 独立作品阅读页面：极简毛玻璃顶栏 + 单层阅读纸张（元信息与正文一体，横向多栏分页阅读），脱离目录侧栏干扰。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { roles as ROLE_LABELS } from '../api/authors'
import type { BookShelf } from '../api/books'
import { messageOf } from '../api/client'
import { batchWorks, getWork } from '../api/works'
import { useCatalogRequest } from '../composables/useAuthors'
import { useMediaQuery } from '../composables/useMediaQuery'
import { pushToast } from '../composables/useToast'
import BookReaderView from './BookReaderView.vue'
import QmButton from './QmButton.vue'
import QmSegmented from './QmSegmented.vue'
import QmSelect from './QmSelect.vue'
import WorkDialog from './WorkDialog.vue'

const props = defineProps<{
  workId: number
  shelves: BookShelf[]
}>()

const emit = defineEmits<{
  back: []
  author: [id: number]
  book: [id: number]
  changed: []
}>()

const detail = useCatalogRequest(
  (signal) => getWork(props.workId, signal),
  () => props.workId,
)

const versionIndex = ref(0)
const editing = ref(false)
const deleting = ref(false)

const pagedViewportRef = ref<HTMLElement | null>(null)
const pagedFlowRef = ref<HTMLElement | null>(null)
const currentPage = ref(1)
const totalPages = ref(1)
const pageWidth = ref(0)
const isNarrow = useMediaQuery('(max-width: 767px)')
const pageGap = computed(() => (isNarrow.value ? 24 : 48))

let pageResizeObserver: ResizeObserver | null = null
let wheelCooldownUntil = 0
let touchStartX = 0
let touchStartY = 0

function recalcPagination(resetPage = false): void {
  const viewport = pagedViewportRef.value
  const flow = pagedFlowRef.value
  if (!viewport || !flow) return
  const width = viewport.clientWidth
  if (width <= 0) return
  pageWidth.value = width
  const gap = pageGap.value
  const stride = width + gap
  const pages = Math.max(1, Math.round((flow.scrollWidth + gap) / stride))
  totalPages.value = pages
  const target = resetPage ? 1 : Math.min(Math.max(1, currentPage.value), pages)
  currentPage.value = target
  viewport.scrollLeft = (target - 1) * stride
}

function goToPage(page: number, smooth = true): void {
  const viewport = pagedViewportRef.value
  if (!viewport || pageWidth.value <= 0) return
  const clamped = Math.min(Math.max(1, page), totalPages.value)
  currentPage.value = clamped
  const stride = pageWidth.value + pageGap.value
  viewport.scrollTo({
    left: (clamped - 1) * stride,
    behavior: smooth ? 'smooth' : 'auto',
  })
}

function prevPage(): void {
  if (currentPage.value > 1) goToPage(currentPage.value - 1)
}

function nextPage(): void {
  if (currentPage.value < totalPages.value) goToPage(currentPage.value + 1)
}

function handlePageWheel(event: WheelEvent): void {
  if (totalPages.value <= 1) return
  const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY
  if (Math.abs(delta) < 8) return
  event.preventDefault()
  const now = performance.now()
  if (now < wheelCooldownUntil) return
  wheelCooldownUntil = now + 260
  if (delta > 0) nextPage()
  else prevPage()
}

function handleTouchStart(event: TouchEvent): void {
  const touch = event.touches[0]
  if (!touch) return
  touchStartX = touch.clientX
  touchStartY = touch.clientY
}

function handleTouchEnd(event: TouchEvent): void {
  const touch = event.changedTouches[0]
  if (!touch) return
  const dx = touch.clientX - touchStartX
  const dy = touch.clientY - touchStartY
  if (Math.abs(dx) < 48 || Math.abs(dx) < Math.abs(dy) * 1.2) return
  if (dx < 0) nextPage()
  else prevPage()
}

function handleGlobalKeydown(event: KeyboardEvent): void {
  if (editing.value || event.metaKey || event.ctrlKey || event.altKey) return
  const target = event.target as HTMLElement | null
  if (
    target &&
    (target.tagName === 'INPUT' ||
      target.tagName === 'TEXTAREA' ||
      target.tagName === 'SELECT' ||
      target.tagName === 'BUTTON' ||
      target.isContentEditable)
  ) {
    return
  }
  if (event.key === 'PageDown' || event.key === 'ArrowRight' || (event.key === ' ' && !event.shiftKey)) {
    event.preventDefault()
    nextPage()
  } else if (event.key === 'PageUp' || event.key === 'ArrowLeft' || (event.key === ' ' && event.shiftKey)) {
    event.preventDefault()
    prevPage()
  }
}

watch(() => props.workId, () => {
  versionIndex.value = 0
  editing.value = false
  currentPage.value = 1
})

watch(() => detail.data.value?.texts.length, (len) => {
  if (len !== undefined && versionIndex.value >= len) {
    versionIndex.value = 0
  }
})

watch(pagedViewportRef, (el) => {
  pageResizeObserver?.disconnect()
  if (!el) return
  pageResizeObserver = new ResizeObserver(() => {
    recalcPagination(false)
  })
  pageResizeObserver.observe(el)
  void nextTick(() => recalcPagination(false))
})

onMounted(() => {
  document.addEventListener('keydown', handleGlobalKeydown)
})

onBeforeUnmount(() => {
  pageResizeObserver?.disconnect()
  document.removeEventListener('keydown', handleGlobalKeydown)
})

const work = computed(() => detail.data.value)
const version = computed(() => work.value?.texts[versionIndex.value] ?? null)

const versionOptions = computed(() => (work.value?.texts ?? []).map((text, idx) => ({
  value: text.id,
  label: text.label || `正文 ${idx + 1}`,
  id: `qm-work-ver-tab-${text.id}`,
  controls: 'qm-work-reader-panel',
})))

const sources = computed(() =>
  (work.value?.sources ?? []).filter((s) => s.text_id === version.value?.id),
)

watch([work, () => version.value?.id], () => {
  void nextTick(() => recalcPagination(true))
})

function selectVersion(id: number | null): void {
  if (id === null || !work.value) return
  const idx = work.value.texts.findIndex((t) => t.id === id)
  if (idx >= 0) versionIndex.value = idx
}

function handleSaved(): void {
  editing.value = false
  detail.reload()
  emit('changed')
}

async function handleDelete(): Promise<void> {
  if (!work.value || deleting.value) return
  deleting.value = true
  try {
    await batchWorks([work.value.id], 'delete')
    pushToast({ message: '已移入回收站' })
    emit('changed')
    emit('back')
  } catch (reason) {
    pushToast({ message: messageOf(reason, '删除作品失败') })
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <main class="qm-work-reader-shell">
    <header class="qm-work-reader-bar">
      <div class="qm-work-bar-left">
        <button type="button" class="qm-work-back-btn" @click="emit('back')">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6" /></svg>
          <span>作品目录</span>
        </button>
        <span v-if="work" class="qm-work-bar-sep" aria-hidden="true">/</span>
        <span v-if="work" class="qm-work-bar-title">{{ work.title }}</span>
      </div>

      <div v-if="work" class="qm-work-bar-right">
        <template v-if="work.texts.length > 1 && version">
          <QmSegmented
            v-if="work.texts.length <= 4"
            :model-value="version.id"
            :options="versionOptions"
            mode="tabs"
            label="文本版本"
            id="qm-work-reader-ver-tabs"
            density="compact"
            fit="content"
            @update:model-value="selectVersion"
          />
          <QmSelect
            v-else
            :model-value="version.id"
            :options="versionOptions"
            aria-label="文本版本"
            @update:model-value="selectVersion"
          />
          <span class="qm-head-sep" aria-hidden="true"></span>
        </template>

        <QmButton variant="secondary" size="sm" @click="editing = true">编辑</QmButton>
        <QmButton
          variant="text"
          size="sm"
          class="qm-btn-danger-ghost"
          :loading="deleting"
          @click="handleDelete"
        >删除</QmButton>
      </div>
    </header>

    <div class="qm-work-reader-canvas">
      <div v-if="detail.error.value" class="qm-work-state qm-work-error">
        <p>{{ detail.error.value }}</p>
        <QmButton size="sm" @click="detail.reload()">重试</QmButton>
      </div>
      <div v-else-if="!work" class="qm-work-state">正在加载作品…</div>

      <article v-else class="qm-sheet qm-reader-sheet is-paged qm-work-sheet">
        <div
          ref="pagedViewportRef"
          class="qm-reader-paged-viewport"
          @wheel="handlePageWheel"
          @touchstart.passive="handleTouchStart"
          @touchend.passive="handleTouchEnd"
        >
          <div
            ref="pagedFlowRef"
            class="qm-reader-paged-flow"
            :style="{
              '--page-w': pageWidth ? `${pageWidth}px` : '100%',
              '--page-gap': `${pageGap}px`,
            }"
          >
            <header class="qm-work-sheet-head">
              <div class="qm-work-title-row">
                <h1 class="qm-work-title">{{ work.title }}</h1>
                <span v-if="work.kind" class="qm-kind-pill">{{ work.kind }}</span>
              </div>

              <div class="qm-work-meta-row">
                <template v-for="(a, idx) in work.authors" :key="`${a.id}-${a.role}-${idx}`">
                  <button
                    v-if="a.id"
                    type="button"
                    class="qm-meta-link"
                    @click="emit('author', a.id)"
                  >{{ a.name }} · {{ ROLE_LABELS[a.role] }}</button>
                  <span v-else class="qm-meta-text">{{ a.name }} · {{ ROLE_LABELS[a.role] }}</span>
                </template>

                <span v-if="version?.source" class="qm-meta-text">出处：{{ version.source }}</span>

                <span v-for="tag in work.tags" :key="tag" class="qm-tag-pill"># {{ tag }}</span>

                <button
                  v-for="s in sources"
                  :key="s.chapter_id"
                  type="button"
                  class="qm-source-chip"
                  :disabled="s.deleted"
                  @click="emit('book', s.id)"
                >
                  <i aria-hidden="true" />
                  <span>{{ s.title }} · {{ s.entry }}{{ s.deleted ? '（回收站）' : '' }}</span>
                </button>
              </div>
            </header>

            <div
              v-if="version"
              id="qm-work-reader-panel"
              class="qm-work-prose"
              :role="work.texts.length > 1 && work.texts.length <= 4 ? 'tabpanel' : 'region'"
              :aria-labelledby="work.texts.length > 1 && work.texts.length <= 4 ? `qm-work-ver-tab-${version.id}` : undefined"
              :aria-label="work.texts.length === 1 || work.texts.length > 4 ? '作品正文' : undefined"
            >
              <BookReaderView :standalone="version.content" />
            </div>
            <p v-else class="qm-work-empty-prose">暂无文本内容</p>
          </div>
        </div>

        <footer class="qm-reader-paged-bar">
          <button
            type="button"
            class="qm-reader-page-btn"
            :disabled="currentPage <= 1"
            @click="prevPage"
          >
            <span>‹ 上一页</span>
          </button>

          <div class="qm-reader-page-indicator" aria-live="polite">
            <span class="qm-reader-page-cur">{{ currentPage }}</span>
            <span class="qm-reader-page-sep">/</span>
            <span class="qm-reader-page-total">{{ totalPages }} 页</span>
          </div>

          <button
            type="button"
            class="qm-reader-page-btn is-next"
            :disabled="currentPage >= totalPages"
            @click="nextPage"
          >
            <span>下一页 ›</span>
          </button>
        </footer>
      </article>
    </div>

    <WorkDialog
      :open="editing"
      :work="work ?? null"
      :shelves="shelves"
      :default-shelf-id="null"
      @close="editing = false"
      @saved="handleSaved"
      @imported="handleSaved"
      @changed="emit('changed')"
    />
  </main>
</template>

<style scoped>
.qm-work-reader-shell {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: var(--canvas-bg);
}

.qm-work-reader-bar {
  height: 50px;
  flex: 0 0 50px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 20px;
  background: var(--bar-bg);
  backdrop-filter: blur(20px) saturate(180%);
  -webkit-backdrop-filter: blur(20px) saturate(180%);
  border-bottom: 1px solid var(--line);
  z-index: 15;
}
@media (prefers-reduced-transparency: reduce) {
  .qm-work-reader-bar {
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
    background: var(--surface);
  }
}

.qm-work-bar-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.qm-work-back-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 28px;
  padding: 0 9px 0 6px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--text-2);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  flex-shrink: 0;
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease);
}
.qm-work-back-btn:hover {
  background: var(--surface-2);
  color: var(--text);
}
.qm-work-bar-sep {
  color: var(--text-3);
  font-size: 12px;
  flex-shrink: 0;
}
.qm-work-bar-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-work-bar-right {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}
.qm-head-sep {
  width: 1px;
  height: 16px;
  background: var(--line);
  margin: 0 2px;
}
.qm-btn-danger-ghost { color: var(--text-2); }
.qm-btn-danger-ghost:hover:not(:disabled) {
  background: var(--danger-soft);
  color: var(--danger);
}
:global(html[data-theme="dark"]) .qm-btn-danger-ghost:hover:not(:disabled) {
  background: rgba(255, 69, 58, 0.16);
}

.qm-work-reader-canvas {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  padding: 20px 24px 24px;
}

.qm-work-state {
  max-width: 520px;
  margin: 80px auto;
  text-align: center;
  color: var(--text-3);
  font-size: 13px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}
.qm-work-error { color: var(--danger); }

.qm-work-sheet.is-paged {
  flex: 1;
  min-height: 0;
  height: 100%;
  max-width: calc(var(--reading-size) * 36 + 84px);
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  padding: 28px 42px 18px;
}

.qm-reader-paged-viewport {
  flex: 1;
  min-height: 0;
  width: 100%;
  overflow: hidden;
  position: relative;
  touch-action: pan-y;
}

.qm-reader-paged-flow {
  height: 100%;
  width: 100%;
  column-width: var(--page-w, 100%);
  column-gap: var(--page-gap, 48px);
  column-fill: auto;
}

.qm-work-sheet-head {
  break-inside: avoid;
  break-after: avoid-column;
  padding-bottom: 18px;
  margin-bottom: 20px;
  border-bottom: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.qm-work-prose :deep(.qm-preview h2),
.qm-work-prose :deep(.qm-preview h3),
.qm-work-prose :deep(.qm-preview h4) {
  break-after: avoid;
}
.qm-work-prose :deep(.qm-preview .qm-code-card),
.qm-work-prose :deep(.qm-preview img) {
  break-inside: avoid;
}

.qm-reader-paged-bar {
  flex: none;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--line);
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  gap: 12px;
}
.qm-reader-page-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  justify-self: start;
  height: 32px;
  padding: 0 12px;
  border-radius: var(--radius);
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--text);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: background var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.qm-reader-page-btn.is-next { justify-self: end; }
.qm-reader-page-btn:hover:not(:disabled) {
  background: var(--surface-2);
  border-color: var(--line-strong);
}
.qm-reader-page-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.qm-reader-page-indicator {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--text-2);
}
.qm-reader-page-cur {
  font-weight: 600;
  color: var(--text);
}
.qm-reader-page-sep { color: var(--text-3); }
.qm-reader-page-total { color: var(--text-2); }
.qm-work-title-row {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.qm-work-title {
  margin: 0;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.3;
  color: var(--text);
}
.qm-kind-pill {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 6px;
  background: var(--surface-2);
  color: var(--text-2);
  font-size: 11.5px;
  font-weight: 550;
}

.qm-work-meta-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 12px;
}
.qm-meta-link {
  border: 0;
  background: transparent;
  padding: 2px 6px;
  margin: -2px -6px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  color: var(--accent);
  cursor: pointer;
  transition: background var(--dur) var(--ease);
}
.qm-meta-link:hover { background: var(--accent-soft); }
.qm-meta-text {
  font-size: 13px;
  color: var(--text-2);
}
.qm-tag-pill {
  display: inline-flex;
  align-items: center;
  height: 21px;
  padding: 0 8px;
  border-radius: 5px;
  background: var(--surface-2);
  color: var(--text-2);
  font-size: 11.5px;
}
.qm-source-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 22px;
  padding: 0 9px;
  border: 0;
  border-radius: var(--radius-pill);
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 550;
  cursor: pointer;
  transition: filter var(--dur) var(--ease);
}
.qm-source-chip:hover:not(:disabled) { filter: brightness(0.95); }
.qm-source-chip:disabled { opacity: 0.55; cursor: not-allowed; }
.qm-source-chip i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: currentColor;
}

/* 剥离内嵌 BookReaderView :standalone 自带的纸张外框与内边距，避免白纸套白纸 */
.qm-work-prose :deep(.qm-sheet),
.qm-work-prose :deep(.qm-reader-sheet) {
  max-width: none;
  width: 100%;
  margin: 0;
  padding: 0;
  background: transparent;
  border: 0;
  border-radius: 0;
  box-shadow: none;
}

.qm-work-empty-prose {
  margin: 24px 0;
  color: var(--text-3);
  font-size: 13.5px;
}

@media (max-width: 767px) {
  .qm-work-reader-bar { padding: 0 12px; gap: 8px; }
  .qm-work-bar-sep,
  .qm-work-bar-title { display: none; }
  .qm-work-reader-canvas { padding: 10px 8px calc(12px + env(safe-area-inset-bottom)); }
  .qm-work-sheet.is-paged { padding: 18px 16px 12px; }
  .qm-work-title { font-size: 21px; }
  .qm-work-sheet-head { padding-bottom: 14px; margin-bottom: 14px; }
  .qm-reader-page-btn { height: 36px; padding: 0 12px; }
}
</style>
