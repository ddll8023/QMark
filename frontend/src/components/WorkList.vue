<!-- 作品列表、筛选浮层、回收站、批量操作与右侧详情抽屉；切换详情保留当前筛选。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { fetchBooks, type BookShelf } from '../api/books'
import { roles as ROLE_LABELS } from '../api/authors'
import { getWork, type WorkRow } from '../api/works'
import { useAuthors, useCatalogRequest } from '../composables/useAuthors'
import { useWorks } from '../composables/useWorks'
import ContextMenu, { type ContextMenuItem } from './ContextMenu.vue'
import QmButton from './QmButton.vue'
import QmFilterPopover from './QmFilterPopover.vue'
import QmPagination from './QmPagination.vue'
import QmSelect from './QmSelect.vue'
import WorkDetail from './WorkDetail.vue'
import WorkDialog from './WorkDialog.vue'
import WorkImportDialog from './WorkImportDialog.vue'
import WorkTrashDrawer from './WorkTrashDrawer.vue'

const props = defineProps<{
  entry: number | null
  shelves: BookShelf[]
  shelfId: number | null
}>()

const emit = defineEmits<{
  open: [id: number | null]
  author: [id: number]
  book: [id: number]
  changed: []
}>()

const { filters, data, busy, error, page, pages, reload, apply, saving, selected, clear } = useWorks(props.shelfId)
const { data: people } = useAuthors()
const booksRes = useCatalogRequest((signal) => fetchBooks({ page: 1, pageSize: 50 }, signal), () => 'work-filter-books')

watch(() => props.shelfId, (next) => {
  filters.shelf_id = next
})

const editing = ref(false)
const importing = ref(false)
const trashOpen = ref(false)
/** 等待详情请求就绪后再打开编辑弹窗，避免 160ms 防抖期间传入空数据。 */
const pendingEditId = ref<number | null>(null)
const workImportRef = ref<{ busy: boolean } | null>(null)
const workDialogRef = ref<{ saving: boolean } | null>(null)

const detail = useCatalogRequest(
  (signal) => (props.entry ? getWork(props.entry, signal) : Promise.resolve(null)),
  () => props.entry,
)

watch(() => props.entry, (next) => {
  if (pendingEditId.value === null || next === null) {
    editing.value = false
  }
  if (next === null) pendingEditId.value = null
  importing.value = false
})

