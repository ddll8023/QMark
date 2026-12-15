<!-- 链接作品弹窗：在章节或章内小节处单向链接已有作品；沿用 tokens 的 qm-scrim + qm-picker 居中面板。 -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import QmButton from './QmButton.vue'
import QmPagination from './QmPagination.vue'
import { useWorks } from '../composables/useWorks'
import { createChapterLink } from '../api/books'
import { messageOf } from '../api/client'

const props = withDefaults(
  defineProps<{
    chapterId: number
    chapterTitle: string
    headings?: { anchor: string; title: string; level: number }[]
    /** 由章节目录或页内大纲右键带入的挂接位置；空串为章级。 */
    initialAnchor?: string
  }>(),
  { headings: () => [], initialAnchor: '' },
)
const emit = defineEmits<{ close: []; added: [] }>()
const { filters, data, busy, error, reload, page, pages } = useWorks()
/** 挂接位置由右键入口固定带入（空串为章级，非空为小节锚点），弹窗内不再二次选择；带入值已失效时退回章级。 */
const anchor =
  props.initialAnchor && props.headings.some((h) => h.anchor === props.initialAnchor)
    ? props.initialAnchor
    : ''
const linking = ref(0)
const failure = ref('')
const searchRef = ref<HTMLInputElement | null>(null)
/** 只在标题栏标记挂接位置，供确认链接将落在何处。 */
const anchorLabel = computed(() => {
  const selected = anchor ? props.headings.find((h) => h.anchor === anchor) : null
  return selected ? selected.title : `章级：${props.chapterTitle}`
})
const countLabel = computed(() => `共 ${data.value?.total ?? 0} 篇`)

function authorText(authors: { name: string }[]): string {
  return authors.map((a) => a.name).join('、') || '未署作者'
}

async function link(workId: number): Promise<void> {
  if (linking.value) return
  linking.value = workId
  failure.value = ''
  try {
    await createChapterLink({
      chapter_id: props.chapterId,
      work_id: workId,
      anchor: anchor || null,
    })
    emit('added')
  } catch (reason) {
    failure.value = messageOf(reason, '链接作品失败')
  } finally {
    linking.value = 0
  }
}

onMounted(() => searchRef.value?.focus())
</script>

<template>
  <Teleport to="body">
    <div class="qm-scrim work-link-scrim" @pointerdown.self="!linking && emit('close')">
      <section
        class="qm-picker work-link-picker"
        role="dialog"
        aria-modal="true"
        aria-label="链接作品"
        @keydown.esc="!linking && emit('close')"
      >
        <header class="qm-picker-head">
          <h3>链接作品</h3>
          <span class="work-link-target">{{ anchorLabel }}</span>
          <QmButton icon-only aria-label="关闭" :disabled="Boolean(linking)" @click="emit('close')">
            <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8" />
            </svg>
          </QmButton>
        </header>

        <div class="qm-picker-search">
          <input
            ref="searchRef"
            v-model="filters.keyword"
            class="qm-input"
            type="search"
            aria-label="搜索篇名"
            placeholder="搜索篇名"
          />
          <span class="qm-picker-count">{{ countLabel }}</span>
        </div>

        <p v-if="failure" class="work-link-error" role="alert">{{ failure }}</p>

        <div class="qm-picker-body">
          <p v-if="error" class="qm-picker-empty" role="alert">
            {{ error }}
            <QmButton variant="text" size="sm" @click="reload()">重试</QmButton>
          </p>
          <p v-else-if="busy" class="qm-picker-empty" role="status">正在加载…</p>
          <p v-else-if="!data?.total" class="qm-picker-empty">未找到匹配作品</p>
          <ul v-else class="work-link-list">
            <li v-for="w in data?.items ?? []" :key="w.id">
              <button
                type="button"
                class="work-link-row"
                :disabled="Boolean(linking)"
                @click="link(w.id)"
              >
                <span class="work-link-row-main">
                  <span class="work-link-row-title">{{ w.title }}</span>
                  <span class="work-link-row-meta">
                    {{ authorText(w.authors) }}<template v-if="w.kind"> · {{ w.kind }}</template>
                  </span>
                </span>
                <span class="work-link-row-go">{{ linking === w.id ? '链接中…' : '链接' }}</span>
              </button>
            </li>
          </ul>
        </div>

        <footer class="qm-picker-foot">
          <span class="qm-picker-path">单向跳转链接，不改变章节正文，也不影响作品删除。</span>
          <QmPagination v-if="pages > 1" v-model:page="page" :total="pages" />
          <span v-else class="qm-picker-tip">点任意行即链接</span>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
/* 标题栏右侧的挂接位置：用正文色与半粗字重，避免沿用弱化的副标题灰字 */
.work-link-target {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text);
}

.work-link-error {
  flex: none;
  margin: 6px var(--space-5) 0;
  font-size: 11.5px;
  line-height: 1.45;
  color: var(--danger);
}

/* 结果行：沿用 qm-rp-row 的行高、圆角与 chip 悬停，标题用 qm-tree-label 字号字重 */
.work-link-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.work-link-row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 40px;
  padding: 6px 8px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background var(--dur) var(--ease);
}
.work-link-row:hover:not(:disabled) { background: var(--chip); }
.work-link-row:disabled { opacity: 0.55; cursor: default; }
.work-link-row-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.work-link-row-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.work-link-row:hover:not(:disabled) .work-link-row-title { color: var(--accent); }
.work-link-row-meta {
  font-size: 11px;
  color: var(--text-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.work-link-row-go { flex: none; font-size: 11.5px; color: var(--text-3); }
.work-link-row:hover:not(:disabled) .work-link-row-go { color: var(--accent); }

@media (max-width: 767px) {
  .work-link-row { min-height: 44px; }
}
</style>
