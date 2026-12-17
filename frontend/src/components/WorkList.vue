<!-- 作品目录：类型胶囊、筛选浮层、排序、列表/卡片双视图、回收站与批量操作；打开作品交由父级跳转独立阅读页。 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { fetchBooks, type BookShelf } from '../api/books'
import { roles as ROLE_LABELS } from '../api/authors'
import { getWork, type WorkDetail as WorkDetailModel, type WorkRow } from '../api/works'
import { messageOf } from '../api/client'
import { useAuthors, useCatalogRequest } from '../composables/useAuthors'
import { pushToast } from '../composables/useToast'
import { useWorks } from '../composables/useWorks'
import ContextMenu, { type ContextMenuItem } from './ContextMenu.vue'
import QmButton from './QmButton.vue'
import QmFilterPopover from './QmFilterPopover.vue'
import QmPagination from './QmPagination.vue'
import QmSegmented from './QmSegmented.vue'
import QmSelect from './QmSelect.vue'
import WorkDialog from './WorkDialog.vue'
import WorkTrashDrawer from './WorkTrashDrawer.vue'

const props = withDefaults(defineProps<{
  entry: number | null
  shelves: BookShelf[]
  shelfId: number | null
  keyword?: string
}>(), { keyword: '' })

const emit = defineEmits<{
  open: [id: number | null]
  book: [id: number]
  changed: []
  'update:keyword': [val: string]
}>()

const { filters, data, busy, error, page, pages, reload, apply, saving, selected, clear } = useWorks(props.shelfId)
const { data: people } = useAuthors()
const booksRes = useCatalogRequest((signal) => fetchBooks({ page: 1, pageSize: 50 }, signal), () => 'work-filter-books')

watch(() => props.shelfId, (next) => {
  filters.shelf_id = next
})
watch(() => props.keyword, (next) => {
  if (filters.keyword !== next) filters.keyword = next
}, { immediate: true })
watch(() => filters.keyword, (next) => {
  if (props.keyword !== next) emit('update:keyword', next)
})

const editing = ref(false)
const trashOpen = ref(false)
/** 列表页通过行尾菜单直接编辑时临时持有的作品详情，避免触发整页跳转。 */
const editingWork = ref<WorkDetailModel | null>(null)
let editAbort: AbortController | null = null
let editSeq = 0

watch(() => props.entry, () => {
  editAbort?.abort()
  editing.value = false
  editingWork.value = null
})

onBeforeUnmount(() => {
  editAbort?.abort()
})

const authorOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '全部作者' },
  ...(people.value?.items ?? []).map((p) => ({
    value: p.id as number | null,
    label: `${p.name}${p.lifespan ? ` (${p.lifespan})` : ''} #${p.id}`,
  })),
])

const bookOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '全部书籍' },
  ...(booksRes.data.value?.items ?? []).map((b) => ({
    value: b.id as number | null,
    label: `${b.title} #${b.id}`,
  })),
])

const activeFilterCount = computed(() => {
  let n = 0
  if (filters.kind.trim()) n++
  if (filters.tag.trim()) n++
  if (filters.author_id !== null) n++
  if (filters.book_id !== null) n++
  return n
})