watch(() => detail.data.value, (val) => {
  if (val && pendingEditId.value === val.id) {
    pendingEditId.value = null
    editing.value = true
  }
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

const allCurrentChecked = computed(() => {
  const list = data.value?.items ?? []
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

function refresh(id?: number) {
  editing.value = false
  importing.value = false
  reload()
  changed()
  if (id === props.entry) detail.reload()
  else if (id) emit('open', id)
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

function onRowMenuSelect(key: string) {
  const w = rowMenu.value.work
  rowMenu.value.open = false
  if (!w) return
  if (key === 'open') {
    emit('open', w.id)
  } else if (key === 'edit') {
    if (detail.data.value?.id === w.id) {
      editing.value = true
    } else {
      pendingEditId.value = w.id
      emit('open', w.id)
    }
  } else if (key === 'delete' || key === 'restore' || key === 'purge') {
    void apply(key, changed, [w.id])
  }
}

/** 提交保存或导入期间阻止点击遮罩误关弹窗。 */
function closeModals() {
  if (workImportRef.value?.busy || workDialogRef.value?.saving) return
  importing.value = false
  editing.value = false
}

function openCreate() {
  emit('open', null)
  editing.value = true
}

function openImport() {
  importing.value = true
}

function openTrash() {
  trashOpen.value = true
}

defineExpose({ openCreate, openImport, openTrash })
</script>

<template>
  <div class="qm-books-filterbar">
    <input
      v-model="filters.keyword"
      type="search"
      class="qm-input qm-books-search"
      placeholder="搜索篇名…"
      aria-label="搜索篇名"
    />

    <QmFilterPopover label="筛选" :active-count="activeFilterCount">
      <div class="qm-work-pop">
        <div class="qm-work-pop-field">
          <label>类型</label>
          <input v-model="filters.kind" class="qm-input" placeholder="如：五言绝句、散文、论文" />
        </div>
        <div class="qm-work-pop-field">
          <label>标签</label>
          <input v-model="filters.tag" class="qm-input" placeholder="如：唐代、校注" />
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
          <QmButton variant="text" size="sm" @click="clear()">清空筛选</QmButton>
        </div>
      </div>
    </QmFilterPopover>

    <span class="qm-books-count">{{ data?.total ?? 0 }} 篇</span>
  </div>

  <div v-if="activeChips.length" class="qm-work-chips">
    <span v-for="chip in activeChips" :key="chip.key" class="qm-chip-pill">
      {{ chip.label }}
      <button type="button" aria-label="移除筛选" @click="clearChip(chip.key)">×</button>
    </span>
    <QmButton variant="text" size="sm" @click="clear()">清空</QmButton>
  </div>

  <div v-if="selected.length" class="qm-batch-bar">
    <span>已选中 <strong>{{ selected.length }}</strong> 篇</span>
    <div class="qm-batch-ops">
      <QmButton variant="danger" size="sm" :loading="saving" @click="apply('delete', changed)">
        移入回收站
      </QmButton>
      <QmButton variant="secondary" size="sm" @click="selected = []">取消</QmButton>
    </div>
  </div>

  <div class="qm-books-scroll">
    <div v-if="busy && !data" class="qm-stage-empty">正在加载作品…</div>
    <div v-else-if="error" class="qm-stage-empty qm-stage-error">
      {{ error }}
      <QmButton size="sm" @click="reload()">重试</QmButton>
    </div>
    <div v-else-if="!data?.total" class="qm-stage-empty qm-empty">
      <p class="qm-empty-title">{{ activeFilterCount || filters.keyword ? '当前条件下暂无作品' : '暂无独立作品' }}</p>
      <p class="qm-empty-hint">{{ activeFilterCount || filters.keyword ? '调整筛选条件，或清空后重新浏览。' : '作品可独立保存正文与多版本，也可被多本书籍收录。' }}</p>
      <QmButton v-if="activeFilterCount || filters.keyword" variant="secondary" size="sm" @click="clear()">清空筛选</QmButton>
      <QmButton v-else variant="primary" size="sm" @click="openCreate">＋ 新建作品</QmButton>
    </div>

    <template v-else>
      <div class="qm-table-wrap">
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
            <tr v-for="w in data.items" :key="w.id" :class="{ selected: selected.includes(w.id) }">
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
              <td>
                <button type="button" class="qm-table-title-btn" @click="emit('open', w.id)">
                  {{ w.title }}
                </button>
                <div class="qm-table-sub">
                  {{ w.authors.map((a) => `${a.name}[${ROLE_LABELS[a.role]}]`).join('、') || '未署作者' }}
                </div>
              </td>
              <td><span class="qm-muted">{{ w.kind || '—' }}</span></td>
              <td>
                <div v-if="w.tags.length" class="qm-table-tags">
                  <span v-for="t in w.tags.slice(0, 3)" :key="t" class="qm-badge">{{ t }}</span>
                  <span v-if="w.tags.length > 3" class="qm-muted-3">+{{ w.tags.length - 3 }}</span>
                </div>
                <span v-else class="qm-muted-3">—</span>
              </td>
              <td>
                <div v-if="w.sources?.length" class="qm-table-sources">
                  <button
                    v-for="s in w.sources.slice(0, 2)"
                    :key="s.id"
                    type="button"
                    class="qm-link-inline"
                    @click="emit('book', s.id)"
                  >{{ s.title }}</button>
                  <span v-if="w.sources.length > 2" class="qm-muted-3">+{{ w.sources.length - 2 }}</span>
                </div>
                <span v-else class="qm-muted-3">独立未收录</span>
              </td>
              <td class="qm-col-act">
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

      <footer class="qm-list-footer">
        <span class="qm-muted">共 {{ data.total }} 篇</span>
        <QmPagination v-if="pages > 1" v-model:page="page" :total="pages" />
      </footer>
    </template>
  </div>

  <ContextMenu
    :open="rowMenu.open"
    :x="rowMenu.x"
    :y="rowMenu.y"
    :items="rowMenuItems"
    @select="onRowMenuSelect"
    @close="rowMenu.open = false"
  />

  <!-- 右侧作品详情抽屉 -->
  <Teleport to="body">
    <div v-if="entry" class="qm-book-drawer-scrim" @mousedown.self="emit('open', null)">
      <aside class="qm-book-drawer" role="dialog" aria-modal="true" aria-label="作品详情">
        <header class="qm-drawer-head">
          <strong class="qm-drawer-head-title">{{ detail.data.value?.title || '作品详情' }}</strong>
          <div class="qm-drawer-head-ops">
            <template v-if="detail.data.value">
              <QmButton variant="secondary" size="sm" @click="editing = true">编辑</QmButton>
              <QmButton
                variant="danger"
                size="sm"
                @click="apply('delete', () => { changed(); emit('open', null) }, [detail.data.value.id])"
              >删除</QmButton>
            </template>
            <QmButton variant="text" size="sm" @click="emit('open', null)">✕</QmButton>
          </div>
        </header>
        <div class="qm-drawer-body">
          <div v-if="detail.error.value" class="qm-stage-empty qm-stage-error">
            {{ detail.error.value }}
            <QmButton size="sm" @click="detail.reload()">重试</QmButton>
          </div>
          <div v-else-if="!detail.data.value" class="qm-stage-empty">正在加载作品…</div>
          <WorkDetail
            v-else
            :key="entry"
            :work="detail.data.value"
            @author="emit('author', $event)"
            @book="emit('book', $event)"
          />
        </div>
      </aside>
    </div>
  </Teleport>

  <!-- 新建 / 编辑 / 导入弹窗 -->
  <Teleport to="body">
    <div v-if="importing || editing" class="qm-scrim" @mousedown.self="closeModals">
      <div class="qm-dialog qm-work-modal" role="dialog" aria-modal="true">
        <WorkImportDialog v-if="importing" ref="workImportRef" @close="importing = false" @changed="refresh()" />
        <div v-else class="qm-dialog-body qm-work-modal-body">
          <WorkDialog
            ref="workDialogRef"
            :work="entry ? detail.data.value ?? undefined : undefined"
            :shelves="shelves"
            :shelf-id="filters.shelf_id"
            @cancel="editing = false"
            @saved="refresh"
          />
        </div>
      </div>
    </div>
  </Teleport>

  <!-- 作品回收站抽屉 -->
  <WorkTrashDrawer :open="trashOpen" @close="trashOpen = false" @changed="refresh()" />
</template>

<style scoped>
.qm-books-filterbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 36px 14px 24px;
  flex-wrap: wrap;
}
.qm-books-search { width: 240px; }
.qm-books-count {
  margin-left: auto;
  color: var(--text-2);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
}

.qm-work-chips {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding: 0 36px 10px 24px;
}
.qm-chip-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 24px;
  padding: 0 8px;
  border-radius: var(--radius-pill);
  background: var(--accent-soft);
  color: var(--text);
  font-size: 11.5px;
}
.qm-chip-pill button {
  border: 0;
  background: transparent;
  color: var(--text-2);
  cursor: pointer;
  padding: 0 2px;
  font-size: 12px;
  line-height: 1;
}
.qm-chip-pill button:hover { color: var(--text); }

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
  padding: 8px 36px 8px 24px;
  background: var(--accent-soft);
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
}
.qm-batch-ops { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }

.qm-books-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 0 24px 40px;
}

.qm-table-wrap {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow-x: auto;
}
.qm-books-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
}
.qm-books-table th,
.qm-books-table td {
  padding: 11px 14px;
  border-bottom: 1px solid var(--line);
  font-size: 13px;
  vertical-align: middle;
}
.qm-books-table th {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.05em;
  color: var(--text-3);
  background: var(--surface-2);
  white-space: nowrap;
}
.qm-books-table tbody tr { transition: background var(--dur) var(--ease); }
.qm-books-table tbody tr:hover td { background: var(--surface-2); }
.qm-books-table tbody tr.selected td { background: var(--accent-soft); }
.qm-books-table tbody tr:last-child td { border-bottom: 0; }