const activeChips = computed(() => {
  const chips: { key: 'kind' | 'tag' | 'author_id' | 'book_id'; label: string }[] = []
  if (filters.kind.trim()) chips.push({ key: 'kind', label: `类型：${filters.kind.trim()}` })
  if (filters.tag.trim()) chips.push({ key: 'tag', label: `标签：${filters.tag.trim()}` })
  if (filters.author_id !== null) {
    const found = people.value?.items.find((p) => p.id === filters.author_id)
    chips.push({ key: 'author_id', label: `作者：${found ? found.name : `#${filters.author_id}`}` })
  }
  if (filters.book_id !== null) {
    const found = booksRes.data.value?.items.find((b) => b.id === filters.book_id)
    chips.push({ key: 'book_id', label: `收录于：${found ? found.title : `#${filters.book_id}`}` })
  }
  return chips
})

const sortBy = ref<'default' | 'title'>('default')
const viewMode = ref<'list' | 'grid'>('list')
const WORK_VIEW_OPTIONS = [
  { value: 'list' as const, label: '列表' },
  { value: 'grid' as const, label: '卡片' },
]

/** 从当前页提取类型胶囊；若当前筛选类型不在本页结果内仍保留激活胶囊便于取消。 */
const kindOptions = computed(() => {
  const counts = new Map<string, number>()
  for (const w of data.value?.items ?? []) {
    const k = w.kind.trim()
    if (k) counts.set(k, (counts.get(k) ?? 0) + 1)
  }
  const active = filters.kind.trim()
  if (active && !counts.has(active)) counts.set(active, 0)
  return Array.from(counts.entries()).map(([value, count]) => ({ value, count }))
})

const sortedItems = computed(() => {
  const list = data.value?.items ?? []
  if (sortBy.value === 'title') {
    return [...list].sort((a, b) => a.title.localeCompare(b.title, 'zh-CN'))
  }
  return list
})

function toggleKindChip(kind: string) {
  filters.kind = filters.kind.trim() === kind ? '' : kind
}

function resetAllFilters() {
  clear()
  emit('update:keyword', '')
}

const allCurrentChecked = computed(() => {
  const list = sortedItems.value
  return list.length > 0 && list.every((w) => selected.value.includes(w.id))
})

const rowMenu = ref<{ open: boolean; x: number; y: number; work: WorkRow | null }>({
  open: false,
  x: 0,
  y: 0,
  work: null,
})

const rowMenuItems = computed<ContextMenuItem[]>(() => {
  if (!rowMenu.value.work) return []
  return [
    { key: 'open', label: '查看详情' },
    { key: 'edit', label: '编辑作品…' },
    { separator: true },
    { key: 'delete', label: '移入回收站', danger: true },
  ]
})

function changed() {
  emit('changed')
}

function refresh() {
  editAbort?.abort()
  editing.value = false
  editingWork.value = null
  reload()
  changed()
}

/** 批量导入部分成功后先刷新列表与图集，弹窗保留失败原文供修正。 */
function reloadAfterImport() {
  reload()
  changed()
}

function toggle(id: number) {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((k) => k !== id)
    : [...selected.value, id]
}

function toggleAll() {
  const list = data.value?.items ?? []
  if (!list.length) return
  if (allCurrentChecked.value) {
    const ids = new Set(list.map((w) => w.id))
    selected.value = selected.value.filter((id) => !ids.has(id))
  } else {
    const merged = new Set([...selected.value, ...list.map((w) => w.id)])
    selected.value = [...merged]
  }
}

function clearChip(key: 'kind' | 'tag' | 'author_id' | 'book_id') {
  if (key === 'kind' || key === 'tag') filters[key] = ''
  else filters[key] = null
}

function openRowMenu(event: MouseEvent, work: WorkRow) {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  rowMenu.value = { open: true, x: rect.right, y: rect.bottom + 4, work }
}

async function openEditRow(id: number) {
  editAbort?.abort()
  const ac = new AbortController()
  editAbort = ac
  const seq = ++editSeq
  try {
    const work = await getWork(id, ac.signal)
    if (ac.signal.aborted || seq !== editSeq) return
    editingWork.value = work
    editing.value = true
  } catch (reason) {
    if (!ac.signal.aborted) {
      pushToast({ message: messageOf(reason, '加载作品失败') })
    }
  }
}

function onCardKey(event: KeyboardEvent, run: () => void) {
  if (event.target !== event.currentTarget) return
  if (event.key !== 'Enter' && event.key !== ' ') return
  event.preventDefault()
  run()
}

function onRowMenuSelect(key: string) {
  const w = rowMenu.value.work
  rowMenu.value.open = false
  if (!w) return
  if (key === 'open') {
    emit('open', w.id)
  } else if (key === 'edit') {
    void openEditRow(w.id)
  } else if (key === 'delete') {
    void apply(key, changed, [w.id])
  }
}

function openCreate() {
  editingWork.value = null
  editing.value = true
}

function openTrash() {
  trashOpen.value = true
}

defineExpose({ openCreate, openTrash })
</script>

<template>
  <div class="qm-books-scroll">
    <div class="qm-works-container">
      <div class="qm-filter-bar">
        <div class="qm-chip-group">
          <button
            type="button"
            class="qm-filter-chip"
            :class="{ 'is-active': !filters.kind.trim() }"
            @click="filters.kind = ''"
          >
            <span>全部</span>
            <span v-if="!filters.kind.trim() && data" class="qm-chip-cnt">{{ data.total }}</span>
          </button>
          <button
            v-for="opt in kindOptions"
            :key="opt.value"
            type="button"
            class="qm-filter-chip"
            :class="{ 'is-active': filters.kind.trim() === opt.value }"
            @click="toggleKindChip(opt.value)"
          >
            <span>{{ opt.value }}</span>
            <span v-if="opt.count > 0" class="qm-chip-cnt">{{ opt.count }}</span>
          </button>

          <QmFilterPopover label="筛选" :active-count="activeFilterCount">
            <div class="qm-work-pop">
              <div class="qm-work-pop-field">
                <label for="qm-work-filter-kind">类型</label>
                <input id="qm-work-filter-kind" v-model="filters.kind" class="qm-input" placeholder="如：五言绝句、散文、论文" />
              </div>
              <div class="qm-work-pop-field">
                <label for="qm-work-filter-tag">标签</label>
                <input id="qm-work-filter-tag" v-model="filters.tag" class="qm-input" placeholder="如：唐代、校注" />
              </div>
              <div class="qm-work-pop-field">
                <label>作者</label>
                <QmSelect
                  v-model="filters.author_id"
                  :options="authorOptions"
                  searchable
                  aria-label="按作者筛选"
                />
              </div>
              <div class="qm-work-pop-field">
                <label>收录书籍</label>
                <QmSelect
                  v-model="filters.book_id"
                  :options="bookOptions"
                  searchable
                  aria-label="按收录书籍筛选"
                />
              </div>
              <div class="qm-work-pop-foot">
                <QmButton variant="text" size="sm" @click="resetAllFilters">清空筛选</QmButton>
              </div>
            </div>
          </QmFilterPopover>
        </div>

        <div class="qm-filter-right">
          <span class="qm-books-count">共 {{ data?.total ?? 0 }} 篇</span>
          <button
            type="button"
            class="qm-sort-btn"
            aria-label="切换排序方式"
            @click="sortBy = sortBy === 'default' ? 'title' : 'default'"
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 16 4 4 4-4" /><path d="M7 20V4" /><path d="m21 8-4-4-4 4" /><path d="M17 4v16" /></svg>
            <span>{{ sortBy === 'default' ? '默认顺序' : '按篇名' }}</span>
          </button>
          <QmSegmented
            v-model="viewMode"
            :options="WORK_VIEW_OPTIONS"
            mode="tabs"
            label="视图模式"
            id="qm-works-view-tabs"
            density="compact"
            fit="content"
          />
        </div>
      </div>

      <div v-if="activeChips.length" class="qm-work-chips">
        <span v-for="chip in activeChips" :key="chip.key" class="qm-chip-pill">
          {{ chip.label }}
          <button type="button" aria-label="移除筛选" @click="clearChip(chip.key)">×</button>
        </span>
        <QmButton variant="text" size="sm" @click="resetAllFilters">清空</QmButton>
      </div>

      <div v-if="selected.length" class="qm-batch-bar">
        <span>已选中 <strong>{{ selected.length }}</strong> 篇</span>
        <div class="qm-batch-ops">
          <QmButton variant="text" size="sm" class="qm-batch-danger" :loading="saving" @click="apply('delete', changed)">
            移入回收站
          </QmButton>
          <QmButton variant="secondary" size="sm" @click="selected = []">取消</QmButton>
        </div>
      </div>

      <div v-if="busy && !data" class="qm-stage-empty">正在加载作品…</div>
      <div v-else-if="error" class="qm-stage-empty qm-stage-error">
        {{ error }}
        <QmButton size="sm" @click="reload()">重试</QmButton>
      </div>
      <div v-else-if="!data?.total" class="qm-stage-empty qm-empty">
        <p class="qm-empty-title">{{ activeFilterCount || filters.keyword ? '当前条件下暂无作品' : '暂无独立作品' }}</p>
        <p class="qm-empty-hint">{{ activeFilterCount || filters.keyword ? '调整筛选条件，或清空后重新浏览。' : '作品可独立保存正文与多版本，也可被多本书籍收录。' }}</p>
        <QmButton v-if="activeFilterCount || filters.keyword" variant="secondary" size="sm" @click="resetAllFilters">清空筛选</QmButton>
        <QmButton v-else variant="primary" size="sm" @click="openCreate">＋ 新建作品</QmButton>
      </div>

      <template v-else>
        <div v-if="viewMode === 'list'" class="qm-works-card">
          <table class="qm-books-table qm-works-table">
            <thead>
              <tr>
                <th class="qm-col-check">
                  <button
                    type="button"
                    class="qm-chk"
                    :class="{ checked: allCurrentChecked }"
                    :aria-pressed="allCurrentChecked"
                    aria-label="全选本页"
                    @click="toggleAll"
                  >{{ allCurrentChecked ? '✓' : '' }}</button>
                </th>
                <th>篇名 / 署名</th>
                <th class="qm-col-kind">类型</th>
                <th class="qm-col-tags">标签</th>
                <th class="qm-col-sources">收录书籍</th>
                <th class="qm-col-act"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="w in sortedItems" :key="w.id" :class="{ selected: selected.includes(w.id) }">
                <td class="qm-col-check">
                  <button
                    type="button"
                    class="qm-chk"
                    :class="{ checked: selected.includes(w.id) }"
                    :aria-pressed="selected.includes(w.id)"
                    :aria-label="`选择 ${w.title}`"
                    @click="toggle(w.id)"
                  >{{ selected.includes(w.id) ? '✓' : '' }}</button>
                </td>
                <td class="qm-col-title">
                  <span class="qm-work-doc-icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                      <polyline points="14 2 14 8 20 8" />
                      <line x1="8" y1="13" x2="16" y2="13" />
                      <line x1="8" y1="17" x2="13" y2="17" />
                    </svg>
                  </span>
                  <div class="qm-work-title-meta">
                    <button type="button" class="qm-table-title-btn" @click="emit('open', w.id)">
                      {{ w.title }}
                    </button>
                    <div class="qm-table-sub">
                      {{ w.authors.map((a) => `${a.name}[${ROLE_LABELS[a.role]}]`).join('、') || '未署作者' }}
                    </div>
                  </div>
                </td>
                <td class="qm-col-kind">
                  <span v-if="w.kind" class="qm-kind-pill">{{ w.kind }}</span>
                  <span v-else class="qm-muted-3">—</span>
                </td>
                <td class="qm-col-tags">
                  <div v-if="w.tags.length" class="qm-table-tags">
                    <span v-for="t in w.tags.slice(0, 3)" :key="t" class="qm-badge"># {{ t }}</span>
                    <span v-if="w.tags.length > 3" class="qm-muted-3">+{{ w.tags.length - 3 }}</span>
                  </div>
                  <span v-else class="qm-empty-tag">无标签</span>
                </td>
                <td class="qm-col-sources">
                  <div v-if="w.sources?.length" class="qm-table-sources">
                    <button
                      v-for="s in w.sources.slice(0, 2)"
                      :key="s.id"
                      type="button"
                      class="qm-source-pill is-linked"
                      @click="emit('book', s.id)"
                    ><i aria-hidden="true" /><span>{{ s.title }}</span></button>
                    <span v-if="w.sources.length > 2" class="qm-muted-3">+{{ w.sources.length - 2 }}</span>
                  </div>
                  <span v-else class="qm-source-pill is-unfiled"><i aria-hidden="true" /><span>独立未收录</span></span>
                </td>
                <td class="qm-col-act">
                  <button
                    type="button"
                    class="qm-row-read"
                    @click="emit('open', w.id)"
                  >阅读</button>
                  <button
                    type="button"
                    class="qm-row-more"
                    aria-label="更多操作"
                    @click.stop="openRowMenu($event, w)"
                  >⋯</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-else class="qm-works-grid">
          <article
            v-for="w in sortedItems"
            :key="w.id"
            class="qm-work-card"
            role="button"
            tabindex="0"
            :class="{ selected: selected.includes(w.id) }"
            @click="emit('open', w.id)"
            @keydown="onCardKey($event, () => emit('open', w.id))"
          >
            <div class="qm-work-card-head">
              <div class="qm-col-title">
                <span class="qm-work-doc-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                    <polyline points="14 2 14 8 20 8" />
                    <line x1="8" y1="13" x2="16" y2="13" />
                    <line x1="8" y1="17" x2="13" y2="17" />
                  </svg>
                </span>
                <div class="qm-work-title-meta">
                  <span class="qm-work-card-title">{{ w.title }}</span>
                  <span class="qm-table-sub">
                    {{ w.authors.map((a) => `${a.name}[${ROLE_LABELS[a.role]}]`).join('、') || '未署作者' }}
                  </span>
                </div>
              </div>
              <button
                type="button"
                class="qm-chk"
                :class="{ checked: selected.includes(w.id) }"
                :aria-pressed="selected.includes(w.id)"
                :aria-label="`选择 ${w.title}`"
                @click.stop="toggle(w.id)"
              >{{ selected.includes(w.id) ? '✓' : '' }}</button>
            </div>

            <div class="qm-work-card-pills">
              <span v-if="w.kind" class="qm-kind-pill">{{ w.kind }}</span>
              <span v-for="t in w.tags.slice(0, 3)" :key="t" class="qm-badge"># {{ t }}</span>
              <span v-if="w.tags.length > 3" class="qm-muted-3">+{{ w.tags.length - 3 }}</span>
            </div>

            <div class="qm-work-card-foot">
              <div v-if="w.sources?.length" class="qm-table-sources">
                <button
                  v-for="s in w.sources.slice(0, 1)"
                  :key="s.id"
                  type="button"
                  class="qm-source-pill is-linked"
                  @click.stop="emit('book', s.id)"
                ><i aria-hidden="true" /><span>{{ s.title }}</span></button>
                <span v-if="w.sources.length > 1" class="qm-muted-3">+{{ w.sources.length - 1 }}</span>
              </div>
              <span v-else class="qm-source-pill is-unfiled"><i aria-hidden="true" /><span>独立未收录</span></span>

              <div class="qm-work-card-ops">
                <button
                  type="button"
                  class="qm-row-more"
                  aria-label="更多操作"
                  @click.stop="openRowMenu($event, w)"
                >⋯</button>
              </div>
            </div>
          </article>
        </div>

        <footer v-if="pages > 1" class="qm-list-footer">
          <QmPagination v-model:page="page" :total="pages" />
        </footer>
      </template>
    </div>
  </div>

  <ContextMenu
    :open="rowMenu.open"
    :x="rowMenu.x"
    :y="rowMenu.y"
    :items="rowMenuItems"
    @select="onRowMenuSelect"
    @close="rowMenu.open = false"
  />

  <!-- 新建 / 编辑 / JSON 导入弹窗：统一居中弹窗，新建时在表单录入与 JSON 导入间切换 -->
  <WorkDialog
    :open="editing"
    :work="editingWork"
    :shelves="shelves"
    :default-shelf-id="filters.shelf_id"
    @close="editing = false; editingWork = null"
    @saved="refresh"
    @imported="refresh()"
    @changed="reloadAfterImport"
  />

  <!-- 作品回收站抽屉 -->
  <WorkTrashDrawer :open="trashOpen" @close="trashOpen = false" @changed="refresh()" />
</template>

<style scoped>
.qm-books-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
}

.qm-works-container {
  max-width: 1080px;
  width: 100%;
  margin: 0 auto;
  padding: 22px 28px 56px;
}

.qm-filter-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 0 14px;
  flex-wrap: wrap;
}
.qm-chip-group {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.qm-filter-chip {
  height: 28px;
  padding: 0 11px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--text-2);
  font-size: 12px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.qm-filter-chip:hover { color: var(--text); border-color: var(--line-strong); }
.qm-filter-chip.is-active {
  background: var(--accent-soft);
  border-color: transparent;
  color: var(--accent);
  font-weight: 600;
}
.qm-chip-cnt {
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  opacity: 0.72;
}
.qm-filter-right {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}
.qm-books-count {
  color: var(--text-3);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.qm-sort-btn {
  height: 28px;
  padding: 0 10px;
  border-radius: 7px;
  background: var(--surface);
  border: 1px solid var(--line);
  font-size: 12px;
  font-weight: 500;
  color: var(--text-2);
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  transition: color var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.qm-sort-btn:hover { color: var(--text); border-color: var(--line-strong); }

.qm-work-chips {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding: 0 0 12px;
}
.qm-chip-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 11px;
  border-radius: var(--radius-pill);
  border: 1px solid transparent;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 600;
}
.qm-chip-pill button {
  border: 0;
  background: transparent;
  color: currentColor;
  opacity: 0.75;
  cursor: pointer;
  padding: 0 1px;
  font-size: 13px;
  line-height: 1;
}
.qm-chip-pill button:hover { opacity: 1; }

.qm-work-pop {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.qm-work-pop-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.qm-work-pop-field label {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-3);
}
.qm-work-pop-foot {
  display: flex;
  justify-content: flex-end;
  padding-top: 6px;
  border-top: 1px solid var(--line);
}

.qm-batch-bar {
  margin-bottom: 12px;
  padding: 8px 14px;
  background: var(--accent-soft);
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
}
.qm-batch-ops { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.qm-batch-danger { color: var(--danger); }
.qm-batch-danger:hover:not(:disabled) {
  background: var(--danger-soft);
  color: var(--danger);
}
:global(html[data-theme="dark"]) .qm-batch-danger:hover:not(:disabled) {
  background: rgba(255, 69, 58, 0.14);
}

.qm-works-card {
  background: var(--surface);
  border-radius: 14px;
  overflow: hidden;
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.05), 0 1px 3px rgba(0, 0, 0, 0.025), 0 6px 18px rgba(0, 0, 0, 0.025);
}
:global(html[data-theme="dark"]) .qm-works-card {
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.07), 0 4px 16px rgba(0, 0, 0, 0.28);
}

.qm-books-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
  display: block;
}
.qm-books-table thead,
.qm-books-table tbody {
  display: block;
}
.qm-books-table thead tr,
.qm-books-table tbody tr {
  display: grid;
  grid-template-columns: 36px minmax(240px, 1.8fr) 96px minmax(110px, 0.9fr) 150px 88px;
  align-items: center;
  gap: 12px;
  padding: 0 16px;
}
.qm-books-table thead tr {
  height: 38px;
  background: var(--surface-2);
  border-bottom: 1px solid var(--line);
}
.qm-books-table tbody tr {
  min-height: 60px;
  padding-top: 10px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
  transition: background var(--dur) var(--ease);
}
.qm-books-table tbody tr:last-child { border-bottom: 0; }
.qm-books-table tbody tr:hover { background: var(--surface-2); }
.qm-books-table tbody tr.selected { background: var(--accent-soft); }

.qm-books-table th,
.qm-books-table td {
  padding: 0;
  border-bottom: 0;
  background: transparent;
  min-width: 0;
}
.qm-books-table th {
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--text-3);
  white-space: nowrap;
}
.qm-books-table td { font-size: 13px; }

.qm-col-check { display: flex; justify-content: center; }
.qm-col-title {
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}
.qm-work-doc-icon {
  width: 32px;
  height: 32px;
  flex: none;
  border-radius: 8px;
  background: var(--surface-2);
  color: var(--text-3);
  display: grid;
  place-items: center;
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease);
}
.qm-books-table tbody tr:hover .qm-work-doc-icon {
  background: var(--accent-soft);
  color: var(--accent);
}
.qm-work-title-meta {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.qm-col-act {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
}

.qm-chk {
  display: inline-grid;
  place-items: center;
  width: 15px;
  height: 15px;
  padding: 0;
  border-radius: 4px;
  border: 1.5px solid var(--line-strong);
  background: var(--surface);
  color: var(--on-accent);
  font-size: 10px;
  line-height: 1;
  cursor: pointer;
  transition: background var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.qm-chk:hover { border-color: var(--accent); }
.qm-chk.checked { background: var(--accent); border-color: var(--accent); }

.qm-table-title-btn {
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
  text-align: left;
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}
.qm-table-title-btn:hover { color: var(--accent); text-decoration: underline; text-underline-offset: 2px; }
.qm-table-sub {
  font-size: 12px;
  color: var(--text-2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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
  white-space: nowrap;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}

.qm-books-table tbody tr:hover .qm-kind-pill {
  background: var(--surface);
}

.qm-table-tags,
.qm-table-sources {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}
.qm-badge {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 7px;
  border-radius: 5px;
  background: var(--surface-2);
  color: var(--text-2);
  font-size: 11px;
  white-space: nowrap;
}
.qm-empty-tag {
  font-size: 11.5px;
  color: var(--text-3);
  opacity: 0.65;
}

.qm-source-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  height: 22px;
  padding: 0 9px;
  border: 0;
  border-radius: var(--radius-pill);
  font-size: 11.5px;
  white-space: nowrap;
}
.qm-source-pill i {
  width: 5px;
  height: 5px;
  flex: none;
  border-radius: 50%;
  background: currentColor;
}
.qm-source-pill span {
  overflow: hidden;
  text-overflow: ellipsis;
}
.qm-source-pill.is-unfiled {
  background: var(--surface-2);
  color: var(--text-3);
}
.qm-source-pill.is-linked {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 550;
  cursor: pointer;
  transition: filter var(--dur) var(--ease);
}
.qm-source-pill.is-linked:hover { filter: brightness(0.95); }

.qm-row-read {
  height: 25px;
  padding: 0 9px;
  border: 0;
  border-radius: 6px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 550;
  cursor: pointer;
  opacity: 0;
  pointer-events: none;
  transition: opacity var(--dur) var(--ease), filter var(--dur) var(--ease);
}
.qm-books-table tbody tr:hover .qm-row-read,
.qm-books-table tbody tr:focus-within .qm-row-read {
  opacity: 1;
  pointer-events: auto;
}
.qm-row-read:hover {
  background: var(--accent);
  color: var(--on-accent);
}

.qm-works-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 14px;
}
.qm-work-card {
  background: var(--surface);
  border-radius: 10px;
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.05), 0 1px 3px rgba(0, 0, 0, 0.025), 0 6px 18px rgba(0, 0, 0, 0.025);
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  cursor: pointer;
  transition: box-shadow 180ms var(--ease), transform 180ms var(--ease), background var(--dur) var(--ease);
}
.qm-work-card:hover {
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.1), 0 4px 12px rgba(0, 0, 0, 0.05), 0 12px 26px rgba(0, 0, 0, 0.04);
  transform: translateY(-1px);
}
.qm-work-card.selected { background: var(--accent-soft); }
:global(html[data-theme="dark"]) .qm-work-card {
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.07), 0 4px 16px rgba(0, 0, 0, 0.28);
}
:global(html[data-theme="dark"]) .qm-work-card:hover {
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.14), 0 10px 26px rgba(0, 0, 0, 0.42);
}
.qm-work-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}
.qm-work-card-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.qm-work-card-pills {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  min-height: 22px;
}
.qm-work-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--line);
}
.qm-work-card-ops { display: flex; align-items: center; gap: 4px; }

.qm-row-more {
  width: 26px;
  height: 26px;
  flex: none;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  display: inline-grid;
  place-items: center;
  color: var(--text-3);
  cursor: pointer;
  opacity: 0.72;
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease), opacity var(--dur) var(--ease);
}
.qm-books-table tbody tr:hover .qm-row-more { opacity: 1; }
.qm-row-more:hover { background: var(--chip); color: var(--text); }

.qm-muted { color: var(--text-2); font-size: 12.5px; }
.qm-muted-3 { color: var(--text-3); font-size: 11.5px; }

.qm-list-footer {
  margin-top: 14px;
  display: flex;
  align-items: center;
  justify-content: flex-end;
}

.qm-stage-empty {
  padding: 64px 20px;
  text-align: center;
  color: var(--text-3);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.qm-stage-error { color: var(--danger); }
.qm-empty-title { margin: 0; font-size: 14px; font-weight: 600; color: var(--text); }
.qm-empty-hint { margin: 0 0 6px; max-width: 360px; font-size: 12px; line-height: 1.6; color: var(--text-3); }

@media (max-width: 900px) {
  .qm-col-tags { display: none; }
  .qm-books-table thead tr,
  .qm-books-table tbody tr {
    grid-template-columns: 32px minmax(180px, 1.8fr) 84px 136px 82px;
    gap: 10px;
    padding: 0 14px;
  }
}

@media (max-width: 767px) {
  .qm-works-container { padding: 16px 14px calc(44px + env(safe-area-inset-bottom)); }
  .qm-filter-bar { padding: 0 0 10px; gap: 8px; }
  .qm-filter-right { width: 100%; justify-content: space-between; }
  .qm-work-chips { padding: 0 0 8px; }
  .qm-batch-bar { padding: 8px 12px; gap: 8px; }
  .qm-works-grid { grid-template-columns: minmax(0, 1fr); }

  .qm-col-sources { display: none; }
  .qm-books-table thead tr,
  .qm-books-table tbody tr {
    grid-template-columns: 30px minmax(0, 1fr) 74px 40px;
    gap: 8px;
    padding: 0 12px;
  }

  /* 窄屏行内操作抬到触控档 */
  .qm-chk { width: 22px; height: 22px; }
  .qm-row-read { display: none; }
  .qm-row-more { width: 36px; height: 36px; opacity: 1; }
}
</style>