.qm-col-check { width: 40px; text-align: center; }
.qm-col-kind { width: 110px; }
.qm-col-tags { width: 190px; }
.qm-col-sources { width: 200px; }
.qm-col-act { width: 44px; text-align: right; }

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
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text);
  text-align: left;
  cursor: pointer;
}
.qm-table-title-btn:hover { color: var(--accent); text-decoration: underline; text-underline-offset: 2px; }
.qm-table-sub { font-size: 11.5px; color: var(--text-2); margin-top: 2px; }

.qm-table-tags,
.qm-table-sources {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}
.qm-badge {
  display: inline-block;
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--chip);
  color: var(--text-2);
  white-space: nowrap;
}
.qm-link-inline {
  border: 0;
  background: transparent;
  padding: 1px 4px;
  border-radius: 4px;
  font-size: 12.5px;
  color: var(--text-2);
  cursor: pointer;
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease);
}
.qm-link-inline:hover { background: var(--accent-soft); color: var(--accent); }

.qm-row-more {
  width: 26px;
  height: 26px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  display: inline-grid;
  place-items: center;
  color: var(--text-3);
  cursor: pointer;
  opacity: 0.65;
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
  justify-content: space-between;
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

/* 抽屉样式共用 tokens.css；弹窗外壳如下 */

.qm-work-modal {
  width: min(680px, 100%);
  max-height: 88vh;
}
.qm-work-modal-body {
  padding: 18px 22px 22px;
}
.qm-work-modal-body :deep(.catalog-form) {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}
.qm-work-modal-body :deep(.catalog-line) {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.qm-work-modal-body :deep(.catalog-line > input) { flex: 1 1 140px; min-width: 0; }
.qm-work-modal-body :deep(label) { display: grid; gap: 6px; font-size: 12.5px; color: var(--text-2); }
.qm-work-modal-body :deep(textarea.qm-input) { height: auto; line-height: 1.7; resize: vertical; }
.qm-work-modal-body :deep([role="alert"]) { color: var(--danger); font-size: 12px; margin: 0; }

@media (max-width: 767px) {
  .qm-books-filterbar { padding: 0 14px 10px; gap: 6px; }
  .qm-work-chips { padding: 0 14px 8px; }
  .qm-batch-bar { padding: 8px 14px; gap: 8px; }
  .qm-books-search { width: 100%; }
  .qm-books-count { margin-left: auto; }
  .qm-books-scroll { padding: 0 14px calc(28px + env(safe-area-inset-bottom)); }
  .qm-col-tags, .qm-col-sources { display: none; }
  .qm-col-kind { width: 72px; }

  /* 窄屏表格与行内操作抬到触控档 */
  .qm-books-table th,
  .qm-books-table td { padding: 10px 8px; }
  .qm-chk { width: 22px; height: 22px; }
  .qm-link-inline { min-height: 28px; padding: 4px 6px; }
  .qm-row-more { width: 36px; height: 36px; opacity: 1; }

  /* 新建 / 编辑 / 导入弹窗贴视口底部安全区 */
  .qm-work-modal { max-height: calc(100dvh - 24px - env(safe-area-inset-bottom)); }
  .qm-work-modal-body { padding: 14px 12px 16px; }
}
</style>
